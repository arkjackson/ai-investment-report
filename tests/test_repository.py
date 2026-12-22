import os

from datetime import datetime, timezone
from uuid import uuid4

import pytest

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

import main as pipeline_main

from app.database.connection import create_session_factory

from app.database.models import (
    ReportRun,
    PortfolioHolding,
    DailyValuation,
    Report
)

from app.database.repository import (
    create_running_run,
    mark_run_failed,
    to_date,
    to_datetime,
    save_completed_run
)

from app.pipeline import report_generation
from app.pipeline.run_artifacts import load_run_data


@pytest.fixture(scope="session")
def session_factory():

    test_database_url = os.getenv("TEST_DATABASE_URL")

    if not test_database_url:

        if os.getenv("CI") == "true":
            pytest.fail(
                "TEST_DATABASE_URL is required in CI."
            )

        pytest.skip(
            "TEST_DATABASE_URL is not configured."
        )

    url = make_url(test_database_url)

    # 운영 DB에 대한 테스트 실행 방지
    if (
        url.get_backend_name() != "postgresql"
        or url.database != "investment_report_test"
    ):
        pytest.fail(
            "Repository tests require a dedicated test database."
        )

    engine = create_engine(
        url,
        pool_pre_ping=True
    )

    try:
        yield create_session_factory(engine)

    finally:
        engine.dispose()


@pytest.fixture
def run_data(monkeypatch, tmp_path):

    # 실제 outputs 디렉터리 대신 테스트 임시 경로 사용
    monkeypatch.setattr(
        pipeline_main,
        "OUTPUT_DIR",
        tmp_path
    )

    # OpenAI API 호출을 Mock 응답으로 대체
    monkeypatch.setattr(
        report_generation,
        "generate_report",
        fake_generate_report
    )

    report_path = pipeline_main.generate_report_run(
        mode="sample",
        requested_date=None,
        run_id=uuid4().hex,
        started_at=datetime.now(timezone.utc)
    )

    return load_run_data(report_path.parent)


# 1. 정상 저장 테스트

def test_save_completed_run(
    session_factory,
    run_data
):

    run_id = run_data["status"]["run_id"]

    with session_factory() as session:

        try:

            inserted = save_completed_run(
                session,
                **run_data
            )

            assert inserted is True

            assert session.get(
                ReportRun, run_id
            ) is not None

            assert session.get(
                DailyValuation, run_id
            ) is not None

            assert session.get(
                Report, run_id
            ) is not None

            stock_code = run_data["portfolio"][
                "holdings"
            ][0]["stock_code"]

            assert session.get(
                PortfolioHolding,
                (run_id, stock_code)
            ) is not None

        finally:

            session.rollback()


# 2. 중복 저장 방지 테스트

def test_duplicate_run(
    session_factory,
    run_data
):

    with session_factory() as session:

        try:

            first = save_completed_run(
                session,
                **run_data
            )

            second = save_completed_run(
                session,
                **run_data
            )

            assert first is True
            assert second is False

        finally:

            session.rollback()


# 3. 저장 오류 발생 시 트랜잭션 롤백 테스트

def test_transaction_rollback(
    session_factory,
    run_data
):

    run_id = run_data["status"]["run_id"]

    # DB CHECK 제약조건 위반 유도
    run_data["portfolio"]["holdings"][0][
        "quantity"
    ] = -100

    with pytest.raises(IntegrityError):

        with session_factory.begin() as session:

            save_completed_run(
                session,
                **run_data
            )

    # 새로운 Session에서 실제 DB 저장 여부 확인
    with session_factory() as session:

        assert session.get(
            ReportRun, run_id
        ) is None

        assert session.get(
            DailyValuation, run_id
        ) is None

        assert session.get(
            Report, run_id
        ) is None


