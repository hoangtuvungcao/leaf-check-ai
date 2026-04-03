from __future__ import annotations

"""Cleanup nhanh cho moi truong local/dev.

Khong xoa model production va dataset train goc.
"""

import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
KEEP_PATHS = {
    ROOT / "dataset",
    ROOT / "model_weights",
    ROOT / "data_community" / "images" / "train",
    ROOT / "data_community" / "images" / "val",
}
REMOVE_DIR_NAMES = {
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
}
REMOVE_EXACT_PATHS = {
    ROOT / "training_data" / "prepared",
    ROOT / "tmp_smoke",
}


def _should_skip(path: Path) -> bool:
    return any(keep_path == path or keep_path in path.parents for keep_path in KEEP_PATHS)


def main() -> int:
    removed = 0
    for path in REMOVE_EXACT_PATHS:
        if path.exists() and not _should_skip(path):
            shutil.rmtree(path, ignore_errors=True)
            print(f"Removed: {path}")
            removed += 1

    for path in ROOT.rglob("*"):
        if not path.is_dir():
            continue
        if path.name not in REMOVE_DIR_NAMES:
            continue
        if _should_skip(path):
            continue
        shutil.rmtree(path, ignore_errors=True)
        print(f"Removed: {path}")
        removed += 1

    print(f"Cleanup completed. Removed {removed} directories.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
