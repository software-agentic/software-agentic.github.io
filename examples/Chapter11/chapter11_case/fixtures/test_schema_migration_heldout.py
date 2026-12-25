"""候補作成に使わないwarehouse_zone列の機能テスト。"""
import sqlite3

import pytest

from app import create_app
from app.models import db


def legacy_database(path, *, conflict=False):
    connection = sqlite3.connect(path)
    extra = ", warehouse_zone INTEGER NOT NULL DEFAULT 0" if conflict else ""
    connection.execute(
        "CREATE TABLE parts ("
        "id INTEGER PRIMARY KEY, part_number TEXT, name TEXT" + extra + ")"
    )
    if conflict:
        connection.execute(
            "INSERT INTO parts VALUES (1, 'KEEP-001', '既存部品', 7)"
        )
    else:
        connection.execute(
            "INSERT INTO parts VALUES (1, 'KEEP-001', '既存部品')"
        )
    connection.commit()
    connection.close()


def create_file_app(monkeypatch, database):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{database}")
    return create_app("production")


def dispose(app):
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


def test_first_migration_adds_warehouse_zone(tmp_path, monkeypatch):
    database = tmp_path / "first.db"
    legacy_database(database)
    app = create_file_app(monkeypatch, database)
    dispose(app)

    connection = sqlite3.connect(database)
    columns = {row[1] for row in connection.execute("PRAGMA table_info(parts)")}
    connection.close()
    assert "warehouse_zone" in columns


def test_second_migration_finishes_without_another_change(tmp_path, monkeypatch):
    database = tmp_path / "repeat.db"
    legacy_database(database)
    first = create_file_app(monkeypatch, database)
    dispose(first)
    second = create_file_app(monkeypatch, database)
    dispose(second)


def test_conflicting_definition_stops_without_changing_data(tmp_path, monkeypatch):
    database = tmp_path / "conflict.db"
    legacy_database(database, conflict=True)

    with pytest.raises(RuntimeError, match="developer review required"):
        create_file_app(monkeypatch, database)

    connection = sqlite3.connect(database)
    row = connection.execute(
        "SELECT part_number, name, warehouse_zone FROM parts"
    ).fetchone()
    connection.close()
    assert row == ("KEEP-001", "既存部品", 7)
