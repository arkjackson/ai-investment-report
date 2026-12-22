import json
import os
import tempfile
from pathlib import Path

from app.collectors.kis.auth import KISAuth


APP_UID = 10001
APP_GID = 10001

LEGACY_CACHE_DIR = Path("/legacy-kis-cache")


def main():
    auth = KISAuth()

    target = auth._state_path
    source = LEGACY_CACHE_DIR / target.name

    # 기존 캐시 파일 확인
    if not source.is_file():
        raise FileNotFoundError("Existing KIS token cache was not found.")

    # 기존 Docker 캐시의 덮어쓰기 방지
    if target.exists():
        raise FileExistsError("Docker KIS token cache already exists.")

    raw_data = source.read_bytes()
    state = json.loads(raw_data)

    required_keys = {
        "token",
        "expires_at",
        "last_attempt"
    }

    if not isinstance(state, dict) or not required_keys.issubset(state):
        raise ValueError("Invalid KIS token cache.")

    target.parent.mkdir(
        mode=0o700,
        parents=True,
        exist_ok=True
    )

    # Linux 캐시 디렉터리 권한 설정
    os.chmod(target.parent, 0o700)
    os.chown(
        target.parent,
        APP_UID,
        APP_GID
    )

    # 임시 파일을 이용한 안전한 캐시 복사
    fd, temp_path = tempfile.mkstemp(
        dir=target.parent,
        suffix=".tmp"
    )

    try:
        with os.fdopen(fd, "wb") as file:
            file.write(raw_data)
            file.flush()
            os.fsync(file.fileno())

        os.chmod(temp_path, 0o600)

        os.chown(
            temp_path,
            APP_UID,
            APP_GID
        )

        # 기존 파일을 덮어쓰지 않는 원자적 생성
        os.link(temp_path, target)

    finally:
        Path(temp_path).unlink(missing_ok=True)

    print("KIS token cache migration completed.")


if __name__ == "__main__":
    main()