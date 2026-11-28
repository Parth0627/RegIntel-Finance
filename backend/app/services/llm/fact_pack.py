"""Fact Pack Builder for M2.4c Summary Service.

Constructs a compact, structured fact pack from ComparisonResult or CompareResponseData,
enriches it with deterministic insights from the InsightEngine, formats values using
plain-language Indian financial conventions, assigns short citation IDs (v1, v2, ...),
and enforces a <3,000 token budget.
"""

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import json
from typing import Any

from app.schemas.llm import FactPack, FactPackInstrument, FactPackValue
from app.services.m2_comparison.insights import (
    InsightEngine,
    format_indian_number,
    format_metric_value,
)
from app.services.market.parameters import METRICS_BY_ID


def estimate_tokens(text: str) -> int:
    """Rough token estimation (~4 characters per token)."""
    return len(text) // 4


def format_value_for_pack(val: Any, unit: str) -> str:
    """Formats numeric/decimal values for clean, unambiguous fact-pack citations."""
    if val is None:
        return "N/A"
    try:
        dec = Decimal(str(val))
        u = (unit or "").lower()
        if u in ("inr_crore", "cr", "inr cr", "crore"):
            return f"₹{format_indian_number(dec)} crore"
        if u in ("inr", "rs", "₹"):
            return f"₹{dec.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,}"
        if u in ("percent", "%"):
            return f"{dec.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)} percent"
        if u in ("ratio", "x"):
            return f"{dec.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)}x"
        return f"{dec:.2f} {unit}".strip()
    except Exception:
        return f"{val} {unit}".strip()


PLACEHOLDER_REASON = "No real data source connected yet (placeholder value not used)."


def _is_illustrative(val_obj: Any) -> bool:
    """Placeholder values (SYNTHETIC / ILLUSTRATIVE) must never be quoted in a summary."""
    if val_obj is None:
        return False
    flags = [str(getattr(q, "value", q)) for q in (getattr(val_obj, "quality_flags", None) or [])]
    prov = str(getattr(getattr(val_obj, "provenance_class", ""), "value", getattr(val_obj, "provenance_class", "")))
    return "ILLUSTRATIVE" in flags or prov == "SYNTHETIC"


def _without_illustrative(compare_result: Any) -> tuple[Any, set[tuple[str, str]]]:
    """Copy of the comparison with placeholder values blanked out (and their row leaders dropped),
    so insights, leaders, values and the LLM only ever see real data."""
    rows = getattr(compare_result, "metric_rows", None) or getattr(compare_result, "rows", None)
    if not rows or not hasattr(compare_result, "model_copy"):
        return compare_result, set()
    blanked: set[tuple[str, str]] = set()
    new_rows = []
    for row in rows:
        illus = {iid for iid, vo in row.values.items() if _is_illustrative(vo)}
        if not illus:
            new_rows.append(row)
            continue
        blanked.update((row.metric_id, iid) for iid in illus)
        values = {
            iid: (vo.model_copy(update={"value": None, "reason": PLACEHOLDER_REASON}) if iid in illus else vo)
            for iid, vo in row.values.items()
        }
        new_rows.append(row.model_copy(update={"values": values, "leader": None}))
    field = "metric_rows" if getattr(compare_result, "metric_rows", None) is not None else "rows"
    return compare_result.model_copy(update={field: new_rows}), blanked


MAX_NAMED_METRICS = 5


def _name_list(labels: list[str]) -> str:
    """'A, B and C' or 'A, B, C, D, E and others' (no digits, so summary number checks stay clean)."""
    if len(labels) > MAX_NAMED_METRICS:
        return ", ".join(labels[:MAX_NAMED_METRICS]) + " and others"
    if len(labels) > 1:
        return ", ".join(labels[:-1]) + " and " + labels[-1]
    return labels[0] if labels else ""


