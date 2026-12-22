from typing import Annotated, Literal, Final

from pydantic import BaseModel, Field

StockCode = Annotated[str, Field(pattern=r"^[0-9]{6}$")]


class FinancialClaims(BaseModel):
    """LLM이 입력 데이터를 기반으로 내린 금융 판단 검증"""

    portfolio_direction: Literal["positive", "negative", "neutral"] = Field(description="포트폴리오 일일 수익률의 방향")

    benchmark_relation: Literal["outperform", "underperform", "equal"] = Field(description="벤치마크 대비 포트폴리오 성과")

    top_positive_contributor_code: StockCode | None = Field(description="최대 양의 수익률 기여 종목 코드. 없으면 null")

    top_negative_contributor_code: StockCode | None = Field(description="최대 음의 수익률 기여 종목 코드. 없으면 null")

    mentioned_stock_codes: list[StockCode] = Field(
        description=(
            "분석 문장에서 언급한 모든 종목의 종목 코드. "
            "언급한 종목이 없으면 빈 리스트를 반환한다."
        )
    )


class NewsInsight(BaseModel):
    """뉴스를 근거로 작성한 분석 결과."""

    topic: str = Field(description="뉴스의 주요 주제")

    summary: str = Field(description="뉴스 제목과 제공된 관련 텍스트에 근거한 요약")

    potential_impact: str = Field(description="포트폴리오에 미칠 수 있는 잠재적 영향")

    related_stock_codes: list[StockCode] = Field(
        description="관련 보유 종목의 6자리 코드. 시장 전반 뉴스에 관련 종목이 없으면 빈 배열을 사용한다."
    )

    source_news_ids: list[str] = Field(description="분석에 사용한 뉴스 ID 목록")


class DailyReportAnalysis(BaseModel):
    """LLM이 생성하는 일일 운용보고서 분석 결과."""

    executive_summary: str = Field(description="일일 운용 성과에 대한 핵심 요약")

    market_analysis: str = Field(description="주요 시장 지수의 움직임에 대한 분석")

    portfolio_analysis: str = Field(description="포트폴리오 운용 성과 및 벤치마크 비교 분석")

    performance_drivers: list[str] = Field(description="주요 수익 및 손실 기여 요인")

    risk_factors: list[str] = Field(description="현재 데이터에서 확인 가능한 위험 요인")

    monitoring_points: list[str] = Field(description="다음 거래일에 확인해야 할 주요 항목")

    data_limitations: list[str] = Field(description="입력 데이터의 한계 및 분석 시 유의사항")

    financial_claims: FinancialClaims = Field(description="정합성 검증을 위한 구조화된 금융 판단")

    news_insights: list[NewsInsight] = Field(description="입력 뉴스에 근거한 주요 이슈 분석")