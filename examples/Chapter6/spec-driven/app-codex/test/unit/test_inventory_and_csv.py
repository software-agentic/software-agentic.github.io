import io
from time import perf_counter

from inventory.db import get_db


def test_part_create_search_edit_and_delete(admin_client, token, app):
    response = admin_client.post("/parts/new", data={"name": "抵抗器 <script>alert(1)</script>", "model_number": "R-100", "unit_price": "12", "notes": "1kΩ", "csrf_token": token}, follow_redirects=True)
    assert "部品を登録しました" in response.text
    assert "&lt;script&gt;" in response.text
    assert "<script>alert(1)</script>" not in response.text
    with app.app_context():
        part_id = get_db().execute("SELECT id FROM parts WHERE model_number='R-100'").fetchone()[0]

    response = admin_client.get("/parts?q=R-100")
    assert "1kΩ" in response.text
    response = admin_client.post(f"/parts/{part_id}/edit", data={"name": "抵抗器", "model_number": "R-100A", "unit_price": "15", "notes": "更新", "csrf_token": token}, follow_redirects=True)
    assert "部品情報を更新しました" in response.text
    response = admin_client.post(f"/parts/{part_id}/delete", data={"csrf_token": token}, follow_redirects=True)
    assert "部品を削除しました" in response.text


def test_duplicate_model_number_is_rejected(admin_client, token, part_id):
    response = admin_client.post("/parts/new", data={"name": "別部品", "model_number": "bolt-001", "unit_price": "1", "notes": "", "csrf_token": token}, follow_redirects=True)
    assert "同じ型番が既に登録されています" in response.text


def test_inventory_is_derived_from_immutable_transactions(admin_client, token, part_id, app):
    response = admin_client.post(f"/stock/{part_id}/in", data={"quantity": "10", "note": "初回入庫", "csrf_token": token}, follow_redirects=True)
    assert "10個を入庫しました" in response.text
    assert "¥250" in response.text

    response = admin_client.post(f"/stock/{part_id}/out", data={"quantity": "3", "note": "試作", "csrf_token": token}, follow_redirects=True)
    assert "3個を出庫しました" in response.text
    assert "¥175" in response.text

    response = admin_client.post(f"/stock/{part_id}/out", data={"quantity": "8", "csrf_token": token}, follow_redirects=True)
    assert "在庫不足のため出庫できません" in response.text
    with app.app_context():
        db = get_db()
        assert "stock" not in [row[1] for row in db.execute("PRAGMA table_info(parts)")]
        assert db.execute("SELECT COUNT(*) FROM stock_transactions WHERE part_id=?", (part_id,)).fetchone()[0] == 2
        stock = db.execute("SELECT SUM(CASE kind WHEN 'IN' THEN quantity ELSE -quantity END) FROM stock_transactions WHERE part_id=?", (part_id,)).fetchone()[0]
        assert stock == 7

    response = admin_client.post(f"/parts/{part_id}/delete", data={"csrf_token": token}, follow_redirects=True)
    assert "入出庫履歴がある部品は削除できません" in response.text
    assert admin_client.post("/history/1/delete", data={"csrf_token": token}).status_code == 404


def test_history_shows_operator_notes_and_filters(admin_client, token, part_id):
    admin_client.post(f"/stock/{part_id}/in", data={"quantity": "4", "note": "受入検査済", "csrf_token": token})
    admin_client.post(f"/stock/{part_id}/out", data={"quantity": "1", "note": "開発用", "csrf_token": token})
    response = admin_client.get(f"/history?part_id={part_id}&kind=OUT")
    assert "開発用" in response.text
    assert "admin" in response.text
    assert "出庫" in response.text
    assert "受入検査済" not in response.text


def test_csv_template_and_utf8_import_skip_duplicates(admin_client, token, part_id, app):
    template = admin_client.get("/parts/csv-template")
    assert template.data.startswith(b"\xef\xbb\xbf")
    assert "attachment" in template.headers["Content-Disposition"]
    data = "部品名,型番,単価,備考\nナット,NUT-01,10,M6\n重複,BOLT-001,20,\n".encode("utf-8-sig")
    response = admin_client.post("/parts/import", data={"csv_file": (io.BytesIO(data), "parts.csv"), "csrf_token": token}, content_type="multipart/form-data", follow_redirects=True)
    assert "1件を登録、重複1件をスキップ" in response.text
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM parts").fetchone()[0] == 2


def test_shift_jis_csv_is_detected(admin_client, token, app):
    data = "部品名,型番,単価,備考\nワッシャー,WASHER-01,5,鉄製\n".encode("cp932")
    response = admin_client.post("/parts/import", data={"csv_file": (io.BytesIO(data), "sjis.csv"), "csrf_token": token}, content_type="multipart/form-data", follow_redirects=True)
    assert "1件を登録" in response.text
    with app.app_context():
        assert get_db().execute("SELECT name FROM parts WHERE model_number='WASHER-01'").fetchone()[0] == "ワッシャー"


def test_zero_stock_has_text_warning_and_mobile_navigation(admin_client, part_id):
    response = admin_client.get("/")
    assert "在庫ゼロ" in response.text
    assert 'class="navbar-toggler"' in response.text
    assert 'data-bs-target="#main-nav"' in response.text
    assert 'class="skip-link"' in response.text


def test_specified_scale_pages_respond_within_three_seconds(admin_client, app):
    with app.app_context():
        db = get_db()
        admin_id = db.execute("SELECT id FROM users WHERE username='admin'").fetchone()[0]
        db.executemany(
            "INSERT INTO parts(name,model_number,unit_price,notes) VALUES(?,?,?,?)",
            [(f"性能試験部品{i}", f"PERF-{i:04d}", i % 1000, "") for i in range(1000)],
        )
        part_ids = [row[0] for row in db.execute("SELECT id FROM parts ORDER BY id")]
        transactions = []
        for part in part_ids:
            for sequence in range(10):
                transactions.append((part, "IN" if sequence % 2 == 0 else "OUT", 1, admin_id, "性能試験"))
        db.executemany(
            "INSERT INTO stock_transactions(part_id,kind,quantity,user_id,note) VALUES(?,?,?,?,?)",
            transactions,
        )
        db.commit()

    started = perf_counter()
    dashboard = admin_client.get("/")
    dashboard_elapsed = perf_counter() - started
    started = perf_counter()
    history = admin_client.get("/history")
    history_elapsed = perf_counter() - started
    assert dashboard.status_code == 200
    assert history.status_code == 200
    assert dashboard_elapsed < 3
    assert history_elapsed < 3
