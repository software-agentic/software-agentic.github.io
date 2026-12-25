"""認証 (FR-01, FR-03)."""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from ..models import User

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        user = User.query.filter_by(username=username).first()
        if user is None or not user.check_password(password):
            flash("ユーザーIDまたはパスワードが正しくありません。", "danger")
        elif not user.is_active:
            flash("このアカウントは無効化されています。管理者にお問い合わせください。", "danger")
        else:
            login_user(user)
            flash(f"ようこそ、{user.label} さん。", "success")
            return redirect(url_for("dashboard.index"))

    return render_template("login.html")


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    flash("ログアウトしました。", "info")
    return redirect(url_for("auth.login"))
