"""RegIntel Finance - Module 3 Grounded LLM Paraphrase & Verification Service (M3.3).

Optional fluency layer powered by Gemini with deterministic verification post-checks:
1. Every cited number must equal a computed number from the deterministic fact pack.
2. Every cited evidence_id must be in the supplied set (zero fabrication).
3. Formula expression must not change.
4. No banned financial advice, recommendations, or speculative claims.
5. On failure or flag off -> falls back to deterministic template explanation with 'PARAPHRASE_REJECTED' warning.
"""

from decimal import Decimal
import json
import logging
import os
from pathlib import Path
import re
from typing import Any
import yaml

from app.core.config import get_settings
from app.schemas.glossary import GlossaryTermResponse
from app.schemas.terms import (
    BoundContext,
    DifficultyExplanation,
    ParaphrasedExplanation,
    ParaphraseSegment,
    WorkedExample,
)
from app.services.llm.client_interface import LlmCallResult, LlmClient
from app.services.llm.gemini_client import GeminiClient
from app.services.market.formula_registry import FormulaDefinition

logger = logging.getLogger("regintel.m3_paraphrase")

def _resolve_config_path(rel_path: str) -> Path:
    candidates = [
        Path(__file__).resolve().parents[4] / rel_path,
        Path.cwd() / rel_path,
        Path(__file__).resolve().parents[3] / rel_path,
    ]
    for c in candidates:
        if c.exists():
            return c
    return candidates[0]

PROMPT_FILE = _resolve_config_path("prompts/term_paraphrase_v1.md")
BANNED_PHRASES_FILE = _resolve_config_path("config/banned_phrases.yaml")


