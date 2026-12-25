"""pytest 共通フィクスチャ."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from app.models import ROLE_ADMIN, ROLE_USER, Part, User, db  # noqa: E402

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin1234"
USER_USERNAME = "taro"
USER_PASSWORD = "taro12345"


@pytest.fixture
def app():
    application = create_app("testing")
    with application.app_context():
        user = User(username=USER_USERNAME, display_name="山田太郎", role=ROLE_USER)
        user.set_password(USER_PASSWORD)
        db.session.add(user)
        db.session.commit()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def auth(client):
    """ログイン・ログアウトを行うヘルパー."""

    class Auth:
        def login(self, username: str = USER_USERNAME, password: str = USER_PASSWORD):
            return client.post(
                "/login",
                data={"username": username, "password": password},
                follow_redirects=True,
            )

        def login_admin(self):
            return self.login(ADMIN_USERNAME, ADMIN_PASSWORD)

        def logout(self):
            return client.post("/logout", follow_redirects=True)

    return Auth()


@pytest.fixture
def part(app):
    """在庫 10 個・発注点 5 の部品を用意する."""
    item = Part(
        part_number="R-1001",
        name="抵抗 10kΩ",
        category="抵抗",
        unit_price=5,
        reorder_point=5,
        location="A-1-1",
        quantity=10,
    )
    db.session.add(item)
    db.session.commit()
    return item
