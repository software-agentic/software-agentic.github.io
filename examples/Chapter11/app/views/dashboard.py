"""ダッシュボード (FR-04)."""

from __future__ import annotations

from flask import Blueprint, render_template
from flask_login import login_required
from sqlalchemy import func

from ..models import Part, Transaction, db

bp = Blueprint("dashboard", __name__)


@bp.route("/")
@login_required
def index():
    total_parts = db.session.query(func.count(Part.id)).scalar() or 0
    total_quantity = db.session.query(func.coalesce(func.sum(Part.quantity), 0)).scalar() or 0
    out_of_stock = (
        db.session.query(func.count(Part.id)).filter(Part.quantity <= 0).scalar() or 0
    )
    below_reorder = (
        db.session.query(func.count(Part.id))
        .filter(Part.quantity <= Part.reorder_point)
        .scalar()
        or 0
    )
    recent = (
        Transaction.query.order_by(Transaction.occurred_at.desc(), Transaction.id.desc())
        .limit(5)
        .all()
    )
    alert_parts = (
        Part.query.filter(Part.quantity <= Part.reorder_point)
        .order_by(Part.quantity.asc(), Part.part_number.asc())
        .limit(5)
        .all()
    )
    return render_template(
        "dashboard.html",
        total_parts=total_parts,
        total_quantity=total_quantity,
        out_of_stock=out_of_stock,
        below_reorder=below_reorder,
        recent_transactions=recent,
        alert_parts=alert_parts,
    )
