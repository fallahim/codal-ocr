import re

from backend.services.vector_store import search

QA_TEMPLATES = {
    "سود": "بر اساس متن گزارش، اطلاعات مرتبط با سود:",
    "درآمد": "بر اساس متن گزارش، اطلاعات مرتبط با درآمد:",
    "نماد": "نماد بورسی در گزارش:",
    "شرکت": "نام شرکت در گزارش:",
    "دوره": "دوره مالی گزارش:",
    "تاریخ": "تاریخ انتشار:",
}


def _keyword_boost(question: str, snippet: str) -> float:
    q_words = set(re.findall(r"[\wآ-ی]+", question.lower()))
    s_words = set(re.findall(r"[\wآ-ی]+", snippet.lower()))
    if not q_words:
        return 0.0
    overlap = len(q_words & s_words) / len(q_words)
    return overlap * 0.15


def _synthesize_answer(question: str, contexts: list[str]) -> str:
    if not contexts:
        return "پاسخی در پایگاه داده یافت نشد. ابتدا گزارش‌های کدال را بارگذاری کنید."

    combined = "\n---\n".join(contexts[:3])
    q = question.strip()

    for key, prefix in QA_TEMPLATES.items():
        if key in q:
            lines = [ln for ln in combined.splitlines() if key in ln or key in ln.lower()]
            if lines:
                return f"{prefix}\n" + "\n".join(lines[:5])
            break

    sentences = re.split(r"(?<=[.؟!])\s+|\n+", combined)
    q_tokens = set(re.findall(r"[\wآ-ی]{2,}", q.lower()))
    ranked = []
    for s in sentences:
        s = s.strip()
        if len(s) < 20:
            continue
        st = set(re.findall(r"[\wآ-ی]{2,}", s.lower()))
        score = len(q_tokens & st)
        if score:
            ranked.append((score, s))
    ranked.sort(key=lambda x: -x[0])
    if ranked:
        top = [s for _, s in ranked[:4]]
        return "بر اساس گزارش‌های ذخیره‌شده:\n" + "\n".join(f"• {t}" for t in top)

    preview = combined[:1200].strip()
    return f"خلاصه‌ای از متن مرتبط:\n{preview}"


async def answer_question(
    question: str,
    report_id: int | None = None,
    top_k: int = 5,
) -> tuple[str, list[dict], float]:
    hits = search(question, top_k=top_k, report_id=report_id)
    for h in hits:
        h["score"] = min(1.0, h["score"] + _keyword_boost(question, h.get("snippet", "")))

    hits.sort(key=lambda x: -x["score"])
    contexts = [h["snippet"] for h in hits if h.get("snippet")]
    answer = _synthesize_answer(question, contexts)
    confidence = hits[0]["score"] if hits else 0.0
    return answer, hits, confidence
