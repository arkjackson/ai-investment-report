import argparse
import logging
from datetime import date, datetime
from pathlib import Path

from apscheduler.schedulers.blocking import BlockingScheduler
from dotenv import load_dotenv

from app.pipeline.daily_job import run_daily_report
from app.pipeline.trading_time import KST, REPORT_READY_TIME
from main import run_pipeline


BASE_DIR = Path(__file__).resolve().parents[1]

logger = logging.getLogger(__name__)


def execute_daily_report(
    report_date: date | None = None
) -> None:

    target_date = report_date or datetime.now(KST).date()

    logger.info(
        "Daily report job started: %s",
        target_date
    )

    result = run_daily_report(
        report_date=target_date,
        pipeline=run_pipeline
    )

    logger.info(
        "Daily report job finished: date=%s, result=%s",
        target_date,
        result
    )


def main():
    load_dotenv(BASE_DIR / ".env")

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s"
    )

    parser = argparse.ArgumentParser(
        description="Daily investment report scheduler"
    )

    parser.add_argument(
        "--once",
        action="store_true"
    )

    parser.add_argument(
        "--date",
        type=date.fromisoformat
    )

    args = parser.parse_args()

    if args.date is not None and not args.once:
        parser.error("--date requires --once.")

    if args.once:
        execute_daily_report(args.date)
        return

    scheduler = BlockingScheduler(timezone=KST)

    scheduler.add_job(
        func=execute_daily_report,
        trigger="cron",
        id="daily_investment_report",
        day_of_week="mon-fri",
        hour=REPORT_READY_TIME.hour,
        minute=REPORT_READY_TIME.minute,
        timezone=KST,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=1800
    )

    logger.info(
        "Scheduler started. Mon-Fri 21:30 KST."
    )

    try:
        scheduler.start()

    except (KeyboardInterrupt, SystemExit):
        if scheduler.running:
            scheduler.shutdown(wait=True)

        logger.info("Scheduler stopped.")


if __name__ == "__main__":
    main()