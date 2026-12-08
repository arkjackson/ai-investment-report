import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, URL
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker


BASE_DIR = Path(__file__).resolve().parents[2]

def get_database_url() -> URL:
    """환경변수를 기반으로 DB 연결 정보 생성"""

    load_dotenv(BASE_DIR / ".env")

    password = os.getenv("DB_PASSWORD")

    if not password:
        raise ValueError("DB_PASSWORD is required.")

    return URL.create(
        drivername="postgresql+psycopg",
        username=os.getenv("DB_USER"),
        password=password,
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "5433")),
        database=os.getenv("DB_NAME")
    )

def get_engine() -> Engine:
    """SQLAlchemy Engine 생성"""

    return create_engine(
        get_database_url(),
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        pool_timeout=30,
        echo=False
    )

def create_session_factory(engine: Engine):
    """DB Session 생성 팩토리 반환"""

    return sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False
    )