import os
import streamlit as st
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd

from dotenv import load_dotenv

from dashboard.api_client import (
    APIClientError,
    get_json
)

BASE_DIR = Path(__file__).resolve().parents[1]

load_dotenv(BASE_DIR / ".env")

API_BASE_URL = os.getenv(
    "API_BASE_URL",
    "http://127.0.0.1:8000"
)

COMPLETED_STATUS = "validated_pending_review"

STATUS_LABELS = {
    "running": "진행 중",
    "validated_pending_review": "자동 검증 통과",
    "failed": "실패"
}

st.set_page_config(
    page_title="AI Investment Dashboard",
    page_icon="📊",
    layout="wide"
)

# 1. API 응답 캐싱
@st.cache_data(ttl=30, show_spinner=False)
def fetch_data(base_url: str, path: str, params: dict | None = None):
    return get_json(base_url, path, params)

def fetch(path: str, params: dict | None = None):
    return fetch_data(API_BASE_URL, path, params)

# 2. 금융 수치 표시 함수

def format_money(value) -> str:
    return f"{Decimal(str(value)):,.0f}원"


def format_pct(value) -> str:
    return f"{Decimal(str(value)):+.2f}%"


def format_pp(value) -> str:
    return f"{Decimal(str(value)):+.2f}%p"


# 3. 포트폴리오 선택
def select_portfolio(mode: str):
    portfolios = fetch("/portfolios")

    preferred_id = (
        "PF001" if mode == "sample" else "PF002"
    )

    if not portfolios:
        st.warning("저장된 포트폴리오가 없습니다.")
        st.stop()

    portfolio_map = {p["portfolio_id"]: p for p in portfolios}

    portfolio_ids = list(portfolio_map)

    default_index = (portfolio_ids.index(preferred_id) if preferred_id in portfolio_ids else 0)

    selected_id = st.sidebar.selectbox(
        "포트폴리오",
        portfolio_ids,
        index=default_index,
        format_func=lambda pid: (
            f"{portfolio_map[pid]['portfolio_name']} ({pid})"
        ),
        key=f"portfolio_{mode}"
    )

    return portfolio_map[selected_id]



# 4. 운용 성과 화면
def render_performance(mode: str):
    portfolio = select_portfolio(mode)

    portfolio_id = portfolio["portfolio_id"]

    st.header("운용 성과")

    st.caption(
        f"{portfolio['portfolio_name']} | 벤치마크: {portfolio['benchmark']}"
    )

    params = {
        "mode": mode,
        "limit": 365
    }

    if st.checkbox("조회 기간 지정"):
        today = datetime.now(ZoneInfo("Asia/Seoul")).date()

        col1, col2 = st.columns(2)

        start_date = col1.date_input("시작일", today - timedelta(days=30))

        end_date = col2.date_input("종료일", today)

        if start_date > end_date:
            st.error("조회 기간을 확인하세요.")
            return

        params.update({
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat()
        })

    performance = fetch(f"/portfolios/{portfolio_id}/performance", params)

    if not performance:
        st.info("선택한 모드와 기간에 저장된 운용 성과가 없습니다.")
        return

    # 최신 거래일의 운용 성과
    latest = performance[-1]

    st.caption(f"최종 평가 기준일: {latest['report_date']}")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "총 평가금액",
        format_money(latest["current_total_value"])
    )

    col2.metric(
        "일일 수익률",
        format_pct(latest["daily_return_pct"])
    )

    col3.metric(
        "누적 수익률",
        format_pct(latest["cumulative_return_pct"])
    )

    col4.metric(
        "일일 초과수익률",
        format_pp(latest["excess_return_pp"])
    )

    # 차트용 DataFrame
    df = pd.DataFrame(performance)

    df["report_date"] = pd.to_datetime(df["report_date"])

    df = df.sort_values("report_date")

    numeric_columns = [
        "current_total_value",
        "cash",
        "daily_pnl",
        "daily_return_pct",
        "cumulative_return_pct",
        "benchmark_return_pct",
        "excess_return_pp"
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(df[column], errors="raise")

    st.subheader("포트폴리오 평가금액 추이")

    st.line_chart(
        df,
        x="report_date",
        y="current_total_value"
    )

    left, right = st.columns(2)

    with left:

        st.subheader("누적 수익률 (%)")

        st.line_chart(
            df,
            x="report_date",
            y="cumulative_return_pct"
        )

    with right:

        st.subheader("일별 수익률 비교 (%)")

        chart_df = df.rename(columns={
            "daily_return_pct": "포트폴리오",
            "benchmark_return_pct": portfolio["benchmark"]
        })

        st.line_chart(
            chart_df,
            x="report_date",
            y=[
                "포트폴리오",
                portfolio["benchmark"]
            ]
        )

    st.subheader("일별 초과수익률 (%p)")

    st.bar_chart(
        df,
        x="report_date",
        y="excess_return_pp"
    )

    st.subheader("일별 운용 성과")

    # 원본 Decimal 문자열을 이용해 표시
    table = pd.DataFrame([
        {
            "기준일": row["report_date"],
            "평가금액": format_money(row["current_total_value"]),
            "일일 손익": format_money(row["daily_pnl"]),
            "일일 수익률": format_pct(row["daily_return_pct"]),
            "누적 수익률": format_pct(row["cumulative_return_pct"]),
            "초과수익률": format_pp(row["excess_return_pp"])
        }
        for row in reversed(performance)
    ])

    st.dataframe(
        table,
        hide_index=True
    )

# 5. 일일 운용보고서 화면

def render_reports(mode: str):
    portfolio = select_portfolio(mode)

    st.header("일일 운용보고서")

    runs = fetch(
        "/runs",
        {
            "mode": mode,
            "portfolio_id": portfolio["portfolio_id"],
            "status": COMPLETED_STATUS,
            "limit": 50
        }
    )

    if not runs:
        st.info("조회 가능한 보고서가 없습니다.")
        return

    run_map = {
        run["run_id"]: run
        for run in runs
    }

    st.caption("최근 자동 검증을 통과한 실행 50건")

    selected_run_id = st.selectbox(
        "보고서 선택",
        list(run_map),
        format_func=lambda rid: (
            f"{run_map[rid]['report_date']} | {rid[:8]}"
        )
    )

    report = fetch(
        f"/reports/{selected_run_id}"
    )

    metadata = report["generation_metadata"]

    validation = report["validation_result"]

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "LLM 모델",
        metadata.get("model", "-")
    )

    col2.metric(
        "생성 소요시간",
        f"{metadata.get('generation_time_seconds', '-')}초"
    )

    col3.metric(
        "자동 검증",
        f"{validation.get('passed_checks', 0)}/"
        f"{validation.get('total_checks', 0)}"
    )

    st.info(
        "자동 검증을 통과한 모의 운용보고서입니다. "
        "자연어 분석 내용은 별도 검토가 필요합니다."
    )

    report_date = run_map[selected_run_id]["report_date"]

    st.download_button(
        label="보고서 다운로드 (.md)",
        data=report["content_md"],
        file_name=(
            f"report_{report_date}_"
            f"{selected_run_id[:8]}.md"
        ),
        mime="text/markdown"
    )

    st.divider()

    st.markdown(
        report["content_md"],
        unsafe_allow_html=False
    )

    with st.expander("보고서 자동 검증 상세"):
        checks = validation.get("checks", [])

        if checks:
            st.dataframe(pd.DataFrame(checks), hide_index=True)

    with st.expander("LLM 생성 메타데이터"):
        st.json(metadata)