def test_finalize_running_run(
    session_factory,
    run_data
):

    status = run_data["status"]

    run_id = status["run_id"]

    with session_factory() as session:

        try:

            create_running_run(
                session=session,
                run_id=run_id,
                mode=status["mode"],
                report_date=to_date(
                    status["report_date"]
                ),
                started_at=to_datetime(
                    status["started_at"]
                )
            )

            run = session.get(
                ReportRun, run_id
            )

            assert run.status == "running"

            inserted = save_completed_run(
                session,
                **run_data,
                finalize_running=True
            )

            assert inserted is True

            assert run.status == (
                "validated_pending_review"
            )

            assert session.get(
                Report, run_id
            ) is not None

            # 완료된 실행을 실패 상태로 변경하면 안 됨
            updated = mark_run_failed(
                session,
                run_id,
                "Generation:RuntimeError"
            )

            assert updated is False

        finally:

            session.rollback()


def test_failed_run_status(
    session_factory,
    run_data
):

    status = run_data["status"]

    run_id = status["run_id"]

    # Transaction 1: 실행 시작 확정
    with session_factory.begin() as session:

        create_running_run(
            session=session,
            run_id=run_id,
            mode=status["mode"],
            report_date=to_date(
                status["report_date"]
            ),
            started_at=to_datetime(
                status["started_at"]
            )
        )

    try:

        # CHECK 제약조건 위반 유도
        run_data["portfolio"]["holdings"][0][
            "quantity"
        ] = -100

        # Transaction 2: 최종 저장 실패
        with pytest.raises(IntegrityError):

            with session_factory.begin() as session:

                save_completed_run(
                    session,
                    **run_data,
                    finalize_running=True
                )

        # 최종 저장 트랜잭션 롤백 확인
        with session_factory() as session:

            run = session.get(
                ReportRun, run_id
            )

            assert run.status == "running"

            assert session.get(
                Report, run_id
            ) is None

            assert session.get(
                DailyValuation, run_id
            ) is None

        # Transaction 3: 실패 상태 기록
        with session_factory.begin() as session:

            updated = mark_run_failed(
                session,
                run_id,
                "Persistence:IntegrityError"
            )

            assert updated is True

        with session_factory() as session:

            run = session.get(
                ReportRun, run_id
            )

            assert run.status == "failed"

            assert run.error_type == (
                "Persistence:IntegrityError"
            )

            assert run.finished_at is not None

    finally:

        # 테스트용 실행 이력만 삭제
        with session_factory.begin() as session:

            run = session.get(
                ReportRun, run_id
            )

            if run is not None:
                session.delete(run)

def fake_generate_report(
    analysis_data: dict,
    *,
    validation_feedback=None
) -> dict:
    """외부 API 호출 없이 검증 가능한 샘플 보고서 반환."""

    return {
        "report": {
            "executive_summary": "모의 포트폴리오 상승",
            "market_analysis": "국내 시장 동향 분석",
            "portfolio_analysis": "벤치마크 대비 초과수익",
            "performance_drivers": [
                "SK하이닉스 상승",
                "NAVER 하락"
            ],
            "risk_factors": [
                "반도체 업종 집중 위험"
            ],
            "monitoring_points": [
                "시장 변동성 확인"
            ],
            "data_limitations": [
                "가상의 시장 및 뉴스 데이터"
            ],
            "financial_claims": {
                "portfolio_direction": "positive",
                "benchmark_relation": "outperform",
                "top_positive_contributor_code": "000660",
                "top_negative_contributor_code": "035420",
                "mentioned_stock_codes": [
                    "005930",
                    "000660",
                    "035420"
                ]
            },
            "news_insights": [
                {
                    "topic": "반도체 설비 투자",
                    "summary": "가상의 신규 설비 투자 계획",
                    "potential_impact": "반도체 업종에 영향 가능",
                    "related_stock_codes": [
                        "005930",
                        "000660"
                    ],
                    "source_news_ids": [
                        "sample_news_001"
                    ]
                }
            ]
        },
        "metadata": {
            "model": "mock-model",
            "response_id": "mock-response",
            "generation_time_seconds": 0.0,
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0
        }
    }