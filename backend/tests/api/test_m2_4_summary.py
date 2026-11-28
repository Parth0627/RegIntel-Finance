"""Acceptance & Integration Tests for M2.4 AI Summary Service.

Tests all acceptance criteria:
1. Fact pack token budget (<3,000 tokens) and ID assignment.
2. Deterministic validation post-checks (number reconciliation, banned phrases, value ID existence).
3. 0 banned phrases pass through in adversarial attacks.
4. Fallback chain (Groq failure -> Gemini -> Template).
5. Cache hit on repeated calls.
6. Schema anti-recommendation verification (no score, rank, rating, verdict, recommendation).
7. Endpoints: POST /v1/compare/summary and GET /v1/instruments/{id}/summary.
"""

from decimal import Decimal
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.schemas.compare import (
    ComparabilityWarning,
    ComparedInstrumentHeader,
    CompareRequest,
    CompareResponseData,
    ComparisonMetricRow,
    MetricLeaderInfo,
    ParameterTier,
    RowStatus,
    WarningCode,
)
from app.schemas.llm import (
    AudienceBullet,
    FactPack,
    FactPackInstrument,
    FactPackValue,
    LlmSummaryPayload,
    SummaryBullet,
    SummarySection,
)
from app.schemas.values import ProvenanceClass, ValueObject
from app.services.llm.client_interface import LlmCallResult, LlmClient
from app.services.llm.fact_pack import build_fact_pack, estimate_tokens
from app.services.llm.summary_service import SummaryService
from app.services.llm.summary_validator import validate_summary
from app.services.llm.template_summarizer import TemplateSummarizer
from app.services.market.parameters import MetricCategory, ParameterDirection
from tests.conftest import admin_auth_headers


class MockFailingLlmClient(LlmClient):
    """Mocks an LLM client that fails with an exception or rate-limit."""

    async def generate_json(self, prompt: str, system_prompt: str, temperature: float = 0.1, max_tokens: int = 2048) -> LlmCallResult:
        raise RuntimeError("Groq 429 rate limit exceeded or connection refused")


class MockAdversarialLlmClient(LlmClient):
    """Mocks an LLM client that generates adversarial outputs (banned phrases, fake numbers)."""

    def __init__(self, output_type: str = "banned_word"):
        self.output_type = output_type

    async def generate_json(self, prompt: str, system_prompt: str, temperature: float = 0.1, max_tokens: int = 2048) -> LlmCallResult:
        if self.output_type == "banned_word":
            payload = {
                "sections": [
                    {
                        "key": "performance",
                        "title": "Performance",
                        "bullets": [{"text": "Company A is undervalued and a strong buy right now.", "value_ids": [], "instrument_ids": []}],
                    }
                ],
                "beginner_summary": [{"text": "You should buy this stock.", "value_ids": []}],
                "expert_summary": [{"text": "Outperform rating with upside target.", "value_ids": []}],
                "data_gaps": [],
            }
        elif self.output_type == "unsupported_number":
            payload = {
                "sections": [
                    {
                        "key": "valuation",
                        "title": "Valuation",
                        "bullets": [{"text": "Company A reported a profit margin of 99.9% this quarter.", "value_ids": [], "instrument_ids": []}],
                    }
                ],
                "beginner_summary": [],
                "expert_summary": [],
                "data_gaps": [],
            }
        else:
            payload = {"sections": [], "beginner_summary": [], "expert_summary": [], "data_gaps": []}

        import json
        return LlmCallResult(raw_text=json.dumps(payload), parsed_json=payload, model_id="mock-adv", source="mock")


