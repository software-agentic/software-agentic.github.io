"""認証関連のルート（FR-AUTH-01〜04）。"""

from __future__ import annotations

from urllib.parse import urlparse

from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..models import User, db
from ..security import current_user, login_user, logout_user

bp = Blueprint("auth", __name__)


def _safe_next(target: str | None) -> str:
    """オープンリダイレクトを防ぎ、同一サイト内のパスのみ許可する。"""
    if not target:
        return url_for("main.dashboard")
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc or not parsed.path.startswith("/"):
        return url_for("main.dashboard")
    return target


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user() is not None:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        user = db.session.query(User).filter_by(username=username).one_or_none()
        if user is None or not user.check_password(password):
            # FR-AUTH-02: 認証失敗時はエラーメッセージを表示して拒否する
            flash("ユーザー名またはパスワードが正しくありません。", "danger")
            return render_template("login.html", username=username), 401
        login_user(user)
        flash(f"{user.username} さんとしてログインしました。", "success")
        return redirect(_safe_next(request.args.get("next")))
    return render_template("login.html", username="")


@bp.post("/logout")
def logout():
    """FR-AUTH-03 / NFR-USA-04: 画面側で確認ダイアログを表示した上で POST される。"""
    logout_user()
    flash("ログアウトしました。", "success")
    return redirect(url_for("auth.login"))
