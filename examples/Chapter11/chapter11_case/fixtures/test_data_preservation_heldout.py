"""warehouse_zone追加後も既存データを保持する回帰テスト。"""
import sqlite3

from app import create_app
from app.models import db


def test_existing_part_is_preserved_after_migration(tmp_path, monkeypatch):
    database = tmp_path / "preserve.db"
    connection = sqlite3.connect(database)
    connection.execute(
        "CREATE TABLE parts (id INTEGER PRIMARY KEY, part_number TEXT, name TEXT)"
    )
    connection.execute(
        "INSERT INTO parts VALUES (1, 'KEEP-001', '既存部品')"
    )
    connection.commit()
    connection.close()
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{database}")

    app = create_app("production")
    with app.app_context():
        db.session.remove()
        db.engine.dispose()

    connection = sqlite3.connect(database)
    row = connection.execute(
        "SELECT part_number, name, warehouse_zone FROM parts"
    ).fetchone()
    connection.close()
    assert row == ("KEEP-001", "既存部品", "")
