import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.database import Base, SessionLocal, engine
from app.services.ingestion import ingest_pdf

FILES = [
    r"c:\Users\ASUS\Downloads\شفاف سازی عملکرد 12 ماهه منتهی به 29-12-1404_260521_165843.pdf",
    r"c:\Users\ASUS\Downloads\it0WoM mQO4z5tu5DTA0zQ==_260521_165755.pdf",
    r"c:\Users\ASUS\Downloads\14041229_260521_165943.pdf",
    r"c:\Users\ASUS\Downloads\14041229_260521_170024.pdf",
    r"c:\Users\ASUS\Downloads\صورتجلسه مجمع عمومی عادی سالیانه_260521_170433.pdf",
    r"c:\Users\ASUS\Downloads\صورتجلسه مجمع مورخ 14050231_260521_170510.pdf",
]


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    results = []
    try:
        for f in FILES:
            p = Path(f)
            if not p.exists():
                results.append((p.name, "missing"))
                continue
            print("Processing", p.name.encode("utf-8", "replace").decode("utf-8", "replace"))
            report = ingest_pdf(db, p, p.name)
            metrics = report.structured_data.get("financial_metrics", {})
            n_ext = len(metrics.get("extracted", {}))
            n_pred = len(metrics.get("predicted", {}))
            results.append(
                (
                    p.name,
                    f"ok id={report.id} ocr={report.ocr_used} chars={len(report.raw_text)} ext={n_ext} pred={n_pred}",
                )
            )
    finally:
        db.close()

    out = ROOT / "data" / "ingest_results.txt"
    out.write_text("\n".join(f"{a}\t{b}" for a, b in results), encoding="utf-8")
    print("Done. See data/ingest_results.txt")


if __name__ == "__main__":
    main()
