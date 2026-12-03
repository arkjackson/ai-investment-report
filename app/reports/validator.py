import math
import re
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

    checks.extend(
        validate_news_insights(
            analysis_data,
            generated_report
        )
    )

    passed_count = sum(check["passed"] for check in checks)

    return {
        "passed": passed_count == len(checks),
        "total_checks": len(checks),
        "passed_checks": passed_count,
        "failed_checks": len(checks) - passed_count,
        "checks": checks
    }


def validate_news_insights(
    analysis_data: dict,
    generated_report: dict
) -> list[dict]:
    """LLM 뉴스 분석의 출처 ID와 종목 코드를 검증한다."""

    news_data = analysis_data.get(
        "news_data", {}
    )

    articles = {
        article["news_id"]: article
        for article in news_data.get("articles", [])
    }

    valid_stock_codes = {
        holding["stock_code"]
        for holding in analysis_data["holdings"]
    }

    insights = generated_report["report"].get(
        "news_insights", []
    )

    checks = []

    invalid_news_ids = set()
    invalid_stock_codes = set()
    if articles and news_data.get("status") in {"success", "partial"} and not insights:
        explained_ids = set()
        for limitation in generated_report["report"]["data_limitations"]:
            reason = re.fullmatch(r"뉴스 제외 \[([^\]]+)\]\s*(광고|무관|근거 부족)\s*[:：]\s*(.+)", limitation.strip())
            if reason and reason.group(3).strip():
                explained_ids.update(item.strip() for item in reason.group(1).split(","))
        explained = explained_ids == set(articles)
        checks.append({
            "name": "empty_news_insights_explained",
            "passed": explained,
            "detail": "모든 기사에 제외 사유가 기록됨." if explained else "뉴스 분석 재검토 필요: 빈 결과의 기사별 제외 근거를 확인하세요."
        })

    missing_sources = 0
    unrelated_stock_codes = set()

    for insight in insights:

        source_ids = set(
            insight["source_news_ids"]
        )

        stock_codes = set(
            insight["related_stock_codes"]
        )

        if not source_ids:
            missing_sources += 1

        invalid_news_ids.update(
            source_ids - set(articles)
        )

        invalid_stock_codes.update(
            stock_codes - valid_stock_codes
        )

        matched_targets = set()

        for news_id in source_ids:

            if news_id in articles:
                matched_targets.update(
                    articles[news_id]["matched_targets"]
                )

        if "market" not in matched_targets:

            unrelated_stock_codes.update(
                stock_codes - matched_targets
            )

    checks.append({
        "name": "news_source_ids",
        "passed": not invalid_news_ids,
        "detail": (
            f"Invalid news IDs: "
            f"{sorted(invalid_news_ids)}"
        )
    })

    checks.append({
        "name": "news_source_required",
        "passed": missing_sources == 0,
        "detail": (
            f"Insights without sources: "
            f"{missing_sources}"
        )
    })

    checks.append({
        "name": "news_related_stock_codes",
        "passed": not invalid_stock_codes,
        "detail": (
            f"Invalid stock codes: "
            f"{sorted(invalid_stock_codes)}"
        )
    })

    checks.append({
        "name": "news_target_consistency",
        "passed": not unrelated_stock_codes,
        "detail": (
            f"Unmatched stock codes: "
            f"{sorted(unrelated_stock_codes)}"
        )
    })

    return checks
