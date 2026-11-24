"""Entity Resolution Service.

Implements the strict multi-tier entity resolution pipeline:
1. Exact CIN or ISIN match -> AUTO_RESOLVED (EXACT_ID)
2. Exact normalized approved alias match -> AUTO_RESOLVED (APPROVED_ALIAS)
3. RapidFuzz candidate suggestions -> NEEDS_REVIEW (FUZZY_SUGGESTION, NEVER auto-merged)
4. Legitimate new entity -> PENDING entity created, marked NEEDS_REVIEW (NEW_ENTITY)
5. Type Guard validation (PERSON vs COMPANY constraints)
6. Preserves original mention strings on facts and decisions
"""

import logging
from collections.abc import Sequence
from typing import Any

from rapidfuzz import fuzz

from app.models.entities import (
    AliasStatus,
    EntityStatus,
    EntityType,
    ResolutionDecision,
    ResolutionMethod,
    ResolutionStatus,
)
from app.models.extraction import CandidateFact
from app.repositories.entity_repository import EntityRepository
from app.services.m1_extraction.normalizer import (
    CIN_REGEX,
    ISIN_REGEX,
    NormalizedMention,
    normalize_mention,
)
from app.services.m1_extraction.type_guard import validate_relation_entity_types

logger = logging.getLogger(__name__)

# Known noise/junk mentions to ignore from entity creation
JUNK_MENTIONS = {
    "",
    "-",
    "--",
    "na",
    "n/a",
    "nil",
    "none",
    "null",
    "total",
    "sub total",
    "sub-total",
    "all",
    "others",
}


