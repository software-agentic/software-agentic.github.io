"""受け入れ基準（SRS 第7章）のシナリオテスト。"""

from __future__ import annotations

import io

from app.models import Part, Transaction, db, stock_map
from tests.conftest import ADMIN, login, post


def test_full_acceptance_scenario(admin_client, app):
    # 1. 管理者がユーザーを追加し、そのユーザーがログインできること
    post(
        admin_client,
        "/admin/users",
        {"username": "worker", "password": "worker123", "password_confirm": "worker123"},
        follow_redirects=True,
    )
    worker = app.test_client()
    assert "ダッシュボード" in login(worker, "worker", "worker123").get_data(as_text=True)

    # 2. 部品マスタに新規部品を登録し、在庫一覧に反映されること
    post(
        worker,
        "/parts/new",
        {"name": "ベアリング", "part_number": "BRG-1", "unit_price": "1000", "note": ""},
        follow_redirects=True,
    )
    assert "BRG-1" in worker.get("/inventory/").get_data(as_text=True)

    # 3. CSVファイルで複数部品を一括登録し、重複はスキップされること
    csv_bytes = "部品名,型番,単価,備考\nベアリング,BRG-1,900,重複\nシャフト,SFT-1,2000,\n".encode("utf-8")
    response = post(
        worker,
        "/parts/import",
        {"file": (io.BytesIO(csv_bytes), "parts.csv")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    html = response.get_data(as_text=True)
    assert "1 件の部品を登録しました。" in html and "スキップしました" in html
    with app.app_context():
        assert db.session.query(Part).count() == 2
        bearing_id = db.session.query(Part.id).filter_by(part_number="BRG-1").scalar()

    # 4. 入庫操作後、在庫数が正しく加算されること
    post(worker, "/inventory/in", {"part_id": bearing_id, "quantity": "20", "note": "入荷"})
    with app.app_context():
        assert stock_map([bearing_id])[bearing_id] == 20

    # 5. 出庫操作後、在庫数が正しく減算されること
    post(worker, "/inventory/out", {"part_id": bearing_id, "quantity": "8", "note": "払出"})
    with app.app_context():
        assert stock_map([bearing_id])[bearing_id] == 12

    # 6. 在庫を超える出庫操作がエラーで拒否されること
    response = post(worker, "/inventory/out", {"part_id": bearing_id, "quantity": "100"})
    assert response.status_code == 400
    assert "超えています" in response.get_data(as_text=True)
    with app.app_context():
        assert stock_map([bearing_id])[bearing_id] == 12

    # 7. 入出庫履歴に操作者・日時・数量が正しく記録されること
    with app.app_context():
        txs = db.session.query(Transaction).order_by(Transaction.id).all()
        assert [(t.tx_type, t.quantity, t.user.username, t.note) for t in txs] == [
            ("IN", 20, "worker", "入荷"),
            ("OUT", 8, "worker", "払出"),
        ]
        assert all(t.created_at is not None for t in txs)

    # 8. スマートフォンブラウザから全操作が行えること（レスポンシブ UI）
    mobile_headers = {
        "User-Agent": (
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
            "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
        )
    }
    for path in ["/", "/parts/", "/parts/new", "/inventory/", "/inventory/in", "/inventory/out", "/history/"]:
        response = worker.get(path, headers=mobile_headers)
        assert response.status_code == 200
        body = response.get_data(as_text=True)
        assert "width=device-width" in body and "navbar-toggler" in body

    # 管理者専用画面は一般ユーザーからは見えない
    assert worker.get("/admin/users").status_code == 403
    assert "ユーザー管理" not in worker.get("/").get_data(as_text=True)
    assert "ユーザー管理" in admin_client.get("/").get_data(as_text=True)
    assert ADMIN[0] in admin_client.get("/admin/users").get_data(as_text=True)
