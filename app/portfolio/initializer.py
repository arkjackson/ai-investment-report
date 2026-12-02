from decimal import Decimal, ROUND_DOWN

class PortfolioInitializationError(ValueError):
    """포트폴리오 초기화 과정에서 발생한 오류."""

def to_decimal(value) -> Decimal:
    """입력값을 Decimal로 변환"""

    result = Decimal(str(value))

    if not result.is_finite():
        raise PortfolioInitializationError("Non-finite numeric value.")

    return result


def initialize_portfolio(config: dict, market_data: dict) -> dict:
    """실제 시장 종가 기준으로 포트폴리오 초기화"""

    initial_capital = to_decimal(config["initial_capital"])

    cash_weight = to_decimal(config["cash_weight_pct"])

    allocations = config["allocations"]

    if initial_capital <= 0:
        raise PortfolioInitializationError("Initial capital must be positive.")

    if not allocations:
        raise PortfolioInitializationError("Allocations are required.")

    if not 0 <= cash_weight <= 100:
        raise PortfolioInitializationError("Invalid cash weight.")

    if market_data.get("is_simulated") is not False:
        raise PortfolioInitializationError("Real market data is required.")

    if market_data.get("price_type") != "unadjusted":
        raise PortfolioInitializationError("Unadjusted prices are required.")

    report_date = market_data["report_date"]

    # 1. 종목 코드 중복 검증
    stock_codes = [allocation["stock_code"] for allocation in allocations]

    if len(stock_codes) != len(set(stock_codes)):
        raise PortfolioInitializationError("Duplicate allocation stock codes.")

    # 2. 목표 투자 비중 검증
    weights = [to_decimal(allocation["target_weight_pct"]) for allocation in allocations]

    if any(weight <= 0 for weight in weights):
        raise PortfolioInitializationError("Stock weights must be positive.")

    if sum(weights) + cash_weight != Decimal("100"):
        raise PortfolioInitializationError("Total target weight must equal 100%.")

    # 3. 시장 가격 조회용 딕셔너리 생성
    market_stocks = market_data["stocks"]

    stock_prices = {stock["stock_code"]: stock for stock in market_stocks}

    if len(stock_prices) != len(market_stocks):
        raise PortfolioInitializationError("Duplicate market stock codes.")

    holdings = []
    total_invested = Decimal("0")

    # 4. 종목별 매입 수량 계산
    for allocation in allocations:
        stock_code = allocation["stock_code"]

        if stock_code not in stock_prices:
            raise PortfolioInitializationError(f"Missing market price: {stock_code}")

        stock = stock_prices[stock_code]

        if stock["date"] != report_date:
            raise PortfolioInitializationError(f"Trading data mismatch: {stock_code}")

        close = to_decimal(stock["close"])

        if close <= 0:
            raise PortfolioInitializationError(f"Invalid close price: {stock_code}")

        target_weight = to_decimal(allocation["target_weight_pct"])

        target_amount = to_decimal(initial_capital * target_weight / 100)

        quantity = int((target_amount / close).to_integral_value(rounding=ROUND_DOWN))

        if quantity <= 0:
            raise PortfolioInitializationError(f"Insufficient allocation: {stock_code}")

        invested_amount = quantity * close

        total_invested += invested_amount

        holdings.append({
            "stock_code": stock_code,
            "stock_name": allocation["stock_name"],
            "quantity": quantity,
            "average_price": float(close),
            "target_weight_pct": float(target_weight),
            "invested_amount": float(invested_amount),
            "initial_weight_pct": float(
                invested_amount / initial_capital * 100
            )
        })

    # 5. 잔여 현금 계산
    cash = initial_capital - total_invested

    minimum_cash = (initial_capital * cash_weight / 100)

    if cash < minimum_cash:
        raise PortfolioInitializationError("Cash allocation requirement violated.")

    # 6. 초기 자산 평가금액 검증
    if total_invested + cash != initial_capital:
        raise PortfolioInitializationError("Initial capital mismatch.")

    # 7. 초기화 결과 반환
    return {
        "portfolio_id": config["portfolio_id"],
        "portfolio_name": config["portfolio_name"],
        "currency": config["currency"],
        "initial_capital": float(initial_capital),
        "initialization_date": report_date,
        "is_simulated": True,
        "price_source": market_data["data_source"],
        "cash": float(cash),
        "cash_weight_pct": float(
            cash / initial_capital * 100
        ),
        "benchmark": config["benchmark"],
        "holdings": holdings
    }