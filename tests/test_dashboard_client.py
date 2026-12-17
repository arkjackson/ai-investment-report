from unittest.mock import Mock

import pytest
import requests

from dashboard.api_client import (
    APIClientError,
    get_json
)

def test_get_json(monkeypatch):
    response = Mock()

    response.json.return_value = {"status": "ok"}

    mock_get = Mock(return_value=response)

    monkeypatch.setattr(
        requests,
        "get",
        mock_get
    )

    result = get_json(
        "http://127.0.0.1:8000",
        "/health"
    )

    assert result == {"status": "ok"}

    mock_get.assert_called_once_with(
        "http://127.0.0.1:8000/health",
        params=None,
        timeout=(3, 10)
    )

@pytest.mark.parametrize(
    "error",
    [
        requests.Timeout(),
        requests.ConnectionError()
    ]
)
def test_connection_error(monkeypatch, error):
    monkeypatch.setattr(
        requests,
        "get",
        Mock(side_effect=error)
    )

    with pytest.raises(APIClientError):
        get_json(
            "http://127.0.0.1:8000",
            "/health"
        )

def test_invalid_json(monkeypatch):
    response = Mock()

    response.json.side_effect = ValueError()

    monkeypatch.setattr(
        requests,
        "get",
        Mock(return_value=response)
    )

    with pytest.raises(APIClientError):
        get_json(
            "http://127.0.0.1:8000",
            "/health"
        )

def test_http_error(monkeypatch):
    response = Mock()

    response.status_code = 503

    response.raise_for_status.side_effect = (
        requests.HTTPError(response=response)
    )

    monkeypatch.setattr(
        requests,
        "get",
        Mock(return_value=response)
    )

    with pytest.raises(APIClientError, match="503"):
        get_json(
            "http://127.0.0.1:8000",
            "/health"
        )