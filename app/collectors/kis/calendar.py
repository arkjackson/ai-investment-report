import json
from datetime import date
from pathlib import Path

from app.collectors.kis.auth import KISAuth
from app.collectors.kis.client import KISClient

BASE_DIR = Path(__file__).resolve().parents[3]
CACHE_DIR = BASE_DIR / "outputs" / "calendar"

def parse_open_day(data: dict, report_date: date) -> bool:
    """KIS 응답에서 요청 일자의 개장 여부 확인."""

    target = report_date.strftime("%Y%m%d")
    rows = data.get("output", [])

    if isinstance(rows, dict):
        rows = [rows]

    matches = [row for row in rows if row.get("bass_dt") == target]

    if len(matches) != 1:
        raise ValueError("Cannot confirm market calendar.")

    open_flag = matches[0].get("opnd_yn")

    if open_flag not in {"Y", "N"}:
        raise ValueError("Invalid market open flag.")

    return open_flag == "Y"

def is_market_open(report_date: date) -> bool:
    """휴장일 조회 및 조회 결과 캐싱."""

    cache_path = CACHE_DIR / f"{report_date.isoformat()}.json"

    if cache_path.exists():
        data = json.loads(cache_path.read_text(encoding="utf-8"))

        return parse_open_day(data, report_date)

    client = KISClient(KISAuth())

    try:
        data = client.get(
            path="/uapi/domestic-stock/v1/quotations/chk-holiday",
            tr_id="CTCA0903R",
            params={
                "BASS_DT": report_date.strftime("%Y%m%d"),
                "CTX_AREA_NK": "",
                "CTX_AREA_FK": ""
            }
        )
    finally:
        client.close()

    # 정상적으로 검증된 응답만 캐싱
    market_open = parse_open_day(data, report_date)

    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    temp_path = cache_path.with_suffix(".tmp")

    temp_path.write_text(
        json.dumps(data, ensure_ascii=False),
        encoding="utf-8"
    )

    temp_path.replace(cache_path)

    return market_open