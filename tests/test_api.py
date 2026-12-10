
from contextlib import contextmanager
from unittest.mock import MagicMock

import pytest

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.api.main import create_app
from app.database import queries

@pytest.fixture
def db():
    return MagicMock()

@pytest.fixture
def client(db):
    @contextmanager
    def session_factory():
        yield db

    app = create_app(session_factory=session_factory)

    with TestClient(app) as test_client:
        yield test_client

# 1. 서버 상태 확인
def test_health(client, db):
    db.execute.return_value.scalar_one.return_value = 1

    response = client.get("/health")

    assert response.status_code == 200

    assert response.json() == {
        "status": "ok",
        "database": "connected"
    }

# 2. 데이터베이스 장애 처리
def test_database_unavailable(client, db):

    db.execute.side_effect = OperationalError(
        "SELECT 1",
        {},
        Exception("Database unavailable")
    )

    response = client.get("/health")

    assert response.status_code == 503

# 3. 포트폴리오 목록 조회
def test_list_portfolios(client, monkeypatch):
    monkeypatch.setattr(
        queries,
        "list_portfolios",
        lambda session: [{
            "portfolio_id": "PF002",
            "portfolio_name": "Test Portfolio",
            "currency": "KRW",
            "initial_capital": "100000000.00",
            "initialization_date": "2026-12-01",
            "benchmark": "KOSPI",
            "is_simulated": True
        }]
    )

    response = client.get("/portfolios")

    assert response.status_code == 200

    assert response.json()[0]["portfolio_id"] == "PF002"

    assert response.json()[0]["initial_capital"] == (
        "100000000.00"
    )

# 4. 실행 이력 필터 및 페이지네이션 검증
def test_list_runs(client, monkeypatch):
    mock_query = MagicMock(return_value=[])

    monkeypatch.setattr(
        queries,
        "list_runs",
        mock_query
    )

    response = client.get("/runs?mode=sample&limit=10&offset=20")

    assert response.status_code == 200
    assert response.json() == []

    kwargs = mock_query.call_args.kwargs

    assert kwargs["mode"] == "sample"
    assert kwargs["limit"] == 10
    assert kwargs["offset"] == 20

# 5. 잘못된 API 파라미터 검증
@pytest.mark.parametrize(
    "url",
    [
        "/runs?mode=unknown",
        "/runs?limit=0",
        "/runs?limit=101",
        "/runs?offset=-1",
        "/runs?report_date=invalid"
    ]
)
def test_invalid_query_parameters(client, url):
    response = client.get(url)

    assert response.status_code == 422

# 6. 존재하지 않는 실행 조회
def test_run_not_found(client, monkeypatch):

    monkeypatch.setattr(
        queries,
        "get_run",
        lambda session, run_id: None
    )

    response = client.get("/runs/nonexistent_run")

    assert response.status_code == 404

# 7. 존재하지 않는 보고서 조회
def test_report_not_found(client, monkeypatch):
    monkeypatch.setattr(
        queries,
        "get_report",
        lambda session, run_id: None
    )

    response = client.get("/reports/nonexistent_run")

    assert response.status_code == 404

# 8. 잘못된 날짜 범위 검증
def test_invalid_date_range(client):

    response = client.get(
        "/portfolios/PF002/performance",
        params={
            "start_date": "2026-12-09",
            "end_date": "2026-12-01"
        }
    )

    assert response.status_code == 400

# 9. 운용 성과 데이터 조회
def test_get_performance(client, monkeypatch):

    monkeypatch.setattr(
        queries,
        "get_portfolio",
        lambda session, portfolio_id: object()
    )

    monkeypatch.setattr(
        queries,
        "get_performance",
        lambda **kwargs: [{
            "run_id": "test_run",
            "report_date": "2026-12-02",
            "current_total_value": "101200000.00",
            "cash": "10000000.00",
            "daily_pnl": "1200000.00",
            "daily_return_pct": "1.20000000",
            "cumulative_return_pct": "1.20000000",
            "benchmark_return_pct": "0.80000000",
            "excess_return_pp": "0.40000000"
        }]
    )

    response = client.get("/portfolios/PF002/performance")

    assert response.status_code == 200

    result = response.json()[0]

    assert result["report_date"] == "2026-12-02"

    assert result["current_total_value"] == "101200000.00"
