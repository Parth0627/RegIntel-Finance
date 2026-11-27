"""RegIntel Finance - Module 3.8 Financial Terms Chatbot Service.

Grounded conversational assistant providing:
- PII masking on user inputs
- Deterministic intent routing (advice and prediction requests immediately redirected)
- Term and stock resolution (supports multi-term comparisons)
- Grounded Knowledge Pack compilation with tagged Value IDs (v1, v2, ...)
- Tiered LLM execution: Groq -> Gemini -> Deterministic Template Fallback
- Strict post-checks (exact formulas, value reconciliation, banned phrases in EN/HI/Hinglish)
- Unknown terms tracking for admin review
- In-memory caching and session history persistence
"""

import asyncio
from datetime import datetime, timezone
from decimal import Decimal
import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.chat import ChatMessage, ChatSession, UnknownTerm
from app.models.glossary import GlossaryCategory, GlossaryDifficulty, GlossaryStatus, GlossaryTerm
from app.schemas.chat import (
    ChatBlock,
    ChatIntent,
    ChatMessageItem,
    ChatMode,
    ChatRequest,
    ChatResponse,
    ChatSessionDetail,
    ChatSessionResponse,
    PageContext,
    UnknownTermItem,
)
from app.schemas.terms import ExampleCard, ExampleOption
from app.services.llm.client_interface import LlmCallResult
from app.services.llm.gemini_client import GeminiClient
from app.services.llm.groq_client import GroqClient
from app.services.m3_learning.chat_preprocessor import ChatPreprocessor
from app.services.m3_learning.chat_validator import ChatValidator
from app.services.m3_learning.example_engine import ExampleEngine
from app.services.m3_learning.glossary_service import GlossaryService, COMMON_SEARCH_STOPWORDS

logger = logging.getLogger("regintel.m3_chatbot_service")

PROMPT_FILE = Path(__file__).resolve().parent.parent.parent.parent / "prompts" / "term_chat_v1.md"

# Simple in-memory response cache: (term_keys, stock_key, level, lang) -> ChatResponse
_RESPONSE_CACHE: Dict[str, ChatResponse] = {}


