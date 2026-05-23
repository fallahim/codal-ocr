import re
from typing import Any

from app.services.financial import extract_financial_metrics

REPORT_TYPES = [
    "شفاف‌سازی عملکرد",
    "صورتجلسه مجمع",
    "صورت‌های مالی",
    "گزارش عملکرد",
    "صورت وضعیت پورتفوی",
    "افزایش سرمایه",
    "مجمع عمومی",
    "گزارش فعالیت ماهانه",
    "اطلاعات و صورت‌های مالی",
    "تصمیمات هیئت مدیره",
    "پیش‌بینی درآمد",
    "معاملات",
    "سایر",
]

SYMBOL_RE = re.compile(
    r"(?:نماد|نماد\s*بورسی|ISIN)\s*[:：]?\s*([A-Za-z0-9\u0600-\u06FF]{2,12})",
    re.I,
)
COMPANY_RE = re.compile(
    r"(?:نام\s*شرکت|شرکت|صندوق\s*سرمایه\s*گذاری)\s*[:：]?\s*([^\n]{3,120})",
    re.I,
)
PERIOD_RE = re.compile(
    r"(?:دوره|فصل|سال\s*مالی|منتهی\s*به)\s*[:：]?\s*([^\n]{3,50})",
    re.I,
)
DATE_RE = re.compile(
    r"(?:تاریخ\s*انتشار|تاریخ|مورخ)\s*[:：]?\s*([0-9۰-۹]{4}[/\-][0-9۰-۹]{1,2}[/\-][0-9۰-۹]{1,2})",
    re.I,
)
NATIONAL_ID_RE = re.compile(r"شناسه\s*ملی\s*[:：]?\s*([۰-۹0-9]{8,14})")


def _normalize_digits(text: str) -> str:
    return text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))


def detect_report_type(text: str, filename: str = "") -> str:
    fn = filename.lower()
    head = text[:4000]
    if "شفاف" in fn or "شفاف" in head or "عملکرد" in fn and "12" in fn:
        return "شفاف‌سازی عملکرد"
    if "صورتجلسه" in fn or "صورتجلسه" in head or "مجمع" in fn:
        return "صورتجلسه مجمع"
    if "گزارش عملکرد" in head or "صندوق سرمایه" in head:
        return "گزارش عملکرد"
    for rt in REPORT_TYPES:
        if rt in head:
            return rt
    if "صورت سود و زیان" in head or "ترازنامه" in head:
        return "صورت‌های مالی"
    return "سایر"


def extract_structured(text: str, filename: str = "") -> dict[str, Any]:
    norm = _normalize_digits(text)
    symbol = ""
    company = ""
    period = ""
    publish_date = ""

    m = SYMBOL_RE.search(text) or SYMBOL_RE.search(norm)
    if m:
        symbol = m.group(1).strip()

    m = COMPANY_RE.search(text)
    if m:
        company = m.group(1).strip()

    m = PERIOD_RE.search(text)
    if m:
        period = m.group(1).strip()

    m = DATE_RE.search(text) or DATE_RE.search(norm)
    if m:
        publish_date = _normalize_digits(m.group(1).strip())

    if not period:
        pm = re.search(r"منتهی\s*به\s*([۰-۹0-9/\-\s]{4,20})", text)
        if pm:
            period = _normalize_digits(pm.group(1).strip())

    national_id = ""
    nm = NATIONAL_ID_RE.search(norm)
    if nm:
        national_id = nm.group(1)

    financial_metrics = extract_financial_metrics(text)
    financials_legacy = {
        k: f"{v['value']:,.0f} {v.get('unit', '')}".strip()
        for k, v in financial_metrics.get("extracted", {}).items()
    }

    report_type = detect_report_type(text, filename)
    title = PathStem(filename) or f"{symbol} - {report_type}".strip(" -")

    return {
        "title": title,
        "symbol": symbol,
        "company_name": company,
        "report_type": report_type,
        "period": period,
        "publish_date": publish_date,
        "national_id": national_id,
        "financials": financials_legacy,
        "financial_metrics": financial_metrics,
        "board_decisions": _extract_section(text, ["تصمیمات", "مصوبات", "مجمع", "موافقت"]),
        "key_points": _extract_bullets(text),
    }


def PathStem(filename: str) -> str:
    if not filename:
        return ""
    return filename.rsplit(".", 1)[0][:200]


def _extract_section(text: str, keywords: list[str]) -> list[str]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    hits: list[str] = []
    capture = False
    for line in lines:
        if any(k in line for k in keywords):
            capture = True
            if len(line) > 20:
                hits.append(line[:300])
            continue
        if capture:
            if len(line) < 8 and not any(c.isdigit() for c in line):
                break
            hits.append(line[:300])
            if len(hits) >= 8:
                break
    return hits


def _extract_bullets(text: str) -> list[str]:
    bullets = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith(("-", "•", "*", "–", "·")) and len(s) > 10:
            bullets.append(s.lstrip("-•*–· ").strip()[:250])
    return bullets[:10]
