from datetime import date

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.database.models import (
    Portfolio,
    ReportRun,
    DailyValuation,
    Report
)


COMPLETED_STATUS = "validated_pending_review"

# 1. 포트폴리오 목록 조회
def list_portfolios(session: Session) -> list:
    stmt = select(Portfolio).order_by(Portfolio.portfolio_id)

    return list(session.scalars(stmt).all())

def get_portfolio(session: Session, portfolio_id: str) -> Portfolio | None:
    return session.get(Portfolio, portfolio_id)

# 2. 보고서 실행 이력 조회
def list_runs(
    session: Session,
    mode: str = "live",
    status: str | None = None,
    portfolio_id: str | None = None,
    report_date: date | None = None,
    limit: int = 20,
    offset: int = 0
) -> list:
    stmt = select(ReportRun).where(ReportRun.mode == mode)

    if status is not None:
        stmt = stmt.where(ReportRun.status == status)

    if portfolio_id is not None:
        stmt = stmt.where(ReportRun.portfolio_id == portfolio_id)

    if report_date is not None:
        stmt = stmt.where(ReportRun.report_date == report_date)

    stmt = (stmt.order_by(ReportRun.started_at.desc(), ReportRun.run_id.desc()).limit(limit).offset(offset))

    return list(session.scalars(stmt).all())

# 3. 개별 실행 상세 조회
def get_run(session: Session, run_id: str) -> ReportRun | None:
    return session.get(ReportRun, run_id)

# 4. 최종 보고서 조회
def get_report(session: Session, run_id: str) -> Report | None:
    stmt = (select(Report)
            .join(ReportRun, Report.run_id == ReportRun.run_id)
            .where(Report.run_id == run_id,
                   ReportRun.status == COMPLETED_STATUS)
            )

    return session.scalars(stmt).one_or_none()

# 5. 날짜별 포트폴리오 운용 성과 조회
def get_performance(
    session: Session,
    portfolio_id: str,
    mode: str = "live",
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = 365
) -> list[dict]:
    stmt = (
        select(
            ReportRun.run_id,
            ReportRun.report_date,
            DailyValuation.current_total_value,
            DailyValuation.cash,
            DailyValuation.daily_pnl,
            DailyValuation.daily_return_pct,
            DailyValuation.cumulative_return_pct,
            DailyValuation.benchmark_return_pct,
            DailyValuation.excess_return_pp,

            # 동일 거래일의 최신 완료 실행을 선택
            func.row_number().over(
                partition_by=ReportRun.report_date,
                order_by=(
                    ReportRun.finished_at.desc().nulls_last(),
                    ReportRun.started_at.desc(),
                    ReportRun.run_id.desc()
                )
            ).label("row_num")
        )
        .select_from(ReportRun)
        .join(
            DailyValuation,
            ReportRun.run_id == DailyValuation.run_id
        )
        .where(
            ReportRun.portfolio_id == portfolio_id,
            ReportRun.mode == mode,
            ReportRun.status == COMPLETED_STATUS,
            ReportRun.report_date.is_not(None)
        )
    )

    if start_date is not None:
        stmt = stmt.where(ReportRun.report_date >= start_date)

    if end_date is not None:
        stmt = stmt.where(ReportRun.report_date <= end_date)

    ranked = stmt.subquery()

    final_stmt = (
        select(
            ranked.c.run_id,
            ranked.c.report_date,
            ranked.c.current_total_value,
            ranked.c.cash,
            ranked.c.daily_pnl,
            ranked.c.daily_return_pct,
            ranked.c.cumulative_return_pct,
            ranked.c.benchmark_return_pct,
            ranked.c.excess_return_pp
        )
        .where(ranked.c.row_num == 1)
        .order_by(ranked.c.report_date.desc())
        .limit(limit)
    )

    rows = session.execute(final_stmt).mappings().all()

    # 차트에서 사용하기 쉽도록 날짜 오름차순 반환
    return [dict(row) for row in reversed(rows)]

