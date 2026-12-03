import json
from pathlib import Path
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.collectors.kis.auth import KISAuth
from app.collectors.kis.client import KISClient
from app.collectors.kis.market import KISMarketCollector

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "outputs"

def load_json(file_path: Path) -> dict:
    """JSON 파일 로딩"""

    with file_path.open("r", encoding="utf-8") as file:
        return json.load(file)


def load_sample_data() -> tuple[dict, dict]:
    """테스트용 포트폴리오/시장 데이터 로딩"""
    portfolio = load_json(DATA_DIR / "portfolio.json")

    market_data = load_json(DATA_DIR / "market_data.json")

    portfolio["is_simulated"] = True

    market_data["is_simulated"] = True
    market_data["data_source"] = "Sample Data"

    return portfolio, market_data


def load_live_data(report_date: date) -> tuple[dict, dict]:
    """실제 시장 데이터 기반 모의 운용 데이터 로딩"""

    today = datetime.now(ZoneInfo("Asia/Seoul")).date()

    if report_date >= today:
        raise ValueError("Use a completed historical trading date.")

    portfolio_path = OUTPUT_DIR / "portfolio_live.json"

    if not portfolio_path.exists():
        raise FileNotFoundError("Portfolio must be initialized first.")

    portfolio = load_json(portfolio_path)

    initialization_date = date.fromisoformat(portfolio["initialization_date"])

    if report_date <= initialization_date:
        raise ValueError("Report date must be after initialization date.")

    stock_codes = [holding["stock_code"] for holding in portfolio["holdings"]]

    auth = KISAuth()
    client = KISClient(auth)

    try:
        collector = KISMarketCollector(client)

        market_data = collector.collect(
            stock_codes=stock_codes,
            end_date=report_date
        )

    finally:
        client.close()

    if market_data["report_date"] != report_date.isoformat():
        raise ValueError("Requested date is not a confirmed trading date.")

    return portfolio, market_data