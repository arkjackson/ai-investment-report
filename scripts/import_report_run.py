import argparse

from pathlib import Path

from app.database.connection import (
    get_engine,
    create_session_factory
)

from app.database.repository import save_completed_run

from app.pipeline.run_artifacts import load_run_data


def main():
    parser = argparse.ArgumentParser(
        description="Import a completed report run into PostgreSQL"
    )

    parser.add_argument(
        "run_dir",
        type=Path,
        help="Path to a completed report run directory."
    )

    parser.add_argument(
        "--retry-failed-persistence",
        action="store_true",
        help="Retry a report that failed during DB persistence."
    )

    args = parser.parse_args()

    run_data = load_run_data(args.run_dir)

    engine = get_engine()

    session_factory = create_session_factory(engine)

    try:
        # 정상 종료 시 commit
        # 예외 발생 시 rollback
        with session_factory.begin() as session:
            inserted = save_completed_run(
                session,
                **run_data,
                retry_failed_persistence=args.retry_failed_persistence
            )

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