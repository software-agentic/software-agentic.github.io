"""部品マスタ・在庫一覧 (FR-05, FR-06, FR-07)."""

from __future__ import annotations

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import login_required
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from ..models import Part, Transaction, db
from ..services import build_template_csv, import_parts_from_csv
from .helpers import csv_response, parse_int

bp = Blueprint("parts", __name__, url_prefix="/parts")

PER_PAGE = 20


def _collect_form(form) -> dict:
    return {
        "part_number": (form.get("part_number") or "").strip(),
        "name": (form.get("name") or "").strip(),
        "category": (form.get("category") or "").strip(),
        "unit_price": parse_int(form.get("unit_price"), 0, minimum=0),
        "reorder_point": parse_int(form.get("reorder_point"), 0, minimum=0),
        "location": (form.get("location") or "").strip(),
        "note": (form.get("note") or "").strip(),
    }


def _validate(data: dict, part_id: int | None = None) -> list[str]:
    errors: list[str] = []
    if not data["part_number"]:
        errors.append("型番は必須です。")
    if not data["name"]:
        errors.append("品名は必須です。")
    if data["part_number"]:
        query = Part.query.filter(Part.part_number == data["part_number"])
        if part_id is not None:
            query = query.filter(Part.id != part_id)
        if query.first():
            errors.append("この型番は既に登録されています。")
    return errors


@bp.route("/")
@login_required
def index():
    """在庫一覧: 型番・品名・カテゴリで検索・絞り込み (FR-07)."""
    keyword = (request.args.get("q") or "").strip()
    category = (request.args.get("category") or "").strip()
    status = (request.args.get("status") or "").strip()
    page = parse_int(request.args.get("page"), 1, minimum=1)

    query = Part.query
    if keyword:
        like = f"%{keyword}%"
        query = query.filter(
            or_(
                Part.part_number.ilike(like),
                Part.name.ilike(like),
                Part.category.ilike(like),
            )
        )
    if category:
        query = query.filter(Part.category == category)
    if status == "below":
        query = query.filter(Part.quantity <= Part.reorder_point)
    elif status == "out":
        query = query.filter(Part.quantity <= 0)

    pagination = query.order_by(Part.part_number.asc()).paginate(
        page=page, per_page=PER_PAGE, error_out=False
    )
    categories = [
        row[0]
        for row in db.session.query(Part.category)
        .filter(Part.category != "")
        .distinct()
        .order_by(Part.category)
        .all()
    ]
    return render_template(
        "parts/index.html",
        pagination=pagination,
        parts=pagination.items,
        keyword=keyword,
        category=category,
        status=status,
        categories=categories,
    )


@bp.route("/<int:part_id>")
@login_required
def detail(part_id: int):
    part = db.session.get(Part, part_id) or abort(404)
    history = (
        Transaction.query.filter_by(part_id=part.id)
        .order_by(Transaction.occurred_at.desc(), Transaction.id.desc())
        .limit(20)
        .all()
    )
    return render_template("parts/detail.html", part=part, history=history)


@bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    data = _collect_form(request.form) if request.method == "POST" else None
    if request.method == "POST":
        errors = _validate(data)
        if errors:
            for message in errors:
                flash(message, "danger")
        else:
            part = Part(**data)
            db.session.add(part)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("この型番は既に登録されています。", "danger")
            else:
                flash(f"部品「{part.name}」を登録しました。", "success")
                return redirect(url_for("parts.index"))
    return render_template("parts/form.html", part=None, data=data)


@bp.route("/<int:part_id>/edit", methods=["GET", "POST"])
@login_required
def edit(part_id: int):
    part = db.session.get(Part, part_id) or abort(404)
    data = _collect_form(request.form) if request.method == "POST" else None
    if request.method == "POST":
        errors = _validate(data, part_id=part.id)
        if errors:
            for message in errors:
                flash(message, "danger")
        else:
            for key, value in data.items():
                setattr(part, key, value)
            db.session.commit()
            flash(f"部品「{part.name}」を更新しました。", "success")
            return redirect(url_for("parts.detail", part_id=part.id))
    return render_template("parts/form.html", part=part, data=data)


@bp.post("/<int:part_id>/delete")
@login_required
def delete(part_id: int):
    part = db.session.get(Part, part_id) or abort(404)
    name = part.name
    db.session.delete(part)
    db.session.commit()
    flash(f"部品「{name}」を削除しました。", "success")
    return redirect(url_for("parts.index"))


@bp.route("/import", methods=["GET", "POST"])
@login_required
def import_csv():
    """CSV 一括登録 (FR-06)."""
    result = None
    if request.method == "POST":
        file = request.files.get("file")
        if file is None or not file.filename:
            flash("CSVファイルを選択してください。", "danger")
        else:
            result = import_parts_from_csv(file.read())
            if result.ok:
                flash(f"{result.created} 件の部品を登録しました。", "success")
                return redirect(url_for("parts.index"))
            flash(
                f"{len(result.errors)} 件のエラーがあるため、1件も登録していません。",
                "danger",
            )
    return render_template("parts/import.html", result=result)


@bp.route("/template.csv")
@login_required
def csv_template():
    return csv_response(build_template_csv(), "parts_template.csv")
