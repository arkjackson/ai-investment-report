import json
import argparse

from pathlib import Path

from app.database.connection import (
    get_engine,
    create_session_factory
)

from app.database.repository import save_completed_run


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)

def load_run_data(run_dir: Path) -> dict:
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


def main():
    parser = argparse.ArgumentParser(description="Import a completed report run into PostgreSQL")

    parser.add_argument("--run-dir", type=Path, required=True)

    args = parser.parse_args()

    run_data = load_run_data(args.run_dir)

    engine = get_engine()

    session_factory = create_session_factory(engine)

    try:
        # 정상 종료 시 commit
        # 예외 발생 시 rollback
        with session_factory.begin() as session:
            inserted = save_completed_run(session, **run_data)

        run_id = run_data["status"]["run_id"]

        print(f"Run ID: {run_id}")

    except Exception as error:
        print(f"[DB ERROR] {type(error).__name__}. Transaction failed.")

        raise

    finally:
        engine.dispose()

    if inserted:
        print("[DB] Report run saved successfully.")
    else:
        print("[DB] Report run already exists. Skipped.")



if __name__ == "__main__":
    main()