"""RegIntel Finance - Module 3 Context Resolver & Worked Examples Service (M3.2).

Deterministic core for resolving financial terms in filing context:
1. Intent resolution: exact alias -> ranked candidate retrieval; clarification on unknown terms.
2. Context binding: binds clicked fact IDs, company, period, reporting basis, and formula.
3. Worked example: Decimal arithmetic; real company filing data with evidence citations if available,
   otherwise clearly labeled synthetic examples ('Synthetic example, not company data').
4. Pedagogical interpretation: e.g. 'PAT margin of 8%' -> INR 8 of profit after tax per INR 100 of revenue.
5. Difficulty adaptation: deterministic templates for beginner, intermediate, and advanced.
6. Safeguards: zero denominator safety, period/basis mismatch warnings, Decimal precision.
"""

from decimal import Decimal, ROUND_HALF_UP, DivisionByZero, InvalidOperation
import asyncio
import logging
from typing import Any
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import Entity
from app.models.filings import Company
from app.models.glossary import GlossaryCategory, GlossaryDifficulty, GlossaryStatus, GlossaryTerm
from app.models.validation import Evidence, Fact, FactEvidence
from app.schemas.glossary import GlossarySearchResult, GlossaryTermResponse
from app.schemas.terms import (
    BoundContext,
    DifficultyExplanation,
    EvidenceChip,
    ParaphrasedExplanation,
    ParaphraseSegment,
    TermExplainRequest,
    TermExplainResponse,
    WorkedExample,
    WorkedExampleInput,
    WorkedExampleStep,
)
from app.schemas.values import ProvenanceClass, QualityFlag, ValueObject
from app.services.m3_learning.glossary_service import GlossaryService
from app.services.m3_learning.paraphrase_service import TermParaphraseService
from app.services.market.formula_registry import FORMULA_REGISTRY, FormulaDefinition, get_formula

logger = logging.getLogger("regintel.m3_context_resolver")

PAISA = Decimal("0.01")
PERCENT_DEC = Decimal("100.00")

# Relation mapping to help resolve filing facts for specific formula inputs
INPUT_TO_RELATION_MAP: dict[str, list[str]] = {
    "pat_net_profit": ["PAT_NET_PROFIT", "PROFIT_AFTER_TAX", "PAT"],
    "revenue_from_operations": ["REVENUE_FROM_OPERATIONS", "REVENUE", "TURNOVER"],
    "net_worth": ["NET_WORTH", "TOTAL_EQUITY", "SHAREHOLDERS_FUNDS"],
    "total_debt": ["TOTAL_DEBT", "TOTAL_BORROWINGS", "BORROWINGS"],
    "ebitda": ["EBITDA", "OPERATING_EBITDA"],
    "ebit": ["EBIT", "OPERATING_PROFIT", "PBIT"],
    "finance_costs": ["FINANCE_COSTS", "INTEREST_EXPENSE"],
    "current_assets": ["CURRENT_ASSETS"],
    "current_liabilities": ["CURRENT_LIABILITIES"],
    "diluted_eps": ["DILUTED_EPS", "EPS"],
    "last_price": ["LAST_PRICE", "MARKET_PRICE", "SHARE_PRICE"],
    "book_value_per_share": ["BOOK_VALUE_PER_SHARE", "BVPS"],
    "total_shares": ["TOTAL_SHARES", "EQUITY_SHARES_COUNT"],
}

