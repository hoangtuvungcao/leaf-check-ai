from __future__ import annotations

import ast
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_APP = ROOT / "app"
FRONTEND = ROOT.parent / "frontend"

PYTHON_FILES = [
    ROOT / "app" / "main.py",
    ROOT / "app" / "api" / "endpoints" / "admin.py",
    ROOT / "app" / "api" / "endpoints" / "predict.py",
    ROOT / "app" / "services" / "ai_service.py",
    ROOT / "app" / "services" / "training_service.py",
    ROOT / "app" / "utils" / "data_utils.py",
]

JSON_FILES = [
    ROOT / "app" / "core" / "disease_mapping.json",
]

DOC_FILES = [
    ROOT.parent / "README.md",
    ROOT.parent / "docs" / "PRODUCT_OVERVIEW.md",
    ROOT.parent / "docs" / "PROJECT_STRUCTURE.md",
    ROOT.parent / "docs" / "SETUP_UBUNTU_22_04.md",
    ROOT.parent / "docs" / "SETUP_WINDOWS.md",
    ROOT.parent / "docs" / "OPERATIONS.md",
    ROOT.parent / "docs" / "AI_VALIDATION.md",
]


def check_python_ast() -> list[str]:
    errors: list[str] = []
    for path in PYTHON_FILES:
        try:
            ast.parse(path.read_text(encoding="utf-8"))
        except Exception as error:
            errors.append(f"AST parse failed for {path}: {error}")
    return errors


def check_json_files() -> list[str]:
    errors: list[str] = []
    for path in JSON_FILES:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict):
                errors.append(f"{path} is not a JSON object.")
        except Exception as error:
            errors.append(f"JSON parse failed for {path}: {error}")
    return errors


def check_required_paths() -> list[str]:
    errors: list[str] = []
    required = [
        ROOT / "dataset" / "train",
        ROOT / "data_community" / "images" / "train",
        ROOT / "data_community" / "images" / "val",
        ROOT / "data_community" / "images" / "pending",
        ROOT / "model_weights",
        FRONTEND / "lib" / "screens" / "admin" / "training_tab.dart",
        ROOT / "scripts" / "run_enrichment_worker.py",
        ROOT / "scripts" / "cleanup_dev.py",
        ROOT / ".env.example",
        ROOT.parent / "backendw.ps1",
        ROOT.parent / "flutterw.ps1",
        ROOT.parent / "scripts" / "setup_ubuntu_22_04.sh",
        ROOT.parent / "scripts" / "setup_windows.ps1",
    ]
    for path in required:
        if not path.exists():
            errors.append(f"Missing required path: {path}")
    return errors


def check_docs_keywords() -> list[str]:
    errors: list[str] = []
    expectations = {
        ROOT.parent / "README.md": [
            "backend/model_weights/yolo_leaf_model.pt",
            "backend/training_data",
            "docs/SETUP_UBUNTU_22_04.md",
            "docs/SETUP_WINDOWS.md",
        ],
        ROOT.parent / "docs" / "AI_VALIDATION.md": [
            "quality-check",
            "macro_f1",
            "generated-count 2000",
            "test_predict_regression.py",
        ],
        ROOT.parent / "docs" / "OPERATIONS.md": [
            "run_training_worker.py",
            "run_enrichment_worker.py",
            "clean_project.sh",
        ],
    }
    for path, keywords in expectations.items():
        text = path.read_text(encoding="utf-8")
        for keyword in keywords:
            if keyword not in text:
                errors.append(f"Keyword '{keyword}' missing from {path}")
    return errors


def main() -> int:
    errors: list[str] = []
    errors.extend(check_python_ast())
    errors.extend(check_json_files())
    errors.extend(check_required_paths())
    errors.extend(check_docs_keywords())

    if errors:
        print("SMOKE CHECK FAILED")
        for error in errors:
            print(f"- {error}")
        return 1

    print("SMOKE CHECK PASSED")
    print(f"- Checked {len(PYTHON_FILES)} Python modules")
    print(f"- Checked {len(JSON_FILES)} JSON files")
    print(f"- Checked {len(DOC_FILES)} documentation files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
