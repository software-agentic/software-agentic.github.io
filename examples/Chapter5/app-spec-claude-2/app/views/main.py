"""ダッシュボード（FR-INV-02）。"""

from __future__ import annotations

from flask import Blueprint, render_template
from sqlalchemy import func

from ..models import Part, Transaction, db, stock_map
from ..security import login_required

bp = Blueprint("main", __name__)


@bp.get("/")
@login_required
def dashboard():
    parts = db.session.query(Part).order_by(Part.name).all()
    stocks = stock_map()
    total_value = sum(stocks.get(p.id, 0) * p.unit_price for p in parts)
    zero_parts = [p for p in parts if stocks.get(p.id, 0) <= 0]
    recent = (
        db.session.query(Transaction)
        .order_by(Transaction.created_at.desc(), Transaction.id.desc())
        .limit(5)
        .all()
    )
    return render_template(
        "dashboard.html",
        part_count=len(parts),
        total_quantity=sum(stocks.get(p.id, 0) for p in parts),
        total_value=total_value,
        zero_parts=zero_parts,
        tx_count=db.session.query(func.count(Transaction.id)).scalar() or 0,
        recent=recent,
    )
