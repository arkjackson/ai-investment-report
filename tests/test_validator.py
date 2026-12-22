import json
from pathlib import Path

import pytest

from app.analytics.portfolio import analyze_portfolio
from app.reports.validator import validate_report


BASE_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def analysis_data():

    with (BASE_DIR / "data/portfolio.json").open(encoding="utf-8") as file:
        portfolio = json.load(file)

    with (BASE_DIR / "data/market_data.json").open(encoding="utf-8") as file:
        market_data = json.load(file)

    return analyze_portfolio(portfolio, market_data)


@pytest.fixture
def valid_report():

    return {
        "report": {
            "executive_summary": "포트폴리오 상승",
            "market_analysis": "시장 동향 분석",
            "portfolio_analysis": "벤치마크 대비 초과수익",
            "performance_drivers": ["SK하이닉스 상승"],
            "risk_factors": ["종목 집중 위험"],
            "monitoring_points": ["주가 변화 확인"],
            "data_limitations": ["가상 데이터"],
            "news_insights": [],
            "financial_claims": {
                "portfolio_direction": "positive",
                "benchmark_relation": "outperform",
                "top_positive_contributor_code": "000660",
                "top_negative_contributor_code": "035420",
                "mentioned_stock_codes": ["000660", "035420"]
            }
        }
    }

def test_valid_report(analysis_data, valid_report):

    result = validate_report(analysis_data,valid_report)

    assert result["passed"] is True
    assert result["passed_checks"] == 10


@pytest.mark.parametrize(
    "field, wrong_value, check_name",
    [
        (
            "portfolio_direction",
            "negative",
            "portfolio_direction"
        ),
        (
            "benchmark_relation",
            "underperform",
            "benchmark_relation"
        ),
        (
            "top_positive_contributor_code",
            "005930",
            "top_positive_contributor"
        ),
        (
            "top_negative_contributor_code",
            "000660",
            "top_negative_contributor"
        ),
        (
            "mentioned_stock_codes",
            ["999999"],
            "mentioned_stock_codes"
        )
    ]
)
def test_invalid_claims(
    analysis_data,
    valid_report,
    field,
    wrong_value,
    check_name
):

    valid_report["report"]["financial_claims"][field] = wrong_value

    result = validate_report(analysis_data, valid_report)

    failed_checks = {
        check["name"] for check in result["checks"]
        if not check["passed"]
    }

    assert result["passed"] is False
    assert check_name in failed_checks

def test_missing_required_field(
    analysis_data,
    valid_report
):

    del valid_report["report"]["executive_summary"]

    result = validate_report(analysis_data, valid_report)

    assert result["passed"] is False
    assert result["checks"][0]["name"] == "schema"

def test_no_positive_or_negative_contributors(
    analysis_data,
    valid_report
):

    for holding in analysis_data["holdings"]:
        holding["contribution_pp"] = 0.0

    analysis_data["summary"]["daily_return_pct"] = 0.0
    analysis_data["summary"]["excess_return_pp"] = 0.0

    claims = valid_report["report"]["financial_claims"]

    claims.update({
        "portfolio_direction": "neutral",
        "benchmark_relation": "equal",
        "top_positive_contributor_code": None,
        "top_negative_contributor_code": None
    })

    result = validate_report(analysis_data, valid_report)

    assert result["passed"] is True


def test_tied_positive_contributors(
    analysis_data,
    valid_report
):

    for holding in analysis_data["holdings"]:
        if holding["stock_code"] == "005930":
            holding["contribution_pp"] = 0.75

    valid_report["report"]["financial_claims"][
        "top_positive_contributor_code"
    ] = "005930"

    result = validate_report(analysis_data, valid_report)

    assert result["passed"] is True
