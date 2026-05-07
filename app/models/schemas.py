from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=5,
        max_length=1000,
        description="Natural language question about your data",
    )
    max_rows: int = Field(default=100, ge=1, le=1000)


class QueryResponse(BaseModel):
    question: str
    sql: str
    results: list[dict[str, Any]]
    row_count: int
    execution_time_ms: float
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ErrorResponse(BaseModel):
    error: str
    detail: str | None = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class HealthResponse(BaseModel):
    status: str
    faiss_index_loaded: bool
    snowflake_connected: bool
    timestamp: datetime = Field(default_factory=datetime.utcnow)
