import io
import re
from functools import lru_cache
from pathlib import Path

import fitz
import numpy as np
import pdfplumber
from PIL import Image

MIN_TEXT_CHARS = 300
SCAN_MARKERS = ("camscanner", "scanned", "image only")
PERSIAN_KEYWORDS = (
    "شرکت",
    "صندوق",
    "سود",
    "درآمد",
    "مجمع",
    "مالی",
    "تصویب",
    "صورت",
    "گزارش",
    "سرمایه",
)
REVERSED_HINTS = ("تسایر", "درادن", "هب یهتنم", "ددرگ", "یتایلمع")


def _is_low_quality_text(text: str) -> bool:
    if not text.strip():
        return True
    kw = sum(1 for k in PERSIAN_KEYWORDS if k in text)
    if len(text) > 400 and kw < 2:
        return True
    if sum(1 for h in REVERSED_HINTS if h in text) >= 2:
        return True
    if len(re.findall(r"[0-9۰-۹٠-٩]{2,}\s*:\s*[\u0600-\u06ff]", text)) >= 2:
        return True
    return False


def _needs_ocr(combined: str, page_count: int) -> bool:
    text = combined.strip().lower()
    if len(text) < MIN_TEXT_CHARS:
        return True
    if page_count > 1 and len(text) < page_count * 80:
        return True
    if any(m in text for m in SCAN_MARKERS):
        return True
    if text and sum(c.isalnum() or "\u0600" <= c <= "\u06ff" for c in text) / max(len(text), 1) < 0.15:
        return True
    return False


@lru_cache(maxsize=1)
def _easyocr_reader():
    import easyocr

    return easyocr.Reader(["fa", "en"], gpu=False, verbose=False)


def _ocr_image(img: Image.Image) -> str:
    arr = np.array(img.convert("RGB"))
    try:
        reader = _easyocr_reader()
        lines = reader.readtext(arr, detail=0, paragraph=True)
        return "\n".join(lines).strip()
    except Exception:
        pass
    try:
        import pytesseract

        return pytesseract.image_to_string(img, lang="fas+eng").strip()
    except Exception:
        pass
    try:
        from rapidocr_onnxruntime import RapidOCR

        engine = RapidOCR()
        result, _ = engine(arr)
        if not result:
            return ""
        return "\n".join(line[1] for line in result)
    except Exception:
        return ""


def _ocr_pdf_pages(path: Path) -> tuple[str, int]:
    doc = fitz.open(path)
    parts: list[str] = []
    for page in doc:
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        page_text = _ocr_image(img)
        if page_text.strip():
            parts.append(page_text)
    page_count = doc.page_count
    doc.close()
    return "\n\n".join(parts).strip(), page_count


def _clean_text(text: str) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def extract_text_from_pdf(path: Path) -> tuple[str, int, bool]:
    text_parts: list[str] = []
    page_count = 0

    with pdfplumber.open(path) as pdf:
        page_count = len(pdf.pages)
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            if page_text.strip():
                text_parts.append(page_text)

    combined = _clean_text("\n\n".join(text_parts))
    low_quality = _is_low_quality_text(combined)
    must_ocr = _needs_ocr(combined, page_count) or low_quality

    if not must_ocr:
        return combined, page_count, False

    ocr_text, ocr_pages = _ocr_pdf_pages(path)
    page_count = max(page_count, ocr_pages)

    if ocr_text and (low_quality or len(ocr_text) > len(combined)):
        if low_quality and len(ocr_text) >= 150:
            return _clean_text(ocr_text), page_count, True
        if len(ocr_text) > len(combined):
            return _clean_text(ocr_text), page_count, True

    if combined:
        return combined, page_count, False
    return ocr_text, page_count, bool(ocr_text)
