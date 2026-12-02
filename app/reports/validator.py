import math
from pydantic import ValidationError

from app.llm.schemas import DailyReportAnalysis

TOLERANCE = 1e-9

def get_direction(value: float) -> str:
    """금융 수치 방향 판단"""
    if math.isclose(value, 0, abs_tol=TOLERANCE):
        return "neutral"

    return "positive" if value > 0 else "negative"

def get_benchmark_relation(excess_return: float) -> str:
    """벤치마크 대비 성과 판단"""
    direction = get_direction(excess_return)

    return {
        "positive": "outperform",
        "negative": "underperform",
        "neutral": "equal"
    }[direction]

def get_top_contributors(holdings: list[dict], positive: bool) -> set[str]:
    """최대 양수 또는 음수 기여 종목 코드 집합을 반환"""

    if positive:
        candidates = [h for h in holdings if h["contribution_pp"] > TOLERANCE]
    else:
        candidates = [
            h for h in holdings
            if h["contribution_pp"] < -TOLERANCE
        ]

    if not candidates:
        return set()

    contributions = [h["contribution_pp"] for h in candidates]

    target = (max(contributions) if positive else min(contributions))

    return {
        h["stock_code"] for h in candidates
        if math.isclose(h["contribution_pp"], target, rel_tol=0, abs_tol=TOLERANCE)
    }

def validate_report(analysis_data: dict, generated_report: dict) -> dict:
    """LLM의 구조화된 금융 판단을 원본 데이터와 비교한다."""

    checks = []

    def add_check(name: str, passed: bool, detail: str):
        checks.append({
            "name": name,
            "passed": passed,
            "detail": detail
        })

    # 1. 출력 스키마 검증
    try:
        report = DailyReportAnalysis.model_validate(generated_report.get("report"))
    except ValidationError as error:
        add_check("schema", False, str(error))

        return {
            "passed": False,
            "total_checks": 1,
            "passed_checks": 0,
            "failed_checks": 1,
            "checks": checks
        }

    add_check("schema", True, "Valid report schema.")

    claims = report.financial_claims
    summary = analysis_data["summary"]
    holdings = analysis_data["holdings"]

    # 2. 포트폴리오 수익률 방향 검증
    expected_direction = get_direction(summary["daily_return_pct"])

    add_check(
        "portfolio_direction",
        claims.portfolio_direction == expected_direction,
        f"Expected: {expected_direction}, "
        f"Actual: {claims.portfolio_direction}"
    )

    # 3. 벤치마크 대비 성과 검증
    expected_relation = get_benchmark_relation(summary["excess_return_pp"])

    add_check(
        "benchmark_relation",
        claims.benchmark_relation == expected_relation,
        f"Expected: {expected_relation}, "
        f"Actual: {claims.benchmark_relation}"
    )

    # 4. 최대 수익 기여 종목 검증
    positive_codes = get_top_contributors(holdings, positive=True)

    actual_positive = claims.top_positive_contributor_code

    positive_valid = (
        actual_positive in positive_codes
        if positive_codes
        else actual_positive is None
    )

    add_check(
        "top_positive_contributor",
        positive_valid,
        f"Expected: {sorted(positive_codes)}, "
        f"Actual: {actual_positive}"
    )

    # 5. 최대 손실 기여 종목 검증
    negative_codes = get_top_contributors(holdings, positive=False)

    actual_negative = claims.top_negative_contributor_code

    negative_valid = (
        actual_negative in negative_codes
        if negative_codes
        else actual_negative is None
    )

    add_check(
        "top_negative_contributor",
        negative_valid,
        f"Expected: {sorted(negative_codes)}, "
        f"Actual: {actual_negative}"
    )

    # 6. LLM이 보고한 종목 코드의 유효성 검증
    valid_codes = {
        h["stock_code"]
        for h in holdings
    }

    mentioned_codes = set(claims.mentioned_stock_codes)

    invalid_codes = mentioned_codes - valid_codes

    add_check(
        "mentioned_stock_codes",
        not invalid_codes,
        f"Invalid stock codes: {sorted(invalid_codes)}"
    )

    passed_count = sum(check["passed"] for check in checks)

    return {
        "passed": passed_count == len(checks),
        "total_checks": len(checks),
        "passed_checks": passed_count,
        "failed_checks": len(checks) - passed_count,
        "checks": checks
    }