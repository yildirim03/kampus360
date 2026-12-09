"""Kampüs360 uygulama yapılandırması."""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_environment() -> None:
    """Yerel `.env` dosyası mevcutsa ortam değişkenlerine yükler (mevcut değerleri ezmez)."""
    env_path = PROJECT_ROOT / ".env"
    if env_path.is_file():
        load_dotenv(dotenv_path=env_path, override=False)


class BaseConfig:
    """Tüm çalışma ortamları için temel Flask yapılandırması."""

    APP_NAME = "Kampüs360"
    TESTING = False
    JSON_AS_ASCII = False

    def __init__(self) -> None:
        _load_environment()
        self.SECRET_KEY = os.getenv("SECRET_KEY", "")
        self.DEFAULT_CAMPUS_CODE = os.getenv("DEFAULT_CAMPUS_CODE", "sau_esentepe")

        self.DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
        self.DB_PORT = int(os.getenv("DB_PORT", "5432"))
        self.DB_NAME = os.getenv("DB_NAME", "kampus360")
        self.DB_USER = os.getenv("DB_USER", "kampus360_app")
        self.DB_PASSWORD = os.getenv("DB_PASSWORD", "")

        self.UPLOAD_DIR = str(PROJECT_ROOT / os.getenv("UPLOAD_DIR", "uploads/issues"))
        max_mb = int(os.getenv("MAX_UPLOAD_MB", "5"))
        self.MAX_CONTENT_LENGTH = max_mb * 1024 * 1024

        self.GEOSERVER_BASE_URL = os.getenv(
            "GEOSERVER_BASE_URL", "http://127.0.0.1:8080/geoserver"
        )
        self.GEOSERVER_WORKSPACE = os.getenv("GEOSERVER_WORKSPACE", "kampus360")

        self.SESSION_COOKIE_HTTPONLY = True
        self.SESSION_COOKIE_SAMESITE = "Lax"
        self.SESSION_IDLE_TIMEOUT_SECONDS = max(
            60, int(os.getenv("SESSION_IDLE_TIMEOUT_SECONDS", "1800"))
        )
        self.SESSION_ABSOLUTE_TIMEOUT_SECONDS = max(
            300, int(os.getenv("SESSION_ABSOLUTE_TIMEOUT_SECONDS", "28800"))
        )
        self.PERMANENT_SESSION_LIFETIME = timedelta(
            seconds=self.SESSION_ABSOLUTE_TIMEOUT_SECONDS
        )

        self.RATE_LIMIT_ENABLED = (
            os.getenv("RATE_LIMIT_ENABLED", "true").strip().lower()
            not in {"0", "false", "no"}
        )
        self.RATE_LIMIT_AUTH_MAX = int(os.getenv("RATE_LIMIT_AUTH_MAX", "15"))
        self.RATE_LIMIT_AUTH_WINDOW = int(os.getenv("RATE_LIMIT_AUTH_WINDOW", "60"))
        self.RATE_LIMIT_ISSUE_MAX = int(os.getenv("RATE_LIMIT_ISSUE_MAX", "10"))
        self.RATE_LIMIT_ISSUE_WINDOW = int(os.getenv("RATE_LIMIT_ISSUE_WINDOW", "60"))

    @property
    def DB_CONNINFO(self) -> dict[str, object]:
        return {
            "host": self.DB_HOST,
            "port": self.DB_PORT,
            "dbname": self.DB_NAME,
            "user": self.DB_USER,
            "password": self.DB_PASSWORD,
            "connect_timeout": 5,
        }


class TestingConfig(BaseConfig):
    """Yalnızca yalıtılmış test veritabanına ve ayrı test rolüne bağlanan yapılandırma."""

    TESTING = True

    def __init__(self) -> None:
        super().__init__()
        self.DB_HOST = os.getenv("TEST_DB_HOST", self.DB_HOST)
        self.DB_PORT = int(os.getenv("TEST_DB_PORT", str(self.DB_PORT)))
        self.DB_NAME = os.getenv("TEST_DB_NAME", "kampus360_test")
        self.DB_USER = os.getenv("TEST_DB_USER", "kampus360_test_app")
        self.DB_PASSWORD = os.getenv("TEST_DB_PASSWORD", "")
        if not self.SECRET_KEY:
            self.SECRET_KEY = "test-only-ephemeral-secret-key"
        # Mevcut entegrasyon testlerini etkilememek için testlerde varsayılan kapalıdır;
        # hız sınırlandırma testleri bu ayarı açıkça etkinleştirir.
        self.RATE_LIMIT_ENABLED = False
