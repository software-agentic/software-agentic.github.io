"""データモデル定義."""

from __future__ import annotations

from datetime import datetime, timezone

import bcrypt
from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import CheckConstraint

db = SQLAlchemy()

ROLE_ADMIN = "admin"
ROLE_USER = "user"
ROLE_LABELS = {ROLE_ADMIN: "管理者", ROLE_USER: "一般"}

TX_IN = "in"
TX_OUT = "out"
TX_LABELS = {TX_IN: "入庫", TX_OUT: "出庫"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _rounds() -> int:
    """bcrypt のコストパラメータ（テスト時のみ低くして高速化する）."""
    try:
        from flask import current_app

        return int(current_app.config.get("BCRYPT_ROUNDS", 12))
    except (ImportError, RuntimeError):
        return 12


class User(UserMixin, db.Model):
    """利用者 (FR-01, FR-02)."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    display_name = db.Column(db.String(64), nullable=False, default="")
    password_hash = db.Column(db.String(128), nullable=False)
    role = db.Column(db.String(16), nullable=False, default=ROLE_USER)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    __table_args__ = (CheckConstraint("role in ('admin', 'user')", name="ck_user_role"),)

    # --- パスワード (NFR-04: bcrypt) ---
    def set_password(self, password: str) -> None:
        if not password or len(password) < 8:
            raise ValueError("パスワードは8文字以上で入力してください。")
        # bcrypt は 72 バイトまでしか扱えないため切り詰める
        raw = password.encode("utf-8")[:72]
        self.password_hash = bcrypt.hashpw(raw, bcrypt.gensalt(_rounds())).decode("utf-8")

    def check_password(self, password: str) -> bool:
        if not password or not self.password_hash:
            return False
        try:
            return bcrypt.checkpw(
                password.encode("utf-8")[:72], self.password_hash.encode("utf-8")
            )
        except ValueError:
            return False

    @property
    def is_admin(self) -> bool:
        return self.role == ROLE_ADMIN

    @property
    def role_label(self) -> str:
        return ROLE_LABELS.get(self.role, self.role)

    @property
    def label(self) -> str:
        return self.display_name or self.username

    def __repr__(self) -> str:  # pragma: no cover - デバッグ用
        return f"<User {self.username}>"


class Part(db.Model):
    """部品マスタ (FR-05)."""

    __tablename__ = "parts"

    id = db.Column(db.Integer, primary_key=True)
    part_number = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(128), nullable=False)
    category = db.Column(db.String(64), nullable=False, default="")
    unit_price = db.Column(db.Integer, nullable=False, default=0)
    reorder_point = db.Column(db.Integer, nullable=False, default=0)
    location = db.Column(db.String(64), nullable=False, default="")
    note = db.Column(db.Text, nullable=False, default="")
    quantity = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    transactions = db.relationship(
        "Transaction",
        back_populates="part",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    __table_args__ = (
        CheckConstraint("quantity >= 0", name="ck_part_quantity_non_negative"),
    )

    @property
    def is_out_of_stock(self) -> bool:
        return self.quantity <= 0

    @property
    def is_below_reorder_point(self) -> bool:
        """発注点割れ (在庫切れを含む)."""
        return self.quantity <= self.reorder_point

    @property
    def stock_status(self) -> str:
        if self.is_out_of_stock:
            return "在庫切れ"
        if self.is_below_reorder_point:
            return "発注点割れ"
        return "正常"

    def __repr__(self) -> str:  # pragma: no cover - デバッグ用
        return f"<Part {self.part_number}>"


class Transaction(db.Model):
    """入出庫履歴 (FR-08, FR-09)."""

    __tablename__ = "transactions"

    id = db.Column(db.Integer, primary_key=True)
    part_id = db.Column(
        db.Integer, db.ForeignKey("parts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tx_type = db.Column(db.String(8), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    operator = db.Column(db.String(64), nullable=False, default="")
    note = db.Column(db.Text, nullable=False, default="")
    occurred_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    part = db.relationship("Part", back_populates="transactions")

    __table_args__ = (
        CheckConstraint("tx_type in ('in', 'out')", name="ck_tx_type"),
        CheckConstraint("quantity > 0", name="ck_tx_quantity_positive"),
    )

    @property
    def type_label(self) -> str:
        return TX_LABELS.get(self.tx_type, self.tx_type)

    @property
    def signed_quantity(self) -> int:
        return self.quantity if self.tx_type == TX_IN else -self.quantity
