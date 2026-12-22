ARG PYTHON_VERSION=3.12

FROM python:${PYTHON_VERSION}-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    TZ=Asia/Seoul

WORKDIR /app

# 애플리케이션 실행 전용 사용자 생성
RUN groupadd --gid 10001 appuser \
    && useradd --uid 10001 \
               --gid 10001 \
               --create-home appuser

# 의존성 설치
COPY requirements.txt .

RUN python -m pip install --no-cache-dir -r requirements.txt \
    && python -m pip check

# 애플리케이션 파일 복사
COPY --chown=appuser:appuser app/ ./app/
COPY --chown=appuser:appuser alembic/ ./alembic/
COPY --chown=appuser:appuser dashboard/ ./dashboard/
COPY --chown=appuser:appuser data/ ./data/
COPY --chown=appuser:appuser scripts/ ./scripts/
COPY --chown=appuser:appuser tests/ ./tests/
COPY --chown=appuser:appuser main.py alembic.ini ./

# 데이터 저장 및 토큰 캐시 디렉터리
RUN mkdir -p /app/outputs /app/.kis-cache \
    && chown appuser:appuser /app/outputs /app/.kis-cache \
    && chmod 700 /app/.kis-cache

USER appuser

EXPOSE 8000 8501

CMD ["python", "main.py", "--help"]