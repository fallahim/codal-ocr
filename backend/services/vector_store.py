from __future__ import annotations

import chromadb
from chromadb.config import Settings as ChromaSettings

from backend.config import settings

_collection_name = "codal_chunks"
_client: chromadb.PersistentClient | None = None
_embedder = None


def _get_client() -> chromadb.PersistentClient:
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(
            path=settings.chroma_path,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
    return _client


def _get_embedder():
    global _embedder
    if _embedder is None:
        from sentence_transformers import SentenceTransformer

        _embedder = SentenceTransformer(settings.embedding_model)
    return _embedder


def _embed(texts: list[str]) -> list[list[float]]:
    model = _get_embedder()
    vectors = model.encode(texts, normalize_embeddings=True)
    return vectors.tolist()


def _collection():
    return _get_client().get_or_create_collection(
        name=_collection_name,
        metadata={"hnsw:space": "cosine"},
    )


def add_chunks(
    report_id: int,
    chunks: list[str],
    metadata: list[dict],
) -> int:
    if not chunks:
        return 0
    col = _collection()
    ids = [f"r{report_id}_c{i}" for i in range(len(chunks))]
    embeddings = _embed(chunks)
    meta = [{**m, "report_id": report_id} for m in metadata]
    col.upsert(ids=ids, documents=chunks, embeddings=embeddings, metadatas=meta)
    return len(chunks)


def delete_report_chunks(report_id: int) -> None:
    col = _collection()
    existing = col.get(where={"report_id": report_id})
    if existing and existing.get("ids"):
        col.delete(ids=existing["ids"])


def search(
    query: str,
    top_k: int = 5,
    report_id: int | None = None,
) -> list[dict]:
    col = _collection()
    count = col.count()
    if count == 0:
        return []

    q_emb = _embed([query])[0]
    where = {"report_id": report_id} if report_id is not None else None
    result = col.query(
        query_embeddings=[q_emb],
        n_results=min(top_k, count),
        where=where,
        include=["documents", "metadatas", "distances"],
    )
    hits: list[dict] = []
    if not result["ids"] or not result["ids"][0]:
        return hits
    for i, doc_id in enumerate(result["ids"][0]):
        dist = result["distances"][0][i] if result.get("distances") else 1.0
        score = max(0.0, 1.0 - dist)
        meta = (result["metadatas"] or [[]])[0][i] or {}
        hits.append(
            {
                "id": doc_id,
                "snippet": (result["documents"] or [[]])[0][i] or "",
                "score": score,
                "report_id": meta.get("report_id"),
                "symbol": meta.get("symbol"),
                "company_name": meta.get("company_name"),
            }
        )
    return hits


def semantic_search_reports(query: str, top_k: int = 10) -> list[dict]:
    return search(query, top_k=top_k)
