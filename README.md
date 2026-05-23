# Codal OCR & Document Understanding

دمو کامل استخراج اطلاعات از گزارش‌های کدال، ذخیره‌سازی، بازیابی معنایی و پرسش‌وپاسخ (RAG).

## قابلیت‌ها

- **OCR / استخراج متن**: `pdfplumber` برای PDF متنی، fallback با `PyMuPDF` + OCR
- **درک سند**: استخراج نماد، شرکت، نوع گزارش، دوره، اعداد مالی، تصمیمات
- **ذخیره‌سازی**: SQLite + ChromaDB برای embeddings
- **جستجوی معنایی**: بازیابی بخش‌های مرتبط
- **پرسش‌وپاسخ**: RAG استخراجی (بدون API) یا LLM با OpenAI (اختیاری)
- **رابط وب فارسی RTL**

## نصب

```bash
cd d:\codal-ocr
py -m venv .venv
.\.venv\Scripts\activate
py -m pip install -r requirements.txt
py scripts\seed_demo.py
py run.py
```

مرورگر: http://localhost:8765

## OCR اختیاری

برای PDF اسکن‌شده، یکی از این‌ها را نصب کنید:

```bash
py -m pip install pytesseract
# یا
py -m pip install rapidocr-onnxruntime
```

و Tesseract با زبان فارسی (`fas`) روی سیستم.

## LLM (اختیاری)

```bash
copy .env.example .env
# OPENAI_API_KEY=sk-...
# USE_LLM_QA=true
```

## API

| Endpoint | توضیح |
|----------|--------|
| `POST /api/reports/upload` | آپلود PDF |
| `GET /api/reports` | لیست گزارش‌ها |
| `GET /api/search?q=...` | جستجوی معنایی |
| `POST /api/qa` | پرسش‌وپاسخ |

## ساختار

```
app/
  main.py           # FastAPI
  services/         # OCR, extractor, embeddings, RAG
  api/              # REST endpoints
  static/           # UI فارسی
data/               # DB, uploads, chroma
scripts/seed_demo.py
```
