"""在庫管理のテスト（FR-INV-01〜07 / DR-01）。"""

from __future__ import annotations

from app.models import Part, Transaction, db, stock_map
from tests.conftest import post


def stock_of(app, part_id: int) -> int:
    with app.app_context():
        return stock_map([part_id]).get(part_id, 0)


def test_inventory_list_shows_stock_and_value(admin_client, app, part):
    """FR-INV-01: 在庫数・単価・在庫金額を一覧表示する。"""
    post(admin_client, "/inventory/in", {"part_id": part, "quantity": "4"})
    html = admin_client.get("/inventory/").get_data(as_text=True)
    assert "RES-100" in html
    assert "50 円" in html  # 単価
    assert "200 円" in html  # 在庫金額 50 x 4


def test_dashboard_total_value(admin_client, app, part):
    """FR-INV-02: 在庫金額の合計をダッシュボードに表示する。"""
    post(admin_client, "/inventory/in", {"part_id": part, "quantity": "10"})
    html = admin_client.get("/").get_data(as_text=True)
    assert "在庫金額合計" in html
    assert "500 円" in html


def test_zero_stock_is_highlighted(admin_client, part):
    """FR-INV-03: 在庫ゼロの部品を視覚的に区別する。"""
    html = admin_client.get("/inventory/").get_data(as_text=True)
    assert "stock-zero" in html
    assert "在庫なし" in html


def test_stock_in_increases_stock(admin_client, app, part):
    """FR-INV-04: 入庫で在庫数が加算される。"""
    post(admin_client, "/inventory/in", {"part_id": part, "quantity": "7"})
    post(admin_client, "/inventory/in", {"part_id": part, "quantity": "3"})
    assert stock_of(app, part) == 10


def test_stock_out_decreases_stock(admin_client, app, part):
    """FR-INV-05: 出庫で在庫数が減算される。"""
    post(admin_client, "/inventory/in", {"part_id": part, "quantity": "10"})
    post(admin_client, "/inventory/out", {"part_id": part, "quantity": "4"})
    assert stock_of(app, part) == 6


def test_stock_out_over_stock_is_rejected(admin_client, app, part):
    """FR-INV-06: 在庫を超える出庫は拒否しエラーを表示する。"""
    post(admin_client, "/inventory/in", {"part_id": part, "quantity": "3"})
    response = post(admin_client, "/inventory/out", {"part_id": part, "quantity": "5"})
    assert response.status_code == 400
    assert "出庫数量が在庫数（3）を超えています。" in response.get_data(as_text=True)
    assert stock_of(app, part) == 3
    with app.app_context():
        assert db.session.query(Transaction).filter_by(tx_type="OUT").count() == 0


def test_stock_out_from_zero_is_rejected(admin_client, app, part):
    response = post(admin_client, "/inventory/out", {"part_id": part, "quantity": "1"})
    assert response.status_code == 400
    assert stock_of(app, part) == 0


def test_note_is_recorded(admin_client, app, part):
    """FR-INV-07: 備考（任意）を記録できる。"""
    post(admin_client, "/inventory/in", {"part_id": part, "quantity": "1", "note": "初回入庫"})
    post(admin_client, "/inventory/in", {"part_id": part, "quantity": "1"})
    with app.app_context():
        notes = [tx.note for tx in db.session.query(Transaction).order_by(Transaction.id).all()]
    assert notes == ["初回入庫", ""]


def test_invalid_quantity_is_rejected(admin_client, app, part):
    for quantity in ["0", "-3", "abc", ""]:
        response = post(admin_client, "/inventory/in", {"part_id": part, "quantity": quantity})
        assert response.status_code == 400
    assert stock_of(app, part) == 0


def test_missing_part_is_rejected(admin_client, app):
    response = post(admin_client, "/inventory/in", {"part_id": "", "quantity": "1"})
    assert response.status_code == 400
    assert "部品を選択してください。" in response.get_data(as_text=True)


def test_stock_is_derived_from_history(app, part):
    """DR-01: 在庫数は履歴から一意に導出され、Part に在庫数カラムは存在しない。"""
    assert not hasattr(Part, "stock_quantity")
    columns = {column.name for column in Part.__table__.columns}
    assert columns == {"id", "name", "part_number", "unit_price", "note", "created_at"}
    with app.app_context():
        assert db.session.get(Part, part).stock == 0


def test_no_route_sets_stock_directly(app):
    """DR-01: 在庫数を直接設定するエンドポイントを提供しない。"""
    rules = {str(rule) for rule in app.url_map.iter_rules()}
    assert not any("stock" in rule for rule in rules)


def test_no_transaction_delete_route(app):
    """DR-02: 履歴の削除機能を提供しない。"""
    for rule in app.url_map.iter_rules():
        if "history" in str(rule):
            assert rule.methods and "POST" not in rule.methods
            assert "delete" not in str(rule)
