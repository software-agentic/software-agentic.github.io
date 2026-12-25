"""データモデル定義。

DR-01: 在庫数は入出庫履歴(Transaction)から導出する。Part に在庫数カラムを持たせず、
       履歴と矛盾する在庫数を直接設定する手段を提供しない。
DR-02: 履歴の削除機能は提供しない（モデル・ルートともに削除手段を設けない）。
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import case, func
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()

# NFR-SEC-02: PBKDF2-SHA256 でハッシュ化する
PASSWORD_HASH_METHOD = "pbkdf2:sha256"
MIN_PASSWORD_LENGTH = 6  # FR-ADM-04

TX_IN = "IN"
TX_OUT = "OUT"
TX_TYPE_LABELS = {TX_IN: "入庫", TX_OUT: "出庫"}
HISTORY_LIMIT = 500  # FR-HIS-03


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    transactions = db.relationship("Transaction", back_populates="user")

    # FR-AUTH-05 / NFR-SEC-02: 平文保存を禁止し、ハッシュのみを保持する
    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password, method=PASSWORD_HASH_METHOD)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class Part(db.Model):
    __tablename__ = "parts"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False, index=True)
    part_number = db.Column(db.String(128), unique=True, nullable=False, index=True)
    unit_price = db.Column(db.Integer, nullable=False, default=0)
    note = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    transactions = db.relationship("Transaction", back_populates="part")
    price_history = db.relationship("PartPriceHistory", back_populates="part")

    @property
    def stock(self) -> int:
        """この部品の現在庫数（履歴から導出）。"""
        return stock_map([self.id]).get(self.id, 0)

    @property
    def stock_value(self) -> int:
        return self.stock * self.unit_price


class PartPriceHistory(db.Model):
    """単価の適用開始日つき履歴（追記のみ）。過去にさかのぼった在庫金額の算出に使う。"""

    __tablename__ = "part_price_history"

    id = db.Column(db.Integer, primary_key=True)
    part_id = db.Column(db.Integer, db.ForeignKey("parts.id"), nullable=False, index=True)
    unit_price = db.Column(db.Integer, nullable=False)
    effective_date = db.Column(db.Date, nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    part = db.relationship("Part", back_populates="price_history")


class Transaction(db.Model):
    """入出庫履歴（監査証跡）。DR-02 により削除手段を提供しない。"""

    __tablename__ = "transactions"

    id = db.Column(db.Integer, primary_key=True)
    part_id = db.Column(db.Integer, db.ForeignKey("parts.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    tx_type = db.Column(db.String(8), nullable=False, index=True)  # TX_IN / TX_OUT
    quantity = db.Column(db.Integer, nullable=False)
    note = db.Column(db.Text, nullable=False, default="")  # FR-INV-07
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    part = db.relationship("Part", back_populates="transactions")
    user = db.relationship("User", back_populates="transactions")

    @property
    def type_label(self) -> str:
        return TX_TYPE_LABELS.get(self.tx_type, self.tx_type)

    @property
    def signed_quantity(self) -> int:
        return self.quantity if self.tx_type == TX_IN else -self.quantity


_SIGNED_QUANTITY = func.sum(
    case((Transaction.tx_type == TX_IN, Transaction.quantity), else_=-Transaction.quantity)
)


def stock_map(part_ids: list[int] | None = None) -> dict[int, int]:
    """部品IDごとの在庫数を、履歴の集計（1クエリ）で返す。NFR-PER-01 対策。"""
    query = db.session.query(Transaction.part_id, _SIGNED_QUANTITY).group_by(Transaction.part_id)
    if part_ids is not None:
        if not part_ids:
            return {}
        query = query.filter(Transaction.part_id.in_(part_ids))
    return {part_id: int(total or 0) for part_id, total in query.all()}


def total_stock_value() -> int:
    """在庫金額の合計（FR-INV-02）。"""
    stocks = stock_map()
    if not stocks:
        return 0
    prices = dict(db.session.query(Part.id, Part.unit_price).all())
    return sum(qty * prices.get(part_id, 0) for part_id, qty in stocks.items())


def _end_of_day_cutoff(as_of: date) -> datetime:
    """指定日の終わり（翌日0時、UTC基準）を返す。指定日以前かどうかの判定に使う。"""
    return datetime.combine(as_of + timedelta(days=1), time.min, tzinfo=timezone.utc)


def stock_map_as_of(as_of: date, part_ids: list[int] | None = None) -> dict[int, int]:
    """指定日時点の在庫数を、部品IDごとに1クエリで返す（在庫金額照会機能用）。"""
    cutoff = _end_of_day_cutoff(as_of)
    query = (
        db.session.query(Transaction.part_id, _SIGNED_QUANTITY)
        .filter(Transaction.created_at < cutoff)
        .group_by(Transaction.part_id)
    )
    if part_ids is not None:
        if not part_ids:
            return {}
        query = query.filter(Transaction.part_id.in_(part_ids))
    return {part_id: int(total or 0) for part_id, total in query.all()}


def price_map(as_of: date, part_ids: list[int] | None = None) -> dict[int, int]:
    """指定日時点で有効な単価を、部品IDごとに1クエリで返す。

    適用開始日が指定日以前の履歴のうち最も新しいもの（同一適用開始日ならID降順で最後に登録されたもの）
    を有効な単価として判定する。
    """
    query = db.session.query(PartPriceHistory).filter(PartPriceHistory.effective_date <= as_of)
    if part_ids is not None:
        if not part_ids:
            return {}
        query = query.filter(PartPriceHistory.part_id.in_(part_ids))
    query = query.order_by(
        PartPriceHistory.part_id, PartPriceHistory.effective_date, PartPriceHistory.id
    )
    result: dict[int, int] = {}
    for entry in query.all():
        result[entry.part_id] = entry.unit_price
    return result
