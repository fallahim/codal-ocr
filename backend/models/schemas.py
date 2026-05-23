from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class FinancialMetric(BaseModel):
    label: str
    value: str | float | None = None
    unit: str | None = None


class CodalReportExtract(BaseModel):
    title: str | None = None
    symbol: str | None = None
    company_name: str | None = None
    report_type: str | None = None
    fiscal_period: str | None = None
    publish_date: str | None = None
    tracing_no: str | None = None
    metrics: list[FinancialMetric] = Field(default_factory=list)
    summary: str | None = None
    raw_text_preview: str | None = None


class ReportCreateResponse(BaseModel):
    id: int
    filename: str
    status: str
    extract: CodalReportExtract
    chunk_count: int


class ReportSummary(BaseModel):
    id: int
    filename: str
    symbol: str | None
    company_name: str | None
    report_type: str | None
    fiscal_period: str | None
    publish_date: str | None
    created_at: datetime


class ReportDetail(ReportSummary):
    title: str | None
    tracing_no: str | None
    metrics: list[FinancialMetric]
    summary: str | None
    full_text: str | None


class SearchHit(BaseModel):
    report_id: int
    symbol: str | None
    company_name: str | None
    snippet: str
    score: float


class QARequest(BaseModel):
    question: str
    report_id: int | None = None
    top_k: int = 5


class QASource(BaseModel):
    report_id: int
    symbol: str | None
    snippet: str
    score: float


class QAResponse(BaseModel):
    answer: str
    sources: list[QASource]
    confidence: float


class StatsResponse(BaseModel):
    total_reports: int
    total_chunks: int
    symbols: list[str]
    report_types: list[str]
