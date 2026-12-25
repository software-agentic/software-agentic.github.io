"""ビュー共通のヘルパー."""

from __future__ import annotations

from datetime import datetime
from functools import wraps

from flask import Response, abort
from flask_login import current_user


def admin_required(view):
    """管理者のみ許可するデコレーター (FR-02)."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            abort(401)
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def parse_int(value: str | None, default: int = 0, minimum: int | None = None) -> int:
    try:
        number = int(str(value).strip().replace(",", ""))
    except (TypeError, ValueError):
        return default
    if minimum is not None and number < minimum:
        return default
    return number


def parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M", "%Y/%m/%d"):
        try:
            return datetime.strptime(value.strip(), fmt)
        except ValueError:
            continue
    return None


def csv_response(content: str, filename: str) -> Response:
    """Excel でも文字化けしないよう BOM 付き UTF-8 で返す."""
    return Response(
        "﻿" + content,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
