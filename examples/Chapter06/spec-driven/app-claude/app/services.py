"""ドメインロジック（在庫操作・CSV 取り込み）。"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field

from .models import TX_IN, TX_OUT, Part, Transaction, User, db, stock_map

CSV_HEADER = ["部品名", "型番", "単価", "備考"]
CSV_ENCODINGS = ("utf-8-sig", "utf-8", "cp932")  # FR-PART-08


class InventoryError(Exception):
    """在庫操作の業務エラー。"""


def parse_positive_int(raw: str | int | None, label: str) -> int:
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError):
        raise InventoryError(f"{label}は整数で入力してください。") from None
    if value <= 0:
        raise InventoryError(f"{label}は1以上で入力してください。")
    return value


def parse_price(raw: str | int | None) -> int:
    text = "" if raw is None else str(raw).strip().replace(",", "")
    if text == "":
        return 0
    try:
        value = int(float(text))
    except ValueError:
        raise InventoryError("単価は数値で入力してください。") from None
    if value < 0:
        raise InventoryError("単価は0以上で入力してください。")
    return value


def record_transaction(part: Part, user: User, tx_type: str, quantity: int, note: str = "") -> Transaction:
    """入出庫を記録する。在庫数は履歴からのみ導出される（DR-01）。"""
    if tx_type not in (TX_IN, TX_OUT):
        raise InventoryError("不正な入出庫種別です。")
    if quantity <= 0:
        raise InventoryError("数量は1以上で入力してください。")
    if tx_type == TX_OUT:
        # FR-INV-06: 在庫数を超える出庫は拒否する
        current = stock_map([part.id]).get(part.id, 0)
        if quantity > current:
            raise InventoryError(f"出庫数量が在庫数（{current}）を超えています。")
    tx = Transaction(
        part=part, user=user, tx_type=tx_type, quantity=quantity, note=(note or "").strip()
    )
    db.session.add(tx)
    db.session.commit()
    return tx


def delete_part(part: Part) -> None:
    """FR-PART-03 / DR-03: 履歴のある部品は削除できない。"""
    has_history = db.session.query(Transaction.id).filter_by(part_id=part.id).first() is not None
    if has_history:
        raise InventoryError("入出庫履歴が存在するため、この部品は削除できません。")
    db.session.delete(part)
    db.session.commit()


def csv_template_bytes() -> bytes:
    """FR-PART-06: CSV テンプレート（Excel で開けるよう UTF-8 BOM 付き）。"""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(CSV_HEADER)
    writer.writerow(["サンプル抵抗器", "RES-1000", "12", "1/4W 1kΩ"])
    return buffer.getvalue().encode("utf-8-sig")


def decode_csv(raw: bytes) -> str:
    """FR-PART-08: UTF-8（BOM 付き含む）/ Shift-JIS を自動判定してデコードする。"""
    for encoding in CSV_ENCODINGS:
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise InventoryError("CSVの文字コードを判定できませんでした（UTF-8 または Shift-JIS で保存してください）。")


@dataclass
class ImportResult:
    created: int = 0
    skipped_duplicates: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def _normalize_header(value: str) -> str:
    return (value or "").strip().lstrip("﻿")


def import_parts_csv(raw: bytes) -> ImportResult:
    """FR-PART-05 / FR-PART-07: CSV 一括登録。型番重複行はスキップする。"""
    text = decode_csv(raw)
    reader = csv.reader(io.StringIO(text, newline=""))
    rows = [row for row in reader if any((cell or "").strip() for cell in row)]
    if not rows:
        raise InventoryError("CSVにデータがありません。")

    first = [_normalize_header(cell) for cell in rows[0]]
    if first[:2] == CSV_HEADER[:2]:
        rows = rows[1:]

    result = ImportResult()
    existing = {number for (number,) in db.session.query(Part.part_number).all()}
    for index, row in enumerate(rows, start=2):
        cells = [(cell or "").strip() for cell in row] + ["", "", "", ""]
        name, part_number, price_raw, note = cells[0], cells[1], cells[2], cells[3]
        if not name or not part_number:
            result.errors.append(f"{index}行目: 部品名と型番は必須です。")
            continue
        if part_number in existing:
            result.skipped_duplicates.append(part_number)
            continue
        try:
            unit_price = parse_price(price_raw)
        except InventoryError as exc:
            result.errors.append(f"{index}行目: {exc}")
            continue
        db.session.add(Part(name=name, part_number=part_number, unit_price=unit_price, note=note))
        existing.add(part_number)
        result.created += 1
    db.session.commit()
    return result
