"""部品マスタ管理（FR-PART-01〜08）。"""

from __future__ import annotations

from flask import Blueprint, Response, flash, redirect, render_template, request, url_for

from ..models import Part, db, stock_map, utcnow
from ..security import login_required
from ..services import (
    InventoryError,
    add_initial_price,
    change_price,
    csv_template_bytes,
    delete_part,
    import_parts_csv,
    parse_date,
    parse_price,
)

bp = Blueprint("parts", __name__, url_prefix="/parts")


def _search_query(keyword: str):
    """FR-PART-04: 部品名または型番でのキーワード検索（NFR-SEC-03: プレースホルダ使用）。"""
    query = db.session.query(Part)
    if keyword:
        pattern = f"%{keyword}%"
        query = query.filter(Part.name.like(pattern) | Part.part_number.like(pattern))
    return query.order_by(Part.name, Part.part_number)


@bp.get("/")
@login_required
def index():
    keyword = (request.args.get("q") or "").strip()
    parts = _search_query(keyword).all()
    return render_template(
        "parts/index.html", parts=parts, stocks=stock_map([p.id for p in parts]), keyword=keyword
    )


@bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    form = {"name": "", "part_number": "", "unit_price": "0", "note": ""}
    if request.method == "POST":
        form = {key: (request.form.get(key) or "").strip() for key in form}
        try:
            _validate(form)
            price = parse_price(form["unit_price"])
            part = Part(name=form["name"], part_number=form["part_number"], note=form["note"])
            db.session.add(part)
            add_initial_price(part, price)
        except InventoryError as exc:
            db.session.rollback()
            flash(str(exc), "danger")
            return render_template("parts/form.html", form=form, part=None), 400
        db.session.commit()
        flash(f"部品「{part.name}」を登録しました。", "success")
        return redirect(url_for("parts.index"))
    return render_template("parts/form.html", form=form, part=None)


@bp.route("/<int:part_id>/edit", methods=["GET", "POST"])
@login_required
def edit(part_id: int):
    part = db.get_or_404(Part, part_id)
    today = utcnow().date().isoformat()
    form = {
        "name": part.name,
        "part_number": part.part_number,
        "unit_price": str(part.unit_price),
        "note": part.note,
        "effective_date": today,
    }
    if request.method == "POST":
        form = {key: (request.form.get(key) or "").strip() for key in form}
        try:
            _validate(form, exclude_id=part.id)
            price = parse_price(form["unit_price"])
            effective_date = (
                parse_date(form["effective_date"], "適用開始日") if form["effective_date"] else None
            )
            part.name = form["name"]
            part.part_number = form["part_number"]
            part.note = form["note"]
            change_price(part, price, effective_date)  # FR-PART-02 に加え、単価変更時は適用開始日つきで履歴化
        except InventoryError as exc:
            db.session.rollback()
            flash(str(exc), "danger")
            return render_template("parts/form.html", form=form, part=part, today=today), 400
        db.session.commit()
        flash(f"部品「{part.name}」を更新しました。", "success")
        return redirect(url_for("parts.index"))
    return render_template("parts/form.html", form=form, part=part, today=today)


@bp.post("/<int:part_id>/delete")
@login_required
def delete(part_id: int):
    part = db.get_or_404(Part, part_id)
    try:
        delete_part(part)  # FR-PART-03 / DR-03
    except InventoryError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("parts.index"))
    flash(f"部品「{part.name}」を削除しました。", "success")
    return redirect(url_for("parts.index"))


@bp.route("/import", methods=["GET", "POST"])
@login_required
def import_csv():
    if request.method == "POST":
        file = request.files.get("file")
        if file is None or not file.filename:
            flash("CSVファイルを選択してください。", "danger")
            return render_template("parts/import.html"), 400
        try:
            result = import_parts_csv(file.read())
        except InventoryError as exc:
            db.session.rollback()
            flash(str(exc), "danger")
            return render_template("parts/import.html"), 400
        flash(f"{result.created} 件の部品を登録しました。", "success")
        if result.skipped_duplicates:
            # FR-PART-07: 重複型番はスキップし、その旨を通知する
            flash(
                f"型番が重複する {len(result.skipped_duplicates)} 件をスキップしました: "
                + ", ".join(result.skipped_duplicates),
                "warning",
            )
        for message in result.errors:
            flash(message, "warning")
        return redirect(url_for("parts.index"))
    return render_template("parts/import.html")


@bp.get("/template.csv")
@login_required
def download_template():
    """FR-PART-06"""
    return Response(
        csv_template_bytes(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="parts_template.csv"'},
    )


def _validate(form: dict[str, str], exclude_id: int | None = None) -> None:
    if not form["name"]:
        raise InventoryError("部品名は必須です。")
    if not form["part_number"]:
        raise InventoryError("型番は必須です。")
    parse_price(form["unit_price"])
    query = db.session.query(Part.id).filter(Part.part_number == form["part_number"])
    if exclude_id is not None:
        query = query.filter(Part.id != exclude_id)
    if query.first() is not None:
        raise InventoryError(f"型番「{form['part_number']}」は既に登録されています。")
