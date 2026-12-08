from sqlalchemy import text

from app.database.connection import get_engine

def main():
    engine = get_engine()

    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1")).scalar_one()

            version = connection.execute(text("SELECT version()")).scalar_one()

            database_name = connection.execute(text("SELECT current_database()")).scalar_one()

            print(f"Connection test: {result}")
            print(f"Database: {database_name}")
            print(f"Version: {version}")

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()