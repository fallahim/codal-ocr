from sqlalchemy.orm import Session

from app.config import settings
from app.models import QueryLog, Report
from app.services.embeddings import search_vectors


def _extractive_answer(question: str, contexts: list[str]) -> str:
    if not contexts:
        return "پاسخی در اسناد ذخیره‌شده یافت نشد. ابتدا گزارش کدال را بارگذاری کنید."

    q_tokens = {t for t in question.replace("؟", "").split() if len(t) > 2}
    best_lines: list[tuple[int, str]] = []

    for ctx in contexts:
        for line in ctx.splitlines():
            line = line.strip()
            if len(line) < 15:
                continue
            score = sum(1 for t in q_tokens if t in line)
            if score > 0:
                best_lines.append((score, line))

    best_lines.sort(key=lambda x: x[0], reverse=True)
    if best_lines:
        selected = [ln for _, ln in best_lines[:4]]
        return "بر اساس گزارش‌های مرتبط:\n" + "\n".join(f"• {s}" for s in selected)

    return contexts[0][:1200] + ("..." if len(contexts[0]) > 1200 else "")


def _llm_answer(question: str, contexts: list[str]) -> str | None:
    if not settings.openai_api_key:
        return None
    try:
        from openai import OpenAI

        client = OpenAI(api_key=settings.openai_api_key, base_url=settings.openai_base_url)
        context_block = "\n---\n".join(contexts[:5])
        prompt = (
            "شما دستیار تحلیل گزارش‌های کدال هستید. فقط بر اساس متن زیر پاسخ فارسی بدهید.\n"
            "اگر پاسخ در متن نیست، صریح بگویید در گزارش موجود نیست.\n\n"
            f"متن:\n{context_block}\n\nسوال: {question}"
        )
        resp = client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {"role": "system", "content": "دستیار تحلیل گزارش کدال. پاسخ کوتاه و دقیق."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
        )
        return resp.choices[0].message.content or ""
    except Exception:
        return None


def _metrics_context(db: Session, report_id: int | None) -> str:
    if not report_id:
        return ""
    report = db.get(Report, report_id)
    if not report:
        return ""
    fm = (report.structured_data or {}).get("financial_metrics", {})
    lines = list(fm.get("summary") or [])
    if not lines:
        ext = fm.get("extracted", {})
        for m in ext.values():
            lines.append(f"{m.get('label_fa')}: {m.get('value')} {m.get('unit', '')}")
    return "معیارهای مالی:\n" + "\n".join(lines) if lines else ""


def answer_question(
    db: Session,
    question: str,
    report_id: int | None = None,
    use_llm: bool | None = None,
) -> tuple[str, list[dict], str]:
    hits = search_vectors(question, report_id=report_id)
    contexts = [h["content"] for h in hits if h.get("content")]
    mc = _metrics_context(db, report_id)
    if mc:
        contexts.insert(0, mc)

    use_llm = settings.use_llm_qa if use_llm is None else use_llm
    mode = "rag"
    answer = _extractive_answer(question, contexts)

    if use_llm:
        llm_ans = _llm_answer(question, contexts)
        if llm_ans:
            answer = llm_ans
            mode = "llm_rag"

    sources = []
    for h in hits:
        report = db.get(Report, h.get("report_id"))
        sources.append(
            {
                "report_id": h.get("report_id"),
                "title": (report.title if report else h.get("title", "")),
                "symbol": (report.symbol if report else h.get("symbol", "")),
                "snippet": (h.get("content") or "")[:400],
                "score": h.get("score", 0.0),
            }
        )

    db.add(
        QueryLog(
            question=question,
            answer=answer,
            sources=sources,
            mode=mode,
        )
    )
    db.commit()

    return answer, sources, mode
