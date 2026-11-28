"""RegIntel Finance - Stock Comparison & Parameter Scorecard Service.

Adheres strictly to Revised M2 Part 1, Part 3 & Part 4:
- Compares 2 to 5 stocks parameter by parameter.
- Evaluates leaders strictly on directional metrics with >=2 comparable values.
- Flags 'similar' if within 2%, 'tied' for exact ties, suppresses for not-comparable / negative earnings.
- Generates institutional comparability warnings (different sectors, size buckets, bank mix, mixed provenance).
- Strictly NO fields named score, rank, rating, verdict, recommendation, best, or winner.
"""

from collections.abc import Sequence
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, NotFoundError
from app.models.entities import Entity
from app.models.instruments import IndexMembership, Instrument, InstrumentEntityLink, SizeBucket
from app.models.market import PriceBar, QuoteSnapshot, ShareholdingSnapshot
from app.models.extraction import ExtractionRun
from app.models.filings import Company, Document, DocumentVersion
from app.models.validation import Evidence, Fact, FactEvidence
from app.schemas.compare import (
    ComparabilityWarning,
    ComparedInstrumentHeader,
    ComparePricesResponseData,
    CompareRequest,
    CompareResponseData,
    CompareShareholdingResponseData,
    ComparisonMetricRow,
    LeaderStatus,
    MetricLeaderInfo,
    RebasedPricePoint,
    RowStatus,
    ShareholdingItem,
    WarningCode,
)
from app.schemas.values import ProvenanceClass, QualityFlag, ValueObject
from app.services.m2_comparison.insights import check_data_plausibility
from app.services.market.coverage import build_coverage
from app.services.market.real_prices import (
    Series,
    beta_vs,
    cagr,
    load_series,
    max_drawdown,
    range_52w_position,
    volatility_1y,
    window_return,
)
from app.services.market.parameters import (
    METRIC_REGISTRY,
    MetricCategory,
    MetricDefinition,
    ParameterDirection,
    ParameterTier,
    get_metrics_for_tier,
)

# Financial sectors requiring distinct accounting treatment
FINANCIAL_SECTOR_KEYWORDS = {"financial", "bank", "nbfc", "housing finance", "insurance", "capital market"}

# Calendar-day lookback for each chart range, measured back from the latest real bar.
RANGE_DAYS: dict[str, int] = {
    "1M": 31,
    "3M": 92,
    "6M": 183,
    "1Y": 365,
    "3Y": 3 * 365,
    "5Y": 5 * 365,
    "MAX": 50 * 365,
}

# Synthetic bars seeded for the M4 practice demo; never shown as market history.
DEMO_SOURCE = "demo-seed"

# Label for metrics with no connected real data source (fundamentals, shareholding).
ILLUSTRATIVE_SOURCE = "Illustrative (not real data)"
NOT_AVAILABLE_SOURCE = "Not available yet"
FILING_METRICS = {
    "revenue_fy", "net_profit_fy", "net_profit_margin", "revenue_growth_yoy", "roe", "debt_to_equity",
    "pe_trailing", "market_cap", "dividend_yield", "promoter_holding", "fii_holding", "dii_holding",
    "public_holding", "promoter_pledged", "gross_npa", "net_npa", "capital_adequacy", "casa_ratio",
    "net_interest_margin",
}
# Fact relation types read from a company's own filings (amounts in INR crore, EPS/DPS in INR,
# shares as a count, ratios in percent).
FILING_RELATIONS = {
    "REVENUE_FROM_OPERATIONS", "PAT_NET_PROFIT", "EPS_BASIC", "TOTAL_EQUITY", "TOTAL_BORROWINGS",
    "DIVIDEND_PER_SHARE", "SHARES_OUTSTANDING", "PROMOTER_HOLDING_PCT", "FII_HOLDING_PCT",
    "DII_HOLDING_PCT", "PUBLIC_HOLDING_PCT", "PROMOTER_PLEDGED_PCT", "GROSS_NPA_PCT", "NET_NPA_PCT",
    "CAPITAL_ADEQUACY_PCT", "CASA_PCT", "NET_INTEREST_MARGIN_PCT",
}
SHAREHOLDING_NOTICE = (
    "Shareholding is not connected yet. It will come from each company's shareholding "
    "pattern in its annual report (as at 31 March 2026)."
)
INDEX_SYMBOL = "NIFTY 50"
FILING_LABELS = {"ANNUAL_REPORT": "Annual report", "RHP": "RHP", "DRHP": "DRHP", "PROSPECTUS": "Prospectus"}


