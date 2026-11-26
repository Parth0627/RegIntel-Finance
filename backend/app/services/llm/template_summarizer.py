"""Deterministic Template Summarizer v2 for M2.4c & M2.4e.

Last-resort deterministic summarizer that generates factual, non-advisory,
citation-grounded comparison summaries directly from the Fact Pack's computed insights.
Guaranteed to pass all validation checks without any external LLM call.
"""

from app.schemas.llm import (
    AudienceBullet,
    FactPack,
    LlmSummaryPayload,
    SimpleTakeaway,
    SummaryBullet,
    SummarySection,
)


class TemplateSummarizer:
    """Generates rich, insight-driven comparison summaries deterministically."""

    def generate(self, pack: FactPack) -> LlmSummaryPayload:
        sections: list[SummarySection] = []
        beginner_bullets: list[AudienceBullet] = []
        expert_bullets: list[AudienceBullet] = []

        insights = pack.insights or []
        ed_notes = pack.education_notes or {}

        # 1. Headline: Exactly one sentence highlighting the primary difference
        headline_bullets: list[SummaryBullet] = []
        if insights:
            top_ins = insights[0]
            headline_bullets.append(
                SummaryBullet(
                    text=top_ins["text"],
                    value_ids=top_ins.get("value_ids", []),
                    instrument_ids=top_ins.get("instrument_ids", []),
                )
            )
        else:
            comp_names = ", ".join(i.canonical_name for i in pack.instruments[:2])
            headline_bullets.append(
                SummaryBullet(
                    text=f"A financial parameter comparison between {comp_names}.",
                    value_ids=[],
                    instrument_ids=[i.id for i in pack.instruments[:2]],
                )
            )

        sections.append(
            SummarySection(
                key="headline",
                title="Headline",
                bullets=headline_bullets,
            )
        )

        # 2. What Stands Out: Factual insights with glossary context (deduplicated from headline!)
        stands_out_bullets: list[SummaryBullet] = []
        # Exclude insights[0] so headline is NOT repeated in What Stands Out
        insight_slice = insights[1:6] if pack.tier == "BEGINNER" else insights[1:8]

        for ins in insight_slice:
            b_text = ins["text"]
            # Append glossary explanation only to the metric it explains
            mids = ins.get("metric_ids", [])
            if mids:
                mid = mids[0]
                note = ed_notes.get(mid, {}).get("plain_meaning")
                if note:
                    if not note.endswith("."):
                        note += "."
                    if note.lower() not in b_text.lower():
                        b_text = f"{b_text} ({note})"

            stands_out_bullets.append(
                SummaryBullet(
                    text=b_text,
                    value_ids=ins.get("value_ids", []),
                    instrument_ids=ins.get("instrument_ids", []),
                )
            )

        # If no additional computed insights, fallback to leader rows without duplicating headline
        if not stands_out_bullets:
            for lead in pack.leaders[:4]:
                statement = lead.get("statement")
                if not statement:
                    statement = f"On {lead['metric_name']}, {lead.get('leader_name', 'Leading company')} observed {lead.get('label', 'favorable measure')}."
                stands_out_bullets.append(
                    SummaryBullet(
                        text=statement,
                        value_ids=[],
                        instrument_ids=[lead["leader_instrument_id"]] if lead.get("leader_instrument_id") else [],
                    )
                )

        sections.append(
            SummarySection(
                key="what_stands_out",
                title="What Stands Out",
                bullets=stands_out_bullets,
            )
        )

        # 3. Why Numbers Like These Differ: General educational concepts (labelled as general)
        why_bullets = [
            SummaryBullet(
                text="General educational context: Disparities in valuation multiples, return profiles, and profit margins typically stem from differences in business scale, asset quality, pricing power, and return on equity (ROE).",
                value_ids=[],
                instrument_ids=[],
            )
        ]
        sections.append(
            SummarySection(
                key="why_numbers_differ",
                title="Why Numbers Like These Differ",
                bullets=why_bullets,
            )
        )

        # 4. Worth Looking at Next: Analysis checklist (not advice)
        worth_bullets = [
            SummaryBullet(
                text="Checklist for further analysis: Learners examining these companies can review multi-year cash flow stability, institutional ownership trends, and debt service coverage.",
                value_ids=[],
                instrument_ids=[],
            )
        ]
        sections.append(
            SummarySection(
                key="worth_looking_at_next",
                title="Worth Looking at Next",
                bullets=worth_bullets,
            )
        )

        # 5. Not Available or Not Applicable (hide when empty, no empty filler!)
        limit_bullets: list[SummaryBullet] = []
        for gap in pack.data_gaps:
            limit_bullets.append(
                SummaryBullet(
                    text=gap if gap.endswith(".") else f"{gap}.",
                    value_ids=[],
                    instrument_ids=[],
                )
            )
        for warn in pack.comparability_warnings:
            limit_bullets.append(
                SummaryBullet(
                    text=f"Comparability notice: {warn.rstrip('.')}.",
                    value_ids=[],
                    instrument_ids=[],
                )
            )

        if limit_bullets:
            sections.append(
                SummarySection(
                    key="not_available_or_applicable",
                    title="Not Available or Not Applicable",
                    bullets=limit_bullets,
                )
            )

        # Build Simple (Beginner) Summary from FactPack.simple_summary
        simple_data = pack.simple_summary or {}
        lead_sentence = simple_data.get("lead_sentence") or "A side-by-side look at these companies, using the data available."
        raw_takeaways = simple_data.get("takeaways", [])
        simple_takeaways: list[SimpleTakeaway] = []
        for t in raw_takeaways:
            st = SimpleTakeaway(
                text=t.get("text", ""),
                plain_meaning=t.get("plain_meaning"),
                metric_id=t.get("metric_id"),
                term_id=t.get("term_id"),
                value_ids=t.get("value_ids", []),
            )
            simple_takeaways.append(st)
            beginner_bullets.append(
                AudienceBullet(
                    text=f"{st.text} {st.plain_meaning}".strip() if st.plain_meaning else st.text,
                    value_ids=st.value_ids,
                )
            )

        suggested_questions = simple_data.get("suggested_questions", [
            "What does P/E mean?",
            "Why do profit margins matter?",
            "What is market capitalization?",
        ])

        # Build Expert Summary: non-duplicated bullets
        for b in stands_out_bullets:
            expert_bullets.append(
                AudienceBullet(
                    text=b.text,
                    value_ids=b.value_ids,
                )
            )

        return LlmSummaryPayload(
            sections=sections,
            beginner_summary=beginner_bullets,
            expert_summary=expert_bullets,
            data_gaps=pack.data_gaps,
            lead_sentence=lead_sentence,
            simple_takeaways=simple_takeaways,
            suggested_questions=suggested_questions,
        )
