import re
from typing import Any

METRIC_PATTERNS: dict[str, list[str]] = {
    "revenue": [
        r"(?:درآمد(?:\s*عملیاتی)?|فروش|درآمدهای\s*عملیاتی)",
        r"(?:total\s*)?revenue",
    ],
    "net_profit": [
        r"سود\s*(?:خالص|ویژه)",
        r"(?:زیان|سود)\s*خالص",
        r"net\s*profit",
    ],
    "gross_profit": [r"سود\s*ناخالص", r"gross\s*profit"],
    "operating_profit": [r"سود\s*عملیاتی", r"operating\s*profit"],
    "eps": [r"سود\s*(?:هر\s*سهم|قیمت\s*سهم)", r"\bEPS\b"],
    "total_assets": [r"جمع\s*دارایی(?:\s*ها)?", r"کل\s*دارایی", r"total\s*assets"],
    "total_liabilities": [r"جمع\s*بدهی(?:\s*ها)?", r"کل\s*بدهی", r"total\s*liabilities"],
    "equity": [
        r"حقوق\s*(?:مالکانه|صاحبان\s*سهام)",
        r"جمع\s*حقوق",
        r"shareholders?\s*equity",
    ],
    "nav": [r"خالص\s*ارزش\s*دارایی", r"\bNAV\b", r"خالص\s*دارایی"],
    "dividend_per_share": [r"سود\s*نقدی\s*(?:هر\s*سهم)?", r"تقسیم\s*سود", r"DPS"],
    "capital": [r"سرمایه", r"افزایش\s*سرمایه", r"capital"],
    "return_on_equity": [r"بازده\s*حقوق", r"\bROE\b"],
    "return_on_assets": [r"بازده\s*دارایی", r"\bROA\b"],
    "operating_margin": [r"حاشیه\s*سود\s*عملیاتی"],
    "expenses": [r"هزینه(?:\s*های)?\s*عملیاتی", r"جمع\s*هزینه"],
    "dividend": [r"تقسیم\s*سود", r"سود\s*نقدی", r"DPS"],
    "profit_before_tax": [r"سود\s*قبل\s*از\s*مالیات"],
    "retained_earnings": [r"سود\s*انباشته", r"اندوخته"],
}

METRIC_LABELS_FA = {
    "revenue": "درآمد/فروش",
    "net_profit": "سود خالص",
    "gross_profit": "سود ناخالص",
    "operating_profit": "سود عملیاتی",
    "eps": "سود هر سهم",
    "total_assets": "جمع دارایی‌ها",
    "total_liabilities": "جمع بدهی‌ها",
    "equity": "حقوق مالکانه",
    "nav": "خالص ارزش دارایی",
    "dividend_per_share": "سود نقدی هر سهم",
    "capital": "سرمایه",
    "return_on_equity": "بازده حقوق مالکانه",
    "return_on_assets": "بازده دارایی",
    "operating_margin": "حاشیه سود عملیاتی",
    "expenses": "هزینه‌های عملیاتی",
    "dividend": "تقسیم سود",
    "profit_before_tax": "سود قبل از مالیات",
    "retained_earnings": "سود انباشته",
}

D = r"[۰-۹0-9٠-٩]"
NUMBER = rf"([\-–]?\s*{D}{{1,3}}(?:[,\،\s]{D}{{3}})*(?:\.{D}+)?)"
UNIT = r"(?:میلیارد|میلیون|هزار|ریال|درصد|%|تومان)?"


def _normalize_digits(text: str) -> str:
    trans = str.maketrans(
        "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
        "01234567890123456789",
    )
    return text.translate(trans)


def _parse_number(raw: str) -> float | None:
    s = _normalize_digits(raw.replace(",", "").replace("،", "").replace(" ", ""))
    try:
        return float(s)
    except ValueError:
        return None


def _extract_value_after_label(text: str, label_pattern: str) -> dict[str, Any] | None:
    pat = rf"(?:{label_pattern})\s*[:：\-]?\s*{NUMBER}\s*{UNIT}?"
    m = re.search(pat, text, re.I | re.MULTILINE)
    if m:
        val = _parse_number(m.group(1))
        if val is not None:
            unit_m = re.search(
                rf"{re.escape(m.group(1))}\s*({UNIT})",
                m.group(0),
                re.I,
            )
            unit = unit_m.group(1) if unit_m and unit_m.group(1) else ""
            return {"value": val, "raw": m.group(0).strip(), "unit": unit.strip()}
    return None


