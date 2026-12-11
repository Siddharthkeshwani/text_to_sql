from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

Status = Literal["blocked", "pending_review", "needs_admin_approval", "approved", "rejected", "executed", "failed"]
RiskLevel = Literal["low", "medium", "high"]


class GenerateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=3, max_length=500)


class RejectIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    note: str | None = Field(default=None, max_length=1000)


class ApproveIn(RejectIn):
    edited_sql: str | None = Field(default=None, min_length=1, max_length=4000)


class GeneratedSQL(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    refused: bool
    refusal_reason: str | None
    sql: str | None = Field(max_length=4000)
    explanation: str = Field(max_length=2000)
    tables_used: list[str] = Field(max_length=6)
    assumptions: list[str] = Field(max_length=10)
    confidence: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def valid_decision(self):
        if not self.refused and not (self.sql and self.sql.strip()):
            raise ValueError("a successful response needs SQL")
        return self


class ReviewerVerdict(BaseModel):
    model_config = ConfigDict(extra="forbid")
    verdict: Literal["ok", "mismatch", "unsure"]
    issues: list[Annotated[str, Field(max_length=500)]] = Field(max_length=8)


class Check(BaseModel):
    name: str
    passed: bool
    severity: Literal["error", "warning", "info"]
    detail: str


class ValidationReport(BaseModel):
    ok: bool
    normalized_sql: str | None = None
    checks: list[Check]
    tables: list[str] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)
    output_columns: list[str] = Field(default_factory=list)
    sensitive_columns: list[str] = Field(default_factory=list)
    join_count: int = 0
    has_window: bool = False
    has_cte: bool = False
    error_codes: list[str] = Field(default_factory=list)
    total_cost: float | None = None
    plan_rows: int | None = None


class PipelineStep(BaseModel):
    step: str
    ok: bool
    ms: int
    detail: str


class Attempt(BaseModel):
    model: str
    outcome: str
    ms: int


class QueryRunOut(BaseModel):
    id: UUID
    user_id: UUID
    question: str
    status: Status
    generated_sql: str | None = None
    final_sql: str | None = None
    edited: bool = False
    explanation: str | None = None
    model_used: str | None = None
    source: Literal["llm", "example_library"] = "llm"
    fallback_chain: list[Attempt] = Field(default_factory=list)
    pipeline: list[PipelineStep] = Field(default_factory=list)
    validation: ValidationReport | None = None
    risk_level: RiskLevel | None = None
    risk_reasons: list[str] = Field(default_factory=list)
    reviewer_verdict: ReviewerVerdict | None = None
    confidence: float | None = None
    block_code: str | None = None
    approved_by: UUID | None = None
    approved_at: datetime | None = None
    review_note: str | None = None
    row_count: int | None = None
    exec_ms: int | None = None
    error_code: str | None = None
    created_at: datetime
    updated_at: datetime


class ExecutionOut(BaseModel):
    columns: list[str]
    rows: list[dict[str, JsonValue]]
    row_count: int
    truncated: bool
    exec_ms: int
