import csv
import io
import sqlite3
from functools import wraps
from urllib.parse import urljoin, urlparse

from flask import Blueprint, Response, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from .db import get_db, password_hash

bp = Blueprint("main", __name__)
CSV_HEADERS = ["部品名", "型番", "単価", "備考"]
INVENTORY_SQL = """
SELECT p.*,
       COALESCE(SUM(CASE t.kind WHEN 'IN' THEN t.quantity ELSE -t.quantity END), 0) AS stock,
       p.unit_price * COALESCE(SUM(CASE t.kind WHEN 'IN' THEN t.quantity ELSE -t.quantity END), 0) AS stock_value
FROM parts p LEFT JOIN stock_transactions t ON t.part_id=p.id
"""


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("main.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not g.user["is_admin"]:
            flash("ユーザー管理には管理者権限が必要です。", "danger")
            return redirect(url_for("main.dashboard"))
        return view(*args, **kwargs)
    return wrapped


@bp.before_app_request
def load_user():
    user_id = session.get("user_id")
    g.user = get_db().execute("SELECT * FROM users WHERE id=? AND active=1", (user_id,)).fetchone() if user_id else None
    if user_id and g.user is None:
        session.clear()


def safe_next(value):
    if not value:
        return None
    target = urlparse(urljoin(request.host_url, value))
    return value if target.scheme in {"http", "https"} and target.netloc == request.host else None


@bp.get("/health")
def health():
    get_db().execute("SELECT 1").fetchone()
    return {"status": "ok"}


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        user = get_db().execute("SELECT * FROM users WHERE username=? AND active=1", (username,)).fetchone()
        if user is None or not check_password_hash(user["password_hash"], request.form.get("password", "")):
            flash("ユーザー名またはパスワードが正しくありません。", "danger")
        else:
            token = session.get("csrf_token")
            session.clear()
            session["csrf_token"] = token
            session["user_id"] = user["id"]
            session.permanent = True
            return redirect(safe_next(request.form.get("next")) or url_for("main.dashboard"))
    return render_template("login.html", next_url=safe_next(request.args.get("next")))


@bp.post("/logout")
@login_required
def logout():
    session.clear()
    flash("ログアウトしました。", "success")
    return redirect(url_for("main.login"))


def inventory_rows(where="", params=()):
    suffix = f" WHERE {where}" if where else ""
    return get_db().execute(INVENTORY_SQL + suffix + " GROUP BY p.id ORDER BY p.model_number", params).fetchall()


@bp.get("/")
@login_required
def dashboard():
    rows = inventory_rows()
    recent = transaction_rows(limit=5)
    return render_template(
        "dashboard.html",
        parts=rows,
        transactions=recent,
        total_value=sum(row["stock_value"] for row in rows),
        total_stock=sum(row["stock"] for row in rows),
        zero_count=sum(row["stock"] == 0 for row in rows),
    )


def part_form_values(form):
    name = form.get("name", "").strip()
    model = form.get("model_number", "").strip()
    try:
        price = int(form.get("unit_price", "0"))
    except ValueError:
        return None, "単価は0以上の整数で入力してください。"
    if not name or not model:
        return None, "部品名と型番は必須です。"
    if price < 0:
        return None, "単価は0以上で入力してください。"
    return (name, model, price, form.get("notes", "").strip()), None


@bp.get("/parts")
@login_required
def parts():
    query = request.args.get("q", "").strip()
    if query:
        pattern = f"%{query}%"
        rows = inventory_rows("p.name LIKE ? OR p.model_number LIKE ?", (pattern, pattern))
    else:
        rows = inventory_rows()
    return render_template("parts.html", parts=rows, q=query)


@bp.route("/parts/new", methods=["GET", "POST"])
@login_required
def part_new():
    if request.method == "POST":
        values, error = part_form_values(request.form)
        if error is None:
            try:
                db = get_db()
                db.execute("INSERT INTO parts(name,model_number,unit_price,notes) VALUES(?,?,?,?)", values)
                db.commit()
                flash("部品を登録しました。", "success")
                return redirect(url_for("main.parts"))
            except sqlite3.IntegrityError:
                error = "同じ型番が既に登録されています。"
        flash(error, "danger")
    return render_template("part_form.html", part=None)


@bp.route("/parts/<int:part_id>/edit", methods=["GET", "POST"])
@login_required
def part_edit(part_id):
    db = get_db()
    part = db.execute("SELECT * FROM parts WHERE id=?", (part_id,)).fetchone()
    if part is None:
        return render_template("error.html", title="部品が見つかりません", message="指定された部品は存在しません。"), 404
    if request.method == "POST":
        values, error = part_form_values(request.form)
        if error is None:
            try:
                db.execute(
                    "UPDATE parts SET name=?,model_number=?,unit_price=?,notes=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                    (*values, part_id),
                )
                db.commit()
                flash("部品情報を更新しました。", "success")
                return redirect(url_for("main.parts"))
            except sqlite3.IntegrityError:
                error = "同じ型番が既に登録されています。"
        flash(error, "danger")
    return render_template("part_form.html", part=part)


@bp.post("/parts/<int:part_id>/delete")
@login_required
def part_delete(part_id):
    db = get_db()
    part = db.execute("SELECT * FROM parts WHERE id=?", (part_id,)).fetchone()
    if part is None:
        flash("部品が見つかりません。", "danger")
    elif db.execute("SELECT 1 FROM stock_transactions WHERE part_id=? LIMIT 1", (part_id,)).fetchone():
        flash("入出庫履歴がある部品は削除できません。監査証跡を保持してください。", "danger")
    else:
        db.execute("DELETE FROM parts WHERE id=?", (part_id,))
        db.commit()
        flash("部品を削除しました。", "success")
    return redirect(url_for("main.parts"))


@bp.get("/parts/csv-template")
@login_required
def csv_template():
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(CSV_HEADERS)
    writer.writerow(["六角ボルト M6", "BOLT-M6-20", "25", "20mm"])
    data = "\ufeff" + output.getvalue()
    return Response(data, content_type="text/csv; charset=utf-8", headers={"Content-Disposition": "attachment; filename=parts-template.csv"})


def decode_csv(data):
    for encoding in ("utf-8-sig", "cp932"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("文字コードを判定できません。UTF-8またはShift-JISのCSVを選択してください。")


@bp.route("/parts/import", methods=["GET", "POST"])
@login_required
def csv_import():
    if request.method == "POST":
        uploaded = request.files.get("csv_file")
        if uploaded is None or not uploaded.filename:
            flash("CSVファイルを選択してください。", "danger")
            return render_template("import.html")
        try:
            reader = csv.DictReader(io.StringIO(decode_csv(uploaded.read())))
            if reader.fieldnames != CSV_HEADERS:
                raise ValueError("ヘッダーは「部品名,型番,単価,備考」にしてください。")
            db, inserted, skipped, invalid = get_db(), 0, 0, 0
            for row_number, row in enumerate(reader, start=2):
                values, error = part_form_values({
                    "name": row["部品名"], "model_number": row["型番"],
                    "unit_price": row["単価"], "notes": row["備考"],
                })
                if error:
                    invalid += 1
                    continue
                try:
                    db.execute("INSERT INTO parts(name,model_number,unit_price,notes) VALUES(?,?,?,?)", values)
                    inserted += 1
                except sqlite3.IntegrityError:
                    skipped += 1
            db.commit()
            category = "warning" if skipped or invalid else "success"
            flash(f"CSV登録: {inserted}件を登録、重複{skipped}件をスキップ、入力不備{invalid}件をスキップしました。", category)
            return redirect(url_for("main.parts"))
        except (ValueError, csv.Error) as exc:
            flash(f"CSVを読み込めませんでした。{exc}", "danger")
    return render_template("import.html")


@bp.route("/stock/<int:part_id>/<kind>", methods=["GET", "POST"])
@login_required
def stock(part_id, kind):
    if kind not in {"in", "out"}:
        return render_template("error.html", title="操作が不正です", message="入庫または出庫を選択してください。"), 404
    db = get_db()
    part = db.execute("SELECT * FROM parts WHERE id=?", (part_id,)).fetchone()
    if part is None:
        return render_template("error.html", title="部品が見つかりません", message="指定された部品は存在しません。"), 404
    current_stock = inventory_rows("p.id=?", (part_id,))[0]["stock"]
    if request.method == "POST":
        try:
            quantity = int(request.form.get("quantity", ""))
        except ValueError:
            quantity = 0
        if quantity <= 0:
            flash("数量は1以上の整数で入力してください。", "danger")
        else:
            try:
                db.execute("BEGIN IMMEDIATE")
                actual = db.execute(
                    "SELECT COALESCE(SUM(CASE kind WHEN 'IN' THEN quantity ELSE -quantity END),0) FROM stock_transactions WHERE part_id=?",
                    (part_id,),
                ).fetchone()[0]
                if kind == "out" and quantity > actual:
                    db.rollback()
                    flash(f"在庫不足のため出庫できません（現在庫: {actual}個）。", "danger")
                else:
                    db.execute(
                        "INSERT INTO stock_transactions(part_id,kind,quantity,user_id,note) VALUES(?,?,?,?,?)",
                        (part_id, kind.upper(), quantity, g.user["id"], request.form.get("note", "").strip()),
                    )
                    db.commit()
                    flash(f"{quantity}個を{'入庫' if kind == 'in' else '出庫'}しました。", "success")
                    return redirect(url_for("main.dashboard"))
            except sqlite3.Error:
                db.rollback()
                raise
    return render_template("stock_form.html", part=part, kind=kind, current_stock=current_stock)


def transaction_rows(part_id=None, kind=None, limit=500):
    clauses, params = [], []
    if part_id:
        clauses.append("t.part_id=?")
        params.append(part_id)
    if kind in {"IN", "OUT"}:
        clauses.append("t.kind=?")
        params.append(kind)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    params.append(limit)
    return get_db().execute(
        """SELECT t.*,p.name,p.model_number,u.username FROM stock_transactions t
        JOIN parts p ON p.id=t.part_id JOIN users u ON u.id=t.user_id""" + where +
        " ORDER BY t.occurred_at DESC,t.id DESC LIMIT ?", params).fetchall()


@bp.get("/history")
@login_required
def history():
    part_id = request.args.get("part_id", type=int)
    kind = request.args.get("kind", "")
    rows = transaction_rows(part_id, kind)
    all_parts = get_db().execute("SELECT id,name,model_number FROM parts ORDER BY model_number").fetchall()
    return render_template("history.html", transactions=rows, parts=all_parts, selected_part=part_id, selected_kind=kind)


def validate_password(password):
    return None if len(password) >= 6 else "パスワードは6文字以上にしてください。"


@bp.route("/users", methods=["GET", "POST"])
@admin_required
def users():
    db = get_db()
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        error = "ユーザー名は必須です。" if not username else validate_password(password)
        if error is None:
            try:
                db.execute("INSERT INTO users(username,password_hash,is_admin) VALUES(?,?,?)", (username, password_hash(password), int(request.form.get("is_admin") == "1")))
                db.commit()
                flash("ユーザーを追加しました。", "success")
                return redirect(url_for("main.users"))
            except sqlite3.IntegrityError:
                error = "同じユーザー名が既にあります。"
        flash(error, "danger")
    rows = db.execute("SELECT * FROM users WHERE active=1 ORDER BY username").fetchall()
    return render_template("users.html", users=rows)


@bp.post("/users/<int:user_id>/delete")
@admin_required
def user_delete(user_id):
    if user_id == g.user["id"]:
        flash("自分自身は削除できません。", "danger")
    else:
        db = get_db()
        cursor = db.execute("UPDATE users SET active=0 WHERE id=? AND active=1", (user_id,))
        db.commit()
        flash("ユーザーを削除しました。" if cursor.rowcount else "ユーザーが見つかりません。", "success" if cursor.rowcount else "danger")
    return redirect(url_for("main.users"))


@bp.post("/users/<int:user_id>/password")
@admin_required
def user_password(user_id):
    password = request.form.get("password", "")
    error = validate_password(password)
    if error:
        flash(error, "danger")
    else:
        db = get_db()
        cursor = db.execute("UPDATE users SET password_hash=? WHERE id=? AND active=1", (password_hash(password), user_id))
        db.commit()
        flash("パスワードをリセットしました。" if cursor.rowcount else "ユーザーが見つかりません。", "success" if cursor.rowcount else "danger")
    return redirect(url_for("main.users"))


@bp.app_errorhandler(413)
def too_large(_error):
    flash("CSVファイルは2MB以下にしてください。", "danger")
    return redirect(url_for("main.csv_import"))
