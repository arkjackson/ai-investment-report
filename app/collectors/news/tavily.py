import os
import time
import math

from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

import requests

from app.collectors.news.common import (
    NewsAPIError,
    normalize_url,
    create_news_id,
    merge_articles,
    get_news_window
)

TAVILY_URL = "https://api.tavily.com/search"


def parse_published_date(value: str | None) -> datetime | None:
    """기사 발행 추정 시각 UTC로 변환"""

    if not isinstance(value, str) or not value.strip():
        return None

    try:
        # RFC 2822 형식
        published_at = parsedate_to_datetime(value)

    except (ValueError, TypeError, OverflowError):

        try:
            # ISO 8601 형식
            published_at = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )
        except (ValueError, TypeError):
            return None

    # 시간대가 없거나 날짜만 제공된 기사는 제외
    if (
        published_at.tzinfo is None
        or published_at.utcoffset() is None
    ):
        return None

    return published_at.astimezone(timezone.utc)



def parse_article(article: dict, start: datetime, end: datetime, target: str) -> dict |None:
    """Tavily 검색 결과를 표준 뉴스 데이터로 변환"""

    try:
        title = " ".join(article["title"].split())

        url = normalize_url(article["url"])

        score = float(article.get("score", 0))

        published_at = parse_published_date(article.get("published_date"))

    except (KeyError, ValueError, TypeError, AttributeError):
        return None

    if not title or published_at is None:
        return None

    if not math.isfinite(score):
        return None

    # 보고서 기준 시각 이후의 뉴스 제외
    if not start < published_at <= end:
        return None

    content = article.get("content") or ""

    if not isinstance(content, str):
        content = ""

    return {
        "news_id": create_news_id(url),
        "title": title,
        "url": url,
        "content": content[:600],
        "published_at": published_at.isoformat(),
        "domain": urlsplit(url).hostname,
        "score": score,
        "provider": "Tavily",
        "matched_targets": [target]
    }


class TavilyNewsCollector:
    """Tavily Search API를 활용해 금융 뉴스 수집"""

    def __init__(self, request_interval: float = 1.0, timeout: float = 30.0):
        self.api_key = os.getenv("TAVILY_API_KEY")

        if not self.api_key:
            raise ValueError("TAVILY_API_KEY is required.")

        if request_interval < 0:
            raise ValueError("Invalid request interval.")

        self.request_interval = request_interval
        self.timeout = timeout

        self.session = requests.Session()

        self.session.headers.update({
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        })

        self._last_request_at = None

    def _wait(self) -> None:
        """요청 사이에 최소 간격 유지."""

        if self._last_request_at is None:
            return

        elapsed = time.monotonic() - self._last_request_at

        remaining = self.request_interval -  elapsed

        if remaining > 0:
            time.sleep(remaining)

    def search(self, query: str, target: str, start: datetime, end: datetime, max_results: int = 20) -> dict:
        """Tavily 뉴스 검색 및 기사 정제."""

        payload = {
            "query": query,
            "topic": "news",
            "search_depth": "basic",
            "max_results": max_results,
            "start_date": start.date().isoformat(),
            "end_date": end.date().isoformat(),
            "include_published_date": True,
            "filter_by_published_date": True,
            "include_answer": False,
            "include_raw_content": False,
            "include_usage": True,
            "auto_parameters": False
        }

        self._wait()

        self._last_request_at = time.monotonic()

        try:
            response = self.session.post(
                TAVILY_URL,
                json=payload,
                timeout=self.timeout
            )

            response.raise_for_status()

            data = response.json()

        except requests.HTTPError as error:
            status_code = (
                error.response.status_code
                if error.response is not None
                else None
            )

            raise NewsAPIError(
                f"Tavily HTTP error: {status_code}, "
                f"target={target}"
            ) from error

        except (requests.RequestException, ValueError) as error:

            raise NewsAPIError(
                f"Tavily request failed: {target}"
            ) from error

        if not isinstance(data, dict):
            raise NewsAPIError(
                "Invalid Tavily response."
            )

        rows = data.get("results")

        if not isinstance(rows, list):
            raise NewsAPIError(
                "Missing search results."
            )

        articles = []

        for row in rows:
            if not isinstance(row, dict):
                continue

            article = parse_article(row, start, end, target)

            if article is not None:
                articles.append(article)

        articles = merge_articles(articles)

        return {
            "raw_count": len(rows),
            "valid_count": len(articles),
            "articles": articles,
            "usage": data.get("usage")
        }

    def collect(self, queries: dict, stock_codes: list[str], previous_date: date, report_date: date, max_articles_per_query: int = 5) -> dict:
        """시장 및 보유 종목별 금융 뉴스 수집"""

        if max_articles_per_query <= 0:
            raise ValueError("Invalid article limit.")

        if len(stock_codes) != len(set(stock_codes)):
            raise ValueError("Duplicate stock codes.")

        start, end = get_news_window(previous_date, report_date)

        targets = {"market": queries["market"]}

        for stock_code in stock_codes:
            if stock_code not in queries["stocks"]:
                raise ValueError(f"Missing news query: {stock_code}")

            targets[stock_code] = (
                queries["stocks"][stock_code]
            )

        collected = []
        search_results = []
        failed_targets = []

        # 시장 및 종목별 뉴스 검색
        for target, query in targets.items():
            try:
                result = self.search(
                    query=query,
                    target=target,
                    start=start,
                    end=end
                )

                candidates = result["articles"]
                extra_searches = []
                for fallback in queries.get("stock_fallback_queries", {}).get(target, []):
                    if len(candidates) >= max_articles_per_query:
                        break
                    try:
                        extra = self.search(fallback, target, start, end)
                    except NewsAPIError as error:
                        extra_searches.append({"query": fallback, "error": str(error)})
                        break
                    candidates = merge_articles(candidates + extra["articles"])
                    result["raw_count"] += extra["raw_count"]
                    extra_searches.append({"query": fallback, "usage": extra["usage"]})

                result["valid_count"] = len(candidates)
                selected = candidates[:max_articles_per_query]

                collected.extend(selected)

                search_results.append({
                    "target": target,
                    "status": "success",
                    "raw_count": result["raw_count"],
                    "valid_count": result["valid_count"],
                    "selected_count": len(selected),
                    "usage": result["usage"],
                    "extra_searches": extra_searches
                })

                print(
                    f"[NEWS] {target}: "
                    f"{result['raw_count']} retrieved, "
                    f"{result['valid_count']} valid, "
                    f"{len(selected)} selected."
                )
            except NewsAPIError as error:
                failed_targets.append(target)

                search_results.append({
                    "target": target,
                    "status": "failed",
                    "error": str(error)
                })

                print(f"[NEWS WARNING] {target}: {error}")

        # 종목 간 중복 뉴스 제거
        articles = merge_articles(collected)

        success_count = len(targets) - len(failed_targets)

        if success_count == 0:
            status = "failed"

        elif failed_targets:
            status = "partial"

        elif not articles:
            status = "empty"

        else:
            status = "success"

        return {
            "report_date": report_date.isoformat(),
            "provider": "Tavily",
            "is_simulated": False,
            "status": status,
            "window_start": start.isoformat(),
            "window_end": end.isoformat(),
            "article_count": len(articles),
            "query_count": len(targets),
            "success_count": success_count,
            "failed_targets": failed_targets,
            "search_results": search_results,
            "articles": articles,
            "date_limitation": (
                "Published dates are provider estimates "
                "and may represent last update times."
            )
        }

    def close(self) -> None:

        self.session.close()