def extract_financial_metrics(text: str) -> dict[str, Any]:
    norm = _normalize_digits(text)
    extracted: dict[str, Any] = {}
    for key, patterns in METRIC_PATTERNS.items():
        for pat in patterns:
            hit = _extract_value_after_label(norm, pat)
            if hit:
                extracted[key] = {
                    "label_fa": METRIC_LABELS_FA[key],
                    "value": hit["value"],
                    "unit": hit["unit"],
                    "raw": hit["raw"],
                    "source": "extracted",
                }
                break

    table_hits = _extract_table_rows(norm)
    for key, hit in table_hits.items():
        if key not in extracted:
            extracted[key] = hit

    for key, hit in _extract_money_mentions(norm).items():
        if key not in extracted:
            extracted[key] = hit

    predicted = predict_metrics(extracted)
    return {
        "extracted": extracted,
        "predicted": predicted,
        "summary": _build_summary(extracted, predicted),
    }


def _extract_money_mentions(text: str) -> dict[str, Any]:
    found: dict[str, Any] = {}
    patterns = [
        ("revenue", r"(?:درآمد|فروش)"),
        ("net_profit", r"(?:سود\s*خالص|زیان\s*خالص)"),
        ("capital", r"(?:سرمایه|افزایش\s*سرمایه)"),
        ("dividend", r"(?:تقسیم\s*سود|سود\s*نقدی)"),
    ]
    for key, label_pat in patterns:
        pat = rf"(?:{label_pat}).{{0,40}}?{NUMBER}\s*{UNIT}"
        m = re.search(pat, text, re.I)
        if m:
            val = _parse_number(m.group(1))
            if val is not None:
                found[key] = {
                    "label_fa": METRIC_LABELS_FA.get(key, key),
                    "value": val,
                    "unit": "",
                    "raw": m.group(0)[:200],
                    "source": "proximity",
                }
    return found


def _extract_table_rows(text: str) -> dict[str, Any]:
    found: dict[str, Any] = {}
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for line in lines:
        for key, patterns in METRIC_PATTERNS.items():
            if key in found:
                continue
            for pat in patterns:
                if re.search(pat, line, re.I):
                    nums = re.findall(NUMBER, _normalize_digits(line))
                    if nums:
                        val = _parse_number(nums[-1])
                        if val is not None:
                            found[key] = {
                                "label_fa": METRIC_LABELS_FA[key],
                                "value": val,
                                "unit": "",
                                "raw": line[:200],
                                "source": "table_row",
                            }
                    break
    return found


def predict_metrics(extracted: dict[str, Any]) -> dict[str, Any]:
    predicted: dict[str, Any] = {}
    rev = _val(extracted, "revenue")
    np_ = _val(extracted, "net_profit")
    op = _val(extracted, "operating_profit")
    eq = _val(extracted, "equity")
    assets = _val(extracted, "total_assets")
    liab = _val(extracted, "total_liabilities")

    if rev and op and "operating_margin" not in extracted:
        margin = round((op / rev) * 100, 2)
        predicted["operating_margin"] = {
            "label_fa": METRIC_LABELS_FA["operating_margin"],
            "value": margin,
            "unit": "%",
            "source": "predicted",
            "formula": "operating_profit / revenue",
        }

    if np_ and eq and "return_on_equity" not in extracted:
        roe = round((np_ / eq) * 100, 2)
        predicted["return_on_equity"] = {
            "label_fa": METRIC_LABELS_FA["return_on_equity"],
            "value": roe,
            "unit": "%",
            "source": "predicted",
            "formula": "net_profit / equity",
        }

    if np_ and assets and "return_on_assets" not in extracted:
        roa = round((np_ / assets) * 100, 2)
        predicted["return_on_assets"] = {
            "label_fa": METRIC_LABELS_FA["return_on_assets"],
            "value": roa,
            "unit": "%",
            "source": "predicted",
            "formula": "net_profit / total_assets",
        }

    if assets and liab and eq is None and "equity" not in extracted:
        eq_calc = assets - liab
        predicted["equity"] = {
            "label_fa": METRIC_LABELS_FA["equity"],
            "value": round(eq_calc, 2),
            "unit": "",
            "source": "predicted",
            "formula": "total_assets - total_liabilities",
        }

    if rev and np_ and "net_margin" not in extracted:
        predicted["net_margin"] = {
            "label_fa": "حاشیه سود خالص",
            "value": round((np_ / rev) * 100, 2),
            "unit": "%",
            "source": "predicted",
            "formula": "net_profit / revenue",
        }

    return predicted


def _val(data: dict[str, Any], key: str) -> float | None:
    item = data.get(key)
    if not item:
        return None
    return item.get("value")


def _build_summary(extracted: dict, predicted: dict) -> list[str]:
    lines = []
    for key in ("revenue", "net_profit", "operating_profit", "eps", "total_assets", "equity"):
        if key in extracted:
            m = extracted[key]
            lines.append(f"{m['label_fa']}: {m['value']:,.0f} {m.get('unit', '')}".strip())
    for key, m in predicted.items():
        lines.append(f"{m['label_fa']} (پیش‌بینی): {m['value']:,.2f} {m.get('unit', '')}".strip())
    return lines
