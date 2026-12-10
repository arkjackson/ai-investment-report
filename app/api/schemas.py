from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict

Mode = Literal["sample", "live"]

RunStatus = Literal[
    "running",
    "validated_pending_review",
    "failed"
]

class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

class PortfolioResponse(APIModel):
    portfolio_id: str
    portfolio_name: str
    currency: str
    initial_capital: Decimal
    initialization_date: date | None
    benchmark: str
    is_simulated: bool

class ReportRunResponse(APIModel):
    run_id: str
    portfolio_id: str | None
    mode: Mode
    report_date: date | None
    status: RunStatus
    started_at: datetime
    finished_at: datetime | None
    error_type: str | None

class ReportResponse(APIModel):
    run_id: str
    content_md: str
    report_payload: dict
    validation_result: dict
    generation_metadata: dict
    created_at: datetime

class PerformanceResponse(APIModel):
    run_id: str
    report_date: date
    current_total_value: Decimal
    cash: Decimal
    daily_pnl: Decimal
    daily_return_pct: Decimal
    cumulative_return_pct: Decimal
    benchmark_return_pct: Decimal
    excess_return_pp: Decimal