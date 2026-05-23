from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from typing import List
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Report, ReportChunk
from app.schemas import IngestResponse, ReportDetail, ReportOut, StatsResponse
from app.services.ingestion import delete_report, ingest_pdf, save_upload

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("", response_model=list[ReportOut])
def list_reports(db: Session = Depends(get_db)):
    return db.query(Report).order_by(Report.created_at.desc()).all()


@router.get("/stats", response_model=StatsResponse)
def stats(db: Session = Depends(get_db)):
    reports_count = db.query(func.count(Report.id)).scalar() or 0
    chunks_count = db.query(func.count(ReportChunk.id)).scalar() or 0
    symbols = [r[0] for r in db.query(Report.symbol).filter(Report.symbol != "").distinct().all()]
    types = [r[0] for r in db.query(Report.report_type).filter(Report.report_type != "").distinct().all()]
    return StatsResponse(
        reports_count=reports_count,
        chunks_count=chunks_count,
        symbols=symbols,
        report_types=types,
    )


@router.get("/{report_id}", response_model=ReportDetail)
def get_report(report_id: int, db: Session = Depends(get_db)):
    report = db.get(Report, report_id)
    if not report:
        raise HTTPException(404, "گزارش یافت نشد")
    chunks_count = db.query(func.count(ReportChunk.id)).filter(ReportChunk.report_id == report_id).scalar() or 0
    data = ReportDetail.model_validate(report)
    data.chunks_count = chunks_count
    return data


@router.post("/upload", response_model=IngestResponse)
async def upload_report(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "فقط فایل PDF پذیرفته می‌شود")
    content = await file.read()
    if len(content) > 25 * 1024 * 1024:
        raise HTTPException(400, "حداکثر حجم فایل ۲۵ مگابایت")
    path = save_upload(content, file.filename)
    try:
        report = ingest_pdf(db, path, file.filename)
    except Exception as exc:
        raise HTTPException(500, f"خطا در پردازش: {exc}") from exc
    return IngestResponse(
        report_id=report.id,
        title=report.title,
        symbol=report.symbol,
        message="گزارش با موفقیت پردازش و ذخیره شد",
    )


@router.post("/upload/batch", response_model=list[IngestResponse])
async def upload_batch(files: List[UploadFile] = File(...), db: Session = Depends(get_db)):
    results = []
    for file in files:
        if not file.filename or not file.filename.lower().endswith(".pdf"):
            continue
        content = await file.read()
        if len(content) > 25 * 1024 * 1024:
            continue
        path = save_upload(content, file.filename)
        try:
            report = ingest_pdf(db, path, file.filename)
            results.append(
                IngestResponse(
                    report_id=report.id,
                    title=report.title,
                    symbol=report.symbol,
                    message="پردازش شد",
                )
            )
        except Exception as exc:
            results.append(
                IngestResponse(
                    report_id=0,
                    title=file.filename,
                    symbol="",
                    message=f"خطا: {exc}",
                )
            )
    return results


@router.delete("/{report_id}")
def remove_report(report_id: int, db: Session = Depends(get_db)):
    if not delete_report(db, report_id):
        raise HTTPException(404, "گزارش یافت نشد")
    return {"ok": True}
