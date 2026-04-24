"""
Semantic Memory — FAISS Vector Search.

Backend: FAISS index + OpenAI embeddings.
Role: Lưu trữ và truy xuất knowledge chunks bằng semantic similarity.
      Hỗ trợ fallback keyword search nếu FAISS chưa sẵn sàng.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

try:
    import faiss

    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False

from openai import OpenAI


class SemanticMemory:
    """Vector store cho semantic retrieval sử dụng FAISS + OpenAI embeddings."""

    def __init__(
        self,
        embedding_model: str = "text-embedding-3-small",
        index_dir: str = "data/semantic_index",
        dimension: int = 1536,
    ):
        self.embedding_model = embedding_model
        self.index_dir = Path(index_dir)
        self.dimension = dimension
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

        # Document store
        self.documents: list[str] = []
        self.metadata: list[dict] = []

        # FAISS index
        if FAISS_AVAILABLE:
            self.index = faiss.IndexFlatL2(dimension)
        else:
            self.index = None
            self._embeddings_cache: list[list[float]] = []

        # Load existing data nếu có
        self._load()

    # ── Embedding ────────────────────────────────────────────────

    def _embed(self, texts: list[str]) -> list[list[float]]:
        """Tạo embeddings bằng OpenAI API."""
        response = self.client.embeddings.create(
            model=self.embedding_model,
            input=texts,
        )
        return [item.embedding for item in response.data]

    def _embed_single(self, text: str) -> list[float]:
        """Embed một text duy nhất."""
        return self._embed([text])[0]

    # ── Add Documents ────────────────────────────────────────────

    def add_document(self, text: str, meta: dict | None = None) -> None:
        """Index một document vào vector store."""
        embedding = self._embed_single(text)
        self.documents.append(text)
        self.metadata.append(meta or {})

        if FAISS_AVAILABLE and self.index is not None:
            vec = np.array([embedding], dtype=np.float32)
            self.index.add(vec)
        else:
            self._embeddings_cache.append(embedding)

        self._save()

    def add_documents(self, texts: list[str], metas: list[dict] | None = None) -> None:
        """Batch index nhiều documents."""
        if not texts:
            return
        metas = metas or [{} for _ in texts]
        embeddings = self._embed(texts)

        for text, meta, emb in zip(texts, metas, embeddings):
            self.documents.append(text)
            self.metadata.append(meta)
            if FAISS_AVAILABLE and self.index is not None:
                vec = np.array([emb], dtype=np.float32)
                self.index.add(vec)
            else:
                self._embeddings_cache.append(emb)

        self._save()

    # ── Retrieval ────────────────────────────────────────────────

    def retrieve(self, query: str, top_k: int = 3) -> list[str]:
        """Semantic search trả về top_k relevant documents."""
        if not self.documents:
            return []

        if FAISS_AVAILABLE and self.index is not None and self.index.ntotal > 0:
            return self._faiss_search(query, top_k)
        else:
            return self._keyword_fallback(query, top_k)

    def _faiss_search(self, query: str, top_k: int) -> list[str]:
        """Search bằng FAISS vector similarity."""
        query_vec = np.array([self._embed_single(query)], dtype=np.float32)
        k = min(top_k, self.index.ntotal)
        distances, indices = self.index.search(query_vec, k)

        results = []
        for idx in indices[0]:
            if 0 <= idx < len(self.documents):
                results.append(self.documents[idx])
        return results

    def _keyword_fallback(self, query: str, top_k: int) -> list[str]:
        """Fallback: keyword matching khi FAISS không available."""
        query_lower = query.lower()
        scored = []
        for i, doc in enumerate(self.documents):
            # Simple word overlap scoring
            query_words = set(query_lower.split())
            doc_words = set(doc.lower().split())
            overlap = len(query_words & doc_words)
            if overlap > 0:
                scored.append((overlap, i))

        scored.sort(reverse=True)
        return [self.documents[i] for _, i in scored[:top_k]]

    def retrieve_text(self, query: str, top_k: int = 3) -> str:
        """Trả về kết quả dạng text để inject vào prompt."""
        results = self.retrieve(query, top_k)
        if not results:
            return "No relevant semantic knowledge found."
        lines = [f"- {doc}" for doc in results]
        return "\n".join(lines)

    # ── Persistence ──────────────────────────────────────────────

    def _save(self) -> None:
        """Save documents & metadata ra file."""
        self.index_dir.mkdir(parents=True, exist_ok=True)
        data = {
            "documents": self.documents,
            "metadata": self.metadata,
        }
        (self.index_dir / "docs.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        # Save FAISS index nếu có
        if FAISS_AVAILABLE and self.index is not None and self.index.ntotal > 0:
            faiss.write_index(self.index, str(self.index_dir / "index.faiss"))

    def _load(self) -> None:
        """Load documents & FAISS index từ disk."""
        docs_path = self.index_dir / "docs.json"
        if docs_path.exists():
            try:
                data = json.loads(docs_path.read_text(encoding="utf-8"))
                self.documents = data.get("documents", [])
                self.metadata = data.get("metadata", [])
            except json.JSONDecodeError:
                pass

        # Load FAISS index
        index_path = self.index_dir / "index.faiss"
        if FAISS_AVAILABLE and index_path.exists():
            self.index = faiss.read_index(str(index_path))

    # ── Utility ──────────────────────────────────────────────────

    def clear(self) -> None:
        """Xóa toàn bộ semantic memory."""
        self.documents = []
        self.metadata = []
        if FAISS_AVAILABLE:
            self.index = faiss.IndexFlatL2(self.dimension)
        self._embeddings_cache = []
        self._save()

    def __len__(self) -> int:
        return len(self.documents)

    def __repr__(self) -> str:
        return f"SemanticMemory(docs={len(self.documents)}, backend={'FAISS' if FAISS_AVAILABLE else 'keyword'})"
