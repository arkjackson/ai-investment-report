
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


# 1. 포트폴리오 기본 정보
class Portfolio(Base):

    __tablename__ = "portfolios"

    portfolio_id: Mapped[str] = mapped_column(
        String(32), primary_key=True
    )

    portfolio_name: Mapped[str] = mapped_column(
        String(100)
    )

    currency: Mapped[str] = mapped_column(
        String(3)
    )

    initial_capital: Mapped[Decimal] = mapped_column(
        Numeric(20, 2)
    )

    initialization_date: Mapped[date | None] = mapped_column(
        Date
    )

    benchmark: Mapped[str] = mapped_column(
        String(20)
    )

    is_simulated: Mapped[bool] = mapped_column(
        Boolean
    )

    __table_args__ = (
        CheckConstraint(
            "initial_capital > 0",
            name="ck_portfolios_initial_capital"
        ),
    )


# 2. 종목 마스터
class Stock(Base):

    __tablename__ = "stocks"

    stock_code: Mapped[str] = mapped_column(
        String(6), primary_key=True
    )

    stock_name: Mapped[str] = mapped_column(
        String(100)
    )


# 3. 보고서 실행 이력
class ReportRun(Base):

    __tablename__ = "report_runs"

    run_id: Mapped[str] = mapped_column(
        String(32), primary_key=True
    )

    portfolio_id: Mapped[str | None] = mapped_column(
        ForeignKey(
            "portfolios.portfolio_id",
            name="fk_report_runs_portfolio"
        ),
        nullable=True
    )

    mode: Mapped[str] = mapped_column(
        String(10), nullable=False
    )

    report_date: Mapped[date | None] = mapped_column(
        Date, nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(32), nullable=False
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    error_type: Mapped[str | None] = mapped_column(
        String(100)
    )

    __table_args__ = (
        CheckConstraint(
            "mode IN ('sample', 'live')",
            name="ck_report_runs_mode"
        ),
        CheckConstraint(
            "status IN ("
            "'running', "
            "'validated_pending_review', "
            "'failed')",
            name="ck_report_runs_status"
        ),
        Index(
            "ix_report_runs_mode_report_date",
            "mode",
            "report_date"
        ),
        Index(
            "ix_report_runs_portfolio_id",
            "portfolio_id"
        )
    )


# 4. 실행 시점 포트폴리오 보유 종목
class PortfolioHolding(Base):

    __tablename__ = "portfolio_holdings"

    run_id: Mapped[str] = mapped_column(
        ForeignKey("report_runs.run_id"),
        primary_key=True
    )

    stock_code: Mapped[str] = mapped_column(
        ForeignKey("stocks.stock_code"),
        primary_key=True
    )

    stock_name: Mapped[str] = mapped_column(
        String(100)
    )

    quantity: Mapped[int] = mapped_column(
        BigInteger
    )

    average_price: Mapped[Decimal] = mapped_column(
        Numeric(20, 2)
    )

    __table_args__ = (
        CheckConstraint(
            "quantity > 0",
            name="ck_holdings_quantity"
        ),
        CheckConstraint(
            "average_price > 0",
            name="ck_holdings_average_price"
        )
    )


# 5. 국내 주식 일봉 시세
class DailyStockPrice(Base):

    __tablename__ = "daily_stock_prices"

    run_id: Mapped[str] = mapped_column(
        ForeignKey("report_runs.run_id"),
        primary_key=True
    )

    stock_code: Mapped[str] = mapped_column(
        ForeignKey("stocks.stock_code"),
        primary_key=True
    )

    trade_date: Mapped[date] = mapped_column(
        Date
    )

    previous_trade_date: Mapped[date | None] = mapped_column(
        Date
    )

    close_price: Mapped[Decimal] = mapped_column(
        Numeric(20, 2)
    )

    previous_close: Mapped[Decimal] = mapped_column(
        Numeric(20, 2)
    )

    data_source: Mapped[str] = mapped_column(
        String(50)
    )

    __table_args__ = (
        CheckConstraint(
            "close_price > 0 AND previous_close > 0",
            name="ck_stock_prices_positive"
        ),
        CheckConstraint(
            "previous_trade_date IS NULL OR "
            "previous_trade_date < trade_date",
            name="ck_stock_prices_trade_dates"
        ),
        Index(
            "ix_daily_stock_prices_code_date",
            "stock_code",
            "trade_date"
        )
    )


# 6. 시장 지수 일봉 시세
class DailyIndexPrice(Base):

    __tablename__ = "daily_index_prices"

    run_id: Mapped[str] = mapped_column(
        ForeignKey("report_runs.run_id"),
        primary_key=True
    )

    index_code: Mapped[str] = mapped_column(
        String(20),
        primary_key=True
    )

    trade_date: Mapped[date] = mapped_column(
        Date
    )

    previous_trade_date: Mapped[date | None] = mapped_column(
        Date
    )

    close_price: Mapped[Decimal] = mapped_column(
        Numeric(20, 2)
    )

    previous_close: Mapped[Decimal] = mapped_column(
        Numeric(20, 2)
    )

    data_source: Mapped[str] = mapped_column(
        String(50)
    )

    __table_args__ = (
        CheckConstraint(
            "close_price > 0 AND previous_close > 0",
            name="ck_index_prices_positive"
        ),
        CheckConstraint(
            "previous_trade_date IS NULL OR "
            "previous_trade_date < trade_date",
            name="ck_index_prices_trade_dates"
        ),
        Index(
            "ix_daily_index_prices_code_date",
            "index_code",
            "trade_date"
        )
    )


# 7. 포트폴리오 운용 성과
class DailyValuation(Base):

    __tablename__ = "daily_valuations"

    run_id: Mapped[str] = mapped_column(
        ForeignKey("report_runs.run_id"),
        primary_key=True
    )

    initial_capital: Mapped[Decimal] = mapped_column(
        Numeric(20, 2)
    )

    previous_total_value: Mapped[Decimal] = mapped_column(
        Numeric(20, 2)
    )

    current_total_value: Mapped[Decimal] = mapped_column(
        Numeric(20, 2)
    )

    cash: Mapped[Decimal] = mapped_column(
        Numeric(20, 2)
    )

    daily_pnl: Mapped[Decimal] = mapped_column(
        Numeric(20, 2)
    )

    total_unrealized_pnl: Mapped[Decimal] = mapped_column(
        Numeric(20, 2)
    )

    daily_return_pct: Mapped[Decimal] = mapped_column(
        Numeric(18, 8)
    )

    cumulative_return_pct: Mapped[Decimal] = mapped_column(
        Numeric(18, 8)
    )

    benchmark_return_pct: Mapped[Decimal] = mapped_column(
        Numeric(18, 8)
    )

    excess_return_pp: Mapped[Decimal] = mapped_column(
        Numeric(18, 8)
    )

    cash_weight_pct: Mapped[Decimal] = mapped_column(
        Numeric(18, 8)
    )

    __table_args__ = (
        CheckConstraint(
            "initial_capital > 0 AND "
            "previous_total_value > 0 AND "
            "current_total_value > 0",
            name="ck_valuations_positive_values"
        ),
        CheckConstraint(
            "cash >= 0 AND cash <= current_total_value",
            name="ck_valuations_cash"
        ),
        CheckConstraint(
            "cash_weight_pct BETWEEN 0 AND 100",
            name="ck_valuations_cash_weight"
        )
    )


# 8. 실행별 뉴스 데이터
class NewsArticle(Base):

    __tablename__ = "news_articles"

    run_id: Mapped[str] = mapped_column(
        ForeignKey("report_runs.run_id"),
        primary_key=True
    )

    news_id: Mapped[str] = mapped_column(
        String(64),
        primary_key=True
    )

    title: Mapped[str] = mapped_column(
        Text
    )

    url: Mapped[str] = mapped_column(
        Text
    )

    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    observed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    provider: Mapped[str] = mapped_column(
        String(50)
    )

    domain: Mapped[str | None] = mapped_column(
        String(255)
    )

    score: Mapped[float | None] = mapped_column(
        Float
    )

    matched_targets: Mapped[list[str]] = mapped_column(
        JSONB
    )

    __table_args__ = (
        Index(
            "ix_news_articles_published_at",
            "published_at"
        ),
    )


# 9. LLM 운용보고서
class Report(Base):

    __tablename__ = "reports"

    run_id: Mapped[str] = mapped_column(
        ForeignKey("report_runs.run_id"),
        primary_key=True
    )

    content_md: Mapped[str] = mapped_column(
        Text
    )

    report_payload: Mapped[dict] = mapped_column(
        JSONB
    )

    validation_result: Mapped[dict] = mapped_column(
        JSONB
    )

    generation_metadata: Mapped[dict] = mapped_column(
        JSONB
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )


# 10. 보고서에서 인용한 뉴스
class ReportNews(Base):

    __tablename__ = "report_news"

    run_id: Mapped[str] = mapped_column(
        ForeignKey("reports.run_id"),
        primary_key=True
    )

    news_id: Mapped[str] = mapped_column(
        String(64),
        primary_key=True
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "news_id"],
            ["news_articles.run_id", "news_articles.news_id"],
            name="fk_report_news_article"
        ),
    )