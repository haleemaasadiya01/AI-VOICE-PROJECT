from pathlib import Path
from typing import Any, Dict, List
import joblib
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

INDEX_PATH = Path("data/vector_store/pack_index.joblib")


class PackRetriever:
    def __init__(self, index_path: Path = INDEX_PATH):
        if not index_path.exists():
            raise FileNotFoundError(
                f"Index not found at {index_path}. Run `python -m src.retrieval.ingest` first."
            )
        payload = joblib.load(index_path)
        self.vectorizer = payload["vectorizer"]
        self.matrix = payload["matrix"]
        self.chunks: List[Dict[str, Any]] = payload["chunks"]

    def search(
        self,
        query: str,
        top_k: int = 3,
        min_score: float = 0.12,
    ) -> List[Dict[str, Any]]:
        if not query or not query.strip():
            return []

        q_vec = self.vectorizer.transform([query])
        scores = cosine_similarity(q_vec, self.matrix).flatten()
        ranked_indices = np.argsort(scores)[::-1][:top_k]

        results: List[Dict[str, Any]] = []
        for idx in ranked_indices:
            score = float(scores[idx])
            if score < min_score:
                continue
            chunk = self.chunks[idx]
            results.append(
                {
                    "text": chunk["text"],
                    "source": chunk["source"],
                    "faq_ref": chunk["faq_ref"],
                    "page": chunk["page"],
                    "citation": f"{chunk['source']}, {chunk['faq_ref']} (p. {chunk['page']})",
                    "score": round(score, 4),
                }
            )
        return results
