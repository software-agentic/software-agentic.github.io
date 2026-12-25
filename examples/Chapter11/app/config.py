"""アプリケーション設定."""

from __future__ import annotations

import os
from pathlib import Path


def _default_database_uri() -> str:
    """SQLite の配置先を決定する.

    Railway では永続ボリューム `/data` を利用する。ローカルでは `instance/` を使う。
    """
    data_dir = Path(os.environ.get("DATA_DIR", "/data"))
    if not data_dir.exists() or not os.access(data_dir, os.W_OK):
        data_dir = Path(__file__).resolve().parent.parent / "instance"
    data_dir.mkdir(parents=True, exist_ok=True)
    # 相対パスは Flask-SQLAlchemy が instance ディレクトリ基準で解決するため絶対パスにする
    return f"sqlite:///{(data_dir / 'inventory.db').resolve()}"


class BaseConfig:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-me")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # NFR-04: セッションクッキーの保護（HTTPS 前提）
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "1") == "1"
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = None
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024  # CSV アップロード上限 8MB
    BCRYPT_ROUNDS = 12
    # 初期管理者
    ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin1234")

    @property
    def SQLALCHEMY_DATABASE_URI(self) -> str:  # noqa: N802
        return os.environ.get("DATABASE_URL") or _default_database_uri()


class ProductionConfig(BaseConfig):
    pass


class DevelopmentConfig(BaseConfig):
    SESSION_COOKIE_SECURE = False
    DEBUG = True


class TestingConfig(BaseConfig):
    TESTING = True
    WTF_CSRF_ENABLED = False
    SESSION_COOKIE_SECURE = False
    SECRET_KEY = "testing"
    BCRYPT_ROUNDS = 4  # テストを高速化するためコストを下げる

    @property
    def SQLALCHEMY_DATABASE_URI(self) -> str:  # noqa: N802
        return "sqlite:///:memory:"


CONFIGS = {
    "production": ProductionConfig,
    "development": DevelopmentConfig,
    "testing": TestingConfig,
}
