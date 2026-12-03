
import os
import json

from pathlib import Path

import requests
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[1]


def main():

    load_dotenv(BASE_DIR / ".env")

    api_key = os.getenv("TAVILY_API_KEY")

    if not api_key:
        raise ValueError("TAVILY_API_KEY is required.")

    url = "https://api.tavily.com/search"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = {
        "query": "삼성전자 주가 반도체 관련 주요 뉴스",
        "topic": "news",
        "search_depth": "basic",
        "max_results": 10,
        "time_range": "week",
        "include_published_date": True,
        "include_answer": False,
        "include_raw_content": False,
        "include_usage": True,
        "auto_parameters": False
    }

    response = requests.post(
        url,
        headers=headers,
        json=payload,
        timeout=30
    )

    print(f"HTTP status: {response.status_code}")

    response.raise_for_status()

    data = response.json()

    results = data.get("results", [])

    print(f"Article count: {len(results)}")

    for index, article in enumerate(results, 1):

        print(f"\n--- Article {index} ---")

        print(
            f"Title: {article.get('title')}"
        )

        print(
            f"URL: {article.get('url')}"
        )

        print(
            f"Published: {article.get('published_date')}"
        )

        print(
            f"Score: {article.get('score')}"
        )

    print("\n--- API Usage ---")

    print(
        json.dumps(
            data.get("usage"),
            indent=4
        )
    )


if __name__ == "__main__":
    main()
