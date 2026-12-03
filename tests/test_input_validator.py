
import pytest

from app.pipeline.input_validator import (
    InputValidationError,
    validate_inputs
)


@pytest.fixture
def portfolio():

    return {
        "initial_capital": 100000000,
        "initialization_date": "2026-12-01",
        "cash": 10000000,
        "benchmark": "KOSPI",
        "is_simulated": True,
        "price_source": "KIS Open API",
        "holdings": [
            {
                "stock_code": "005930",
                "quantity": 900,
                "average_price": 100000
            }
        ]
    }


@pytest.fixture
def market_data():

    return {
        "report_date": "2026-12-02",
        "previous_trading_date": "2026-12-01",
        "data_source": "KIS Open API",
        "is_simulated": False,
        "price_type": "unadjusted",
        "indices": {
            "KOSPI": {
                "date": "2026-12-02",
                "previous_date": "2026-12-01",
                "close": 4032,
                "previous_close": 4000
            }
        },
        "stocks": [
            {
                "stock_code": "005930",
                "date": "2026-12-02",
                "previous_date": "2026-12-01",
                "close": 102000,
                "previous_close": 100000
            }
        ]
    }


def test_valid_live_data(portfolio, market_data):

    validate_inputs(
        portfolio,
        market_data,
        "live"
    )


def test_valid_sample_data(portfolio, market_data):

    market_data["is_simulated"] = True

    validate_inputs(
        portfolio,
        market_data,
        "sample"
    )


def test_invalid_mode(portfolio, market_data):

    with pytest.raises(InputValidationError):
        validate_inputs(
            portfolio,
            market_data,
            "unknown"
        )


def test_simulated_data_in_live_mode(
    portfolio,
    market_data
):

    market_data["is_simulated"] = True

    with pytest.raises(InputValidationError):
        validate_inputs(
            portfolio,
            market_data,
            "live"
        )


def test_report_on_initialization_date(
    portfolio,
    market_data
):

    market_data["report_date"] = "2026-12-01"

    with pytest.raises(InputValidationError):
        validate_inputs(
            portfolio,
            market_data,
            "live"
        )


def test_missing_stock(portfolio, market_data):

    market_data["stocks"] = []

    with pytest.raises(InputValidationError):
        validate_inputs(
            portfolio,
            market_data,
            "live"
        )


def test_duplicate_stock(portfolio, market_data):

    market_data["stocks"].append(
        market_data["stocks"][0].copy()
    )

    with pytest.raises(InputValidationError):
        validate_inputs(
            portfolio,
            market_data,
            "live"
        )


def test_missing_benchmark(portfolio, market_data):

    market_data["indices"] = {}

    with pytest.raises(InputValidationError):
        validate_inputs(
            portfolio,
            market_data,
            "live"
        )


@pytest.mark.parametrize(
    "invalid_price",
    [0, -100, float("nan"), float("inf")]
)
def test_invalid_price(
    portfolio,
    market_data,
    invalid_price
):

    market_data["stocks"][0]["close"] = invalid_price

    with pytest.raises(InputValidationError):
        validate_inputs(
            portfolio,
            market_data,
            "live"
        )


def test_trading_date_mismatch(
    portfolio,
    market_data
):

    market_data["stocks"][0]["date"] = "2026-12-01"

    with pytest.raises(InputValidationError):
        validate_inputs(
            portfolio,
            market_data,
            "live"
        )


def test_invalid_quantity(portfolio, market_data):

    portfolio["holdings"][0]["quantity"] = -10

    with pytest.raises(InputValidationError):
        validate_inputs(
            portfolio,
            market_data,
            "live"
        )


def test_negative_cash(portfolio, market_data):

    portfolio["cash"] = -10000

    with pytest.raises(InputValidationError):
        validate_inputs(
            portfolio,
            market_data,
            "live"
        )


def test_price_source_mismatch(portfolio, market_data):

    market_data["data_source"] = "Unknown Source"

    with pytest.raises(InputValidationError):
        validate_inputs(
            portfolio,
            market_data,
            "live"
        )
