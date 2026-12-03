import os
import json
import time

from openai import OpenAI

from app.llm.prompts import SYSTEM_PROMPT
from app.llm.schemas import DailyReportAnalysis


def generate_report(analysis_data: dict) -> dict:
    """금융 분석 데이터를 기반으로 LLM 보고서 생성"""

    client = OpenAI(timeout=60.0, max_retries=2)

    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    user_prompt = (
        "다음은 포트폴리오 및 시장 분석 데이터입니다.\n"
        "data_context를 확인하여 실제 시장 데이터와 "
        "모의 운용 데이터를 구분하세요.\n"
        "제공된 데이터를 바탕으로 일일 운용보고서를 "
        "작성하세요.\n\n"
        + json.dumps(analysis_data, ensure_ascii=False, indent=2)
    )

    start_time = time.perf_counter()

    response = client.responses.parse(
        model=model,
        instructions=SYSTEM_PROMPT,
        input=user_prompt,
        text_format=DailyReportAnalysis,
        max_output_tokens=3000,
        store=False
    )

    elapsed_time = time.perf_counter() - start_time

    report = response.output_parsed

    if response.status != "completed" or report is None:
        raise RuntimeError("Failed to generate a complete structured report.")

    usage = response.usage

    return {
        "report": report.model_dump(),
        "metadata": {
            "model": response.model,
            "response_id": response.id,
            "generation_time_seconds": round(elapsed_time, 3),
            "input_tokens": usage.input_tokens if usage else None,
            "output_tokens": usage.output_tokens if usage else None,
            "total_tokens": usage.total_tokens if usage else None,
        }
    }