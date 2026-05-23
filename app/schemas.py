from datetime import datetime
from pydantic import BaseModel, Field


class ReportOut(BaseModel):
    id: int
    title: str
    symbol: str
    company_name: str
    report_type: str
    period: str
    publish_date: str
    source_file: str
    page_count: int
    ocr_used: bool
    status: str
    structured_data: dict
    created_at: datetime

    model_config = {"from_attributes": True}


class ReportDetail(ReportOut):
    raw_text: str
    chunks_count: int = 0


class SearchHit(BaseModel):
    report_id: int
    title: str
    symbol: str
    snippet: str
    score: float
    chunk_index: int


class SearchResponse(BaseModel):
    query: str
    results: list[SearchHit]


class QARequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    report_id: int | None = None
    use_llm: bool | None = None


class QASource(BaseModel):
    report_id: int
    title: str
    symbol: str
    snippet: str
    score: float


class QAResponse(BaseModel):
    question: str
    answer: str
    sources: list[QASource]
    mode: str


class IngestResponse(BaseModel):
    report_id: int
    title: str
    symbol: str
    message: str


class StatsResponse(BaseModel):
    reports_count: int
    chunks_count: int
    symbols: list[str]
    report_types: list[str]
