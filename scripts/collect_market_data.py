import argparse
import json
from pathlib import Path
from datetime import date, datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from app.collectors.kis.auth import KISAuth
from app.collectors.kis.client import KISClient
from app.collectors.kis.market import KISMarketCollector

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "outputs"

def main():
    load_dotenv(BASE_DIR / ".env")

    parser = argparse.ArgumentParser(
        description="Collect KIS daily market data."
    )

    parser.add_argument(
        "--date",
        type=date.fromisoformat,
        required=True,
        help="Completed trading date (YYYY-MM-DD)"
    )

    args = parser.parse_args()

    end_date = args.date

    today = datetime.now(ZoneInfo("Asia/Seoul")).date()

    # 초기 버전에서는 당일 미확정 일봉 사용 방지
    if end_date >= today:
        raise ValueError(
            "Use a completed historical trading date."
        )

    # 1. 포트폴리오 데이터 로딩
    with (DATA_DIR / "portfolio.json").open(encoding="utf-8") as file:
        portfolio = json.load(file)

    stock_codes = [holding["stock_code"] for holding in portfolio["holdings"]]

    # 2. API Client 초기화
    auth = KISAuth()
    client = KISClient(auth)

    collector = KISMarketCollector(client)

    # 3. 실제 시장 데이터 수집
    try:
        market_data = collector.collect(stock_codes=stock_codes, end_date=end_date)
    finally:
        client.close()

    # 요청 기준일과 실제 거래일이 다른 경우 알림
    if market_data["report_date"] != end_date.isoformat():
        print(
            "[WARNING] Requested date differs "
            "from the latest trading date."
        )

    # 4. 데이터 저장
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    report_date = market_data["report_date"]

    output_path = OUTPUT_DIR / f"market_data_{report_date}.json"

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(market_data, file, ensure_ascii=False, indent=4)

    print("\nMarket data collection completed.")
    print(f"Report date: {report_date}")
    print(f"Saved to: {output_path}")

if __name__ == "__main__":
    main()