import sys
import argparse
from datetime import date, datetime, timezone
import json
import math
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv

from app.analytics.portfolio import analyze_portfolio
from app.pipeline.data_loader import load_sample_data, load_live_data
from app.pipeline.input_validator import validate_inputs
from app.reports.renderer import render_report
from app.collectors.news.tavily import TavilyNewsCollector
from app.pipeline.data_loader import load_json
from app.pipeline.daily_job import run_daily_report
from app.pipeline.run_artifacts import (
    load_run_data,
    save_json
)
from app.pipeline.report_generation import (
    generate_validated_report
)

from app.database.connection import (
    get_engine,
    create_session_factory
)

from app.database.repository import (
    create_running_run,
    mark_run_failed,
    save_completed_run
)

from app.pipeline.run_artifacts import load_run_data

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "outputs"

def validate_analysis(result: dict) -> None:
    summary = result["summary"]
    holdings = result["holdings"]

    # 총 평가금액 검증
    if not math.isclose(sum(h["market_value"] for h in holdings) + summary["cash"], summary["current_total_value"]):
        raise ValueError("Portfolio value mismatch.")

    # 일일 손익 검증
    if not math.isclose(sum(h["daily_pnl"] for h in holdings), summary["daily_pnl"]):
        raise ValueError("Daily PnL mismatch.")

    # 수익률 기여도 검증
    if not math.isclose(sum(h["contribution_pp"] for h in holdings), summary["daily_return_pct"], abs_tol=1e-9):
        raise ValueError("Contribution mismatch.")

    # 투자 비중 합계 검증
    if not math.isclose(sum(h["weight_pct"] for h in holdings) + summary["cash_weight_pct"],100.0):
        raise ValueError("Portfolio weight mismatch.")



def load_news_data(mode: str, portfolio: dict, market_data: dict) -> dict:

    if mode == "sample":

        news_data = load_json(DATA_DIR / "sample_news.json")

        news_data["status"] = "success"
        news_data["failed_targets"] = []

        return news_data

    queries = load_json(DATA_DIR / "news_queries.json")

    stock_codes = [holding["stock_code"] for holding in portfolio["holdings"]]

    previous_date = date.fromisoformat(market_data["previous_trading_date"])

    report_date = date.fromisoformat(market_data["report_date"])

    collector = TavilyNewsCollector()

    try:
        return collector.collect(
            queries=queries,
            stock_codes=stock_codes,
            previous_date=previous_date,
            report_date=report_date
        )

    finally:
        collector.close()


def generate_report_run(
    mode: str,
    requested_date: date | None,
    run_id: str,
    started_at: datetime
) -> Path:
    """일일 운용 보고서 생성 파이프라인"""

    # 1. 데이터 로딩 및 수집
    if mode == "sample":
        portfolio, market_data = load_sample_data()

    elif mode == "live":
        if requested_date is None:
            raise ValueError("Report date is required for live mode.")

        portfolio, market_data = load_live_data(requested_date)

    else:
        raise ValueError(f"Invalid mode: {mode}")

    print("[1/7] Input data loaded.")

    # 2. 입력 데이터 검증
    validate_inputs(portfolio, market_data, mode)

    print("[2/7] Input validation passed.")

    report_date = market_data["report_date"]

    run_dir = OUTPUT_DIR / mode / report_date / run_id

    run_dir.mkdir(parents=True, exist_ok=False)

    status = {
        "run_id": run_id,
        "mode": mode,
        "report_date": report_date,
        "status": "running",
        "started_at": started_at.isoformat()
    }

    save_json(run_dir / "status.json", status)

    try:
        # 입력 데이터 스냅샷 저장
        save_json(run_dir / "portfolio.json", portfolio)

        save_json(run_dir / "market_data.json", market_data)

        # 3. 금융 데이터 분석
        analysis_data = analyze_portfolio(portfolio, market_data)

        validate_analysis(analysis_data)

        # 금융 뉴스 수집
        news_data = load_news_data(mode, portfolio, market_data)

        if news_data["report_date"] != report_date:
            raise ValueError("News report date mismatch.")

        if news_data["is_simulated"] is not (mode == "sample"):
            raise ValueError("News data type mismatch.")

        if news_data["article_count"] != len(news_data["articles"]):
            raise ValueError("News article count mismatch.")

        analysis_data["news_data"] = news_data

        save_json(run_dir / "news.json", news_data)

        print(
            f"[NEWS] Status: {news_data['status']}, "
            f"Articles: {news_data['article_count']}"
        )

        analysis_data["data_context"] = {
            "mode": mode,
            "market_is_simulated": market_data["is_simulated"],
            "portfolio_is_simulated": portfolio["is_simulated"],
            "market_data_source": market_data["data_source"],
            "initialization_date": portfolio.get("initialization_date"),
            "previous_trading_date": market_data.get("previous_trading_date")
        }

        save_json(run_dir / "analysis.json", analysis_data)

        print("[3/7] Portfolio analysis completed.")

        # 4~5. LLM 보고서 생성 및 정합성 검증
        generated_report = generate_validated_report(
            analysis_data=analysis_data,
            run_dir=run_dir
        )

        validation_result = generated_report["validation"]

        print("[4/7] LLM report generated.")

        print(
            "[5/7] Report validation passed. "
            f"({validation_result['passed_checks']}/"
            f"{validation_result['total_checks']})"
        )

        generated_report["validation"] = (validation_result)

        save_json(
            run_dir / "validation.json",
            validation_result
        )

        if not validation_result["passed"]:
            save_json(run_dir / "rejected.json", generated_report)

            failures = [
                f"[{check['name']}] {check['detail']}"
                for check in validation_result["checks"]
                if not check["passed"]
            ]
            raise RuntimeError("Report validation failed. " + " / ".join(failures))

        print(
            "[5/7] Report validation passed. "
            f"({validation_result['passed_checks']}/"
            f"{validation_result['total_checks']})"
        )

        # 6. 보고서 렌더링
        markdown_report = render_report(analysis_data, generated_report)

        print("[6/7] Report rendered.")

        # 7. 보고서 저장
        save_json(run_dir / "report.json", generated_report)

        report_path = run_dir / "report.md"

        report_path.write_text(markdown_report, encoding="utf-8")

        status["status"] = "validated_pending_review"

        print("[7/7] Report saved.")
        print(f"Report path: {report_path}")

        return report_path

    except Exception as error:
        status["status"] = "failed"
        status["error_type"] = type(error).__name__

        raise

    finally:
        status["finished_at"] = datetime.now(timezone.utc).isoformat()

        save_json(run_dir / "status.json", status)

