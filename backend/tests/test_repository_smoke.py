from __future__ import annotations

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class RepositorySmokeTest(unittest.TestCase):
    def test_disease_mapping_is_object(self) -> None:
        mapping_path = ROOT / "app" / "core" / "disease_mapping.json"
        payload = json.loads(mapping_path.read_text(encoding="utf-8"))
        self.assertIsInstance(payload, dict)
        self.assertIn("khong_xac_dinh", payload)

    def test_training_service_contains_holdout_logic(self) -> None:
        service_path = ROOT / "app" / "services" / "training_service.py"
        text = service_path.read_text(encoding="utf-8")
        self.assertIn("PREPARED_TEST_DIR", text)
        self.assertIn("macro_f1", text)
        self.assertIn("promotion_reason", text)

    def test_smoke_script_exists(self) -> None:
        script_path = ROOT / "scripts" / "smoke_check.py"
        self.assertTrue(script_path.exists())

    def test_named_scripts_are_grouped_under_scripts(self) -> None:
        self.assertTrue((ROOT / "scripts" / "run_training.py").exists())
        self.assertTrue((ROOT / "scripts" / "run_enrichment_worker.py").exists())
        self.assertTrue((ROOT / "scripts" / "migrate_report_timing_columns.py").exists())
        self.assertTrue((ROOT / "scripts" / "sync_report_treatments.py").exists())
        self.assertTrue((ROOT / "scripts" / "cleanup_dev.py").exists())


if __name__ == "__main__":
    unittest.main()
