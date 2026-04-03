from __future__ import annotations

import io
import json
import re
import unicodedata
import uuid
from hashlib import sha256
from pathlib import Path, PureWindowsPath
from typing import Any, Iterable

from PIL import Image, ImageOps

from app.core.config import cai_dat

BACKEND_DIR = cai_dat.BACKEND_DIR
DATA_COMMUNITY_DIR = cai_dat.DATA_COMMUNITY_DIR
IMAGES_TRAIN_DIR = cai_dat.COMMUNITY_TRAIN_DIR
IMAGES_VAL_DIR = cai_dat.COMMUNITY_VAL_DIR
IMAGES_PENDING_DIR = cai_dat.COMMUNITY_PENDING_DIR
IMAGES_REJECTED_DIR = cai_dat.COMMUNITY_REJECTED_DIR
MAPPING_FILE = BACKEND_DIR / "app" / "core" / "disease_mapping.json"
APP_DIR = BACKEND_DIR / "app"

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
PLACEHOLDER_TREATMENTS = {
    "Đang cập nhật...",
    "Đang cập nhật phác đồ điều trị từ AI...",
    "Đã đóng góp dữ liệu mới.",
}


def ensure_directories() -> None:
    IMAGES_TRAIN_DIR.mkdir(parents=True, exist_ok=True)
    IMAGES_VAL_DIR.mkdir(parents=True, exist_ok=True)
    IMAGES_PENDING_DIR.mkdir(parents=True, exist_ok=True)
    IMAGES_REJECTED_DIR.mkdir(parents=True, exist_ok=True)
    cai_dat.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    cai_dat.TRAINING_DATA_DIR.mkdir(parents=True, exist_ok=True)


def resolve_backend_storage_path(path_or_url: str | Path) -> Path:
    raw = str(path_or_url or "").strip()
    if not raw:
        return BACKEND_DIR

    if raw.startswith("/static/"):
        return APP_DIR / raw.lstrip("/")

    if raw.startswith("/media/"):
        relative_path = raw.replace("/media/", "", 1)
        return DATA_COMMUNITY_DIR / relative_path

    path = Path(raw)
    if path.is_absolute() or PureWindowsPath(raw).is_absolute():
        return path

    return BACKEND_DIR / raw.lstrip("/")


def normalize_label(text: str) -> str:
    if not text:
        return "unknown"

    normalized = text.replace("đ", "d").replace("Đ", "D")
    normalized = unicodedata.normalize("NFKD", normalized)
    normalized = normalized.encode("ascii", "ignore").decode("utf-8")
    normalized = normalized.lower()
    normalized = re.sub(r"[^a-z0-9]+", "_", normalized)
    normalized = normalized.strip("_")
    return normalized or "unknown"


def canonicalize_class_label(label: str) -> str:
    if not label:
        return "unknown"

    raw = label.strip()
    if "__" in raw:
        parts = raw.split("__")
    elif ":" in raw:
        parts = raw.split(":", 1)
    else:
        return normalize_label(raw)

    normalized_parts = [normalize_label(part) for part in parts if normalize_label(part)]
    if not normalized_parts:
        return "unknown"
    if len(normalized_parts) == 1:
        return normalized_parts[0]
    return "__".join(normalized_parts)


def build_class_label(plant_name: str, disease_name: str) -> str:
    plant_label = normalize_label(plant_name)
    disease_label = normalize_label(disease_name)

    if not disease_label or plant_label == disease_label:
        return plant_label
    return f"{plant_label}__{disease_label}"


def label_to_display_name(label: str) -> str:
    canonical = canonicalize_class_label(label)
    if "__" not in canonical:
        return canonical.replace("_", " ").title()

    plant, disease = canonical.split("__", 1)
    return f"{plant.replace('_', ' ').title()}: {disease.replace('_', ' ').title()}"


def load_disease_mapping() -> dict[str, dict[str, Any]]:
    try:
        from app.db.session import SessionLocal
        from app.services.knowledge_base_service import knowledge_base_service

        db = SessionLocal()
        try:
            mapping = knowledge_base_service.get_mapping(db, bootstrap_if_missing=True)
            if mapping:
                return mapping
        finally:
            db.close()
    except Exception:
        pass

    if not MAPPING_FILE.exists():
        return {}

    with open(MAPPING_FILE, "r", encoding="utf-8") as file_obj:
        raw_mapping = json.load(file_obj)

    normalized_mapping: dict[str, dict[str, Any]] = {}
    for raw_key, value in raw_mapping.items():
        canonical_key = canonicalize_class_label(raw_key)
        if isinstance(value, dict):
            normalized_mapping[canonical_key] = {
                "name": value.get("name") or label_to_display_name(canonical_key),
                "description": value.get("description", "Không có mô tả."),
                "treatment": value.get("treatment", "Đang cập nhật..."),
            }
        else:
            normalized_mapping[canonical_key] = {
                "name": str(value).strip() or label_to_display_name(canonical_key),
                "description": f"Dữ liệu cộng đồng cho {label_to_display_name(canonical_key)}.",
                "treatment": "Đang cập nhật phác đồ điều trị từ AI...",
            }
    return normalized_mapping


def save_disease_mapping(mapping: dict[str, dict[str, Any]]) -> None:
    normalized_mapping: dict[str, dict[str, Any]] = {}
    for raw_key, value in mapping.items():
        canonical_key = canonicalize_class_label(raw_key)
        normalized_mapping[canonical_key] = {
            "name": value.get("name") or label_to_display_name(canonical_key),
            "description": value.get("description", "Không có mô tả."),
            "treatment": value.get("treatment", "Đang cập nhật..."),
        }

    with open(MAPPING_FILE, "w", encoding="utf-8") as file_obj:
        json.dump(normalized_mapping, file_obj, ensure_ascii=False, indent=4)