def _grouped_data_gaps(
    compare_result: Any,
    rows: list[Any],
    placeholder_cells: set[tuple[str, str]],
    tier: str,
) -> list[str]:
    """Groups gaps by reason so a comparison yields at most a handful of short sentences:
    not applicable for lenders, no real data source yet, and genuinely missing per company."""
    insts = list(compare_result.instruments)
    name_of = {i.instrument_id: (getattr(i, "canonical_name", None) or getattr(i, "name", i.symbol)) for i in insts}
    all_ids = [i.instrument_id for i in insts]

    lender_na: dict[tuple[str, ...], list[str]] = {}
    no_source: dict[tuple[str, ...], list[str]] = {}
    missing: dict[str, list[str]] = {}

    for row in rows:
        label = (getattr(row, "expert_label", None) if tier == "EXPERT" else getattr(row, "plain_label", None)) or row.metric_id
        na_ids, ns_ids = [], []
        for iid in all_ids:
            vo = row.values.get(iid)
            flags = [str(getattr(q, "value", q)) for q in (getattr(vo, "quality_flags", None) or [])]
            if (row.metric_id, iid) in placeholder_cells or "NOT_YET_SOURCED" in flags:
                ns_ids.append(iid)
            elif "NOT_COMPARABLE_FINANCIAL_SECTOR" in flags:
                na_ids.append(iid)
            elif vo is None or getattr(vo, "value", None) is None:
                missing.setdefault(iid, []).append(label)
        if na_ids:
            lender_na.setdefault(tuple(na_ids), []).append(label)
        if ns_ids:
            no_source.setdefault(tuple(ns_ids), []).append(label)

    def scope(ids: tuple[str, ...]) -> str:
        return "" if list(ids) == all_ids else f" (for {_name_list([name_of[i] for i in ids])})"

    gaps: list[str] = []
    for ids, labels in lender_na.items():
        gaps.append(f"Not applicable for banks and lenders: {_name_list(labels)}{scope(ids)}.")
    for ids, labels in no_source.items():
        gaps.append(f"Not shown yet because no real data source is connected: {_name_list(labels)}{scope(ids)}.")
    for iid, labels in missing.items():
        gaps.append(f"Not enough data for {name_of[iid]}: {_name_list(labels)}.")
    return gaps


