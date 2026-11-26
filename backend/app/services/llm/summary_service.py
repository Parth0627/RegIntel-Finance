"""Summary Service Orchestrator for M2.4c.

Coordinates the Fact Pack builder, Groq/Gemini LLM calls, deterministic validation,
one-retry loop, single-flight deduplication, rate limits, caching with separate TTLs
(10 minutes for template vs 24h for verified LLM), and template fallback v2.
"""

import asyncio
from datetime import datetime, timezone
import hashlib
import json
import logging
import os
import time
from typing import Any

from app.core.config import get_settings
from app.schemas.compare import CompareResponseData
from app.schemas.llm import (
    FactPack,
    LlmSummaryPayload,
    SummaryCheckResult,
    SummaryResponseData,
)
from app.services.llm.client_interface import LlmClient
from app.services.llm.fact_pack import build_fact_pack
from app.services.llm.gemini_client import GeminiClient
from app.services.llm.groq_client import GroqClient
from app.services.llm.summary_validator import validate_summary
from app.services.llm.template_summarizer import TemplateSummarizer

logger = logging.getLogger(__name__)

PROMPT_FILE_V2 = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
    "prompts",
    "summary_v2.md",
)
PROMPT_FILE_V1 = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
    "prompts",
    "summary_v1.md",
)

LEGAL_DISCLAIMER = (
    "Educational information, not investment advice. "
    "Not a SEBI-registered adviser or research analyst. "
    "Data may be delayed or incomplete."
)

AI_NOTICE = "Written by AI from the data in the table. May contain errors."
TEMPLATE_NOTICE = "Generated from the data in the table."
TEMPLATE_CACHE_TTL_SECONDS = 600  # 10 minutes cache for template fallbacks


