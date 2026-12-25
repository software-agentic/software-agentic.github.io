"""ドメインロジック (在庫更新・CSV 取込・CSV 出力)."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import datetime

from .models import TX_IN, TX_OUT, Part, Transaction, db, utcnow

CSV_COLUMNS = ["型番", "品名", "カテゴリ", "単価", "発注点", "保管場所", "備考"]
CSV_TEMPLATE_ROWS = [
    ["R-1001", "抵抗 10kΩ 1/4W", "抵抗", "5", "100", "A-1-1", "汎用"],
    ["C-2002", "積層セラミックコンデンサ 0.1uF", "コンデンサ", "8", "50", "A-1-2", ""],
]

HISTORY_CSV_COLUMNS = ["日時", "区分", "型番", "品名", "数量", "担当者", "用途・備考"]


class StockError(ValueError):
    """在庫不足など、入出庫登録に失敗したときの例外."""


# --------------------------------------------------------------------------
# 入出庫 (FR-08)
# --------------------------------------------------------------------------
def register_transaction(
    part: Part,
    tx_type: str,
    quantity: int,
    operator: str,
    note: str = "",
    occurred_at: datetime | None = None,
) -> Transaction:
    """入出庫を登録し、部品の在庫数を更新する.

    出庫時に在庫数を超える数量は登録できない (FR-08)。
    """
    if tx_type not in (TX_IN, TX_OUT):
        raise StockError("区分が不正です。")
    if not isinstance(quantity, int) or quantity <= 0:
        raise StockError("数量は1以上の整数で入力してください。")
    if tx_type == TX_OUT and quantity > part.quantity:
        raise StockError(
            f"出庫数量が在庫数を超えています。（現在庫: {part.quantity}）"
        )

    part.quantity += quantity if tx_type == TX_IN else -quantity
    part.updated_at = utcnow()
    tx = Transaction(
        part=part,
        tx_type=tx_type,
        quantity=quantity,
        operator=operator or "",
        note=note or "",
        occurred_at=occurred_at or utcnow(),
    )
    db.session.add(tx)
    return tx


# --------------------------------------------------------------------------
# CSV 取込 (FR-06)
# --------------------------------------------------------------------------
@dataclass
class ImportError_:
    line: int
    part_number: str
    reason: str


@dataclass
class ImportResult:
    created: int = 0
    errors: list[ImportError_] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "cp932", "utf-8"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _parse_int(value: str, label: str, *, allow_empty: bool = True) -> int:
    value = (value or "").strip().replace(",", "")
    if not value:
        if allow_empty:
            return 0
        raise ValueError(f"{label}は必須です。")
    try:
        number = int(float(value))
    except ValueError as exc:
        raise ValueError(f"{label}は数値で入力してください。") from exc
    if number < 0:
        raise ValueError(f"{label}は0以上で入力してください。")
    return number


def import_parts_from_csv(data: bytes) -> ImportResult:
    """CSV から部品を一括登録する.

    型番の重複と必須項目を検証し、エラー行は理由とともに返す (FR-06)。
    エラーが1件でもある場合は 1 件も登録しない（全件ロールバック）。
    """
    result = ImportResult()
    text = _decode(data)
    reader = csv.reader(io.StringIO(text))

    try:
        header = next(reader)
    except StopIteration:
        result.errors.append(ImportError_(0, "", "CSVが空です。"))
        return result

    header = [h.strip().lstrip("﻿") for h in header]
    if header[: len(CSV_COLUMNS)] != CSV_COLUMNS:
        result.errors.append(
            ImportError_(
                1,
                "",
                "ヘッダー行が不正です。テンプレートの列（"
                + ", ".join(CSV_COLUMNS)
                + "）に合わせてください。",
            )
        )
        return result

    existing = {p.part_number for p in Part.query.with_entities(Part.part_number).all()}
    seen: set[str] = set()
    new_parts: list[Part] = []

    for line_no, row in enumerate(reader, start=2):
        if not any((cell or "").strip() for cell in row):
            continue
        row = (row + [""] * len(CSV_COLUMNS))[: len(CSV_COLUMNS)]
        part_number, name, category, unit_price, reorder_point, location, note = (
            cell.strip() for cell in row
        )

        if not part_number:
            result.errors.append(ImportError_(line_no, part_number, "型番は必須です。"))
            continue
        if not name:
            result.errors.append(ImportError_(line_no, part_number, "品名は必須です。"))
            continue
        if part_number in existing:
            result.errors.append(
                ImportError_(line_no, part_number, "型番が既に登録されています。")
            )
            continue
        if part_number in seen:
            result.errors.append(
                ImportError_(line_no, part_number, "CSV内で型番が重複しています。")
            )
            continue

        try:
            price = _parse_int(unit_price, "単価")
            reorder = _parse_int(reorder_point, "発注点")
        except ValueError as exc:
            result.errors.append(ImportError_(line_no, part_number, str(exc)))
            continue

        seen.add(part_number)
        new_parts.append(
            Part(
                part_number=part_number,
                name=name,
                category=category,
                unit_price=price,
                reorder_point=reorder,
                location=location,
                note=note,
                quantity=0,
            )
        )

    if result.errors:
        return result

    db.session.add_all(new_parts)
    db.session.commit()
    result.created = len(new_parts)
    return result


def build_template_csv() -> str:
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(CSV_COLUMNS)
    writer.writerows(CSV_TEMPLATE_ROWS)
    return buffer.getvalue()


# --------------------------------------------------------------------------
# CSV 出力 (FR-09)
# --------------------------------------------------------------------------
def build_history_csv(transactions) -> str:
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(HISTORY_CSV_COLUMNS)
    for tx in transactions:
        writer.writerow(
            [
                tx.occurred_at.strftime("%Y-%m-%d %H:%M"),
                tx.type_label,
                tx.part.part_number,
                tx.part.name,
                tx.quantity,
                tx.operator,
                tx.note,
            ]
        )
    return buffer.getvalue()
