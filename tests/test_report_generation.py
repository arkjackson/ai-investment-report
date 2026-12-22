from unittest.mock import Mock

import pytest

from app.pipeline import report_generation
from app.pipeline.report_generation import (
    generate_validated_report,
    ReportValidationError
)


@pytest.fixture
def analysis_data():

    return {
        "summary": {
            "daily_return_pct": -1.0,
            "excess_return_pp": -0.5
        },
        "holdings": [
            {
                "stock_code": "005930",
                "contribution_pp": -1.0
            }
        ]
    }


def make_report(valid: bool = True) -> dict:

    return {
        "report": {
            "executive_summary": "포트폴리오 하락",
            "market_analysis": "시장 동향",
            "portfolio_analysis": "벤치마크 대비 부진",
            "performance_drivers": ["삼성전자 하락"],
            "risk_factors": ["집중 위험"],
            "monitoring_points": ["주가 변화 확인"],
            "data_limitations": ["뉴스 데이터 없음"],
            "news_insights": [],
            "financial_claims": {
                "portfolio_direction": "negative",
                "benchmark_relation": "underperform",
                "top_positive_contributor_code": (
                    None if valid else "005930"
                ),
                "top_negative_contributor_code": "005930",
                "mentioned_stock_codes": ["005930"]
            }
        },
        "metadata": {
            "total_tokens": 100
        }
    }


def test_success_on_first_attempt(
    monkeypatch,
    analysis_data,
    tmp_path
):

    generator = Mock(return_value=make_report())

    monkeypatch.setattr(
        report_generation,
        "generate_report",
        generator
    )

    result = generate_validated_report(
        analysis_data,
        tmp_path
    )

    assert result["validation"]["passed"] is True

    assert result["metadata"]["generation_attempts"] == 1

    generator.assert_called_once_with(
        analysis_data,
        validation_feedback=None
    )

    assert (
        tmp_path / "attempts/01/response.json"
    ).exists()


def test_retry_with_validation_feedback(
    monkeypatch,
    analysis_data,
    tmp_path
):

    generator = Mock(
        side_effect=[
            make_report(valid=False),
            make_report(valid=True)
        ]
    )

    monkeypatch.setattr(
        report_generation,
        "generate_report",
        generator
    )

    result = generate_validated_report(
        analysis_data,
        tmp_path
    )

    assert result["validation"]["passed"] is True

    assert generator.call_count == 2

    assert result["metadata"]["generation_attempts"] == 2

    second_call = generator.call_args_list[1]

    assert second_call.args[0] is analysis_data

    feedback = second_call.kwargs["validation_feedback"]

    assert len(feedback) == 1

    assert feedback[0]["name"] == (
        "top_positive_contributor"
    )

    assert (
        tmp_path / "attempts/01/validation.json"
    ).exists()

    assert (
        tmp_path / "attempts/02/validation.json"
    ).exists()


def test_failure_after_max_attempts(
    monkeypatch,
    analysis_data,
    tmp_path
):

    generator = Mock(
        side_effect=[
            make_report(valid=False),
            make_report(valid=False)
        ]
    )

    monkeypatch.setattr(
        report_generation,
        "generate_report",
        generator
    )

    with pytest.raises(ReportValidationError):

        generate_validated_report(
            analysis_data,
            tmp_path
        )

    assert generator.call_count == 2

    assert (tmp_path / "rejected.json").exists()

    assert (tmp_path / "validation.json").exists()

    assert not (tmp_path / "report.json").exists()


def test_api_error_is_not_validation_retry(
    monkeypatch,
    analysis_data,
    tmp_path
):

    generator = Mock(
        side_effect=RuntimeError("API request failed.")
    )

    monkeypatch.setattr(
        report_generation,
        "generate_report",
        generator
    )

    with pytest.raises(RuntimeError, match="API request failed"):

        generate_validated_report(
            analysis_data,
            tmp_path
        )

    assert generator.call_count == 1