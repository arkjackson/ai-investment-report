
import hashlib

from datetime import date, datetime, time, timezone
from urllib.parse import urlsplit, urlunsplit
from zoneinfo import ZoneInfo


KST = ZoneInfo("Asia/Seoul")


class NewsAPIError(RuntimeError):
    """뉴스 API 요청 및 응답 처리 오류."""


def get_news_window(previous_date: date, report_date: date) -> tuple[datetime, datetime]:
    """전일 장 마감부터 당일 장 마감까지의 UTC 시각."""

    if previous_date >= report_date:
        raise ValueError("Invalid news collection period.")

    start = datetime.combine(previous_date, time(15, 30), tzinfo=KST)

    end = datetime.combine(report_date, time(15, 30), tzinfo=KST)

    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def normalize_url(url: str) -> str:
    """기사 URL을 정규화한다."""

    parts = urlsplit(url.strip())

    if (
        parts.scheme not in {"http", "https"}
        or not parts.hostname
        or parts.username
        or parts.password
    ):
        raise ValueError("Invalid article URL.")

    return urlunsplit((
        parts.scheme.lower(),
        parts.netloc.lower(),
        parts.path,
        parts.query,
        ""
    ))


def create_news_id(url: str) -> str:
    """URL 기반 뉴스 고유 식별자를 생성한다."""

    return "news_" + hashlib.sha256(url.encode("utf-8")).hexdigest()[:24]


def merge_articles(articles: list[dict]) -> list[dict]:
    """URL 기반 중복 제거 및 관련 검색 대상 통합."""

    merged = {}

    for article in articles:

        news_id = article["news_id"]

        if news_id not in merged:

            merged[news_id] = {
                **article,
                "matched_targets": list(article["matched_targets"])
            }

            continue

        existing = merged[news_id]

        targets = set(existing["matched_targets"])
        targets.update(article["matched_targets"])

        existing["matched_targets"] = sorted(targets)

        existing["score"] = max(existing.get("score", 0), article.get("score", 0))

    return sorted(
        merged.values(),
        key=lambda article: (
            article.get("score", 0),
            article["published_at"]
        ),
        reverse=True
    )