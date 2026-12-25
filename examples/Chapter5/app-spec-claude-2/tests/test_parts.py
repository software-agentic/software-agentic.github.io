"""部品マスタ管理のテスト（FR-PART-01〜08）。"""

from __future__ import annotations

import io

from app.models import Part, db
from tests.conftest import post


def create_part(client, **overrides):
    data = {"name": "抵抗器", "part_number": "RES-100", "unit_price": "50", "note": "1/4W"}
    data.update(overrides)
    return post(client, "/parts/new", data, follow_redirects=True)


def upload_csv(client, content: bytes, filename: str = "parts.csv"):
    return post(
        client,
        "/parts/import",
        {"file": (io.BytesIO(content), filename)},
        content_type="multipart/form-data",
        follow_redirects=True,
    )


def test_create_part(admin_client, app):
    """FR-PART-01: 部品を1件登録できる。"""
    response = create_part(admin_client)
    assert response.status_code == 200
    assert "登録しました" in response.get_data(as_text=True)
    with app.app_context():
        part = db.session.query(Part).filter_by(part_number="RES-100").one()
        assert part.name == "抵抗器"
        assert part.unit_price == 50


def test_create_part_requires_name_and_number(admin_client):
    """FR-PART-01: 部品名・型番は必須。"""
    assert create_part(admin_client, name="").status_code == 400
    assert create_part(admin_client, part_number="").status_code == 400


def test_create_part_rejects_duplicate_part_number(admin_client):
    """FR-PART-01: 型番は一意。"""
    create_part(admin_client)
    response = create_part(admin_client, name="別部品")
    assert response.status_code == 400
    assert "既に登録されています" in response.get_data(as_text=True)