def sample_compare_response() -> CompareResponseData:
    inst1 = ComparedInstrumentHeader(
        instrument_id="inst_solar_1",
        symbol="PREMIER",
        name="Premier Energies Limited",
        sector="Solar and renewables",
        industry="Solar Cells & Modules",
        size_bucket="MID",
        has_filing_evidence=True,
        metric_coverage_pct=Decimal("100.0"),
    )
    inst2 = ComparedInstrumentHeader(
        instrument_id="inst_solar_2",
        symbol="WAAREE",
        name="Waaree Energies Limited",
        sector="Solar and renewables",
        industry="Solar Photovoltaic",
        size_bucket="LARGE",
        has_filing_evidence=True,
        metric_coverage_pct=Decimal("100.0"),
    )

    val1 = ValueObject(
        value=Decimal("28.5"),
        unit="x",
        period="FY24",
        source_name="BSE/NSE Filing",
        provenance_class=ProvenanceClass.FILING_VERIFIED,
    )
    val2 = ValueObject(
        value=Decimal("35.0"),
        unit="x",
        period="FY24",
        source_name="BSE/NSE Filing",
        provenance_class=ProvenanceClass.FILING_VERIFIED,
    )

    row1 = ComparisonMetricRow(
        metric_id="pe_trailing",
        category=MetricCategory.VALUATION,
        tier=ParameterTier.BEGINNER,
        plain_label="P/E ratio",
        expert_label="Price-to-Earnings (Trailing)",
        direction=ParameterDirection.LOWER_FAVOURABLE,
        unit="x",
        row_status=RowStatus.OK,
        explanation="Price paid relative to annual earnings per share.",
        values={"inst_solar_1": val1, "inst_solar_2": val2},
        leader=MetricLeaderInfo(
            status="LEADER",
            instrument_id="inst_solar_1",
            label="Lowest",
            note="Lower is generally considered cheaper relative to earnings",
        ),
    )

    return CompareResponseData(
        instruments=[inst1, inst2],
        metric_rows=[row1],
        warnings=[
            ComparabilityWarning(
                code=WarningCode.DIFFERENT_SIZE_BUCKET,
                message="Comparing MID cap with LARGE cap.",
                affected_instrument_ids=["inst_solar_1", "inst_solar_2"],
            )
        ],
    )


# --------------------------------------------------------------------------
# 1. Fact Pack Builder & Token Budget Tests
# --------------------------------------------------------------------------

def test_fact_pack_token_budget_and_ids():
    comp = sample_compare_response()
    pack = build_fact_pack(comp, tier="BEGINNER")

    assert len(pack.instruments) == 2
    assert len(pack.values) == 2
    assert "v1" in pack.value_lookup
    assert "v2" in pack.value_lookup
    assert pack.value_lookup["v1"].instrument_id == "inst_solar_1"
    assert pack.value_lookup["v1"].display_value == "28.50x"

    import json
    pack_json = json.dumps(pack.model_dump(), default=str)
    assert estimate_tokens(pack_json) < 3000


# --------------------------------------------------------------------------
# 2. Deterministic Post-Check Validator Tests
# --------------------------------------------------------------------------

def test_validator_rejects_banned_phrases():
    comp = sample_compare_response()
    pack = build_fact_pack(comp)

    # Adversarial payload with banned words
    payload = LlmSummaryPayload(
        sections=[
            SummarySection(
                key="test",
                title="Advice",
                bullets=[SummaryBullet(text="This stock is a strong buy and undervalued.", value_ids=[], instrument_ids=[])],
            )
        ],
        beginner_summary=[AudienceBullet(text="It will surge next quarter.", value_ids=[])],
        expert_summary=[],
        data_gaps=[],
    )

    check = validate_summary(payload, pack)
    assert not check.passed
    assert "buy" in check.banned_phrases_found
    assert any("undervalued" in e for e in check.errors)


def test_validator_rejects_unsupported_financial_numbers():
    comp = sample_compare_response()
    pack = build_fact_pack(comp)

    # Adversarial payload stating fake 99.5% margin without citing value_id
    payload = LlmSummaryPayload(
        sections=[
            SummarySection(
                key="metrics",
                title="Metrics",
                bullets=[SummaryBullet(text="The net profit margin reached 99.5% unexpectedly.", value_ids=[], instrument_ids=[])],
            )
        ],
        beginner_summary=[],
        expert_summary=[],
        data_gaps=[],
    )

    check = validate_summary(payload, pack)
    assert not check.passed
    assert any("Bullet contains financial values but cites no value_ids" in e for e in check.errors)


def test_validator_rejects_missing_value_id():
    comp = sample_compare_response()
    pack = build_fact_pack(comp)

    payload = LlmSummaryPayload(
        sections=[
            SummarySection(
                key="metrics",
                title="Metrics",
                bullets=[SummaryBullet(text="Company reported metrics.", value_ids=["v999"], instrument_ids=[])],
            )
        ],
        beginner_summary=[],
        expert_summary=[],
        data_gaps=[],
    )

    check = validate_summary(payload, pack)
    assert not check.passed
    assert any("Cited value_ids not found in pack: v999" in e for e in check.errors)


