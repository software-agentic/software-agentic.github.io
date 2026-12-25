"""在庫金額照会（指定日時点）のテスト。specs/inventory-value-history/spec.md 対応。"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from app.models import Part, PartPriceHistory, Transaction, db, price_map, stock_map_as_of
from app.services import InventoryError, historical_inventory_value
from tests.conftest import post


def make_part(app, *, name="抵抗器", part_number="RES-100", created_days_ago=10, initial_price=50):
    """登録日をさかのぼらせた部品を、初期単価履歴つきで作成する（バックデート検証用）。"""
    with app.app_context():
        created_at = datetime.now(timezone.utc) - timedelta(days=created_days_ago)
        p = Part(name=name, part_number=part_number, unit_price=initial_price, note="", created_at=created_at)
        db.session.add(p)
        db.session.flush()
        db.session.add(
            PartPriceHistory(
                part=p, unit_price=initial_price, effective_date=created_at.date()
            )
        )
        db.session.commit()
        return p.id


def in_stock(app, part_id: int, quantity: int, days_ago: int = 0):
    with app.app_context():
        from app.models import User

        part = db.session.get(Part, part_id)
        user = db.session.query(User).first()
        tx = Transaction(
            part=part,
            user=user,
            tx_type="IN",
            quantity=quantity,
            note="",
            created_at=datetime.now(timezone.utc) - timedelta(days=days_ago),
        )
        db.session.add(tx)
        db.session.commit()


# --- 単価の履歴保持 ---


def test_price_before_and_after_effective_date(app):
    """適用開始日の前後で、有効な単価が正しく判定される。"""
    part_id = make_part(app, created_days_ago=10, initial_price=50)
    with app.app_context():
        from app.services import change_price

        p = db.session.get(Part, part_id)
        change_price(p, 80, date.today() - timedelta(days=3))
        db.session.commit()

        before = price_map(date.today() - timedelta(days=5), [part_id]).get(part_id)
        after = price_map(date.today(), [part_id]).get(part_id)
        assert before == 50
        assert after == 80


def test_backdated_effective_date_is_reflected_in_past_query(app):
    """適用開始日をさかのぼって単価を登録すると、その期間の照会結果に反映される（本件の核心）。"""
    part_id = make_part(app, created_days_ago=10, initial_price=50)
    with app.app_context():
        from app.services import change_price

        p = db.session.get(Part, part_id)
        # 「10日前納入分から単価90」という通知を、今日になって入力する
        change_price(p, 90, date.today() - timedelta(days=10))
        db.session.commit()

        # 入力操作より前の日付を照会しても、新しい単価が反映される
        assert price_map(date.today() - timedelta(days=5), [part_id]).get(part_id) == 90
        assert price_map(date.today(), [part_id]).get(part_id) == 90


def test_no_history_change_price_returns_registration_price(app):
    """単価が一度も変更されていない部品は、登録時の単価が有効な単価として判定される。"""
    part_id = make_part(app, created_days_ago=5, initial_price=42)
    with app.app_context():
        assert price_map(date.today(), [part_id]).get(part_id) == 42
        assert price_map(date.today() - timedelta(days=5), [part_id]).get(part_id) == 42


# --- 指定日時点の在庫数 ---


def test_stock_map_as_of_excludes_later_transactions(app):
    part_id = make_part(app, created_days_ago=10)
    in_stock(app, part_id, 5, days_ago=8)
    in_stock(app, part_id, 3, days_ago=1)  # 昨日入庫した分は「5日前時点」には含まれない

    with app.app_context():
        assert stock_map_as_of(date.today() - timedelta(days=5), [part_id]).get(part_id, 0) == 5
        assert stock_map_as_of(date.today(), [part_id]).get(part_id, 0) == 8


# --- 任意日付の在庫金額照会（内訳・合計） ---


def test_historical_valuation_breakdown_and_total(app):
    part_id = make_part(app, created_days_ago=10, initial_price=50)
    in_stock(app, part_id, 4, days_ago=8)

    with app.app_context():
        result = historical_inventory_value(date.today() - timedelta(days=5))
        row = next(r for r in result.rows if r["part"].id == part_id)
        assert row["quantity"] == 4
        assert row["unit_price"] == 50
        assert row["value"] == 200
        assert result.total_value == sum(r["value"] for r in result.rows)


def test_historical_valuation_excludes_unregistered_parts(app):
    part_id = make_part(app, created_days_ago=2, initial_price=50)
    with app.app_context():
        result = historical_inventory_value(date.today() - timedelta(days=5))
        assert all(r["part"].id != part_id for r in result.rows)


def test_historical_valuation_includes_zero_stock_parts(app):
    part_id = make_part(app, created_days_ago=10, initial_price=50)
    with app.app_context():
        result = historical_inventory_value(date.today())
        row = next(r for r in result.rows if r["part"].id == part_id)
        assert row["quantity"] == 0
        assert row["value"] == 0


def test_historical_valuation_today_matches_current(admin_client, app, part):
    post(admin_client, "/inventory/in", {"part_id": part, "quantity": "10"})
    with app.app_context():
        result = historical_inventory_value(date.today())
    html = admin_client.get("/").get_data(as_text=True)
    assert "500 円" in html  # ダッシュボード（現在値）
    assert result.total_value == 500  # 本日を指定した照会結果も一致する


def test_historical_valuation_rejects_future_date(app):
    with app.app_context():
        try:
            historical_inventory_value(date.today() + timedelta(days=1))
            assert False, "未来日はエラーになるはず"
        except InventoryError as exc:
            assert "未来" in str(exc)


# --- 画面・権限 ---


def test_valuation_page_requires_login(client):
    response = client.get("/inventory/valuation")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_valuation_page_accessible_to_member(member_client, app, part):
    """一般ユーザー（管理者権限なし）でも照会できる。"""
    post(member_client, "/inventory/in", {"part_id": part, "quantity": "4"})
    response = member_client.get(f"/inventory/valuation?date={date.today().isoformat()}")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "RES-100" in html
    assert "200 円" in html  # 50 x 4


def test_valuation_page_without_query_shows_no_error(admin_client):
    response = admin_client.get("/inventory/valuation")
    assert response.status_code == 200
    assert "指定してください" not in response.get_data(as_text=True)


def test_valuation_page_rejects_blank_date(admin_client):
    response = admin_client.get("/inventory/valuation?date=")
    assert response.status_code == 200
    assert "日付を指定してください。" in response.get_data(as_text=True)


def test_valuation_page_rejects_invalid_date(admin_client):
    response = admin_client.get("/inventory/valuation?date=not-a-date")
    assert response.status_code == 200
    assert "形式が不正です" in response.get_data(as_text=True)


def test_valuation_page_rejects_future_date(admin_client):
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    response = admin_client.get(f"/inventory/valuation?date={tomorrow}")
    assert response.status_code == 200
    assert "未来の日付は指定できません。" in response.get_data(as_text=True)


def test_edit_then_query_past_then_edit_again_end_to_end(admin_client, app):
    """単価編集→過去日照会→単価再編集、という一連の操作をHTTP経由で再現する。"""
    part_id = make_part(app, created_days_ago=20, initial_price=100)
    two_weeks_ago = (date.today() - timedelta(days=14)).isoformat()
    one_week_ago = (date.today() - timedelta(days=7)).isoformat()

    # 「2週間前納入分から120円」という通知を今日になって入力する
    post(
        admin_client,
        f"/parts/{part_id}/edit",
        {
            "name": "抵抗器",
            "part_number": "RES-100",
            "unit_price": "120",
            "note": "",
            "effective_date": two_weeks_ago,
        },
        follow_redirects=True,
    )

    # 2週間前・1週間前ともに新しい単価(120)が反映される
    for as_of in (two_weeks_ago, one_week_ago, date.today().isoformat()):
        html = admin_client.get(f"/inventory/valuation?date={as_of}").get_data(as_text=True)
        assert "RES-100" in html
        assert "120 円" in html

    # さらに「1週間前納入分から150円」という追加の改定を入力する
    post(
        admin_client,
        f"/parts/{part_id}/edit",
        {
            "name": "抵抗器",
            "part_number": "RES-100",
            "unit_price": "150",
            "note": "",
            "effective_date": one_week_ago,
        },
        follow_redirects=True,
    )

    # 2週間前時点は120円のまま、1週間前・本日時点は150円に更新される
    html_two_weeks = admin_client.get(f"/inventory/valuation?date={two_weeks_ago}").get_data(as_text=True)
    assert "120 円" in html_two_weeks

    html_one_week = admin_client.get(f"/inventory/valuation?date={one_week_ago}").get_data(as_text=True)
    assert "150 円" in html_one_week

    html_today = admin_client.get(f"/inventory/valuation?date={date.today().isoformat()}").get_data(as_text=True)
    assert "150 円" in html_today
