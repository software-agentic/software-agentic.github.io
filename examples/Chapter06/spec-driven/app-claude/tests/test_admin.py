"""ユーザー管理のテスト（FR-ADM-01〜04）。"""

from __future__ import annotations

from app.models import User, db
from tests.conftest import ADMIN, MEMBER, login, post


def test_admin_can_add_user_and_that_user_can_login(admin_client, app, client):
    """FR-ADM-01 / 受け入れ基準1"""
    response = post(
        admin_client,
        "/admin/users",
        {"username": "newbie", "password": "secret123", "password_confirm": "secret123"},
        follow_redirects=True,
    )
    assert "追加しました" in response.get_data(as_text=True)
    with app.app_context():
        user = db.session.query(User).filter_by(username="newbie").one()
        assert not user.is_admin
        assert user.password_hash != "secret123"

    fresh = app.test_client()
    assert "ダッシュボード" in login(fresh, "newbie", "secret123").get_data(as_text=True)


def test_admin_flag_can_be_set(admin_client, app):
    post(
        admin_client,
        "/admin/users",
        {"username": "boss", "password": "secret123", "is_admin": "1"},
        follow_redirects=True,
    )
    with app.app_context():
        assert db.session.query(User).filter_by(username="boss").one().is_admin


def test_duplicate_username_is_rejected(admin_client, app):
    response = post(
        admin_client,
        "/admin/users",
        {"username": MEMBER[0], "password": "secret123"},
        follow_redirects=True,
    )
    assert "既に使用されています" in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.query(User).filter_by(username=MEMBER[0]).count() == 1


def test_admin_can_delete_other_user(admin_client, app):
    """FR-ADM-02"""
    with app.app_context():
        user_id = db.session.query(User.id).filter_by(username=MEMBER[0]).scalar()
    response = post(admin_client, f"/admin/users/{user_id}/delete", follow_redirects=True)
    assert "削除しました" in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.get(User, user_id) is None


def test_admin_cannot_delete_self(admin_client, app):
    """FR-ADM-02: 自分自身は削除できない。"""
    with app.app_context():
        user_id = db.session.query(User.id).filter_by(username=ADMIN[0]).scalar()
    response = post(admin_client, f"/admin/users/{user_id}/delete", follow_redirects=True)
    assert "自分自身は削除できません。" in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.get(User, user_id) is not None


def test_user_with_history_cannot_be_deleted(admin_client, app, part):
    """DR-02: 監査証跡の操作者を失わないため、履歴を持つユーザーは削除しない。"""
    member = app.test_client()
    login(member, *MEMBER)
    post(member, "/inventory/in", {"part_id": part, "quantity": "1"})
    with app.app_context():
        user_id = db.session.query(User.id).filter_by(username=MEMBER[0]).scalar()
    response = post(admin_client, f"/admin/users/{user_id}/delete", follow_redirects=True)
    assert "削除できません" in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.get(User, user_id) is not None


def test_admin_can_reset_password(admin_client, app):
    """FR-ADM-03"""
    with app.app_context():
        user_id = db.session.query(User.id).filter_by(username=MEMBER[0]).scalar()
    response = post(
        admin_client, f"/admin/users/{user_id}/password", {"password": "brandnew1"}, follow_redirects=True
    )
    assert "リセットしました" in response.get_data(as_text=True)
    fresh = app.test_client()
    assert "ダッシュボード" in login(fresh, MEMBER[0], "brandnew1").get_data(as_text=True)


def test_password_minimum_length(admin_client, app):
    """FR-ADM-04: パスワードは6文字以上。"""
    response = post(
        admin_client, "/admin/users", {"username": "short", "password": "12345"}, follow_redirects=True
    )
    assert "6文字以上" in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.query(User).filter_by(username="short").count() == 0
        user_id = db.session.query(User.id).filter_by(username=MEMBER[0]).scalar()

    response = post(
        admin_client, f"/admin/users/{user_id}/password", {"password": "12345"}, follow_redirects=True
    )
    assert "6文字以上" in response.get_data(as_text=True)


def test_password_confirmation_mismatch(admin_client, app):
    response = post(
        admin_client,
        "/admin/users",
        {"username": "mismatch", "password": "abcdef1", "password_confirm": "abcdef2"},
        follow_redirects=True,
    )
    assert "パスワードが一致しません。" in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.query(User).filter_by(username="mismatch").count() == 0
