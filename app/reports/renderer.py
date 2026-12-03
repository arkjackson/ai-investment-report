
def render_news_section(analysis_data: dict, generated_report: dict) -> list[str]:

    news_data = analysis_data["news_data"]

    insights = generated_report["report"]["news_insights"]

    status = news_data.get("status", "success")

    articles = {article["news_id"]: article for article in news_data["articles"]}

    status_labels = {
        "success": "정상 수집",
        "partial": "부분 수집",
        "empty": "유효 기사 없음",
        "failed": "수집 실패"
    }

    lines = [
        "",
        "## 주요 금융 뉴스 및 관련 이슈",
        "",
        f"- 데이터 출처: {news_data['provider']}",
        f"- 수집 상태: {status_labels[status]}",
        f"- 수집 기사 수: {news_data['article_count']}",
        "- 분석 범위: 뉴스 제목 및 검색 결과 텍스트",
        ""
    ]

    if status in {"partial", "failed"}:
        failed_targets = news_data.get("failed_targets", [])

        lines.append("- 뉴스 수집 실패 대상: " + ", ".join(failed_targets))

        lines.append("")

    if status == "failed":
        lines.append(
            "뉴스 API 수집 실패로 뉴스 기반 분석은 "
            "수행하지 않았습니다."
        )

        return lines

    if not insights:
        lines.append(
            "확보된 데이터에서 보고서에 활용할 "
            "주요 뉴스 분석 결과가 없습니다."
        )

        return lines

    for index, insight in enumerate(insights, 1):
        lines.extend([
            "",
            f"### {index}. {insight['topic']}",
            "",
            f"- 주요 내용: {insight['summary']}",
            (
                "- 잠재적 영향: "
                + insight["potential_impact"]
            ),
            "",
            "**참고 기사**"
        ])

        for news_id in insight["source_news_ids"]:
            article = articles[news_id]

            title = article["title"]

            title = title.replace("[", "\\[")
            title = title.replace("]", "\\]")

            url = article["url"]

            safe_url = (
                url.replace(" ", "%20")
                .replace("(", "%28")
                .replace(")", "%29")
            )

            lines.append(f"- [{title}]({safe_url})")

            published_at = article.get("published_at")

            if published_at:
                lines.append(
                    f"  - 발행·갱신 추정 시각: "
                    f"{published_at}"
                )

    lines.extend([
        "",
        "뉴스와 주가 움직임의 인과관계는 "
        "확인된 사실이 아닐 수 있습니다."
    ])

    if news_data["provider"] == "Tavily":
        lines.extend([
            "",
            "- 검색 데이터 공급원: "
            "[Tavily](https://www.tavily.com/)",
            "- 기사 시각은 공급원의 추정값이며 "
            "최초 발행 시각과 다를 수 있습니다."
        ])

    return lines



def render_report(analysis_data: dict, generated_report: dict) -> str:
    """정량 데이터와 LLM 분석 결과를 Markdown으로 변환"""

    context = analysis_data["data_context"]

    market_description = (
        "가상 시장 데이터"
        if context["market_is_simulated"]
        else "실제 시장 데이터"
    )

    disclaimer = (
        f"> {market_description}를 기반으로 한 "
        "모의 포트폴리오 운용보고서입니다. "
        "실제 투자 실적이 아니며 자연어 분석에 대한 "
        "검토가 필요합니다."
    )

    summary = analysis_data["summary"]
    holdings = analysis_data["holdings"]
    report = generated_report["report"]
    metadata = generated_report["metadata"]

    lines = [
        "# 일일 운용보고서",
        "",
        disclaimer,
        "",
        f"- 기준일: {analysis_data['report_date']}",
        f"- 포트폴리오: {analysis_data['portfolio_name']}",
        f"- 벤치마크: {summary['benchmark']}",
        f"- 실행 모드: {context['mode']}",
        f"- 시장 데이터 출처: {context['market_data_source']}",
        f"- 포트폴리오 유형: 모의 운용",
        "",
        "## 1. 핵심 요약",
        "",
        report["executive_summary"],
        "",
        "## 2. 시장 동향",
        "",
        "| 지수 | 당일 종가 | 일일 수익률 |",
        "|---|---:|---:|"
    ]

    for name, index in analysis_data["market"].items():
        lines.append(
            f"| {name} "
            f"| {index['close']:,.2f} "
            f"| {index['daily_return_pct']:+.2f}% |"
        )

    lines.extend([
        "",
        report["market_analysis"],
        "",
        "## 3. 포트폴리오 운용 성과",
        "",
        "| 항목 | 결과 |",
        "|---|---:|",
        f"| 총 평가금액 | {summary['current_total_value']:,.0f}원 |",
        f"| 일일 평가손익 | {summary['daily_pnl']:+,.0f}원 |",
        f"| 일일 수익률 | {summary['daily_return_pct']:+.2f}% |",
        f"| 누적 수익률 | {summary['cumulative_return_pct']:+.2f}% |",
        f"| 벤치마크 수익률 | {summary['benchmark_return_pct']:+.2f}% |",
        f"| 초과수익률 | {summary['excess_return_pp']:+.2f}%p |",
        f"| 현금 비중 | {summary['cash_weight_pct']:.2f}% |",
        "",
        report["portfolio_analysis"],
        "",
        "## 4. 종목별 성과 및 수익률 기여도",
        "",
        "| 종목 | 평가금액 | 투자 비중 | 일일 수익률 | 기여도 |",
        "|---|---:|---:|---:|---:|"
    ])

    sorted_holdings = sorted(
        holdings,
        key=lambda holding: holding["contribution_pp"],
        reverse=True
    )

    for holding in sorted_holdings:
        lines.append(
            f"| {holding['stock_name']} "
            f"| {holding['market_value']:,.0f}원 "
            f"| {holding['weight_pct']:.2f}% "
            f"| {holding['daily_return_pct']:+.2f}% "
            f"| {holding['contribution_pp']:+.2f}%p |"
        )

    sections = [
        ("5. 주요 성과 기여 요인", "performance_drivers"),
        ("6. 위험 요인", "risk_factors"),
        ("7. 다음 거래일 모니터링 항목", "monitoring_points"),
        ("8. 데이터 및 분석의 한계", "data_limitations")
    ]

    lines.extend(
        render_news_section(
            analysis_data,
            generated_report
        )
    )

    for title, key in sections:
        lines.extend(["", f"## {title}", ""])

        for item in report[key]:
            lines.append(f"- {item}")

    lines.extend([
        "",
        "---",
        "",
        "## 보고서 생성 정보",
        "",
        f"- LLM 모델: {metadata['model']}",
        f"- 생성 시간: {metadata['generation_time_seconds']}초",
        f"- 입력 토큰: {metadata['input_tokens']}",
        f"- 출력 토큰: {metadata['output_tokens']}",
        f"- 전체 토큰: {metadata['total_tokens']}"
    ])

    validation = generated_report["validation"]

    lines.extend([
        "",
        "## 보고서 검증 결과",
        "",
        "- 검증 범위: 출력 스키마 및 구조화된 금융 판단",
        f"- 통과 항목: {validation['passed_checks']}/"
        f"{validation['total_checks']}",
        "- 보고서 상태: 자동 검증 통과 / 자연어 검토 필요",
        "",
        "| 검증 항목 | 결과 |",
        "|---|---|"
    ])

    for check in validation["checks"]:
        status = "PASS" if check["passed"] else "FAIL"

        lines.append(
            f"| {check['name']} | {status} |"
        )

    return "\n".join(lines)