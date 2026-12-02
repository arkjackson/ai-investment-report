import time

import requests

from app.collectors.kis.auth import KISAuth

class KISAPIError(RuntimeError):
    """한국투자증권 API 업무 처리 오류."""

class KISClient:
    """한국투자증권 REST API 공통 요청 처리."""

    def __init__(self, auth: KISAuth, request_interval: float = 1.0, timeout: float = 10.0):
        self.auth =auth
        self.request_interval = request_interval
        self.timeout = timeout

        self.session = requests.Session()
        self._last_request_at = None

    def _wait_for_rate_limit(self) -> None:
        """API 요청 사이에 최소 간격 유지"""

        if self._last_request_at is None:
            return

        elapsed = time.monotonic() - self._last_request_at

        remaining = self.request_interval - elapsed

        if remaining > 0:
            time.sleep(remaining)

    def get(self, path: str, tr_id: str, params: dict) -> dict:
        """GET 방식의 API 요청 수행"""
        url = f"{self.auth.base_url}{path}"

        headers = self.auth.get_headers(tr_id)

        self._wait_for_rate_limit()

        self._last_request_at = time.monotonic()

        response = self.session.get(
            url,
            headers=headers,
            params=params,
            timeout=self.timeout
        )

        response.raise_for_status()

        data = response.json()

        if data.get("rt_cd") != "0":
            raise KISAPIError(
                f"KIS API error: "
                f"{data.get('msg_cd')} - "
                f"{data.get('msg1')}"
            )

        return data

    def close(self) -> None:
        """HTTP 세션 종료"""

        self.session.close()