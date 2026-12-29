from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
_ENV_FILE = _BACKEND_DIR / ".env"


class Settings(BaseSettings):
    """Application settings loaded from backend/.env and environment variables."""

    app_name: str = "FLUENTO API"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:3000,http://localhost:8080"

    # Local SQLite database & file storage
    database_path: str = str(_BACKEND_DIR / "fluento.db")
    storage_dir: str = str(_BACKEND_DIR / "storage")

    # JWT authentication
    jwt_secret_key: str = "fluento-local-dev-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 10080  # 7 days

    # Google Gemini API (Server-side only)
    gemini_api_key: str = ""

    # Google Cloud Speech-to-Text & Text-to-Speech (Server-side only)
    google_application_credentials: str = ""

    # Azure AI Speech Pronunciation Assessment (Server-side only)
    azure_speech_key: str = ""
    azure_speech_region: str = "eastus"

    # Audio Upload Limits
    max_audio_size_mb: int = 10

    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resolved_gemini_key(self) -> str:
        val = self.gemini_api_key.strip().strip('"').strip("'")
        if val in ("", "your-gemini-api-key"):
            return ""
        return val

    @property
    def resolved_azure_key(self) -> str:
        val = self.azure_speech_key.strip().strip('"').strip("'")
        if val in ("", "your-azure-speech-key"):
            return ""
        return val


@lru_cache
def get_settings() -> Settings:
    return Settings()
