"""Deterministic Insight Engine for Module 2.4c & M2.4e.

Pure Decimal, non-LLM engine that analyzes comparison scorecards and computes
ranked factual insights and plain-language beginner takeaways.

Rules:
- Strictly non-advisory: zero evaluative words (good, bad, best, winner, cheap, expensive).
- Never ranks by "good" or "bad": ranking uses magnitude of divergence/spread only.
- Strict Decimal arithmetic for all ratios, gaps, and statistics.
- Direct attribution: every insight carries value_ids, metric_ids, and instrument_ids.
- Pure plain-language formatting using standard Indian financial notation.
- M2.4e: Phrase library, data plausibility checks, lender exclusions, conditional median (>=5 stocks only).
"""

from decimal import Decimal, ROUND_HALF_UP
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class InsightType(str, Enum):
    SPREAD = "SPREAD"
    OUTLIER = "OUTLIER"
    PATTERN = "PATTERN"
    TIME_CONTEXT = "TIME_CONTEXT"
    PEER_CONTEXT = "PEER_CONTEXT"
    OWNERSHIP = "OWNERSHIP"
    SCALE_AND_LIQUIDITY = "SCALE_AND_LIQUIDITY"
    DATA_LIMITS = "DATA_LIMITS"


class InsightObject(BaseModel):
    insight_id: str
    type: InsightType
    instrument_ids: list[str] = Field(default_factory=list)
    metric_ids: list[str] = Field(default_factory=list)
    value_ids: list[str] = Field(default_factory=list)
    text: str
    significance_score: Decimal = Field(default=Decimal("1.0"))
    education_note_id: str | None = None


# -----------------------------------------------------------------------------
# Number & Financial Formatters (Indian Notation & Standard Conventions)
# -----------------------------------------------------------------------------

def format_indian_number(val: Decimal) -> str:
    """Formats an integer or decimal into Indian comma grouping (1,00,000)."""
    val_int = int(abs(val).to_integral_value())
    s = str(val_int)
    if len(s) <= 3:
        grouped = s
    else:
        last3 = s[-3:]
        remaining = s[:-3]
        groups = []
        while len(remaining) > 2:
            groups.insert(0, remaining[-2:])
            remaining = remaining[:-2]
        if remaining:
            groups.insert(0, remaining)
        groups.append(last3)
        grouped = ",".join(groups)
    sign = "-" if val < 0 else ""
    return f"{sign}{grouped}"


def format_metric_value(val: Decimal, unit: str) -> str:
    """Formats values into natural financial language without machine codes."""
    u_lower = unit.lower()
    if u_lower in ("inr_crore", "cr", "inr cr", "crore"):
        return f"₹{format_indian_number(val)} crore"
    if u_lower in ("inr", "rs", "₹"):
        return f"₹{val.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,}"
    if u_lower in ("percent", "%"):
        q = val.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        return f"{q} percent"
    if u_lower in ("ratio", "x"):
        q = val.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        return f"{q}x"
    return f"{val} {unit}".strip()


def _tidy_sentence_end(text: str) -> str:
    """Collapses a doubled final full stop (e.g. '... for Axis Bank Ltd..') into one."""
    while text.endswith(".."):
        text = text[:-1]
    return text


