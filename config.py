"""Application configuration loaded from environment variables."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent


def _bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    """Base configuration shared across environments."""

    SECRET_KEY: str = os.environ.get("SECRET_KEY", "dev-secret-key-change-me")

    UPLOAD_FOLDER: Path = BASE_DIR / os.environ.get("UPLOAD_FOLDER", "uploads")
    OUTPUT_FOLDER: Path = BASE_DIR / os.environ.get("OUTPUT_FOLDER", "converted")
    TEMP_FOLDER: Path = BASE_DIR / os.environ.get("TEMP_FOLDER", "temp")
    LOG_FOLDER: Path = BASE_DIR / os.environ.get("LOG_FOLDER", "logs")

    MAX_UPLOAD_SIZE_MB: int = int(os.environ.get("MAX_UPLOAD_SIZE_MB", "50"))
    MAX_CONTENT_LENGTH: int = MAX_UPLOAD_SIZE_MB * 1024 * 1024
    MAX_FILES_PER_BATCH: int = int(os.environ.get("MAX_FILES_PER_BATCH", "20"))

    FILE_RETENTION_MINUTES: int = int(os.environ.get("FILE_RETENTION_MINUTES", "60"))
    CLEANUP_INTERVAL_MINUTES: int = int(os.environ.get("CLEANUP_INTERVAL_MINUTES", "15"))

    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "Lax"
    SESSION_COOKIE_SECURE: bool = _bool(os.environ.get("SESSION_COOKIE_SECURE"), False)
    PERMANENT_SESSION_LIFETIME: int = int(os.environ.get("SESSION_LIFETIME_MINUTES", "120")) * 60

    RATE_LIMIT_DEFAULT: str = os.environ.get("RATE_LIMIT_DEFAULT", "100 per hour")
    RATE_LIMIT_UPLOAD: str = os.environ.get("RATE_LIMIT_UPLOAD", "20 per minute")

    # Origins allowed to call /api/* cross-origin when embedded elsewhere
    # (e.g. as a widget on fastclippingpath.com served from a different subdomain).
    # Comma-separated; empty means same-origin only (no CORS headers added).
    CORS_ALLOWED_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.environ.get("CORS_ALLOWED_ORIGINS", "").split(",")
        if origin.strip()
    ]

    # Set to true when running behind a reverse proxy (nginx/Apache) that sets
    # X-Forwarded-For / X-Forwarded-Proto / X-Forwarded-Prefix.
    TRUST_PROXY: bool = _bool(os.environ.get("TRUST_PROXY"), False)

    # Pillow decompression-bomb guard: reject images above this many pixels.
    MAX_IMAGE_PIXELS: int = 8000 * 8000

    ALLOWED_INPUT_EXTENSIONS: frozenset[str] = frozenset(
        {"jpg", "jpeg", "png", "bmp", "gif", "webp", "tiff", "tif", "ico", "svg", "pdf", "heic", "heif"}
    )
    ALLOWED_OUTPUT_EXTENSIONS: frozenset[str] = frozenset({"jpg", "jpeg", "png", "bmp", "webp", "pdf"})

    @classmethod
    def ensure_storage_dirs(cls) -> None:
        for folder in (cls.UPLOAD_FOLDER, cls.OUTPUT_FOLDER, cls.TEMP_FOLDER, cls.LOG_FOLDER):
            folder.mkdir(parents=True, exist_ok=True)


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = True


class TestingConfig(Config):
    TESTING = True
    DEBUG = True


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}


def get_config() -> type[Config]:
    env = os.environ.get("FLASK_ENV", "development")
    return CONFIG_MAP.get(env, DevelopmentConfig)
