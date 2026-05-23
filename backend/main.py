from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes import router
from backend.config import settings
from backend.models.db import init_db
from backend.services.seed import seed_sample_reports


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await seed_sample_reports()
    yield


app = FastAPI(
    title="Codal OCR & Doc Understanding",
    description="استخراج، ذخیره‌سازی و پرسش‌وپاسخ روی گزارش‌های کدال",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router, prefix="/api/v1")
