from __future__ import annotations

import sqlite3
from pathlib import Path

try:
    from scripts._runtime import ensure_backend_path
except ModuleNotFoundError:
    from _runtime import ensure_backend_path


ensure_backend_path()

from app.core.config import cai_dat


COLUMNS_TO_ADD = {
    "yolo_time": "FLOAT",
    "total_time": "FLOAT",
}


def _database_path() -> Path | None:
    return cai_dat.configured_database_path


def add_column(cursor: sqlite3.Cursor, column_name: str, sql_type: str) -> None:
    try:
        cursor.execute(f"ALTER TABLE reports ADD COLUMN {column_name} {sql_type};")
        print(f"Added column: {column_name}")
    except Exception as error:
        print(f"{column_name} skipped: {error}")


def main() -> int:
    db_path = _database_path()
    if db_path is None:
        print("DATABASE_URL is not a file-based SQLite database.")
        return 1
    if not db_path.exists():
        print(f"Database not found: {db_path}")
        return 1

    connection = sqlite3.connect(db_path)
    cursor = connection.cursor()
    try:
        for column_name, sql_type in COLUMNS_TO_ADD.items():
            add_column(cursor, column_name, sql_type)
        connection.commit()
    finally:
        connection.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