# 6. 시스템 모니터링 화면

def render_monitoring(mode: str):
    st.header("시스템 모니터링")

    status = st.selectbox(
        "실행 상태",
        [
            "all",
            "running",
            COMPLETED_STATUS,
            "failed"
        ],
        format_func=lambda value: (
            "전체" if value == "all"
            else STATUS_LABELS[value]
        )
    )

    page = st.number_input(
        "페이지",
        min_value=1,
        value=1,
        step=1
    )

    page_size = 50

    params = {
        "mode": mode,
        "limit": page_size,
        "offset": (page - 1) * page_size
    }

    if status != "all":
        params["status"] = status

    runs = fetch("/runs", params)

    if not runs:
        st.info("해당 조건의 실행 이력이 없습니다.")
        return

    df = pd.DataFrame(runs)

    st.caption("현재 조회 페이지 기준 실행 현황")

    col1, col2, col3 = st.columns(3)

    col1.metric("조회 건수", len(df))

    col2.metric(
        "자동 검증 통과",
        int((df["status"] == COMPLETED_STATUS).sum())
    )

    col3.metric(
        "실패",
        int((df["status"] == "failed").sum())
    )

    # 시각 변환 및 실행 소요시간 계산
    started = pd.to_datetime(df["started_at"], utc=True)

    finished = pd.to_datetime(df["finished_at"], utc=True)

    df["elapsed_seconds"] = (finished - started).dt.total_seconds().round(2)

    df["started_at"] = (started.dt.tz_convert("Asia/Seoul").dt.strftime("%Y-%m-%d %H:%M:%S"))

    df["finished_at"] = (finished.dt.tz_convert("Asia/Seoul").dt.strftime("%Y-%m-%d %H:%M:%S"))

    df["status"] = df["status"].map(STATUS_LABELS)

    display_columns = [
        "run_id",
        "portfolio_id",
        "report_date",
        "status",
        "started_at",
        "finished_at",
        "elapsed_seconds",
        "error_type"
    ]

    st.dataframe(
        df[display_columns],
        hide_index=True
    )

    completed = df[df["elapsed_seconds"].notna() & (df["status"] == "자동 검증 통과")]

    if not completed.empty:
        st.metric(
            "조회된 성공 실행의 평균 소요시간",
            f"{completed['elapsed_seconds'].mean():.2f}초"
        )



def main():
    st.sidebar.title("AI Investment Report")

    mode = st.sidebar.radio(
        "데이터 모드",
        ["live", "sample"],
        format_func=lambda value: (
            "실제 시세 기반 모의 운용"
            if value == "live"
            else "테스트 데이터"
        )
    )

    page = st.sidebar.radio(
        "메뉴",
        ["운용 성과", "일일 운용보고서", "시스템 모니터링"]
    )

    if st.sidebar.button("데이터 새로고침"):
        fetch_data.clear()

    try:
        health = fetch("/health")

        if health.get("status") != "ok":
            st.error("백엔드 상태를 확인하세요.")
            return

        st.sidebar.success("API / DB 연결 정상")

        if mode == "sample":
            st.warning("테스트용 가상 시장 데이터를 조회하고 있습니다.")

        else:
            st.caption("실제 시장 데이터 기반 모의 포트폴리오")

        if page == "운용 성과":
            render_performance(mode)

        elif page == "일일 운용보고서":
            render_reports(mode)

        else:
            render_monitoring(mode)

    except APIClientError as error:

        st.error(str(error))




if __name__ == "__main__":
    main()