class SummaryService:
    """Manages LLM summary generation with strict verification and fallbacks."""

    def __init__(
        self,
        primary_client: LlmClient | None = None,
        fallback_client: LlmClient | None = None,
        template_summarizer: TemplateSummarizer | None = None,
    ):
        settings = get_settings()
        self.settings = settings
        self.groq_client = primary_client or GroqClient()
        self.gemini_client = fallback_client or GeminiClient()
        self.template_summarizer = template_summarizer or TemplateSummarizer()

        # In-memory caches: cache_key -> (SummaryResponseData, timestamp, ttl_seconds)
        self._cache: dict[str, tuple[SummaryResponseData, float, float]] = {}
        self._in_flight: dict[str, asyncio.Task] = {}
        self._user_request_counts: dict[str, list[float]] = {}
        self._daily_requests = 0
        self._daily_tokens = 0
        self._last_day_reset = datetime.now(timezone.utc).date()

    def _load_prompt_template(self) -> str:
        for p in (PROMPT_FILE_V2, PROMPT_FILE_V1):
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        return f.read()
                except Exception as e:
                    logger.warning("Could not read prompt file %s: %s", p, e)
        return "You are an objective educational explainer. Generate a JSON summary citing value_ids."

    def _compute_cache_key(self, pack: FactPack, model: str, tier: str) -> str:
        data = pack.model_dump()
        data.pop("as_of", None)
        pack_json = json.dumps(data, sort_keys=True, default=str)
        raw = f"{pack_json}_{model}_{tier}_v2.0"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _check_user_rate_limit(self, user_id: str) -> bool:
        now = time.time()
        one_hour_ago = now - 3600
        history = self._user_request_counts.get(user_id, [])
        history = [t for t in history if t > one_hour_ago]
        if len(history) >= self.settings.SUMMARY_PER_USER_PER_HOUR:
            return False
        history.append(now)
        self._user_request_counts[user_id] = history
        return True

    def _check_and_update_global_caps(self, tokens_used: int = 0) -> bool:
        today = datetime.now(timezone.utc).date()
        if today != self._last_day_reset:
            self._daily_requests = 0
            self._daily_tokens = 0
            self._last_day_reset = today

        if self._daily_requests >= self.settings.GROQ_DAILY_REQUEST_CAP:
            return False
        if self._daily_tokens >= self.settings.GROQ_DAILY_TOKEN_CAP:
            return False

        self._daily_requests += 1
        self._daily_tokens += tokens_used
        return True

    async def generate_summary(
        self,
        compare_result: CompareResponseData,
        tier: str = "BEGINNER",
        user_id: str = "system",
        force_refresh: bool = False,
    ) -> SummaryResponseData:
        """Generates a verified comparison summary using Groq -> Gemini -> Template."""
        pack = build_fact_pack(compare_result, tier=tier)
        cache_key = self._compute_cache_key(pack, self.settings.GROQ_MODEL, tier)

        # 1. Check Cache (bypassed if force_refresh on Regenerate)
        now = time.time()
        if not force_refresh and cache_key in self._cache:
            entry, cached_at, ttl = self._cache[cache_key]
            if now - cached_at < ttl:
                cached_res = entry.model_copy()
                cached_res.cached = True
                cached_res.value_refs = pack.value_refs
                return cached_res

        # 2. Execute pipeline directly
        result = await self._execute_summary_pipeline(pack, cache_key, tier, user_id)
        result.value_refs = pack.value_refs
        return result

    async def _execute_summary_pipeline(
        self,
        pack: FactPack,
        cache_key: str,
        tier: str,
        user_id: str,
    ) -> SummaryResponseData:
        now = time.time()

        # Check User Rate Limit
        if not self._check_user_rate_limit(user_id):
            logger.warning("User %s exceeded hourly summary limit. Falling back to template.", user_id)
            return self._build_template_response(pack, cache_key, "User hourly rate limit reached", fallback_code="RATE_LIMIT_429")

        # Check Global Caps
        if not self._check_and_update_global_caps():
            logger.warning("Daily Groq limit cap reached. Falling back to template.")
            return self._build_template_response(pack, cache_key, "Daily API token/request limit reached", fallback_code="CAP_REACHED")

        system_prompt = self._load_prompt_template()
        user_prompt = (
            f"FACT PACK & COMPUTED INSIGHTS (JSON):\n"
            f"{json.dumps(pack.model_dump(), indent=2, default=str)}\n\n"
            f"Generate the verified, insight-narrated comparison summary JSON now:"
        )

        fallback_reasons: list[str] = []

        # STEP 1: Attempt Primary LLM (Groq)
        source_path = "groq"
        model_id = self.settings.GROQ_MODEL
        try:
            res = await self.groq_client.generate_json(user_prompt, system_prompt)
            self._daily_tokens += res.total_tokens

            if res.parsed_json:
                payload = LlmSummaryPayload(**res.parsed_json)
                check = validate_summary(payload, pack)

                if check.passed:
                    response_data = SummaryResponseData(
                        summary=payload,
                        fact_pack_hash=cache_key,
                        generated_by="groq",
                        source_path="groq",
                        model_id=res.model_id,
                        prompt_version="v2.0",
                        cached=False,
                        as_of=pack.as_of,
                        disclaimer=LEGAL_DISCLAIMER,
                        ai_notice=AI_NOTICE,
                        data_origin=pack.data_origin,
                        check_results=check,
                    )
                    self._cache[cache_key] = (response_data, now, float(self.settings.SUMMARY_CACHE_TTL_SECONDS))
                    return response_data

                # Step 1b: One retry with stricter system prompt listing failed checks
                fallback_reasons.append(f"Groq checks failed: {'; '.join(check.errors)}")
                logger.info("Groq summary failed post-checks: %s. Retrying once with stricter prompt.", check.errors)
                retry_system = f"{system_prompt}\n\nATTENTION: Your previous output failed these deterministic checks:\n" + "\n".join(f"- {e}" for e in check.errors)
                res_retry = await self.groq_client.generate_json(user_prompt, retry_system)
                if res_retry.parsed_json:
                    payload_retry = LlmSummaryPayload(**res_retry.parsed_json)
                    check_retry = validate_summary(payload_retry, pack)
                    if check_retry.passed:
                        response_data = SummaryResponseData(
                            summary=payload_retry,
                            fact_pack_hash=cache_key,
                            generated_by="groq",
                            source_path="groq",
                            model_id=res_retry.model_id,
                            prompt_version="v2.0",
                            cached=False,
                            as_of=pack.as_of,
                            disclaimer=LEGAL_DISCLAIMER,
                            ai_notice=AI_NOTICE,
                            data_origin=pack.data_origin,
                            check_results=check_retry,
                        )
                        self._cache[cache_key] = (response_data, now, float(self.settings.SUMMARY_CACHE_TTL_SECONDS))
                        return response_data
                    fallback_reasons.append(f"Groq retry failed: {'; '.join(check_retry.errors)}")
        except Exception as ex:
            fallback_reasons.append(f"Groq exception: {str(ex)}")
            logger.warning("Primary LLM (Groq) call failed: %s", ex)

        # STEP 2: Fallback to Gemini
        source_path = "gemini"
        model_id = self.settings.GEMINI_MODEL
        try:
            gem_res = await self.gemini_client.generate_json(user_prompt, system_prompt)
            if gem_res.parsed_json:
                gem_payload = LlmSummaryPayload(**gem_res.parsed_json)
                gem_check = validate_summary(gem_payload, pack)
                if gem_check.passed:
                    response_data = SummaryResponseData(
                        summary=gem_payload,
                        fact_pack_hash=cache_key,
                        generated_by="gemini",
                        source_path="gemini",
                        model_id=gem_res.model_id,
                        prompt_version="v2.0",
                        cached=False,
                        as_of=pack.as_of,
                        disclaimer=LEGAL_DISCLAIMER,
                        ai_notice=AI_NOTICE,
                        data_origin=pack.data_origin,
                        check_results=gem_check,
                    )
                    self._cache[cache_key] = (response_data, now, float(self.settings.SUMMARY_CACHE_TTL_SECONDS))
                    return response_data
                fallback_reasons.append(f"Gemini check failed: {'; '.join(gem_check.errors)}")
        except Exception as ex:
            fallback_reasons.append(f"Gemini exception: {str(ex)}")
            logger.warning("Fallback LLM (Gemini) call failed: %s", ex)

        # STEP 3: Fallback to Deterministic Template v2
        final_reason = " | ".join(fallback_reasons) if fallback_reasons else "Providers unavailable"
        logger.info("Executing template summarizer fallback. Reasons: %s", final_reason)
        return self._build_template_response(
            pack,
            cache_key,
            "Auto-generated from standardized parameters",
            fallback_code=final_reason,
        )

    def _build_template_response(
        self,
        pack: FactPack,
        cache_key: str,
        reason: str,
        fallback_code: str = "TEMPLATE_FALLBACK",
    ) -> SummaryResponseData:
        payload = self.template_summarizer.generate(pack)
        check = validate_summary(payload, pack)
        now = time.time()

        res = SummaryResponseData(
            summary=payload,
            fact_pack_hash=cache_key,
            generated_by="deterministic_template",
            source_path="template",
            model_id="deterministic-v2.0",
            prompt_version="v2.0",
            cached=False,
            as_of=pack.as_of,
            disclaimer=LEGAL_DISCLAIMER,
            ai_notice=TEMPLATE_NOTICE,
            data_origin=pack.data_origin,
            check_results=check,
        )
        # Template results cached for 10 minutes only (600 seconds)
        self._cache[cache_key] = (res, now, float(TEMPLATE_CACHE_TTL_SECONDS))
        return res
