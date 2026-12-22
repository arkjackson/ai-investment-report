from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Callable


from sqlalchemy import create_engine, select, text
from sqlalchemy.pool import NullPool

from app.database.connection import get_database_url
from app.database.models import ReportRun, Report
from app.pipeline.data_loader import load_json, OUTPUT_DIR
from app.pipeline.trading_time import ensure_report_date_ready
from app.collectors.kis.calendar import is_market_open

LOCK_ID = 731205

@contextmanager
def daily_job_lock():
    """동시에 하나의 live 작업만 실행하도록 제한."""

    engine = create_engine(get_database_url(), poolclass=NullPool)

    try:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:

            acquired = connection.execute(
                text("SELECT pg_try_advisory_lock(:lock_id)"),
                {"lock_id": LOCK_ID}
            ).scalar_one()

            yield connection if acquired else None

    finally:
        engine.dispose()

def get_existing_state(connection, report_date: date, portfolio_id: str) -> str | None:
    """기존 실행 이력을 확인."""
    rows = connection.execute(
        select(
            ReportRun.status,
            ReportRun.error_type,
            ReportRun.portfolio_id,
            Report.run_id
        )
        .outerjoin(
            Report,
            Report.run_id == ReportRun.run_id
        )
        .where(
            ReportRun.mode == "live",
            ReportRun.report_date == report_date
        )
    ).all()

    for status, error_type, pid, report_id in rows:
        if pid == portfolio_id and status == "validated_pending_review":
            if report_id is None:
                raise RuntimeError("Report data is missing.")

            return "already_completed"

    for status, error_type, pid, report_id in rows:
        if status == "running":
            raise RuntimeError("An unfinished report run exists.")

        if pid in {None, portfolio_id} and status == "failed" and (error_type or "").startswith("Persistence:"):
            raise RuntimeError("Recover the previous persistence failure first.")

    return None

def run_daily_report(report_date: date, pipeline: Callable[..., Path]) -> str:
    """일일 보고서 생성 작업 실행."""
    ensure_report_date_ready(report_date)

    with daily_job_lock() as connection:
        if connection is None:
            return "locked"

        portfolio = load_json(OUTPUT_DIR / "portfolio_live.json")

        portfolio_id = portfolio["portfolio_id"]

        state = get_existing_state(connection, report_date, portfolio_id)

        if state is not None:
            return state

        if not is_market_open(report_date):
            return "market_closed"

        pipeline(mode="live", requested_date=report_date)

        return "completed"