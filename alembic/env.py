
from logging.config import fileConfig

from alembic import context

from app.database.base import Base
from app.database.connection import (
    get_database_url,
    get_engine
)

# ORM 모델을 Base.metadata에 등록
import app.database.models


config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


target_metadata = Base.metadata


def run_migrations_offline():

    context.configure(
        url=get_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"}
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():

    engine = get_engine()

    try:

        with engine.connect() as connection:

            context.configure(
                connection=connection,
                target_metadata=target_metadata
            )

            with context.begin_transaction():
                context.run_migrations()

    finally:

        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
