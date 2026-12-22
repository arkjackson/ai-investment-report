from contextlib import contextmanager
from datetime import date, datetime
from unittest.mock import Mock

import pytest

from app.pipeline import daily_job
from app.pipeline.trading_time import (
    KST,
    ensure_report_date_ready
)
from app.collectors.kis.calendar import parse_open_day

@pytest.mark.parametrize(
    "hour, minute, allowed",
    [
        (15, 30, False),
        (21, 29, False),
        (21, 30, True),
        (23, 0, True)
    ]
)

def test_today_report_time(hour, minute, allowed):
    now = datetime(
        2026, 12, 22,
        hour, minute,
        tzinfo=KST
    )

    if allowed:
        ensure_report_date_ready(now.date(), now)

    else:
        with pytest.raises(ValueError):
            ensure_report_date_ready(now.date(), now)

def test_future_report_date():
    now = datetime(2026, 12, 22, 22, 0, tzinfo=KST)
    with pytest.raises(ValueError):
        ensure_report_date_ready(
            date(2026, 12, 23),
            now
        )

@pytest.mark.parametrize(
    "flag, expected",
    [
        ("Y", True),
        ("N", False)
    ]
)
def test_parse_open_day(flag, expected):
    data = {
        "output": [
            {
                "bass_dt": "20261221",
                "opnd_yn": flag
            }
        ]
    }

    assert parse_open_day(
        data,
        date(2026, 12, 21)
    ) is expected

def test_missing_calendar_date():

    with pytest.raises(ValueError):
        parse_open_day(
            {"output": []},
            date(2026, 12, 21)
        )

@pytest.mark.parametrize(
    "state, market_open, expected",
    [
        ("already_completed", True, "already_completed"),
        (None, False, "market_closed"),
        (None, True, "completed")
    ]
)
def test_daily_report(
    monkeypatch,
    state,
    market_open,
    expected
):
    @contextmanager
    def fake_lock():
        yield object()

    monkeypatch.setattr(
        daily_job,
        "daily_job_lock",
        fake_lock
    )

    monkeypatch.setattr(
        daily_job,
        "load_json",
        lambda _: {"portfolio_id": "PF001"}
    )

    monkeypatch.setattr(
        daily_job,
        "get_existing_state",
        lambda *_: state
    )

    calendar = Mock(return_value=market_open)

    monkeypatch.setattr(
        daily_job,
        "is_market_open",
        calendar
    )

    pipeline = Mock()

    result = daily_job.run_daily_report(
        date(2026, 12, 21),
        pipeline
    )

    assert result == expected

    if expected == "completed":
        pipeline.assert_called_once()
    else:
        pipeline.assert_not_called()

    if state == "already_completed":
        calendar.assert_not_called()

def test_locked_job(monkeypatch):
    @contextmanager
    def fake_lock():
        yield None

    monkeypatch.setattr(
        daily_job,
        "daily_job_lock",
        fake_lock
    )

    pipeline = Mock()

    result = daily_job.run_daily_report(
        date(2026, 12, 21),
        pipeline
    )

    assert result == "locked"
    pipeline.assert_not_called()