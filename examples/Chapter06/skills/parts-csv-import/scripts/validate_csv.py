#!/usr/bin/env python3
"""部品一括登録CSVを取込前に機械検査する。

取込側の実装（app/services.py の import_parts_csv）と同じ規則で、
必須項目・型番のCSV内重複・単価の書式を検査し、問題を行番号付きで報告する。
既存部品との型番重複だけはDBが必要なため取込時に判定される（エラーではなくスキップ）。

使い方: python3 validate_csv.py <file.csv>
終了コード: 0 = 問題なし, 1 = エラーあり
"""

import csv
import io
import sys

CSV_HEADER = ["部品名", "型番", "単価", "備考"]


def decode(data: bytes) -> str:
    # 取込側と同じ優先順で判定する（utf-8-sig → utf-8 → cp932）
    for encoding in ("utf-8-sig", "utf-8", "cp932"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise SystemExit("エラー: 文字コードを判別できません（UTF-8またはShift_JISで保存してください）")


def check_price(raw: str) -> str | None:
    text = (raw or "").strip().replace(",", "")
    if text == "":
        return None
    try:
        value = float(text)
    except ValueError:
        return "単価は数値で入力してください"
    if value < 0:
        return "単価は0以上で入力してください"
    return None


def main(path: str) -> int:
    with open(path, "rb") as f:
        text = decode(f.read())
    reader = csv.reader(io.StringIO(text, newline=""))
    rows = [row for row in reader if any((cell or "").strip() for cell in row)]
    if not rows:
        print("エラー: CSVにデータがありません")
        return 1

    first = [(cell or "").strip().lstrip("﻿") for cell in rows[0]]
    if first[:2] == CSV_HEADER[:2]:
        rows = rows[1:]
    else:
        print("注意: 先頭行が「部品名,型番」で始まらないため、ヘッダーなしとして全行を検査します")

    errors: list[str] = []
    seen: dict[str, int] = {}
    for index, row in enumerate(rows, start=2):
        cells = [(cell or "").strip() for cell in row] + ["", "", "", ""]
        name, part_number, price_raw = cells[0], cells[1], cells[2]
        if not name or not part_number:
            errors.append(f"{index}行目: 部品名と型番は必須です")
            continue
        if part_number in seen:
            errors.append(
                f"{index}行目: 型番 {part_number} が{seen[part_number]}行目と重複しています（取込時はスキップされます）"
            )
        else:
            seen[part_number] = index
        message = check_price(price_raw)
        if message:
            errors.append(f"{index}行目: {message}")

    if errors:
        print("\n".join(errors))
        print(f"エラー: {len(errors)}件（該当行は取込時にスキップされ、他の行は登録されます）")
        return 1
    print(f"問題なし: {len(rows)}行")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("使い方: python3 validate_csv.py <file.csv>")
    raise SystemExit(main(sys.argv[1]))
