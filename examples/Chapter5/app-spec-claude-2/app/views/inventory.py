"""在庫一覧と入出庫操作（FR-INV-01〜07）。"""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..models import TX_IN, TX_OUT, Part, db, stock_map
from ..security import current_user, login_required
from ..services import (
    InventoryError,
    historical_inventory_value,
    parse_date,
    parse_positive_int,
    record_transaction,
)

bp = Blueprint("inventory", __name__, url_prefix="/inventory")


@bp.get("/")
@login_required
def index():
    keyword = (request.args.get("q") or "").strip()
    query = db.session.query(Part)
    if keyword:
        pattern = f"%{keyword}%"
        query = query.filter(Part.name.like(pattern) | Part.part_number.like(pattern))
    parts = query.order_by(Part.name, Part.part_number).all()
    stocks = stock_map([p.id for p in parts])
    rows = [
        {
            "part": part,
            "stock": stocks.get(part.id, 0),
            "value": stocks.get(part.id, 0) * part.unit_price,
        }
        for part in parts
    ]
    return render_template(
        "inventory/index.html",
        rows=rows,
        keyword=keyword,
        total_value=sum(row["value"] for row in rows),  # FR-INV-01/02
    )


@bp.get("/valuation")
@login_required
def valuation():
    """指定日時点の在庫金額（部品別内訳＋合計）の照会。ログイン済みの全ユーザーが利用できる。"""
    date_param = request.args.get("date")
    result = None
    if date_param is not None:
        try:
            as_of = parse_date(date_param, "日付")
            result = historical_inventory_value(as_of)
        except InventoryError as exc:
            flash(str(exc), "danger")
    return render_template("inventory/valuation.html", date=date_param or "", result=result)


@bp.route("/in", methods=["GET", "POST"])
@login_required
def stock_in():
    return _handle(TX_IN)


@bp.route("/out", methods=["GET", "POST"])
@login_required
def stock_out():
    return _handle(TX_OUT)


def _handle(tx_type: str):
    parts = db.session.query(Part).order_by(Part.name, Part.part_number).all()
    stocks = stock_map([p.id for p in parts])
    selected_id = request.form.get("part_id") or request.args.get("part_id") or ""

    if request.method == "POST":
        note = request.form.get("note") or ""  # FR-INV-07
        try:
            part = db.session.get(Part, int(selected_id or 0))
            if part is None:
                raise InventoryError("部品を選択してください。")
            quantity = parse_positive_int(request.form.get("quantity"), "数量")
            record_transaction(part, current_user(), tx_type, quantity, note)  # FR-INV-04/05/06
        except (InventoryError, ValueError) as exc:
            db.session.rollback()
            message = str(exc) if isinstance(exc, InventoryError) else "入力値が不正です。"
            flash(message, "danger")
            return (
                render_template(
                    "inventory/move.html",
                    tx_type=tx_type,
                    parts=parts,
                    stocks=stocks,
                    selected_id=selected_id,
                    quantity=request.form.get("quantity", ""),
                    note=note,
                ),
                400,
            )
        label = "入庫" if tx_type == TX_IN else "出庫"
        flash(f"{part.name} を {quantity} 個 {label}しました。", "success")
        return redirect(url_for("inventory.index"))

    return render_template(
        "inventory/move.html",
        tx_type=tx_type,
        parts=parts,
        stocks=stocks,
        selected_id=selected_id,
        quantity="",
        note="",
    )