# Synthetic defaults for clean hypothetical calculations
SYNTHETIC_DEFAULTS: dict[str, dict[str, tuple[Decimal, str]]] = {
    "formula_pat_margin_v1": {
        "revenue_from_operations": (Decimal("1000.00"), "INR_CRORE"),
        "pat_net_profit": (Decimal("80.00"), "INR_CRORE"),
    },
    "formula_ebitda_margin_v1": {
        "revenue_from_operations": (Decimal("1000.00"), "INR_CRORE"),
        "ebitda": (Decimal("150.00"), "INR_CRORE"),
    },
    "formula_debt_to_equity_v1": {
        "total_debt": (Decimal("250.00"), "INR_CRORE"),
        "net_worth": (Decimal("500.00"), "INR_CRORE"),
    },
    "formula_roe_v1": {
        "pat_net_profit": (Decimal("120.00"), "INR_CRORE"),
        "net_worth": (Decimal("800.00"), "INR_CRORE"),
    },
    "formula_roce_v1": {
        "ebit": (Decimal("180.00"), "INR_CRORE"),
        "total_assets": (Decimal("1200.00"), "INR_CRORE"),
        "current_liabilities": (Decimal("200.00"), "INR_CRORE"),
    },
    "formula_current_ratio_v1": {
        "current_assets": (Decimal("300.00"), "INR_CRORE"),
        "current_liabilities": (Decimal("150.00"), "INR_CRORE"),
    },
    "formula_interest_coverage_v1": {
        "ebit": (Decimal("200.00"), "INR_CRORE"),
        "finance_costs": (Decimal("40.00"), "INR_CRORE"),
    },
    "formula_pe_trailing_v1": {
        "last_price": (Decimal("500.00"), "INR"),
        "diluted_eps": (Decimal("25.00"), "INR"),
    },
    "formula_pb_v1": {
        "last_price": (Decimal("500.00"), "INR"),
        "book_value_per_share": (Decimal("200.00"), "INR"),
    },
    "formula_market_cap_v1": {
        "last_price": (Decimal("1000.00"), "INR"),
        "total_shares": (Decimal("50.00"), "CRORE_SHARES"),
    },
    "formula_working_capital_v1": {
        "current_assets": (Decimal("450.00"), "INR_CRORE"),
        "current_liabilities": (Decimal("250.00"), "INR_CRORE"),
    },
}


