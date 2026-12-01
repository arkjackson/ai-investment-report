def calculate_return(previous_value: float, current_value: float) -> float:
    """수익률 계산"""
    if previous_value <= 0:
        raise ValueError("Previous value must be positive.")

    return (current_value - previous_value) / previous_value * 100

def analyze_portfolio(portfolio: dict, market_data: dict) -> dict:
    """포트폴리오 운용 성과 분석"""
    cash = portfolio["cash"]
    initial_capital = portfolio["initial_capital"]

    # 종목 코드 기반 시세 조회
    stock_prices = {stock["stock_code"]: stock for stock in market_data["stocks"]}

    previous_total_value = cash
    current_total_value = cash
    total_cost = 0

    holdings_analysis = []

    # 1. 종목별 평가금액 및 손익 계산
    for holding in portfolio["holdings"]:
        stock_code = holding["stock_code"]
        quantity = holding["quantity"]
        average_price = holding["average_price"]

        if stock_code not in stock_prices:
            raise ValueError(f"Missing market data: {stock_code}")

        price = stock_prices[stock_code]

        previous_close = price["previous_close"]
        close = price["close"]

        cost = quantity * average_price
        previous_value = quantity * previous_close
        current_value = quantity * close

        daily_pnl = current_value - previous_value
        total_pnl = current_value - cost

        previous_total_value += previous_value
        current_total_value += current_value
        total_cost += cost

        holdings_analysis.append({
            "stock_code": stock_code,
            "stock_name": holding["stock_name"],
            "quantity": quantity,
            "average_price": average_price,
            "previous_close": previous_close,
            "close": close,
            "previous_value": previous_value,
            "market_value": current_value,
            "daily_pnl": daily_pnl,
            "total_pnl": total_pnl,
            "daily_return_pct": calculate_return(
                previous_close, close
            ),
            "total_return_pct": calculate_return(
                average_price, close
            )
        })

    # 2. 포트폴리오 전체 수익률 계산
    daily_pnl = current_total_value - previous_total_value

    daily_return = calculate_return(previous_total_value, current_total_value)

    cumulative_return = calculate_return(initial_capital, current_total_value)

    # 3. 종목별 투자 비중 및 수익률 기여도 계산
    for holding in holdings_analysis:
        holding["weight_pct"] = holding["market_value"] / current_total_value * 100

        holding["contribution_pp"] = holding["daily_pnl"] / previous_total_value * 100

    # 4. 벤치마크 수익률 계산
    benchmark_name = portfolio["benchmark"]
    benchmark = market_data["indices"][benchmark_name]

    benchmark_return = calculate_return(benchmark["previous_close"], benchmark["close"])

    excess_return = daily_return - benchmark_return

    # 5. 시장 지수 수익률 계산
    indices_analysis = {
        name: {
            "previous_close": index["previous_close"],
            "close": index["close"],
            "daily_return_pct": calculate_return(index["previous_close"], index["close"])
        }
        for name, index in market_data["indices"].items()
    }

    # 6. 분석 결과 반환
    return {
        "report_date": market_data["report_date"],
        "portfolio_id": portfolio["portfolio_id"],
        "portfolio_name": portfolio["portfolio_name"],
        "currency": portfolio["currency"],
        "summary": {
            "initial_capital": initial_capital,
            "cash": cash,
            "cash_weight_pct": cash / current_total_value * 100,
            "previous_total_value": previous_total_value,
            "current_total_value": current_total_value,
            "total_cost": total_cost,
            "total_unrealized_pnl": (
                    current_total_value - cash - total_cost
            ),
            "daily_pnl": daily_pnl,
            "daily_return_pct": daily_return,
            "cumulative_return_pct": cumulative_return,
            "benchmark": benchmark_name,
            "benchmark_return_pct": benchmark_return,
            "excess_return_pp": excess_return
        },
        "market": indices_analysis,
        "holdings": holdings_analysis
    }