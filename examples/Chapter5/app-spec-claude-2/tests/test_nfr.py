"""非機能要求のテスト（NFR-USA / NFR-PER / NFR-SEC / NFR-REL / NFR-MAI）。"""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from app import TestConfig, create_app
from app.config import Config, database_uri
from app.models import TX_IN, Part, Transaction, User, db, utcnow
from tests.conftest import ADMIN, post


def test_responsive_meta_and_hamburger_menu(admin_client):
    """NFR-USA-01 / NFR-USA-02: viewport 指定・Bootstrap 5・ハンバーガーメニュー。"""
    html = admin_client.get("/").get_data(as_text=True)
    assert '<meta name="viewport" content="width=device-width, initial-scale=1" />' in html
    assert "bootstrap@5" in html
    assert 'class="navbar-toggler"' in html
    assert 'data-bs-target="#mainNav"' in html
    assert 'class="collapse navbar-collapse"' in html


def test_flash_messages_are_rendered(admin_client, part):
    """NFR-USA-03: 操作結果をメッセージで通知する。"""
    response = post(admin_client, "/inventory/in", {"part_id": part, "quantity": "1"}, follow_redirects=True)
    html = response.get_data(as_text=True)
    assert 'class="alert alert-success' in html
    assert "入庫しました" in html


def test_destructive_actions_have_confirmation(admin_client, part):
    """NFR-USA-04: 削除・ログアウト前に確認ダイアログを表示する。"""
    assert "confirm(" in admin_client.get("/").get_data(as_text=True)
    assert "を削除します。よろしいですか？" in admin_client.get("/parts/").get_data(as_text=True)
    assert "を削除します。よろしいですか？" in admin_client.get("/admin/users").get_data(as_text=True)


@pytest.mark.parametrize("path", ["/", "/parts/", "/inventory/", "/history/"])
def test_performance_with_large_dataset(app, path):
    """NFR-PER-01: 部品1,000件・履歴10,000件で各画面3秒以内に応答する。"""
    with app.app_context():
        user_id = db.session.query(User.id).filter_by(username=ADMIN[0]).scalar()
        parts = [
            Part(name=f"部品{i}", part_number=f"PN-{i:05d}", unit_price=i % 500)
            for i in range(1000)
        ]
        db.session.add_all(parts)
        db.session.commit()
        part_ids = [p.id for p in parts]
        now = utcnow()
        db.session.bulk_save_objects(
            [
                Transaction(
                    part_id=part_ids[i % 1000],
                    user_id=user_id,
                    tx_type=TX_IN,
                    quantity=1,
                    note="",
                    created_at=now,
                )
                for i in range(10000)
            ]
        )
        db.session.commit()

    client = app.test_client()
    post(client, "/login", {"username": ADMIN[0], "password": ADMIN[1]}, token_path="/login")

    started = time.perf_counter()
    response = client.get(path)
    elapsed = time.perf_counter() - started
    assert response.status_code == 200
    assert elapsed < 3.0, f"{path} の応答に {elapsed:.2f} 秒かかりました"


def test_sql_injection_is_prevented(admin_client, app, part):
    """NFR-SEC-03: 検索キーワードに SQL を渡してもインジェクションされない。"""
    response = admin_client.get("/parts/?q=' OR 1=1; DROP TABLE parts;--")
    assert response.status_code == 200
    with app.app_context():
        assert db.session.get(Part, part) is not None


def test_xss_is_escaped(admin_client, app):
    """NFR-SEC-04: Jinja2 のオートエスケープで XSS を防止する。"""
    payload = "<script>alert('xss')</script>"
    post(
        admin_client,
        "/parts/new",
        {"name": payload, "part_number": "XSS-1", "unit_price": "1", "note": ""},
        follow_redirects=True,
    )
    html = admin_client.get("/parts/").get_data(as_text=True)
    assert payload not in html
    assert "&lt;script&gt;" in html


def test_session_cookie_is_signed(admin_client):
    """NFR-SEC-05: セッションは署名付き Cookie として管理される。"""
    cookie = admin_client.get_cookie("session")
    assert cookie is not None
    assert cookie.value.count(".") >= 2  # itsdangerous の署名付きフォーマット
    assert "user_id" not in cookie.value


def test_secure_cookie_flags_in_production_config(monkeypatch):
    """NFR-SEC-01 / NFR-SEC-05"""
    assert Config.SESSION_COOKIE_HTTPONLY is True
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "true")
    from app.config import _bool_env

    assert _bool_env("SESSION_COOKIE_SECURE", False) is True


def test_csrf_token_is_required(admin_client, part):
    """NFR-SEC-05 補強: CSRF トークンなしの POST は拒否される。"""
    response = admin_client.post("/inventory/in", data={"part_id": part, "quantity": "1"})
    assert response.status_code == 400


def test_database_path_from_environment(monkeypatch, tmp_path):
    """NFR-REL-01 / NFR-MAI-02: データ保存先は環境変数で指定できる。"""
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "volume"))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    uri = database_uri()
    assert uri.startswith("sqlite:///")
    assert "volume" in uri
    assert (tmp_path / "volume").is_dir()


def test_data_persists_across_app_restart(tmp_path):
    """NFR-REL-01: 同じデータファイルを使えば再起動後もデータが保持される。"""
    uri = f"sqlite:///{tmp_path / 'persist.db'}"
    first = create_app(TestConfig, SQLALCHEMY_DATABASE_URI=uri)
    with first.app_context():
        db.create_all()
        db.session.add(Part(name="永続部品", part_number="PERSIST-1", unit_price=100))
        db.session.commit()

    second = create_app(TestConfig, SQLALCHEMY_DATABASE_URI=uri)
    with second.app_context():
        assert db.session.query(Part).filter_by(part_number="PERSIST-1").one().name == "永続部品"


def test_secret_key_from_environment(monkeypatch):
    """NFR-MAI-02: SECRET_KEY はハードコードせず環境変数から読み込む。"""
    import importlib

    monkeypatch.setenv("SECRET_KEY", "env-secret-value")
    import app.config as config_module

    reloaded = importlib.reload(config_module)
    assert reloaded.Config.SECRET_KEY == "env-secret-value"
    monkeypatch.delenv("SECRET_KEY")
    importlib.reload(config_module)


def test_no_hardcoded_secret_in_sources():
    """NFR-MAI-02: ソースコードに秘密情報・DBパスをハードコードしない。"""
    source = Path(__file__).resolve().parent.parent / "app"
    for path in source.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert 'SECRET_KEY = "' not in text or path.name == "config.py"
    config_text = (source / "config.py").read_text(encoding="utf-8")
    assert 'os.environ.get("SECRET_KEY")' in config_text
    assert 'os.environ.get("DATA_DIR"' in config_text


def test_deployment_files_exist():
    """デプロイ設定（Railway / gunicorn）が用意されていること。"""
    root = Path(__file__).resolve().parent.parent
    assert (root / "Procfile").is_file()
    assert (root / "railway.json").is_file()
    assert (root / "requirements.txt").is_file()
    assert "gunicorn" in (root / "Procfile").read_text(encoding="utf-8")
    assert "gunicorn" in (root / "requirements.txt").read_text(encoding="utf-8")
    assert (root / "README.md").is_file()


def test_env_default_data_dir(monkeypatch):
    monkeypatch.delenv("DATA_DIR", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    uri = database_uri()
    assert uri.endswith("inventory.db")
    assert os.path.isdir(Path(__file__).resolve().parent.parent / "data")
