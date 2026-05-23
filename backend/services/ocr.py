import io
from pathlib import Path

import pdfplumber
import pytesseract
from PIL import Image
from pypdf import PdfReader

from backend.config import settings

if settings.tesseract_cmd:
    pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd


def extract_text_from_pdf(path: Path) -> str:
    parts: list[str] = []
    try:
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                if text.strip():
                    parts.append(text)
                tables = page.extract_tables() or []
                for table in tables:
                    for row in table:
                        if row:
                            parts.append(" | ".join(str(c or "") for c in row))
    except Exception:
        pass

    if not "".join(parts).strip():
        reader = PdfReader(str(path))
        for page in reader.pages:
            t = page.extract_text() or ""
            if t.strip():
                parts.append(t)

    return "\n\n".join(parts).strip()


def extract_text_from_image(path: Path) -> str:
    img = Image.open(path)
    if img.mode != "RGB":
        img = img.convert("RGB")
    return pytesseract.image_to_string(img, lang="fas+eng").strip()


def extract_text_from_file(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return extract_text_from_pdf(path)
    if suffix in {".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".webp"}:
        return extract_text_from_image(path)
    if suffix == ".txt":
        return path.read_text(encoding="utf-8", errors="ignore")
    raise ValueError(f"فرمت پشتیبانی‌نشده: {suffix}")


def ocr_bytes(content: bytes, filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        parts: list[str] = []
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                if text.strip():
                    parts.append(text)
        if parts:
            return "\n\n".join(parts)
        reader = PdfReader(io.BytesIO(content))
        return "\n\n".join(p.extract_text() or "" for p in reader.pages)
    if suffix in {".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".webp"}:
        img = Image.open(io.BytesIO(content))
        if img.mode != "RGB":
            img = img.convert("RGB")
        return pytesseract.image_to_string(img, lang="fas+eng")
    if suffix == ".txt":
        return content.decode("utf-8", errors="ignore")
    raise ValueError(f"فرمت پشتیبانی‌نشده: {suffix}")
