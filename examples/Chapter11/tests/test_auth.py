"""認証・ユーザー管理のテスト (FR-01, FR-02, FR-03, NFR-04)."""

from __future__ import annotations

import pytest

from app.models import ROLE_ADMIN, User, db
from tests.conftest import ADMIN_PASSWORD, ADMIN_USERNAME, USER_PASSWORD, USER_USERNAME

PROTECTED_URLS = [
    "/",
    "/parts/",
    "/parts/new",
    "/parts/import",
    "/parts/template.csv",
    "/transactions/",
    "/transactions/new",
    "/transactions/export.csv",
    "/admin/users",
]


@pytest.mark.parametrize("url", PROTECTED_URLS)
def test_未ログインでは全画面にアクセスできない(client, url):
    """FR-01: 未ログイン時はログイン画面へリダイレクトされる."""
    response = client.get(url)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_正しい認証情報でログインできる(client, auth):
    """FR-01."""
    response = auth.login()
    assert response.status_code == 200
    assert "ダッシュボード" in response.get_data(as_text=True)


def test_誤ったパスワードではログインできない(client, auth):
    response = auth.login(USER_USERNAME, "wrong-password")
    assert "ユーザーIDまたはパスワードが正しくありません。" in response.get_data(as_text=True)
    assert client.get("/").status_code == 302


def test_存在しないユーザーではログインできない(client, auth):
    response = auth.login("nobody", "whatever1")
    assert "ユーザーIDまたはパスワードが正しくありません。" in response.get_data(as_text=True)


def test_無効化されたユーザーはログインできない(client, auth, app):
    user = User.query.filter_by(username=USER_USERNAME).one()
    user.is_active = False
    db.session.commit()

    response = auth.login()
    assert "無効化されています" in response.get_data(as_text=True)
    assert client.get("/").status_code == 302


def test_ログアウトできる(client, auth):
    """FR-03."""
    auth.login()
    response = auth.logout()
    assert "ログアウトしました。" in response.get_data(as_text=True)
    assert client.get("/").status_code == 302


def test_ログアウトボタンと確認ダイアログが全画面に表示される(client, auth):
    """FR-03: ログアウトボタンは右上に常時表示され、確認ダイアログを伴う."""
    auth.login()
    for url in ["/", "/parts/", "/transactions/", "/transactions/new"]:
        html = client.get(url).get_data(as_text=True)
        assert 'data-bs-target="#logoutModal"' in html
        assert "ログアウトします。よろしいですか？" in html


def test_パスワードはハッシュ化して保存される(app):
    """NFR-04: bcrypt ハッシュで保存する."""
    user = User.query.filter_by(username=USER_USERNAME).one()
    assert user.password_hash != USER_PASSWORD
    assert user.password_hash.startswith("$2b$")
    assert user.check_password(USER_PASSWORD)
    assert not user.check_password("wrong-password")


def test_短いパスワードは設定できない(app):
    user = User(username="short", role="user")
    with pytest.raises(ValueError):
        user.set_password("1234567")


def test_初期管理者が作成される(app):
    admin = User.query.filter_by(username=ADMIN_USERNAME).one()
    assert admin.role == ROLE_ADMIN
    assert admin.is_admin
    assert admin.check_password(ADMIN_PASSWORD)


def test_一般ユーザーはユーザー管理画面にアクセスできない(client, auth):
    """FR-02: 権限は管理者・一般の2種類."""
    auth.login()
    assert client.get("/admin/users").status_code == 403


def test_管理者はユーザーを追加できる(client, auth):
    """FR-02."""
    auth.login_admin()
    response = client.post(
        "/admin/users/new",
        data={
            "username": "hanako",
            "display_name": "鈴木花子",
            "password": "hanako123",
            "role": "user",
        },
        follow_redirects=True,
    )
    assert "ユーザー「hanako」を追加しました。" in response.get_data(as_text=True)
    created = User.query.filter_by(username="hanako").one()
    assert created.role == "user"
    assert created.check_password("hanako123")


def test_重複したユーザーIDは追加できない(client, auth):
    auth.login_admin()
    response = client.post(
        "/admin/users/new",
        data={"username": USER_USERNAME, "password": "password1", "role": "user"},
        follow_redirects=True,
    )
    assert "このユーザーIDは既に使われています。" in response.get_data(as_text=True)


def test_管理者はユーザーを無効化できる(client, auth):
    """FR-02."""
    auth.login_admin()
    user = User.query.filter_by(username=USER_USERNAME).one()
    response = client.post(f"/admin/users/{user.id}/toggle", follow_redirects=True)
    assert "無効化しました。" in response.get_data(as_text=True)
    assert User.query.filter_by(username=USER_USERNAME).one().is_active is False


def test_管理者はパスワードを再設定できる(client, auth):
    """FR-02."""
    auth.login_admin()
    user = User.query.filter_by(username=USER_USERNAME).one()
    response = client.post(
        f"/admin/users/{user.id}/password",
        data={"password": "newpassword1", "password_confirm": "newpassword1"},
        follow_redirects=True,
    )
    assert "パスワードを再設定しました。" in response.get_data(as_text=True)
    assert User.query.filter_by(username=USER_USERNAME).one().check_password("newpassword1")


def test_確認用パスワードが一致しないと再設定できない(client, auth):
    auth.login_admin()
    user = User.query.filter_by(username=USER_USERNAME).one()
    response = client.post(
        f"/admin/users/{user.id}/password",
        data={"password": "newpassword1", "password_confirm": "different1"},
        follow_redirects=True,
    )
    assert "確認用パスワードが一致しません。" in response.get_data(as_text=True)
    assert User.query.filter_by(username=USER_USERNAME).one().check_password(USER_PASSWORD)


def test_CSRFトークンが必要である(app, auth):
    """NFR-04: CSRF 対策が有効であること."""
    app.config["WTF_CSRF_ENABLED"] = True
    client = app.test_client()
    response = client.post(
        "/login", data={"username": USER_USERNAME, "password": USER_PASSWORD}
    )
    assert response.status_code == 400
