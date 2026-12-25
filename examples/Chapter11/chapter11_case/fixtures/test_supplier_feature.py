"""第11章デモ用の追加受入テスト。元の第6章アプリには注入しない。"""
import io
import sqlite3

from app import create_app
from app.models import Part, db
from app.services import import_parts_from_csv


def _part_payload(**overrides):
    data = {
        "part_number": "SUP-001",
        "name": "供給元付き部品",
        "category": "一般",
        "unit_price": "120",
        "reorder_point": "5",
        "location": "棚S",
        "supplier": "青空部品株式会社",
        "note": "",
    }
    data.update(overrides)
    return data


def _legacy_database(path):
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE parts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            part_number VARCHAR(64) NOT NULL UNIQUE,
            name VARCHAR(128) NOT NULL,
            category VARCHAR(64) NOT NULL DEFAULT '',
            unit_price INTEGER NOT NULL DEFAULT 0,
            reorder_point INTEGER NOT NULL DEFAULT 0,
            location VARCHAR(64) NOT NULL DEFAULT '',
            note TEXT NOT NULL DEFAULT '',
            quantity INTEGER NOT NULL DEFAULT 0,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        INSERT INTO parts (part_number, name) VALUES ('OLD-001', '既存部品');
        """
    )
    connection.commit()
    connection.close()


def _dispose(app):
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


def test_legacy_database_is_migrated_without_data_loss(tmp_path, monkeypatch):
    database = tmp_path / "legacy.db"
    _legacy_database(database)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{database}")

    first = create_app("production")
    _dispose(first)
    second = create_app("production")
    _dispose(second)

    connection = sqlite3.connect(database)
    columns = {
        row[1]: row for row in connection.execute("PRAGMA table_info(parts)")
    }
    row = connection.execute(
        "SELECT part_number, name, supplier FROM parts WHERE part_number='OLD-001'"
    ).fetchone()
    connection.close()

    assert columns["supplier"][3] == 1
    assert columns["supplier"][4] == "''"
    assert row == ("OLD-001", "既存部品", "")


def test_create_and_edit_forms_store_supplier(client, auth, app):
    auth.login_admin()
    response = client.post("/parts/new", data=_part_payload())
    assert response.status_code == 302
    part = Part.query.filter_by(part_number="SUP-001").one()
    assert part.supplier == "青空部品株式会社"

    response = client.post(
        f"/parts/{part.id}/edit",
        data=_part_payload(supplier="北星商事", name="更新部品"),
    )
    assert response.status_code == 302
    db.session.refresh(part)
    assert part.supplier == "北星商事"


def test_supplier_field_is_visible_in_form(client, auth):
    auth.login_admin()
    response = client.get("/parts/new")
    body = response.get_data(as_text=True)
    assert 'name="supplier"' in body
    assert "仕入先" in body


def test_csv_template_and_import_support_supplier(client, auth):
    auth.login_admin()
    template = client.get("/parts/template.csv").get_data(as_text=True)
    assert "仕入先" in template.splitlines()[0]

    csv_bytes = (
        "型番,品名,カテゴリ,単価,発注点,保管場所,仕入先,備考\n"
        "CSV-SUP,CSV部品,一般,10,2,棚C,東西工業,確認済み\n"
    ).encode("utf-8")
    result = import_parts_from_csv(csv_bytes)
    row = Part.query.filter_by(part_number="CSV-SUP").one()
    assert result.created == 1
    assert result.errors == []
    assert row.supplier == "東西工業"


def test_csv_upload_endpoint_preserves_supplier(client, auth):
    auth.login_admin()
    csv_bytes = (
        "型番,品名,カテゴリ,単価,発注点,保管場所,仕入先,備考\n"
        "UPLOAD-SUP,アップロード部品,一般,20,3,棚U,南北電子,\n"
    ).encode("utf-8")
    response = client.post(
        "/parts/import",
        data={"file": (io.BytesIO(csv_bytes), "supplier.csv")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 302
    row = Part.query.filter_by(part_number="UPLOAD-SUP").one()
    assert row.supplier == "南北電子"
