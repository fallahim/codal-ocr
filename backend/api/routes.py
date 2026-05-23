import uuid
from pathlib import Path

import aiofiles
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import settings
from backend.models.db import async_session
from backend.models.schemas import (
    QARequest,
    QAResponse,
    QASource,
    ReportCreateResponse,
    ReportDetail,
    ReportSummary,
    SearchHit,
    StatsResponse,
)
from backend.services.ocr import ocr_bytes
from backend.services.rag import answer_question
from backend.services.repository import (
    delete_report,
    get_report,
    get_stats,
    list_reports,
    save_report,
)
from backend.services.vector_store import semantic_search_reports

router = APIRouter()


async def get_session():
    async with async_session() as session:
        yield session


@router.get("/health")
async def health():
    return {"status": "ok", "service": "codal-ocr"}


@router.get("/stats", response_model=StatsResponse)
async def stats(session: AsyncSession = Depends(get_session)):
    return await get_stats(session)


@router.get("/reports", response_model=list[ReportSummary])
async def reports(session: AsyncSession = Depends(get_session)):
    return await list_reports(session)


@router.get("/reports/{report_id}", response_model=ReportDetail)
async def report_detail(report_id: int, session: AsyncSession = Depends(get_session)):
    detail = await get_report(session, report_id)
    if not detail:
        raise HTTPException(404, "گزارش یافت نشد")
    return detail


@router.delete("/reports/{report_id}")
async def remove_report(report_id: int, session: AsyncSession = Depends(get_session)):
    ok = await delete_report(session, report_id)
    if not ok:
        raise HTTPException(404, "گزارش یافت نشد")
    return {"deleted": True, "id": report_id}


@router.post("/reports/upload", response_model=ReportCreateResponse)
async def upload_report(
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
):
    if not file.filename:
        raise HTTPException(400, "نام فایل نامعتبر است")
    suffix = Path(file.filename).suffix.lower()
    allowed = {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".webp", ".txt"}
    if suffix not in allowed:
        raise HTTPException(400, f"فرمت مجاز: {', '.join(sorted(allowed))}")

    content = await file.read()
    safe_name = f"{uuid.uuid4().hex}{suffix}"
    dest = Path(settings.upload_dir) / safe_name
    async with aiofiles.open(dest, "wb") as f:
        await f.write(content)

    try:
        text = ocr_bytes(content, file.filename)
        report, extract, chunk_count = await save_report(
            session, file.filename, str(dest), text=text
        )
    except Exception as e:
        dest.unlink(missing_ok=True)
        raise HTTPException(500, f"خطا در پردازش: {e}") from e

    return ReportCreateResponse(
        id=report.id,
        filename=report.filename,
        status="processed",
        extract=extract,
        chunk_count=chunk_count,
    )


@router.post("/reports/ingest-text", response_model=ReportCreateResponse)
async def ingest_text(
    body: dict,
    session: AsyncSession = Depends(get_session),
):
    text = body.get("text", "").strip()
    filename = body.get("filename", "report.txt")
    if not text:
        raise HTTPException(400, "متن خالی است")
    dest = Path(settings.upload_dir) / f"{uuid.uuid4().hex}.txt"
    dest.write_text(text, encoding="utf-8")
    report, extract, chunk_count = await save_report(session, filename, str(dest), text=text)
    return ReportCreateResponse(
        id=report.id,
        filename=report.filename,
        status="processed",
        extract=extract,
        chunk_count=chunk_count,
    )


@router.get("/search", response_model=list[SearchHit])
async def search(q: str, top_k: int = 10):
    if not q.strip():
        raise HTTPException(400, "پرس‌وجو خالی است")
    hits = semantic_search_reports(q.strip(), top_k=top_k)
    return [
        SearchHit(
            report_id=h.get("report_id") or 0,
            symbol=h.get("symbol") or None,
            company_name=h.get("company_name") or None,
            snippet=h.get("snippet", "")[:500],
            score=h.get("score", 0.0),
        )
        for h in hits
    ]


@router.post("/qa", response_model=QAResponse)
async def qa(req: QARequest):
    if not req.question.strip():
        raise HTTPException(400, "سؤال خالی است")
    answer, hits, confidence = await answer_question(
        req.question.strip(),
        report_id=req.report_id,
        top_k=req.top_k,
    )
    sources = [
        QASource(
            report_id=h.get("report_id") or 0,
            symbol=h.get("symbol") or None,
            snippet=(h.get("snippet") or "")[:400],
            score=h.get("score", 0.0),
        )
        for h in hits
    ]
    return QAResponse(answer=answer, sources=sources, confidence=confidence)
