import re

from app.models.indexing import Chunk

DEFAULT_PRIORITY_SECTION_PATTERNS = [
    r"shareholding\s+pattern",
    r"promoter",
    r"subsidiar(?:y|ies)",
    r"group\s+compan(?:y|ies)",
    r"related\s+party",
    r"objects\s+of\s+the\s+issue",
    r"use\s+of\s+(?:net\s+)?proceeds",
    r"customer|supplier",
    r"auditor",
    r"borrowing|indebtedness",
]


class ChunkPrioritizer:
    """Filters and prioritizes chunks from corporate filings for extraction."""

    def __init__(self, custom_patterns: list[str] | None = None) -> None:
        patterns = custom_patterns if custom_patterns else DEFAULT_PRIORITY_SECTION_PATTERNS
        self.compiled_patterns = [re.compile(p, re.IGNORECASE) for p in patterns]

    def matches_priority(self, section_path: str, chunk_text: str = "") -> bool:
        """Check if section_path or chunk text matches any configured priority pattern."""
        combined = f"{section_path} {chunk_text[:200]}"
        return any(pattern.search(combined) for pattern in self.compiled_patterns)

    def prioritize_chunks(
        self,
        chunks: list[Chunk],
        section_filter: list[str] | None = None,
        max_chunks: int | None = None,
    ) -> list[Chunk]:
        """Filter and order chunks so high-priority corporate sections come first."""
        if section_filter:
            custom_compiled = [re.compile(sf, re.IGNORECASE) for sf in section_filter]
            filtered = [
                c for c in chunks if any(cp.search(c.section_path or "") for cp in custom_compiled)
            ]
        else:
            filtered = chunks

        # Prioritize matching chunks first, preserving document reading order within each tier
        priority_tier: list[Chunk] = []
        standard_tier: list[Chunk] = []

        for c in filtered:
            if self.matches_priority(c.section_path or "", c.text or ""):
                priority_tier.append(c)
            else:
                standard_tier.append(c)

        ordered = priority_tier + standard_tier
        if max_chunks is not None and max_chunks > 0:
            ordered = ordered[:max_chunks]

        return ordered
