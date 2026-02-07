import os
from pathlib import Path
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    GEMINI_API_KEY: str = "[ENCRYPTION_KEY]"
    BASE_DIR: Path = Path(__file__).resolve().parent.parent
    MODEL_DIR: Path = BASE_DIR.parent / "model_weights"
    UPLOAD_DIR: Path = BASE_DIR / "static" / "uploads"
    DATA_COMMUNITY_DIR: Path = BASE_DIR.parent / "data_community"
    YOLO_MODEL_PATH: str = "model_weights/yolo_leaf_model.pt"
    GEMINI_MODEL: str = "gemma-3-12b-it"
    GEMINI_TEMPERATURE: float = 0.7
    DATABASE_URL: str = "sqlite:///./leaf_check.db"
    SECRET_KEY: str = "sucre_secret_key_change_me_in_production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7
    class Config:
        env_file = ".env"
        case_sensitive = True

cai_dat = Settings()
