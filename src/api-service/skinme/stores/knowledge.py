"""KnowledgeStore: dermatology passages for grounding answers.

local      -> ChromaKnowledgeStore (data/chroma, built by scripts/build_knowledge_index.py)
production -> RagEngineKnowledgeStore (Vertex AI RAG Engine, Serverless mode), milestone 7
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from skinme.config import get_settings


@dataclass
class Passage:
    text: str
    source: str
    score: float

    def as_dict(self) -> dict:
        return {"text": self.text, "source": self.source, "score": round(self.score, 3)}


class KnowledgeStore(Protocol):
    def search(self, query: str, k: int = 5) -> list[Passage]: ...

    def count(self) -> int: ...


class ChromaKnowledgeStore:
    def __init__(self, path: Path, collection: str):
        import chromadb

        if not Path(path).exists():
            raise FileNotFoundError(f"{path} not found: run scripts/build_knowledge_index.py first")
        client = chromadb.PersistentClient(path=str(path), settings=chromadb.Settings(anonymized_telemetry=False))
        # embedding_function=None: we embed with Gemini ourselves, so Chroma never loads its ONNX model
        self._col = client.get_collection(collection, embedding_function=None)

    def search(self, query: str, k: int = 5) -> list[Passage]:
        from skinme.llm import embed

        vec = embed([query], task_type="RETRIEVAL_QUERY", retries=0)[0]
        res = self._col.query(query_embeddings=[vec], n_results=k, include=["documents", "metadatas", "distances"])
        out = []
        for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
            out.append(Passage(text=doc, source=(meta or {}).get("source", "unknown"), score=1.0 - dist))
        return out

    def count(self) -> int:
        return self._col.count()


class RagEngineKnowledgeStore:
    """Vertex AI RAG Engine. Needs the `production` extra and RAG_CORPUS set."""

    def __init__(self, corpus: str, project: str | None, location: str):
        if not corpus:
            raise RuntimeError("RAG_CORPUS must be set for KNOWLEDGE_BACKEND=rag_engine")
        import vertexai
        from vertexai import rag

        vertexai.init(project=project, location=location)
        self._rag = rag
        self._corpus = corpus

    def search(self, query: str, k: int = 5) -> list[Passage]:
        rag = self._rag
        resp = rag.retrieval_query(
            rag_resources=[rag.RagResource(rag_corpus=self._corpus)],
            text=query,
            rag_retrieval_config=rag.RagRetrievalConfig(top_k=k),
        )
        return [
            Passage(text=c.text, source=c.source_display_name or c.source_uri or "rag", score=1.0 - (c.distance or 0))
            for c in resp.contexts.contexts
        ]

    def count(self) -> int:
        return -1  # RAG Engine does not expose a cheap chunk count


@lru_cache(maxsize=1)
def get_knowledge_store() -> KnowledgeStore:
    s = get_settings()
    if s.knowledge_backend == "chroma":
        return ChromaKnowledgeStore(s.chroma_dir, s.chroma_collection)
    if s.knowledge_backend == "rag_engine":
        return RagEngineKnowledgeStore(s.rag_corpus or "", s.gcp_project, s.gcp_location)
    raise ValueError(f"unknown KNOWLEDGE_BACKEND {s.knowledge_backend!r}")
