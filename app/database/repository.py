from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from requests import session
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.database.models import (
    Portfolio,
    Stock,
    ReportRun,
    PortfolioHolding,
    DailyStockPrice,
    DailyIndexPrice,
    DailyValuation,
    NewsArticle,
    Report,
    ReportNews
)

# 1. 데이터 변환 유틸리티
def to_decimal(value, scale: int = 2) -> Decimal:
    """금융 수치를 지정된 소수점 정밀도로 변환"""

    result = Decimal(str(value))

    if not result.is_finite():
        raise ValueError("Non-finite numeric value.")

    return result.quantize(
        Decimal("1").scaleb(-scale),
        rounding=ROUND_HALF_UP
    )


def to_date(value: str | None) -> date | None:

    if value is None:
        return None

    return date.fromisoformat(value)

def to_datetime(value: str | None) -> datetime | None:
    if value is None:
        return None

    result = datetime.fromisoformat(value.replace("Z", "+00:00"))

    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("Timezone information is required.")

    return result

# 2. 포트폴리오 및 종목 마스터 저장
def save_portfolio(session: Session, portfolio: dict) -> None:
    values = {
        "portfolio_id": portfolio["portfolio_id"],
        "portfolio_name": portfolio["portfolio_name"],
        "currency": portfolio["currency"],
        "initial_capital": to_decimal(portfolio["initial_capital"]),
        "initialization_date": to_date(portfolio.get("initialization_date")),
        "benchmark": portfolio["benchmark"],
        "is_simulated": portfolio["is_simulated"]
    }

    stmt = insert(Portfolio).values(**values)

    stmt = stmt.on_conflict_do_nothing(index_elements=[Portfolio.portfolio_id])

    session.execute(stmt)

    existing = session.get(Portfolio, portfolio["portfolio_id"])

    # 동일 ID의 포트폴리오 기본 정보 변경 방지
    for key, value in values.items():
        if getattr(existing, key) != value:
            raise ValueError(f"Portfolio metadata mismatch: {key}")

def save_stocks(session: Session, holdings: list[dict]) -> None:
    # 동시 실행 시 잠금 순서를 일정하게 유지
    for holding in sorted(holdings, key=lambda h: h["stock_code"]):
        stmt = insert(Stock).values(
            stock_code=holding["stock_code"],
            stock_name=holding["stock_name"]
        )

        stmt = stmt.on_conflict_do_nothing(
            index_elements=[Stock.stock_code]
        )

        session.execute(stmt)

# 3. 포트폴리오 보유 종목 저장
def save_holdings(session: Session, run_id: str, portfolio: dict) -> None:
    rows = [
        PortfolioHolding(
            run_id=run_id,
            stock_code=holding["stock_code"],
            stock_name=holding["stock_name"],
            quantity=holding["quantity"],
            average_price=to_decimal(holding["average_price"])
        )
        for holding in portfolio["holdings"]
    ]

    session.add_all(rows)

# 4. 시장 데이터 저장
def save_market_data(session: Session, run_id: str, market_data: dict) -> None:
    trade_date = to_date(market_data["report_date"])

    previous_date = to_date(market_data.get("previous_trading_date"))

    data_source = market_data["data_source"]

    stock_rows = [
        DailyStockPrice(
            run_id=run_id,
            stock_code=stock["stock_code"],
            trade_date=trade_date,
            previous_trade_date=previous_date,
            close_price=to_decimal(stock["close"]),
            previous_close=to_decimal(stock["previous_close"]),
            data_source=data_source
        )
        for stock in market_data["stocks"]
    ]

    index_rows = [
        DailyIndexPrice(
            run_id=run_id,
            index_code=index_code,
            trade_date=trade_date,
            previous_trade_date=previous_date,
            close_price=to_decimal(index["close"]),
            previous_close=to_decimal(index["previous_close"]),
            data_source=data_source
        )
        for index_code, index in market_data["indices"].items()
    ]

    session.add_all(stock_rows)
    session.add_all(index_rows)