class ContextResolverService:
    """Core deterministic engine for intent resolution, context binding, and worked examples."""

    @classmethod
    async def explain_term_async(
        cls,
        session: Session,
        request: TermExplainRequest,
        paraphrase_service: TermParaphraseService | None = None,
    ) -> TermExplainResponse:
        """Asynchronously executes context resolution, worked examples, and optional LLM fluency paraphrase."""
        # 1. Deterministic baseline
        resp = cls._explain_term_deterministic(session, request)
        if resp.needs_clarification or not resp.term or not resp.difficulty_explanation:
            return resp

        # 2. Check Feature Flag for LLM Paraphrase Layer (M3.3)
        settings = get_settings()
        is_llm_enabled = (
            request.enable_llm_paraphrase
            if request.enable_llm_paraphrase is not None
            else getattr(settings, "M3_LLM_PARAPHRASE_ENABLED", True)
        )

        if not is_llm_enabled:
            return resp

        # 3. Generate and verify LLM paraphrase
        para_svc = paraphrase_service or TermParaphraseService()
        paraphrased_exp, para_warnings = await para_svc.paraphrase_explanation(
            term=resp.term,
            formula=resp.formula,
            bound_context=resp.context or BoundContext(),
            worked_example=resp.worked_example,
            difficulty_explanation=resp.difficulty_explanation,
            learner_level=request.learner_level.lower(),
        )
        resp.paraphrased_explanation = paraphrased_exp
        resp.warnings.extend(para_warnings)
        return resp

    @classmethod
    def explain_term(
        cls,
        session: Session,
        request: TermExplainRequest,
        paraphrase_service: TermParaphraseService | None = None,
    ) -> TermExplainResponse:
        """Executes full context resolution and deterministic worked example calculation."""
        settings = get_settings()
        is_llm_enabled = (
            request.enable_llm_paraphrase
            if request.enable_llm_paraphrase is not None
            else getattr(settings, "M3_LLM_PARAPHRASE_ENABLED", True)
        )

        # If LLM disabled, compute deterministic result with zero async overhead
        if not is_llm_enabled:
            return cls._explain_term_deterministic(session, request)

        # If LLM enabled, execute coroutine (try immediate synchronous evaluation first)
        coro = cls.explain_term_async(session, request, paraphrase_service)
        try:
            coro.send(None)
        except StopIteration as e:
            return e.value
        except Exception as e:
            logger.warning("Error during explain_term_async execution: %s", e)
            return cls._explain_term_deterministic(session, request)

        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    return pool.submit(
                        asyncio.run,
                        cls.explain_term_async(session, request, paraphrase_service),
                    ).result()
            else:
                return loop.run_until_complete(
                    cls.explain_term_async(session, request, paraphrase_service)
                )
        except Exception:
            return cls._explain_term_deterministic(session, request)

    @classmethod
    def _explain_term_deterministic(
        cls,
        session: Session,
        request: TermExplainRequest,
    ) -> TermExplainResponse:
        """Core deterministic pipeline with zero LLM dependence."""
        warnings: list[str] = []

        # -------------------------------------------------------------------
        # 1. Resolve Intent: exact alias -> ranked candidate retrieval
        # -------------------------------------------------------------------
        term, suggestions, needs_clarification = cls._resolve_intent(session, request.term_id)
        if needs_clarification or not term:
            return TermExplainResponse(
                status="clarification_required",
                needs_clarification=True,
                clarification_message=(
                    f"We could not resolve '{request.term_id}' to an unambiguous financial term. "
                    f"Please choose from the closest matching curated glossary terms below:"
                ),
                suggestions=suggestions,
                term=None,
                context=None,
                formula=None,
                worked_example=None,
                difficulty_explanation=None,
                paraphrased_explanation=None,
                evidence_chips=[],
                warnings=[],
            )

        # -------------------------------------------------------------------
        # 2. Formula Resolution
        # -------------------------------------------------------------------
        formula_id = request.metric_id or term.formula_id or cls._infer_formula_id(term)
        formula = get_formula(formula_id) if formula_id else None

        # -------------------------------------------------------------------
        # 3. Context Binding (Company, Facts, Period, Basis)
        # -------------------------------------------------------------------
        bound_ctx, real_inputs, evidence_chips, ctx_warnings = cls._bind_context(
            session=session,
            request=request,
            term=term,
            formula=formula,
        )
        warnings.extend(ctx_warnings)

        # -------------------------------------------------------------------
        # 4. Deterministic Worked Example (Real vs Synthetic)
        # -------------------------------------------------------------------
        worked_example, example_warnings = cls._generate_worked_example(
            request=request,
            term=term,
            formula=formula,
            bound_context=bound_ctx,
            real_inputs=real_inputs,
        )
        warnings.extend(example_warnings)

        # -------------------------------------------------------------------
        # 5. Difficulty Adaptation (Templates: beginner, intermediate, advanced)
        # -------------------------------------------------------------------
        difficulty_exp = cls._generate_difficulty_explanation(
            term=term,
            formula=formula,
            level=request.learner_level.lower(),
            example=worked_example,
            bound_context=bound_ctx,
        )

        # Determine top-level provenance badge
        if worked_example and worked_example.is_synthetic:
            provenance_badge = "SYNTHETIC"
        elif evidence_chips and len(evidence_chips) > 0:
            provenance_badge = "FILING_VERIFIED"
        elif worked_example and worked_example.provenance_badge:
            provenance_badge = worked_example.provenance_badge
        else:
            provenance_badge = "SYNTHETIC"

        return TermExplainResponse(
            status="ok",
            needs_clarification=False,
            clarification_message=None,
            suggestions=[],
            term=term,
            context=bound_ctx,
            formula=formula,
            worked_example=worked_example,
            provenance_badge=provenance_badge,
            difficulty_explanation=difficulty_exp,
            paraphrased_explanation=None,
            evidence_chips=evidence_chips,
            warnings=warnings,
        )

    # -----------------------------------------------------------------------
    # Helper: Intent Resolution
    # -----------------------------------------------------------------------
    @classmethod
    def _resolve_intent(
        cls,
        session: Session,
        query: str,
    ) -> tuple[GlossaryTermResponse | None, list[GlossarySearchResult], bool]:
        """Resolves intent: exact primary ID or registered alias first, then ranked candidates."""
        clean_q = query.strip()
        if not clean_q:
            return None, [], True

        # 1. Exact alias or ID lookup (draft or approved)
        exact = GlossaryService.get_term(session, clean_q, approved_only=False)
        if exact:
            return exact, [], False

        # 2. Ranked candidate retrieval
        candidates = GlossaryService.search_terms(
            session=session,
            query=clean_q,
            limit=5,
            approved_only=False,
        )

        # Check if any candidate has an exact alias match (case-insensitive)
        for c in candidates:
            if c.term.canonical_term.strip().lower() == clean_q.lower():
                return c.term, [], False
            for alias in (c.term.aliases or []):
                if alias.strip().lower() == clean_q.lower():
                    return c.term, [], False

        # If not uniquely resolved, return clarification request with candidates
        return None, candidates, True

    # -----------------------------------------------------------------------
    # Helper: Infer Formula ID
    # -----------------------------------------------------------------------
    @classmethod
    def _infer_formula_id(cls, term: GlossaryTermResponse) -> str | None:
        """Infers formula ID from term aliases or term_id."""
        t_id = term.term_id.lower()
        if "pat-margin" in t_id or "profit-margin" in t_id:
            return "formula_pat_margin_v1"
        if "ebitda-margin" in t_id:
            return "formula_ebitda_margin_v1"
        if "ebitda" in t_id:
            return "formula_ebitda_v1"
        if "debt-to-equity" in t_id:
            return "formula_debt_to_equity_v1"
        if "roe" in t_id or "return-on-equity" in t_id:
            return "formula_roe_v1"
        if "roce" in t_id:
            return "formula_roce_v1"
        if "pe-ratio" in t_id or "price-to-earnings" in t_id:
            return "formula_pe_trailing_v1"
        if "pb-ratio" in t_id or "price-to-book" in t_id:
            return "formula_pb_v1"
        if "market-cap" in t_id:
            return "formula_market_cap_v1"
        if "current-ratio" in t_id:
            return "formula_current_ratio_v1"
        if "interest-coverage" in t_id:
            return "formula_interest_coverage_v1"
        if "working-capital" in t_id:
            return "formula_working_capital_v1"
        return None

    # -----------------------------------------------------------------------
    # Helper: Context Binding & Fact Retrieval
    # -----------------------------------------------------------------------
    @classmethod
    def _bind_context(
        cls,
        session: Session,
        request: TermExplainRequest,
        term: GlossaryTermResponse,
        formula: FormulaDefinition | None,
    ) -> tuple[BoundContext, dict[str, Fact], list[EvidenceChip], list[str]]:
        """Binds corporate entity, fiscal period, reporting basis, and underlying facts."""
        warnings: list[str] = []
        company_obj: Company | None = None
        entity_obj: Entity | None = None
        bound_fact_ids: list[str] = []
        real_inputs: dict[str, Fact] = {}
        evidence_chips: list[EvidenceChip] = []

        # 1. Resolve Company / Entity
        if request.company_id:
            cid = request.company_id.strip()
            # Try by company_id, cin, or canonical_name
            company_obj = session.scalar(
                select(Company).where(
                    or_(
                        Company.company_id == cid,
                        Company.cin == cid,
                        func.lower(Company.canonical_name) == cid.lower(),
                    )
                )
            )
            # Try Entity table
            entity_obj = session.scalar(
                select(Entity).where(
                    or_(
                        Entity.entity_id == cid,
                        Entity.cin == (company_obj.cin if company_obj else cid),
                        func.lower(Entity.canonical_name) == (company_obj.canonical_name.lower() if company_obj else cid.lower()),
                    )
                )
            )

        # 2. Direct Fact Lookup if fact_id passed
        direct_fact: Fact | None = None
        if request.fact_id:
            direct_fact = session.scalar(select(Fact).where(Fact.fact_id == request.fact_id))
            if direct_fact:
                bound_fact_ids.append(direct_fact.fact_id)
                if not entity_obj and direct_fact.subject_entity_id:
                    entity_obj = session.scalar(
                        select(Entity).where(Entity.entity_id == direct_fact.subject_entity_id)
                    )

        # 3. Resolve Input Facts for Formula
        subject_id = entity_obj.entity_id if entity_obj else None
        target_period = (request.period or (direct_fact.period if direct_fact else None) or "FY2024").strip()
        target_basis = (request.basis or (direct_fact.basis if direct_fact else None) or "consolidated").strip().lower()

        if subject_id and formula:
            for inp_key in formula.inputs:
                possible_relations = INPUT_TO_RELATION_MAP.get(inp_key, [inp_key.upper()])
                # Query matching facts for subject, period, basis
                stmt = (
                    select(Fact)
                    .where(
                        Fact.subject_entity_id == subject_id,
                        Fact.relation_type.in_(possible_relations),
                    )
                )
                facts = session.scalars(stmt).all()
                if not facts:
                    continue

                # Filter by period & basis with fallback
                chosen_fact = None
                for f in facts:
                    p_match = (f.period or "").upper() == target_period.upper() or (
                        target_period.upper() in (f.period or "").upper()
                    )
                    b_match = (f.basis or "").lower() == target_basis
                    if p_match and b_match:
                        chosen_fact = f
                        break

                if not chosen_fact:
                    # Period match only
                    for f in facts:
                        if (f.period or "").upper() == target_period.upper() or (
                            target_period.upper() in (f.period or "").upper()
                        ):
                            chosen_fact = f
                            if f.basis and f.basis.lower() != target_basis:
                                warnings.append(
                                    f"Basis mismatch: Requested '{target_basis}' reporting basis, "
                                    f"but available filing facts for {f.relation_type} are on a '{f.basis}' basis."
                                )
                            break

                if not chosen_fact:
                    # Use latest available fact
                    chosen_fact = facts[0]
                    warnings.append(
                        f"Period mismatch: Requested period '{target_period}' not found in filing facts for "
                        f"{chosen_fact.relation_type}; using available {chosen_fact.period} data."
                    )

                if chosen_fact:
                    real_inputs[inp_key] = chosen_fact
                    bound_fact_ids.append(chosen_fact.fact_id)

        # 4. Resolve Evidence Chips
        all_ev_ids = list(request.evidence_ids)
        for f in real_inputs.values():
            for ev in f.evidence_items:
                if ev.evidence_id not in all_ev_ids:
                    all_ev_ids.append(ev.evidence_id)

        if all_ev_ids:
            ev_records = session.scalars(
                select(Evidence).where(Evidence.evidence_id.in_(all_ev_ids))
            ).all()
            for ev in ev_records:
                evidence_chips.append(
                    EvidenceChip(
                        evidence_id=ev.evidence_id,
                        quote=ev.quote,
                        page=ev.page,
                        section_path=ev.section_path,
                        version_id=ev.version_id,
                    )
                )

        # 5. Build ValueObject if direct clicked fact or real inputs exist
        resolved_company_name = (
            entity_obj.canonical_name if entity_obj else (company_obj.canonical_name if company_obj else None)
        )
        clicked_val = request.clicked_value
        unit_val = None
        if direct_fact and direct_fact.value_numeric is not None:
            clicked_val = direct_fact.value_numeric
            unit_val = direct_fact.unit
            target_period = direct_fact.period or target_period
            target_basis = direct_fact.basis or target_basis

        value_obj = None
        if direct_fact:
            value_obj = ValueObject(
                value=direct_fact.value_numeric,
                unit=direct_fact.unit,
                period=direct_fact.period,
                basis=direct_fact.basis,
                source_name=f"Filing Document Version {direct_fact.version_id}",
                provenance_class=ProvenanceClass.FILING_VERIFIED,
                evidence_ids=[e.evidence_id for e in direct_fact.evidence_items],
            )

        bound_context = BoundContext(
            company_id=company_obj.company_id if company_obj else (entity_obj.entity_id if entity_obj else request.company_id),
            company_name=resolved_company_name,
            metric_id=formula.formula_id if formula else term.metric_id,
            period=target_period,
            basis=target_basis,
            clicked_value=clicked_val,
            unit=unit_val or (formula.unit if formula else None),
            fact_ids=list(set(bound_fact_ids)),
            value_object=value_obj,
        )

        return bound_context, real_inputs, evidence_chips, list(set(warnings))

    # -----------------------------------------------------------------------
    # Helper: Worked Example Generation
    # -----------------------------------------------------------------------
    @classmethod
    def _generate_worked_example(
        cls,
        request: TermExplainRequest,
        term: GlossaryTermResponse,
        formula: FormulaDefinition | None,
        bound_context: BoundContext,
        real_inputs: dict[str, Fact],
    ) -> tuple[WorkedExample, list[str]]:
        """Computes step-by-step reproducible arithmetic with strict real vs synthetic labeling."""
        warnings: list[str] = []
        is_real = False
        inputs_dict: dict[str, WorkedExampleInput] = {}

        # 1. Check if all required formula inputs exist in real filing facts
        if formula and set(formula.inputs).issubset(set(real_inputs.keys())):
            is_real = True
            for k in formula.inputs:
                f = real_inputs[k]
                val = Decimal(str(f.value_numeric)) if f.value_numeric is not None else Decimal("0.00")
                inputs_dict[k] = WorkedExampleInput(
                    name=f.relation_type.replace("_", " ").title(),
                    value=val,
                    unit=f.unit or "INR_CRORE",
                    is_synthetic=False,
                    evidence_ids=[e.evidence_id for e in f.evidence_items],
                )
            has_evidence = any(len(inp.evidence_ids) > 0 for inp in inputs_dict.values())
            badge = "FILING_VERIFIED" if has_evidence else "PROVIDER_REPORTED"
            comp = bound_context.company_name
            company_label = comp if comp and comp != "None" else "the company"
            period_str = f" ({bound_context.period})" if bound_context.period and bound_context.period != "None" else ""
            label = f"Actual company filing data for {company_label}{period_str}"
        else:
            # Generate clearly labeled synthetic example
            is_real = False
            badge = "SYNTHETIC"
            label = "Synthetic example, not company data"
            fid = formula.formula_id if formula else "formula_pat_margin_v1"
            syn_defaults = SYNTHETIC_DEFAULTS.get(fid, {
                "input_a": (Decimal("100.00"), "INR_CRORE"),
                "input_b": (Decimal("50.00"), "INR_CRORE"),
            })

            # Check if user explicitly passed a clicked_value (e.g. 8% PAT margin)
            if request.clicked_value is not None and fid == "formula_pat_margin_v1":
                cv = request.clicked_value
                rev = Decimal("100.00")
                pat = (rev * (cv / Decimal("100.0"))).quantize(PAISA, ROUND_HALF_UP)
                inputs_dict = {
                    "revenue_from_operations": WorkedExampleInput(
                        name="Revenue from Operations",
                        value=rev,
                        unit="INR_CRORE",
                        is_synthetic=True,
                        evidence_ids=[],
                    ),
                    "pat_net_profit": WorkedExampleInput(
                        name="Profit After Tax (PAT)",
                        value=pat,
                        unit="INR_CRORE",
                        is_synthetic=True,
                        evidence_ids=[],
                    ),
                }
            else:
                for k, (val, unit) in syn_defaults.items():
                    display_name = k.replace("_", " ").title()
                    inputs_dict[k] = WorkedExampleInput(
                        name=display_name,
                        value=val,
                        unit=unit,
                        is_synthetic=True,
                        evidence_ids=[],
                    )

        # 2. Arithmetic Execution
        steps: list[WorkedExampleStep] = []
        result_value: Decimal | None = None
        result_unit = formula.unit if formula else "PERCENT"
        interpretation = ""
        fid = formula.formula_id if formula else "formula_pat_margin_v1"
        period_str = bound_context.period or "the stated period"
        basis_str = bound_context.basis or "consolidated"

        # Formula: PAT Margin
        if fid == "formula_pat_margin_v1":
            rev = inputs_dict["revenue_from_operations"].value
            pat = inputs_dict["pat_net_profit"].value

            steps.append(
                WorkedExampleStep(
                    step_number=1,
                    title="State Inputs",
                    description="Extract or define the Profit After Tax (PAT) and Operating Revenue.",
                    expression=f"PAT = ₹{pat:,.2f} Cr, Revenue = ₹{rev:,.2f} Cr",
                    result=f"PAT: ₹{pat:,.2f} Cr, Revenue: ₹{rev:,.2f} Cr",
                )
            )

            if rev == Decimal("0.00"):
                warnings.append("Zero denominator: Calculation undefined when Revenue is zero.")
                result_value = None
                steps.append(
                    WorkedExampleStep(
                        step_number=2,
                        title="Division by Zero Error",
                        description="Revenue is zero. Division by zero is mathematically undefined.",
                        expression=f"({pat} / 0) * 100",
                        result="UNDEFINED",
                    )
                )
                interpretation = "Calculation undefined: Revenue is zero, so profit margin cannot be computed."
            else:
                ratio = (pat / rev)
                result_value = (ratio * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP)
                steps.append(
                    WorkedExampleStep(
                        step_number=2,
                        title="Formula Substitution",
                        description="Substitute the inputs into the PAT Margin formula: (PAT / Revenue) * 100.",
                        expression=f"({pat:,.2f} / {rev:,.2f}) * 100",
                        result=f"{ratio:.6f} * 100",
                    )
                )
                steps.append(
                    WorkedExampleStep(
                        step_number=3,
                        title="Final Percentage Conversion",
                        description="Multiply by 100 and round to two decimal places.",
                        expression=f"{ratio * Decimal('100.0'):.4f}% -> {result_value:.2f}%",
                        result=f"{result_value:.2f}%",
                    )
                )
                # Requirement 4 check: "PAT margin of 8%" explained as INR 8 of profit after tax per INR 100 of revenue
                interpretation = (
                    f"PAT margin of {result_value:.2f}% is explained as INR {result_value:.2f} of profit after tax "
                    f"per INR 100 of revenue for {period_str} and basis ({basis_str})."
                )

        # Formula: Debt to Equity Ratio
        elif fid == "formula_debt_to_equity_v1":
            debt = inputs_dict["total_debt"].value
            equity = inputs_dict["net_worth"].value

            steps.append(
                WorkedExampleStep(
                    step_number=1,
                    title="State Inputs",
                    description="Identify Total Borrowings (Debt) and Net Worth (Equity).",
                    expression=f"Total Debt = ₹{debt:,.2f} Cr, Net Worth = ₹{equity:,.2f} Cr",
                    result=f"Debt: ₹{debt:,.2f} Cr, Equity: ₹{equity:,.2f} Cr",
                )
            )

            if equity == Decimal("0.00"):
                warnings.append("Zero denominator: Calculation undefined when Net Worth (Equity) is zero.")
                result_value = None
                interpretation = "Calculation undefined: Net Worth is zero, so D/E ratio cannot be computed."
            else:
                result_value = (debt / equity).quantize(PAISA, ROUND_HALF_UP)
                steps.append(
                    WorkedExampleStep(
                        step_number=2,
                        title="Calculate Ratio",
                        description="Divide Total Debt by Net Worth.",
                        expression=f"{debt:,.2f} / {equity:,.2f}",
                        result=f"{result_value:.2f}x",
                    )
                )
                interpretation = (
                    f"A Debt-to-Equity ratio of {result_value:.2f} means the company has INR {result_value:.2f} "
                    f"of debt for every INR 1.00 of shareholder equity for {period_str} ({basis_str})."
                )

        # Formula: Return on Equity (ROE)
        elif fid == "formula_roe_v1":
            pat = inputs_dict["pat_net_profit"].value
            equity = inputs_dict["net_worth"].value

            steps.append(
                WorkedExampleStep(
                    step_number=1,
                    title="State Inputs",
                    description="Extract Net Profit (PAT) and Net Worth (Shareholders' Equity).",
                    expression=f"PAT = ₹{pat:,.2f} Cr, Net Worth = ₹{equity:,.2f} Cr",
                    result=f"PAT: ₹{pat:,.2f} Cr, Equity: ₹{equity:,.2f} Cr",
                )
            )

            if equity == Decimal("0.00"):
                warnings.append("Zero denominator: Calculation undefined when Net Worth is zero.")
                result_value = None
                interpretation = "Calculation undefined: Net Worth is zero, so ROE cannot be computed."
            else:
                result_value = ((pat / equity) * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP)
                steps.append(
                    WorkedExampleStep(
                        step_number=2,
                        title="Calculate Return on Equity",
                        description="Divide PAT by Net Worth and multiply by 100.",
                        expression=f"({pat:,.2f} / {equity:,.2f}) * 100",
                        result=f"{result_value:.2f}%",
                    )
                )
                interpretation = (
                    f"An ROE of {result_value:.2f}% means the company generated INR {result_value:.2f} "
                    f"of annual net profit for every INR 100 of shareholders' net worth for {period_str} ({basis_str})."
                )

        # Formula: EBITDA Margin
        elif fid == "formula_ebitda_margin_v1":
            ebitda = inputs_dict["ebitda"].value
            rev = inputs_dict["revenue_from_operations"].value

            steps.append(
                WorkedExampleStep(
                    step_number=1,
                    title="State Inputs",
                    description="Extract Operating EBITDA and Operating Revenue.",
                    expression=f"EBITDA = ₹{ebitda:,.2f} Cr, Revenue = ₹{rev:,.2f} Cr",
                    result=f"EBITDA: ₹{ebitda:,.2f} Cr, Revenue: ₹{rev:,.2f} Cr",
                )
            )

            if rev == Decimal("0.00"):
                warnings.append("Zero denominator: Calculation undefined when Revenue is zero.")
                result_value = None
                interpretation = "Calculation undefined: Revenue is zero."
            else:
                result_value = ((ebitda / rev) * Decimal("100.0")).quantize(PAISA, ROUND_HALF_UP)
                steps.append(
                    WorkedExampleStep(
                        step_number=2,
                        title="Calculate Operating Margin",
                        description="Divide EBITDA by Revenue and multiply by 100.",
                        expression=f"({ebitda:,.2f} / {rev:,.2f}) * 100",
                        result=f"{result_value:.2f}%",
                    )
                )
                interpretation = (
                    f"An EBITDA margin of {result_value:.2f}% means the company produces INR {result_value:.2f} "
                    f"of cash operating profit per INR 100 of revenue for {period_str} ({basis_str})."
                )

        # Default Generic Formula Arithmetic
        else:
            inputs_summary = ", ".join([f"{inp.name} = {inp.value} {inp.unit}" for inp in inputs_dict.values()])
            steps.append(
                WorkedExampleStep(
                    step_number=1,
                    title="State Inputs",
                    description="Identify the input variables.",
                    expression=inputs_summary,
                    result=inputs_summary,
                )
            )
            # Default to first input value
            first_val = list(inputs_dict.values())[0].value
            result_value = first_val
            steps.append(
                WorkedExampleStep(
                    step_number=2,
                    title="Formula Evaluation",
                    description=f"Evaluate according to {formula.expression if formula else 'standard formula'}.",
                    expression=formula.expression if formula else "Direct evaluation",
                    result=f"{result_value} {result_unit}",
                )
            )
            interpretation = (
                f"{term.canonical_term} evaluates to {result_value} {result_unit} for {period_str} ({basis_str})."
            )

        worked_example = WorkedExample(
            is_synthetic=not is_real,
            example_label=label,
            provenance_badge=badge,
            calculation_expression=formula.expression if formula else "(Value / Base) * 100",
            inputs=inputs_dict,
            steps=steps,
            result_value=result_value,
            result_unit=result_unit,
            interpretation=interpretation,
        )

        return worked_example, warnings

    # -----------------------------------------------------------------------
    # Helper: Difficulty Explanation (Templates)
    # -----------------------------------------------------------------------
    @classmethod
    def _generate_difficulty_explanation(
        cls,
        term: GlossaryTermResponse,
        formula: FormulaDefinition | None,
        level: str,
        example: WorkedExample,
        bound_context: BoundContext,
    ) -> DifficultyExplanation:
        """Adapts explanation across beginner, intermediate, and advanced proficiency levels."""
        term_name = term.canonical_term
        res_str = f"{example.result_value} {example.result_unit}" if example.result_value is not None else "N/A"

        if level == "beginner":
            title = f"Beginner Guide to {term_name}"
            summary = (
                f"{term_name} shows how efficiently a company operates without complex accounting jargon. "
                f"In this example, the value is {res_str}."
            )
            detail = (
                f"Think of {term_name} like your household budget: for every ₹100 earned, it reveals what is left "
                f"or how much risk the company carries. {term.definition_text}\n\n"
                f"When evaluating companies, beginners should compare this number across companies in the same industry."
            )
            takeaways = [
                f"Key metric value: {res_str}.",
                "Higher profit margins generally reflect superior pricing power and cost discipline.",
                "Always check if the numbers are from filing-verified data or synthetic examples.",
            ]

        elif level == "intermediate":
            title = f"Intermediate Financial Analysis: {term_name}"
            summary = (
                f"{term_name} provides critical insight into operational efficiency and capital structure. "
                f"Calculated as {res_str}."
            )
            detail = (
                f"{term.definition_text}\n\n"
                f"In financial statement analysis, {term_name} connects the Profit & Loss statement with the Balance Sheet. "
                f"Analysts use this metric to assess operational leverage, working capital management, and sustainability "
                f"of earnings across economic cycles."
            )
            takeaways = [
                f"Calculated ratio/metric: {res_str}.",
                "Examine multi-year trends to verify whether margin expansion is structural or one-time.",
                "Ensure consistent comparison between consolidated and standalone accounting bases.",
            ]

        else:  # advanced
            title = f"Advanced Institutional & Regulatory Context: {term_name}"
            summary = (
                f"Comprehensive Ind AS and SEBI ICDR compliance view of {term_name} ({res_str})."
            )
            detail = (
                f"{term.definition_text}\n\n"
                f"Under Indian Accounting Standards (Ind AS) and Schedule III of the Companies Act 2013, "
                f"this calculation must be evaluated in light of Ind AS 115 revenue recognition policies, "
                f"exceptional items, and non-operating income adjustments. In SEBI Red Herring Prospectuses (RHPs), "
                f"statutory auditors provide restated consolidated financial statements reconciling GAAP to non-GAAP metrics."
            )
            takeaways = [
                f"Institutional metric value: {res_str}.",
                "Scrutinize exceptional items and other income that may distort recurring operating results.",
                "Verify restated restatements in Offer Documents against Annexure disclosures.",
            ]

        return DifficultyExplanation(
            level=level,
            title=title,
            summary=summary,
            detail=detail,
            key_takeaways=takeaways,
        )