def ensure_mapping_entry(
    label: str,
    display_name: str | None = None,
    *,
    mapping: dict[str, dict[str, Any]] | None = None,
) -> dict[str, dict[str, Any]]:
    canonical_label = canonicalize_class_label(label)
    mapping_data = mapping if mapping is not None else load_disease_mapping()

    if canonical_label not in mapping_data:
        mapping_data[canonical_label] = {
            "name": display_name or label_to_display_name(canonical_label),
            "description": f"Dữ liệu cộng đồng cho {display_name or label_to_display_name(canonical_label)}.",
            "treatment": "Đang cập nhật phác đồ điều trị từ AI...",
        }
    return mapping_data


def iter_image_files(directory: Path) -> Iterable[Path]:
    if not directory.exists():
        return []
    return (
        path
        for path in sorted(directory.iterdir())
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )


def fingerprint_file(path: Path) -> str:
    digest = sha256()
    with open(path, "rb") as file_obj:
        for chunk in iter(lambda: file_obj.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_image_bytes(
    image_bytes: bytes,
    *,
    max_bytes: int | None = None,
    max_dimension: int | None = None,
    quality: int = 90,
) -> bytes:
    if not image_bytes:
        raise ValueError("Ảnh rỗng hoặc không hợp lệ.")
    if max_bytes and len(image_bytes) > max_bytes:
        raise ValueError(f"Ảnh vượt quá giới hạn {max_bytes // (1024 * 1024)}MB.")

    with Image.open(io.BytesIO(image_bytes)) as image:
        image = ImageOps.exif_transpose(image)
        if image.mode != "RGB":
            image = image.convert("RGB")

        if max_dimension and max(image.size) > max_dimension:
            image.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)

        normalized_buffer = io.BytesIO()
        image.save(normalized_buffer, format="JPEG", quality=quality, optimize=True)

    normalized_bytes = normalized_buffer.getvalue()
    if len(normalized_bytes) < 100:
        raise ValueError("Ảnh quá nhỏ hoặc không đủ dữ liệu để xử lý.")
    if max_bytes and len(normalized_bytes) > max_bytes:
        raise ValueError(f"Ảnh sau khi chuẩn hóa vẫn vượt quá {max_bytes // (1024 * 1024)}MB.")
    return normalized_bytes


def save_normalized_image(
    image_bytes: bytes,
    target_dir: Path,
    *,
    source: str,
) -> Path:
    ensure_directories()
    normalized_bytes = normalize_image_bytes(
        image_bytes,
        max_bytes=cai_dat.MAX_UPLOAD_IMAGE_BYTES,
        max_dimension=cai_dat.MAX_IMAGE_DIMENSION,
    )
    return persist_normalized_image_bytes(normalized_bytes, target_dir, source=source)


def persist_normalized_image_bytes(
    normalized_bytes: bytes,
    target_dir: Path,
    *,
    source: str,
) -> Path:
    ensure_directories()
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}_{normalize_label(source)}.jpg"
    target_path = target_dir / filename
    target_path.write_bytes(normalized_bytes)
    return target_path


def save_labelled_image(
    image_bytes: bytes,
    label: str,
    *,
    display_name: str | None = None,
    source: str = "upload",
    split: str = "train",
) -> str:
    ensure_directories()
    canonical_label = canonicalize_class_label(label)
    if split == "pending":
        root_dir = IMAGES_PENDING_DIR
    elif split == "rejected":
        root_dir = IMAGES_REJECTED_DIR
    elif split == "val":
        root_dir = IMAGES_VAL_DIR
    else:
        root_dir = IMAGES_TRAIN_DIR
    class_dir = root_dir / canonical_label
    saved_path = save_normalized_image(image_bytes, class_dir, source=source)

    mapping = ensure_mapping_entry(canonical_label, display_name)
    save_disease_mapping(mapping)
    update_disease_mapping(canonical_label, display_name or label_to_display_name(canonical_label))
    return str(saved_path)


def save_community_image(
    image_bytes: bytes,
    plant_name: str,
    disease_name: str,
    source: str = "upload",
    split: str = "train",
) -> str:
    full_label = build_class_label(plant_name, disease_name)
    display_name = f"{plant_name.strip()}: {disease_name.strip()}"
    return save_labelled_image(
        image_bytes,
        full_label,
        display_name=display_name,
        source=source,
        split=split,
    )

def update_disease_mapping(label: str, display_name: str) -> None:
    canonical_label = canonicalize_class_label(label)
    plant_name, disease_name = label_to_display_name(canonical_label).split(":", 1) if ":" in label_to_display_name(canonical_label) else (display_name, display_name)
    try:
        from app.db.session import SessionLocal
        from app.services.knowledge_base_service import knowledge_base_service

        db = SessionLocal()
        try:
            entry = knowledge_base_service.get_or_create_entry(
                db,
                plant_name=(plant_name or display_name).strip(),
                disease_name=(disease_name or display_name).strip(),
                source="mapping_sync",
                enqueue_enrichment=True,
            )
        finally:
            db.close()
    except Exception:
        mapping = load_disease_mapping()
        mapping = ensure_mapping_entry(canonical_label, display_name, mapping=mapping)
        save_disease_mapping(mapping)
