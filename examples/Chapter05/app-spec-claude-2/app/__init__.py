"""Flask アプリケーションファクトリ。"""

from __future__ import annotations

import os

from flask import Flask, flash, redirect, render_template, request, url_for

from .config import Config, TestConfig
from .models import TX_IN, TX_OUT, Part, PartPriceHistory, User, db
from .security import csrf_token, current_user, verify_csrf
from .views import admin, auth, history, inventory, main, parts

__all__ = ["create_app", "Config", "TestConfig"]


def create_app(config_object: type[Config] | None = None, **overrides) -> Flask:
    app = Flask(__name__)
    config_object = config_object or Config
    app.config.from_object(config_object)
    config_object.init_app(app)
    app.config.update(overrides)

    db.init_app(app)

    for blueprint in (main.bp, auth.bp, parts.bp, inventory.bp, history.bp, admin.bp):
        app.register_blueprint(blueprint)

    app.before_request(verify_csrf)

    @app.context_processor
    def inject_globals():
        return {
            "current_user": current_user(),
            "csrf_token": csrf_token,
            "TX_IN": TX_IN,
            "TX_OUT": TX_OUT,
        }

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("error.html", code=403, message="この操作を行う権限がありません。"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("error.html", code=404, message="ページが見つかりません。"), 404

    @app.errorhandler(400)
    def bad_request(error):
        message = getattr(error, "description", "リクエストが不正です。")
        return render_template("error.html", code=400, message=message), 400

    @app.errorhandler(413)
    def too_large(error):
        flash("アップロードファイルのサイズが大きすぎます。", "danger")
        return redirect(request.referrer or url_for("main.dashboard")), 302

    register_cli(app)

    with app.app_context():
        db.create_all()
        ensure_price_history()
        if not app.config.get("TESTING"):
            ensure_initial_admin(app)

    return app


def ensure_price_history() -> None:
    """単価履歴を持たない既存部品に、登録日を適用開始日とする初期履歴を投入する。"""
    has_history = {part_id for (part_id,) in db.session.query(PartPriceHistory.part_id).distinct()}
    missing = db.session.query(Part).filter(~Part.id.in_(has_history)).all() if has_history else db.session.query(Part).all()
    if not missing:
        return
    for part in missing:
        db.session.add(
            PartPriceHistory(
                part=part,
                unit_price=part.unit_price,
                effective_date=part.created_at.date(),
            )
        )
    db.session.commit()


def ensure_initial_admin(app: Flask) -> None:
    """初期管理者を環境変数から作成する（既存ユーザーがいる場合は何もしない）。"""
    if db.session.query(User.id).first() is not None:
        return
    username = os.environ.get("ADMIN_USERNAME", "admin")
    password = os.environ.get("ADMIN_PASSWORD", "admin123")
    user = User(username=username, is_admin=True)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    app.logger.warning(
        "初期管理者ユーザー '%s' を作成しました。初回ログイン後にパスワードを変更してください。", username
    )


def register_cli(app: Flask) -> None:
    import click

    @app.cli.command("init-db")
    def init_db():
        """データベースを初期化する。"""
        db.create_all()
        click.echo("データベースを初期化しました。")

    @app.cli.command("create-admin")
    @click.argument("username")
    @click.argument("password")
    def create_admin(username: str, password: str):
        """管理者ユーザーを作成する。"""
        from .models import MIN_PASSWORD_LENGTH

        if len(password) < MIN_PASSWORD_LENGTH:
            raise click.ClickException(f"パスワードは{MIN_PASSWORD_LENGTH}文字以上にしてください。")
        if db.session.query(User.id).filter_by(username=username).first():
            raise click.ClickException(f"ユーザー '{username}' は既に存在します。")
        user = User(username=username, is_admin=True)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo(f"管理者ユーザー '{username}' を作成しました。")
