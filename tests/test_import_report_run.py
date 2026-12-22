import sys
from unittest.mock import Mock, MagicMock

from scripts import import_report_run


def test_import_report_run(monkeypatch, tmp_path):
    run_data = {
        "status": {"run_id": "test-run"}
    }

    loader = Mock(return_value=run_data)
    saver = Mock(return_value=True)

    engine = Mock()
    session_factory = MagicMock()

    session = (
        session_factory.begin.return_value
        .__enter__.return_value
    )

    monkeypatch.setattr(
        import_report_run, "load_run_data", loader
    )

    monkeypatch.setattr(
        import_report_run, "get_engine", lambda: engine
    )

    monkeypatch.setattr(
        import_report_run,
        "create_session_factory",
        lambda _: session_factory
    )

    monkeypatch.setattr(
        import_report_run, "save_completed_run", saver
    )

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "import_report_run",
            str(tmp_path),
            "--retry-failed-persistence"
        ]
    )

    import_report_run.main()

    loader.assert_called_once_with(tmp_path)

    saver.assert_called_once_with(
        session,
        **run_data,
        retry_failed_persistence=True
    )

    engine.dispose.assert_called_once()