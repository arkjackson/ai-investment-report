
import pytest

from app.portfolio.initializer import (
    PortfolioInitializationError,
    initialize_portfolio
)


@pytest.fixture
def config():

    return {
        "portfolio_id": "TEST001",
        "portfolio_name": "Test Portfolio",
        "currency": "KRW",
        "initial_capital": 100000000,
        "cash_weight_pct": 10,
        "benchmark": "KOSPI",
        "allocations": [
            {
                "stock_code": "005930",
                "stock_name": "삼성전자",
                "target_weight_pct": 60
            },
            {
                "stock_code": "000660",
                "stock_name": "SK하이닉스",
                "target_weight_pct": 30
            }
        ]
    }


@pytest.fixture
def market_data():

    return {
        "report_date": "2026-12-01",
        "data_source": "KIS Open API",
        "is_simulated": False,
        "price_type": "unadjusted",
        "stocks": [
            {
                "stock_code": "005930",
                "date": "2026-12-01",
                "close": 102000
            },
            {
                "stock_code": "000660",
                "date": "2026-12-01",
                "close": 515000
            }
        ]
    }


def test_initialize_portfolio(config, market_data):

    result = initialize_portfolio(
        config,
        market_data
    )

    assert result["initial_capital"] == 100000000

    assert result["holdings"][0]["quantity"] == 588
    assert result["holdings"][1]["quantity"] == 58

    assert result["cash"] == 10154000


def test_initial_capital_consistency(
    config,
    market_data
):

    result = initialize_portfolio(
        config,
        market_data
    )

    invested = sum(
        holding["invested_amount"]
        for holding in result["holdings"]
    )

    assert invested + result["cash"] == (
        result["initial_capital"]
    )


def test_minimum_cash_weight(
    config,
    market_data
):

    result = initialize_portfolio(
        config,
        market_data
    )

    assert result["cash_weight_pct"] >= 10


def test_invalid_total_weight(config, market_data):

    config["allocations"][0][
        "target_weight_pct"
    ] = 70

    with pytest.raises(
        PortfolioInitializationError
    ):
        initialize_portfolio(config, market_data)


def test_missing_market_price(config, market_data):

    market_data["stocks"].pop()

    with pytest.raises(
        PortfolioInitializationError
    ):
        initialize_portfolio(config, market_data)


@pytest.mark.parametrize(
    "price",
    [0, -100, float("nan"), float("inf")]
)
def test_invalid_price(
    config,
    market_data,
    price
):

    market_data["stocks"][0]["close"] = price

    with pytest.raises(
        PortfolioInitializationError
    ):
        initialize_portfolio(config, market_data)


def test_duplicate_stock_codes(
    config,
    market_data
):

    config["allocations"].append(
        config["allocations"][0].copy()
    )

    with pytest.raises(
        PortfolioInitializationError
    ):
        initialize_portfolio(config, market_data)


def test_trading_date_mismatch(
    config,
    market_data
):

    market_data["stocks"][0]["date"] = (
        "2026-11-30"
    )

    with pytest.raises(
        PortfolioInitializationError
    ):
        initialize_portfolio(config, market_data)


def test_reject_simulated_market_data(
    config,
    market_data
):

    market_data["is_simulated"] = True

    with pytest.raises(
        PortfolioInitializationError
    ):
        initialize_portfolio(config, market_data)


def test_insufficient_allocation(
    config,
    market_data
):

    market_data["stocks"][0]["close"] = 100000000

    with pytest.raises(
        PortfolioInitializationError
    ):
        initialize_portfolio(config, market_data)
