"""
Core retriever: semantic (dense) + BM25 (sparse) + cross-encoder reranking.
Optimised for low-memory free-tier hosting (Render 512 MB).
"""
from sentence_transformers import SentenceTransformer, CrossEncoder
import numpy as np
from typing import List, Tuple, Dict, Any
import re
import logging
from collections import Counter
import math

logger = logging.getLogger(__name__)

# ─── Text Chunking ────────────────────────────────────────────────────────

def chunk_text(t: str, n: int = 400, overlap: int = 50) -> List[str]:
    """
    Split text into overlapping chunks for better context preservation.
    Uses sentence boundaries to avoid mid-sentence cuts.
    """
    if not t:
        return []

    sentences = re.split(r'(?<=[.!?])\s+', t.strip())
    chunks: List[str] = []
    current = ""

    for sent in sentences:
        if len(current) + len(sent) <= n:
            current = (current + " " + sent).strip()
        else:
            if current:
                chunks.append(current)
            if chunks and overlap > 0:
                prev_words = current.split()[-(overlap // 5):]
                current = " ".join(prev_words) + " " + sent
            else:
                current = sent

    if current:
        chunks.append(current)

    return [c for c in chunks if c.strip()]


# ─── BM25 (no extra deps) ─────────────────────────────────────────────────

class BM25:
    """Lightweight BM25 keyword retrieval — zero extra dependencies."""

    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.corpus: List[List[str]] = []
        self.idf: Dict[str, float] = {}
        self.avgdl = 0.0

    def _tok(self, text: str) -> List[str]:
        return re.findall(r'\w+', text.lower())

    def fit(self, docs: List[str]):
        self.corpus = [self._tok(d) for d in docs]
        self.avgdl = sum(len(d) for d in self.corpus) / max(len(self.corpus), 1)
        N = len(self.corpus)
        df: Dict[str, int] = {}
        for doc in self.corpus:
            for term in set(doc):
                df[term] = df.get(term, 0) + 1
        self.idf = {
            t: math.log((N - f + 0.5) / (f + 0.5) + 1)
            for t, f in df.items()
        }

    def score(self, query: str, top_k: int = 10) -> List[Tuple[int, float]]:
        if not self.corpus:
            return []
        terms = self._tok(query)
        results = []
        for i, doc in enumerate(self.corpus):
            tf = Counter(doc)
            dl = len(doc)
            s = 0.0
            for term in terms:
                if term not in self.idf:
                    continue
                f = tf.get(term, 0)
                num = f * (self.k1 + 1)
                den = f + self.k1 * (1 - self.b + self.b * dl / max(self.avgdl, 1))
                s += self.idf[term] * num / den
            results.append((i, s))
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_k]


# ─── Main Retriever ───────────────────────────────────────────────────────

class SimpleRetriever:
    """
    Hybrid retriever: semantic + BM25 candidate fusion → cross-encoder reranking.
    Memory-efficient: embeddings stored as list (not FAISS) for free-tier compat.
    """

    def __init__(self):
        self.docs: List[str] = []
        self.meta: List[Dict[str, Any]] = []
        self.embeddings: List[np.ndarray] = []
        self.bm25 = BM25()

        try:
            self.model = SentenceTransformer('all-MiniLM-L6-v2')
            self.reranker = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')
            logger.info("Retriever models loaded successfully")
        except Exception as e:
            logger.error(f"Error loading models: {e}")
            raise

    def add_documents(self, chunks: List[str], source_name: str):
        """Embed and BM25-index document chunks."""
        try:
            valid = [c for c in chunks if c.strip()]
            if not valid:
                return

            embeds = self.model.encode(valid, show_progress_bar=False)
            self.docs.extend(valid)
            self.meta.extend([{"source": source_name}] * len(valid))
            self.embeddings.extend(embeds)
            self.bm25.fit(self.docs)
            logger.info(f"Indexed {len(valid)} chunks from '{source_name}'")
        except Exception as e:
            logger.error(f"Error adding documents: {e}")
            raise

    def search(self, q: str, top_k: int = 5) -> Tuple[List[str], List[Dict], List[float]]:
        """Hybrid dense+sparse retrieval with cross-encoder reranking."""
        if not self.docs or not q.strip():
            return [], [], []

        try:
            candidate_k = min(top_k * 3, len(self.docs))

            # Dense
            qv = self.model.encode([q])[0]
            dv = np.array(self.embeddings)
            norms = np.linalg.norm(dv, axis=1) * np.linalg.norm(qv) + 1e-9
            sims = np.dot(dv, qv) / norms
            dense_idx = set(sims.argsort()[-candidate_k:][::-1].tolist())

            # Sparse
            sparse_idx = {i for i, _ in self.bm25.score(q, top_k=candidate_k)}

            # Merge & rerank
            candidates = list(dense_idx | sparse_idx)[:candidate_k]
            cands = [self.docs[i] for i in candidates]
            cand_meta = [self.meta[i] for i in candidates]
            scores = self.reranker.predict([[q, c] for c in cands]).tolist()

            ranked = sorted(
                zip(cands, cand_meta, scores), key=lambda x: x[2], reverse=True
            )[:top_k]

            return (
                [r[0] for r in ranked],
                [r[1] for r in ranked],
                [r[2] for r in ranked]
            )
        except Exception as e:
            logger.error(f"Search error: {e}")
            return [], [], []


def weave_answer(results: List[str], cites: List[Dict]) -> Dict[str, Any]:
    """Format ranked results into answer + citations."""
    if not results:
        return {"answer": "No relevant information found.", "citations": []}
    return {"answer": "\n\n".join(results), "citations": cites}
