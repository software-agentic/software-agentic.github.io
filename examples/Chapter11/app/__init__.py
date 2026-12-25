"""部品在庫管理システム: アプリケーションファクトリ."""

from __future__ import annotations

import os

from flask import Flask, render_template
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import event
from sqlalchemy.engine import Engine

from .config import CONFIGS
from .models import ROLE_ADMIN, TX_LABELS, User, db

login_manager = LoginManager()
csrf = CSRFProtect()


@event.listens_for(Engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):  # pragma: no cover
    """SQLite の外部キー制約を有効化し、並行アクセス性能を高める."""
    try:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()
    except Exception:  # noqa: BLE001 - SQLite 以外では無視する
        pass


def create_app(config_name: str | None = None) -> Flask:
    config_name = config_name or os.environ.get("FLASK_CONFIG", "production")
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(CONFIGS[config_name]())

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "ログインしてください。"
    login_manager.login_message_category = "warning"
    login_manager.session_protection = "strong"

    @login_manager.user_loader
    def load_user(user_id: str):
        return db.session.get(User, int(user_id))

    from .views import admin, auth, dashboard, parts, transactions

    app.register_blueprint(auth.bp)
    app.register_blueprint(dashboard.bp)
    app.register_blueprint(parts.bp)
    app.register_blueprint(transactions.bp)
    app.register_blueprint(admin.bp)

    app.jinja_env.globals["TX_LABELS"] = TX_LABELS

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("error.html", code=404, message="ページが見つかりません。"), 404

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("error.html", code=403, message="権限がありません。"), 403

    @app.errorhandler(413)
    def too_large(_error):
        return (
            render_template("error.html", code=413, message="ファイルサイズが大きすぎます。"),
            413,
        )

    with app.app_context():
        db.create_all()
        _ensure_admin(app)

    return app


def _ensure_admin(app: Flask) -> None:
    """初期管理者アカウントを作成する（存在しない場合のみ）."""
    if User.query.filter_by(role=ROLE_ADMIN).first():
        return
    username = app.config["ADMIN_USERNAME"]
    if User.query.filter_by(username=username).first():
        return
    admin = User(username=username, display_name="管理者", role=ROLE_ADMIN)
    admin.set_password(app.config["ADMIN_PASSWORD"])
    db.session.add(admin)
    db.session.commit()
    app.logger.info("初期管理者アカウント '%s' を作成しました。", username)
