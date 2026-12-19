"""Environment driven configuration for ScholarMatch AI.

All credentials are read from environment variables (optionally via python-dotenv).
No secret or database credential is stored in source code.
"""

import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()


def _bool(value, default=False):
    if value is None or value == "":
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


class BaseConfig:
    SECRET_KEY = os.environ.get("SECRET_KEY") or "development-only-secret-change-me"
    APP_NAME = "ScholarMatch AI"

    MONGODB_URI = os.environ.get("MONGODB_URI", "")
    MONGODB_DB = os.environ.get("MONGODB_DB") or "scholarmatch_ai"
    # Flask-PyMongo reads these keys.
    MONGO_URI = MONGODB_URI
    MONGO_DBNAME = MONGODB_DB
    MONGO_CONNECT_TIMEOUT_MS = 5000
    MONGO_SERVER_SELECTION_TIMEOUT_MS = 5000

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _bool(os.environ.get("COOKIE_SECURE"), False)
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_DURATION = timedelta(days=14)
    PREFERRED_URL_SCHEME = "https" if SESSION_COOKIE_SECURE else "http"

    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024

    ADMIN_EMAIL = (os.environ.get("ADMIN_EMAIL") or "").strip().lower()
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD") or ""

    MAIL_SERVER = os.environ.get("MAIL_SERVER") or ""
    MAIL_PORT = int(os.environ.get("MAIL_PORT") or 587)
    MAIL_USE_TLS = _bool(os.environ.get("MAIL_USE_TLS"), True)
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME") or ""
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD") or ""
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER") or MAIL_USERNAME

    AI_API_KEY = os.environ.get("AI_API_KEY") or ""
    AI_API_URL = os.environ.get("AI_API_URL") or ""
    AI_MODEL = os.environ.get("AI_MODEL") or ""

    LOGIN_MAX_FAILED_ATTEMPTS = int(os.environ.get("LOGIN_MAX_FAILED_ATTEMPTS") or 10)
    LOGIN_LOCKOUT_SECONDS = int(os.environ.get("LOGIN_LOCKOUT_SECONDS") or 900)

    TESTING = False
    DEBUG = False


class DevelopmentConfig(BaseConfig):
    DEBUG = True
    SESSION_COOKIE_SECURE = _bool(os.environ.get("COOKIE_SECURE"), False)
    PREFERRED_URL_SCHEME = "https" if SESSION_COOKIE_SECURE else "http"


class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    WTF_CSRF_ENABLED = False
    SESSION_COOKIE_SECURE = False
    MONGODB_URI = os.environ.get("TEST_MONGODB_URI") or "mongodb://127.0.0.1:27017"
    MONGODB_DB = os.environ.get("TEST_MONGODB_DB") or "scholarmatch_test"
    MONGO_URI = MONGODB_URI
    MONGO_DBNAME = MONGODB_DB
    SECRET_KEY = "test-only-secret"
    MAIL_SERVER = ""
    AI_API_KEY = ""
    AI_API_URL = ""


class ProductionConfig(BaseConfig):
    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = True
    PREFERRED_URL_SCHEME = "https"


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}


def get_config(name=None):
    return config_by_name.get((name or os.environ.get("FLASK_CONFIG") or "default").lower(), DevelopmentConfig)
