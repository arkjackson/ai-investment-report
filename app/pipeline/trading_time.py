from datetime import date, datetime, time
from zoneinfo import ZoneInfo


KST = ZoneInfo("Asia/Seoul")
REPORT_READY_TIME = time(21, 30)

def ensure_report_date_ready(report_date: date, now: datetime | None = None) -> None:
    """보고서 생성 가능 일자 및 시각 검증"""
    current = datetime.now(KST) if now is None else now.astimezone(KST)

    if report_date > current.date():
        raise ValueError("Future report date is not allowed.")

    if report_date == current.date() and current.time() < REPORT_READY_TIME:
        raise ValueError("Today's report is available after 21:30 KST.")

