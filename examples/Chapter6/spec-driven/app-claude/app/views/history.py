"""入出庫履歴（FR-HIS-01〜03）。DR-02 により削除ルートは提供しない。"""

from __future__ import annotations

from flask import Blueprint, render_template, request
from sqlalchemy.orm import joinedload

from ..models import HISTORY_LIMIT, TX_IN, TX_OUT, Part, Transaction, db
from ..security import login_required

bp = Blueprint("history", __name__, url_prefix="/history")


@bp.get("/")
@login_required
def index():
    part_id = (request.args.get("part_id") or "").strip()
    tx_type = (request.args.get("tx_type") or "").strip()

    query = db.session.query(Transaction).options(
        joinedload(Transaction.part), joinedload(Transaction.user)
    )
    if part_id.isdigit():  # FR-HIS-02
        query = query.filter(Transaction.part_id == int(part_id))
    if tx_type in (TX_IN, TX_OUT):
        query = query.filter(Transaction.tx_type == tx_type)

    transactions = (
        query.order_by(Transaction.created_at.desc(), Transaction.id.desc())
        .limit(HISTORY_LIMIT)  # FR-HIS-03
        .all()
    )
    parts = db.session.query(Part).order_by(Part.name, Part.part_number).all()
    return render_template(
        "history/index.html",
        transactions=transactions,
        parts=parts,
        part_id=part_id,
        tx_type=tx_type,
        limit=HISTORY_LIMIT,
    )
