from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.db import Report
from backend.models.schemas import (
    CodalReportExtract,
    FinancialMetric,
    ReportDetail,
    ReportSummary,
    StatsResponse,
)
from backend.services.chunking import chunk_text
from backend.services.extractor import extract_codal_fields
from backend.services.ocr import extract_text_from_file
from backend.services.vector_store import add_chunks, delete_report_chunks


async def save_report(
    session: AsyncSession,
    filename: str,
    file_path: str,
    text: str | None = None,
) -> tuple[Report, CodalReportExtract, int]:
    path = Path(file_path)
    raw = text if text is not None else extract_text_from_file(path)
    extract = extract_codal_fields(raw)

    report = Report(
        filename=filename,
        file_path=str(path),
        title=extract.title,
        symbol=extract.symbol,
        company_name=extract.company_name,
        report_type=extract.report_type,
        fiscal_period=extract.fiscal_period,
        publish_date=extract.publish_date,
        tracing_no=extract.tracing_no,
        metrics=[m.model_dump() for m in extract.metrics],
        summary=extract.summary,
        full_text=raw,
    )
    session.add(report)
    await session.flush()

    chunks = chunk_text(raw)
    meta = [
        {
            "symbol": extract.symbol or "",
            "company_name": extract.company_name or "",
            "report_type": extract.report_type or "",
            "chunk_index": i,
        }
        for i in range(len(chunks))
    ]
    chunk_count = add_chunks(report.id, chunks, meta)
    await session.commit()
    await session.refresh(report)
    return report, extract, chunk_count


async def list_reports(session: AsyncSession) -> list[ReportSummary]:
    result = await session.execute(select(Report).order_by(Report.created_at.desc()))
    rows = result.scalars().all()
    return [
        ReportSummary(
            id=r.id,
            filename=r.filename,
            symbol=r.symbol,
            company_name=r.company_name,
            report_type=r.report_type,
            fiscal_period=r.fiscal_period,
            publish_date=r.publish_date,
            created_at=r.created_at,
        )
        for r in rows
    ]


async def get_report(session: AsyncSession, report_id: int) -> ReportDetail | None:
    r = await session.get(Report, report_id)
    if not r:
        return None
    metrics = [FinancialMetric(**m) for m in (r.metrics or [])]
    return ReportDetail(
        id=r.id,
        filename=r.filename,
        symbol=r.symbol,
        company_name=r.company_name,
        report_type=r.report_type,
        fiscal_period=r.fiscal_period,
        publish_date=r.publish_date,
        created_at=r.created_at,
        title=r.title,
        tracing_no=r.tracing_no,
        metrics=metrics,
        summary=r.summary,
        full_text=r.full_text,
    )


async def delete_report(session: AsyncSession, report_id: int) -> bool:
    r = await session.get(Report, report_id)
    if not r:
        return False
    delete_report_chunks(report_id)
    await session.execute(delete(Report).where(Report.id == report_id))
    await session.commit()
    path = Path(r.file_path)
    if path.exists():
        path.unlink(missing_ok=True)
    return True


async def get_stats(session: AsyncSession) -> StatsResponse:
    total = await session.scalar(select(func.count()).select_from(Report)) or 0
    symbols_r = await session.execute(
        select(Report.symbol).where(Report.symbol.isnot(None)).distinct()
    )
    types_r = await session.execute(
        select(Report.report_type).where(Report.report_type.isnot(None)).distinct()
    )
    from backend.services.vector_store import _collection

    try:
        chunks = _collection().count()
    except Exception:
        chunks = 0
    return StatsResponse(
        total_reports=total,
        total_chunks=chunks,
        symbols=[s for s in symbols_r.scalars().all() if s],
        report_types=[t for t in types_r.scalars().all() if t],
    )
