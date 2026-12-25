"""ユーザー管理（管理者専用、FR-ADM-01〜04 / FR-AUTH-06）。"""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..models import MIN_PASSWORD_LENGTH, Transaction, User, db
from ..security import admin_required, current_user
from ..services import InventoryError

bp = Blueprint("admin", __name__, url_prefix="/admin")


def _validate_password(password: str, confirm: str | None = None) -> None:
    """FR-ADM-04: パスワードは6文字以上。"""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise InventoryError(f"パスワードは{MIN_PASSWORD_LENGTH}文字以上で入力してください。")
    if confirm is not None and password != confirm:
        raise InventoryError("パスワードが一致しません。")


@bp.get("/users")
@admin_required
def users():
    return render_template(
        "admin/users.html",
        users=db.session.query(User).order_by(User.username).all(),
        me=current_user(),
    )


@bp.post("/users")
@admin_required
def create_user():
    """FR-ADM-01"""
    username = (request.form.get("username") or "").strip()
    password = request.form.get("password") or ""
    is_admin = bool(request.form.get("is_admin"))
    try:
        if not username:
            raise InventoryError("ユーザー名は必須です。")
        if db.session.query(User.id).filter_by(username=username).first():
            raise InventoryError(f"ユーザー名「{username}」は既に使用されています。")
        _validate_password(password, request.form.get("password_confirm"))
    except InventoryError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("admin.users"))

    user = User(username=username, is_admin=is_admin)
    user.set_password(password)  # FR-AUTH-05
    db.session.add(user)
    db.session.commit()
    flash(f"ユーザー「{username}」を追加しました。", "success")
    return redirect(url_for("admin.users"))


@bp.post("/users/<int:user_id>/password")
@admin_required
def reset_password(user_id: int):
    """FR-ADM-03"""
    user = db.get_or_404(User, user_id)
    password = request.form.get("password") or ""
    try:
        _validate_password(password, request.form.get("password_confirm"))
    except InventoryError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("admin.users"))
    user.set_password(password)
    db.session.commit()
    flash(f"ユーザー「{user.username}」のパスワードをリセットしました。", "success")
    return redirect(url_for("admin.users"))


@bp.post("/users/<int:user_id>/delete")
@admin_required
def delete_user(user_id: int):
    """FR-ADM-02: 自分自身は削除できない。"""
    user = db.get_or_404(User, user_id)
    if user.id == current_user().id:
        flash("自分自身は削除できません。", "danger")
        return redirect(url_for("admin.users"))
    if db.session.query(Transaction.id).filter_by(user_id=user.id).first() is not None:
        # DR-02: 監査証跡（操作者）を失わないため、履歴を持つユーザーは削除しない
        flash(
            f"ユーザー「{user.username}」には入出庫履歴があるため、監査証跡保持のため削除できません。",
            "danger",
        )
        return redirect(url_for("admin.users"))
    username = user.username
    db.session.delete(user)
    db.session.commit()
    flash(f"ユーザー「{username}」を削除しました。", "success")
    return redirect(url_for("admin.users"))
