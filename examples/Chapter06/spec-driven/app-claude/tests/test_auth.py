"""認証・アクセス制御のテスト（FR-AUTH-01〜06）。"""

from __future__ import annotations

import pytest

from app.models import User, db
from tests.conftest import ADMIN, MEMBER, login, post


def test_login_success(client):
    """FR-AUTH-01: ユーザー名とパスワードでログインできる。"""
    response = login(client, *ADMIN)
    assert response.status_code == 200
    assert "ダッシュボード" in response.get_data(as_text=True)


def test_login_failure_shows_error(client):
    """FR-AUTH-02: 認証失敗時はエラーメッセージを表示して拒否する。"""
    response = post(
        client,
        "/login",
        {"username": ADMIN[0], "password": "wrong-password"},
        token_path="/login",
    )
    assert response.status_code == 401
    assert "ユーザー名またはパスワードが正しくありません。" in response.get_data(as_text=True)


def test_login_page_has_logout_confirmation_after_login(admin_client):
    """FR-AUTH-03 / NFR-USA-04: ログアウトは確認ダイアログ付きの POST フォーム。"""
    html = admin_client.get("/").get_data(as_text=True)
    assert "ログアウトします。よろしいですか？" in html
    assert 'action="/logout"' in html and 'method="post"' in html


def test_logout(admin_client):
    response = post(admin_client, "/logout", follow_redirects=True)
    assert response.status_code == 200
    assert "ログアウトしました。" in response.get_data(as_text=True)
    assert admin_client.get("/").headers["Location"].startswith("/login")


@pytest.mark.parametrize(
    "path", ["/", "/parts/", "/inventory/", "/inventory/in", "/history/", "/admin/users"]
)
def test_unauthenticated_redirects_to_login(client, path):
    """FR-AUTH-04: 未認証時はログイン画面へリダイレクトする。"""
    response = client.get(path)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_password_is_hashed(app):
    """FR-AUTH-05 / NFR-SEC-02: パスワードは PBKDF2-SHA256 でハッシュ化される。"""
    with app.app_context():
        user = db.session.query(User).filter_by(username=ADMIN[0]).one()
        assert ADMIN[1] not in user.password_hash
        assert user.password_hash.startswith("pbkdf2:sha256")
        assert user.check_password(ADMIN[1])
        assert not user.check_password("wrong")


def test_admin_only_area_forbidden_for_member(member_client):
    """FR-AUTH-06: 管理者のみユーザー管理にアクセスできる。"""
    assert member_client.get("/admin/users").status_code == 403
    assert post(member_client, "/admin/users", {"username": "x", "password": "abcdef"}).status_code == 403


def test_admin_can_access_user_admin(admin_client):
    assert admin_client.get("/admin/users").status_code == 200


def test_member_can_access_normal_pages(member_client):
    for path in ["/", "/parts/", "/inventory/", "/history/"]:
        assert member_client.get(path).status_code == 200


def test_login_rejects_open_redirect(client):
    response = post(
        client,
        "/login?next=https://evil.example.com/",
        {"username": MEMBER[0], "password": MEMBER[1]},
        token_path="/login",
    )
    assert response.headers["Location"] == "/"
