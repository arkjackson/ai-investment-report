from contextlib import asynccontextmanager
from datetime import date

from app.database.connection import (
    get_engine,
    create_session_factory
)

from fastapi import (
    FastAPI,
    APIRouter,
    HTTPException,
    Query
)
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import queries

from app.api.dependencies import DBSession

from app.api.schemas import (
    Mode,
    RunStatus,
    PortfolioResponse,
    ReportRunResponse,
    ReportResponse,
    PerformanceResponse
)


router = APIRouter()

# 1. 서버 및 데이터베이스 상태 확인
@router.get("/health", tags=["System"])
def health_check(db: DBSession):
    try:
        db.execute(text("SELECT 1")).scalar_one()

    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503,
            detail="Database is unavailable."
        ) from error

    return {
        "status": "ok",
        "database": "connected"
    }

# 2. 포트폴리오 목록 조회
@router.get(
    "/portfolios",
    response_model=list[PortfolioResponse],
    tags=["Portfolio"]
)
def list_portfolios(db: DBSession):

    return queries.list_portfolios(db)

# 3. 보고서 실행 이력 조회
@router.get(
    "/runs",
    response_model=list[ReportRunResponse],
    tags=["Report Runs"]
)
def list_runs(
    db: DBSession,
    mode: Mode = "live",
    status: RunStatus | None = None,
    portfolio_id: str | None = None,
    report_date: date | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0)
):
    return queries.list_runs(
        session=db,
        mode=mode,
        status=status,
        portfolio_id=portfolio_id,
        report_date=report_date,
        limit=limit,
        offset=offset
    )

# 4. 개별 실행 상세 조회
@router.get(
    "/runs/{run_id}",
    response_model=ReportRunResponse,
    tags=["Report Runs"]
)
def get_run(run_id: str, db: DBSession):
    run = queries.get_run(db, run_id)

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="Report run not found."
        )

    return run

# 5. LLM 운용보고서 조회
@router.get(
    "/reports/{run_id}",
    response_model=ReportResponse,
    tags=["Reports"]
)
def get_report(run_id: str, db: DBSession):

    report = queries.get_report(db, run_id)

    if report is None:
        raise HTTPException(
            status_code=404,
            detail="Completed report not found."
        )

    return report

# 6. 날짜별 포트폴리오 운용 성과 조회
@router.get(
    "/portfolios/{portfolio_id}/performance",
    response_model=list[PerformanceResponse],
    tags=["Portfolio"]
)
def get_performance(
    portfolio_id: str,
    db: DBSession,
    mode: Mode = "live",
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = Query(default=365, ge=1, le=1000)
):

    if (
        start_date is not None
        and end_date is not None
        and start_date > end_date
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid date range."
        )

    portfolio = queries.get_portfolio(db, portfolio_id)

    if portfolio is None:
        raise HTTPException(
            status_code=404,
            detail="Portfolio not found."
        )

    return queries.get_performance(
        session=db,
        portfolio_id=portfolio_id,
        mode=mode,
        start_date=start_date,
        end_date=end_date,
        limit=limit
    )



# 7. FastAPI 애플리케이션 생성
def create_app(session_factory=None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = None
        try:
            if session_factory is None:
                engine = get_engine()
                app.state.session_factory = (create_session_factory(engine))

            else:
                # 테스트용 Session Factory
                app.state.session_factory = (session_factory)

            yield

        finally:
            if engine is not None:
                engine.dispose()

    application = FastAPI(
        title="AI Daily Investment Report API",
        description=(
            "Financial market data, portfolio performance "
            "and AI-generated investment reports."
        ),
        version="0.1.0",
        lifespan=lifespan
    )

    application.include_router(router)

    return application

app = create_app()