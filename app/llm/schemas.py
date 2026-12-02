from pydantic import BaseModel, Field

class DailyReportAnalysis(BaseModel):
    """LLM이 생성하는 일일 운용보고서 분석 결과."""

    executive_summary: str = Field(description="일일 운용 성과에 대한 핵심 요약")

    market_analysis: str = Field(description="주요 시장 지수의 움직임에 대한 분석")

    portfolio_analysis: str = Field(description="포트폴리오 운용 성과 및 벤치마크 비교 분석")

    performance_drivers: list[str] = Field(description="주요 수익 및 손실 기여 요인")

    risk_factors: list[str] = Field(description="현재 데이터에서 확인 가능한 위험 요인")

    monitoring_points: list[str] = Field(description="다음 거래일에 확인해야 할 주요 항목")

    data_limitations: list[str] = Field(description="입력 데이터의 한계 및 분석 시 유의사항")