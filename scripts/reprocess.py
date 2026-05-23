import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.database import SessionLocal
from app.models import Report, ReportChunk
from app.services.embeddings import chunk_text, delete_report_vectors, index_chunks
from app.services.extractor import extract_structured
from app.services.ocr import extract_text_from_pdf


def reprocess(report_id: int):
    db = SessionLocal()
    try:
        report = db.get(Report, report_id)
        if not report:
            print("not found")
            return
        path = ROOT / "data" / "uploads"
        pdf = next((p for p in path.glob("*") if report.source_file in p.name or p.name.endswith(report.source_file)), None)
        if not pdf:
            for p in Path(r"c:\Users\ASUS\Downloads").glob("*.pdf"):
                if p.name == report.source_file:
                    pdf = p
                    break
        if not pdf or not pdf.exists():
            print("pdf missing", report.source_file)
            return

        delete_report_vectors(report_id)
        db.query(ReportChunk).filter(ReportChunk.report_id == report_id).delete()

        text, pages, ocr_used = extract_text_from_pdf(pdf)
        structured = extract_structured(text, report.source_file)
        report.raw_text = text
        report.page_count = pages
        report.ocr_used = ocr_used
        report.title = structured.get("title") or report.title
        report.symbol = structured.get("symbol", "")
        report.company_name = structured.get("company_name", "")
        report.report_type = structured.get("report_type", "")
        report.period = structured.get("period", "")
        report.publish_date = structured.get("publish_date", "")
        report.structured_data = structured
        report.status = "processed" if text else "empty"

        chunks = chunk_text(text)
        chroma_ids = []
        if chunks:
            chroma_ids = index_chunks(
                report.id,
                chunks,
                {"title": report.title, "symbol": report.symbol, "report_type": report.report_type},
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
        fm = structured.get("financial_metrics", {})
        print(f"ok ocr={ocr_used} chars={len(text)} ext={len(fm.get('extracted',{}))} pred={len(fm.get('predicted',{}))}")
    finally:
        db.close()


if __name__ == "__main__":
    ids = [int(x) for x in sys.argv[1:]] if len(sys.argv) > 1 else [4]
    for i in ids:
        reprocess(i)