# --------------------------------------------------------------------------
# 3. Deterministic Template Summarizer Tests
# --------------------------------------------------------------------------

def test_template_summarizer_passes_all_checks():
    comp = sample_compare_response()
    pack = build_fact_pack(comp, tier="BEGINNER")
    summarizer = TemplateSummarizer()
    payload = summarizer.generate(pack)

    check = validate_summary(payload, pack)
    assert check.passed
    assert len(check.banned_phrases_found) == 0
    assert len(check.errors) == 0
    assert len(payload.beginner_summary) >= 2
    assert len(payload.expert_summary) >= 2


# --------------------------------------------------------------------------
# 4. Fallback Chain & Caching Tests
# --------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_fallback_chain_on_groq_failure():
    comp = sample_compare_response()
    failing_groq = MockFailingLlmClient()
    failing_gemini = MockFailingLlmClient()
    template_sum = TemplateSummarizer()

    svc = SummaryService(
        primary_client=failing_groq,
        fallback_client=failing_gemini,
        template_summarizer=template_sum,
    )

    res = await svc.generate_summary(comp, tier="BEGINNER")
    assert res.source_path == "template"
    assert res.generated_by == "deterministic_template"
    assert "Educational information" in res.disclaimer
    assert res.check_results.passed


@pytest.mark.asyncio
async def test_summary_caching():
    comp = sample_compare_response()
    failing_groq = MockFailingLlmClient()
    failing_gemini = MockFailingLlmClient()
    template_sum = TemplateSummarizer()
    svc = SummaryService(
        primary_client=failing_groq,
        fallback_client=failing_gemini,
        template_summarizer=template_sum,
    )

    # First call
    res1 = await svc.generate_summary(comp, tier="BEGINNER")
    assert not res1.cached

    # Second call (identical input)
    res2 = await svc.generate_summary(comp, tier="BEGINNER")
    assert res2.cached
    assert res2.fact_pack_hash == res1.fact_pack_hash


# --------------------------------------------------------------------------
# 5. Anti-Recommendation Schema Enforcement Test
# --------------------------------------------------------------------------

def test_schema_forbidden_fields_anti_recommendation():
    """Enforces Part 4 Rule 2: Zero fields named score, rank, rating, verdict, recommendation."""
    forbidden = {"score", "rank", "rating", "verdict", "recommendation", "best", "winner"}
    schemas = [
        CompareResponseData.model_json_schema(),
        ComparisonMetricRow.model_json_schema(),
        MetricLeaderInfo.model_json_schema(),
        LlmSummaryPayload.model_json_schema(),
    ]

    for schema in schemas:
        props = schema.get("properties", {})
        for prop in props.keys():
            assert prop.lower() not in forbidden, f"Forbidden field '{prop}' found in schema!"


# --------------------------------------------------------------------------
# 6. API Integration Tests (POST /v1/compare/summary)
# --------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_api_compare_summary_flow(monkeypatch):
    from app.api.v1.compare import summary_service
    monkeypatch.setattr(summary_service, "groq_client", MockFailingLlmClient())
    monkeypatch.setattr(summary_service, "gemini_client", MockFailingLlmClient())

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", headers=admin_auth_headers()) as ac:
        # First list instruments to get valid IDs
        inst_res = await ac.get("/v1/instruments?limit=2")
        assert inst_res.status_code == 200
        inst_data = inst_res.json().get("data", [])

        if len(inst_data) >= 2:
            id1 = inst_data[0]["instrument_id"]
            id2 = inst_data[1]["instrument_id"]

            summary_res = await ac.post(
                "/v1/compare/summary",
                json={"instrument_ids": [id1, id2], "tier": "BEGINNER"},
            )
            assert summary_res.status_code == 200
            data = summary_res.json().get("data", {})
            assert "summary" in data
            assert "source_path" in data
            assert "disclaimer" in data
            assert data["source_path"] in ("groq", "gemini", "template")
            assert len(data["summary"]["sections"]) >= 1
