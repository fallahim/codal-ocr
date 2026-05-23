from pathlib import Path

from sqlalchemy import func, select

from backend.config import settings
from backend.models.db import Report, async_session
from backend.services.repository import save_report

SAMPLES_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "samples"


async def seed_sample_reports() -> None:
    async with async_session() as session:
        total = await session.scalar(select(func.count()).select_from(Report)) or 0
        if total > 0:
            return

    for path in sorted(SAMPLES_DIR.glob("*.txt")):
        text = path.read_text(encoding="utf-8")
        dest = Path(settings.upload_dir) / path.name
        dest.write_text(text, encoding="utf-8")
        async with async_session() as session:
            await save_report(session, path.name, str(dest), text=text)