# 5. 포트폴리오 운용 성과 저장
def save_valuation(session: Session, run_id: str, analysis_data: dict) -> None:
    summary = analysis_data["summary"]

    money_fields = [
        "initial_capital",
        "previous_total_value",
        "current_total_value",
        "cash",
        "daily_pnl",
        "total_unrealized_pnl"
    ]

    rate_fields = [
        "daily_return_pct",
        "cumulative_return_pct",
        "benchmark_return_pct",
        "excess_return_pp",
        "cash_weight_pct"
    ]

    values = {
        field: to_decimal(summary[field])
        for field in money_fields
    }

    values.update({
        field: to_decimal(summary[field], scale=8)
        for field in rate_fields
    })

    session.add(DailyValuation(run_id=run_id, **values))

# 6. 뉴스 데이터 저장
def save_news(session: Session, run_id: str, news_data: dict) -> None:
    rows = [
        NewsArticle(
            run_id=run_id,
            news_id=article["news_id"],
            title=article["title"],
            url=article["url"],
            published_at=to_datetime(article.get("published_at")),
            observed_at=to_datetime(article.get("observed_at")),
            provider=article["provider"],
            domain=article.get("domain"),
            score=article.get("score"),
            matched_targets=article["matched_targets"]
        )
        for article in news_data["articles"]
    ]

    session.add_all(rows)

# 7. LLM 보고서 및 뉴스 연결 정보 저장
def save_report(session: Session, run_id: str, generated_report: dict, markdown_report: str, created_at: datetime) -> None:
    session.add(
        Report(
            run_id=run_id,
            content_md=markdown_report,
            report_payload=generated_report["report"],
            validation_result=generated_report["validation"],
            generation_metadata=generated_report["metadata"],
            created_at=created_at
        )
    )

    # reports 레코드를 먼저 INSERT
    session.flush()

    referenced_news_ids = {
        news_id
        for insight in generated_report["report"]["news_insights"]
        for news_id in insight["source_news_ids"]
    }

    session.add_all([
        ReportNews(run_id=run_id, news_id=news_id)
        for news_id in sorted(referenced_news_ids)
    ])

def create_running_run(
    session: Session,
    run_id: str,
    mode: str,
    report_date: date | None,
    started_at: datetime
) -> None:
    """보고서 생성 작업의 시작 상태 기록"""
    session.add(
        ReportRun(
            run_id=run_id,
            portfolio_id=None,
            mode=mode,
            report_date=report_date,
            status="running",
            started_at=started_at,
            finished_at=None,
            error_type=None
        )
    )

    session.flush()

def mark_run_failed(
    session: Session,
    run_id: str,
    error_type: str
) -> bool:
    """진행 중인 실행을 실패 상태로 변경"""
    run = session.get(
        ReportRun,
        run_id,
        with_for_update=True,
        populate_existing=True
    )

    if run is None:
        raise ValueError("Report run not found.")

    if run.status != "running":
        return False

    run.status = "failed"

    run.error_type = error_type[:100]

    run.finished_at = datetime.now(timezone.utc)

    session.flush()

    return True



