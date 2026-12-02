import json
import math
from pathlib import Path

from dotenv import load_dotenv

from app.analytics.portfolio import analyze_portfolio
from app.llm.generator import generate_report
from app.reports.renderer import render_report
from app.reports.validator import validate_report

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "outputs"

def load_json(file_path: Path) -> dict:
    """JSON 파일을 불러온다."""
    with file_path.open("r", encoding="utf-8") as file:
        return json.load(file)

def save_json(file_path: Path, data: dict) -> None:
    """딕셔너리 JSON 파일로 저장"""
    with file_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=4)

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

def main():
    load_dotenv(BASE_DIR / ".env")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. 입력 데이터 로딩
    portfolio = load_json(DATA_DIR / "portfolio.json")
    market_data = load_json(DATA_DIR / "market_data.json")

    print("[1/6] Input data loaded.")

    # 2. 금융 데이터 분석
    analysis_data = analyze_portfolio(portfolio, market_data)

    validate_analysis(analysis_data)

    print("[2/6] Portfolio analysis completed.")

    report_date = analysis_data["report_date"]

    save_json(
        OUTPUT_DIR / f"analysis_{report_date}.json",
        analysis_data
    )

    # 3. LLM 보고서 생성
    generated_report = generate_report(analysis_data)

    print("[3/6] LLM report generated.")

    # 4. LLM 보고서 정합성 검증
    validation_result = validate_report(analysis_data, generated_report)

    save_json(OUTPUT_DIR / f"validation_{report_date}.json", validation_result)

    generated_report["validation"] = validation_result

    if not validation_result["passed"]:
        save_json(OUTPUT_DIR / f"rejected_{report_date}.json", generated_report)

        print("[ERROR] Report validation failed.")

        for check in validation_result["checks"]:
            if not check["passed"]:
                print(
                    f"- {check['name']}: "
                    f"{check['detail']}"
                )

        raise RuntimeError("Report generation stopped due to validation failure.")

    print(
        "[4/6] Report validation passed. "
        f"({validation_result['passed_checks']}/"
        f"{validation_result['total_checks']})"
    )

    # 5. Markdown 보고서 렌더링
    markdown_report = render_report(
        analysis_data,
        generated_report
    )

    print("[5/6] Report rendered.")

    # 6. 결과 저장
    save_json(
        OUTPUT_DIR / f"report_{report_date}.json",
        generated_report
    )

    report_path = OUTPUT_DIR / f"report_{report_date}.md"

    report_path.write_text(
        markdown_report,
        encoding="utf-8"
    )

    print("[6/6] Report saved.")
    print(f"Report path: {report_path}")

    print("\n--- Generation Metadata ---")

    print(
        json.dumps(
            generated_report["metadata"],
            ensure_ascii=False,
            indent=4
        )
    )

if __name__ == "__main__":
    main()