class CompareService:
    """Service orchestrating multi-stock scorecard generation and price rebasing."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def _is_financial_sector(self, sector: str | None) -> bool:
        if not sector:
            return False
        sec_lower = sector.lower()
        return any(k in sec_lower for k in FINANCIAL_SECTOR_KEYWORDS)

    def compare(self, req: CompareRequest) -> CompareResponseData:
        """Executes full parameter comparison for 2 to 12 stocks."""
        inst_ids = req.instrument_ids
        if len(inst_ids) < 2 or len(inst_ids) > 12:
            raise BadRequestError("Comparison requires between 2 and 12 instruments.")

        # 1. Fetch instruments and their M1 entity links
        stmt = (
            select(Instrument)
            .where(Instrument.instrument_id.in_(inst_ids))
        )
        instruments = list(self.session.execute(stmt).scalars().all())

        if len(instruments) != len(set(inst_ids)):
            found_ids = {i.instrument_id for i in instruments}
            missing = set(inst_ids) - found_ids
            raise NotFoundError(f"Instruments not found: {missing}")

        # Preserve caller's requested order
        inst_map = {i.instrument_id: i for i in instruments}
        ordered_instruments = [inst_map[uid] for uid in inst_ids]

        # Check entity links
        link_stmt = select(InstrumentEntityLink).where(InstrumentEntityLink.instrument_id.in_(inst_ids))
        entity_links = {link.instrument_id: link for link in self.session.execute(link_stmt).scalars().all()}

        # 2. Select metrics for tier or explicit metric_ids
        if req.metric_ids:
            requested_metrics = [m for m in METRIC_REGISTRY if m.metric_id in req.metric_ids]
        else:
            requested_metrics = get_metrics_for_tier(req.tier)

        # 3. Build metric values for each instrument
        metric_rows: list[ComparisonMetricRow] = []
        inst_metric_counts: dict[str, int] = {uid: 0 for uid in inst_ids}
        seen_provenances: set[ProvenanceClass] = set()

        for metric in requested_metrics:
            values_map: dict[str, ValueObject] = {}
            for inst in ordered_instruments:
                vo = self._guard_filing_verified(
                    self._resolve_metric_value(inst, metric, entity_links.get(inst.instrument_id))
                )
                values_map[inst.instrument_id] = vo
                seen_provenances.add(vo.provenance_class)
                if vo.value is not None:
                    inst_metric_counts[inst.instrument_id] += 1

            # Run data plausibility checks (M2.4e)
            all_peer_nums = [Decimal(str(v.value)) for v in values_map.values() if v.value is not None]
            for inst in ordered_instruments:
                vo = values_map[inst.instrument_id]
                if vo.value is not None:
                    try:
                        d_val = Decimal(str(vo.value))
                        is_suspect, reason = check_data_plausibility(
                            metric_id=metric.metric_id,
                            val=d_val,
                            all_peer_values=all_peer_nums,
                        )
                        if is_suspect:
                            if QualityFlag.DATA_SUSPECT not in vo.quality_flags:
                                vo.quality_flags.append(QualityFlag.DATA_SUSPECT)
                            vo.reason = f"Check data: {reason}"
                    except Exception:
                        pass

            # Determine row status
            non_null_count = sum(1 for vo in values_map.values() if vo.value is not None)
            if non_null_count == len(ordered_instruments):
                r_status = RowStatus.OK
            elif non_null_count > 0:
                r_status = RowStatus.PARTIAL
            else:
                r_status = RowStatus.UNAVAILABLE

            # Determine leader
            leader = self._compute_leader(metric, values_map)

            explanation = (
                metric.beginner_explanation
                if req.tier == ParameterTier.BEGINNER
                else metric.expert_note
            )

            metric_rows.append(
                ComparisonMetricRow(
                    metric_id=metric.metric_id,
                    category=metric.category,
                    tier=metric.tier,
                    plain_label=metric.plain_label,
                    expert_label=metric.expert_label,
                    direction=metric.direction,
                    unit=metric.unit,
                    row_status=r_status,
                    explanation=explanation,
                    values=values_map,
                    leader=leader,
                )
            )

        # 4. Compute Coverage Percentages and Build Headers
        total_metrics = max(1, len(requested_metrics))
        headers: list[ComparedInstrumentHeader] = []
        coverage = build_coverage(self.session, list(ordered_instruments))
        for inst in ordered_instruments:
            valid_count = inst_metric_counts[inst.instrument_id]
            cov_pct = (Decimal(valid_count) / Decimal(total_metrics) * Decimal("100")).quantize(Decimal("0.1"))
            headers.append(
                ComparedInstrumentHeader(
                    instrument_id=inst.instrument_id,
                    symbol=inst.symbol,
                    name=inst.name,
                    sector=coverage[inst.instrument_id].sector_group,
                    industry=inst.industry,
                    size_bucket=inst.size_bucket,
                    has_filing_evidence=inst.instrument_id in entity_links,
                    metric_coverage_pct=cov_pct,
                )
            )

        # 5. Generate Comparability Warnings
        warnings = self._generate_comparability_warnings(ordered_instruments, headers, seen_provenances, metric_rows)

        return CompareResponseData(
            instruments=headers,
            metric_rows=metric_rows,
            warnings=warnings,
        )

    def _resolve_metric_value(
        self,
        inst: Instrument,
        metric: MetricDefinition,
        link: InstrumentEntityLink | None,
    ) -> ValueObject:
        """Resolves metric value from M1 verified data, provider snapshots, or derived calculation."""
        is_fin = self._is_financial_sector(inst.sector)

        # Special Case: Lender Exclusions (debt_to_equity, ev_to_ebitda, interest_coverage) for Banks/NBFCs/Insurers
        lender_exemptions = {
            "debt_to_equity": "Not applicable for lenders: customer deposits serve as operational liabilities rather than industrial debt.",
            "ev_to_ebitda": "Not applicable for lenders: financial earnings are driven by net interest margin rather than EBITDA.",
            "interest_coverage": "Not applicable for lenders: interest expense represents cost of funds rather than debt service.",
        }
        if metric.metric_id in lender_exemptions and is_fin:
            return ValueObject(
                value=None,
                unit=metric.unit,
                source_name="Not applicable for lenders",
                provenance_class=ProvenanceClass.PROVIDER_REPORTED,
                quality_flags=[QualityFlag.NOT_COMPARABLE_FINANCIAL_SECTOR],
                reason=lender_exemptions[metric.metric_id],
            )

        # 1. Figures from the company's own filing (verified facts with evidence quotes)
        if metric.metric_id in FILING_METRICS:
            return self._filing_metric(inst, metric, link)

        # 2. Price-based metrics: computed from real end-of-day bars only (never demo-seed)
        price_metric = self._real_price_metric(inst, metric)
        if price_metric is not None:
            return price_metric

        # 3. No verified source is connected for this metric yet. Never invent a value.
        return self._not_available(
            metric,
            "No verified source is connected for this metric yet. It will come from the "
            "company's annual report once those figures are extracted.",
        )

    def _not_available(self, metric: MetricDefinition, reason: str) -> ValueObject:
        return ValueObject(
            value=None,
            unit=metric.unit,
            source_name=NOT_AVAILABLE_SOURCE,
            provenance_class=ProvenanceClass.DERIVED,
            quality_flags=[QualityFlag.MISSING, QualityFlag.NOT_YET_SOURCED],
            reason=reason,
        )

    def _filing_figures(self, link: InstrumentEntityLink | None) -> dict[str, dict[str, dict]]:
        """Facts about the linked company from its own filings, grouped by period.

        Returns {period: {relation_type: item}}. Within a period the consolidated figure is
        preferred, then the best-evidenced one. Each item says whether it is page-verified:
        imported by a recorded extraction run that matched the value on the cited PDF page.
        Facts without such a run (e.g. the original seeded offer-document facts) are not."""
        if link is None:
            return {}
        cache = self.__dict__.setdefault("_filing_cache", {})
        if link.entity_id in cache:
            return cache[link.entity_id]

        entity = self.session.get(Entity, link.entity_id)
        company = None
        if entity is not None:
            if entity.cin:
                company = self.session.scalars(select(Company).where(Company.cin == entity.cin)).first()
            if company is None:
                company = self.session.scalars(
                    select(Company).where(func.lower(Company.canonical_name) == (entity.canonical_name or "").lower())
                ).first()
        if company is None or not company.is_active:
            cache[link.entity_id] = {}
            return {}

        rows = self.session.execute(
            select(Fact, Document.filing_type)
            .join(DocumentVersion, DocumentVersion.version_id == Fact.version_id)
            .join(Document, Document.document_id == DocumentVersion.document_id)
            .where(
                Fact.subject_entity_id == link.entity_id,
                Fact.status == "ACCEPTED",
                Fact.relation_type.in_(list(FILING_RELATIONS)),
                Fact.value_numeric.is_not(None),
                Document.company_id == company.company_id,
            )
        ).all()
        evidence: dict[str, list[str]] = {}
        run_ids = {f.extraction_run_id for f, _ in rows if f.extraction_run_id}
        verified_runs = (
            set(self.session.scalars(select(ExtractionRun.run_id).where(ExtractionRun.run_id.in_(run_ids))))
            if run_ids
            else set()
        )
        if rows:
            for fid, eid in self.session.execute(
                select(FactEvidence.fact_id, FactEvidence.evidence_id).where(
                    FactEvidence.fact_id.in_([f.fact_id for f, _ in rows])
                )
            ):
                evidence.setdefault(fid, []).append(eid)

        periods: dict[str, dict[str, dict]] = {}
        for fact, ftype in rows:
            ftype_v = ftype.value if hasattr(ftype, "value") else str(ftype)
            item = {
                "value": Decimal(str(fact.value_numeric)),
                "unit": fact.unit,
                "period": fact.period,
                "basis": (fact.basis or "").lower(),
                "fact_id": fact.fact_id,
                "evidence_ids": evidence.get(fact.fact_id, []),
                "filing_label": FILING_LABELS.get(ftype_v, ftype_v),
                "verified": bool(fact.extraction_run_id and fact.extraction_run_id in verified_runs),
            }
            current = periods.setdefault(fact.period or "", {}).get(fact.relation_type)

            def rank(it: dict) -> tuple:
                return (it["verified"], it["basis"] == "consolidated", len(it["evidence_ids"]))

            if current is None or rank(item) > rank(current):
                periods[fact.period or ""][fact.relation_type] = item

        cache[link.entity_id] = periods
        return periods

    @staticmethod
    def _latest_period(periods: dict[str, dict[str, dict]], relation: str | None = None) -> str | None:
        """Latest period that has the relation (or any figure), e.g. FY2026 before FY2024."""
        keys = [k for k, figs in periods.items() if k and (relation is None or relation in figs)]
        return max(keys) if keys else None

    def _fact_value(self, item: dict, unit: str) -> ValueObject:
        """A figure as reported. Page-verified facts carry their evidence; others are labelled."""
        flags = [QualityFlag.NEGATIVE_EARNINGS] if item["value"] < 0 and unit == "INR_CRORE" else []
        value = item["value"].quantize(Decimal("0.01"))
        basis = item["basis"].upper() or None
        if item["verified"]:
            return ValueObject(
                value=value,
                unit=unit,
                period=item["period"],
                basis=basis,
                source_name=f"{item['filing_label']} ({item['period']}, {item['basis'] or 'basis not stated'})",
                provenance_class=ProvenanceClass.FILING_VERIFIED,
                evidence_ids=item["evidence_ids"],
                quality_flags=flags,
            )
        return ValueObject(
            value=value,
            unit=unit,
            period=item["period"],
            basis=basis,
            source_name=f"From {item['filing_label']} ({item['period']}): figure typed from the document, page not checked",
            provenance_class=ProvenanceClass.CSV_IMPORTED,
            quality_flags=flags,
            reason="This figure was entered from the offer document; its page has not been checked against the PDF.",
        )

    def _derived(
        self,
        value: Decimal,
        unit: str,
        period: str | None,
        source: str,
        inputs: list[dict],
        places: str = "0.01",
        flags: list[QualityFlag] | None = None,
    ) -> ValueObject:
        return ValueObject(
            value=value.quantize(Decimal(places)),
            unit=unit,
            period=period,
            source_name=source,
            provenance_class=ProvenanceClass.DERIVED,
            input_value_ids=[i["fact_id"] for i in inputs],
            quality_flags=flags or [],
        )

    def _filing_metric(
        self, inst: Instrument, metric: MetricDefinition, link: InstrumentEntityLink | None
    ) -> ValueObject:
        periods = self._filing_figures(link)
        if not periods:
            return self._not_available(
                metric,
                "No filing figures for this company yet."
                if link is not None
                else "Not one of the companies with extracted filings yet.",
            )
        mid = metric.metric_id
        missing = lambda why: self._not_available(metric, why)  # noqa: E731

        # Figures reported directly in the filing
        direct = {
            "revenue_fy": ("REVENUE_FROM_OPERATIONS", "INR_CRORE"),
            "net_profit_fy": ("PAT_NET_PROFIT", "INR_CRORE"),
            "promoter_holding": ("PROMOTER_HOLDING_PCT", "PERCENT"),
            "fii_holding": ("FII_HOLDING_PCT", "PERCENT"),
            "dii_holding": ("DII_HOLDING_PCT", "PERCENT"),
            "public_holding": ("PUBLIC_HOLDING_PCT", "PERCENT"),
            "promoter_pledged": ("PROMOTER_PLEDGED_PCT", "PERCENT"),
            "gross_npa": ("GROSS_NPA_PCT", "PERCENT"),
            "net_npa": ("NET_NPA_PCT", "PERCENT"),
            "capital_adequacy": ("CAPITAL_ADEQUACY_PCT", "PERCENT"),
            "casa_ratio": ("CASA_PCT", "PERCENT"),
            "net_interest_margin": ("NET_INTEREST_MARGIN_PCT", "PERCENT"),
        }
        if mid in direct:
            relation, unit = direct[mid]
            period = self._latest_period(periods, relation)
            return self._fact_value(periods[period][relation], unit) if period else missing(
                "Not found in this company's filing figures yet."
            )

        period = self._latest_period(periods, "REVENUE_FROM_OPERATIONS") or self._latest_period(periods)
        figs = periods.get(period or "", {})
        rev, pat = figs.get("REVENUE_FROM_OPERATIONS"), figs.get("PAT_NET_PROFIT")
        first = rev or pat or next(iter(figs.values()), {})
        label = first.get("filing_label", "filing")
        if first.get("basis") == "standalone":
            label += ", standalone"

        if mid == "net_profit_margin":
            if not rev or not pat or rev["value"] <= 0:
                return missing("Needs both revenue and net profit from the same filing period.")
            margin = pat["value"] / rev["value"] * Decimal("100")
            return self._derived(
                margin, "PERCENT", period, f"Calculated from {label} figures ({period}): net profit / revenue",
                [rev, pat], "0.1", [QualityFlag.NEGATIVE_EARNINGS] if margin < 0 else [],
            )

        if mid == "revenue_growth_yoy":
            prev = f"FY{int(period[2:]) - 1}" if period and period[2:].isdigit() else None
            prev_rev = periods.get(prev or "", {}).get("REVENUE_FROM_OPERATIONS")
            if not rev or not prev_rev or prev_rev["value"] <= 0:
                return missing("Needs revenue for two consecutive years from the same filing.")
            growth = (rev["value"] / prev_rev["value"] - 1) * Decimal("100")
            return self._derived(
                growth, "PERCENT", period, f"Calculated from {label} figures: {period} vs {prev} revenue",
                [rev, prev_rev], "0.1",
            )

        equity = figs.get("TOTAL_EQUITY")
        if mid == "roe":
            if not pat or not equity or equity["value"] <= 0:
                return missing("Needs net profit and total equity from the same filing period.")
            return self._derived(
                pat["value"] / equity["value"] * Decimal("100"), "PERCENT", period,
                f"Calculated from {label} figures ({period}): net profit / year-end total equity", [pat, equity], "0.1",
            )
        if mid == "debt_to_equity":
            debt = figs.get("TOTAL_BORROWINGS")
            if not debt or not equity or equity["value"] <= 0:
                return missing("Needs total borrowings and total equity from the filing.")
            return self._derived(
                debt["value"] / equity["value"], "RATIO", period,
                f"Calculated from {label} figures ({period}): total borrowings / total equity", [debt, equity],
            )

        # Price-linked: latest real close combined with a filing figure
        s = self._real_series(inst)
        price = Decimal(str(round(s.points[-1][1], 2))) if s is not None and s.last is not None else None
        if price is None or price <= 0:
            return missing("Needs a real share price.")
        price_date = s.last[0].isoformat()
        if mid == "pe_trailing":
            eps = figs.get("EPS_BASIC")
            if not eps:
                return missing("Needs basic EPS from the filing.")
            if eps["value"] <= 0:
                return ValueObject(
                    value=None, unit="RATIO", period=period, source_name=f"{label} EPS ({period})",
                    provenance_class=ProvenanceClass.DERIVED, input_value_ids=[eps["fact_id"]],
                    quality_flags=[QualityFlag.NEGATIVE_EARNINGS],
                    reason="Loss-making year: P/E is not meaningful.",
                )
            return self._derived(
                price / eps["value"], "RATIO", period,
                f"Price on {price_date} / {period} basic EPS ({label})", [eps], "0.1",
            )
        if mid == "market_cap":
            shares = figs.get("SHARES_OUTSTANDING")
            if not shares:
                return missing("Needs shares outstanding from the filing.")
            return self._derived(
                price * shares["value"] / Decimal("10000000"), "INR_CRORE", period,
                f"Price on {price_date} x shares outstanding at end of {period} ({label})", [shares], "1",
            )
        if mid == "dividend_yield":
            dps = figs.get("DIVIDEND_PER_SHARE")
            if not dps:
                return missing("Needs dividend per share from the filing.")
            return self._derived(
                dps["value"] / price * Decimal("100"), "PERCENT", period,
                f"{period} dividend per share ({label}) / price on {price_date}", [dps], "0.01",
            )
        return missing("No verified source is connected for this metric yet.")

    def _guard_filing_verified(self, vo: ValueObject) -> ValueObject:
        """A value may claim FILING_VERIFIED only if every cited evidence id exists."""
        if vo.provenance_class != ProvenanceClass.FILING_VERIFIED:
            return vo
        ids = list(vo.evidence_ids or [])
        found = (
            self.session.scalar(select(func.count()).select_from(Evidence).where(Evidence.evidence_id.in_(ids)))
            if ids
            else 0
        )
        if ids and found == len(set(ids)):
            return vo
        return vo.model_copy(
            update={
                "provenance_class": ProvenanceClass.SYNTHETIC,
                "evidence_ids": [],
                "source_name": ILLUSTRATIVE_SOURCE,
                "quality_flags": list(vo.quality_flags) + [QualityFlag.ILLUSTRATIVE],
                "reason": "Cited filing evidence could not be found; value is not verified.",
            }
        )

    def _real_series(self, inst: Instrument) -> Series | None:
        cache = self.__dict__.setdefault("_series_cache", {})
        if inst.instrument_id not in cache:
            cache[inst.instrument_id] = load_series(self.session, [inst.instrument_id]).get(inst.instrument_id)
        return cache[inst.instrument_id]

    def _beta(self, s: Series) -> Decimal | None:
        cache = self.__dict__.setdefault("_index_series", {})
        if "nifty" not in cache:
            idx = self.session.scalars(select(Instrument).where(Instrument.symbol == INDEX_SYMBOL)).first()
            cache["nifty"] = (
                load_series(self.session, [idx.instrument_id]).get(idx.instrument_id) if idx is not None else None
            )
        index = cache["nifty"]
        return beta_vs(s, index) if index is not None else None

    def _real_price_metric(self, inst: Instrument, metric: MetricDefinition) -> ValueObject | None:
        """Last price, returns, volatility and 52-week position from real bars; None if not a price metric."""
        calculators = {
            "last_price": (lambda s: Decimal(str(round(s.points[-1][1], 2))), "INR", None),
            "return_1y": (lambda s: window_return(s, "1Y"), "PERCENT", "1Y"),
            "volatility_1y": (volatility_1y, "PERCENT", "1Y"),
            "cagr_3y": (lambda s: cagr(s, 3), "PERCENT", "3Y"),
            "range_52w_position": (range_52w_position, "PERCENT", "52W"),
            "beta_nifty": (lambda s: self._beta(s), "RATIO", "1Y"),
            "max_drawdown_3y": (lambda s: max_drawdown(s, 3), "PERCENT", "3Y"),
        }
        if metric.metric_id not in calculators:
            return None
        calc, unit, period = calculators[metric.metric_id]
        s = self._real_series(inst)
        if s is None or s.last is None:
            return ValueObject(
                value=None,
                unit=unit,
                period=period,
                source_name="End-of-day price history",
                provenance_class=ProvenanceClass.DERIVED,
                quality_flags=[QualityFlag.MISSING],
                reason="No real price history stored for this stock.",
            )
        value = calc(s)
        last_date = s.last[0]
        return ValueObject(
            value=value,
            unit=unit,
            period=period,
            as_of=datetime(last_date.year, last_date.month, last_date.day, tzinfo=timezone.utc),
            source_name=f"End-of-day price history (to {last_date.isoformat()})",
            provenance_class=ProvenanceClass.DERIVED,
            quality_flags=[] if value is not None else [QualityFlag.LOW_HISTORY],
            reason=None if value is not None else "Not enough real price history for this window.",
        )

    def _compute_leader(
        self,
        metric: MetricDefinition,
        values_map: dict[str, ValueObject],
    ) -> MetricLeaderInfo | None:
        """Determines factual measure leader adhering strictly to M2.3 leader rules."""
        # 1. NEUTRAL metrics NEVER have a leader
        if metric.direction == ParameterDirection.NEUTRAL:
            return None

        # 2. Collect valid numeric candidates
        candidates: list[tuple[str, Decimal, ValueObject]] = []
        for inst_id, vo in values_map.items():
            if vo.value is None:
                continue
            # Never lead on invalid or uncomparable flags
            if any(
                qf in vo.quality_flags
                for qf in (
                    QualityFlag.NEGATIVE_EARNINGS,
                    QualityFlag.NOT_COMPARABLE_FINANCIAL_SECTOR,
                    QualityFlag.MISSING,
                )
            ):
                continue
            candidates.append((inst_id, vo.value, vo))

        if len(candidates) < 2:
            return MetricLeaderInfo(
                status=LeaderStatus.NOT_APPLICABLE,
                note="Requires at least 2 comparable values",
            )

        # 3. Sort according to direction
        is_higher = metric.direction == ParameterDirection.HIGHER_FAVOURABLE
        candidates.sort(key=lambda x: x[1], reverse=is_higher)

        first_id, first_val, first_vo = candidates[0]
        second_id, second_val, second_vo = candidates[1]

        # 4. Check exact tie
        if first_val == second_val:
            return MetricLeaderInfo(
                status=LeaderStatus.TIED,
                note="Tied on this measure",
            )

        # 5. Check if within 2% relative difference -> "similar"
        denom = max(abs(first_val), abs(second_val))
        if denom > Decimal("0"):
            diff_ratio = abs(first_val - second_val) / denom
            if diff_ratio < Decimal("0.02"):
                return MetricLeaderInfo(
                    status=LeaderStatus.SIMILAR,
                    note="Values are within 2% of each other (similar)",
                )

        # 6. Clear Leader
        label = "Highest" if is_higher else "Lowest"
        note = (
            "Higher is generally considered stronger on this measure"
            if is_higher
            else "Lower is generally considered stronger on this measure"
        )
        return MetricLeaderInfo(
            status=LeaderStatus.LEADER,
            instrument_id=first_id,
            label=label,
            note=note,
        )

    def _generate_comparability_warnings(
        self,
        instruments: list[Instrument],
        headers: list[ComparedInstrumentHeader],
        seen_provenances: set[ProvenanceClass],
        metric_rows: list[ComparisonMetricRow],
    ) -> list[ComparabilityWarning]:
        """Audits comparison inputs for structural, accounting, and sector variances."""
        warnings: list[ComparabilityWarning] = []

        # 1. Different Sectors (shared sector groups, so e.g. two solar makers count as one sector)
        group_by_id = build_coverage(self.session, list(instruments))
        sectors = {group_by_id[i.instrument_id].sector_group for i in instruments}
        if len(sectors) > 1:
            warnings.append(
                ComparabilityWarning(
                    code=WarningCode.DIFFERENT_SECTOR,
                    message=f"Instruments span different sectors ({', '.join(sorted(sectors))}). Financial ratios reflect varying capital structures.",
                    affected_instrument_ids=[i.instrument_id for i in instruments],
                )
            )

        # 2. Financial Sector Mix (e.g. Bank vs Manufacturer)
        fin_ids = [i.instrument_id for i in instruments if self._is_financial_sector(i.sector)]
        non_fin_ids = [i.instrument_id for i in instruments if not self._is_financial_sector(i.sector)]
        if fin_ids and non_fin_ids:
            warnings.append(
                ComparabilityWarning(
                    code=WarningCode.FINANCIAL_SECTOR_MIX,
                    message="Comparing financial institutions (banks/NBFCs) with non-financial companies. Solvency metrics such as Debt-to-Equity and Operating Margins are not directly comparable.",
                    affected_instrument_ids=fin_ids,
                )
            )

        # 3. Different Size Buckets (e.g. Large vs Micro)
        buckets = {i.size_bucket for i in instruments}
        if len(buckets) > 1:
            warnings.append(
                ComparabilityWarning(
                    code=WarningCode.DIFFERENT_SIZE_BUCKET,
                    message=f"Comparison mixes different market cap categories ({', '.join(sorted(buckets))}). Micro and small caps typically bear higher liquidity risk and operational volatility.",
                    affected_instrument_ids=[i.instrument_id for i in instruments],
                )
            )

        # 4. Mixed Provenance (e.g. M1 Filing Verified vs Provider Reported)
        if ProvenanceClass.FILING_VERIFIED in seen_provenances and (
            ProvenanceClass.PROVIDER_REPORTED in seen_provenances or ProvenanceClass.CSV_IMPORTED in seen_provenances
        ):
            verified_ids = [h.instrument_id for h in headers if h.has_filing_evidence]
            warnings.append(
                ComparabilityWarning(
                    code=WarningCode.MIXED_PROVENANCE,
                    message="Comparison mixes filing-grounded facts (M1 verified with verbatim citations) and provider-reported market data (lighter trust tier).",
                    affected_instrument_ids=verified_ids,
                )
            )

        # 5. Low Coverage
        low_cov_ids = [h.instrument_id for h in headers if h.metric_coverage_pct < Decimal("60.0")]
        if low_cov_ids:
            warnings.append(
                ComparabilityWarning(
                    code=WarningCode.LOW_COVERAGE,
                    message="One or more instruments have less than 60% coverage across the requested scorecard parameters.",
                    affected_instrument_ids=low_cov_ids,
                )
            )

        return warnings

    def get_rebased_prices(
        self,
        instrument_ids: list[str],
        range_key: str = "1Y",
    ) -> ComparePricesResponseData:
        """Returns date-aligned historical adjusted close prices rebased to 100.0 at the first common date."""
        if len(instrument_ids) < 1 or len(instrument_ids) > 12:
            raise BadRequestError("Price comparison requires between 1 and 12 instruments.")

        stmt = select(Instrument).where(Instrument.instrument_id.in_(instrument_ids))
        instruments = list(self.session.execute(stmt).scalars().all())

        if len(instruments) != len(set(instrument_ids)):
            raise NotFoundError("One or more instruments not found.")

        range_key = (range_key or "1Y").upper()
        if range_key not in RANGE_DAYS:
            raise BadRequestError(
                f"Unsupported range '{range_key}'. Use one of: {', '.join(RANGE_DAYS)}."
            )

        # Real end-of-day bars only. Synthetic demo-seed bars are never charted.
        inst_ids = [i.instrument_id for i in instruments]
        latest = self.session.scalar(
            select(func.max(PriceBar.trade_date)).where(
                PriceBar.instrument_id.in_(inst_ids),
                PriceBar.source != DEMO_SOURCE,
            )
        )
        if latest is None:
            raise BadRequestError(
                "No real price history is available for these stocks yet. "
                "An administrator must run the price history ingestion."
            )

        if range_key == "MAX":
            requested_start = date(1990, 1, 1)
        else:
            requested_start = latest - timedelta(days=RANGE_DAYS[range_key])
        rows = self.session.execute(
            select(
                PriceBar.instrument_id,
                PriceBar.trade_date,
                PriceBar.open,
                PriceBar.high,
                PriceBar.low,
                PriceBar.close,
                PriceBar.source,
                PriceBar.adjusted,
            )
            .where(
                PriceBar.instrument_id.in_(inst_ids),
                PriceBar.source != DEMO_SOURCE,
                PriceBar.trade_date >= requested_start,
                PriceBar.trade_date <= latest,
            )
            .order_by(PriceBar.trade_date)
        ).all()

        # Each stock is charted from the kind of bar it mostly has in the window.
        # Mostly split-adjusted (Yahoo history): adjusted bars, plus unadjusted broker bars
        # only after the last adjusted day (recent raw closes equal adjusted ones unless a
        # split or bonus happens later). Mostly unadjusted (Angel One only): unadjusted
        # bars, with an adjusted bar used only on a day that has no unadjusted one.
        adj_count: dict[str, int] = {iid: 0 for iid in inst_ids}
        raw_count: dict[str, int] = {iid: 0 for iid in inst_ids}
        last_adjusted: dict[str, date] = {}
        raw_dates: dict[str, set] = {iid: set() for iid in inst_ids}
        for iid, tdate, *_rest, is_adj in rows:
            if is_adj:
                adj_count[iid] += 1
                if iid not in last_adjusted or tdate > last_adjusted[iid]:
                    last_adjusted[iid] = tdate
            else:
                raw_count[iid] += 1
                raw_dates[iid].add(tdate)
        mostly_adjusted = {iid for iid in inst_ids if adj_count[iid] and adj_count[iid] >= raw_count[iid]}

        def use_bar(iid: str, tdate: date, is_adj: bool) -> bool:
            if iid in mostly_adjusted:
                return is_adj or tdate > last_adjusted[iid]
            return (not is_adj) or tdate not in raw_dates[iid]

        closes: dict[str, dict] = {iid: {} for iid in inst_ids}
        ohlc_bars: dict[str, dict] = {iid: {} for iid in inst_ids}
        sources: set[str] = set()
        unadjusted_days: dict[str, int] = {iid: 0 for iid in inst_ids}
        for iid, tdate, b_open, b_high, b_low, b_close, src, is_adj in rows:
            if not use_bar(iid, tdate, is_adj):
                continue
            if not is_adj:
                unadjusted_days[iid] += 1
            c_dec = Decimal(str(b_close))
            closes[iid][tdate] = c_dec
            ohlc_bars[iid][tdate] = {
                "open": Decimal(str(b_open)) if b_open is not None else c_dec,
                "high": Decimal(str(b_high)) if b_high is not None else c_dec,
                "low": Decimal(str(b_low)) if b_low is not None else c_dec,
                "close": c_dec,
            }
            sources.add(src)

        notes: list[str] = []
        fully_unadjusted = [
            i.symbol
            for i in instruments
            if unadjusted_days[i.instrument_id] and i.instrument_id not in mostly_adjusted
        ]
        recent_unadjusted = [
            i.symbol
            for i in instruments
            if unadjusted_days[i.instrument_id] and i.instrument_id in mostly_adjusted
        ]
        if fully_unadjusted:
            notes.append(
                f"{', '.join(fully_unadjusted)}: prices from Angel One, not adjusted for splits or bonus issues."
            )
        if recent_unadjusted:
            notes.append(
                f"{', '.join(recent_unadjusted)}: the latest days come from Angel One (not adjusted); "
                f"earlier days are split-adjusted."
            )
        # Instruments with no history in the window (e.g. unlisted/pre-IPO companies)
        empty = [i.symbol for i in instruments if not closes[i.instrument_id]]
        if empty:
            valid_instruments = [i for i in instruments if closes[i.instrument_id]]
            if len(valid_instruments) < 2:
                raise BadRequestError(
                    f"Exchange price history is not available for: {', '.join(empty)} (unlisted / pre-IPO). "
                    f"Please select publicly traded stocks to compare price trends."
                )
            notes.append(
                f"{', '.join(empty)} has no public exchange trading history (unlisted / pre-IPO) and is omitted from the price chart."
            )
            instruments = valid_instruments
            inst_ids = [i.instrument_id for i in instruments]

        # Align on dates where every stock traded, so all lines share one base date.
        common = sorted(set.intersection(*(set(closes[iid]) for iid in inst_ids)))
        if len(common) < 20:
            raise BadRequestError(
                "Fewer than 20 common trading dates exist for the selected stocks and range."
            )

        base_date = common[0]
        # Explain a shortened window (e.g. a recent IPO) instead of silently showing it.
        if range_key == "MAX":
            notes.append(
                f"Showing all available trading history from {base_date.isoformat()} to {common[-1].isoformat()}."
            )
        elif (base_date - requested_start).days > 10:
            late = [
                i.symbol
                for i in instruments
                if min(closes[i.instrument_id]) > requested_start + timedelta(days=10)
            ]
            who = ", ".join(late) if late else "one of the selected stocks"
            notes.append(
                f"You asked for {range_key}, but {who} only has trading history from "
                f"{base_date.isoformat()} (listing date or data start). The comparison starts "
                f"there so every line uses the same base date."
            )

        points: list[RebasedPricePoint] = []
        for d in common:
            rebased_map: dict[str, Decimal | None] = {}
            rebased_ohlc_map: dict[str, list[Decimal] | None] = {}
            raw_close_map: dict[str, Decimal | None] = {}
            raw_ohlc_map: dict[str, list[Decimal] | None] = {}
            pct_return_map: dict[str, Decimal | None] = {}
            for iid in inst_ids:
                base = closes[iid][base_date]
                c_val = closes[iid][d]
                rebased_map[iid] = (c_val / base * Decimal("100")).quantize(Decimal("0.01"))
                pct_return_map[iid] = (((c_val - base) / base) * Decimal("100")).quantize(Decimal("0.02"))
                raw_close_map[iid] = c_val.quantize(Decimal("0.01"))

                b = ohlc_bars[iid].get(d)
                if b and base > 0:
                    o = (b["open"] / base * Decimal("100")).quantize(Decimal("0.01"))
                    c = (b["close"] / base * Decimal("100")).quantize(Decimal("0.01"))
                    l = (b["low"] / base * Decimal("100")).quantize(Decimal("0.01"))
                    h = (b["high"] / base * Decimal("100")).quantize(Decimal("0.01"))
                    rebased_ohlc_map[iid] = [o, c, l, h]
                    raw_ohlc_map[iid] = [
                        b["open"].quantize(Decimal("0.01")),
                        b["close"].quantize(Decimal("0.01")),
                        b["low"].quantize(Decimal("0.01")),
                        b["high"].quantize(Decimal("0.01")),
                    ]
                else:
                    rebased_ohlc_map[iid] = [rebased_map[iid], rebased_map[iid], rebased_map[iid], rebased_map[iid]]
                    raw_ohlc_map[iid] = [raw_close_map[iid], raw_close_map[iid], raw_close_map[iid], raw_close_map[iid]]

            points.append(
                RebasedPricePoint(
                    trade_date=d.isoformat(),
                    rebased_prices=rebased_map,
                    pct_return=pct_return_map,
                    rebased_ohlc=rebased_ohlc_map,
                    raw_close=raw_close_map,
                    raw_ohlc=raw_ohlc_map,
                )
            )

        chart_groups = build_coverage(self.session, list(instruments))
        headers = [
            ComparedInstrumentHeader(
                instrument_id=i.instrument_id,
                symbol=i.symbol,
                name=i.name,
                sector=chart_groups[i.instrument_id].sector_group,
                industry=i.industry,
                size_bucket=i.size_bucket,
                has_filing_evidence=False,
                metric_coverage_pct=Decimal("100.0"),
            )
            for i in instruments
        ]

        return ComparePricesResponseData(
            instruments=headers,
            base_date=base_date.isoformat(),
            end_date=common[-1].isoformat(),
            requested_range=range_key,
            requested_start=requested_start.isoformat(),
            trading_days=len(common),
            source=", ".join(sorted(sources)),
            notes=notes,
            points=points,
            adjusted=not any(unadjusted_days[iid] for iid in inst_ids),
        )

    def get_compare_shareholding(self, instrument_ids: list[str]) -> CompareShareholdingResponseData:
        """Ownership breakdown per company. No shareholding source is connected yet, so every
        value is returned as "Not available yet" rather than a made-up figure."""
        if len(instrument_ids) < 1 or len(instrument_ids) > 12:
            raise BadRequestError("Shareholding comparison requires between 1 and 12 instruments.")

        stmt = select(Instrument).where(Instrument.instrument_id.in_(instrument_ids))
        instruments = list(self.session.execute(stmt).scalars().all())

        def missing(unit: str) -> ValueObject:
            return ValueObject(
                value=None,
                unit=unit,
                source_name=NOT_AVAILABLE_SOURCE,
                provenance_class=ProvenanceClass.DERIVED,
                quality_flags=[QualityFlag.MISSING, QualityFlag.NOT_YET_SOURCED],
                reason=SHAREHOLDING_NOTICE,
            )

        links = {
            lk.instrument_id: lk
            for lk in self.session.scalars(
                select(InstrumentEntityLink).where(InstrumentEntityLink.instrument_id.in_(instrument_ids))
            )
        }

        items = []
        any_real = False
        for inst in instruments:
            periods = self._filing_figures(links.get(inst.instrument_id))
            holding_relations = ("PROMOTER_HOLDING_PCT", "FII_HOLDING_PCT", "DII_HOLDING_PCT", "PUBLIC_HOLDING_PCT")
            candidates = [self._latest_period(periods, r) for r in holding_relations]
            period = max((c for c in candidates if c), default=None)
            figs = {k: v for k, v in periods.get(period or "", {}).items() if k in holding_relations + ("PROMOTER_PLEDGED_PCT",)}

            def pick(relation: str, unit: str = "PERCENT") -> ValueObject:
                return self._fact_value(figs[relation], unit) if relation in figs else missing(unit)

            if figs:
                any_real = True
            items.append(
                ShareholdingItem(
                    instrument_id=inst.instrument_id,
                    symbol=inst.symbol,
                    name=inst.name,
                    quarter_end="2026-03-31" if period == "FY2026" else None,
                    promoter_pct=pick("PROMOTER_HOLDING_PCT"),
                    fii_pct=pick("FII_HOLDING_PCT"),
                    dii_pct=pick("DII_HOLDING_PCT"),
                    public_pct=pick("PUBLIC_HOLDING_PCT"),
                    pledged_pct=pick("PROMOTER_PLEDGED_PCT"),
                    num_shareholders=missing("COUNT"),
                )
            )
        return CompareShareholdingResponseData(items=items, notice=None if any_real else SHAREHOLDING_NOTICE)

