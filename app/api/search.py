from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Report
from app.schemas import SearchHit, SearchResponse
from app.services.embeddings import search_vectors

router = APIRouter(prefix="/api/search", tags=["search"])


@router.get("", response_model=SearchResponse)
def semantic_search(
    q: str = Query(min_length=2),
    report_id: int | None = None,
    top_k: int = Query(default=8, ge=1, le=20),
    db: Session = Depends(get_db),
):
    hits = search_vectors(q, top_k=top_k, report_id=report_id)
    results: list[SearchHit] = []
    for h in hits:
        report = db.get(Report, h.get("report_id"))
        results.append(
            SearchHit(
                report_id=h.get("report_id") or 0,
                title=report.title if report else h.get("title", ""),
                symbol=report.symbol if report else h.get("symbol", ""),
                snippet=(h.get("content") or "")[:500],
                score=h.get("score", 0.0),
                chunk_index=h.get("chunk_index", 0),
            )
        )
    return SearchResponse(query=q, results=results)
