from pathlib import Path

from app.llm.generator import generate_report
from app.reports.validator import validate_report
from app.pipeline.run_artifacts import save_json


MAX_GENERATION_ATTEMPTS = 2


class ReportValidationError(RuntimeError):
    """최종 보고서 정합성 검증 실패."""


def generate_validated_report(
    analysis_data: dict,
    run_dir: Path
) -> dict:
    """보고서 생성, 검증 및 제한된 재생성 수행."""

    feedback = None
    attempt_history = []

    for attempt in range(1, MAX_GENERATION_ATTEMPTS + 1):

        print(
            f"[LLM] Generation attempt "
            f"{attempt}/{MAX_GENERATION_ATTEMPTS}"
        )

        attempt_dir = (
            run_dir / "attempts" / f"{attempt:02d}"
        )

        attempt_dir.mkdir(
            parents=True,
            exist_ok=False
        )

        # 1. 보고서 생성
        generated_report = generate_report(
            analysis_data,
            validation_feedback=feedback
        )

        # 검증 이전의 LLM 출력 저장
        save_json(
            attempt_dir / "response.json",
            generated_report
        )

        # 2. 보고서 검증
        validation_result = validate_report(
            analysis_data,
            generated_report
        )

        save_json(
            attempt_dir / "validation.json",
            validation_result
        )

        generated_report["validation"] = validation_result

        # 3. 실패 항목 추출
        failures = [
            {
                "name": check["name"],
                "detail": check["detail"]
            }
            for check in validation_result["checks"]
            if not check["passed"]
        ]

        metadata = generated_report["metadata"]

        # 4. 시도별 실행 이력 기록
        attempt_history.append({
            "attempt": attempt,
            "response_id": metadata.get("response_id"),
            "generation_time_seconds": metadata.get(
                "generation_time_seconds"
            ),
            "total_tokens": metadata.get("total_tokens"),
            "validation_passed": validation_result["passed"],
            "failed_checks": failures
        })

        # 5. 검증 성공 또는 마지막 시도 처리
        if (
            validation_result["passed"]
            or attempt == MAX_GENERATION_ATTEMPTS
        ):

            metadata["generation_attempts"] = attempt
            metadata["attempt_history"] = attempt_history

            save_json(
                run_dir / "validation.json",
                validation_result
            )

            if validation_result["passed"]:

                print(
                    f"[LLM] Validation passed "
                    f"on attempt {attempt}."
                )

                return generated_report

            # 최종 검증 실패
            save_json(
                run_dir / "rejected.json",
                generated_report
            )

            details = " / ".join(
                f"[{item['name']}] {item['detail']}"
                for item in failures
            )

            raise ReportValidationError(
                f"Report validation failed after "
                f"{attempt} attempts. {details}"
            )

        # 6. 검증 실패 시 재생성
        feedback = failures

        print(
            "[LLM WARNING] Validation failed. "
            "Retrying with validation feedback."
        )

        for failure in failures:
            print(
                f"[VALIDATION] {failure['name']}: "
                f"{failure['detail']}"
            )