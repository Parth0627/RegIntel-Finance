"""Hybrid RAG retrieval engine supporting ablation modes (B0, B1, B2, B3) and RRF fusion."""

import math
import re
from dataclasses import dataclass
from typing import Any
from sqlalchemy.orm import Session

from app.models.filings import Document, DocumentVersion
from app.models.indexing import Chunk, ChunkType
from app.models.validation import Evidence, Fact
from app.schemas.chat import AblationMode
from app.services.m1_ingestion.embedding_service import BGESmallEmbeddingService
from app.services.m2_rag.company_resolver import ResolvedCompany


@dataclass
class RetrievedItem:
    """Internal retrieved evidence candidate."""
    evidence_id: str
    version_id: str | None
    document_id: str | None
    page: int
    quote: str
    section_title: str | None
    source_type: str  # "text", "table", "graph_rel", "numeric_fact"
    dense_score: float = 0.0
    bm25_score: float = 0.0
    rrf_score: float = 0.0


class SimpleBM25:
    """Zero-dependency BM25Okapi implementation for regulatory text chunks."""

    def __init__(self, corpus: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.corpus = corpus
        self.corpus_size = len(corpus)
        self.avgdl = sum(len(doc) for doc in corpus) / max(1, self.corpus_size)
        self.doc_freqs: list[dict[str, int]] = []
        self.idf: dict[str, float] = {}
        self.doc_lens = [len(doc) for doc in corpus]
        self._initialize()

    def _initialize(self) -> None:
        df: dict[str, int] = {}
        for doc in self.corpus:
            frequencies: dict[str, int] = {}
            for term in doc:
                frequencies[term] = frequencies.get(term, 0) + 1
            self.doc_freqs.append(frequencies)
            for term in frequencies:
                df[term] = df.get(term, 0) + 1

        for term, freq in df.items():
            # Standard Lucene/Okapi smoothed IDF
            self.idf[term] = math.log(1.0 + (self.corpus_size - freq + 0.5) / (freq + 0.5))

    def get_scores(self, query: list[str]) -> list[float]:
        scores = [0.0] * self.corpus_size
        for i, doc_freq in enumerate(self.doc_freqs):
            doc_len = self.doc_lens[i]
            for term in query:
                if term in doc_freq:
                    freq = doc_freq[term]
                    numerator = self.idf[term] * freq * (self.k1 + 1.0)
                    denominator = freq + self.k1 * (1.0 - self.b + self.b * (doc_len / max(1.0, self.avgdl)))
                    scores[i] += numerator / max(0.0001, denominator)
        return scores


def _tokenize(text: str) -> list[str]:
    """Tokenize text into lowercase alphanumeric words."""
    return re.findall(r"\b\w+\b", text.lower())


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute dot product of two normalized vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    return sum(a * b for a, b in zip(vec_a, vec_b))


class HybridRetriever:
    """Orchestrates BGE dense search, BM25, and Graph-augmented RAG."""

    def __init__(self, embedding_service: BGESmallEmbeddingService | None = None) -> None:
        self.embedding_service = embedding_service or BGESmallEmbeddingService()
        self._embedding_cache: dict[str, list[float]] = {}

    def retrieve(
        self,
        session: Session,
        question: str,
        companies: list[ResolvedCompany],
        filters: dict[str, str | None] | None = None,
        ablation_mode: AblationMode = AblationMode.B3,
        top_k: int = 6,
    ) -> list[RetrievedItem]:
        """Perform hybrid retrieval according to the designated ablation mode."""
        filters = filters or {}
        
        # 1. Fetch chunks based on ablation mode filters
        query_chunks = session.query(Chunk)

        # Mode B0: Dense vector search only, no metadata filters
        if ablation_mode != AblationMode.B0:
            # Mode B1, B2, B3: Apply company filters if available
            company_ids = [c.company_id for c in companies if c.company_id]
            if company_ids:
                query_chunks = query_chunks.filter(Chunk.company_id.in_(company_ids))

        # Mode B0 and B1: Text chunks only. B2 and B3: Include table chunks
        if ablation_mode in (AblationMode.B0, AblationMode.B1):
            query_chunks = query_chunks.filter(Chunk.chunk_type == ChunkType.TEXT)

        chunks: list[Chunk] = query_chunks.all()

        if not chunks:
            # If no chunks match filter, fall back to all chunks
            chunks = session.query(Chunk).all()

        if not chunks:
            return []

        # Version map to look up document_id
        version_ids = list({c.version_id for c in chunks})
        versions = session.query(DocumentVersion).filter(DocumentVersion.version_id.in_(version_ids)).all()
        ver_to_doc = {v.version_id: v.document_id for v in versions}

        # 2. Dense search (BGE embedding)
        q_emb = self.embedding_service.embed_query(question)
        dense_results: list[tuple[Chunk, float]] = []

        chunk_texts = [c.text for c in chunks]
        for c in chunks:
            if c.chunk_id not in self._embedding_cache:
                emb = self.embedding_service.embed_texts([c.text])[0]
                self._embedding_cache[c.chunk_id] = emb
            else:
                emb = self._embedding_cache[c.chunk_id]
            sim = _cosine_similarity(q_emb, emb)
            dense_results.append((c, sim))

        # Sort descending by dense score
        dense_results.sort(key=lambda x: x[1], reverse=True)

        # Mode B0 & B1: Dense ranking only
        if ablation_mode in (AblationMode.B0, AblationMode.B1):
            items = []
            for rank, (c, score) in enumerate(dense_results[:top_k], start=1):
                items.append(
                    RetrievedItem(
                        evidence_id=c.chunk_id,
                        version_id=c.version_id,
                        document_id=ver_to_doc.get(c.version_id),
                        page=c.page_start,
                        quote=c.text[:400].strip(),
                        section_title=c.section_path,
                        source_type=c.chunk_type.value,
                        dense_score=score,
                        rrf_score=1.0 / (60.0 + rank),
                    )
                )
            return items

        # Mode B2 & B3: BM25 Keyword Search & RRF Fusion
        tokenized_corpus = [_tokenize(c.text) for c in chunks]
        bm25 = SimpleBM25(tokenized_corpus)
        q_tokens = _tokenize(question)
        bm25_scores = bm25.get_scores(q_tokens)

        bm25_results = [(chunks[i], bm25_scores[i]) for i in range(len(chunks))]
        bm25_results.sort(key=lambda x: x[1], reverse=True)

        # RRF Fusion: sum(1 / (60 + rank_i))
        dense_ranks = {c.chunk_id: r for r, (c, _) in enumerate(dense_results, start=1)}
        bm25_ranks = {c.chunk_id: r for r, (c, _) in enumerate(bm25_results, start=1)}

        fused_items: list[RetrievedItem] = []
        for c in chunks:
            r_dense = dense_ranks.get(c.chunk_id, len(chunks))
            r_bm25 = bm25_ranks.get(c.chunk_id, len(chunks))
            rrf = (1.0 / (60.0 + r_dense)) + (1.0 / (60.0 + r_bm25))

            fused_items.append(
                RetrievedItem(
                    evidence_id=c.chunk_id,
                    version_id=c.version_id,
                    document_id=ver_to_doc.get(c.version_id),
                    page=c.page_start,
                    quote=c.text[:400].strip(),
                    section_title=c.section_path,
                    source_type=c.chunk_type.value,
                    dense_score=dict(dense_results).get(c, 0.0),
                    bm25_score=dict(bm25_results).get(c, 0.0),
                    rrf_score=rrf,
                )
            )

        fused_items.sort(key=lambda x: x.rrf_score, reverse=True)

        # Mode B3: Add Knowledge Graph evidence
        if ablation_mode == AblationMode.B3:
            graph_items: list[RetrievedItem] = []
            entity_ids = [c.entity_id for c in companies if c.entity_id]
            if entity_ids:
                facts = session.query(Fact).filter(
                    (Fact.subject_entity_id.in_(entity_ids)) | (Fact.object_entity_id.in_(entity_ids))
                ).all()
                for f in facts:
                    if f.evidence_items:
                        ev = f.evidence_items[0]
                        # Compute text representation of fact
                        fact_desc = f"{f.relation_type}: {ev.quote}"
                        graph_items.append(
                            RetrievedItem(
                                evidence_id=ev.evidence_id,
                                version_id=ev.version_id,
                                document_id=ver_to_doc.get(ev.version_id),
                                page=ev.page,
                                quote=ev.quote,
                                section_title=ev.section_path or "Knowledge Graph Projection",
                                source_type="graph_fact",
                                rrf_score=1.0,  # High priority for verified graph facts
                            )
                        )
            
            # Prepend graph items and deduplicate by quote/page
            combined = graph_items + fused_items
            seen_quotes: set[str] = set()
            deduped: list[RetrievedItem] = []
            for item in combined:
                quote_key = (item.page, item.quote[:80])
                if quote_key not in seen_quotes:
                    seen_quotes.add(quote_key)
                    deduped.append(item)
            return deduped[:top_k]

        return fused_items[:top_k]

