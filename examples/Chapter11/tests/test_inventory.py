"""在庫・入出庫のテスト (FR-04, FR-05, FR-07, FR-08, FR-09)."""

from __future__ import annotations

import pytest

from app.models import Part, Transaction, db
from app.services import StockError, register_transaction


# --------------------------------------------------------------------------
# 部品マスタ (FR-05)
# --------------------------------------------------------------------------
def test_部品を登録できる(client, auth):
    auth.login()
    response = client.post(
        "/parts/new",
        data={
            "part_number": "C-2002",
            "name": "コンデンサ 0.1uF",
            "category": "コンデンサ",
            "unit_price": "8",
            "reorder_point": "50",
            "location": "A-1-2",
            "note": "汎用",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    part = Part.query.filter_by(part_number="C-2002").one()
    assert part.name == "コンデンサ 0.1uF"
    assert part.unit_price == 8
    assert part.reorder_point == 50
    assert part.quantity == 0


def test_型番は一意である(client, auth, part):
    auth.login()
    response = client.post(
        "/parts/new",
        data={"part_number": part.part_number, "name": "別の部品"},
        follow_redirects=True,
    )
    assert "この型番は既に登録されています。" in response.get_data(as_text=True)
    assert Part.query.filter_by(part_number=part.part_number).count() == 1


def test_型番と品名は必須である(client, auth):
    auth.login()
    response = client.post("/parts/new", data={"part_number": "", "name": ""}, follow_redirects=True)
    html = response.get_data(as_text=True)
    assert "型番は必須です。" in html
    assert "品名は必須です。" in html


def test_部品を編集できる(client, auth, part):
    auth.login()
    client.post(
        f"/parts/{part.id}/edit",
        data={
            "part_number": part.part_number,
            "name": "抵抗 10kΩ 1/4W",
            "category": "抵抗",
            "unit_price": "6",
            "reorder_point": "8",
            "location": "B-2-3",
            "note": "更新済み",
        },
        follow_redirects=True,
    )
    updated = db.session.get(Part, part.id)
    assert updated.name == "抵抗 10kΩ 1/4W"
    assert updated.reorder_point == 8
    assert updated.location == "B-2-3"


def test_部品を削除すると履歴も削除される(client, auth, part):
    auth.login()
    register_transaction(part, "in", 3, "山田")
    db.session.commit()
    part_id = part.id

    client.post(f"/parts/{part_id}/delete", follow_redirects=True)
    assert db.session.get(Part, part_id) is None
    assert Transaction.query.filter_by(part_id=part_id).count() == 0


# --------------------------------------------------------------------------
# 在庫一覧・検索 (FR-07)
# --------------------------------------------------------------------------
@pytest.fixture
def parts_set(app):
    items = [
        Part(part_number="R-1001", name="抵抗 10kΩ", category="抵抗", reorder_point=5, quantity=10),
        Part(part_number="C-2002", name="コンデンサ 0.1uF", category="コンデンサ", reorder_point=5, quantity=3),
        Part(part_number="L-3003", name="インダクタ 10uH", category="コイル", reorder_point=2, quantity=0),
    ]
    db.session.add_all(items)
    db.session.commit()
    return items


def test_型番_品名_カテゴリで検索できる(client, auth, parts_set):
    auth.login()

    html = client.get("/parts/?q=R-1001").get_data(as_text=True)
    assert "R-1001" in html and "C-2002" not in html

    html = client.get("/parts/?q=コンデンサ").get_data(as_text=True)
    assert "C-2002" in html and "R-1001" not in html

    html = client.get("/parts/?category=コイル").get_data(as_text=True)
    assert "L-3003" in html and "R-1001" not in html


def test_発注点割れと在庫切れを絞り込める(client, auth, parts_set):
    auth.login()

    html = client.get("/parts/?status=below").get_data(as_text=True)
    assert "C-2002" in html and "L-3003" in html and "R-1001" not in html

    html = client.get("/parts/?status=out").get_data(as_text=True)
    assert "L-3003" in html and "C-2002" not in html


def test_発注点割れを強調表示する(client, auth, parts_set):
    """FR-07: 発注点割れの部品を強調表示する."""
    auth.login()
    html = client.get("/parts/").get_data(as_text=True)
    assert "row-below-reorder" in html
    assert "row-out-of-stock" in html
    assert "発注点割れ" in html and "在庫切れ" in html


def test_在庫状態の判定(parts_set):
    normal, below, out = parts_set
    assert normal.stock_status == "正常"
    assert below.stock_status == "発注点割れ"
    assert out.stock_status == "在庫切れ"
    assert out.is_out_of_stock and out.is_below_reorder_point


# --------------------------------------------------------------------------
# 入出庫 (FR-08)
# --------------------------------------------------------------------------
def test_入庫すると在庫が増える(client, auth, part):
    auth.login()
    response = client.post(
        "/transactions/new",
        data={"part_id": part.id, "tx_type": "in", "quantity": "5", "operator": "山田", "note": "納品"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert db.session.get(Part, part.id).quantity == 15
    tx = Transaction.query.filter_by(part_id=part.id).one()
    assert tx.tx_type == "in" and tx.quantity == 5 and tx.operator == "山田" and tx.note == "納品"


def test_出庫すると在庫が減る(client, auth, part):
    auth.login()
    client.post(
        "/transactions/new",
        data={"part_id": part.id, "tx_type": "out", "quantity": "4", "operator": "山田", "note": "試作"},
        follow_redirects=True,
    )
    assert db.session.get(Part, part.id).quantity == 6


def test_在庫数を超える出庫は登録できない(client, auth, part):
    """FR-08: 出庫時に在庫数を超える数量は登録できない."""
    auth.login()
    response = client.post(
        "/transactions/new",
        data={"part_id": part.id, "tx_type": "out", "quantity": "11", "operator": "山田"},
        follow_redirects=True,
    )
    assert "出庫数量が在庫数を超えています。" in response.get_data(as_text=True)
    assert db.session.get(Part, part.id).quantity == 10
    assert Transaction.query.count() == 0


def test_在庫数ちょうどの出庫は登録できる(part):
    register_transaction(part, "out", 10, "山田")
    db.session.commit()
    assert part.quantity == 0


def test_0以下の数量は登録できない(client, auth, part):
    auth.login()
    response = client.post(
        "/transactions/new",
        data={"part_id": part.id, "tx_type": "in", "quantity": "0", "operator": "山田"},
        follow_redirects=True,
    )
    assert "数量は1以上の整数で入力してください。" in response.get_data(as_text=True)
    assert Transaction.query.count() == 0


def test_サービス層は在庫不足で例外を送出する(part):
    with pytest.raises(StockError):
        register_transaction(part, "out", 11, "山田")
    with pytest.raises(StockError):
        register_transaction(part, "in", 0, "山田")
    with pytest.raises(StockError):
        register_transaction(part, "unknown", 1, "山田")


def test_部品未選択では登録できない(client, auth, part):
    auth.login()
    response = client.post(
        "/transactions/new",
        data={"part_id": "", "tx_type": "in", "quantity": "1"},
        follow_redirects=True,
    )
    assert "部品を選択してください。" in response.get_data(as_text=True)


# --------------------------------------------------------------------------
# 履歴 (FR-09)
# --------------------------------------------------------------------------
@pytest.fixture
def history(app, part):
    other = Part(part_number="C-2002", name="コンデンサ", category="コンデンサ", quantity=100)
    db.session.add(other)
    db.session.flush()
    register_transaction(part, "in", 5, "山田", "納品", __import__("datetime").datetime(2026, 1, 10, 9, 0))
    register_transaction(part, "out", 2, "鈴木", "試作", __import__("datetime").datetime(2026, 2, 20, 15, 30))
    register_transaction(other, "in", 50, "山田", "納品", __import__("datetime").datetime(2026, 3, 5, 10, 0))
    db.session.commit()
    return part, other


def test_履歴は新しい順に一覧できる(client, auth, history):
    auth.login()
    html = client.get("/transactions/").get_data(as_text=True)
    assert html.index("2026/03/05") < html.index("2026/02/20") < html.index("2026/01/10")


def test_履歴を部品で絞り込める(client, auth, history):
    part, other = history
    auth.login()
    html = client.get(f"/transactions/?part_id={other.id}").get_data(as_text=True)
    assert "2026/03/05" in html
    assert "2026/01/10" not in html


def test_履歴を期間で絞り込める(client, auth, history):
    auth.login()
    html = client.get("/transactions/?date_from=2026-02-01&date_to=2026-02-28").get_data(as_text=True)
    assert "2026/02/20" in html
    assert "2026/01/10" not in html and "2026/03/05" not in html


def test_履歴を担当者で絞り込める(client, auth, history):
    auth.login()
    html = client.get("/transactions/?operator=鈴木").get_data(as_text=True)
    assert "2026/02/20" in html
    assert "2026/01/10" not in html


def test_履歴をCSVでエクスポートできる(client, auth, history):
    """FR-09."""
    auth.login()
    response = client.get("/transactions/export.csv")
    assert response.status_code == 200
    assert "attachment" in response.headers["Content-Disposition"]
    text = response.get_data(as_text=True).lstrip("﻿")
    lines = text.strip().splitlines()
    assert lines[0] == "日時,区分,型番,品名,数量,担当者,用途・備考"
    assert len(lines) == 4
    assert "2026-02-20 15:30,出庫,R-1001,抵抗 10kΩ,2,鈴木,試作" in text


def test_CSVエクスポートは絞り込み条件を反映する(client, auth, history):
    auth.login()
    text = client.get("/transactions/export.csv?operator=鈴木").get_data(as_text=True)
    assert len(text.strip().splitlines()) == 2


# --------------------------------------------------------------------------
# ダッシュボード (FR-04)
# --------------------------------------------------------------------------
def test_ダッシュボードに集計と直近履歴を表示する(client, auth, history):
    auth.login()
    html = client.get("/").get_data(as_text=True)
    assert "総部品点数" in html
    assert "総在庫数" in html
    assert "在庫切れ" in html
    assert "発注点割れ" in html
    assert "直近の入出庫履歴（5件）" in html
    assert "R-1001" in html


def test_ダッシュボードの直近履歴は5件までである(client, auth, part):
    auth.login()
    for _ in range(8):
        register_transaction(part, "in", 1, "山田")
    db.session.commit()

    html = client.get("/").get_data(as_text=True)
    body = html.split("直近の入出庫履歴")[1].split("要発注の部品")[0]
    assert body.count('class="badge text-bg-success">入庫') == 5