def test_edit_part(admin_client, app, part):
    """FR-PART-02: 部品情報を編集できる。"""
    response = post(
        admin_client,
        f"/parts/{part}/edit",
        {"name": "抵抗器2", "part_number": "RES-200", "unit_price": "80", "note": "更新済"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    with app.app_context():
        updated = db.session.get(Part, part)
        assert (updated.name, updated.part_number, updated.unit_price, updated.note) == (
            "抵抗器2",
            "RES-200",
            80,
            "更新済",
        )


def test_edit_part_price_change_records_history_with_effective_date(admin_client, app, part):
    """単価変更時、指定した適用開始日つきの履歴が追記される。"""
    from datetime import date

    from app.models import PartPriceHistory

    today = date.today().isoformat()
    post(
        admin_client,
        f"/parts/{part}/edit",
        {
            "name": "抵抗器",
            "part_number": "RES-100",
            "unit_price": "80",
            "note": "",
            "effective_date": today,
        },
        follow_redirects=True,
    )
    with app.app_context():
        history = (
            db.session.query(PartPriceHistory)
            .filter_by(part_id=part, unit_price=80)
            .one()
        )
        assert history.effective_date.isoformat() == today
        assert db.session.get(Part, part).unit_price == 80


def test_edit_part_without_price_change_does_not_add_history(admin_client, app, part):
    """単価が変わらない編集（他項目のみ編集）では新たな履歴レコードを追加しない。"""
    from app.models import PartPriceHistory

    with app.app_context():
        before_count = db.session.query(PartPriceHistory).filter_by(part_id=part).count()
    post(
        admin_client,
        f"/parts/{part}/edit",
        {"name": "抵抗器", "part_number": "RES-100", "unit_price": "50", "note": "備考のみ変更"},
        follow_redirects=True,
    )
    with app.app_context():
        after_count = db.session.query(PartPriceHistory).filter_by(part_id=part).count()
        assert after_count == before_count
        assert db.session.get(Part, part).note == "備考のみ変更"


def test_edit_part_price_rejects_future_effective_date(admin_client, app, part):
    """適用開始日に未来日を指定した場合はエラーとする。"""
    from datetime import date, timedelta

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    response = post(
        admin_client,
        f"/parts/{part}/edit",
        {
            "name": "抵抗器",
            "part_number": "RES-100",
            "unit_price": "80",
            "note": "",
            "effective_date": tomorrow,
        },
    )
    assert response.status_code == 400
    assert "本日以前" in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.get(Part, part).unit_price == 50


def test_edit_part_price_rejects_effective_date_before_registration(admin_client, app, part):
    """適用開始日が部品の登録日より前の場合はエラーとする。"""
    from datetime import date, timedelta

    before_registration = (date.today() - timedelta(days=1)).isoformat()
    response = post(
        admin_client,
        f"/parts/{part}/edit",
        {
            "name": "抵抗器",
            "part_number": "RES-100",
            "unit_price": "80",
            "note": "",
            "effective_date": before_registration,
        },
    )
    assert response.status_code == 400
    assert "登録日" in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.get(Part, part).unit_price == 50


def test_same_effective_date_last_write_wins(app, part):
    """同一の適用開始日に複数回単価が登録された場合、最後に登録された単価が有効になる。"""
    from datetime import date

    from app.models import price_map
    from app.services import change_price

    today = date.today()
    with app.app_context():
        p = db.session.get(Part, part)
        change_price(p, 80, today)
        change_price(p, 90, today)
        db.session.commit()
        assert price_map(today, [part]).get(part) == 90
        assert db.session.get(Part, part).unit_price == 90


def test_delete_part_without_history(admin_client, app, part):
    """FR-PART-03: 履歴のない部品は削除できる。"""
    response = post(admin_client, f"/parts/{part}/delete", follow_redirects=True)
    assert "削除しました" in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.get(Part, part) is None


def test_delete_part_with_history_is_rejected(admin_client, app, part):
    """FR-PART-03 / DR-03: 履歴がある部品は削除できない。"""
    post(admin_client, "/inventory/in", {"part_id": part, "quantity": "5"})
    response = post(admin_client, f"/parts/{part}/delete", follow_redirects=True)
    assert "入出庫履歴が存在するため" in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.get(Part, part) is not None


def test_search_parts(admin_client):
    """FR-PART-04: 部品名・型番でキーワード検索できる。"""
    create_part(admin_client, name="抵抗器", part_number="RES-100")
    create_part(admin_client, name="コンデンサ", part_number="CAP-200")

    by_name = admin_client.get("/parts/?q=コンデンサ").get_data(as_text=True)
    assert "CAP-200" in by_name and "RES-100" not in by_name

    by_number = admin_client.get("/parts/?q=RES").get_data(as_text=True)
    assert "RES-100" in by_number and "CAP-200" not in by_number


def test_csv_bulk_import(admin_client, app):
    """FR-PART-05: CSV で複数部品を一括登録できる。"""
    csv_text = "部品名,型番,単価,備考\nネジ,SCR-1,10,M3\nナット,NUT-1,5,M3\n"
    response = upload_csv(admin_client, csv_text.encode("utf-8"))
    assert "2 件の部品を登録しました。" in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.query(Part).count() == 2


def test_csv_without_header(admin_client, app):
    response = upload_csv(admin_client, "ネジ,SCR-1,10,M3\n".encode("utf-8"))
    assert response.status_code == 200
    with app.app_context():
        assert db.session.query(Part).count() == 1


def test_csv_template_download(admin_client):
    """FR-PART-06: CSV テンプレートをダウンロードできる。"""
    response = admin_client.get("/parts/template.csv")
    assert response.status_code == 200
    assert "attachment" in response.headers["Content-Disposition"]
    body = response.data
    assert body.startswith(b"\xef\xbb\xbf")  # UTF-8 BOM
    assert "部品名" in body.decode("utf-8-sig")


def test_csv_duplicate_rows_are_skipped(admin_client, app):
    """FR-PART-07: 型番が重複する行はスキップし、メッセージを表示する。"""
    upload_csv(admin_client, "部品名,型番,単価,備考\nネジ,SCR-1,10,M3\n".encode("utf-8"))
    response = upload_csv(
        admin_client,
        "部品名,型番,単価,備考\nネジ改,SCR-1,20,M3\nワッシャ,WSH-1,3,\n".encode("utf-8"),
    )
    html = response.get_data(as_text=True)
    assert "1 件の部品を登録しました。" in html
    assert "スキップしました" in html and "SCR-1" in html
    with app.app_context():
        assert db.session.query(Part).count() == 2
        assert db.session.query(Part).filter_by(part_number="SCR-1").one().name == "ネジ"


def test_csv_duplicate_within_same_file_is_skipped(admin_client, app):
    upload_csv(admin_client, "ネジ,SCR-1,10,\nネジ2,SCR-1,20,\n".encode("utf-8"))
    with app.app_context():
        assert db.session.query(Part).count() == 1


def test_csv_encoding_detection(admin_client, app):
    """FR-PART-08: UTF-8 BOM 付きと Shift-JIS を自動判定する。"""
    upload_csv(admin_client, "部品名,型番,単価,備考\nネジ,SCR-1,10,M3\n".encode("utf-8-sig"))
    upload_csv(admin_client, "部品名,型番,単価,備考\nナット,NUT-1,5,M3\n".encode("cp932"))
    with app.app_context():
        names = {p.name for p in db.session.query(Part).all()}
    assert names == {"ネジ", "ナット"}


def test_csv_invalid_rows_reported(admin_client, app):
    response = upload_csv(admin_client, "部品名,型番,単価,備考\n,SCR-1,10,\nネジ,SCR-2,abc,\n".encode("utf-8"))
    html = response.get_data(as_text=True)
    assert "2行目" in html and "3行目" in html
    with app.app_context():
        assert db.session.query(Part).count() == 0


def test_csv_upload_requires_file(admin_client):
    response = post(admin_client, "/parts/import", {}, content_type="multipart/form-data")
    assert response.status_code == 400
