import hashlib
from functools import lru_cache

import chromadb
from chromadb.config import Settings as ChromaSettings
from fastembed import TextEmbedding

from app.config import settings

COLLECTION = "codal_reports"


@lru_cache
def _embedder() -> TextEmbedding:
    return TextEmbedding(model_name=settings.embedding_model)


@lru_cache
def _chroma():
    client = chromadb.PersistentClient(
        path=settings.chroma_path,
        settings=ChromaSettings(anonymized_telemetry=False),
    )
    return client.get_or_create_collection(
        name=COLLECTION,
        metadata={"hnsw:space": "cosine"},
    )


def chunk_text(text: str, size: int | None = None, overlap: int | None = None) -> list[str]:
    size = size or settings.chunk_size
    overlap = overlap or settings.chunk_overlap
    text = text.strip()
    if not text:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def make_chroma_id(report_id: int, chunk_index: int) -> str:
    raw = f"{report_id}:{chunk_index}"
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


def index_chunks(
    report_id: int,
    chunks: list[str],
    metadata: dict,
) -> list[str]:
    collection = _chroma()
    ids = [make_chroma_id(report_id, i) for i in range(len(chunks))]
    embedder = _embedder()
    vectors = list(embedder.embed(chunks))
    metas = [
        {
            **metadata,
            "report_id": report_id,
            "chunk_index": i,
        }
        for i in range(len(chunks))
    ]
    collection.upsert(
        ids=ids,
        documents=chunks,
        embeddings=vectors,
        metadatas=metas,
    )
    return ids


def delete_report_vectors(report_id: int) -> None:
    collection = _chroma()
    existing = collection.get(where={"report_id": report_id})
    if existing and existing.get("ids"):
        collection.delete(ids=existing["ids"])


def search_vectors(
    query: str,
    top_k: int | None = None,
    report_id: int | None = None,
) -> list[dict]:
    top_k = top_k or settings.top_k
    collection = _chroma()
    embedder = _embedder()
    qvec = list(embedder.embed([query]))[0]
    where = {"report_id": report_id} if report_id else None
    result = collection.query(
        query_embeddings=[qvec],
        n_results=top_k,
        where=where,
        include=["documents", "metadatas", "distances"],
    )
    hits: list[dict] = []
    if not result["ids"] or not result["ids"][0]:
        return hits
    for i, doc_id in enumerate(result["ids"][0]):
        dist = result["distances"][0][i] if result.get("distances") else 1.0
        score = max(0.0, 1.0 - dist)
        meta = result["metadatas"][0][i] if result.get("metadatas") else {}
        hits.append(
            {
                "chroma_id": doc_id,
                "content": result["documents"][0][i],
                "score": round(score, 4),
                "report_id": meta.get("report_id"),
                "chunk_index": meta.get("chunk_index", 0),
                "title": meta.get("title", ""),
                "symbol": meta.get("symbol", ""),
            }
        )
    return hits
