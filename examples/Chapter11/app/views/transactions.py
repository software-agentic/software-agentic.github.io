"""入出庫登録・履歴 (FR-08, FR-09)."""

from __future__ import annotations

from datetime import timedelta

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..models import TX_IN, TX_OUT, Part, Transaction, db, utcnow
from ..services import StockError, build_history_csv, register_transaction
from .helpers import csv_response, parse_date, parse_int

bp = Blueprint("transactions", __name__, url_prefix="/transactions")

PER_PAGE = 30


def _filtered_query():
    """部品・期間・担当者による絞り込み (FR-09)."""
    query = Transaction.query.join(Part)

    part_id = parse_int(request.args.get("part_id"), 0, minimum=1)
    if part_id:
        query = query.filter(Transaction.part_id == part_id)

    operator = (request.args.get("operator") or "").strip()
    if operator:
        query = query.filter(Transaction.operator.ilike(f"%{operator}%"))

    tx_type = (request.args.get("tx_type") or "").strip()
    if tx_type in (TX_IN, TX_OUT):
        query = query.filter(Transaction.tx_type == tx_type)

    date_from = parse_date(request.args.get("date_from"))
    if date_from:
        query = query.filter(Transaction.occurred_at >= date_from)

    date_to = parse_date(request.args.get("date_to"))
    if date_to:
        query = query.filter(Transaction.occurred_at < date_to + timedelta(days=1))

    return query.order_by(Transaction.occurred_at.desc(), Transaction.id.desc())


@bp.route("/")
@login_required
def index():
    page = parse_int(request.args.get("page"), 1, minimum=1)
    pagination = _filtered_query().paginate(page=page, per_page=PER_PAGE, error_out=False)
    parts = Part.query.order_by(Part.part_number).all()
    return render_template(
        "transactions/index.html",
        pagination=pagination,
        transactions=pagination.items,
        parts=parts,
        filters={
            "part_id": request.args.get("part_id", ""),
            "operator": request.args.get("operator", ""),
            "tx_type": request.args.get("tx_type", ""),
            "date_from": request.args.get("date_from", ""),
            "date_to": request.args.get("date_to", ""),
        },
    )


@bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    parts = Part.query.order_by(Part.part_number).all()
    part_id = parse_int(request.values.get("part_id"), 0, minimum=1)
    tx_type = request.values.get("tx_type") or TX_IN

    if request.method == "POST":
        part = db.session.get(Part, part_id) if part_id else None
        quantity = parse_int(request.form.get("quantity"), 0, minimum=1)
        operator = (request.form.get("operator") or "").strip() or current_user.label
        note = (request.form.get("note") or "").strip()
        occurred_at = parse_date(request.form.get("occurred_at")) or utcnow()

        if part is None:
            flash("部品を選択してください。", "danger")
        elif quantity <= 0:
            flash("数量は1以上の整数で入力してください。", "danger")
        else:
            try:
                register_transaction(
                    part, tx_type, quantity, operator, note, occurred_at
                )
                db.session.commit()
            except StockError as exc:
                db.session.rollback()
                flash(str(exc), "danger")
            else:
                label = "入庫" if tx_type == TX_IN else "出庫"
                flash(
                    f"{part.name} を {quantity} 個{label}しました。"
                    f"（現在庫: {part.quantity}）",
                    "success",
                )
                return redirect(url_for("transactions.index"))

    return render_template(
        "transactions/form.html",
        parts=parts,
        part_id=part_id,
        tx_type=tx_type,
        form=request.form,
    )


@bp.route("/export.csv")
@login_required
def export_csv():
    """履歴を CSV でエクスポート (FR-09)."""
    transactions = _filtered_query().all()
    return csv_response(build_history_csv(transactions), "transactions.csv")
