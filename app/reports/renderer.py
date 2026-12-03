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