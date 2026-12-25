"""アプリケーション設定。

NFR-MAI-02: 環境依存の設定（SECRET_KEY・データ保存先）は環境変数で管理し、ハードコードしない。
NFR-REL-01: DATA_DIR に Railway の永続ボリュームのマウントパスを指定することで、
            再起動・再デプロイ後もデータが保持される。
"""

from __future__ import annotations

import os
import secrets
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _bool_env(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def database_uri() -> str:
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    data_dir = Path(os.environ.get("DATA_DIR", BASE_DIR / "data"))
    data_dir.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{(data_dir / 'inventory.db').as_posix()}"


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # NFR-SEC-05: セッションは署名付き Cookie で管理する
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    # NFR-SEC-01: HTTPS 経由のみで Cookie を送信する（ローカル開発時は無効化可能）
    SESSION_COOKIE_SECURE = _bool_env("SESSION_COOKIE_SECURE", not _bool_env("FLASK_DEBUG", False))
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_CONTENT_LENGTH", 8 * 1024 * 1024))
    CSRF_ENABLED = True

    @staticmethod
    def init_app(app) -> None:
        app.config["SQLALCHEMY_DATABASE_URI"] = database_uri()


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test-secret-key"
    SESSION_COOKIE_SECURE = False
    WTF_CSRF = False

    @staticmethod
    def init_app(app) -> None:
        app.config.setdefault("SQLALCHEMY_DATABASE_URI", "sqlite:///:memory:")
