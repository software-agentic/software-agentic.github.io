"""ユーザー管理・バックアップ (FR-02, NFR-05)."""

from __future__ import annotations

import shutil
import tempfile
from datetime import datetime
from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy import text

from ..models import ROLE_ADMIN, ROLE_USER, User, db
from .helpers import admin_required

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/users")
@login_required
@admin_required
def users():
    all_users = User.query.order_by(User.username).all()
    return render_template("admin/users.html", users=all_users)


@bp.route("/users/new", methods=["GET", "POST"])
@login_required
@admin_required
def create_user():
    data = {"username": "", "display_name": "", "role": ROLE_USER}
    if request.method == "POST":
        data = {
            "username": (request.form.get("username") or "").strip(),
            "display_name": (request.form.get("display_name") or "").strip(),
            "role": request.form.get("role") if request.form.get("role") in (ROLE_ADMIN, ROLE_USER) else ROLE_USER,
        }
        password = request.form.get("password") or ""
        errors = []
        if not data["username"]:
            errors.append("ユーザーIDは必須です。")
        elif User.query.filter_by(username=data["username"]).first():
            errors.append("このユーザーIDは既に使われています。")
        if len(password) < 8:
            errors.append("パスワードは8文字以上で入力してください。")

        if errors:
            for message in errors:
                flash(message, "danger")
        else:
            user = User(**data)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash(f"ユーザー「{user.username}」を追加しました。", "success")
            return redirect(url_for("admin.users"))
    return render_template("admin/user_form.html", data=data)


@bp.post("/users/<int:user_id>/toggle")
@login_required
@admin_required
def toggle_user(user_id: int):
    """ユーザーの有効化・無効化 (FR-02)."""
    user = db.session.get(User, user_id) or abort(404)
    if user.id == current_user.id:
        flash("自分自身を無効化することはできません。", "danger")
        return redirect(url_for("admin.users"))
    if user.is_active and user.is_admin and User.query.filter_by(role=ROLE_ADMIN, is_active=True).count() <= 1:
        flash("有効な管理者が0人になるため無効化できません。", "danger")
        return redirect(url_for("admin.users"))

    user.is_active = not user.is_active
    db.session.commit()
    flash(
        f"ユーザー「{user.username}」を{'有効化' if user.is_active else '無効化'}しました。",
        "success",
    )
    return redirect(url_for("admin.users"))


@bp.route("/users/<int:user_id>/password", methods=["GET", "POST"])
@login_required
@admin_required
def reset_password(user_id: int):
    """パスワード再設定 (FR-02)."""
    user = db.session.get(User, user_id) or abort(404)
    if request.method == "POST":
        password = request.form.get("password") or ""
        confirm = request.form.get("password_confirm") or ""
        if len(password) < 8:
            flash("パスワードは8文字以上で入力してください。", "danger")
        elif password != confirm:
            flash("確認用パスワードが一致しません。", "danger")
        else:
            user.set_password(password)
            db.session.commit()
            flash(f"ユーザー「{user.username}」のパスワードを再設定しました。", "success")
            return redirect(url_for("admin.users"))
    return render_template("admin/password_form.html", user=user)


@bp.route("/backup")
@login_required
@admin_required
def backup():
    """SQLite データベースのバックアップをダウンロードする (NFR-05)."""
    uri = current_app.config["SQLALCHEMY_DATABASE_URI"]
    if not uri.startswith("sqlite:///") or uri.endswith(":memory:"):
        flash("このデータベースではバックアップをダウンロードできません。", "danger")
        return redirect(url_for("admin.users"))

    source = Path(uri.replace("sqlite:///", "", 1))
    tmp_dir = Path(tempfile.mkdtemp())
    destination = tmp_dir / "inventory-backup.db"
    # WAL 中のデータも含めた一貫性のあるコピーを作る
    db.session.execute(text("PRAGMA wal_checkpoint(FULL)"))
    db.session.commit()
    shutil.copy2(source, destination)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return send_file(
        destination,
        as_attachment=True,
        download_name=f"inventory-{stamp}.db",
        mimetype="application/octet-stream",
    )