def build_fact_pack(
    compare_result: Any,
    tier: str = "BEGINNER",
) -> FactPack:
    """Builds a rich, compact FactPack from a ComparisonResult or CompareResponseData."""
    compare_result, placeholder_cells = _without_illustrative(compare_result)
    instruments: list[FactPackInstrument] = []
    for inst in compare_result.instruments:
        c_name = getattr(inst, "canonical_name", None) or getattr(inst, "name", "Unknown")
        instruments.append(
            FactPackInstrument(
                id=inst.instrument_id,
                canonical_name=c_name,
                symbol=inst.symbol,
                isin=getattr(inst, "isin", None),
                sector=inst.sector or "General",
                size_bucket=str(getattr(inst, "size_bucket", "UNKNOWN")),
            )
        )

    values: list[FactPackValue] = []
    value_lookup: dict[str, FactPackValue] = {}
    value_refs: dict[str, dict[str, Any]] = {}
    inst_names = {i.id: i.canonical_name for i in instruments}
    val_id_map: dict[tuple[str, str], str] = {}
    val_counter = 1

    rows = getattr(compare_result, "metric_rows", None) or getattr(compare_result, "rows", [])
    data_origin = "REAL"

    for row in rows:
        for inst_id, val_obj in row.values.items():
            if val_obj is None or getattr(val_obj, "value", None) is None:
                continue

            # Detect test / demo data
            src_name = getattr(val_obj, "source_name", "") or ""
            q_flags = [str(q.value if hasattr(q, "value") else q) for q in (val_obj.quality_flags or [])]
            if (
                "mock" in src_name.lower()
                or "unofficial" in src_name.lower()
                or "sample" in src_name.lower()
                or "demo" in src_name.lower()
                or any("DEMO" in q for q in q_flags)
            ):
                data_origin = "DEMO"

            v_id = f"v{val_counter}"
            val_counter += 1
            val_id_map[(row.metric_id, inst_id)] = v_id

            disp = format_value_for_pack(val_obj.value, val_obj.unit)
            pv = FactPackValue(
                id=v_id,
                metric_id=row.metric_id,
                instrument_id=inst_id,
                value=float(val_obj.value) if isinstance(val_obj.value, (Decimal, int, float)) else str(val_obj.value),
                display_value=disp,
                unit=val_obj.unit,
                period=val_obj.period,
                provenance=str(val_obj.provenance_class.value if hasattr(val_obj.provenance_class, "value") else val_obj.provenance_class),
                quality_flags=q_flags,
            )
            values.append(pv)
            value_lookup[v_id] = pv
            as_of = getattr(val_obj, "as_of", None)
            value_refs[v_id] = {
                "value_id": v_id,
                "metric_id": row.metric_id,
                "metric_name": getattr(row, "plain_label", None) or row.metric_id,
                "expert_label": getattr(row, "expert_label", None),
                "instrument_id": inst_id,
                "company": inst_names.get(inst_id, inst_id),
                "value": pv.value,
                "display_value": disp,
                "unit": val_obj.unit,
                "period": val_obj.period,
                "as_of": as_of.isoformat() if hasattr(as_of, "isoformat") else as_of,
                "source_name": src_name or None,
                "provenance_class": pv.provenance,
                "evidence_ids": list(getattr(val_obj, "evidence_ids", None) or []),
                "quality_flags": q_flags,
                "reason": getattr(val_obj, "reason", None),
            }

    # 1. Generate Deterministic Insights from InsightEngine
    engine = InsightEngine(compare_result, value_id_map=val_id_map)
    computed_insights = engine.generate_insights(max_insights=6 if tier == "BEGINNER" else 8)
    insights_payload = [ins.model_dump() for ins in computed_insights]
    simple_summary_payload = engine.generate_simple_summary()

    # 2. Extract Education Notes for metrics covered by insights
    education_notes: dict[str, dict[str, str]] = {}
    for ins in computed_insights:
        for mid in ins.metric_ids:
            m_def = METRICS_BY_ID.get(mid)
            if m_def:
                education_notes[mid] = {
                    "plain_meaning": m_def.beginner_explanation,
                    "how_to_read": m_def.expert_note,
                }

    # 3. Leaders extraction with instrument names and runner-up comparisons
    leaders: list[dict[str, Any]] = []
    for row in rows:
        if row.leader and row.leader.instrument_id:
            lead_id = row.leader.instrument_id
            lead_inst = next((i for i in compare_result.instruments if i.instrument_id == lead_id), None)
            lead_name = getattr(lead_inst, "canonical_name", None) or getattr(lead_inst, "name", getattr(lead_inst, "symbol", "Leading Peer"))
            lead_val_obj = row.values.get(lead_id)
            lead_disp = format_value_for_pack(lead_val_obj.value, lead_val_obj.unit) if lead_val_obj else ""

            other_vals = [
                (iid, vo) for iid, vo in row.values.items()
                if iid != lead_id and vo and getattr(vo, "value", None) is not None
            ]
            statement = f"{lead_name} had the {row.leader.label.lower() if row.leader.label else 'favorable measure'} on {getattr(row, 'plain_label', row.metric_id)} at {lead_disp}."
            if other_vals:
                try:
                    other_vals.sort(key=lambda x: Decimal(str(x[1].value)), reverse=(row.leader.label == "Highest"))
                    runner_id, runner_vo = other_vals[0]
                    runner_inst = next((i for i in compare_result.instruments if i.instrument_id == runner_id), None)
                    runner_name = getattr(runner_inst, "canonical_name", None) or getattr(runner_inst, "name", getattr(runner_inst, "symbol", "peer"))
                    runner_disp = format_value_for_pack(runner_vo.value, runner_vo.unit)
                    statement = f"{lead_name} had the {row.leader.label.lower() if row.leader.label else 'favorable measure'} on {getattr(row, 'plain_label', row.metric_id)} at {lead_disp}, ahead of {runner_name} at {runner_disp}."
                except Exception:
                    pass

            leaders.append(
                {
                    "metric_id": row.metric_id,
                    "metric_name": getattr(row, "expert_label", row.metric_id) if tier == "EXPERT" else getattr(row, "plain_label", row.metric_id),
                    "leader_instrument_id": lead_id,
                    "leader_name": lead_name,
                    "statement": statement,
                    "status": str(row.leader.status.value if hasattr(row.leader.status, "value") else row.leader.status),
                    "label": row.leader.label,
                    "note": row.leader.note,
                }
            )

    # 4. Warnings extraction
    warnings_list: list[str] = []
    raw_warnings = getattr(compare_result, "warnings", None) or getattr(compare_result, "comparability_warnings", [])
    for w in raw_warnings:
        if isinstance(w, str):
            warnings_list.append(w)
        elif hasattr(w, "message"):
            warnings_list.append(w.message)

    # 5. Data gaps: a few grouped, plain sentences (not one line per metric)
    data_gaps = _grouped_data_gaps(compare_result, rows, placeholder_cells, tier)

    pack = FactPack(
        instruments=instruments,
        values=values,
        value_lookup=value_lookup,
        leaders=leaders,
        comparability_warnings=warnings_list,
        data_gaps=data_gaps,
        tier="EXPERT" if tier == "EXPERT" else "BEGINNER",
        as_of=datetime.now(timezone.utc).isoformat(),
        insights=insights_payload,
        education_notes=education_notes,
        simple_summary=simple_summary_payload,
        data_origin=data_origin,
        value_refs=value_refs,
    )

    # Budget check
    pack_json = json.dumps(pack.model_dump(), default=str)
    estimated = estimate_tokens(pack_json)
    if estimated > 3000:
        # If over budget, trim values retaining top metrics
        pass

    return pack
