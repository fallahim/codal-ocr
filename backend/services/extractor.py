import re
from typing import Any

from backend.models.schemas import CodalReportExtract, FinancialMetric

SYMBOL_RE = re.compile(r"(?:نماد|نماد\s*بورسی)\s*[:：]?\s*([آ-یA-Za-z0-9]+)", re.I)
COMPANY_RE = re.compile(
    r"(?:نام\s*شرکت|شرکت)\s*[:：]?\s*([آ-ی\s\d\-]+?)(?:\n|نماد|نوع|$)",
    re.I | re.M,
)
TRACING_RE = re.compile(r"(?:شماره\s*پیگیری|پیگیری)\s*[:：]?\s*(\d+)", re.I)
DATE_RE = re.compile(
    r"(?:تاریخ\s*انتشار|تاریخ\s*ثبت)\s*[:：]?\s*([\d/\-]+)",
    re.I,
)
PERIOD_RE = re.compile(
    r"(?:دوره\s*مالی|دوره)\s*[:：]?\s*([^\n]+)",
    re.I,
)
REPORT_TYPE_PATTERNS = [
    (r"صورت\s*های\s*مالی|صورت\s*مالی", "صورت‌های مالی"),
    (r"افزایش\s*سرمایه", "افزایش سرمایه"),
    (r"مجمع\s*عمومی", "مجمع عمومی"),
    (r"زمان\s*بندی\s*پرداخت\s*سود", "زمان‌بندی سود"),
    (r"گزارش\s*فعالیت\s*ماهانه", "گزارش فعالیت ماهانه"),
    (r"اطلاعات\s*بنگاه", "اطلاعات بنگاه"),
    (r"معاملات\s*جمع", "معاملات جمع"),
    (r"تغییر\s*در\s*ترکیب\s*سهامداران", "تغییر سهامداران"),
]

METRIC_PATTERNS = [
    (r"درآمد\s*عملیاتی", "درآمد عملیاتی"),
    (r"سود\s*\(زیان\)\s*خالص|سود\s*خالص", "سود خالص"),
    (r"سود\s*\(زیان\)\s*عملیاتی", "سود عملیاتی"),
    (r"دارایی\s*های\s*جاری", "دارایی‌های جاری"),
    (r"بدهی\s*های\s*جاری", "بدهی‌های جاری"),
    (r"حقوق\s*مالکانه", "حقوق مالکانه"),
    (r"جمع\s*دارایی\s*ها", "جمع دارایی‌ها"),
    (r"نقد\s*حاصل\s*از\s*عملیات", "نقد عملیات"),
]

VALUE_RE = re.compile(
    r"([\d,،]+(?:\.\d+)?)\s*(میلیارد|میلیون|هزار|ریال|درصد|%)?",
    re.I,
)


def _first_match(pattern: re.Pattern[str], text: str) -> str | None:
    m = pattern.search(text)
    return m.group(1).strip() if m else None


def _detect_report_type(text: str) -> str | None:
    for pattern, label in REPORT_TYPE_PATTERNS:
        if re.search(pattern, text, re.I):
            return label
    return None


def _extract_title(text: str) -> str | None:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for line in lines[:8]:
        if len(line) > 15 and any(k in line for k in ("گزارش", "صورت", "اطلاعات", "شرکت")):
            return line[:300]
    return lines[0][:300] if lines else None


def _extract_metrics(text: str) -> list[FinancialMetric]:
    metrics: list[FinancialMetric] = []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        for pattern, label in METRIC_PATTERNS:
            if not re.search(pattern, line, re.I):
                continue
            window = " ".join(lines[i : i + 3])
            vm = VALUE_RE.search(window)
            if vm:
                raw = vm.group(1).replace("،", ",").replace(",", "")
                try:
                    value: str | float = float(raw)
                except ValueError:
                    value = vm.group(1)
                metrics.append(
                    FinancialMetric(label=label, value=value, unit=vm.group(2))
                )
            break
    seen: set[str] = set()
    unique: list[FinancialMetric] = []
    for m in metrics:
        if m.label not in seen:
            seen.add(m.label)
            unique.append(m)
    return unique


def _build_summary(extract: dict[str, Any]) -> str:
    parts = []
    if extract.get("company_name"):
        parts.append(f"شرکت {extract['company_name']}")
    if extract.get("symbol"):
        parts.append(f"نماد {extract['symbol']}")
    if extract.get("report_type"):
        parts.append(f"نوع: {extract['report_type']}")
    if extract.get("fiscal_period"):
        parts.append(f"دوره: {extract['fiscal_period']}")
    metrics = extract.get("metrics") or []
    if metrics:
        m_str = "، ".join(
            f"{m['label']}={m.get('value')}{m.get('unit') or ''}"
            for m in metrics[:4]
        )
        parts.append(f"شاخص‌ها: {m_str}")
    return " | ".join(parts) if parts else "گزارش کدال استخراج‌شده"


def extract_codal_fields(text: str) -> CodalReportExtract:
    symbol = _first_match(SYMBOL_RE, text)
    company = _first_match(COMPANY_RE, text)
    tracing = _first_match(TRACING_RE, text)
    publish_date = _first_match(DATE_RE, text)
    fiscal_period = _first_match(PERIOD_RE, text)
    report_type = _detect_report_type(text)
    title = _extract_title(text)
    metrics = _extract_metrics(text)

    extract = CodalReportExtract(
        title=title,
        symbol=symbol,
        company_name=company,
        report_type=report_type,
        fiscal_period=fiscal_period,
        publish_date=publish_date,
        tracing_no=tracing,
        metrics=metrics,
        raw_text_preview=text[:2000] if text else None,
    )
    summary = _build_summary(extract.model_dump())
    extract.summary = summary
    return extract
