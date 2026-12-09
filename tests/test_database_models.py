
from sqlalchemy import Numeric, ForeignKeyConstraint

from app.database.base import Base
from app.database.models import (
    PortfolioHolding,
    DailyStockPrice,
    DailyValuation,
    ReportNews
)

def test_registered_tables():
    expected_tables = {
        "portfolios",
        "stocks",
        "report_runs",
        "portfolio_holdings",
        "daily_stock_prices",
        "daily_index_prices",
        "daily_valuations",
        "news_articles",
        "reports",
        "report_news"
    }

    assert set(Base.metadata.tables) == expected_tables

def test_holding_composite_primary_key():
    primary_keys = {
        column.name
        for column in PortfolioHolding.__table__.primary_key
    }

    assert primary_keys == {
        "run_id",
        "stock_code"
    }

def test_stock_price_composite_primary_key():
    primary_keys = {
        column.name
        for column in DailyStockPrice.__table__.primary_key
    }

    assert primary_keys == {
        "run_id",
        "stock_code"
    }

def test_financial_numeric_type():
    column_type = (DailyValuation.__table__.c.current_total_value.type)

    assert isinstance(column_type, Numeric)
    assert column_type.precision == 20
    assert column_type.scale == 2

def test_report_news_composite_foreign_key():
    constraints = [
        constraint
        for constraint in ReportNews.__table__.constraints
        if isinstance(constraint, ForeignKeyConstraint)
    ]

    article_constraint = next(
        constraint
        for constraint in constraints
        if constraint.name == "fk_report_news_article"
    )

    assert list(article_constraint.column_keys) == [
        "run_id",
        "news_id"
    ]

    assert [
           element.target_fullname
           for element in article_constraint.elements
    ] == [
           "news_articles.run_id",
           "news_articles.news_id"
    ]