class ChatbotService:
    """Core conversational engine for Module 3 Financial Terms Chatbot."""

    @classmethod
    async def chat(
        cls,
        session: Session,
        request: ChatRequest,
        owner_user_id: Optional[str] = None,
    ) -> ChatResponse:
        """Processes user message through safety preprocessor, grounding pipeline, and post-checks."""
        settings = get_settings()
        request._owner_user_id = owner_user_id

        # 1. Safety pre-processing: Mask PII
        masked_text, is_pii_masked, pii_categories = ChatPreprocessor.mask_pii(request.message)
        warnings: List[str] = []
        if is_pii_masked:
            warnings.append(
                f"Personal identifiers ({', '.join(pii_categories)}) were masked for privacy before processing."
            )

        # 2. Detect Language
        detected_lang = ChatPreprocessor.detect_language(masked_text)

        # 3. Resolve Terms & Stock
        resolved_terms, is_comparison = cls._resolve_terms(session, masked_text, request.context)
        resolved_stock = cls._resolve_stock(session, masked_text, request.context)

        # 4. Intent Routing
        intent = ChatPreprocessor.route_intent(
            text=masked_text,
            has_stock=bool(resolved_stock),
            has_terms=len(resolved_terms) > 0,
            term_count=len(resolved_terms),
        )

        # 5. Safety Intercept: Advice and Prediction Requests
        if intent in (ChatIntent.ADVICE_REQUEST, ChatIntent.PREDICTION_REQUEST):
            return cls._handle_safety_redirect(
                session=session,
                request=request,
                intent=intent,
                detected_lang=detected_lang,
                is_pii_masked=is_pii_masked,
                warnings=warnings,
            )

        # 6. Small Talk Intercept
        if intent == ChatIntent.SMALL_TALK:
            return cls._handle_small_talk(
                session=session,
                request=request,
                detected_lang=detected_lang,
                is_pii_masked=is_pii_masked,
                warnings=warnings,
            )

        # 7. Off Topic Intercept
        if intent == ChatIntent.OFF_TOPIC:
            return cls._handle_off_topic(
                session=session,
                request=request,
                detected_lang=detected_lang,
                is_pii_masked=is_pii_masked,
                warnings=warnings,
            )

        # 8. Check Cache for identical queries
        cache_key = cls._compute_cache_key(resolved_terms, resolved_stock, request.level, detected_lang)
        if cache_key in _RESPONSE_CACHE:
            cached_resp = _RESPONSE_CACHE[cache_key].model_copy()
            cached_resp.session_id = request.session_id or str(uuid4())
            cached_resp.message_id = str(uuid4())
            cached_resp.warnings.append("Served from verified educational cache.")
            return cached_resp

        # 9. Determine Mode: GROUNDED vs GENERAL
        if resolved_terms:
            mode = ChatMode.GROUNDED
        else:
            mode = ChatMode.GENERAL
            # Record unknown term for administrative queue
            cls._record_unknown_term(session, masked_text)

        # 10. Build Knowledge Pack & Deterministic ExampleCard
        example_card: Optional[ExampleCard] = None
        example_options: List[ExampleOption] = []
        if resolved_terms:
            primary_term = resolved_terms[0]
            primary_term_id = primary_term.term_id
            has_formula = bool(
                getattr(primary_term, "formula", None)
                or ExampleEngine._infer_formula(primary_term.term_id, getattr(primary_term, "formula_id", None))
                or getattr(primary_term, "example_metric_id", None)
                or getattr(primary_term, "metric_id", None)
            )
            if has_formula:
                example_card = ExampleEngine.build_example(
                    session=session,
                    term_id=primary_term_id,
                    instrument_id=resolved_stock,
                    level=request.level,
                )
                example_options = ExampleEngine.get_example_options(session, primary_term_id)

        knowledge_pack = cls._build_knowledge_pack(
            resolved_terms=resolved_terms,
            example_card=example_card,
            page_context=request.context,
            user_message=masked_text,
            level=request.level,
        )

        # 11. Generation: Groq -> Gemini -> Deterministic Template Fallback
        chat_resp = await cls._generate_and_validate(
            session=session,
            request=request,
            knowledge_pack=knowledge_pack,
            example_card=example_card,
            example_options=example_options,
            mode=mode,
            intent=intent,
            detected_lang=detected_lang,
            is_pii_masked=is_pii_masked,
            warnings=warnings,
        )

        # 12. Save to response cache
        if mode == ChatMode.GROUNDED and chat_resp.source_path in ("groq", "gemini", "template"):
            _RESPONSE_CACHE[cache_key] = chat_resp

        return chat_resp

    @classmethod
    def _resolve_terms(
        cls,
        session: Session,
        text: str,
        context: Optional[PageContext] = None,
    ) -> Tuple[List[Any], bool]:
        """Resolves one or more approved glossary terms from user text or page context."""
        clean = text.lower()
        terms: List[Any] = []

        # 1. Multi-term check for comparisons (e.g. PAT vs EBITDA, P/E vs P/B)
        all_approved = GlossaryService.search_terms(session, approved_only=True, limit=100)
        matched_terms: List[Any] = []

        for candidate in all_approved:
            t = candidate.term
            # Check canonical term or aliases in text
            names_to_check = [t.canonical_term.lower(), t.term_id.lower()] + [a.lower() for a in t.aliases]
            for n in names_to_check:
                # Require clean word boundary match to avoid false substrings
                if re.search(rf"\b{re.escape(n)}\b", clean):
                    if t.term_id not in [m.term_id for m in matched_terms]:
                        matched_terms.append(t)
                    break

        if len(matched_terms) > 1:
            has_explicit_comparison = bool(
                re.search(r"\b(vs|versus|difference\s+between|compare|antar|or)\b", clean)
            )
            if not has_explicit_comparison:
                # Disambiguate: eliminate sub-phrase matches (e.g. 'pat' when 'pat margin' matched)
                filtered = []
                for t1 in matched_terms:
                    t1_names = [t1.canonical_term.lower(), t1.term_id.lower()] + [a.lower() for a in t1.aliases]
                    is_subphrase = False
                    for t2 in matched_terms:
                        if t1.term_id == t2.term_id:
                            continue
                        t2_names = [t2.canonical_term.lower(), t2.term_id.lower()] + [a.lower() for a in t2.aliases]
                        if any(n1 in n2 for n1 in t1_names for n2 in t2_names if n1 != n2):
                            is_subphrase = True
                            break
                    if not is_subphrase:
                        filtered.append(t1)
                matched_terms = filtered or matched_terms

        if len(matched_terms) >= 2:
            return matched_terms[:2], True
        if len(matched_terms) == 1:
            return matched_terms, False

        # 2. Check page context
        if context and context.term_id:
            term = GlossaryService.get_term(session, context.term_id, approved_only=True)
            if term:
                return [term], False

        # 3. Fallback to ranked lexical search
        search_results = GlossaryService.search_terms(session, query=text, approved_only=True, limit=1)
        if search_results and search_results[0].relevance_score >= 20.0:
            top_result = search_results[0]
            t = top_result.term
            names_to_check = [t.canonical_term.lower(), t.term_id.lower()] + [str(a).lower() for a in (t.aliases or [])]
            q_words = set(re.findall(r"\w+", clean)) - COMMON_SEARCH_STOPWORDS
            has_title_or_alias_token = any(
                any(re.search(rf"\b{re.escape(w)}\b", name) for w in q_words if len(w) >= 2)
                for name in names_to_check
            )
            if has_title_or_alias_token:
                return [top_result.term], False

        return [], False

    @classmethod
    def _resolve_stock(
        cls,
        session: Session,
        text: str,
        context: Optional[PageContext] = None,
    ) -> Optional[str]:
        """Resolves stock/company identifier from query or page context."""
        clean = text.lower()

        # Check explicit keywords
        if "waaree" in clean:
            return "WAAREE"
        if "premier" in clean:
            return "PREMIER"
        if "tcs" in clean or "tata consultancy" in clean:
            return "TCS"
        if "tata motors" in clean or "tatamotors" in clean:
            return "TATAMOTORS"
        if "infosys" in clean or "infy" in clean:
            return "INFY"
        if "hdfc" in clean:
            return "HDFCBANK"
        if "reliance" in clean:
            return "RELIANCE"
        if "itc" in clean:
            return "ITC"

        if context and context.instrument_id:
            return context.instrument_id

        return None

    @classmethod
    def _handle_safety_redirect(
        cls,
        session: Session,
        request: ChatRequest,
        intent: ChatIntent,
        detected_lang: str,
        is_pii_masked: bool,
        warnings: List[str],
    ) -> ChatResponse:
        """Returns safe, friendly educational redirect for advice or prediction requests."""
        if detected_lang in ("hi", "hinglish"):
            redirect_text = (
                "Main koi buy/sell recommendation ya future stock price predictions nahi deta hoon. "
                "RegIntel Finance strictly ek educational platform hai aur SEBI-registered advisor nahi hai. "
                "Lekin main aapko yeh samjha sakta hoon ki kisi company ko evaluate karne ke liye "
                "P/E ratio, PAT margin ya Debt-to-Equity jaise parameters ko kaise padha jata hai. "
                "Aap /compare page par companies ki tulna kar sakte hain."
            )
            follow_ups = [
                "P/E ratio kya hota hai aur isse kaise padhe?",
                "PAT margin company ki health ke baare me kya batata hai?",
                "Debt-to-equity ratio kaise calculate hota hai?",
            ]
        else:
            redirect_text = (
                "I cannot tell you what to buy or where a price is going, but I can explain how to read "
                "the measures people use to evaluate a company. RegIntel Finance is strictly an educational platform "
                "and not a SEBI-registered financial advisor, so we do not provide buy/sell advice or future price predictions. "
                "You can objectively evaluate historical filings and company fundamentals on our Compare tool: /compare."
            )
            follow_ups = [
                "What is P/E ratio and how do investors read it?",
                "How does PAT margin reflect operational efficiency?",
                "Compare companies on the Compare page",
            ]

        blocks = [
            ChatBlock(
                type="text",
                text=redirect_text,
                value_ids=[],
                term_ids=["pe-ratio", "pat-margin", "debt-to-equity"],
            ),
            ChatBlock(
                type="related",
                text="Suggested terms to explore: Price-to-Earnings Ratio (P/E), PAT Margin, and Debt-to-Equity Ratio. You can also view multi-stock fundamentals on the Compare page (/compare).",
                value_ids=[],
                term_ids=["pe-ratio", "pat-margin", "debt-to-equity"],
            ),
        ]

        session_id, message_id = cls._record_chat_history(
            session=session,
            session_id=request.session_id,
            user_id=request._owner_user_id or "anonymous_learner",
            owner_user_id=request._owner_user_id,
            user_text=request.message,
            assistant_blocks=blocks,
            mode=ChatMode.REDIRECT,
            source_path="redirect",
            model_id="safety_redirect_rule",
        )

        return ChatResponse(
            session_id=session_id,
            message_id=message_id,
            mode=ChatMode.REDIRECT,
            intent=intent,
            blocks=blocks,
            plain_text=redirect_text,
            follow_ups=follow_ups,
            language=detected_lang,
            source_path="redirect",
            model_id="safety_redirect_rule",
            pii_masked=is_pii_masked,
            warnings=warnings,
        )

    @classmethod
    def _handle_small_talk(
        cls,
        session: Session,
        request: ChatRequest,
        detected_lang: str,
        is_pii_masked: bool,
        warnings: List[str],
    ) -> ChatResponse:
        greeting = (
            "Namaste! Main aapka financial terms tutor hoon. Aap mujhse kisi bhi financial term, "
            "ratio, ya offer document concept ke baare me pooch sakte hain."
            if detected_lang in ("hi", "hinglish")
            else "Hello! I am your financial terms tutor. Ask me about any financial metric, valuation ratio, or regulatory offering term to see a plain-language explanation and worked examples."
        )
        blocks = [ChatBlock(type="text", text=greeting, value_ids=[], term_ids=[])]
        session_id, message_id = cls._record_chat_history(
            session=session,
            session_id=request.session_id,
            user_id=request._owner_user_id or "anonymous_learner",
            owner_user_id=request._owner_user_id,
            user_text=request.message,
            assistant_blocks=blocks,
            mode=ChatMode.GENERAL,
            source_path="template",
            model_id="deterministic_tutor",
        )
        return ChatResponse(
            session_id=session_id,
            message_id=message_id,
            mode=ChatMode.GENERAL,
            intent=ChatIntent.SMALL_TALK,
            blocks=blocks,
            plain_text=greeting,
            follow_ups=["What is P/E ratio?", "Explain PAT margin", "What does EBITDA mean?"],
            language=detected_lang,
            source_path="template",
            model_id="deterministic_tutor",
            pii_masked=is_pii_masked,
            warnings=warnings,
        )

    @classmethod
    def _handle_off_topic(
        cls,
        session: Session,
        request: ChatRequest,
        detected_lang: str,
        is_pii_masked: bool,
        warnings: List[str],
    ) -> ChatResponse:
        reply = (
            "Main keval financial terms aur capital market concepts samjhaane ke liye design kiya gaya hoon. "
            "Kripya finance ya stock market ke kisi topic ke baare me poonchhein."
            if detected_lang in ("hi", "hinglish")
            else "I am dedicated exclusively to financial terms, corporate filings, and capital market education. Please ask about a financial term or metric."
        )
        blocks = [ChatBlock(type="text", text=reply, value_ids=[], term_ids=[])]
        session_id, message_id = cls._record_chat_history(
            session=session,
            session_id=request.session_id,
            user_id=request._owner_user_id or "anonymous_learner",
            owner_user_id=request._owner_user_id,
            user_text=request.message,
            assistant_blocks=blocks,
            mode=ChatMode.REDIRECT,
            source_path="redirect",
            model_id="safety_redirect_rule",
        )
        return ChatResponse(
            session_id=session_id,
            message_id=message_id,
            mode=ChatMode.REDIRECT,
            intent=ChatIntent.OFF_TOPIC,
            blocks=blocks,
            plain_text=reply,
            follow_ups=["Explain Bull Market vs Bear Market", "What is an IPO?", "How does Dividend Yield work?"],
            language=detected_lang,
            source_path="redirect",
            model_id="safety_redirect_rule",
            pii_masked=is_pii_masked,
            warnings=warnings,
        )

    @classmethod
    def _build_knowledge_pack(
        cls,
        resolved_terms: List[Any],
        example_card: Optional[ExampleCard],
        page_context: Optional[PageContext],
        user_message: str,
        level: str,
    ) -> Dict[str, Any]:
        """Constructs an audited knowledge pack with value IDs (v1, v2, ...)."""
        pack: Dict[str, Any] = {
            "terms": [],
            "formulas": [],
            "values": {},
            "example": None,
            "level": level,
            "user_message": user_message,
        }

        # 1. Terms data
        for t in resolved_terms:
            term_dict = {
                "term_id": t.term_id,
                "canonical_term": t.canonical_term,
                "definition_text": t.definition_text,
                "plain_meaning": getattr(t, "plain_meaning", None),
                "why_it_matters": getattr(t, "why_it_matters", None),
                "how_to_read": getattr(t, "how_to_read", None),
                "limitations": getattr(t, "limitations", None),
                "related_term_ids": getattr(t, "related_term_ids", []),
            }
            if t.formula:
                term_dict["formula_expression"] = t.formula.expression
                pack["formulas"].append(t.formula.expression)
            pack["terms"].append(term_dict)

        # 2. ExampleCard tagging with Value IDs
        if example_card:
            vid_counter = 1
            tagged_inputs = {}
            for var_name, vo in example_card.inputs.items():
                if vo.value is not None:
                    vid = f"v{vid_counter}"
                    pack["values"][vid] = vo.value
                    tagged_inputs[var_name] = {
                        "value_id": vid,
                        "value": str(vo.value),
                        "unit": vo.unit,
                        "provenance": vo.provenance_class.value,
                    }
                    vid_counter += 1

            if example_card.result_value is not None:
                res_vid = f"v{vid_counter}"
                pack["values"][res_vid] = example_card.result_value
                tagged_result = {
                    "value_id": res_vid,
                    "value": str(example_card.result_value),
                    "unit": example_card.result_unit,
                }
            else:
                tagged_result = None

            pack["example"] = {
                "company_name": example_card.instrument_name,
                "is_synthetic": example_card.is_synthetic,
                "provenance_badge": example_card.provenance_badge,
                "inputs": tagged_inputs,
                "result": tagged_result,
                "reading_sentences": example_card.reading_sentences,
            }

        return pack

    @classmethod
    async def _generate_and_validate(
        cls,
        session: Session,
        request: ChatRequest,
        knowledge_pack: Dict[str, Any],
        example_card: Optional[ExampleCard],
        example_options: List[ExampleOption],
        mode: ChatMode,
        intent: ChatIntent,
        detected_lang: str,
        is_pii_masked: bool,
        warnings: List[str],
    ) -> ChatResponse:
        """Tries Groq -> Gemini -> Deterministic Template with post-checks."""
        settings = get_settings()

        prompt_system = cls._load_system_prompt()
        sanitized_user_msg = knowledge_pack.get("user_message", request.message)
        user_prompt = cls._build_llm_user_prompt(knowledge_pack, sanitized_user_msg, mode, detected_lang)

        # 1. Try Primary LLM (Groq)
        if settings.LLM_PRIMARY == "groq" and settings.GROQ_API_KEY:
            try:
                groq_client = GroqClient()
                res = await groq_client.generate_json(prompt=user_prompt, system_prompt=prompt_system)
                if res.parsed_json:
                    res.parsed_json = cls._normalize_llm_payload(res.parsed_json, knowledge_pack)
                    is_valid, reasons = ChatValidator.validate(res.parsed_json, knowledge_pack, mode)
                    if is_valid:
                        return cls._build_success_response(
                            session=session,
                            request=request,
                            payload=res.parsed_json,
                            example_card=example_card,
                            example_options=example_options,
                            mode=mode,
                            intent=intent,
                            source_path="groq",
                            model_id=res.model_id or settings.GROQ_MODEL,
                            detected_lang=detected_lang,
                            is_pii_masked=is_pii_masked,
                            warnings=warnings,
                            user_text=sanitized_user_msg,
                        )
                    else:
                        warnings.append(f"Groq output rejected by post-checks: {'; '.join(reasons)}")
            except Exception as e:
                warnings.append(f"Groq client unavailable: {str(e)}")

        # 2. Try Fallback LLM (Gemini)
        if settings.GEMINI_API_KEY and settings.GEMINI_API_KEY != "your_gemini_api_key_here":
            try:
                gemini_client = GeminiClient()
                res = await gemini_client.generate_json(prompt=user_prompt, system_prompt=prompt_system)
                if res.parsed_json:
                    res.parsed_json = cls._normalize_llm_payload(res.parsed_json, knowledge_pack)
                    is_valid, reasons = ChatValidator.validate(res.parsed_json, knowledge_pack, mode)
                    if is_valid:
                        return cls._build_success_response(
                            session=session,
                            request=request,
                            payload=res.parsed_json,
                            example_card=example_card,
                            example_options=example_options,
                            mode=mode,
                            intent=intent,
                            source_path="gemini",
                            model_id=res.model_id or settings.GEMINI_MODEL,
                            detected_lang=detected_lang,
                            is_pii_masked=is_pii_masked,
                            warnings=warnings,
                            user_text=sanitized_user_msg,
                        )
                    else:
                        warnings.append(f"Gemini output rejected by post-checks: {'; '.join(reasons)}")
            except Exception as e:
                warnings.append(f"Gemini fallback unavailable: {str(e)}")
            except Exception as e:
                warnings.append(f"Gemini fallback unavailable: {str(e)}")

        # 3. Deterministic Template Fallback (100% Guaranteed Faithful)
        template_payload = cls._assemble_deterministic_template(knowledge_pack, example_card, mode, detected_lang)
        warnings.append("Answer generated via deterministic template fallback.")

        return cls._build_success_response(
            session=session,
            request=request,
            payload=template_payload,
            example_card=example_card,
            example_options=example_options,
            mode=mode,
            intent=intent,
            source_path="template",
            model_id="deterministic_template_v1",
            detected_lang=detected_lang,
            is_pii_masked=is_pii_masked,
            warnings=warnings,
            user_text=sanitized_user_msg,
        )

    @classmethod
    def _normalize_llm_payload(
        cls,
        payload: Dict[str, Any],
        knowledge_pack: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Normalizes diverse LLM output structures (such as comparison tables and direct answers) into standard blocks."""
        if not isinstance(payload, dict):
            return payload

        blocks_raw = payload.get("blocks")
        if isinstance(blocks_raw, list) and len(blocks_raw) > 0:
            return payload

        synthesized_blocks: List[Dict[str, Any]] = []
        term_ids = [t.get("term_id") for t in knowledge_pack.get("terms", [])]

        # 1. Answer or intro text
        for key in ("answer", "introduction", "intro", "explanation", "meaning"):
            if key in payload and isinstance(payload[key], str) and payload[key].strip():
                synthesized_blocks.append({
                    "type": "text",
                    "text": payload[key].strip(),
                    "value_ids": [],
                    "term_ids": term_ids,
                })
                break

        # 2. Differences or comparisons (table or list)
        for key in ("differences", "comparison", "comparisons", "table", "points"):
            if key in payload and isinstance(payload[key], list) and len(payload[key]) > 0:
                lines: List[str] = []
                for item in payload[key]:
                    if isinstance(item, dict):
                        aspect = item.get("aspect") or item.get("metric") or item.get("feature") or item.get("criterion") or "Point"
                        details = [f"{str(k).upper()}: {v}" for k, v in item.items() if str(k).lower() not in ("aspect", "metric", "feature", "criterion")]
                        lines.append(f"• **{aspect}**: {' vs '.join(details)}")
                    elif isinstance(item, str):
                        lines.append(f"• {item}")
                if lines:
                    synthesized_blocks.append({
                        "type": "text",
                        "text": "\n".join(lines),
                        "value_ids": [],
                        "term_ids": term_ids,
                    })
                break

        # 3. Summary or conclusion
        for key in ("summary", "conclusion", "verdict"):
            if key in payload and isinstance(payload[key], str) and payload[key].strip():
                synthesized_blocks.append({
                    "type": "text",
                    "text": f"**Summary**: {payload[key].strip()}",
                    "value_ids": [],
                    "term_ids": term_ids,
                })
                break

        # 4. Fallback if generic single text key
        if not synthesized_blocks:
            for key in ("text", "response", "message", "content"):
                if key in payload and isinstance(payload[key], str) and payload[key].strip():
                    synthesized_blocks.append({
                        "type": "text",
                        "text": payload[key].strip(),
                        "value_ids": [],
                        "term_ids": term_ids,
                    })
                    break

        if synthesized_blocks:
            payload["blocks"] = synthesized_blocks

        return payload

    @classmethod
    def _assemble_deterministic_template(
        cls,
        knowledge_pack: Dict[str, Any],
        example_card: Optional[ExampleCard],
        mode: ChatMode,
        detected_lang: str,
    ) -> Dict[str, Any]:
        """Assembles a structured response deterministically from knowledge pack and ExampleCard."""
        blocks: List[Dict[str, Any]] = []
        follow_ups: List[str] = []

        if mode == ChatMode.GROUNDED and knowledge_pack.get("terms"):
            terms = knowledge_pack["terms"]
            if len(terms) >= 2:
                t1, t2 = terms[0], terms[1]
                t1_name = t1["canonical_term"]
                t2_name = t2["canonical_term"]
                blocks.append({
                    "type": "text",
                    "text": f"### Comparing {t1_name} and {t2_name}\n\n"
                            f"**{t1_name}**: {t1.get('plain_meaning') or t1['definition_text']}\n\n"
                            f"**{t2_name}**: {t2.get('plain_meaning') or t2['definition_text']}",
                    "value_ids": [],
                    "term_ids": [t1["term_id"], t2["term_id"]],
                })
                blocks.append({
                    "type": "text",
                    "text": f"### Key Distinctions\n\n"
                            f"• **Primary Role**: {t1_name} highlights {t1.get('why_it_matters', 'market functions')}, while {t2_name} highlights {t2.get('why_it_matters', 'market functions')}.\n"
                            f"• **Operational Focus**: {t1_name} - {t1.get('how_to_read', 'standard regulatory structure')}; {t2_name} - {t2.get('how_to_read', 'standard regulatory structure')}.",
                    "value_ids": [],
                    "term_ids": [t1["term_id"], t2["term_id"]],
                })
                all_related = list(set((t1.get("related_term_ids") or []) + (t2.get("related_term_ids") or [])))
                if all_related:
                    blocks.append({
                        "type": "related",
                        "text": f"Related Terms to Explore: {', '.join(all_related[:5])}.",
                        "value_ids": [],
                        "term_ids": all_related[:5],
                    })
                follow_ups = [
                    f"Tell me more about {t1_name}",
                    f"Tell me more about {t2_name}",
                    "How do benchmark indices relate to these exchanges?",
                ]
            else:
                t = terms[0]
                term_id = t["term_id"]
                canonical = t["canonical_term"]

                # 1. Plain Meaning
                blocks.append({
                    "type": "text",
                    "text": f"1. Plain Meaning: {t.get('plain_meaning') or t['definition_text']}",
                    "value_ids": [],
                    "term_ids": [term_id],
                })

                # 2. Why it matters
                if t.get("why_it_matters"):
                    blocks.append({
                        "type": "text",
                        "text": f"2. Why It Matters: {t['why_it_matters']}",
                        "value_ids": [],
                        "term_ids": [term_id],
                    })

                # 3. How to read
                if t.get("how_to_read"):
                    blocks.append({
                        "type": "text",
                        "text": f"3. How to Read It: {t['how_to_read']}",
                        "value_ids": [],
                        "term_ids": [term_id],
                    })

                # 4. Worked Example
                if example_card:
                    ex_text = " ".join(example_card.reading_sentences)
                    vids = list(knowledge_pack.get("values", {}).keys())
                    blocks.append({
                        "type": "example",
                        "text": f"4. Worked Example: {ex_text}",
                        "value_ids": vids,
                        "term_ids": [term_id],
                    })

                # 5. Limitations
                if t.get("limitations"):
                    blocks.append({
                        "type": "text",
                        "text": f"5. Limitations: {t['limitations']}",
                        "value_ids": [],
                        "term_ids": [term_id],
                    })

                # 6. Related Terms
                related = t.get("related_term_ids", [])
                if related:
                    blocks.append({
                        "type": "related",
                        "text": f"6. Related Terms to Explore: {', '.join(related)}.",
                        "value_ids": [],
                        "term_ids": related,
                    })

                follow_ups = [
                    f"How does {canonical} compare to other industry measures?",
                    f"What is the historical trend for {canonical}?",
                    "Show another worked example with a different stock",
                ]
        else:
            # GENERAL mode
            blocks.append({
                "type": "text",
                "text": (
                    "This financial concept is currently under authoring in our curated statutory glossary. "
                    "In financial markets, investors analyze business fundamentals, balance sheet strength, and operational profitability "
                    "to understand the underlying health and cash-generation capability of an enterprise."
                ),
                "value_ids": [],
                "term_ids": [],
            })
            follow_ups = [
                "What is Profit After Tax (PAT)?",
                "Explain Operating EBITDA",
                "What is Debt-to-Equity Ratio?",
            ]

        return {
            "mode": mode.value,
            "blocks": blocks,
            "follow_ups": follow_ups,
            "language": detected_lang,
        }

    @classmethod
    def _build_success_response(
        cls,
        session: Session,
        request: ChatRequest,
        payload: Dict[str, Any],
        example_card: Optional[ExampleCard],
        example_options: List[ExampleOption],
        mode: ChatMode,
        intent: ChatIntent,
        source_path: str,
        model_id: str,
        detected_lang: str,
        is_pii_masked: bool,
        warnings: List[str],
        user_text: Optional[str] = None,
    ) -> ChatResponse:
        """Constructs and persists ChatResponse."""
        blocks: List[ChatBlock] = [ChatBlock.model_validate(b) for b in payload.get("blocks", [])]
        plain_text = "\n\n".join(b.text for b in blocks)
        follow_ups = payload.get("follow_ups", [])

        session_id, message_id = cls._record_chat_history(
            session=session,
            session_id=request.session_id,
            user_id=request._owner_user_id or "anonymous_learner",
            owner_user_id=request._owner_user_id,
            user_text=user_text or request.message,
            assistant_blocks=blocks,
            mode=mode,
            source_path=source_path,
            model_id=model_id,
        )

        return ChatResponse(
            session_id=session_id,
            message_id=message_id,
            mode=mode,
            intent=intent,
            blocks=blocks,
            plain_text=plain_text,
            follow_ups=follow_ups,
            language=detected_lang,
            source_path=source_path,
            model_id=model_id,
            example_card=example_card,
            example_options=example_options,
            pii_masked=is_pii_masked,
            warnings=warnings,
        )

    @classmethod
    def _record_chat_history(
        cls,
        session: Session,
        session_id: Optional[str],
        user_id: str,
        user_text: str,
        assistant_blocks: List[ChatBlock],
        mode: ChatMode,
        source_path: str,
        model_id: str,
        owner_user_id: Optional[str] = None,
    ) -> Tuple[str, str]:
        """Persists chat session and messages in database."""
        now = datetime.now(timezone.utc)
        sess_id = session_id

        # 1. Ensure Session exists
        if sess_id:
            db_session = session.scalar(select(ChatSession).where(ChatSession.id == sess_id))
            # A session id that belongs to someone else starts a new conversation instead
            if db_session is not None and db_session.owner_user_id != owner_user_id:
                db_session = None
            if not db_session:
                sess_id = str(uuid4())
                db_session = ChatSession(
                    id=sess_id, user_id=user_id, owner_user_id=owner_user_id,
                    title=user_text[:40], created_at=now, updated_at=now,
                )
                session.add(db_session)
        else:
            sess_id = str(uuid4())
            db_session = ChatSession(
                id=sess_id, user_id=user_id, owner_user_id=owner_user_id,
                title=user_text[:40], created_at=now, updated_at=now,
            )
            session.add(db_session)

        # 2. Add user message
        user_msg = ChatMessage(
            session_id=sess_id,
            role="user",
            content_json={"text": user_text},
            mode=mode.value,
            created_at=now,
        )
        session.add(user_msg)

        # 3. Add assistant message
        msg_id = str(uuid4())
        assistant_msg = ChatMessage(
            id=msg_id,
            session_id=sess_id,
            role="assistant",
            content_json={"blocks": [b.model_dump() for b in assistant_blocks]},
            mode=mode.value,
            model_id=model_id,
            source_path=source_path,
            created_at=now,
        )
        session.add(assistant_msg)
        db_session.updated_at = now
        session.commit()

        return sess_id, msg_id

    @classmethod
    def _record_unknown_term(cls, session: Session, query: str) -> None:
        """Logs unrecognized term into unknown_term triage table."""
        clean = query.strip().lower()
        if len(clean) > 255:
            clean = clean[:255]

        now = datetime.now(timezone.utc)
        record = session.scalar(select(UnknownTerm).where(UnknownTerm.term_text == clean))
        if record:
            record.count += 1
            record.last_seen_at = now
        else:
            record = UnknownTerm(
                term_text=clean,
                count=1,
                status="PENDING",
                first_seen_at=now,
                last_seen_at=now,
            )
            session.add(record)
        session.commit()

    @classmethod
    def _compute_cache_key(
        cls,
        resolved_terms: List[Any],
        stock: Optional[str],
        level: str,
        lang: str,
    ) -> str:
        term_ids = sorted([t.term_id for t in resolved_terms])
        return f"{'-'.join(term_ids)}:{stock or 'none'}:{level}:{lang}"

    @classmethod
    def _load_system_prompt(cls) -> str:
        if PROMPT_FILE.exists():
            return PROMPT_FILE.read_text(encoding="utf-8")
        return "You are a patient financial teacher. Return JSON response strictly."

    @classmethod
    def _build_llm_user_prompt(
        cls,
        knowledge_pack: Dict[str, Any],
        user_message: str,
        mode: ChatMode,
        lang: str,
    ) -> str:
        return (
            f"Mode: {mode.value}\n"
            f"Language: {lang}\n"
            f"User Question: {user_message}\n\n"
            f"Knowledge Pack (Grounding Anchor):\n"
            f"{json.dumps(knowledge_pack, indent=2, default=str)}\n\n"
            "Generate JSON matching schema strictly."
        )

    @classmethod
    def list_user_sessions(cls, session: Session, user_id: str) -> List[ChatSessionResponse]:
        """Lists chat sessions belonging to a user ordered by updated_at descending."""
        stmt = (
            select(ChatSession)
            .where(ChatSession.owner_user_id == user_id)
            .order_by(ChatSession.updated_at.desc())
        )
        sessions = session.scalars(stmt).all()
        result = []
        for s in sessions:
            msg_count = session.scalar(
                select(func.count(ChatMessage.id)).where(ChatMessage.session_id == s.id)
            ) or 0
            result.append(
                ChatSessionResponse(
                    id=s.id,
                    user_id=s.user_id,
                    title=s.title,
                    created_at=s.created_at,
                    updated_at=s.updated_at,
                    message_count=msg_count,
                )
            )
        return result

    @classmethod
    def get_session_detail(
        cls, session: Session, session_id: str, user_id: Optional[str] = None
    ) -> Optional[ChatSessionDetail]:
        """Retrieves full conversation messages for a session."""
        stmt = select(ChatSession).where(ChatSession.id == session_id)
        if user_id:
            stmt = stmt.where(ChatSession.owner_user_id == user_id)
        db_session = session.scalar(stmt)
        if not db_session:
            return None

        msgs = session.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at.asc())
        ).all()

        message_items = [
            ChatMessageItem(
                id=m.id,
                session_id=m.session_id,
                role=m.role,
                content_json=m.content_json or {},
                mode=m.mode,
                model_id=m.model_id,
                source_path=m.source_path,
                created_at=m.created_at,
            )
            for m in msgs
        ]

        return ChatSessionDetail(
            id=db_session.id,
            user_id=db_session.user_id,
            title=db_session.title,
            created_at=db_session.created_at,
            updated_at=db_session.updated_at,
            messages=message_items,
        )

    @classmethod
    def delete_session(
        cls, session: Session, session_id: str, user_id: Optional[str] = None
    ) -> bool:
        """Deletes a specific session and its associated messages."""
        stmt = select(ChatSession).where(ChatSession.id == session_id)
        if user_id:
            stmt = stmt.where(ChatSession.owner_user_id == user_id)
        db_session = session.scalar(stmt)
        if not db_session:
            return False
        session.delete(db_session)
        session.commit()
        return True

    @classmethod
    def rename_session(
        cls, session: Session, session_id: str, new_title: str, user_id: Optional[str] = None
    ) -> bool:
        """Renames a user conversation thread."""
        stmt = select(ChatSession).where(ChatSession.id == session_id)
        if user_id:
            stmt = stmt.where(ChatSession.owner_user_id == user_id)
        db_session = session.scalar(stmt)
        if not db_session:
            return False
        db_session.title = new_title.strip()
        db_session.updated_at = datetime.now(timezone.utc)
        session.commit()
        return True

    @classmethod
    def record_feedback(
        cls,
        session: Session,
        message_id: str,
        helpful: bool,
        comment: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> bool:
        """Stores learner rating on a message (only in the caller's own session when user_id is given)."""
        stmt = select(ChatMessage).where(ChatMessage.id == message_id)
        if user_id is not None:
            stmt = stmt.join(ChatSession, ChatSession.id == ChatMessage.session_id).where(
                ChatSession.owner_user_id == user_id
            )
        msg = session.scalar(stmt)
        if not msg:
            return False
        content = dict(msg.content_json or {})
        content["feedback"] = {
            "helpful": helpful,
            "comment": comment,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        msg.content_json = content
        session.commit()
        return True

    @classmethod
    def list_feedback(cls, session: Session, limit: int = 50) -> List[Dict[str, Any]]:
        """Lists feedback entries recorded for administrative quality review."""
        stmt = select(ChatMessage).order_by(ChatMessage.created_at.desc()).limit(200)
        messages = session.scalars(stmt).all()
        results = []
        for msg in messages:
            content = msg.content_json or {}
            fb = content.get("feedback")
            if fb:
                results.append({
                    "message_id": msg.id,
                    "session_id": msg.session_id,
                    "role": msg.role,
                    "mode": msg.mode,
                    "source_path": msg.source_path,
                    "model_id": msg.model_id,
                    "plain_text": content.get("plain_text", ""),
                    "helpful": fb.get("helpful", False),
                    "comment": fb.get("comment"),
                    "timestamp": fb.get("timestamp") or msg.created_at.isoformat(),
                })
        return results[:limit]

    @classmethod
    def get_usage_and_caps(cls, session: Session) -> Dict[str, Any]:
        """Returns aggregate usage statistics and configured daily caps."""
        settings = get_settings()

        total_sessions = session.scalar(select(func.count(ChatSession.id))) or 0
        total_messages = session.scalar(select(func.count(ChatMessage.id))) or 0

        groq_msgs = (
            session.scalar(select(func.count(ChatMessage.id)).where(ChatMessage.source_path == "groq")) or 0
        )
        gemini_msgs = (
            session.scalar(select(func.count(ChatMessage.id)).where(ChatMessage.source_path == "gemini")) or 0
        )
        template_msgs = (
            session.scalar(select(func.count(ChatMessage.id)).where(ChatMessage.source_path == "template")) or 0
        )

        cache_size = len(_RESPONSE_CACHE)

        return {
            "total_sessions": total_sessions,
            "total_messages": total_messages,
            "source_distribution": {
                "groq": groq_msgs,
                "gemini": gemini_msgs,
                "template": template_msgs,
            },
            "cache_entries": cache_size,
            "estimated_cache_hit_rate_pct": round((cache_size / max(total_messages, 1)) * 100, 1),
            "caps": {
                "groq_daily_request_cap": getattr(settings, "GROQ_DAILY_REQUEST_CAP", 500),
                "groq_daily_token_cap": getattr(settings, "GROQ_DAILY_TOKEN_CAP", 250000),
                "chat_per_user_per_hour": getattr(settings, "CHAT_PER_USER_PER_HOUR", 60),
                "llm_primary": getattr(settings, "LLM_PRIMARY", "groq"),
                "llm_fallback": getattr(settings, "LLM_FALLBACK", "gemini"),
            },
        }

    @classmethod
    def delete_user_sessions(cls, session: Session, user_id: str) -> int:
        """Deletes all sessions belonging to user_id."""
        stmt = select(ChatSession).where(ChatSession.owner_user_id == user_id)
        db_sessions = session.scalars(stmt).all()
        count = len(db_sessions)
        for s in db_sessions:
            session.delete(s)
        session.commit()
        return count

    @classmethod
    def list_unknown_terms(
        cls, session: Session, status_filter: Optional[str] = None, limit: int = 50
    ) -> List[UnknownTermItem]:
        """Lists unknown terms logged for triage, ordered by count descending."""
        stmt = select(UnknownTerm)
        if status_filter:
            stmt = stmt.where(UnknownTerm.status == status_filter.upper())
        stmt = stmt.order_by(UnknownTerm.count.desc(), UnknownTerm.last_seen_at.desc()).limit(limit)
        items = session.scalars(stmt).all()
        return [
            UnknownTermItem(
                id=item.id,
                term_text=item.term_text,
                count=item.count,
                status=item.status,
                first_seen_at=item.first_seen_at,
                last_seen_at=item.last_seen_at,
            )
            for item in items
        ]

    @classmethod
    def draft_unknown_term(
        cls,
        session: Session,
        unknown_term_id: str,
        reviewer_id: str = "admin",
        note: Optional[str] = None,
    ) -> Optional[GlossaryTerm]:
        """Converts an unknown term into a DRAFT glossary entry flagged for review."""
        record = session.scalar(select(UnknownTerm).where(UnknownTerm.id == unknown_term_id))
        if not record:
            return None

        # Name and slug without the learner's question words ("explain ...", "what is ...")
        from app.services.m3_learning.glossary_editing import clean_term_name

        name = clean_term_name(record.term_text) or record.term_text.strip()
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:64]
        if not slug:
            slug = f"term-{record.id[:8]}"

        existing_term = session.scalar(select(GlossaryTerm).where(GlossaryTerm.term_id == slug))
        now = datetime.now(timezone.utc)
        if not existing_term:
            existing_term = GlossaryTerm(
                term_id=slug,
                canonical_term=name[:1].upper() + name[1:],
                definition_text=f"Draft definition for {name}.",
                category=GlossaryCategory.REGULATORY,
                difficulty=GlossaryDifficulty.BEGINNER,
                plain_meaning=f"Draft explanation for {name}. Needs editorial curation.",
                why_it_matters="How this term is used in the stock market (pending review).",
                how_to_read="Neutral interpretation of values (pending review).",
                limitations="Limitations and context (pending review).",
                status=GlossaryStatus.DRAFT,
                source_refs=[],
                audit_log=[
                    {
                        "action": "DRAFTED_FROM_UNKNOWN",
                        "reviewed_by": reviewer_id,
                        "timestamp": now.isoformat(),
                        "note": note or f"Drafted from unknown term search (count: {record.count})",
                    }
                ],
                created_at=now,
                updated_at=now,
            )
            session.add(existing_term)

        record.status = "DRAFTED"
        session.commit()
        session.refresh(existing_term)
        return existing_term

