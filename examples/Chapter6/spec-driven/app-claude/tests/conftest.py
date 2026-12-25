"""pytest 共通フィクスチャ。"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import TestConfig, create_app  # noqa: E402
from app.models import Part, User, db  # noqa: E402

ADMIN = ("admin", "admin-pass")
MEMBER = ("member", "member-pass")


@pytest.fixture
def app(tmp_path):
    application = create_app(
        TestConfig, SQLALCHEMY_DATABASE_URI=f"sqlite:///{tmp_path / 'test.db'}"
    )
    with application.app_context():
        db.create_all()
        admin = User(username=ADMIN[0], is_admin=True)
        admin.set_password(ADMIN[1])
        member = User(username=MEMBER[0], is_admin=False)
        member.set_password(MEMBER[1])
        db.session.add_all([admin, member])
        db.session.commit()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def csrf_from(client, path: str = "/login") -> str:
    html = client.get(path).get_data(as_text=True)
    match = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert match, f"CSRFトークンが {path} に見つかりません"
    return match.group(1)


def post(client, path: str, data: dict | None = None, token_path: str = "/", **kwargs):
    """CSRF トークンを付与して POST する。"""
    payload = dict(data or {})
    payload.setdefault("csrf_token", csrf_from(client, token_path))
    return client.post(path, data=payload, **kwargs)


def login(client, username: str = ADMIN[0], password: str = ADMIN[1]):
    return post(
        client,
        "/login",
        {"username": username, "password": password},
        token_path="/login",
        follow_redirects=True,
    )


@pytest.fixture
def admin_client(client):
    login(client, *ADMIN)
    return client


@pytest.fixture
def member_client(client):
    login(client, *MEMBER)
    return client


@pytest.fixture
def part(app):
    with app.app_context():
        item = Part(name="抵抗器", part_number="RES-100", unit_price=50, note="テスト部品")
        db.session.add(item)
        db.session.commit()
        return item.id
