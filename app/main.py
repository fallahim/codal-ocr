from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import qa, reports, search
from app.database import Base, engine

STATIC = Path(__file__).parent / "static"

app = FastAPI(
    title="Codal OCR & Doc Understanding",
    description="استخراج، ذخیره‌سازی، بازیابی و پرسش‌وپاسخ گزارش‌های کدال",
    version="1.0.0",
)

Base.metadata.create_all(bind=engine)

app.include_router(reports.router)
app.include_router(search.router)
app.include_router(qa.router)

app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}