class EntityResolutionService:
    """Orchestrates mention normalization, strict resolution ordering, and fact linking."""

    def __init__(
        self,
        repository: EntityRepository,
        fuzzy_threshold: float = 70.0,
    ) -> None:
        self.repo = repository
        self.fuzzy_threshold = fuzzy_threshold

    async def resolve_single_mention(
        self,
        raw_mention: str,
        decided_by: str = "system:entity_resolver",
    ) -> ResolutionDecision:
        """Resolves a single raw mention following strict resolution priority.

        Never auto-merges on fuzzy score alone.
        """
        mention = raw_mention.strip() if raw_mention else ""
        norm_result: NormalizedMention = normalize_mention(mention)
        norm_text = norm_result.normalized_text

        # 0. Check for empty or junk strings
        if not norm_text or norm_text in JUNK_MENTIONS:
            return await self.repo.save_decision(
                mention_text=mention,
                candidate_entity_id=None,
                method=ResolutionMethod.NEW_ENTITY,
                score=None,
                status=ResolutionStatus.NEEDS_REVIEW,
                decided_by=decided_by,
                details={"reason": "JUNK_OR_NOISE"},
            )

        # 1. Tier 1: Exact CIN match
        if CIN_REGEX.match(mention.upper()):
            cin_entity = await self.repo.get_entity_by_cin(mention)
            if cin_entity:
                return await self.repo.save_decision(
                    mention_text=mention,
                    candidate_entity_id=cin_entity.entity_id,
                    method=ResolutionMethod.EXACT_ID,
                    score=100.0,
                    status=ResolutionStatus.AUTO_RESOLVED,
                    decided_by=decided_by,
                    details={"matched_field": "cin", "canonical_name": cin_entity.canonical_name},
                )

        # 2. Tier 1: Exact ISIN match
        if ISIN_REGEX.match(mention.upper()):
            isin_entity = await self.repo.get_entity_by_isin(mention)
            if isin_entity:
                return await self.repo.save_decision(
                    mention_text=mention,
                    candidate_entity_id=isin_entity.entity_id,
                    method=ResolutionMethod.EXACT_ID,
                    score=100.0,
                    status=ResolutionStatus.AUTO_RESOLVED,
                    decided_by=decided_by,
                    details={
                        "matched_field": "isin",
                        "canonical_name": isin_entity.canonical_name,
                    },
                )

        # 3. Tier 2: Exact Match on APPROVED Normalized Alias
        alias_match = await self.repo.find_approved_alias_match(norm_text)
        if alias_match:
            alias_rec, entity_rec = alias_match
            return await self.repo.save_decision(
                mention_text=mention,
                candidate_entity_id=entity_rec.entity_id,
                method=ResolutionMethod.APPROVED_ALIAS,
                score=100.0,
                status=ResolutionStatus.AUTO_RESOLVED,
                decided_by=decided_by,
                details={
                    "matched_alias_id": alias_rec.alias_id,
                    "matched_alias_text": alias_rec.alias_text,
                    "canonical_name": entity_rec.canonical_name,
                },
            )

        # 4. Tier 3: Fuzzy Suggestions with RapidFuzz (NEVER auto-merged)
        approved_aliases = await self.repo.get_all_approved_aliases_with_entities()
        suggestions: list[dict[str, Any]] = []

        for alias_rec, entity_rec in approved_aliases:
            token_set = fuzz.token_set_ratio(norm_text, alias_rec.normalized_alias)
            # Avoid partial_ratio false positives on short acronyms/aliases (< 5 chars)
            if min(len(norm_text), len(alias_rec.normalized_alias)) >= 5:
                partial = fuzz.partial_ratio(norm_text, alias_rec.normalized_alias)
            else:
                partial = 0.0
            combined_score = max(token_set, partial)

            if combined_score >= self.fuzzy_threshold:
                suggestions.append(
                    {
                        "entity_id": entity_rec.entity_id,
                        "canonical_name": entity_rec.canonical_name,
                        "alias_text": alias_rec.alias_text,
                        "token_set_ratio": float(token_set),
                        "partial_ratio": float(partial),
                        "score": float(combined_score),
                    }
                )

        if suggestions:
            # Sort descending by score
            suggestions.sort(key=lambda x: x["score"], reverse=True)
            best = suggestions[0]
            # INVARIANT: Mark NEEDS_REVIEW; NEVER auto-merge on fuzzy score alone
            return await self.repo.save_decision(
                mention_text=mention,
                candidate_entity_id=best["entity_id"],
                method=ResolutionMethod.FUZZY_SUGGESTION,
                score=best["score"],
                status=ResolutionStatus.NEEDS_REVIEW,
                decided_by=decided_by,
                details={
                    "top_match_canonical": best["canonical_name"],
                    "suggestions": suggestions[:5],
                },
            )

        # 5. Tier 4: New Entity Candidate (Legitimate mention with no existing match)
        # Verify mention looks like a legitimate new entity (has letters and length >= 3)
        has_letters = any(c.isalpha() for c in mention)
        if len(norm_text) >= 3 and has_letters:
            entity_type = norm_result.entity_type_hint or (
                EntityType.PERSON if norm_result.is_person_candidate else EntityType.COMPANY
            )
            new_entity = await self.repo.create_entity(
                canonical_name=mention,
                entity_type=entity_type,
                status=EntityStatus.PENDING,
            )
            await self.repo.add_alias(
                entity_id=new_entity.entity_id,
                alias_text=mention,
                status=AliasStatus.PENDING,
            )
            return await self.repo.save_decision(
                mention_text=mention,
                candidate_entity_id=new_entity.entity_id,
                method=ResolutionMethod.NEW_ENTITY,
                score=None,
                status=ResolutionStatus.NEEDS_REVIEW,
                decided_by=decided_by,
                details={
                    "proposed_entity_id": new_entity.entity_id,
                    "proposed_canonical_name": mention,
                    "entity_type": entity_type.value,
                },
            )

        # Fallback: unresolvable noise
        return await self.repo.save_decision(
            mention_text=mention,
            candidate_entity_id=None,
            method=ResolutionMethod.NEW_ENTITY,
            score=None,
            status=ResolutionStatus.NEEDS_REVIEW,
            decided_by=decided_by,
            details={"reason": "UNRESOLVABLE_NOISE"},
        )

    async def resolve_mentions_batch(
        self,
        mentions: Sequence[str],
        decided_by: str = "system:entity_resolver",
    ) -> list[ResolutionDecision]:
        """Resolves a list of mentions, caching decisions within the session."""
        results: list[ResolutionDecision] = []
        for m in mentions:
            decision = await self.resolve_single_mention(m, decided_by=decided_by)
            results.append(decision)
        return results

    async def resolve_candidate_facts(
        self,
        facts: Sequence[CandidateFact],
        decided_by: str = "system:entity_resolver",
    ) -> dict[str, Any]:
        """Resolves subject and object mentions across candidate facts.

        - Fills subject_entity_id / object_entity_id only when AUTO_RESOLVED and type guard passes.
        - Preserves the original mention verbatim.
        - Idempotent.
        """
        stats = {
            "total_facts": len(facts),
            "subjects_auto_resolved": 0,
            "subjects_needs_review": 0,
            "objects_auto_resolved": 0,
            "objects_needs_review": 0,
            "type_guard_blocked": 0,
        }

        # Cache decisions for identical mentions within the run
        decision_cache: dict[str, ResolutionDecision] = {}

        for fact in facts:
            # 1. Resolve subject mention
            subj_mention = fact.subject_mention
            if subj_mention not in decision_cache:
                decision_cache[subj_mention] = await self.resolve_single_mention(
                    subj_mention, decided_by=decided_by
                )
            subj_dec = decision_cache[subj_mention]

            # 2. Resolve object mention
            obj_mention = fact.object_mention
            if obj_mention not in decision_cache:
                decision_cache[obj_mention] = await self.resolve_single_mention(
                    obj_mention, decided_by=decided_by
                )
            obj_dec = decision_cache[obj_mention]

            # Determine entity types for type guard
            subj_type: EntityType | None = None
            if subj_dec.candidate_entity_id:
                ent = await self.repo.get_entity_by_id(subj_dec.candidate_entity_id)
                subj_type = ent.entity_type if ent else None

            obj_type: EntityType | None = None
            if obj_dec.candidate_entity_id:
                ent = await self.repo.get_entity_by_id(obj_dec.candidate_entity_id)
                obj_type = ent.entity_type if ent else None

            # 3. Type Guard Validation
            is_valid, conflict_reason = validate_relation_entity_types(
                subject_type=subj_type,
                relation_type=fact.relation_type,
                object_type=obj_type,
            )

            if not is_valid:
                stats["type_guard_blocked"] += 1
                logger.warning(
                    "Fact %s blocked by Type Guard: %s", fact.candidate_id, conflict_reason
                )
                # Keep entity IDs null due to type conflict
                continue

            # 4. Fill entity IDs only if AUTO_RESOLVED
            if subj_dec.status == ResolutionStatus.AUTO_RESOLVED and subj_dec.candidate_entity_id:
                fact.subject_entity_id = subj_dec.candidate_entity_id
                stats["subjects_auto_resolved"] += 1
            else:
                stats["subjects_needs_review"] += 1

            if obj_dec.status == ResolutionStatus.AUTO_RESOLVED and obj_dec.candidate_entity_id:
                fact.object_entity_id = obj_dec.candidate_entity_id
                stats["objects_auto_resolved"] += 1
            else:
                stats["objects_needs_review"] += 1

        await self.repo.session.flush()
        return stats
