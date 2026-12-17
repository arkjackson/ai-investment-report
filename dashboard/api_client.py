import requests


class APIClientError(RuntimeError):
    """FastAPI 통신 과정에서 발생한 오류"""



def get_json(base_url: str, path: str, params: dict | None = None):
    """FastAPI에 GET 요청 보내고 JSON 응답 반환"""
    url = f"{base_url.rstrip('/')}/{path.lstrip('/')}"

    try:
        response = requests.get(url, params=params, timeout=(3, 10))

        response.raise_for_status()

        return response.json()

    except requests.Timeout as error:
        raise APIClientError("API 응답 시간이 초과되었습니다.") from error

    except requests.ConnectionError as error:
        raise APIClientError("FastAPI 서버에 연결할 수 없습니다.") from error

    except requests.HTTPError as error:
        status_code = error.response.status_code

        raise APIClientError(f"API 요청 실패: HTTP {status_code}") from error

    except (requests.RequestException, ValueError) as error:
        raise APIClientError("API 응답을 처리하지 못했습니다.") from error
