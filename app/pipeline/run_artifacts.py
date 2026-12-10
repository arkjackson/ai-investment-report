from pathlib import Path

from app.pipeline.data_loader import load_json

def load_run_data(run_dir: Path) -> dict:
    """실행별로 저장된 보고서 데이터를 불러옴"""
    generated_report = load_json(run_dir / "report.json")

    validation = load_json(run_dir / "validation.json")

    if generated_report["validation"] != validation:
        raise ValueError("Validation snapshot mismatch.")

    return {
        "status": load_json(run_dir / "status.json"),
        "portfolio": load_json(run_dir / "portfolio.json"),
        "market_data": load_json(run_dir / "market_data.json"),
        "analysis_data": load_json(run_dir / "analysis.json"),
        "news_data": load_json(run_dir / "news.json"),
        "generated_report": generated_report,
        "markdown_report": (run_dir / "report.md").read_text(encoding="utf-8")


    }
