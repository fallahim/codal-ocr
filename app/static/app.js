const $ = (id) => document.getElementById(id);

async function api(path, opts = {}) {
  const res = await fetch(path, opts);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || res.statusText);
  }
  return res.json();
}

function renderMetrics(fm) {
  if (!fm) return "";
  const ext = fm.extracted || {};
  const pred = fm.predicted || {};
  let html = "";
  for (const [k, m] of Object.entries(ext)) {
    html += `<span class="tag metric-extracted" title="${k}">${m.label_fa}: ${formatNum(m.value)} ${m.unit || ""}</span>`;
  }
  for (const [k, m] of Object.entries(pred)) {
    html += `<span class="tag metric-predicted" title="پیش‌بینی: ${m.formula || k}">${m.label_fa}*: ${formatNum(m.value)} ${m.unit || ""}</span>`;
  }
  return html;
}

function formatNum(n) {
  if (n == null) return "—";
  return Number(n).toLocaleString("fa-IR", { maximumFractionDigits: 2 });
}

async function loadStats() {
  const s = await api("/api/reports/stats");
  $("stats").innerHTML = `
    <span class="stat-pill">گزارش: <strong>${s.reports_count}</strong></span>
    <span class="stat-pill">قطعه متن: <strong>${s.chunks_count}</strong></span>
    <span class="stat-pill">نمادها: <strong>${s.symbols.length}</strong></span>
  `;
}

async function loadReports() {
  const reports = await api("/api/reports");
  const filter = $("reportFilter");
  filter.innerHTML = '<option value="">همه گزارش‌ها</option>';
  const list = $("reportsList");
  list.innerHTML = "";

  if (!reports.length) {
    list.innerHTML = "<p class='msg'>هنوز گزارشی بارگذاری نشده.</p>";
    return;
  }

  for (const r of reports) {
    filter.innerHTML += `<option value="${r.id}">${r.symbol || r.title} — ${r.report_type}</option>`;
    const fm = r.structured_data?.financial_metrics;
    const finTags = renderMetrics(fm);
    const summary = (fm?.summary || []).slice(0, 3).map((s) => `<div class="snippet">${s}</div>`).join("");
    const el = document.createElement("div");
    el.className = "report-item";
    el.innerHTML = `
      <h3>${r.title}</h3>
      <div class="meta">نماد: ${r.symbol || "—"} | نوع: ${r.report_type} | دوره: ${r.period || "—"} | OCR: ${r.ocr_used ? "بله" : "خیر"}</div>
      <div class="financials">${finTags || "<span class='tag'>معیار مالی استخراج نشد</span>"}</div>
      ${summary}
      <div class="actions">
        <button data-id="${r.id}" class="view-btn">معیارها و متن</button>
        <button data-id="${r.id}" class="danger del-btn">حذف</button>
      </div>
      <pre class="detail" style="display:none;margin-top:0.75rem;font-size:0.8rem;white-space:pre-wrap;"></pre>
    `;
    list.appendChild(el);
  }

  list.querySelectorAll(".view-btn").forEach((btn) => {
    btn.onclick = async () => {
      const detail = await api(`/api/reports/${btn.dataset.id}`);
      const pre = btn.closest(".report-item").querySelector(".detail");
      pre.style.display = pre.style.display === "none" ? "block" : "none";
      const fm = detail.structured_data?.financial_metrics || {};
      pre.textContent =
        "=== معیارهای استخراج‌شده ===\n" +
        JSON.stringify(fm.extracted, null, 2) +
        "\n\n=== پیش‌بینی ===\n" +
        JSON.stringify(fm.predicted, null, 2) +
        "\n\n--- متن ---\n" +
        (detail.raw_text || "").slice(0, 2500);
    };
  });

  list.querySelectorAll(".del-btn").forEach((btn) => {
    btn.onclick = async () => {
      if (!confirm("حذف این گزارش؟")) return;
      await api(`/api/reports/${btn.dataset.id}`, { method: "DELETE" });
      loadReports();
      loadStats();
    };
  });
}

$("uploadForm").onsubmit = async (e) => {
  e.preventDefault();
  const msg = $("uploadMsg");
  msg.className = "msg";
  const files = [...$("pdfFile").files];
  if (!files.length) return;
  const fd = new FormData();
  for (const f of files) fd.append("files", f);
  try {
    msg.textContent = `در حال OCR و استخراج ${files.length} فایل (ممکن است چند دقیقه طول بکشد)...`;
    const res =
      files.length === 1
        ? [await api("/api/reports/upload", { method: "POST", body: (() => { const x = new FormData(); x.append("file", files[0]); return x; })() })]
        : await api("/api/reports/upload/batch", { method: "POST", body: fd });
    msg.textContent = res.map((r) => `${r.title}: ${r.message}`).join(" | ");
    loadReports();
    loadStats();
  } catch (err) {
    msg.className = "msg error";
    msg.textContent = err.message;
  }
};

$("searchBtn").onclick = async () => {
  const q = $("searchQ").value.trim();
  if (!q) return;
  const box = $("searchResults");
  box.innerHTML = "در حال جستجو...";
  const res = await api(`/api/search?q=${encodeURIComponent(q)}`);
  box.innerHTML = res.results.length
    ? res.results
        .map(
          (h) => `
        <div class="hit">
          <div class="meta"><span class="score">${(h.score * 100).toFixed(0)}%</span> ${h.title} (${h.symbol})</div>
          <div class="snippet">${h.snippet}</div>
        </div>`
        )
        .join("")
    : "<p class='msg'>نتیجه‌ای یافت نشد.</p>";
};

$("askBtn").onclick = async () => {
  const question = $("question").value.trim();
  if (!question) return;
  const reportId = $("reportFilter").value;
  const body = { question, use_llm: $("useLlm").checked };
  if (reportId) body.report_id = parseInt(reportId, 10);

  $("answer").textContent = "در حال پاسخ...";
  $("sources").innerHTML = "";
  const res = await api("/api/qa", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  $("answer").textContent = res.answer;
  $("sources").innerHTML = res.sources.length
    ? "<h3 style='font-size:0.9rem;margin-bottom:0.5rem;color:var(--muted)'>منابع:</h3>" +
      res.sources
        .map(
          (s) => `
        <div class="hit">
          <div class="meta"><span class="score">${(s.score * 100).toFixed(0)}%</span> ${s.title}</div>
          <div class="snippet">${s.snippet}</div>
        </div>`
        )
        .join("")
    : "";
};

loadStats();
loadReports();
