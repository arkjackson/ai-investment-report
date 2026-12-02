import hashlib
import json
import math
import os
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

if os.name == "nt":
    import msvcrt
else:
    import fcntl


_MIN_ISSUE_INTERVAL = 24 * 60 * 60
_KST = timezone(timedelta(hours=9))
_CACHE_DIR = Path(__file__).resolve().parents[3] / ".kis-cache"


class KISAuth:
    """한국투자증권 Open API 인증 관리"""

    def __init__(self, *, cache_dir: Path | None = None):
        self.app_key = os.getenv("KIS_APP_KEY")
        self.app_secret = os.getenv("KIS_APP_SECRET")
        self.base_url = os.getenv(
            "KIS_BASE_URL", "https://openapi.koreainvestment.com:9443"
        ).rstrip("/")

        if not self.app_key or not self.app_secret:
            raise ValueError("KIS_APP_KEY and KIS_APP_SECRET are required.")

        # 실전·모의와 앱키별로 상태를 분리하고 파일명에 원본 앱키를 남기지 않는다.
        identity = hashlib.sha256(
            f"{self.base_url.lower()}\0{self.app_key}".encode()
        ).hexdigest()
        self._cache_dir = _CACHE_DIR if cache_dir is None else Path(cache_dir)
        self._state_path = self._cache_dir / f"{identity}.json"
        self._lock_path = self._cache_dir / f"{identity}.lock"

    def _request_token(self, started_at: float) -> tuple[str, float]:
        try:
            response = requests.post(
                f"{self.base_url}/oauth2/tokenP",
                json={
                    "grant_type": "client_credentials",
                    "appkey": self.app_key,
                    "appsecret": self.app_secret,
                },
                timeout=10,
                allow_redirects=False,
            )
            if not 200 <= response.status_code < 300:
                raise ValueError
            data = response.json()
            token = data["access_token"]
            if not isinstance(token, str) or not token or any(c.isspace() for c in token):
                raise ValueError

            # 6시간 이내 재응답에 포함된 기존 토큰의 실제 만료 시각을 우선한다.
            expiry = data.get("access_token_token_expired")
            if expiry is None:
                expires_at = started_at + int(data["expires_in"])
            else:
                expires_at = datetime.strptime(expiry, "%Y-%m-%d %H:%M:%S").replace(
                    tzinfo=_KST
                ).timestamp()
            if expires_at <= time.time():
                raise ValueError
        except (requests.RequestException, ValueError, KeyError, TypeError, OverflowError):
            raise RuntimeError("KIS access token request failed.") from None

        return token, expires_at

    def issue_token(self) -> str:
        """캐시에 유효한 토큰이 없을 때만 발급한다."""
        return self.get_access_token()

    def get_access_token(self) -> str:
        """재시작과 동시 실행에도 계정별로 유효한 토큰을 재사용한다."""
        try:
            self._cache_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
            if os.name != "nt" and self._cache_dir.stat().st_mode & 0o077:
                raise OSError
            # 잠금 파일은 교체하지 않는다. 프로세스가 종료되면 OS가 잠금을 해제한다.
            with self._lock_path.open("ab") as lock:
                if os.name == "nt":
                    lock.seek(0)
                    msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
                else:
                    fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
                return self._get_or_issue_token()
        except (OSError, ValueError):
            raise RuntimeError("KIS token cache is unavailable.") from None

    def _get_or_issue_token(self) -> str:
        try:
            with self._state_path.open(encoding="utf-8") as cache:
                state = json.load(cache)
        except FileNotFoundError:
            state = {"token": None, "expires_at": 0, "last_attempt": 0}

        if not isinstance(state, dict):
            raise ValueError
        token = state.get("token")
        expires_at = state.get("expires_at")
        last_attempt = state.get("last_attempt")
        if (
            not (token is None or isinstance(token, str))
            or type(expires_at) not in (int, float)
            or type(last_attempt) not in (int, float)
            or not (math.isfinite(expires_at) and math.isfinite(last_attempt))
        ):
            raise ValueError

        now = time.time()
        if token and expires_at > now:
            return token
        if now - last_attempt < _MIN_ISSUE_INTERVAL:
            raise RuntimeError("KIS token issuance cooldown is active for 24 hours after the last attempt.")

        # 요청 중 종료되어도 발급 시각을 잃지 않도록 네트워크 호출 전에 기록한다.
        self._write_state(None, 0, now)
        token, expires_at = None, 0
        try:
            token, expires_at = self._request_token(now)
        finally:
            self._write_state(token, expires_at, max(now, time.time()))
        return token

    def _write_state(self, token: str | None, expires_at: float, last_attempt: float) -> None:
        fd, temp_path = tempfile.mkstemp(dir=self._cache_dir, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as cache:
                json.dump(
                    {"token": token, "expires_at": expires_at, "last_attempt": last_attempt},
                    cache,
                )
                cache.flush()
                os.fsync(cache.fileno())
            os.replace(temp_path, self._state_path)
        except BaseException:
            Path(temp_path).unlink(missing_ok=True)
            raise

    def get_headers(self, tr_id: str) -> dict:
        """시세 조회 요청에 필요한 헤더를 생성한다."""
        return {
            "content-type": "application/json",
            "authorization": f"Bearer {self.get_access_token()}",
            "appkey": self.app_key,
            "appsecret": self.app_secret,
            "tr_id": tr_id,
            "custtype": "P",
        }
