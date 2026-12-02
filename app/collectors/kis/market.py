import math
from datetime import date, timedelta

from app.collectors.kis.client import KISClient

STOCK_DAILY_PATH = (
    "/uapi/domestic-stock/v1/quotations/"
    "inquire-daily-itemchartprice"
)

INDEX_DAILY_PATH = (
    "/uapi/domestic-stock/v1/quotations/"
    "inquire-daily-indexchartprice"
)

STOCK_DAILY_TR_ID = "FHKST03010100"
INDEX_DAILY_TR_ID = "FHKUP03500100"

INDEX_CODES = {
    "KOSPI": "0001",
    "KOSDAQ": "1001"
}

class MarketDataError(RuntimeError):
    """시장 데이터 누락 및 정합성 오류."""

def parse_daily_prices(rows: list[dict], price_field: str, target: str, end_date: date) -> dict:
    """API 응답을 거래일별 종가로 변환"""

    prices = {}

    for row in rows:
        raw_date = row.get("stck_bsop_date")

        if not raw_date:
            continue

        try:
            if len(raw_date) != 8 or not raw_date.isdigit():
                raise ValueError("Invalid date format.")

            trade_date = date(int(raw_date[:4]), int(raw_date[4:6]), int(raw_date[6:8]))

            close = float(row[price_field])

        except (ValueError, TypeError, KeyError) as error:
            raise MarketDataError(f"Invalid daily price data: {target}") from error

        if trade_date > end_date:
            raise MarketDataError(f"Unexpected future trading date: {target}")

        if not math.isfinite(close) or close <= 0:
            raise MarketDataError(f"Invalid close price: {target}, {close}")

        if trade_date in prices:
            if prices[trade_date] != close:
                raise MarketDataError(
                    f"Conflicting duplicate price: "
                    f"{target}, {trade_date}"
                )

        prices[trade_date] = close

    if len(prices) < 2:
        raise MarketDataError(f"Insufficient daily price data: {target}")

    trading_dates = sorted(prices.keys(), reverse=True)

    latest_date = trading_dates[0]
    previous_date = trading_dates[1]

    return {
        "date": latest_date.isoformat(),
        "previous_date": previous_date.isoformat(),
        "close": prices[latest_date],
        "previous_close": prices[previous_date]
    }

class KISMarketCollector:
    """국내 주식 및 지수 일봉 데이터 수집"""

    def __init__(self, client: KISClient):
        self.client = client

    def get_stock_daily_prices(self, stock_code: str, start_date: date, end_date: date) -> dict:
        """국내 주식의 최근 두 거래일 종가 조회"""
        params = {
            "FID_COND_MRKT_DIV_CODE": "UN",
            "FID_INPUT_ISCD": stock_code,
            "FID_INPUT_DATE_1": start_date.strftime("%Y%m%d"),
            "FID_INPUT_DATE_2": end_date.strftime("%Y%m%d"),
            "FID_PERIOD_DIV_CODE": "D",
            "FID_ORG_ADJ_PRC": "1"
        }

        data = self.client.get(path=STOCK_DAILY_PATH, tr_id=STOCK_DAILY_TR_ID, params=params)

        return parse_daily_prices(rows=data.get("output2") or [], price_field="stck_clpr", target=stock_code, end_date=end_date)

    def get_index_daily_prices(self, index_code: str, start_date: date, end_date: date) -> dict:
        """시장 지수의 최근 두 거래일 종가 조회"""
        params = {
            "FID_COND_MRKT_DIV_CODE": "U",
            "FID_INPUT_ISCD": index_code,
            "FID_INPUT_DATE_1": start_date.strftime("%Y%m%d"),
            "FID_INPUT_DATE_2": end_date.strftime("%Y%m%d"),
            "FID_PERIOD_DIV_CODE": "D"
        }

        data = self.client.get(path=INDEX_DAILY_PATH, tr_id=INDEX_DAILY_TR_ID, params=params)

        return parse_daily_prices(rows=data.get("output2") or [], price_field="bstp_nmix_prpr", target=index_code, end_date=end_date)

    def collect(self, stock_codes: list[str], end_date: date) -> dict:
        """시장 지수 및 보유 종목 시세 통합 수집"""
        if not stock_codes:
            raise ValueError("Stock codes are required.")

        if len(stock_codes) != len(set(stock_codes)):
            raise ValueError("Duplicate stock codes.")

        start_date = end_date - timedelta(days=30)

        indices = {}
        stocks = []

        # 1. 시장 지수 수집
        for index_name, index_code in INDEX_CODES.items():
            prices = self.get_index_daily_prices(
                index_code,
                start_date,
                end_date
            )

            indices[index_name] = prices

            print(
                f"[INDEX] {index_name}: "
                f"{prices['date']} / {prices['close']}"
            )

        # 2. 보유 종목 시세 수집
        for stock_code in stock_codes:
            prices = self.get_stock_daily_prices(
                stock_code,
                start_date,
                end_date
            )

            stocks.append({
                "stock_code": stock_code,
                **prices
            })

            print(
                f"[STOCK] {stock_code}: "
                f"{prices['date']} / {prices['close']}"
            )

        # 3. KOSPI를 기준으로 거래일 검증
        report_date = indices["KOSPI"]["date"]

        previous_date = indices["KOSPI"][
            "previous_date"
        ]

        all_prices = [
            *indices.values(),
            *stocks
        ]

        for prices in all_prices:

            if prices["date"] != report_date:
                raise MarketDataError(
                    "Latest trading date mismatch."
                )

            if prices["previous_date"] != previous_date:
                raise MarketDataError(
                    "Previous trading date mismatch."
                )

        # 4. 표준화된 시장 데이터 반환
        return {
            "report_date": report_date,
            "previous_trading_date": previous_date,
            "requested_end_date": end_date.isoformat(),
            "data_source": "KIS Open API",
            "is_simulated": False,
            "price_type": "unadjusted",
            "indices": indices,
            "stocks": stocks
        }


