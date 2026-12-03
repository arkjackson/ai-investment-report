import math
from datetime import date


class InputValidationError(ValueError):
    """보고서 입력 데이터 검증 오류."""

def validate_positive_number(value, field: str) -> None:
    """유효한 양수 검증."""

    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value <= 0
    ):
        raise InputValidationError(f"Invalid numeric value: {field}")


def validate_inputs(portfolio: dict, market_data: dict, mode: str) -> None:
    """포트폴리오 및 시장 데이터 검증."""

    if mode not in {"sample", "live"}:
        raise InputValidationError(f"Invalid mode: {mode}")

    # 1. 포트폴리오 및 시장 데이터 유형 검증
    if portfolio.get("is_simulated") is not True:
        raise InputValidationError("Only simulated portfolios are supported.")

    expected_simulated = mode == "sample"

    if market_data.get("is_simulated") is not expected_simulated:
        raise InputValidationError("Market data type mismatch.")

    validate_positive_number(portfolio["initial_capital"], "initial_capital")

    cash = portfolio["cash"]

    if (
        isinstance(cash, bool)
        or not isinstance(cash, (int, float))
        or not math.isfinite(cash)
        or cash < 0
    ):
        raise InputValidationError("Invalid cash balance.")

    # 2. 거래일 검증
    report_date = date.fromisoformat(market_data["report_date"])

    if mode == "live":
        initialization_date = date.fromisoformat(portfolio["initialization_date"])

        previous_date = date.fromisoformat(market_data["previous_trading_date"])

        if not initialization_date <= previous_date < report_date:
            raise InputValidationError("Invalid portfolio valuation period.")

        if market_data.get("price_type") != "unadjusted":
            raise InputValidationError("Unadjusted market prices are required.")

        if market_data.get("data_source") != portfolio.get("price_source"):
            raise InputValidationError("Market data source mismatch.")

    # 3. 보유 종목 및 시장 종목 검증
    holdings = portfolio["holdings"]
    stocks = market_data["stocks"]

    if not holdings:
        raise InputValidationError("Empty portfolio.")

    holding_codes = [h["stock_code"] for h in holdings]

    market_codes = [s["stock_code"] for s in stocks]

    if len(holding_codes) != len(set(holding_codes)):
        raise InputValidationError("Duplicate holding codes.")

    if len(market_codes) != len(set(market_codes)):
        raise InputValidationError("Duplicate market stock codes.")

    missing_codes = (
            set(holding_codes) - set(market_codes)
    )

    if missing_codes:
        raise InputValidationError(f"Missing market prices: {sorted(missing_codes)}")

    # 4. 보유 수량 및 매입 단가 검증
    for holding in holdings:
        code = holding["stock_code"]
        quantity = holding["quantity"]

        if type(quantity) is not int or quantity <= 0:
            raise InputValidationError(f"Invalid holding quantity: {code}")

        validate_positive_number(holding["average_price"],f"{code}.average_price")

    # 5. 벤치마크 검증
    indices = market_data["indices"]

    if portfolio["benchmark"] not in indices:
        raise InputValidationError("Missing benchmark data.")

    # 6. 종가 및 거래일 검증
    all_prices = [
        *stocks,
        *indices.values()
    ]

    for prices in all_prices:
        validate_positive_number(prices["close"],"close")

        validate_positive_number(prices["previous_close"],"previous_close")

        if mode == "live":

            if prices["date"] != report_date.isoformat():
                raise InputValidationError("Trading date mismatch.")

            if prices["previous_date"] != previous_date.isoformat():
                raise InputValidationError("Previous trading date mismatch.")
