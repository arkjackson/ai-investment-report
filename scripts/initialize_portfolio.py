import argparse
import json
from datetime import date
from pathlib import Path

from app.portfolio.initializer import initialize_portfolio

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "outputs"

def main():
    parser = argparse.ArgumentParser(description="Initialize simulated portfolio.")

    parser.add_argument(
        "--date",
        type=date.fromisoformat,
        required=True,
        help="Portfolio initialization date"
    )

    args = parser.parse_args()

    initialization_date = args.date.isoformat()

    config_path = DATA_DIR / "portfolio_config.json"

    market_path = (OUTPUT_DIR / f"market_data_{initialization_date}.json")

    output_path = OUTPUT_DIR / "portfolio_live.json"

    # 기존 포트폴리오의 실수로 인한 초기화 방지
    if output_path.exists():
        raise FileExistsError(
            "Portfolio already exists. "
            "Initialization is not allowed."
        )

    # 1. 포트폴리오 설정 로딩
    with config_path.open("r", encoding="utf-8") as file:
        config = json.load(file)

    # 2. 실제 시장 데이터 로딩
    with market_path.open("r", encoding="utf-8") as file:
        market_data = json.load(file)

    if market_data["report_date"] != initialization_date:
        raise ValueError("Initialization date mismatch.")

    # 3. 포트폴리오 초기화
    portfolio = initialize_portfolio(config, market_data)

    # 4. 초기화 결과 저장
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with output_path.open("x", encoding="utf-8") as file:
        json.dump(portfolio, file, ensure_ascii=False, indent=4)

    # 5. 결과 출력
    print("Portfolio initialization completed.")

    print(
        f"Initialization date: "
        f"{portfolio['initialization_date']}"
    )

    print(
        f"Initial capital: "
        f"{portfolio['initial_capital']:,.0f} KRW"
    )

    print(
        f"Remaining cash: "
        f"{portfolio['cash']:,.0f} KRW"
    )

    print("\n--- Holdings ---")

    for holding in portfolio["holdings"]:
        print(
            f"{holding['stock_name']} | "
            f"Quantity: {holding['quantity']} | "
            f"Average price: "
            f"{holding['average_price']:,.0f} | "
            f"Invested: "
            f"{holding['invested_amount']:,.0f}"
        )

    print(f"\nSaved to: {output_path}")

if __name__ == "__main__":
    main()