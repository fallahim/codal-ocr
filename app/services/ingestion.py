import shutil
import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Report, ReportChunk
from app.services.embeddings import chunk_text, delete_report_vectors, index_chunks
from app.services.extractor import extract_structured
from app.services.ocr import extract_text_from_pdf


def ingest_pdf(db: Session, file_path: Path, original_name: str) -> Report:
    text, page_count, ocr_used = extract_text_from_pdf(file_path)
    structured = extract_structured(text, original_name)

    report = Report(
        title=structured.get("title") or original_name,
        symbol=structured.get("symbol", ""),
        company_name=structured.get("company_name", ""),
        report_type=structured.get("report_type", ""),
        period=structured.get("period", ""),
        publish_date=structured.get("publish_date", ""),
        source_file=original_name,
        raw_text=text,
        structured_data=structured,
        page_count=page_count,
        ocr_used=ocr_used,
        status="processed" if text else "empty",
    )
    db.add(report)
    db.flush()

    chunks = chunk_text(text)
    chroma_ids = []
    if chunks:
        chroma_ids = index_chunks(
            report.id,
            chunks,
            {
                "title": report.title,
                "symbol": report.symbol,
                "report_type": report.report_type,
            },
        )

    for i, content in enumerate(chunks):
        db.add(
            ReportChunk(
                report_id=report.id,
                chunk_index=i,
                content=content,
                chroma_id=chroma_ids[i] if i < len(chroma_ids) else "",
            )
        )

    db.commit()
    db.refresh(report)
    return report


def ingest_text(db: Session, title: str, text: str, meta: dict | None = None) -> Report:
    meta = meta or {}
    structured = extract_structured(text, title)
    structured.update({k: v for k, v in meta.items() if v})

    report = Report(
        title=structured.get("title") or title,
        symbol=structured.get("symbol", meta.get("symbol", "")),
        company_name=structured.get("company_name", meta.get("company_name", "")),
        report_type=structured.get("report_type", meta.get("report_type", "")),
        period=structured.get("period", meta.get("period", "")),
        publish_date=structured.get("publish_date", meta.get("publish_date", "")),
        source_file=meta.get("source_file", "demo.txt"),
        raw_text=text,
        structured_data=structured,
        page_count=meta.get("page_count", 1),
        ocr_used=False,
        status="processed",
    )
    db.add(report)
    db.flush()

    chunks = chunk_text(text)
    chroma_ids = []
    if chunks:
        chroma_ids = index_chunks(
            report.id,
            chunks,
            {
                "title": report.title,
                "symbol": report.symbol,
                "report_type": report.report_type,
            },
        )

    for i, content in enumerate(chunks):
        db.add(
            ReportChunk(
                report_id=report.id,
                chunk_index=i,
                content=content,
                chroma_id=chroma_ids[i] if i < len(chroma_ids) else "",
            )
        )

    db.commit()
    db.refresh(report)
    return report


def save_upload(file_bytes: bytes, filename: str) -> Path:
    ext = Path(filename).suffix.lower() or ".pdf"
    dest = Path(settings.upload_dir) / f"{uuid.uuid4().hex}{ext}"
    dest.write_bytes(file_bytes)
    return dest


def delete_report(db: Session, report_id: int) -> bool:
    report = db.get(Report, report_id)
    if not report:
        return False
    delete_report_vectors(report_id)
    upload = Path(settings.upload_dir)
    for f in upload.glob("*"):
        if f.name in report.source_file or report.source_file in f.name:
            try:
                f.unlink()
            except OSError:
                pass
    db.delete(report)
    db.commit()
    return True
