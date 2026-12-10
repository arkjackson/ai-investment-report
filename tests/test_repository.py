
import os

from pathlib import Path
from uuid import uuid4

import pytest

from sqlalchemy.exc import IntegrityError

from app.database.connection import (
    get_engine,
    create_session_factory
)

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
    to_datetime
)

from app.database.repository import save_completed_run

from scripts.import_report_run import load_run_data


@pytest.fixture
def session_factory():

    run_dir = os.getenv("TEST_REPORT_RUN_DIR")

    if not run_dir:
        pytest.skip(
            "TEST_REPORT_RUN_DIR is not configured."
        )

    engine = get_engine()

    try:

        yield create_session_factory(engine)

    finally:

        engine.dispose()


@pytest.fixture
def run_data():

    run_dir = os.getenv("TEST_REPORT_RUN_DIR")

    if not run_dir:
        pytest.skip(
            "TEST_REPORT_RUN_DIR is not configured."
        )

    data = load_run_data(Path(run_dir))

    # 기존 보고서와 충돌하지 않도록 신규 테스트 ID 사용
    data["status"]["run_id"] = uuid4().hex

    return data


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
