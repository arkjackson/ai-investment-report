
from datetime import date

import pytest

from app.collectors.kis.market import (
    MarketDataError,
    parse_daily_prices
)


END_DATE = date(2026, 12, 1)


@pytest.fixture
def sample_rows():

    return [
        {
            "stck_bsop_date": "20261127",
            "stck_clpr": "99000"
        },
        {
            "stck_bsop_date": "20261201",
            "stck_clpr": "102000"
        },
        {
            "stck_bsop_date": "20261130",
            "stck_clpr": "100000"
        }
    ]


def parse(rows):

    return parse_daily_prices(
        rows=rows,
        price_field="stck_clpr",
        target="005930",
        end_date=END_DATE
    )


def test_parse_daily_prices(sample_rows):

    result = parse(sample_rows)

    assert result["date"] == "2026-12-01"
    assert result["previous_date"] == "2026-11-30"
    assert result["close"] == 102000
    assert result["previous_close"] == 100000


def test_skip_empty_rows(sample_rows):

    sample_rows.append({})

    result = parse(sample_rows)

    assert result["close"] == 102000


def test_insufficient_data(sample_rows):

    with pytest.raises(MarketDataError):
        parse(sample_rows[:1])


@pytest.mark.parametrize(
    "invalid_price",
    ["0", "-100", "", "NaN", "Infinity"]
)
def test_invalid_price(
    sample_rows,
    invalid_price
):

    sample_rows[1]["stck_clpr"] = invalid_price

    with pytest.raises(MarketDataError):
        parse(sample_rows)


def test_duplicate_dates(sample_rows):

    sample_rows.append(
        sample_rows[1].copy()
    )

    result = parse(sample_rows)

    assert result["close"] == 102000


def test_conflicting_duplicate(sample_rows):

    sample_rows.append({
        "stck_bsop_date": "20261201",
        "stck_clpr": "99999"
    })

    with pytest.raises(MarketDataError):
        parse(sample_rows)


def test_future_date(sample_rows):

    sample_rows.append({
        "stck_bsop_date": "20261202",
        "stck_clpr": "103000"
    })

    with pytest.raises(MarketDataError):
        parse(sample_rows)


def test_invalid_date(sample_rows):

    sample_rows[0]["stck_bsop_date"] = "20261131"

    with pytest.raises(MarketDataError):
        parse(sample_rows)


def test_index_price_parsing():

    rows = [
        {
            "stck_bsop_date": "20261201",
            "bstp_nmix_prpr": "4032.25"
        },
        {
            "stck_bsop_date": "20261130",
            "bstp_nmix_prpr": "4000.15"
        }
    ]

    result = parse_daily_prices(
        rows=rows,
        price_field="bstp_nmix_prpr",
        target="KOSPI",
        end_date=END_DATE
    )

    assert result["close"] == 4032.25
    assert result["previous_close"] == 4000.15
