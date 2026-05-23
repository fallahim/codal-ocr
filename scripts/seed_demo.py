import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.database import Base, SessionLocal, engine
from app.services.ingestion import ingest_text

DEMO_REPORTS = [
    {
        "title": "فولاد - صورت‌های مالی فصل دوم ۱۴۰۴",
        "symbol": "فولاد",
        "company_name": "فولاد مبارکه اصفهان",
        "report_type": "صورت‌های مالی",
        "period": "فصل دوم ۱۴۰۴",
        "publish_date": "1404/05/15",
        "text": """
شرکت: فولاد مبارکه اصفهان
نماد: فولاد
نوع گزارش: صورت‌های مالی وضعیت و جریان وجوه نقد
دوره: فصل دوم سال مالی ۱۴۰۴
تاریخ انتشار: 1404/05/15

خلاصه مدیریت:
- درآمد عملیاتی: ۱۲۵,۴۰۰ میلیارد ریال
- سود خالص: ۱۸,۲۰۰ میلیارد ریال
- دارایی‌ها: ۴۸۰,۰۰۰ میلیارد ریال
- بدهی‌ها: ۲۱۰,۰۰۰ میلیارد ریال
- حقوق مالکانه: ۲۷۰,۰۰۰ میلیارد ریال

نکات کلیدی:
• رشد ۸ درصدی فروش نسبت به فصل قبل
• کاهش هزینه‌های عمومی ۳ درصد
• برنامه توسعه خط گندله‌سازی در حال اجرا

تصمیمات مجمع:
- تقسیم سود نقدی ۶۵۰ ریال به ازای هر سهم
- انتخاب حسابرس مستقل
        """.strip(),
    },
    {
        "title": "شپنا - گزارش فعالیت ماهانه مرداد ۱۴۰۴",
        "symbol": "شپنا",
        "company_name": "پالایش نفت اصفهان",
        "report_type": "گزارش فعالیت ماهانه",
        "period": "مرداد ۱۴۰۴",
        "publish_date": "1404/06/02",
        "text": """
شرکت: پالایش نفت اصفهان
نماد: شپنا
گزارش فعالیت ماهانه
دوره: مرداد ۱۴۰۴

فروش: ۹۸,۱۰۰ میلیارد ریال
سود خالص: ۷,۴۰۰ میلیارد ریال

• حجم تولید بنزین ۱۲٪ افزایش یافت
• بهره‌وری واحد هیدروژن‌گیری بهبود یافت
• ریسک نوسان نرخ ارز همچنان پایش می‌شود

تصمیمات هیئت مدیره:
- تمدید قرارداد خدمات پشتیبانی فنی
        """.strip(),
    },
    {
        "title": "فملی - افزایش سرمایه و مجمع عمومی",
        "symbol": "فملی",
        "company_name": "ملی صنایع مس ایران",
        "report_type": "افزایش سرمایه",
        "period": "۱۴۰۴",
        "publish_date": "1404/04/28",
        "text": """
شرکت: ملی صنایع مس ایران
نماد: فملی
نوع: افزایش سرمایه از محل آورده و سود انباشته

مبلغ افزایش: ۵۰,۰۰۰ میلیارد ریال
درصد افزایش: ۳۵٪

مصوبات مجمع عمومی فوق‌العاده:
- تصویب افزایش سرمایه
- اصلاح اساسنامه
- تعیین روزنامه کثیرالانتشار

سود خالص سال قبل: ۴۲,۰۰۰ میلیارد ریال
        """.strip(),
    },
]


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        for item in DEMO_REPORTS:
            ingest_text(
                db,
                title=item["title"],
                text=item["text"],
                meta={
                    "symbol": item["symbol"],
                    "company_name": item["company_name"],
                    "report_type": item["report_type"],
                    "period": item["period"],
                    "publish_date": item["publish_date"],
                    "source_file": "demo_seed.txt",
                },
            )
        print(f"Seeded {len(DEMO_REPORTS)} demo reports.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