# 8. 전체 실행 결과 저장
def save_completed_run(
    session: Session,
    status: dict,
    portfolio: dict,
    market_data: dict,
    analysis_data: dict,
    news_data: dict,
    generated_report: dict,
    markdown_report: str,
    *,
    finalize_running: bool = False,
    retry_failed_persistence: bool = False
) -> bool:
    run_id = status["run_id"]

    if status["status"] != "validated_pending_review":
        raise ValueError("Run is not validated.")

    if generated_report["validation"]["passed"] is not True:
        raise ValueError("Report validation failed.")

    report_date = status["report_date"]

    for data in (market_data, analysis_data, news_data):
        if data["report_date"] != report_date:
            raise ValueError("Report date mismatch.")

    if status["mode"] not in {"sample", "live"}:
        raise ValueError("Invalid execution mode.")

    expected_simulated = status["mode"] == "sample"

    if market_data["is_simulated"] is not expected_simulated:
        raise ValueError("Market data type mismatch.")

    if news_data["is_simulated"] is not expected_simulated:
        raise ValueError("News data type mismatch.")

    if news_data["article_count"] != len(news_data["articles"]):
        raise ValueError("News article count mismatch.")

    if portfolio["is_simulated"] is not True:
        raise ValueError("Only simulated portfolios are supported.")

    started_at = to_datetime(status["started_at"])
    finished_at = to_datetime(status["finished_at"])

    if finished_at < started_at:
        raise ValueError("Invalid execution timestamps.")

    report_date_value = to_date(report_date)

    if finalize_running:
        # 이미 등록된 실행 이력 조회 및 잠금
        existing = session.get(
            ReportRun,
            run_id,
            with_for_update=True,
            populate_existing=True
        )

        if existing is None:
            raise ValueError("Running report not found.")

    else:
        # 기존 JSON 보고서의 독립적인 DB 저장
        stmt = insert(ReportRun).values(
            run_id=run_id,
            portfolio_id=None,
            mode=status["mode"],
            report_date=report_date_value,
            status=status["status"],
            started_at=started_at,
            finished_at=finished_at,
            error_type=status.get("error_type")
        )

        stmt = stmt.on_conflict_do_nothing(index_elements=[ReportRun.run_id]).returning(ReportRun.run_id)

        inserted_id = session.execute(stmt).scalar_one_or_none()

        existing = None

        if inserted_id is None:

            existing = session.get(
                ReportRun,
                run_id,
                with_for_update=True,
                populate_existing=True
            )

            if existing is None:
                raise ValueError("Conflicting run not found.")

    if existing is not None:
        # 이미 완료된 실행은 중복 저장하지 않음
        if existing.status == "validated_pending_review":
            if (
                existing.mode != status["mode"]
                or existing.report_date != report_date_value
                or existing.portfolio_id != portfolio["portfolio_id"]
                or session.get(Report, run_id) is None
            ):
                raise ValueError("Conflicting existing run.")

            return False

        # 실행 중인 작업의 최종 저장
        can_finalize = (finalize_running and existing.status == "running")

        # DB 저장 실패에 대한 명시적인 재시도
        can_retry = (
            retry_failed_persistence
            and existing.status == "failed"
            and (existing.error_type or "").startswith(
                "Persistence:"
            )
        )

        if not (can_finalize or can_retry):
            raise ValueError("Invalid run status transition.")

        # 기존 실행 정보와 최종 데이터 일치 여부 확인
        if (
            existing.mode != status["mode"]
            or existing.report_date not in (
                None, report_date_value
            )
            or existing.started_at != started_at
            or existing.portfolio_id not in (
                None, portfolio["portfolio_id"]
            )
        ):
            raise ValueError("Run metadata mismatch.")

        if session.get(Report, run_id) is not None:
            raise ValueError("Report already exists.")

        existing.report_date = report_date_value

        existing.status = "validated_pending_review"

        existing.finished_at = max(finished_at, datetime.now(timezone.utc))

        existing.error_type = None


    # 부모 테이블 저장
    save_portfolio(session, portfolio)

    save_stocks(session, portfolio["holdings"])

    run = session.get(ReportRun, run_id)
    run.portfolio_id = portfolio["portfolio_id"]

    session.flush()

    # 실행별 금융 데이터 저장
    save_holdings(session, run_id, portfolio)

    save_market_data(
        session,
        run_id,
        market_data
    )

    save_valuation(
        session,
        run_id,
        analysis_data
    )

    save_news(
        session,
        run_id,
        news_data
    )

    session.flush()

    # 최종 보고서 저장
    save_report(
        session,
        run_id,
        generated_report,
        markdown_report,
        finished_at
    )

    session.flush()

    return True