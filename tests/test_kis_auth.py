import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from unittest.mock import Mock

import pytest
import requests

from app.collectors.kis import auth


@pytest.fixture
def configured(monkeypatch, tmp_path):
    monkeypatch.setenv("KIS_APP_KEY", "test-key")
    monkeypatch.setenv("KIS_APP_SECRET", "test-secret")
    monkeypatch.delenv("KIS_BASE_URL", raising=False)
    response = Mock(status_code=200)
    response.json.return_value = {"access_token": "fake-token", "expires_in": 86400}
    post = Mock(return_value=response)
    monkeypatch.setattr(auth.requests, "post", post)
    return tmp_path, post


def test_reuses_cache_across_processes(configured):
    cache, post = configured
    assert auth.KISAuth(cache_dir=cache).get_access_token() == "fake-token"
    assert auth.KISAuth(cache_dir=cache).issue_token() == "fake-token"
    post.assert_called_once()
    script = """
import sys
from pathlib import Path
from unittest.mock import patch
from app.collectors.kis.auth import KISAuth
with patch('requests.post', side_effect=AssertionError('unexpected HTTP request')):
    assert KISAuth(cache_dir=Path(sys.argv[1])).get_access_token() == 'fake-token'
"""
    subprocess.run([sys.executable, "-B", "-c", script, str(cache)], check=True)


def test_parallel_threads_issue_only_once(configured):
    cache, post = configured
    with ThreadPoolExecutor(max_workers=8) as pool:
        tokens = list(pool.map(lambda _: auth.KISAuth(cache_dir=cache).get_access_token(), range(8)))
    assert tokens == ["fake-token"] * 8
    post.assert_called_once()


def test_parallel_processes_issue_only_once(configured):
    cache, _ = configured
    script = """
import sys
import time
from pathlib import Path
from unittest.mock import Mock, patch
from app.collectors.kis.auth import KISAuth

cache = Path(sys.argv[1])
marker = cache / (sys.argv[2] + '.ready')
marker.touch()
deadline = time.monotonic() + 10
while len(list(cache.glob('*.ready'))) < 2:
    assert time.monotonic() < deadline
    time.sleep(0.01)

def issue(*args, **kwargs):
    (cache / 'issued').touch(exist_ok=False)
    time.sleep(0.25)
    response = Mock(status_code=200)
    response.json.return_value = {'access_token': 'fake-token', 'expires_in': 86400}
    return response

with patch('requests.post', side_effect=issue):
    assert KISAuth(cache_dir=cache).get_access_token() == 'fake-token'
"""
    processes = [
        subprocess.Popen([sys.executable, "-B", "-c", script, str(cache), str(index)])
        for index in range(2)
    ]
    try:
        assert [process.wait(timeout=20) for process in processes] == [0, 0]
        assert (cache / "issued").is_file()
    finally:
        for process in processes:
            if process.poll() is None:
                process.kill()
                process.wait()


def test_failed_request_preserves_cooldown(configured, monkeypatch, capsys):
    cache, post = configured
    current = 1800000000
    monkeypatch.setattr(auth.time, "time", lambda: current)
    post.side_effect = requests.Timeout("sensitive-response")
    with pytest.raises(RuntimeError, match="request failed") as error:
        auth.KISAuth(cache_dir=cache).issue_token()
    assert "sensitive-response" not in str(error.value)
    assert error.value.__suppress_context__
    assert capsys.readouterr() == ("", "")

    current += 24 * 60 * 60 - 1
    with pytest.raises(RuntimeError, match="cooldown"):
        auth.KISAuth(cache_dir=cache).get_access_token()
    post.assert_called_once()

    current += 1
    post.side_effect = None
    assert auth.KISAuth(cache_dir=cache).get_access_token() == "fake-token"
    assert post.call_count == 2


def test_absolute_expiry_takes_precedence(configured, monkeypatch):
    cache, post = configured
    expiry = datetime(2026, 12, 2, 15, 0, tzinfo=auth._KST)
    current = expiry.timestamp() - 600
    monkeypatch.setattr(auth.time, "time", lambda: current)
    post.return_value.json.return_value["access_token_token_expired"] = "2026-12-02 15:00:00"
    client = auth.KISAuth(cache_dir=cache)
    assert client.get_access_token() == "fake-token"

    current = expiry.timestamp() - 1
    assert client.get_access_token() == "fake-token"
    post.assert_called_once()
    current += 1
    with pytest.raises(RuntimeError, match="cooldown"):
        client.get_access_token()
    post.assert_called_once()

    current += 24 * 60 * 60 - 600
    post.return_value.json.return_value = {"access_token": "fake-new", "expires_in": 86400}
    assert client.get_access_token() == "fake-new"


def test_environment_and_app_key_isolate_cache(configured, monkeypatch):
    cache, post = configured
    auth.KISAuth(cache_dir=cache).get_access_token()
    monkeypatch.setenv("KIS_BASE_URL", "https://openapivts.koreainvestment.com:29443")
    auth.KISAuth(cache_dir=cache).get_access_token()
    monkeypatch.setenv("KIS_APP_KEY", "another-test-key")
    auth.KISAuth(cache_dir=cache).get_access_token()
    assert post.call_count == 3
    assert all("test-key" not in item.name for item in cache.iterdir())


def test_corrupt_cache_blocks_issuance(configured):
    cache, post = configured
    client = auth.KISAuth(cache_dir=cache)
    assert client.get_access_token() == "fake-token"
    (next(cache.glob("*.json"))).write_text('{"token":', encoding="utf-8")

    with pytest.raises(RuntimeError, match="cache is unavailable"):
        auth.KISAuth(cache_dir=cache).get_access_token()
    post.assert_called_once()
