"""認証・アクセス制御・CSRF 対策のヘルパ。"""

from __future__ import annotations

import secrets
from functools import wraps

from flask import abort, current_app, flash, g, redirect, request, session, url_for

from .models import User

SESSION_USER_KEY = "user_id"
CSRF_SESSION_KEY = "_csrf_token"
CSRF_FIELD_NAME = "csrf_token"


def login_user(user: User) -> None:
    session.clear()
    session[SESSION_USER_KEY] = user.id
    session.permanent = True


def logout_user() -> None:
    session.clear()


def current_user() -> User | None:
    if "current_user" not in g:
        user_id = session.get(SESSION_USER_KEY)
        g.current_user = db_get_user(user_id) if user_id is not None else None
    return g.current_user


def db_get_user(user_id: int) -> User | None:
    from .models import db

    return db.session.get(User, user_id)


def login_required(view):
    """FR-AUTH-04: 未認証ならログイン画面へリダイレクトする。"""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            flash("ログインが必要です。", "warning")
            return redirect(url_for("auth.login", next=request.full_path))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    """FR-AUTH-06: 管理者ロールのみアクセス可能。"""

    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        user = current_user()
        if not user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def csrf_token() -> str:
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token


def verify_csrf() -> None:
    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return
    if not current_app.config.get("CSRF_ENABLED", True):
        return
    submitted = request.form.get(CSRF_FIELD_NAME) or request.headers.get("X-CSRF-Token", "")
    expected = session.get(CSRF_SESSION_KEY, "")
    if not expected or not secrets.compare_digest(str(submitted), str(expected)):
        abort(400, description="不正なリクエスト（CSRFトークン不一致）です。")
