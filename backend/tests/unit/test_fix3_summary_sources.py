"""Fix 3: summary source markers resolve to stored values; no generated or external links.

Offline: no LLM calls, no network. Uses in-memory data and the recorded fact-pack fixtures.
"""

from __future__ import annotations

import glob
import json
import re
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.schemas.compare import (
    ComparedInstrumentHeader,
    CompareResponseData,
    ComparisonMetricRow,
    ParameterTier,
    RowStatus,
)
from app.schemas.llm import (
    AudienceBullet,
    FactPack,
    LlmSummaryPayload,
    SimpleTakeaway,
    SummaryBullet,
    SummarySection,
)
from app.schemas.values import ProvenanceClass, QualityFlag, ValueObject
from app.services.llm.fact_pack import build_fact_pack
from app.services.llm.summary_validator import collect_all_texts, scan_urls, validate_summary
from app.services.llm.template_summarizer import TemplateSummarizer
from app.services.market.compare_service import ILLUSTRATIVE_SOURCE, CompareService
from app.services.market.parameters import MetricCategory, ParameterDirection

REPO = Path(__file__).resolve().parents[3]
AS_OF = datetime(2026, 11, 25, tzinfo=timezone.utc)


def _compare() -> CompareResponseData:
    insts = [
        ComparedInstrumentHeader(instrument_id="i1", symbol="AAA", name="Alpha Ltd", sector="Energy",
                                 industry="X", size_bucket="MID", has_filing_evidence=False,
                                 metric_coverage_pct=Decimal("100")),
        ComparedInstrumentHeader(instrument_id="i2", symbol="BBB", name="Beta Ltd", sector="Energy",
                                 industry="X", size_bucket="LARGE", has_filing_evidence=True,
                                 metric_coverage_pct=Decimal("100")),
    ]

    def row(metric_id, label, unit, values):
        return ComparisonMetricRow(
            metric_id=metric_id, category=MetricCategory.VALUATION, tier=ParameterTier.BEGINNER,
            plain_label=label, expert_label=label, direction=ParameterDirection.LOWER_FAVOURABLE,
            unit=unit, row_status=RowStatus.OK, explanation=label, values=values,
        )

    rows = [
        row("last_price", "Last price", "INR", {
            "i1": ValueObject(value=Decimal("100.5"), unit="INR", as_of=AS_OF,
                              source_name="End-of-day price history (to 2026-11-25)",
                              provenance_class=ProvenanceClass.DERIVED),
            "i2": ValueObject(value=Decimal("250"), unit="INR", as_of=AS_OF,
                              source_name="End-of-day price history (to 2026-11-25)",
                              provenance_class=ProvenanceClass.DERIVED),
        }),
        row("net_profit_margin", "Net profit margin", "PERCENT", {
            "i1": ValueObject(value=Decimal("8.0"), unit="PERCENT", period="FY2024", source_name=ILLUSTRATIVE_SOURCE,
                              provenance_class=ProvenanceClass.SYNTHETIC, quality_flags=[QualityFlag.ILLUSTRATIVE]),
            "i2": ValueObject(value=Decimal("12.4"), unit="PERCENT", period="FY2024", source_name="SEBI DRHP",
                              provenance_class=ProvenanceClass.FILING_VERIFIED, evidence_ids=["ev-real-1"]),
        }),
    ]
    return CompareResponseData(instruments=insts, metric_rows=rows, warnings=[])


# ----------------------------------------------------------------------------- value refs
class TestValueRefs:
    def test_every_value_has_a_stored_ref_with_source_details(self):
        pack = build_fact_pack(_compare(), tier="EXPERT")
        assert set(pack.value_refs) == set(pack.value_lookup)
        by_key = {(r["metric_id"], r["instrument_id"]): r for r in pack.value_refs.values()}
        filing = by_key[("net_profit_margin", "i2")]
        assert filing["provenance_class"] == "FILING_VERIFIED"
        assert filing["evidence_ids"] == ["ev-real-1"]
        assert filing["company"] == "Beta Ltd" and filing["metric_name"] == "Net profit margin"
        price = by_key[("last_price", "i1")]
        assert price["as_of"].startswith("2026-11-25")
        assert price["source_name"].startswith("End-of-day price history")

    def test_illustrative_values_never_reach_the_summary(self):
        pack = build_fact_pack(_compare(), tier="EXPERT")
        # Not in the values the LLM sees, nor in marker details
        assert ("net_profit_margin", "i1") not in {(v.metric_id, v.instrument_id) for v in pack.values}
        assert all("ILLUSTRATIVE" not in r["quality_flags"] for r in pack.value_refs.values())
        assert all(r["provenance_class"] != "SYNTHETIC" for r in pack.value_refs.values())
        # Reported honestly as a gap instead
        assert any("not available yet (no real data source)" in g and "Alpha Ltd" in g for g in pack.data_gaps)
        # Template text never quotes the placeholder number
        payload = TemplateSummarizer().generate(pack)
        assert not any("8.0 percent" in t or "8.0%" in t for t in collect_all_texts(payload) if "not available" not in t)

    def test_row_leader_dropped_when_a_value_is_illustrative(self):
        comp = _compare()
        from app.schemas.compare import MetricLeaderInfo
        comp.metric_rows[1].leader = MetricLeaderInfo(status="LEADER", instrument_id="i2", label="Highest", note="")
        pack = build_fact_pack(comp, tier="EXPERT")
        assert all(lead["metric_id"] != "net_profit_margin" for lead in pack.leaders)

    def test_lead_sentence_only_claims_what_real_data_supports(self):
        comp = _compare()
        comp.metric_rows = comp.metric_rows[:1]  # only real price data
        pack = build_fact_pack(comp, tier="BEGINNER")
        lead = pack.simple_summary.get("lead_sentence", "")
        assert "share-price history" in lead
        assert "valuation" not in lead and "profit" not in lead

    def test_refs_are_not_sent_to_the_llm_or_cache_key(self):
        pack = build_fact_pack(_compare())
        assert "value_refs" not in pack.model_dump()
        assert "source_name" not in json.dumps(pack.model_dump(), default=str)

    def test_template_markers_all_resolve(self):
        pack = build_fact_pack(_compare(), tier="EXPERT")
        payload = TemplateSummarizer().generate(pack)
        cited = {v for s in payload.sections for b in s.bullets for v in b.value_ids}
        cited |= {v for t in payload.simple_takeaways for v in t.value_ids}
        assert cited, "template should cite at least one value"
        assert cited <= set(pack.value_refs)


