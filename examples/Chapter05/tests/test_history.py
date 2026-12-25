"""入出庫履歴のテスト（FR-HIS-01〜03 / DR-02）。"""

from __future__ import annotations

from datetime import timedelta

from app.models import HISTORY_LIMIT, TX_IN, TX_OUT, Part, Transaction, User, db, utcnow
from tests.conftest import ADMIN, post


def table_body(response) -> str:
    """履歴テーブルの <tbody> 部分のみを取り出す（絞り込み用 select と区別するため）。"""
    html = response.get_data(as_text=True)
    return html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]


def test_history_lists_required_columns(admin_client, app, part):
    """FR-HIS-01: 日時・部品名・種別・数量・操作者・備考を表示する。"""
    post(admin_client, "/inventory/in", {"part_id": part, "quantity": "5", "note": "初回入庫"})
    html = admin_client.get("/history/").get_data(as_text=True)
    for expected in ["抵抗器", "入庫", "5", ADMIN[0], "初回入庫", "操作日時"]:
        assert expected in html


def test_history_records_operator_and_timestamp(admin_client, app, part):
    """受け入れ基準7: 操作者・日時・数量が正しく記録される。"""
    post(admin_client, "/inventory/in", {"part_id": part, "quantity": "12"})
    with app.app_context():
        tx = db.session.query(Transaction).one()
        assert tx.quantity == 12
        assert tx.tx_type == TX_IN
        assert tx.user.username == ADMIN[0]
        assert tx.created_at is not None


def test_history_filter_by_part_and_type(admin_client, app, part):
    """FR-HIS-02: 部品と入出庫種別で絞り込める。"""
    with app.app_context():
        other = Part(name="コンデンサ", part_number="CAP-1", unit_price=10)
        db.session.add(other)
        db.session.commit()
        other_id = other.id

    post(admin_client, "/inventory/in", {"part_id": part, "quantity": "5"})
    post(admin_client, "/inventory/out", {"part_id": part, "quantity": "2"})
    post(admin_client, "/inventory/in", {"part_id": other_id, "quantity": "8"})

    all_rows = table_body(admin_client.get("/history/"))
    assert all_rows.count("<tr>") == 3

    by_part = table_body(admin_client.get(f"/history/?part_id={part}"))
    assert "RES-100" in by_part and "CAP-1" not in by_part
    assert by_part.count("<tr>") == 2

    by_type = table_body(admin_client.get(f"/history/?tx_type={TX_OUT}"))
    assert by_type.count("<tr>") == 1 and "出庫" in by_type and "入庫" not in by_type

    combined = table_body(admin_client.get(f"/history/?part_id={part}&tx_type={TX_IN}"))
    assert combined.count("<tr>") == 1 and "RES-100" in combined and "入庫" in combined


def test_history_is_newest_first_and_limited(admin_client, app, part):
    """FR-HIS-03: 新着順・最新500件まで表示する。"""
    with app.app_context():
        user_id = db.session.query(User.id).filter_by(username=ADMIN[0]).scalar()
        base = utcnow()
        db.session.add_all(
            [
                Transaction(
                    part_id=part,
                    user_id=user_id,
                    tx_type=TX_IN,
                    quantity=i + 1,
                    note=f"note-{i}",
                    created_at=base + timedelta(seconds=i),
                )
                for i in range(HISTORY_LIMIT + 10)
            ]
        )
        db.session.commit()

    html = admin_client.get("/history/").get_data(as_text=True)
    assert f"{HISTORY_LIMIT} 件表示中" in html
    assert "note-509" in html  # 最新は表示される
    assert "note-0" not in html  # 最古は 500 件から溢れる
    assert html.index("note-509") < html.index("note-508")  # 降順


def test_history_has_no_delete_capability(admin_client, part):
    """DR-02: 履歴の削除手段を提供しない。"""
    html = admin_client.get("/history/").get_data(as_text=True)
    assert "削除できません" in html
    assert admin_client.post("/history/").status_code in (400, 405)
