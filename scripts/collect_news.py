import argparse
import json

from datetime import date
from pathlib import Path

from dotenv import load_dotenv

from app.collectors.news.tavily import TavilyNewsCollector

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "outputs"


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def main():
    load_dotenv(BASE_DIR / ".env")

    parser = argparse.ArgumentParser()

    parser.add_argument("--date", type=date.fromisoformat, required=True)

    parser.add_argument("--previous-date", type=date.fromisoformat, required=True)

    args = parser.parse_args()

    queries = load_json(DATA_DIR / "news_queries.json")

    portfolio = load_json(OUTPUT_DIR / "portfolio_live.json")

    stock_codes = [holding["stock_code"] for holding in portfolio["holdings"]]

    try:
        collector = TavilyNewsCollector()

    except ValueError as error:
        parser.error(str(error))

    try:
        news_data = collector.collect(
            queries=queries,
            stock_codes=stock_codes,
            previous_date=args.previous_date,
            report_date=args.date
        )

    finally:
        collector.close()

    print(f"[NEWS] Tavily collection status: {news_data['status']}")

    if news_data["status"] == "failed":
        print("[NEWS] All searches failed. No new result saved.")
        return

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_path = OUTPUT_DIR / f"news_{args.date.isoformat()}.json"

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(news_data, file, ensure_ascii=False, indent=4)

    print(f"Collected {news_data['article_count']} articles.")

    print(f"Saved to: {output_path}")

if __name__ == "__main__":
    main()