import pytest

from inventory import create_app
from inventory.db import get_db, password_hash


@pytest.fixture
def app(tmp_path):
    application = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret-key",
        "DATABASE": str(tmp_path / "test.sqlite3"),
        "SESSION_COOKIE_SECURE": False,
    })
    with application.app_context():
        db = get_db()
        db.execute(
            "INSERT INTO users(username,password_hash,is_admin) VALUES(?,?,1)",
            ("admin", password_hash("secret1")),
        )
        db.execute(
            "INSERT INTO users(username,password_hash,is_admin) VALUES(?,?,0)",
            ("member", password_hash("secret2")),
        )
        db.commit()
    yield application


@pytest.fixture
def client(app):
    return app.test_client()


def csrf(client):
    client.get("/login")
    with client.session_transaction() as session:
        return session["csrf_token"]


@pytest.fixture
def admin_client(app):
    client = app.test_client()
    token = csrf(client)
    response = client.post("/login", data={"username": "admin", "password": "secret1", "csrf_token": token})
    assert response.status_code == 302
    return client


@pytest.fixture
def member_client(app):
    client = app.test_client()
    token = csrf(client)
    response = client.post("/login", data={"username": "member", "password": "secret2", "csrf_token": token})
    assert response.status_code == 302
    return client


@pytest.fixture
def token(admin_client):
    with admin_client.session_transaction() as session:
        return session["csrf_token"]


@pytest.fixture
def part_id(app):
    with app.app_context():
        db = get_db()
        cursor = db.execute("INSERT INTO parts(name,model_number,unit_price,notes) VALUES('六角ボルト','BOLT-001',25,'M6')")
        db.commit()
        return cursor.lastrowid