# ----------------------------------------------------------------------------- validator
def _payload(text: str) -> LlmSummaryPayload:
    return LlmSummaryPayload(
        sections=[SummarySection(key="headline", title="Headline", bullets=[SummaryBullet(text=text)])],
        beginner_summary=[AudienceBullet(text="Plain sentence.")],
        simple_takeaways=[SimpleTakeaway(text="Plain takeaway.")],
    )


class TestValidatorRejectsLinks:
    @pytest.mark.parametrize(
        "text",
        [
            "See https://www.nseindia.com/get-quotes for details.",
            "Read more at http://example.com.",
            "Visit www.moneycontrol.com for the latest price.",
            "Source: [NSE quote](nseindia)",
            "Data comes from the http feed.",
        ],
    )
    def test_links_fail_validation(self, text):
        pack = build_fact_pack(_compare())
        check = validate_summary(_payload(text), pack)
        assert not check.passed
        assert any("Links or URLs are not allowed" in e for e in check.errors)

    def test_link_in_takeaway_or_question_is_caught(self):
        pack = build_fact_pack(_compare())
        payload = _payload("Plain headline.")
        payload.suggested_questions = ["What is on https://x.y?"]
        assert any("Links or URLs" in e for e in validate_summary(payload, pack).errors)

    def test_plain_text_has_no_link_error(self):
        pack = build_fact_pack(_compare())
        check = validate_summary(_payload("Alpha trades at 3.5x book; growth was 12 percent."), pack)
        assert not any("Links or URLs" in e for e in check.errors)

    def test_template_never_produces_links_on_recorded_fact_packs(self):
        files = sorted(glob.glob(str(REPO / "eval" / "fixtures" / "fact_packs" / "*.json")))
        assert files
        for f in files:
            pack = FactPack.model_validate(json.loads(Path(f).read_text(encoding="utf-8")))
            payload = TemplateSummarizer().generate(pack)
            hits = [h for t in collect_all_texts(payload) for h in scan_urls(t)]
            assert hits == [], f"{Path(f).name}: {hits}"


# ----------------------------------------------------------------------------- verification guard
class TestFilingVerifiedGuard:
    @pytest.fixture
    def service(self):
        from app.models.filings import DocumentVersion  # noqa: F401  (ensure tables registered)
        from app.models.validation import Evidence

        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        session = sessionmaker(bind=engine)()
        session.add(Evidence(evidence_id="ev-exists", version_id="v1", page=3, quote="Net margin 12.4%"))
        session.flush()
        return CompareService(session)

    def _vo(self, ids):
        return ValueObject(value=Decimal("12.4"), unit="PERCENT", source_name="SEBI DRHP Filing",
                           provenance_class=ProvenanceClass.FILING_VERIFIED, evidence_ids=ids)

    def test_missing_evidence_is_not_verified(self, service):
        vo = service._guard_filing_verified(self._vo(["ev-premier-drhp-p44"]))
        assert vo.provenance_class == ProvenanceClass.SYNTHETIC
        assert vo.evidence_ids == [] and QualityFlag.ILLUSTRATIVE in vo.quality_flags
        assert vo.source_name == ILLUSTRATIVE_SOURCE

    def test_no_evidence_ids_is_not_verified(self, service):
        assert service._guard_filing_verified(self._vo([])).provenance_class == ProvenanceClass.SYNTHETIC

    def test_existing_evidence_stays_verified(self, service):
        vo = service._guard_filing_verified(self._vo(["ev-exists"]))
        assert vo.provenance_class == ProvenanceClass.FILING_VERIFIED and vo.evidence_ids == ["ev-exists"]

    def test_no_hardcoded_evidence_ids_in_compare_service(self):
        src = (REPO / "backend" / "app" / "services" / "market" / "compare_service.py").read_text(encoding="utf-8")
        assert not re.search(r"ev-[a-z]+-drhp-p\d+", src)


# ----------------------------------------------------------------------------- link guard
GUARDED = [
    "frontend/src/components/domain/CompareSummaryPanel.tsx",
    "frontend/src/components/domain/AtAGlanceSection.tsx",
    "frontend/src/components/domain/ComparisonTable.tsx",
    "frontend/src/components/domain/EvidenceModal.tsx",
    "frontend/src/components/domain/ValueSourcePopover.tsx",
]
FORBIDDEN = {
    "absolute URL": re.compile(r"https?://"),
    "new-tab link": re.compile(r"target=\{?[\"']_blank"),
    "window.open": re.compile(r"window\.open"),
    "external-link icon": re.compile(r"\bExternalLink\b"),
}


def test_summary_components_contain_no_external_links():
    """Fails if an external link, new-tab link, window.open or external-link icon is added again."""
    problems = []
    for rel in GUARDED:
        text = (REPO / rel).read_text(encoding="utf-8")
        for name, pat in FORBIDDEN.items():
            for m in pat.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                problems.append(f"{rel}:{line}: {name}")
    assert problems == [], "\n".join(problems)
