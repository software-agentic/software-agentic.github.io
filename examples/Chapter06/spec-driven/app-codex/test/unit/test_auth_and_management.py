from inventory.db import get_db


def csrf(client):
    client.get("/login")
    with client.session_transaction() as session:
        return session["csrf_token"]


def test_unauthenticated_access_redirects_and_login_failure_is_reported(client):
    response = client.get("/parts")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]

    response = client.post(
        "/login",
        data={"username": "admin", "password": "wrong", "csrf_token": csrf(client)},
        follow_redirects=True,
    )
    assert "ユーザー名またはパスワードが正しくありません" in response.text
    assert "在庫一覧" not in response.text


def test_login_uses_signed_session_and_logout_is_post_only(client):
    token = csrf(client)
    response = client.post("/login", data={"username": "admin", "password": "secret1", "csrf_token": token})
    assert response.status_code == 302
    assert "session=" in response.headers["Set-Cookie"]
    assert "HttpOnly" in response.headers["Set-Cookie"]
    assert "SameSite=Lax" in response.headers["Set-Cookie"]
    assert client.get("/logout").status_code == 405
    response = client.get("/", follow_redirects=True)
    assert "在庫金額 合計" in response.text
    assert 'data-confirm="ログアウトしますか？"' in response.text
    response = client.post("/logout", data={"csrf_token": token}, follow_redirects=True)
    assert "ログアウトしました" in response.text


def test_csrf_and_security_headers_are_enforced(admin_client):
    assert admin_client.post("/parts/new", data={"name": "x"}).status_code == 400
    response = admin_client.get("/")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]


def test_only_admin_can_manage_users(member_client, admin_client, token, app):
    response = member_client.get("/users", follow_redirects=True)
    assert "管理者権限が必要です" in response.text

    response = admin_client.post(
        "/users",
        data={"username": "worker", "password": "abc123", "is_admin": "0", "csrf_token": token},
        follow_redirects=True,
    )
    assert "ユーザーを追加しました" in response.text
    with app.app_context():
        user = get_db().execute("SELECT * FROM users WHERE username='worker'").fetchone()
        assert user["password_hash"].startswith("pbkdf2:sha256:600000$")
        assert "abc123" not in user["password_hash"]
        worker_id = user["id"]

    response = admin_client.post(f"/users/{worker_id}/password", data={"password": "short", "csrf_token": token}, follow_redirects=True)
    assert "6文字以上" in response.text
    response = admin_client.post(f"/users/{worker_id}/password", data={"password": "newpass", "csrf_token": token}, follow_redirects=True)
    assert "パスワードをリセットしました" in response.text

    response = admin_client.post(f"/users/{worker_id}/delete", data={"csrf_token": token}, follow_redirects=True)
    assert "ユーザーを削除しました" in response.text
    with app.app_context():
        assert get_db().execute("SELECT active FROM users WHERE id=?", (worker_id,)).fetchone()[0] == 0


def test_admin_cannot_delete_self(admin_client, token, app):
    with app.app_context():
        admin_id = get_db().execute("SELECT id FROM users WHERE username='admin'").fetchone()[0]
    response = admin_client.post(f"/users/{admin_id}/delete", data={"csrf_token": token}, follow_redirects=True)
    assert "自分自身は削除できません" in response.text


def test_password_minimum_is_six_characters(admin_client, token):
    response = admin_client.post("/users", data={"username": "small", "password": "12345", "csrf_token": token}, follow_redirects=True)
    assert "6文字以上" in response.text
    response = admin_client.post("/users", data={"username": "valid", "password": "123456", "csrf_token": token}, follow_redirects=True)
    assert "ユーザーを追加しました" in response.text
