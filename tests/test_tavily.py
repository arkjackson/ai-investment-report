
from datetime import date

import pytest

from app.collectors.news.common import (
    NewsAPIError,
    get_news_window,
    merge_articles
)

from app.collectors.news.tavily import (
    TavilyNewsCollector,
    parse_published_date,
    parse_article
)


@pytest.fixture
def news_window():

    return get_news_window(
        date(2026, 12, 1),
        date(2026, 12, 2)
    )


@pytest.fixture
def article():

    return {
        "title": "삼성전자 관련 테스트 뉴스",
        "url": "https://example.com/news/1",
        "content": "테스트 뉴스 검색 결과입니다.",
        "published_date": (
            "Wed, 02 Dec 2026 01:00:00 GMT"
        ),
        "score": 0.85
    }


def test_parse_rfc_date():

    result = parse_published_date(
        "Wed, 02 Dec 2026 01:00:00 GMT"
    )

    assert result.isoformat() == (
        "2026-12-02T01:00:00+00:00"
    )


def test_parse_iso_date():

    result = parse_published_date(
        "2026-12-02T10:00:00+09:00"
    )

    assert result.isoformat() == (
        "2026-12-02T01:00:00+00:00"
    )


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "invalid date",
        "2026-12-02",
        "2026-12-02T10:00:00"
    ]
)
def test_invalid_published_date(value):

    assert parse_published_date(value) is None


def test_parse_article(article, news_window):

    start, end = news_window

    result = parse_article(
        article,
        start,
        end,
        "005930"
    )

    assert result is not None
    assert result["provider"] == "Tavily"
    assert result["score"] == 0.85
    assert result["matched_targets"] == ["005930"]


def test_future_news(article, news_window):

    start, end = news_window

    article["published_date"] = (
        "2026-12-02T16:00:00+09:00"
    )

    result = parse_article(
        article,
        start,
        end,
        "005930"
    )

    assert result is None


def test_previous_close_boundary(
    article,
    news_window
):

    start, end = news_window

    article["published_date"] = (
        "2026-12-01T15:30:00+09:00"
    )

    result = parse_article(
        article,
        start,
        end,
        "005930"
    )

    assert result is None


def test_current_close_boundary(
    article,
    news_window
):

    start, end = news_window

    article["published_date"] = (
        "2026-12-02T15:30:00+09:00"
    )

    result = parse_article(
        article,
        start,
        end,
        "005930"
    )

    assert result is not None


def test_merge_duplicate_articles(
    article,
    news_window
):

    start, end = news_window

    first = parse_article(
        article,
        start,
        end,
        "005930"
    )

    second = parse_article(
        article,
        start,
        end,
        "000660"
    )

    second["score"] = 0.95

    merged = merge_articles([first, second])

    assert len(merged) == 1

    assert merged[0]["matched_targets"] == [
        "000660",
        "005930"
    ]

    assert merged[0]["score"] == 0.95


@pytest.mark.parametrize(
    "failed_targets, expected_status",
    [
        (set(), "success"),
        ({"005930"}, "partial"),
        ({"market", "005930"}, "failed")
    ]
)
def test_collection_status(
    monkeypatch,
    article,
    failed_targets,
    expected_status
):

    monkeypatch.setenv(
        "TAVILY_API_KEY",
        "test-key"
    )

    collector = TavilyNewsCollector()

    def mock_search(
        query,
        target,
        start,
        end
    ):

        if target in failed_targets:

            raise NewsAPIError(
                "Simulated API failure."
            )

        parsed = parse_article(
            article,
            start,
            end,
            target
        )

        return {
            "raw_count": 1,
            "valid_count": 1,
            "articles": [parsed],
            "usage": {"credits": 1}
        }

    monkeypatch.setattr(
        collector,
        "search",
        mock_search
    )

    try:

        result = collector.collect(
            queries={
                "market": "시장 뉴스",
                "stocks": {
                    "005930": "삼성전자"
                }
            },
            stock_codes=["005930"],
            previous_date=date(2026, 12, 1),
            report_date=date(2026, 12, 2)
        )

        assert result["status"] == expected_status

    finally:

        collector.close()


def test_empty_collection(monkeypatch):

    monkeypatch.setenv(
        "TAVILY_API_KEY",
        "test-key"
    )

    collector = TavilyNewsCollector()

    def mock_search(**kwargs):

        return {
            "raw_count": 0,
            "valid_count": 0,
            "articles": [],
            "usage": {"credits": 1}
        }

    monkeypatch.setattr(
        collector,
        "search",
        mock_search
    )

    try:

        result = collector.collect(
            queries={
                "market": "시장 뉴스",
                "stocks": {}
            },
            stock_codes=[],
            previous_date=date(2026, 12, 1),
            report_date=date(2026, 12, 2)
        )

        assert result["status"] == "empty"
        assert result["article_count"] == 0

    finally:

        collector.close()
