"""BM25, vector and hybrid search (notebook: Day 3, Lab 2)."""

from collections.abc import Callable, Sequence
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

from .guides import Chunk
from .normalise import tokens

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
CACHE = Path(__file__).resolve().parent.parent / ".model_cache"
DEPTH = 20
RRF_K = 60

Hit = tuple[float, Chunk]
Encoder = Callable[[Sequence[str]], np.ndarray]


def load_encoder() -> Encoder:
    """Load the notebook's embedding model through ONNX. Downloads it on first use."""
    from fastembed import TextEmbedding

    model = TextEmbedding(MODEL, cache_dir=str(CACHE))

    def encode(texts: Sequence[str]) -> np.ndarray:
        vectors = np.array(list(model.embed(list(texts))))
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)

    return encode


class GuideSearch:
    """Search over guide sections. Without an encoder, only BM25 is available."""

    def __init__(self, chunks: Sequence[Chunk], encoder: Encoder | None = None):
        self.chunks = list(chunks)
        self.encoder = encoder
        self._bm25 = BM25Okapi([tokens(c.text) for c in self.chunks])
        self._matrix = encoder([c.text for c in self.chunks]) if encoder else None

    @property
    def methods(self) -> dict[str, Callable[[str, int], list[Hit]]]:
        keyword = {"BM25": self.keyword}
        return {"Vectors": self.vector, "Hybrid (fixed)": self.hybrid, **keyword} if self.encoder else keyword

    def keyword(self, question: str, k: int = 5) -> list[Hit]:
        """BM25 without the zero-score hits that spoiled the first hybrid."""
        return [h for h in self.keyword_raw(question, k) if h[0] > 0]

    def keyword_raw(self, question: str, k: int = 5) -> list[Hit]:
        """BM25 exactly as first written in the notebook, zero scores included."""
        scores = self._bm25.get_scores(tokens(question))
        top = sorted(range(len(self.chunks)), key=lambda i: -scores[i])[:k]
        return [(float(scores[i]), self.chunks[i]) for i in top]

    def vector(self, question: str, k: int = 5) -> list[Hit]:
        if self.encoder is None:
            raise RuntimeError("vector search needs the embedding model")
        scores = self._matrix @ self.encoder([question])[0]
        return [(float(scores[i]), self.chunks[i]) for i in np.argsort(-scores)[:k]]

    def hybrid(self, question: str, k: int = 5, vector_weight: float = 2) -> list[Hit]:
        """Reciprocal rank fusion with vectors counted twice."""
        return fuse([(1, self.keyword(question, DEPTH)), (vector_weight, self.vector(question, DEPTH))], k)

    def hybrid_original(self, question: str, k: int = 5) -> list[Hit]:
        """The notebook's first hybrid, kept for the comparison only."""
        return fuse([(1, self.keyword_raw(question, DEPTH)), (1, self.vector(question, DEPTH))], k)


def fuse(weighted: Sequence[tuple[float, list[Hit]]], k: int) -> list[Hit]:
    scores: dict[str, float] = {}
    by_ref: dict[str, Chunk] = {}
    for weight, hits in weighted:
        for rank, (_, c) in enumerate(hits, 1):
            scores[c.ref] = scores.get(c.ref, 0) + weight / (RRF_K + rank)
            by_ref[c.ref] = c
    return [(scores[r], by_ref[r]) for r in sorted(scores, key=lambda r: -scores[r])[:k]]


def evaluate(search: Callable[[str, int], list[Hit]], questions: Sequence[dict]) -> dict[str, float]:
    """Hit@1, Hit@5 and MRR against the known source of each question."""
    hit1 = hit5 = reciprocal = 0.0
    for q in questions:
        refs = [c.ref for _, c in search(q["question"], 5)]
        if q["source"] in refs:
            rank = refs.index(q["source"]) + 1
            hit1 += rank == 1
            hit5 += 1
            reciprocal += 1 / rank
    n = len(questions)
    return {"Hit@1": round(hit1 / n, 2), "Hit@5": round(hit5 / n, 2), "MRR": round(reciprocal / n, 2)}