def extract_numbers_from_text(text: str) -> list[Decimal]:
    """Extracts numeric financial values from text for deterministic post-check verification."""
    # Strip fiscal year mentions like 2024, 2025, FY24, FY2024
    cleaned = re.sub(r"\b202\d\b", "", text)
    cleaned = re.sub(r"\bFY\d+\b", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b\d+-(year|yr|month|mth|day)\b", "", cleaned, flags=re.IGNORECASE)
    # Strip numbered entity labels e.g. Step 1, Point 2
    cleaned = re.sub(r"\b(Corp|Peer|Company|Entity|Stock|Point|Step)\s+\d+\b", "", cleaned, flags=re.IGNORECASE)
    # Strip currency symbols and percent signs
    cleaned = cleaned.replace(",", "").replace("₹", "").replace("%", "").replace("INR", "").replace("Rs.", "")

    matches = re.findall(r"(?<![A-Za-z0-9_])[-+]?\d+(?:\.\d+)?(?![A-Za-z0-9_])", cleaned)
    numbers: list[Decimal] = []
    for m in matches:
        try:
            val = Decimal(m)
            # Filter out small integers representing bullet counts or ordinals (1, 2, 3) unless decimal present
            if val in (Decimal("1"), Decimal("2"), Decimal("3"), Decimal("4")) and "." not in m:
                continue
            numbers.append(val)
        except Exception:
            continue
    return numbers


class TermParaphraseValidator:
    """Deterministic post-check verifier enforcing zero hallucination and invariant compliance."""

    def __init__(self, banned_phrases_path: Path | None = None):
        self.banned_words: list[str] = []
        self.banned_patterns: list[re.Pattern] = []
        path = banned_phrases_path or BANNED_PHRASES_FILE
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    cfg = yaml.safe_load(f) or {}
                    self.banned_words = [str(w).lower() for w in cfg.get("banned_words", [])]
                    self.banned_patterns = [
                        re.compile(p, re.IGNORECASE) for p in cfg.get("banned_patterns", [])
                    ]
            except Exception as e:
                logger.warning("Failed to load banned phrases: %s", e)

    def validate(
        self,
        candidate_dict: dict[str, Any],
        allowed_numbers: set[Decimal],
        allowed_evidence_ids: set[str],
        expected_formula_expression: str,
        expected_term_id: str,
    ) -> list[str]:
        """Runs all deterministic post-checks. Returns list of violation messages."""
        errors: list[str] = []

        # 1. Structure Check
        segments_raw = candidate_dict.get("segments")
        if not isinstance(segments_raw, list) or len(segments_raw) == 0:
            return ["Invalid schema: 'segments' must be a non-empty list of educational passages."]

        # 2. Formula Expression Invariance
        cand_formula = str(candidate_dict.get("formula_expression", "")).strip()
        expected_clean = expected_formula_expression.strip()
        if cand_formula != expected_clean:
            errors.append(
                f"Formula invariance violated: candidate '{cand_formula}' does not match expected '{expected_clean}'."
            )

        # 3. Segment-Level Verification
        for idx, seg in enumerate(segments_raw):
            if not isinstance(seg, dict):
                errors.append(f"Segment {idx} is not a valid JSON object.")
                continue

            text_content = str(seg.get("text", ""))
            cited_ev_ids = seg.get("evidence_ids", []) or []

            # Check 3a: Fabricated Evidence IDs
            for eid in cited_ev_ids:
                if eid not in allowed_evidence_ids:
                    errors.append(f"Fabricated evidence_id cited: '{eid}'. Allowed IDs: {sorted(list(allowed_evidence_ids))}")

            # Check 3b: Number Tampering / Invented Numbers
            text_nums = extract_numbers_from_text(text_content)
            for tn in text_nums:
                matched = any(abs(tn - an) <= Decimal("0.05") for an in allowed_numbers)
                if not matched:
                    errors.append(
                        f"Number tampering / invented number detected: {tn} in '{text_content}'. "
                        f"Allowed computed numbers: {sorted(list(allowed_numbers))}"
                    )

            # Check 3c: Banned Phrases & Financial Advice
            lower_text = text_content.lower()
            for bw in self.banned_words:
                if bw in lower_text:
                    errors.append(f"Banned financial advice / speculative word detected: '{bw}' in segment {idx}.")
            for bp in self.banned_patterns:
                if bp.search(text_content):
                    errors.append(f"Banned pattern detected in segment {idx}: '{bp.pattern}'.")

        return errors


class TermParaphraseService:
    """Orchestrates Gemini explanation paraphrasing with fallback to deterministic templates."""

    def __init__(self, gemini_client: LlmClient | None = None):
        self.client = gemini_client or GeminiClient()
        self.validator = TermParaphraseValidator()

    def _load_prompt_template(self) -> str:
        if PROMPT_FILE.exists():
            try:
                return PROMPT_FILE.read_text(encoding="utf-8")
            except Exception as e:
                logger.warning("Could not read prompt template: %s", e)
        return "You are an educational financial tutor. Paraphrase the explanation without altering numbers or formulas."

    def build_template_fallback(
        self,
        term: GlossaryTermResponse,
        formula: FormulaDefinition | None,
        worked_example: WorkedExample | None,
        difficulty_explanation: DifficultyExplanation,
        rejection_reason: str | None = None,
    ) -> ParaphrasedExplanation:
        """Constructs a deterministic, 100% compliant ParaphrasedExplanation without LLM."""
        formula_expr = formula.expression if formula else (worked_example.calculation_expression if worked_example else "N/A")
        segments = [
            ParaphraseSegment(
                text=difficulty_explanation.summary,
                evidence_ids=[],
                term_id=term.term_id,
            ),
            ParaphraseSegment(
                text=difficulty_explanation.detail,
                evidence_ids=[],
                term_id=term.term_id,
            ),
        ]
        if worked_example:
            # Collect evidence IDs from inputs
            example_ev_ids: list[str] = []
            for inp in worked_example.inputs.values():
                example_ev_ids.extend(inp.evidence_ids)

            segments.append(
                ParaphraseSegment(
                    text=f"{worked_example.example_label}: {worked_example.interpretation}",
                    evidence_ids=list(set(example_ev_ids)),
                    term_id=term.term_id,
                )
            )

        return ParaphrasedExplanation(
            level=difficulty_explanation.level,
            segments=segments,
            formula_expression=formula_expr,
            source="template_fallback" if rejection_reason else "deterministic_only",
            is_verified=False if rejection_reason else True,
            rejection_reason=rejection_reason,
        )

    async def paraphrase_explanation(
        self,
        term: GlossaryTermResponse,
        formula: FormulaDefinition | None,
        bound_context: BoundContext,
        worked_example: WorkedExample | None,
        difficulty_explanation: DifficultyExplanation,
        learner_level: str,
    ) -> tuple[ParaphrasedExplanation, list[str]]:
        """Invokes Gemini to generate an educational paraphrase, validates it, or falls back on failure."""
        warnings: list[str] = []
        formula_expr = formula.expression if formula else (worked_example.calculation_expression if worked_example else "N/A")

        # 1. Collect Allowed Numbers
        allowed_numbers: set[Decimal] = {Decimal("100.00"), Decimal("100"), Decimal("0.00"), Decimal("0"), Decimal("1.00"), Decimal("1")}
        if worked_example:
            for inp in worked_example.inputs.values():
                allowed_numbers.add(inp.value)
                allowed_numbers.add(abs(inp.value))
            if worked_example.result_value is not None:
                allowed_numbers.add(worked_example.result_value)
                allowed_numbers.add(abs(worked_example.result_value))
        if bound_context.clicked_value is not None:
            allowed_numbers.add(bound_context.clicked_value)
            allowed_numbers.add(abs(bound_context.clicked_value))

        # 2. Collect Allowed Evidence IDs
        allowed_evidence_ids: set[str] = set()
        if worked_example:
            for inp in worked_example.inputs.values():
                allowed_evidence_ids.update(inp.evidence_ids)
        for s_ref in (term.source_refs or []):
            if hasattr(s_ref, "evidence_id") and s_ref.evidence_id:
                allowed_evidence_ids.add(s_ref.evidence_id)

        # 3. Assemble Grounded Prompt
        system_prompt = self._load_prompt_template()
        inputs_summary = ""
        if worked_example:
            inputs_summary = "\n".join([f"  - {k}: {inp.value} {inp.unit}" for k, inp in worked_example.inputs.items()])

        user_prompt = (
            f"Financial Term: {term.canonical_term} (ID: {term.term_id})\n"
            f"Learner Proficiency Level: {learner_level.upper()}\n"
            f"Approved Definition: {term.definition_text}\n"
            f"Approved Formula Expression: {formula_expr}\n"
            f"Formula LaTeX: {formula.latex_expression if formula else 'N/A'}\n"
            f"Computed Numbers Available:\n{inputs_summary}\n"
            f"Calculated Result: {worked_example.result_value if worked_example else 'N/A'} {worked_example.result_unit if worked_example else ''}\n"
            f"Permitted Evidence IDs: {list(allowed_evidence_ids)}\n"
            f"Deterministic Baseline Text:\n{difficulty_explanation.summary}\n{difficulty_explanation.detail}\n"
            f"Interpretation: {worked_example.interpretation if worked_example else ''}\n\n"
            f"Generate a clear, fluent educational explanation formatted strictly as JSON with 'formula_expression' and 'segments'."
        )

        # 4. Call Gemini
        try:
            llm_res: LlmCallResult = await self.client.generate_json(
                prompt=user_prompt,
                system_prompt=system_prompt,
                temperature=0.1,
                max_tokens=2048,
            )
            candidate_dict = llm_res.parsed_json or json.loads(llm_res.raw_text)
        except Exception as e:
            logger.warning("Gemini paraphrase call failed: %s. Falling back to deterministic template.", e)
            reason = f"Gemini API failure: {str(e)}"
            fallback = self.build_template_fallback(
                term=term,
                formula=formula,
                worked_example=worked_example,
                difficulty_explanation=difficulty_explanation,
                rejection_reason=reason,
            )
            warnings.append(f"PARAPHRASE_REJECTED: {reason}")
            return fallback, warnings

        # 5. Deterministic Post-Checks
        violations = self.validator.validate(
            candidate_dict=candidate_dict,
            allowed_numbers=allowed_numbers,
            allowed_evidence_ids=allowed_evidence_ids,
            expected_formula_expression=formula_expr,
            expected_term_id=term.term_id,
        )

        if violations:
            first_err = violations[0]
            logger.warning("Gemini paraphrase rejected by post-checks: %s", violations)
            fallback = self.build_template_fallback(
                term=term,
                formula=formula,
                worked_example=worked_example,
                difficulty_explanation=difficulty_explanation,
                rejection_reason=first_err,
            )
            warnings.append(f"PARAPHRASE_REJECTED: {first_err}")
            return fallback, warnings

        # 6. Accepted Paraphrase
        segments = [
            ParaphraseSegment(
                text=str(s.get("text", "")),
                evidence_ids=list(s.get("evidence_ids", []) or []),
                term_id=s.get("term_id") or term.term_id,
            )
            for s in candidate_dict.get("segments", [])
        ]

        accepted = ParaphrasedExplanation(
            level=learner_level,
            segments=segments,
            formula_expression=formula_expr,
            source="gemini_paraphrase",
            is_verified=True,
            rejection_reason=None,
        )
        return accepted, warnings