def calculate_median(values: list[Decimal]) -> Decimal:
    """Computes median of a sorted list of Decimals."""
    if not values:
        return Decimal("0.0")
    s = sorted(values)
    n = len(s)
    mid = n // 2
    if n % 2 == 1:
        return s[mid]
    return ((s[mid - 1] + s[mid]) / Decimal("2")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def relative_ratio_phrase(ratio: Decimal) -> str:
    """Deterministic relative comparison phrase for multiples/ratios (M2.4e).
    
    Thresholds:
    - ratio >= 1.8: "about twice as much"
    - 1.4 <= ratio < 1.8: "roughly half as much again"
    - 1.15 <= ratio < 1.4: "somewhat higher"
    - ratio < 1.15: "about the same"
    """
    if ratio >= Decimal("1.8"):
        return "about twice as much"
    elif ratio >= Decimal("1.4"):
        return "roughly half as much again"
    elif ratio >= Decimal("1.15"):
        return "somewhat higher"
    else:
        return "about the same"


def relative_paise_phrase(top_pct: Decimal, bot_pct: Decimal) -> str:
    """Formats percentage profit margins as paise of every rupee of sales (M2.4e)."""
    top_p = int(round(float(top_pct)))
    bot_p = int(round(float(bot_pct)))
    return f"keeps {top_p} paise of every rupee of sales versus {bot_p} paise"


def check_data_plausibility(
    metric_id: str,
    val: Decimal,
    all_peer_values: list[Decimal] | None = None,
    all_metrics_for_stock: list[Decimal] | None = None,
    market_cap: Decimal | None = None,
    price: Decimal | None = None,
    shares: Decimal | None = None,
) -> tuple[bool, str | None]:
    """Evaluates data plausibility rules for M2.4e.
    
    Flags DATA_SUSPECT when:
    - beta outside -1 to 3
    - P/E above 500 or below 0
    - margins above 100 percent
    - interest coverage or EV/EBITDA identical across all compared stocks
    - same value repeated across three or more unrelated metrics for one stock
    - market cap inconsistent with price times shares when shares are known.
    """
    m_lower = metric_id.lower()

    # 1. Beta outside -1 to 3
    if "beta" in m_lower:
        if val < Decimal("-1.0") or val > Decimal("3.0"):
            return True, "Beta is outside the plausible range (-1.0 to 3.0)"

    # 2. P/E above 500 or below 0
    if metric_id in ("pe_trailing", "pe_ratio"):
        if val > Decimal("500.0") or val < Decimal("0.0"):
            return True, "P/E ratio is outside the plausible range (0 to 500)"

    # 3. Margins above 100 percent
    if "margin" in m_lower:
        if val > Decimal("100.0"):
            return True, "Profit margin exceeds 100 percent"

    # 4. Interest coverage or EV/EBITDA identical across all compared stocks
    if metric_id in ("interest_coverage", "ev_to_ebitda", "ev_ebitda"):
        if all_peer_values and len(all_peer_values) >= 2:
            if all(v == all_peer_values[0] for v in all_peer_values):
                return True, "Identical value across all compared stocks indicates placeholder data"

    # 5. Same value repeated across three or more unrelated metrics for one stock
    if all_metrics_for_stock and len(all_metrics_for_stock) >= 3:
        match_count = sum(1 for m in all_metrics_for_stock if m == val and m != Decimal("0"))
        if match_count >= 3:
            return True, "Same value repeated across three or more unrelated metrics"

    # 6. Market cap inconsistent with price * shares
    if metric_id == "market_cap" and price is not None and shares is not None and price > 0 and shares > 0:
        expected_cr = (price * shares) / Decimal("10000000")
        if expected_cr > 0:
            ratio = val / expected_cr
            if ratio < Decimal("0.5") or ratio > Decimal("2.0"):
                return True, "Market cap inconsistent with price times shares outstanding"

    return False, None


# -----------------------------------------------------------------------------
# Insight Engine
# -----------------------------------------------------------------------------

class InsightEngine:
    """Generates ranked, factual comparison insights directly from scorecard data."""

    LENDER_EXCLUDED_METRICS = ("debt_to_equity", "ev_to_ebitda", "interest_coverage")

    def __init__(self, compare_result: Any, value_id_map: dict[tuple[str, str], str] | None = None):
        self.compare_result = compare_result
        self.value_id_map = value_id_map or {}
        self.instruments = {
            inst.instrument_id: (getattr(inst, "canonical_name", None) or getattr(inst, "name", inst.symbol))
            for inst in compare_result.instruments
        }
        self.symbols = {
            inst.instrument_id: inst.symbol
            for inst in compare_result.instruments
        }
        self.sectors = {
            inst.instrument_id: (getattr(inst, "sector", "") or "")
            for inst in compare_result.instruments
        }
        self.rows = getattr(compare_result, "metric_rows", None) or getattr(compare_result, "rows", [])
        self._financial_keywords = ("bank", "finan", "nbfc", "lending", "insurance")
        self.all_financial = bool(self.sectors) and all(
            any(k in s.lower() for k in self._financial_keywords)
            for s in self.sectors.values()
        )

    def _is_lender_row(self, metric_id: str) -> bool:
        return self.all_financial and metric_id in self.LENDER_EXCLUDED_METRICS

    def _filter_plausible_values(self, row: Any) -> list[tuple[str, Decimal, str]]:
        """Filters values for a row, stripping suspect and placeholder observations."""
        raw_vals: list[tuple[str, Decimal, str]] = []
        for iid, vo in row.values.items():
            if vo and vo.value is not None:
                try:
                    vid = self.value_id_map.get((row.metric_id, iid), getattr(vo, "id", ""))
                    raw_vals.append((iid, Decimal(str(vo.value)), vid))
                except Exception:
                    pass

        all_peer_nums = [v[1] for v in raw_vals]
        clean_vals: list[tuple[str, Decimal, str]] = []
        for iid, d_val, vid in raw_vals:
            # Check for stock-level identical values
            stock_other_metrics = []
            for r in self.rows:
                if r.metric_id != row.metric_id:
                    o_vo = r.values.get(iid)
                    if o_vo and o_vo.value is not None:
                        try:
                            stock_other_metrics.append(Decimal(str(o_vo.value)))
                        except Exception:
                            pass

            is_suspect, _ = check_data_plausibility(
                metric_id=row.metric_id,
                val=d_val,
                all_peer_values=all_peer_nums,
                all_metrics_for_stock=stock_other_metrics,
            )
            if not is_suspect:
                clean_vals.append((iid, d_val, vid))
        return clean_vals

    def generate_insights(self, max_insights: int = 8) -> list[InsightObject]:
        """Extracts and ranks insights across all comparison dimensions."""
        candidates: list[InsightObject] = []
        counter = 1

        # 1. Scale & Liquidity (Market Cap)
        mcap_row = next((r for r in self.rows if r.metric_id == "market_cap"), None)
        if mcap_row and not self._is_lender_row("market_cap"):
            scale_ins = self._analyze_scale(mcap_row, counter)
            if scale_ins:
                candidates.append(scale_ins)
                counter += 1

        # 2. Metric Spreads & Outliers across all available metrics
        for row in self.rows:
            if self._is_lender_row(row.metric_id):
                continue
            if row.metric_id == "market_cap":
                continue  # already handled by scale

            spread_ins = self._analyze_spread(row, counter)
            if spread_ins:
                candidates.append(spread_ins)
                counter += 1

            outlier_ins = self._analyze_outliers(row, counter)
            if outlier_ins:
                candidates.append(outlier_ins)
                counter += 1

        # 3. Ownership Insights (Promoter, FII, DII)
        ownership_ins = self._analyze_ownership(counter)
        if ownership_ins:
            candidates.append(ownership_ins)
            counter += 1

        # 4. Pattern Detection (Valuation vs Returns, Profitability vs Volatility)
        pattern_ins = self._analyze_patterns(counter)
        if pattern_ins:
            candidates.extend(pattern_ins)
            counter += len(pattern_ins)

        # 5. Time Context (1Y vs 3Y return continuity)
        time_ins = self._analyze_time_context(counter)
        if time_ins:
            candidates.append(time_ins)
            counter += 1

        # 6. Data Limits & Sector Nuances
        limit_ins = self._analyze_data_limits(counter)
        if limit_ins:
            candidates.append(limit_ins)
            counter += 1

        # Deduplicate metric insights if any overlap
        seen_metrics: set[str] = set()
        deduped: list[InsightObject] = []
        for c in candidates:
            m_key = tuple(sorted(c.metric_ids))
            if c.type in (InsightType.SPREAD, InsightType.OUTLIER):
                if m_key in seen_metrics:
                    continue
                seen_metrics.add(m_key)
            deduped.append(c)

        # Sort by significance_score descending
        deduped.sort(key=lambda x: x.significance_score, reverse=True)

        # Limit to max_insights and re-index sequentially
        final_insights: list[InsightObject] = []
        for idx, ins in enumerate(deduped[:max_insights], start=1):
            ins.insight_id = f"ins_{idx}"
            final_insights.append(ins)

        return final_insights

    def _analyze_scale(self, row: Any, counter: int) -> InsightObject | None:
        """Analyzes size/market capitalization differences."""
        vals = self._filter_plausible_values(row)
        if len(vals) < 2:
            return None

        vals.sort(key=lambda x: x[1], reverse=True)
        top = vals[0]
        bot = vals[-1]

        if bot[1] <= 0:
            return None

        ratio = (top[1] / bot[1]).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        rel_phrase = relative_ratio_phrase(ratio)
        top_name = self.instruments.get(top[0], "Peer")
        bot_name = self.instruments.get(bot[0], "Peer")
        top_disp = format_metric_value(top[1], row.unit)
        bot_disp = format_metric_value(bot[1], row.unit)

        text = (
            f"In total market size, {top_name} leads at {top_disp}, "
            f"standing {ratio} times the scale of {bot_name} at {bot_disp} ({rel_phrase})."
        )

        val_ids = [v[2] for v in vals if v[2]]
        return InsightObject(
            insight_id=f"ins_{counter}",
            type=InsightType.SCALE_AND_LIQUIDITY,
            instrument_ids=[top[0], bot[0]],
            metric_ids=[row.metric_id],
            value_ids=val_ids,
            text=text,
            significance_score=Decimal("4.0") + ratio,
            education_note_id="market-capitalization",
        )

    def _analyze_spread(self, row: Any, counter: int) -> InsightObject | None:
        """Computes top and bottom extremes, consistent gap definition, and conditional median (>=5 stocks only)."""
        vals = self._filter_plausible_values(row)
        if len(vals) < 2:
            return None

        vals.sort(key=lambda x: x[1], reverse=True)
        top = vals[0]
        bot = vals[-1]
        top_name = self.instruments.get(top[0], "Company")
        bot_name = self.instruments.get(bot[0], "Company")
        top_val = top[1]
        bot_val = bot[1]
        val_list = [v[1] for v in vals]
        median_val = calculate_median(val_list)

        label = getattr(row, "plain_label", row.metric_id)
        u = row.unit.lower()

        # Ratio or Positive Multiple: state both values and the ratio with relative wording
        if u in ("ratio", "x") and bot_val > 0:
            gap_ratio = (top_val / bot_val).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
            rel_phrase = relative_ratio_phrase(gap_ratio)
            med_suffix = f" (group median: {median_val.quantize(Decimal('0.1'))}x)" if len(vals) >= 5 else ""
            text = (
                f"On {label}, {top_name} recorded {top_val.quantize(Decimal('0.1'))}x "
                f"versus {bot_val.quantize(Decimal('0.1'))}x for {bot_name}, {gap_ratio}x ({rel_phrase}){med_suffix}."
            )
            significance = Decimal("5.0") + gap_ratio
        elif u in ("percent", "%"):
            diff = (top_val - bot_val).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
            med_suffix = f" (group median: {median_val.quantize(Decimal('0.1'))} percent)" if len(vals) >= 5 else ""
            text = (
                f"On {label}, {top_name} observed {top_val.quantize(Decimal('0.1'))} percent compared to "
                f"{bot_val.quantize(Decimal('0.1'))} percent for {bot_name}, "
                f"a difference of {diff} percentage points{med_suffix}."
            )
            significance = Decimal("4.0") + (diff / Decimal("10"))
        else:
            diff = (top_val - bot_val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            med_suffix = f" (group median: {format_metric_value(median_val, row.unit)})" if len(vals) >= 5 else ""
            text = (
                f"On {label}, observations range from {format_metric_value(bot_val, row.unit)} ({bot_name}) "
                f"to {format_metric_value(top_val, row.unit)} ({top_name}), "
                f"a difference of {format_metric_value(diff, row.unit)}{med_suffix}."
            )
            significance = Decimal("3.0")

        val_ids = [v[2] for v in vals if v[2]]
        return InsightObject(
            insight_id=f"ins_{counter}",
            type=InsightType.SPREAD,
            instrument_ids=[top[0], bot[0]],
            metric_ids=[row.metric_id],
            value_ids=val_ids,
            text=text,
            significance_score=significance,
            education_note_id=row.metric_id.replace("_", "-"),
        )

    def _analyze_outliers(self, row: Any, counter: int) -> InsightObject | None:
        """Detects observations exceeding 1.5 MAD and at least 20% from median (>=5 stocks only)."""
        vals = self._filter_plausible_values(row)
        if len(vals) < 5:
            return None

        val_list = [v[1] for v in vals]
        med = calculate_median(val_list)
        deviations = [abs(v - med) for v in val_list]
        mad = calculate_median(deviations)

        if mad == 0:
            return None

        for iid, v_dec, vid in vals:
            dev = abs(v_dec - med)
            if dev > (Decimal("1.5") * mad):
                if med != 0 and (dev / abs(med)) >= Decimal("0.20"):
                    name = self.instruments.get(iid, "Company")
                    label = getattr(row, "plain_label", row.metric_id)
                    disp = format_metric_value(v_dec, row.unit)
                    med_disp = format_metric_value(med, row.unit)
                    direction = "above" if v_dec > med else "below"
                    text = (
                        f"{name} is an outlier on {label} at {disp}, "
                        f"substantially {direction} the group median of {med_disp}."
                    )
                    return InsightObject(
                        insight_id=f"ins_{counter}",
                        type=InsightType.OUTLIER,
                        instrument_ids=[iid],
                        metric_ids=[row.metric_id],
                        value_ids=[vid] if vid else [],
                        text=text,
                        significance_score=Decimal("6.0") + (dev / mad),
                        education_note_id=row.metric_id.replace("_", "-"),
                    )
        return None

    def _analyze_ownership(self, counter: int) -> InsightObject | None:
        """Compares institutional (FII + DII) or promoter shareholding spreads."""
        fii_row = next((r for r in self.rows if r.metric_id == "fii_holding"), None)
        if not fii_row:
            return None

        vals = self._filter_plausible_values(fii_row)
        if len(vals) < 2:
            return None

        vals.sort(key=lambda x: x[1], reverse=True)
        top = vals[0]
        bot = vals[-1]
        spread = (top[1] - bot[1]).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)

        top_name = self.instruments.get(top[0], "Company")
        bot_name = self.instruments.get(bot[0], "Company")

        text = (
            f"On institutional shareholding, foreign institutional ownership ranges from "
            f"{bot[1].quantize(Decimal('0.1'))} percent in {bot_name} to "
            f"{top[1].quantize(Decimal('0.1'))} percent in {top_name}, "
            f"a difference of {spread} percentage points."
        )

        return InsightObject(
            insight_id=f"ins_{counter}",
            type=InsightType.OWNERSHIP,
            instrument_ids=[top[0], bot[0]],
            metric_ids=["fii_holding"],
            value_ids=[top[2], bot[2]] if (top[2] and bot[2]) else [],
            text=text,
            significance_score=Decimal("4.5"),
            education_note_id="fii-holding",
        )

    def _analyze_patterns(self, counter: int) -> list[InsightObject]:
        """Detects factual co-movements (e.g. valuation vs returns)."""
        pe_row = next((r for r in self.rows if r.metric_id == "pe_trailing"), None)
        ret_row = next((r for r in self.rows if r.metric_id == "return_1y"), None)

        if not pe_row or not ret_row:
            return []

        pe_vals = self._filter_plausible_values(pe_row)
        ret_vals = self._filter_plausible_values(ret_row)

        pe_map = {v[0]: (v[1], v[2]) for v in pe_vals}
        ret_map = {v[0]: (v[1], v[2]) for v in ret_vals}

        common = [i for i in pe_map if i in ret_map]
        if len(common) < 2:
            return []

        highest_pe_id = max(common, key=lambda i: pe_map[i][0])
        highest_ret_id = max(common, key=lambda i: ret_map[i][0])

        insights = []
        if highest_pe_id == highest_ret_id:
            name = self.instruments.get(highest_pe_id, "Company")
            pe_val = pe_map[highest_pe_id][0].quantize(Decimal("0.1"))
            ret_val = ret_map[highest_pe_id][0].quantize(Decimal("0.1"))
            text = (
                f"{name} observed both the highest valuation multiple (P/E of {pe_val}x) "
                f"and the strongest 1-year price performance at {ret_val} percent among compared peers."
            )
            insights.append(
                InsightObject(
                    insight_id=f"ins_{counter}",
                    type=InsightType.PATTERN,
                    instrument_ids=[highest_pe_id],
                    metric_ids=["pe_trailing", "return_1y"],
                    value_ids=[pe_map[highest_pe_id][1], ret_map[highest_pe_id][1]],
                    text=text,
                    significance_score=Decimal("5.5"),
                    education_note_id="pe-ratio",
                )
            )
        return insights

    def _analyze_time_context(self, counter: int) -> InsightObject | None:
        """Analyzes multi-year return continuity (1Y vs 3Y CAGR)."""
        r1_row = next((r for r in self.rows if r.metric_id == "return_1y"), None)
        r3_row = next((r for r in self.rows if r.metric_id == "cagr_3y"), None)

        if not r1_row or not r3_row:
            return None

        r1_vals = self._filter_plausible_values(r1_row)
        r3_vals = self._filter_plausible_values(r3_row)
        r1_map = {v[0]: (v[1], v[2]) for v in r1_vals}
        r3_map = {v[0]: (v[1], v[2]) for v in r3_vals}

        common = [i for i in r1_map if i in r3_map]
        if not common:
            return None

        # Pick top 3Y compounder
        top_id = max(common, key=lambda i: r3_map[i][0])
        name = self.instruments.get(top_id, "Company")
        v1_disp = f"{r1_map[top_id][0].quantize(Decimal('0.1'))} percent"
        v3_disp = f"{r3_map[top_id][0].quantize(Decimal('0.1'))} percent"

        text = (
            f"Over multi-year horizons, {name} registered a 3-year CAGR of {v3_disp}, "
            f"paired with a 1-year return of {v1_disp}."
        )

        return InsightObject(
            insight_id=f"ins_{counter}",
            type=InsightType.TIME_CONTEXT,
            instrument_ids=[top_id],
            metric_ids=["return_1y", "cagr_3y"],
            value_ids=[r1_map[top_id][1], r3_map[top_id][1]] if (r1_map[top_id][1] and r3_map[top_id][1]) else [],
            text=text,
            significance_score=Decimal("4.2"),
            education_note_id="cagr",
        )

    def _analyze_data_limits(self, counter: int) -> InsightObject | None:
        """Notes institutional sector exclusions or absent metrics without blame."""
        if self.all_financial:
            text = (
                "Debt-to-Equity is not applicable for banking and financial lending institutions "
                "because customer deposits serve as operating funding liabilities rather than industrial debt."
            )
            return InsightObject(
                insight_id=f"ins_{counter}",
                type=InsightType.DATA_LIMITS,
                instrument_ids=list(self.instruments.keys()),
                metric_ids=["debt_to_equity"],
                value_ids=[],
                text=text,
                significance_score=Decimal("1.5"),
                education_note_id="debt-to-equity",
            )
        return None

    def generate_simple_summary(self) -> dict[str, Any]:
        """Generates a plain-language beginner summary conforming strictly to M2.4e rules.
        
        Rules:
        - One natural lead sentence a person would say aloud.
        - At most 3 takeaways, 1 idea and <=2 numbers each, relative wording.
        - Trimmed one-sentence plain meaning from glossary.
        - Zero banned statistics words (median, spread, percentage points, etc.).
        - Zero bracketed definitions.
        - One source marker per takeaway.
        - 2 or 3 suggested questions opening chatbot with context.
        - Total word count <= 120 words.
        """
        inst_names = list(self.instruments.values())
        inst_count = len(inst_names)

        # 1. Natural Lead Sentence: only mention valuation / margins when real values exist for both
        def _has_values(metric_id: str) -> bool:
            row = next((r for r in self.rows if r.metric_id == metric_id), None)
            return bool(row) and sum(
                1 for vo in row.values.values() if vo is not None and getattr(vo, "value", None) is not None
            ) >= 2

        has_pe, has_margin = _has_values("pe_trailing"), _has_values("net_profit_margin")
        if not has_pe and not has_margin:
            lead = (
                "Here is how the two companies compare on their recent share-price history."
                if inst_count == 2
                else "Here is how these companies compare on their recent share-price history."
            )
        elif not has_margin:
            lead = (
                "Both companies differ in what investors pay for each rupee of profit."
                if inst_count == 2
                else "These companies differ in what investors pay for each rupee of profit."
            )
        elif not has_pe:
            lead = (
                "Both companies differ in how much profit they keep from sales."
                if inst_count == 2
                else "These companies differ in how much profit they keep from sales."
            )
        elif self.all_financial:
            lead = "Both are large banks, but they differ a lot in what investors pay for each rupee of profit." if inst_count == 2 else "These financial institutions differ significantly in what investors pay for each rupee of profit."
        else:
            sec_set = {s for s in self.sectors.values() if s}
            if len(sec_set) == 1 and "" not in sec_set:
                sec_name = list(sec_set)[0]
                lead = f"Both operate in the {sec_name} sector, but they differ noticeably in their valuation and profit margins." if inst_count == 2 else f"These {sec_name} companies differ noticeably in their valuation and profit margins."
            else:
                lead = "Both companies differ noticeably in what investors pay for each rupee of profit and how much profit they keep from sales." if inst_count == 2 else "These companies differ noticeably in their valuation and profit margins."

        takeaways = []
        questions = []

        # Priority 1: Valuation (P/E)
        pe_row = next((r for r in self.rows if r.metric_id == "pe_trailing"), None)
        if pe_row:
            pe_vals = self._filter_plausible_values(pe_row)
            if len(pe_vals) >= 2:
                pe_vals.sort(key=lambda x: x[1], reverse=True)
                top = pe_vals[0]
                bot = pe_vals[-1]
                if bot[1] > 0:
                    ratio = (top[1] / bot[1]).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
                    rel = relative_ratio_phrase(ratio)
                    top_name = self.instruments.get(top[0], "Company")
                    bot_name = self.instruments.get(bot[0], "Company")
                    t_text = f"{top_name} trades at {top[1].quantize(Decimal('0.1'))}x annual earnings versus {bot[1].quantize(Decimal('0.1'))}x for {bot_name}, {rel}."
                    t_meaning = "P/E shows how many rupees investors pay today for each rupee of annual profit."
                    v_ids = [top[2]] if top[2] else ([bot[2]] if bot[2] else [])
                    takeaways.append({
                        "text": t_text,
                        "plain_meaning": t_meaning,
                        "metric_id": "pe_trailing",
                        "term_id": "pe-ratio",
                        "value_ids": v_ids,
                    })
                    questions.append("What does P/E mean?")

        # Priority 2: Profit kept from sales (Net Margin)
        npm_row = next((r for r in self.rows if r.metric_id == "net_profit_margin"), None)
        if npm_row and len(takeaways) < 3:
            npm_vals = self._filter_plausible_values(npm_row)
            if len(npm_vals) >= 2:
                npm_vals.sort(key=lambda x: x[1], reverse=True)
                top = npm_vals[0]
                bot = npm_vals[-1]
                top_p = int(round(float(top[1])))
                bot_p = int(round(float(bot[1])))
                top_name = self.instruments.get(top[0], "Company")
                bot_name = self.instruments.get(bot[0], "Company")
                t_text = f"{top_name} keeps {top_p} paise of every rupee of sales as profit versus {bot_p} paise for {bot_name}."
                t_meaning = "Net margin shows how much profit a company keeps from each rupee of sales."
                v_ids = [top[2]] if top[2] else ([bot[2]] if bot[2] else [])
                takeaways.append({
                    "text": t_text,
                    "plain_meaning": t_meaning,
                    "metric_id": "net_profit_margin",
                    "term_id": "net-profit-margin",
                    "value_ids": v_ids,
                })
                questions.append("Why do profit margins matter?")

        # Priority 3: Size (Market Cap)
        mcap_row = next((r for r in self.rows if r.metric_id == "market_cap"), None)
        if mcap_row and len(takeaways) < 3:
            mcap_vals = self._filter_plausible_values(mcap_row)
            if len(mcap_vals) >= 2:
                mcap_vals.sort(key=lambda x: x[1], reverse=True)
                top = mcap_vals[0]
                bot = mcap_vals[-1]
                if bot[1] > 0:
                    ratio = (top[1] / bot[1]).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
                    rel = relative_ratio_phrase(ratio)
                    top_name = self.instruments.get(top[0], "Company")
                    bot_name = self.instruments.get(bot[0], "Company")
                    t_text = f"{top_name} has a market size of ₹{format_indian_number(top[1])} crore versus ₹{format_indian_number(bot[1])} crore for {bot_name}, {rel}."
                    t_meaning = "Market size is the total value of all company shares."
                    v_ids = [top[2]] if top[2] else ([bot[2]] if bot[2] else [])
                    takeaways.append({
                        "text": t_text,
                        "plain_meaning": t_meaning,
                        "metric_id": "market_cap",
                        "term_id": "market-capitalization",
                        "value_ids": v_ids,
                    })
                    questions.append("What is market capitalization?")

        # Priority 4: 1-Year Price Move (return_1y)
        r1_row = next((r for r in self.rows if r.metric_id == "return_1y"), None)
        if r1_row and len(takeaways) < 3:
            r1_vals = self._filter_plausible_values(r1_row)
            if len(r1_vals) >= 2:
                r1_vals.sort(key=lambda x: x[1], reverse=True)
                top = r1_vals[0]
                bot = r1_vals[-1]
                top_name = self.instruments.get(top[0], "Company")
                bot_name = self.instruments.get(bot[0], "Company")
                t_text = f"Over the past year, {top_name} shares moved {top[1].quantize(Decimal('0.1'))} percent versus {bot[1].quantize(Decimal('0.1'))} percent for {bot_name}."
                t_meaning = "1-year return shows the percentage change in the share price over the past twelve months."
                v_ids = [top[2]] if top[2] else ([bot[2]] if bot[2] else [])
                takeaways.append({
                    "text": t_text,
                    "plain_meaning": t_meaning,
                    "metric_id": "return_1y",
                    "term_id": "1-year-return",
                    "value_ids": v_ids,
                })
                questions.append("How do 1-year returns compare?")

        # Priority 5: Price bumpiness (Beta)
        beta_row = next((r for r in self.rows if r.metric_id == "beta_nifty"), None)
        if beta_row and len(takeaways) < 3:
            b_vals = self._filter_plausible_values(beta_row)
            if len(b_vals) >= 2:
                b_vals.sort(key=lambda x: x[1], reverse=True)
                top = b_vals[0]
                bot = b_vals[-1]
                top_name = self.instruments.get(top[0], "Company")
                bot_name = self.instruments.get(bot[0], "Company")
                t_text = f"{top_name} has price bumpiness of {top[1].quantize(Decimal('0.1'))} versus {bot[1].quantize(Decimal('0.1'))} for {bot_name} compared to the wider market."
                t_meaning = "Beta shows how strongly a stock price swings compared to moves in the wider market."
                v_ids = [top[2]] if top[2] else ([bot[2]] if bot[2] else [])
                takeaways.append({
                    "text": t_text,
                    "plain_meaning": t_meaning,
                    "metric_id": "beta_nifty",
                    "term_id": "beta",
                    "value_ids": v_ids,
                })
                questions.append("How does beta indicate risk?")

        # Priority 6: Who owns it (Promoter Holding)
        prom_row = next((r for r in self.rows if r.metric_id == "promoter_holding"), None)
        if prom_row and len(takeaways) < 3:
            p_vals = self._filter_plausible_values(prom_row)
            if len(p_vals) >= 2:
                p_vals.sort(key=lambda x: x[1], reverse=True)
                top = p_vals[0]
                bot = p_vals[-1]
                top_name = self.instruments.get(top[0], "Company")
                bot_name = self.instruments.get(bot[0], "Company")
                t_text = f"Founders own {top[1].quantize(Decimal('0.1'))} percent of {top_name} versus {bot[1].quantize(Decimal('0.1'))} percent of {bot_name}."
                t_meaning = "Promoter holding shows what portion of shares is owned by company founders or controlling groups."
                v_ids = [top[2]] if top[2] else ([bot[2]] if bot[2] else [])
                takeaways.append({
                    "text": t_text,
                    "plain_meaning": t_meaning,
                    "metric_id": "promoter_holding",
                    "term_id": "promoter-holding",
                    "value_ids": v_ids,
                })
                questions.append("Why does promoter ownership matter?")

        # Limit to at most 3 takeaways and at most 3 questions
        takeaways = takeaways[:3]
        if not questions:
            questions = ["What does P/E mean?", "Why do profit margins matter?"]
        questions = questions[:3]

        # Names like "Axis Bank Ltd." at the end of a sentence would otherwise produce ".."
        for t in takeaways:
            if isinstance(t, dict) and isinstance(t.get("text"), str):
                t["text"] = _tidy_sentence_end(t["text"])
        lead = _tidy_sentence_end(lead)

        return {
            "lead_sentence": lead,
            "takeaways": takeaways,
            "suggested_questions": questions,
        }
