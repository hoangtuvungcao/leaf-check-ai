from pathlib import Path, PureWindowsPath

from pydantic_settings import BaseSettings


ENV_FILE_PATH = Path(__file__).resolve().parents[2] / ".env"


def _looks_like_windows_absolute_path(value: str) -> bool:
    return bool(PureWindowsPath(value).drive)


def _resolve_sqlite_path(raw_path: str, *, base_dir: Path) -> Path:
    normalized = raw_path.replace("\\", "/")
    if _looks_like_windows_absolute_path(normalized):
        return Path(PureWindowsPath(normalized))
    if normalized.startswith("/"):
        return Path(normalized)
    return (base_dir / raw_path).resolve()


def _sqlite_url_from_path(path: Path) -> str:
    normalized = path.as_posix()
    if path.drive or _looks_like_windows_absolute_path(normalized):
        return f"sqlite:///{normalized}"
    return f"sqlite:////{normalized.lstrip('/')}"


def _sqlite_path_from_url(url: str, *, base_dir: Path) -> Path | None:
    if not url.startswith("sqlite:///") or url in {"sqlite:///:memory:", "sqlite://"}:
        return None

    url_without_query = url.split("?", 1)[0]
    if url_without_query.startswith("sqlite:////"):
        raw_path = url_without_query[len("sqlite:////") :]
        if raw_path and not _looks_like_windows_absolute_path(raw_path):
            raw_path = f"/{raw_path.lstrip('/')}"
        return _resolve_sqlite_path(raw_path, base_dir=base_dir)

    raw_path = url_without_query[len("sqlite:///") :]
    if not raw_path:
        return None
    return _resolve_sqlite_path(raw_path, base_dir=base_dir)

