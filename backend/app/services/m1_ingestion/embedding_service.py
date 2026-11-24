import hashlib
import logging
from abc import ABC, abstractmethod
from typing import Any

logger = logging.getLogger("regintel.embeddings")


class EmbeddingService(ABC):
    """Abstract base class for document and query text embeddings."""

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Returns embedding vector dimension."""
        pass

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Returns the identifier of the embedding model."""
        pass

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embeds a batch of texts into normalized float vectors."""
        pass

    @abstractmethod
    def embed_query(self, query: str) -> list[float]:
        """Embeds a single retrieval query into a normalized float vector."""
        pass


class BGESmallEmbeddingService(EmbeddingService):
    """CPU-friendly embedding service using BAAI/bge-small-en-v1.5 via sentence-transformers.

    Produces 384-dimensional normalized vectors. Supports deterministic pseudo-embedding
    fallback for offline environments or testing.
    """

    def __init__(
        self,
        model_name: str = "BAAI/bge-small-en-v1.5",
        batch_size: int = 32,
        use_fallback: bool = False,
    ) -> None:
        self._model_name = model_name
        self.batch_size = batch_size
        self.use_fallback = use_fallback
        self._model: Any = None

    @property
    def dimension(self) -> int:
        return 384

    @property
    def model_name(self) -> str:
        return self._model_name

    def _get_model(self) -> Any:
        if self.use_fallback:
            return None
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer

                logger.info(f"Loading embedding model: {self._model_name} on CPU")
                self._model = SentenceTransformer(self._model_name, device="cpu")
            except Exception as e:
                logger.warning(
                    f"Could not load SentenceTransformer model {self._model_name}: {e}. "
                    "Using deterministic unit vector fallback."
                )
                self.use_fallback = True
        return self._model

    def _hash_to_vector(self, text: str) -> list[float]:
        """Generates a deterministic 384-dimensional normalized unit vector from text."""
        seed = int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16)
        vec = []
        for _ in range(self.dimension):
            # Deterministic pseudo-random sequence
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            val = (seed / 0x7FFFFFFF) * 2.0 - 1.0
            vec.append(val)
        norm = sum(x * x for x in vec) ** 0.5 or 1.0
        return [round(x / norm, 6) for x in vec]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        model = self._get_model()
        if model is not None and not self.use_fallback:
            try:
                embeddings = model.encode(
                    texts,
                    batch_size=self.batch_size,
                    show_progress_bar=False,
                    normalize_embeddings=True,
                )
                return [e.tolist() for e in embeddings]
            except Exception as exc:
                logger.warning(f"Embedding generation failed: {exc}. Falling back to hash vectors.")

        return [self._hash_to_vector(t) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        # BGE models perform best with query instruction prefix for asymmetric retrieval
        prefix = "Represent this sentence for searching relevant passages: "
        formatted_query = f"{prefix}{query}" if not self.use_fallback else query
        return self.embed_texts([formatted_query])[0]


def get_index_version(
    model_name: str = "bge-small-en-v1.5",
    target_tokens: int = 400,
    overlap_tokens: int = 50,
) -> str:
    """Computes a stable index version string representing model name and chunking parameters."""
    cfg_str = f"{model_name}_t{target_tokens}_o{overlap_tokens}"
    h = hashlib.sha256(cfg_str.encode("utf-8")).hexdigest()[:8]
    return f"{model_name}_{h}"
