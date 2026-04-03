from __future__ import annotations

"""Dong bo schema toi thieu cho moi truong SQLite local.

Du an chua co Alembic, nen script nay bo sung cac cot moi quan trong
de giu du lieu cu van chay sau cac dot refactor.
"""

import sqlite3
from pathlib import Path

from app.core.config import cai_dat


SQLITE_COLUMNS: dict[str, dict[str, str]] = {
    "dataset_contributions": {
        "report_id": "INTEGER",
        "feedback_id": "INTEGER",
        "approved_file_path": "TEXT",
        "plant_name": "TEXT",
        "disease_name": "TEXT",
        "class_label": "TEXT",
        "source": "TEXT",
        "review_note": "TEXT",
        "reviewed_by_user_id": "INTEGER",
        "reviewed_at": "DATETIME",
        "trained_run_id": "INTEGER",
        "trained_at": "DATETIME",
    },
    "feedbacks": {
        "plant_name": "TEXT",
        "disease_name": "TEXT",
        "class_label": "TEXT",
        "status": "TEXT DEFAULT 'pending'",
        "review_note": "TEXT",
        "reviewed_by_user_id": "INTEGER",
        "reviewed_at": "DATETIME",
        "trained_run_id": "INTEGER",
        "trained_at": "DATETIME",
    },
}


def _sqlite_db_path() -> Path | None:
    return cai_dat.configured_database_path


def _table_columns(cursor: sqlite3.Cursor, table_name: str) -> set[str]:
    try:
        rows = cursor.execute(f"PRAGMA table_info({table_name});").fetchall()
    except Exception:
        return set()
    return {str(row[1]) for row in rows}


def run_schema_sync() -> int:
    db_path = _sqlite_db_path()
    if db_path is None or not db_path.exists():
        return 0

    connection = sqlite3.connect(db_path)
    cursor = connection.cursor()
    try:
        for table_name, columns in SQLITE_COLUMNS.items():
            existing_columns = _table_columns(cursor, table_name)
            if not existing_columns:
                continue
            for column_name, sql_type in columns.items():
                if column_name in existing_columns:
                    continue
                cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {sql_type};")
        connection.commit()
    finally:
        connection.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(run_schema_sync())
