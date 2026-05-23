import os

import httpx
import pandas as pd
import streamlit as st

API_BASE = os.getenv("API_BASE", "http://127.0.0.1:8000/api/v1")

st.set_page_config(
    page_title="کدال OCR | Doc Understanding",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
    .stApp { direction: rtl; text-align: right; }
    h1, h2, h3, p, label, .stMarkdown { font-family: Tahoma, Arial, sans-serif; }
    [data-testid="stSidebar"] { direction: rtl; text-align: right; }
</style>
""",
    unsafe_allow_html=True,
)


def api(method: str, path: str, **kwargs):
    url = f"{API_BASE}{path}"
    with httpx.Client(timeout=120.0) as client:
        r = getattr(client, method)(url, **kwargs)
        r.raise_for_status()
        return r.json()


st.title("📊 دمو Codal OCR & Document Understanding")
st.caption("استخراج ساختاریافته، ذخیره‌سازی، جستجو و پرسش‌وپاسخ روی گزارش‌های کدال")

try:
    health = api("get", "/health")
    st.sidebar.success(f"API: {health.get('status', 'ok')}")
except Exception as e:
    st.error(f"API در دسترس نیست. ابتدا سرور را اجرا کنید: `uvicorn backend.main:app --reload` — {e}")
    st.stop()

stats = api("get", "/stats")
col1, col2, col3, col4 = st.columns(4)
col1.metric("گزارش‌ها", stats["total_reports"])
col2.metric("چانک‌های برداری", stats["total_chunks"])
col3.metric("نمادها", len(stats["symbols"]))
col4.metric("انواع گزارش", len(stats["report_types"]))

tab_upload, tab_reports, tab_search, tab_qa = st.tabs(
    ["بارگذاری", "گزارش‌ها", "جستجوی معنایی", "پرسش و پاسخ"]
)

with tab_upload:
    st.subheader("بارگذاری گزارش کدال")
    uploaded = st.file_uploader(
        "PDF، تصویر یا TXT",
        type=["pdf", "png", "jpg", "jpeg", "tiff", "bmp", "webp", "txt"],
    )
    if uploaded and st.button("پردازش و ذخیره", type="primary"):
        with st.spinner("OCR و استخراج..."):
            files = {"file": (uploaded.name, uploaded.getvalue(), uploaded.type)}
            result = api("post", "/reports/upload", files=files)
        st.success(f"گزارش #{result['id']} ذخیره شد — {result['chunk_count']} بخش")
        ex = result["extract"]
        c1, c2 = st.columns(2)
        with c1:
            st.json(
                {
                    "نماد": ex.get("symbol"),
                    "شرکت": ex.get("company_name"),
                    "نوع": ex.get("report_type"),
                    "دوره": ex.get("fiscal_period"),
                }
            )
        with c2:
            if ex.get("metrics"):
                st.dataframe(pd.DataFrame(ex["metrics"]), use_container_width=True)
        if ex.get("summary"):
            st.info(ex["summary"])

with tab_reports:
    reports = api("get", "/reports")
    if not reports:
        st.info("هنوز گزارشی ثبت نشده. نمونه‌ها با راه‌اندازی API بارگذاری می‌شوند.")
    else:
        df = pd.DataFrame(reports)
        st.dataframe(
            df[
                [
                    "id",
                    "symbol",
                    "company_name",
                    "report_type",
                    "fiscal_period",
                    "publish_date",
                    "filename",
                ]
            ],
            use_container_width=True,
        )
        rid = st.selectbox("مشاهده جزئیات", [r["id"] for r in reports], format_func=lambda x: f"#{x}")
        if rid:
            detail = api("get", f"/reports/{rid}")
            st.markdown(f"**{detail.get('title') or detail['filename']}**")
            st.write(detail.get("summary") or "—")
            if detail.get("metrics"):
                st.dataframe(pd.DataFrame(detail["metrics"]), use_container_width=True)
            with st.expander("متن کامل"):
                st.text(detail.get("full_text") or "")
            if st.button("حذف گزارش", type="secondary"):
                api("delete", f"/reports/{rid}")
                st.rerun()

with tab_search:
    q = st.text_input("جستجو در محتوای گزارش‌ها", placeholder="مثال: سود خالص فولاد")
    if st.button("جستجو") and q:
        hits = api("get", "/search", params={"q": q, "top_k": 8})
        for h in hits:
            st.markdown(
                f"**#{h['report_id']}** {h.get('symbol') or ''} — "
                f"امتیاز: {h['score']:.2f}"
            )
            st.caption(h["snippet"][:350] + "...")

with tab_qa:
    reports = api("get", "/reports")
    scope = st.radio("محدوده", ["همه گزارش‌ها", "یک گزارش"], horizontal=True)
    report_id = None
    if scope == "یک گزارش" and reports:
        report_id = st.selectbox(
            "گزارش",
            [r["id"] for r in reports],
            format_func=lambda i: next(
                f"{r['symbol']} — {r['company_name']}" for r in reports if r["id"] == i
            ),
        )
    question = st.text_area(
        "سؤال",
        placeholder="سود خالص فولاد در شش ماهه اخیر چقدر بود؟",
        height=80,
    )
    if st.button("پاسخ", type="primary") and question:
        body = {"question": question, "top_k": 5}
        if report_id:
            body["report_id"] = report_id
        resp = api("post", "/qa", json=body)
        st.markdown(f"**پاسخ** (اطمینان: {resp['confidence']:.0%})")
        st.write(resp["answer"])
        st.divider()
        st.markdown("**منابع**")
        for s in resp.get("sources", []):
            st.caption(f"گزارش #{s['report_id']} | {s.get('symbol')} | {s['score']:.2f}")
            st.text(s["snippet"][:300])

st.sidebar.markdown("### نمونه سؤالات")
for sample in [
    "سود خالص فولاد چقدر است؟",
    "درآمد عملیاتی فملی",
    "نوع گزارش شپنا",
    "تاریخ انتشار گزارش فولاد",
]:
    st.sidebar.code(sample)