def run_pipeline(
    mode: str,
    requested_date: date | None = None
) -> Path:
    """보고서 생성과 DB 저장을 통합 관리한다."""

    if mode not in {"sample", "live"}:
        raise ValueError("Invalid execution mode.")

    if mode == "live" and requested_date is None:
        raise ValueError("Report date is required.")

    if mode == "sample" and requested_date is not None:
        raise ValueError("Invalid sample report date.")

    run_id = uuid4().hex

    started_at = datetime.now(timezone.utc)

    engine = get_engine()

    session_factory = create_session_factory(engine)

    try:
        # Transaction 1: 실행 시작 기록
        with session_factory.begin() as session:
            create_running_run(
                session=session,
                run_id=run_id,
                mode=mode,
                report_date=requested_date,
                started_at=started_at
            )

        print(f"[DB] Run started: {run_id}")

        stage = "Generation"

        try:
            # DB 트랜잭션 없이 보고서 생성
            report_path = generate_report_run(
                mode=mode,
                requested_date=requested_date,
                run_id=run_id,
                started_at=started_at
            )

            stage = "Persistence"

            run_data = load_run_data(report_path.parent)

            if run_data["status"]["run_id"] != run_id:
                raise ValueError("Run ID mismatch.")

            # Transaction 2: 전체 결과 저장
            with session_factory.begin() as session:
                inserted = save_completed_run(
                    session,
                    **run_data,
                    finalize_running=True
                )

            if inserted:
                print("[DB] Report saved successfully.")
            else:
                print("[DB] Report already exists.")

            return report_path

        except Exception as error:
            # 별도 Transaction: 실패 상태 기록
            try:
                with session_factory.begin() as session:
                    updated = mark_run_failed(
                        session=session,
                        run_id=run_id,
                        error_type=(
                            f"{stage}:"
                            f"{type(error).__name__}"
                        )
                    )
                if updated:
                    print(f"[DB] Run failed: {run_id}")
                else:
                    print(
                        "[DB] Run is no longer running. "
                        "Check its current status.",
                        file=sys.stderr
                    )

            except Exception as db_error:
                print(
                    "[DB ERROR] Failed to record run status: "
                    f"{type(db_error).__name__}",
                    file=sys.stderr
                )

            # 최초 오류를 다시 발생시킴
            raise

    finally:
        engine.dispose()

def main():
    load_dotenv(BASE_DIR / ".env")

    parser = argparse.ArgumentParser(description="AI Daily Investment Report")

    parser.add_argument("--mode", choices=["sample", "live"], default="sample")

    parser.add_argument("--date", type=date.fromisoformat)

    args = parser.parse_args()

    if args.mode == "live" and args.date is None:
        parser.error("--date is required for live mode.")

    if args.mode == "sample" and args.date is not None:
        parser.error("--date is only supported in live mode.")

    if args.mode == "live":
        result = run_daily_report(report_date=args.date, pipeline=run_pipeline)

        print(f"[DAILY JOB] Result: {result}")

    else:
        run_pipeline(mode="sample")

if __name__ == "__main__":
    main()