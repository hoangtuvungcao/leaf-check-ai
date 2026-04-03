from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.config import Settings
from app.utils.data_utils import DATA_COMMUNITY_DIR, resolve_backend_storage_path


class CrossPlatformPathTest(unittest.TestCase):
    def test_relative_sqlite_url_resolves_under_backend_dir(self) -> None:
        settings = Settings(
            BASE_DIR=ROOT / "app",
            BACKEND_DIR=ROOT,
            DATABASE_URL="sqlite:///leaf_check.db",
        )

        self.assertEqual(
            settings.configured_database_path,
            (ROOT / "leaf_check.db").resolve(),
        )
        self.assertIn("leaf_check.db", settings.configured_database_url)

    def test_windows_absolute_sqlite_url_is_preserved(self) -> None:
        settings = Settings(
            BASE_DIR=ROOT / "app",
            BACKEND_DIR=ROOT,
            DATABASE_URL="sqlite:///C:/Users/Administrator/Downloads/AI/backend/leaf_check.db",
        )

        self.assertEqual(
            settings.configured_database_url,
            "sqlite:///C:/Users/Administrator/Downloads/AI/backend/leaf_check.db",
        )
        self.assertEqual(
            settings.configured_database_path.as_posix(),
            "C:/Users/Administrator/Downloads/AI/backend/leaf_check.db",
        )

    def test_static_url_maps_to_app_static_directory(self) -> None:
        resolved = resolve_backend_storage_path("/static/uploads/test_predict.jpg")
        self.assertEqual(
            resolved,
            ROOT / "app" / "static" / "uploads" / "test_predict.jpg",
        )

    def test_media_url_maps_to_data_community_directory(self) -> None:
        resolved = resolve_backend_storage_path("/media/images/train/sample.jpg")
        self.assertEqual(
            resolved,
            DATA_COMMUNITY_DIR / "images" / "train" / "sample.jpg",
        )


if __name__ == "__main__":
    unittest.main()