class Settings(BaseSettings):
    GEMINI_API_KEY: str = "[ENCRYPTION_KEY]"
    BASE_DIR: Path = Path(__file__).resolve().parent.parent
    BACKEND_DIR: Path = BASE_DIR.parent
    DATASET_DIR: Path = BACKEND_DIR / "dataset"
    BASE_TRAIN_DIR: Path = DATASET_DIR / "train"
    MODEL_DIR: Path = BASE_DIR.parent / "model_weights"
    TRAINED_MODEL_PATH: Path = MODEL_DIR / "yolo_leaf_model.pt"
    INCREMENTAL_MODEL_PATH: Path = MODEL_DIR / "incremental_run" / "weights" / "best.pt"
    TRAINING_DATA_DIR: Path = BACKEND_DIR / "training_data"
    PREPARED_DATASET_DIR: Path = TRAINING_DATA_DIR / "prepared"
    SPLIT_MANIFEST_PATH: Path = TRAINING_DATA_DIR / "split_manifest.json"
    DATA_AUDIT_REPORT_PATH: Path = TRAINING_DATA_DIR / "dataset_audit_report.json"
    TRAINING_REPORT_PATH: Path = TRAINING_DATA_DIR / "latest_training_report.json"
    UPLOAD_DIR: Path = BASE_DIR / "static" / "uploads"
    DATA_COMMUNITY_DIR: Path = BASE_DIR.parent / "data_community"
    COMMUNITY_IMAGES_DIR: Path = DATA_COMMUNITY_DIR / "images"
    COMMUNITY_TRAIN_DIR: Path = COMMUNITY_IMAGES_DIR / "train"
    COMMUNITY_VAL_DIR: Path = COMMUNITY_IMAGES_DIR / "val"
    COMMUNITY_PENDING_DIR: Path = COMMUNITY_IMAGES_DIR / "pending"
    COMMUNITY_REJECTED_DIR: Path = COMMUNITY_IMAGES_DIR / "rejected"
    YOLO_MODEL_PATH: str | None = None
    YOLO_TRAIN_BASE_MODEL: str = "yolov8m-cls.pt"
    GEMINI_MODEL: str = "gemma-3-12b-it"
    GEMINI_TEMPERATURE: float = 0.7
    DATABASE_URL: str | None = None
    SECRET_KEY: str = "sucre_secret_key_change_me_in_production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7
    DEFAULT_CONFIDENCE_THRESHOLD: float = 0.7
    DEFAULT_AUTO_TRAIN_ENABLED: bool = True
    DEFAULT_TRAINING_INTERVAL_HOURS: int = 24
    TRAINING_WORKER_POLL_SECONDS: int = 10
    ENRICHMENT_WORKER_POLL_SECONDS: int = 15
    ENRICHMENT_JOB_TIMEOUT_SECONDS: int = 60
    ENRICHMENT_JOB_MAX_RETRIES: int = 3
    ENRICHMENT_RATE_LIMIT_SECONDS: int = 2
    DEFAULT_EPOCHS: int = 10
    DEFAULT_BATCH_SIZE: int = 16
    TRAIN_VAL_RATIO: float = 0.1
    TRAIN_TEST_RATIO: float = 0.1
    TRAINING_SPLIT_SEED: int = 42
    MIN_SAMPLES_FOR_TEST_SPLIT: int = 5
    MIN_SAMPLES_FOR_VAL_SPLIT: int = 3
    TRAINING_PROMOTION_METRIC: str = "macro_f1"
    MODEL_PROMOTION_MIN_DELTA: float = 0.001
    ENABLE_REBALANCING: bool = True
    REBALANCE_TARGET: str = "median"
    MAX_OVERSAMPLE_FACTOR: int = 4
    MIN_TRAIN_SAMPLES_PER_CLASS: int = 32
    AUG_HSV_H: float = 0.015
    AUG_HSV_S: float = 0.4
    AUG_HSV_V: float = 0.25
    AUG_DEGREES: float = 12.0
    AUG_TRANSLATE: float = 0.08
    AUG_SCALE: float = 0.2
    AUG_SHEAR: float = 2.0
    AUG_FLIPLR: float = 0.5
    AUG_FLIPUD: float = 0.0
    AUG_MIXUP: float = 0.0
    AUG_ERASING: float = 0.1
    MAX_UPLOAD_IMAGE_BYTES: int = 10 * 1024 * 1024
    MAX_IMAGE_DIMENSION: int = 2048
    REQUIRE_MODEL_ON_STARTUP: bool = True
    PREDICTION_TOP_K: int = 3
    CLASSIFICATION_MARGIN_THRESHOLD: float = 0.12
    QUALITY_MIN_WIDTH: int = 224
    QUALITY_MIN_HEIGHT: int = 224
    QUALITY_MIN_BRIGHTNESS: float = 35.0
    QUALITY_MAX_BRIGHTNESS: float = 220.0
    QUALITY_MIN_CONTRAST: float = 12.0
    QUALITY_MIN_EDGE_SCORE: float = 6.0
    QUALITY_BLUR_REVIEW_MAX_CONTRAST: float = 35.0
    QUALITY_SEVERE_BRIGHTNESS_LOW: float = 35.0
    QUALITY_SEVERE_BRIGHTNESS_HIGH: float = 225.0
    QUALITY_SEVERE_EDGE_SCORE: float = 6.0
    QUALITY_SEVERE_CONTRAST: float = 8.0
    PREDICTION_STABILITY_VARIANTS: int = 3
    PREDICTION_STABILITY_TRIGGER_CONFIDENCE: float = 0.95
    PREDICTION_STABILITY_TRIGGER_MARGIN: float = 0.2
    PREDICTION_STABILITY_MIN_AGREEMENT: float = 0.67
    PREDICTION_STABILITY_MIN_MEAN_CONFIDENCE: float = 0.7
    CHAT_SESSION_MAX_MESSAGES: int = 40
    CHAT_SESSION_COMPACTION_KEEP_RECENT: int = 12
    CHAT_SESSION_SUMMARY_MAX_CHARS: int = 4000

    @property
    def configured_model_path(self) -> Path | None:
        if not self.YOLO_MODEL_PATH:
            return None
        path = Path(self.YOLO_MODEL_PATH)
        return path if path.is_absolute() else self.BACKEND_DIR / path

    @property
    def configured_database_url(self) -> str:
        raw = (self.DATABASE_URL or "").strip()
        if not raw:
            return _sqlite_url_from_path((self.BACKEND_DIR / "leaf_check.db").resolve())

        if not raw.startswith("sqlite"):
            return raw

        if raw in {"sqlite:///:memory:", "sqlite://"}:
            return raw

        resolved_path = _sqlite_path_from_url(raw, base_dir=self.BACKEND_DIR)
        if resolved_path is not None:
            return _sqlite_url_from_path(resolved_path)

        return raw

    @property
    def configured_database_path(self) -> Path | None:
        return _sqlite_path_from_url(self.configured_database_url, base_dir=self.BACKEND_DIR)

    @property
    def model_candidate_paths(self) -> list[Path]:
        candidates = [
            self.configured_model_path,
            self.TRAINED_MODEL_PATH,
            self.INCREMENTAL_MODEL_PATH,
        ]
        resolved: list[Path] = []
        for candidate in candidates:
            if candidate and candidate not in resolved:
                resolved.append(candidate)
        return resolved

    class Config:
        env_file = str(ENV_FILE_PATH)
        case_sensitive = True

cai_dat = Settings()
