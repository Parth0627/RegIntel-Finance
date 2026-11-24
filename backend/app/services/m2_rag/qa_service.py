"""Orchestration service for Module 2.5: Filing Q&A (Graph-Augmented RAG)."""

import asyncio
from datetime import datetime, timezone
import hashlib
import json
import logging
import os
import time
from typing import Any
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import Entity
from app.models.filings import Company, Document, DocumentVersion
from app.models.validation import Evidence, Fact
from app.schemas.chat import (
    AblationMode,
    ChatCitation,
    ChatQueryRequest,
    ChatQueryResponseData,
    ChatRoute,
    RelatedEntity,
    TraceInfo,
)
from app.services.llm.gemini_client import GeminiClient
from app.services.llm.groq_client import GroqClient
from app.services.m1_ingestion.embedding_service import BGESmallEmbeddingService
from app.services.m2_rag.company_resolver import (
    ResolvedCompany,
    extract_period_and_basis,
    resolve_companies,
)
from app.services.m2_rag.retriever import HybridRetriever, RetrievedItem
from app.services.m2_rag.router import classify_route
from app.services.m2_rag.validator import validate_qa_output

logger = logging.getLogger(__name__)

PROMPT_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
    "prompts",
    "qa_v1.md",
)


class FilingQAService:
    """End-to-end service for evidence-grounded corporate filing Q&A."""

    def __init__(
        self,
        retriever: HybridRetriever | None = None,
        groq_client: GroqClient | None = None,
        gemini_client: GeminiClient | None = None,
    ):
        self.settings = get_settings()
        self.retriever = retriever or HybridRetriever(BGESmallEmbeddingService(use_fallback=True))
        self.groq_client = groq_client or GroqClient()
        self.gemini_client = gemini_client or GeminiClient()
        self._cache: dict[str, tuple[float, ChatQueryResponseData]] = {}
        self._cache_ttl = 3600  # 1 hour
        self._user_call_counts: dict[str, list[float]] = {}
        self._hourly_user_limit = 50
        self._system_prompt: str | None = None

    def _load_prompt(self) -> str:
        if self._system_prompt is None:
            if os.path.exists(PROMPT_FILE):
                with open(PROMPT_FILE, "r", encoding="utf-8") as f:
                    self._system_prompt = f.read()
            else:
                self._system_prompt = (
                    "You are a neutral regulatory research assistant. "
                    "Answer strictly from the provided Evidence Pack."
                )
        return self._system_prompt

    def _check_rate_limit(self, user_id: str) -> bool:
        now = time.time()
        calls = self._user_call_counts.get(user_id, [])
        valid_calls = [c for c in calls if now - c < 3600]
        self._user_call_counts[user_id] = valid_calls
        if len(valid_calls) >= self._hourly_user_limit:
            return False
        valid_calls.append(now)
        return True

    async def execute_query(
        self,
        session: Session,
        req: ChatQueryRequest,
        user_id: str = "default_user",
    ) -> ChatQueryResponseData:
        start_time = time.time()

        # 1. Check Rate Limit
        if not self._check_rate_limit(user_id):
            return ChatQueryResponseData(
                route=ChatRoute.UNANSWERABLE,
                answer="Rate limit exceeded. Please wait before submitting more queries.",
                warnings=[{"code": "RATE_LIMIT_EXCEEDED", "message": "Hourly query allowance reached."}],
                trace=TraceInfo(
                    route=ChatRoute.UNANSWERABLE.value,
                    model_id="none",
                    latency_ms=(time.time() - start_time) * 1000,
                    ablation_mode=req.ablation_mode.value,
                ),
            )

        # 2. Check Cache
        cache_key = hashlib.sha256(
            f"{req.question}_{req.company_ids}_{req.filters}_{req.ablation_mode}".encode("utf-8")
        ).hexdigest()
        if cache_key in self._cache:
            ts, cached_resp = self._cache[cache_key]
            if time.time() - ts < self._cache_ttl:
                return cached_resp

        # 3. Resolve Companies & Explicit Filters
        companies = resolve_companies(session, req.question, req.company_ids)
        auto_filters = extract_period_and_basis(req.question)
        merged_filters = {
            "period": (req.filters.period if req.filters and req.filters.period else auto_filters.get("period")),
            "basis": (req.filters.basis if req.filters and req.filters.basis else auto_filters.get("basis")),
            "doc_type": (req.filters.doc_type if req.filters and req.filters.doc_type else auto_filters.get("doc_type")),
        }

        # 4. Routing
        route = classify_route(req.question, companies)

        # ---------------- ROUTE A: ADVICE OR PREDICTION ----------------
        if route == ChatRoute.ADVICE_OR_PREDICTION:
            resp = ChatQueryResponseData(
                route=ChatRoute.ADVICE_OR_PREDICTION,
                answer=(
                    "In compliance with SEBI educational guidelines and platform policy, RegIntel Finance "
                    "does not provide investment advice, buy/sell recommendations, price targets, or forward-looking forecasts. "
                    "You can objectively evaluate historical filings and financials on our comparison tool: /compare."
                ),
                citations=[],
                suggested_followups=[
                    "What was the revenue and profit trend in the last 3 fiscal years?",
                    "What are the primary risk factors disclosed in the DRHP?",
                ],
                trace=TraceInfo(
                    route=ChatRoute.ADVICE_OR_PREDICTION.value,
                    model_id="deterministic_guard",
                    latency_ms=(time.time() - start_time) * 1000,
                    ablation_mode=req.ablation_mode.value,
                ),
            )
            self._cache[cache_key] = (time.time(), resp)
            return resp

        # ---------------- ROUTE B: NOT COVERED ----------------
        if route == ChatRoute.NOT_COVERED:
            comp_names = ", ".join(c.canonical_name for c in companies) if companies else "The requested company"
            symbol_slug = f"?symbols={companies[0].symbol}" if companies and companies[0].symbol else ""
            resp = ChatQueryResponseData(
                route=ChatRoute.NOT_COVERED,
                answer=(
                    f"Filing evidence is currently ingested only for covered SEBI DRHP/RHP companies (~20 companies). "
                    f"{comp_names} does not currently have ingested regulatory filings. "
                    f"Market data and historical price performance can be explored on the comparison tool: /compare{symbol_slug}."
                ),
                citations=[],
                warnings=[{
                    "code": "OUT_OF_COVERAGE",
                    "message": f"{comp_names} is outside the covered SEBI filing corpus.",
                }],
                trace=TraceInfo(
                    route=ChatRoute.NOT_COVERED.value,
                    model_id="deterministic_coverage_gate",
                    latency_ms=(time.time() - start_time) * 1000,
                    ablation_mode=req.ablation_mode.value,
                ),
            )
            self._cache[cache_key] = (time.time(), resp)
            return resp

        # ---------------- ROUTE C: RELATION ----------------
        if route == ChatRoute.RELATION:
            resp = await self._handle_relation_query(session, req, companies, start_time)
            self._cache[cache_key] = (time.time(), resp)
            return resp

        # ---------------- ROUTE D: NUMERIC ----------------
        if route == ChatRoute.NUMERIC:
            resp = await self._handle_numeric_query(session, req, companies, merged_filters, start_time)
            self._cache[cache_key] = (time.time(), resp)
            return resp

        # ---------------- ROUTE E: UNANSWERABLE ----------------
        if route == ChatRoute.UNANSWERABLE:
            resp = ChatQueryResponseData(
                route=ChatRoute.UNANSWERABLE,
                answer="We could not map this query to any verified SEBI corporate filing disclosures. Please specify a covered company name.",
                citations=[],
                trace=TraceInfo(
                    route=ChatRoute.UNANSWERABLE.value,
                    model_id="deterministic_router",
                    latency_ms=(time.time() - start_time) * 1000,
                    ablation_mode=req.ablation_mode.value,
                ),
            )
            return resp

        # ---------------- ROUTE F: NARRATIVE (Hybrid RAG) ----------------
        resp = await self._handle_narrative_query(session, req, companies, merged_filters, start_time)
        self._cache[cache_key] = (time.time(), resp)
        return resp

    async def _handle_relation_query(
        self,
        session: Session,
        req: ChatQueryRequest,
        companies: list[ResolvedCompany],
        start_time: float,
    ) -> ChatQueryResponseData:
        """Handle corporate structure & relational queries directly from verified graph facts."""
        entity_ids = [c.entity_id for c in companies if c.entity_id]
        if not entity_ids:
            # Fall back to narrative if no entity ID found
            return await self._handle_narrative_query(session, req, companies, {}, start_time)

        # Look for relational facts: SUBSIDIARY_OF, PROMOTER_OF
        facts = session.query(Fact).filter(
            ((Fact.subject_entity_id.in_(entity_ids)) | (Fact.object_entity_id.in_(entity_ids)))
            & (Fact.relation_type.in_(["SUBSIDIARY_OF", "PROMOTER_OF", "DIRECTOR_OF"]))
        ).all()

        if not facts:
            return ChatQueryResponseData(
                route=ChatRoute.RELATION,
                answer=f"No corporate relationships or subsidiaries were found in the accepted filing graph for {companies[0].canonical_name}.",
                citations=[],
                trace=TraceInfo(
                    route=ChatRoute.RELATION.value,
                    model_id="knowledge_graph_engine",
                    latency_ms=(time.time() - start_time) * 1000,
                    ablation_mode=req.ablation_mode.value,
                ),
            )

        citations: list[ChatCitation] = []
        related_entities: list[RelatedEntity] = []
        lines: list[str] = []

        main_company_name = companies[0].canonical_name

        for f in facts:
            # Determine relationship
            subj = session.query(Entity).filter(Entity.entity_id == f.subject_entity_id).first()
            obj = session.query(Entity).filter(Entity.entity_id == f.object_entity_id).first()
            subj_name = subj.canonical_name if subj else "Unknown Entity"
            obj_name = obj.canonical_name if obj else "Unknown Entity"

            ev = f.evidence_items[0] if f.evidence_items else None
            doc_id = None
            if ev:
                ver = session.query(DocumentVersion).filter(DocumentVersion.version_id == ev.version_id).first()
                doc_id = ver.document_id if ver else None
                citations.append(
                    ChatCitation(
                        evidence_id=ev.evidence_id,
                        document_id=doc_id,
                        version_id=ev.version_id,
                        page_number=ev.page,
                        quote=ev.quote,
                        section_title=ev.section_path or "Corporate History and Certain Corporate Matters",
                        url=f"/v1/documents/{doc_id}/pdf#page={ev.page}" if doc_id else None,
                    )
                )

            if f.relation_type == "SUBSIDIARY_OF":
                if obj and obj.entity_id in entity_ids:
                    # subj is subsidiary of obj
                    lines.append(f"- **{subj_name}** is a subsidiary of {obj_name}.")
                    related_entities.append(
                        RelatedEntity(entity_id=subj.entity_id, canonical_name=subj_name, relation_type="SUBSIDIARY")
                    )
            elif f.relation_type == "PROMOTER_OF":
                if obj and obj.entity_id in entity_ids:
                    # subj is promoter of obj
                    lines.append(f"- **{subj_name}** is a promoter of {obj_name}.")
                    related_entities.append(
                        RelatedEntity(entity_id=subj.entity_id, canonical_name=subj_name, relation_type="PROMOTER")
                    )

        answer_text = (
            f"Based on verified disclosures in the SEBI filing for {main_company_name}, "
            f"the following corporate relationships are established:\n" + "\n".join(lines)
        )

        return ChatQueryResponseData(
            route=ChatRoute.RELATION,
            answer=answer_text,
            citations=citations,
            related_entities=related_entities,
            suggested_followups=[
                f"What was {main_company_name}'s revenue in FY2024?",
                f"What are the major business activities of {main_company_name}?",
            ],
            trace=TraceInfo(
                route=ChatRoute.RELATION.value,
                model_id="knowledge_graph_engine",
                latency_ms=(time.time() - start_time) * 1000,
                ablation_mode=req.ablation_mode.value,
            ),
        )

    async def _handle_numeric_query(
        self,
        session: Session,
        req: ChatQueryRequest,
        companies: list[ResolvedCompany],
        filters: dict[str, str | None],
        start_time: float,
    ) -> ChatQueryResponseData:
        """Handle financial/numeric queries strictly from verified filing facts."""
        entity_ids = [c.entity_id for c in companies if c.entity_id]
        if not entity_ids:
            return await self._handle_narrative_query(session, req, companies, filters, start_time)

        # Match numeric relations
        q_lower = req.question.lower()
        target_relations: list[str] = []
        if "revenue" in q_lower or "turnover" in q_lower:
            target_relations.append("REVENUE_FROM_OPERATIONS")
        if "profit" in q_lower or "pat" in q_lower:
            target_relations.append("PAT_NET_PROFIT")

        if not target_relations:
            target_relations = ["REVENUE_FROM_OPERATIONS", "PAT_NET_PROFIT"]

        stmt = session.query(Fact).filter(
            Fact.subject_entity_id.in_(entity_ids),
            Fact.relation_type.in_(target_relations),
        )
        if filters.get("period"):
            stmt = stmt.filter(Fact.period == filters["period"])

        facts = stmt.all()
        if not facts:
            # Fall back to narrative retrieval
            return await self._handle_narrative_query(session, req, companies, filters, start_time)

        citations: list[ChatCitation] = []
        lines: list[str] = []
        main_company_name = companies[0].canonical_name

        for f in facts:
            ev = f.evidence_items[0] if f.evidence_items else None
            doc_id = None
            if ev:
                ver = session.query(DocumentVersion).filter(DocumentVersion.version_id == ev.version_id).first()
                doc_id = ver.document_id if ver else None
                citations.append(
                    ChatCitation(
                        evidence_id=ev.evidence_id,
                        document_id=doc_id,
                        version_id=ev.version_id,
                        page_number=ev.page,
                        quote=ev.quote,
                        section_title=ev.section_path or "Financial Statements",
                        url=f"/v1/documents/{doc_id}/pdf#page={ev.page}" if doc_id else None,
                    )
                )

            rel_display = f.relation_type.replace("_", " ").title()
            val_display = f"₹{f.value_numeric:,.2f} Cr" if f.value_numeric is not None else "N/A"
            period_display = f"for {f.period}" if f.period else ""
            lines.append(f"- **{rel_display}** {period_display}: {val_display} (Consolidated, FILING_VERIFIED)")

        answer_text = (
            f"According to verified financial statements in the SEBI filing for {main_company_name}:\n"
            + "\n".join(lines)
        )

        return ChatQueryResponseData(
            route=ChatRoute.NUMERIC,
            answer=answer_text,
            citations=citations,
            suggested_followups=[
                f"Who are the promoters of {main_company_name}?",
                f"What are the subsidiaries of {main_company_name}?",
            ],
            trace=TraceInfo(
                route=ChatRoute.NUMERIC.value,
                model_id="verified_fact_engine",
                latency_ms=(time.time() - start_time) * 1000,
                ablation_mode=req.ablation_mode.value,
            ),
        )

    async def _handle_narrative_query(
        self,
        session: Session,
        req: ChatQueryRequest,
        companies: list[ResolvedCompany],
        filters: dict[str, str | None],
        start_time: float,
    ) -> ChatQueryResponseData:
        """Handle narrative RAG queries through retriever, LLM generation, and deterministic checks."""
        # 1. Retrieve evidence
        retrieved = self.retriever.retrieve(
            session=session,
            question=req.question,
            companies=companies,
            filters=filters,
            ablation_mode=req.ablation_mode,
            top_k=6,
        )

        if not retrieved:
            return ChatQueryResponseData(
                route=ChatRoute.UNANSWERABLE,
                answer="No relevant filing evidence could be found for this question in the ingested documents.",
                citations=[],
                trace=TraceInfo(
                    route=ChatRoute.UNANSWERABLE.value,
                    model_id="none",
                    latency_ms=(time.time() - start_time) * 1000,
                    ablation_mode=req.ablation_mode.value,
                ),
            )

        # 2. Build short ID mapping (e1, e2...)
        id_map: dict[str, str] = {}
        evidence_pack_payload: list[dict[str, Any]] = []
        for idx, item in enumerate(retrieved, start=1):
            short_id = f"e{idx}"
            id_map[short_id] = item.evidence_id
            evidence_pack_payload.append({
                "id": short_id,
                "page": item.page,
                "section": item.section_title,
                "quote": item.quote,
            })

        system_prompt = self._load_prompt()
        user_prompt = (
            f"QUESTION: {req.question}\n\n"
            f"EVIDENCE PACK:\n{json.dumps(evidence_pack_payload, indent=2)}\n\n"
            f"Generate the verified answer JSON matching the schema now:"
        )

        # 3. LLM Generation with 1-Retry Loop
        model_id = self.settings.GROQ_MODEL
        tokens_used = 0
        parsed_payload: dict[str, Any] | None = None
        generation_succeeded = False

        # Attempt 1: Groq
        try:
            res = await self.groq_client.generate_json(user_prompt, system_prompt)
            tokens_used += res.total_tokens
            if res.parsed_json:
                check = validate_qa_output(res.parsed_json, retrieved, id_map)
                if check.is_valid:
                    parsed_payload = res.parsed_json
                    generation_succeeded = True
                else:
                    logger.warning("Attempt 1 validation failed: %s. Retrying once.", check.errors)
                    # Retry with error feedback
                    retry_prompt = (
                        f"{user_prompt}\n\n"
                        f"PREVIOUS ATTEMPT FAILED VALIDATION CHECKS:\n"
                        f"{json.dumps(check.errors)}\n"
                        f"Please rectify all citation IDs and ensure every claim/number is strictly in the cited quotes."
                    )
                    res_retry = await self.groq_client.generate_json(retry_prompt, system_prompt)
                    tokens_used += res_retry.total_tokens
                    if res_retry.parsed_json:
                        check2 = validate_qa_output(res_retry.parsed_json, retrieved, id_map)
                        if check2.is_valid:
                            parsed_payload = res_retry.parsed_json
                            generation_succeeded = True
        except Exception as exc:
            logger.warning("Groq generation failed (%s). Attempting Gemini fallback.", exc)
            try:
                g_res = await self.gemini_client.generate_json(user_prompt, system_prompt)
                tokens_used += g_res.total_tokens
                if g_res.parsed_json:
                    check_g = validate_qa_output(g_res.parsed_json, retrieved, id_map)
                    if check_g.is_valid:
                        parsed_payload = g_res.parsed_json
                        generation_succeeded = True
                        model_id = self.settings.GEMINI_MODEL
            except Exception as g_exc:
                logger.error("Gemini fallback also failed: %s", g_exc)

        # 4. If generation failed or rejected: Abstain with nearest evidence
        if not generation_succeeded or not parsed_payload:
            nearest = retrieved[0]
            answer_text = (
                f"The available regulatory disclosures do not contain a sufficiently verified direct answer. "
                f"Nearest relevant excerpt from page {nearest.page}: \"{nearest.quote}\""
            )
            citations = [
                ChatCitation(
                    evidence_id=nearest.evidence_id,
                    document_id=nearest.document_id,
                    version_id=nearest.version_id,
                    page_number=nearest.page,
                    quote=nearest.quote,
                    section_title=nearest.section_title,
                    url=f"/v1/documents/{nearest.document_id}/pdf#page={nearest.page}" if nearest.document_id else None,
                )
            ]
            return ChatQueryResponseData(
                route=ChatRoute.NARRATIVE,
                answer=answer_text,
                citations=citations,
                warnings=[{"code": "ABSTAINED_UNCERTAIN", "message": "Factual verification check triggered abstention."}],
                trace=TraceInfo(
                    route=ChatRoute.NARRATIVE.value,
                    model_id=model_id,
                    tokens=tokens_used,
                    latency_ms=(time.time() - start_time) * 1000,
                    ablation_mode=req.ablation_mode.value,
                ),
            )

        # 5. Format valid response
        answer_text = parsed_payload.get("direct_answer", "")
        claims = parsed_payload.get("claims", [])
        if claims:
            claims_text = "\n".join(f"- {c.get('text', '')}" for c in claims)
            if claims_text.strip():
                answer_text += f"\n\n**Disclosed Details:**\n{claims_text}"

        # Collect cited evidence items
        cited_short_ids: set[str] = set()
        for c in claims:
            for eid in c.get("evidence_ids", []):
                cited_short_ids.add(eid)

        if not cited_short_ids:
            cited_short_ids = {"e1"}

        citations = []
        for sid in cited_short_ids:
            internal_id = id_map.get(sid)
            item = next((it for it in retrieved if it.evidence_id == internal_id), None)
            if item:
                citations.append(
                    ChatCitation(
                        evidence_id=item.evidence_id,
                        document_id=item.document_id,
                        version_id=item.version_id,
                        page_number=item.page,
                        quote=item.quote,
                        section_title=item.section_title,
                        url=f"/v1/documents/{item.document_id}/pdf#page={item.page}" if item.document_id else None,
                    )
                )

        return ChatQueryResponseData(
            route=ChatRoute.NARRATIVE,
            answer=answer_text,
            citations=citations,
            trace=TraceInfo(
                route=ChatRoute.NARRATIVE.value,
                model_id=model_id,
                tokens=tokens_used,
                latency_ms=(time.time() - start_time) * 1000,
                ablation_mode=req.ablation_mode.value,
            ),
        )
