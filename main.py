import json
from pathlib import Path

from app.analytics.portfolio import analyze_portfolio

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

def load_json(file_path: Path) -> dict:
    """JSON 파일을 불러온다."""
    with file_path.open("r", encoding="utf-8") as file:
        return json.load(file)

def main():
    portfolio = load_json(DATA_DIR / "portfolio.json")
    market_data = load_json(DATA_DIR / "market_data.json")

    result = analyze_portfolio(portfolio, market_data)

    print((json.dumps(result, ensure_ascii=False, indent=4)))

    import math

    summary = result["summary"]
    holdings = result["holdings"]

    # 총 평가금액 검증
    assert math.isclose(
        sum(h["market_value"] for h in holdings) + summary["cash"],
        summary["current_total_value"]
    )

    # 일일 손익 검증
    assert math.isclose(
        sum(h["daily_pnl"] for h in holdings),
        summary["daily_pnl"]
    )

    # 수익률 기여도 검증
    assert math.isclose(
        sum(h["contribution_pp"] for h in holdings),
        summary["daily_return_pct"],
        abs_tol=1e-9
    )

    # 투자 비중 합계 검증
    assert math.isclose(
        sum(h["weight_pct"] for h in holdings)
        + summary["cash_weight_pct"],
        100.0
    )

    print("All validation checks passed.")

if __name__ == "__main__":
    main()