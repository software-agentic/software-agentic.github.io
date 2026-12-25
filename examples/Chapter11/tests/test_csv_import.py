"""CSV 取込・テンプレートのテスト (FR-06)."""

from __future__ import annotations

import io

from app.models import Part
from app.services import build_template_csv, import_parts_from_csv

HEADER = "型番,品名,カテゴリ,単価,発注点,保管場所,備考"


def csv_bytes(*rows: str, header: str = HEADER, encoding: str = "utf-8") -> bytes:
    return ("\r\n".join([header, *rows]) + "\r\n").encode(encoding)


def upload(client, data: bytes, filename: str = "parts.csv"):
    return client.post(
        "/parts/import",
        data={"file": (io.BytesIO(data), filename)},
        content_type="multipart/form-data",
        follow_redirects=True,
    )


def test_CSVで一括登録できる(client, auth):
    auth.login()
    response = upload(
        client,
        csv_bytes(
            "R-1001,抵抗 10kΩ,抵抗,5,100,A-1-1,汎用",
            "C-2002,コンデンサ 0.1uF,コンデンサ,8,50,A-1-2,",
        ),
    )
    assert "2 件の部品を登録しました。" in response.get_data(as_text=True)
    assert Part.query.count() == 2

    part = Part.query.filter_by(part_number="R-1001").one()
    assert part.name == "抵抗 10kΩ"
    assert part.unit_price == 5
    assert part.reorder_point == 100
    assert part.location == "A-1-1"
    assert part.quantity == 0


def test_BOM付きUTF8とCP932を取り込める(app):
    result = import_parts_from_csv(csv_bytes("R-1001,抵抗,抵抗,5,10,A,").decode().encode("utf-8-sig"))
    assert result.ok and result.created == 1

    result = import_parts_from_csv(csv_bytes("C-2002,コンデンサ,部品,8,5,B,", encoding="cp932"))
    assert result.ok and result.created == 1
    assert Part.query.count() == 2


def test_必須項目が欠けている行はエラーになる(app):
    """FR-06: 必須項目を検証し、エラー行を理由とともに返す."""
    result = import_parts_from_csv(
        csv_bytes(",品名あり,抵抗,5,10,A,", "X-1,,抵抗,5,10,A,")
    )
    assert not result.ok
    assert Part.query.count() == 0
    assert [(e.line, e.reason) for e in result.errors] == [
        (2, "型番は必須です。"),
        (3, "品名は必須です。"),
    ]


def test_登録済みの型番はエラーになる(app, part):
    """FR-06: 型番の重複を検証する."""
    result = import_parts_from_csv(csv_bytes(f"{part.part_number},別の名前,抵抗,5,10,A,"))
    assert not result.ok
    assert result.errors[0].reason == "型番が既に登録されています。"
    assert Part.query.count() == 1


def test_CSV内で重複した型番はエラーになる(app):
    result = import_parts_from_csv(csv_bytes("R-1,部品A,抵抗,5,10,A,", "R-1,部品B,抵抗,5,10,A,"))
    assert not result.ok
    assert result.errors[0].line == 3
    assert result.errors[0].reason == "CSV内で型番が重複しています。"


def test_数値項目が不正な行はエラーになる(app):
    result = import_parts_from_csv(csv_bytes("R-1,部品A,抵抗,abc,10,A,", "R-2,部品B,抵抗,5,-3,A,"))
    assert not result.ok
    assert result.errors[0].reason == "単価は数値で入力してください。"
    assert result.errors[1].reason == "発注点は0以上で入力してください。"


def test_エラーがある場合は1件も登録しない(app):
    result = import_parts_from_csv(csv_bytes("R-1,正しい行,抵抗,5,10,A,", ",型番なし,抵抗,5,10,A,"))
    assert not result.ok
    assert result.created == 0
    assert Part.query.count() == 0


def test_ヘッダーが不正な場合はエラーになる(app):
    result = import_parts_from_csv(csv_bytes("R-1,部品A", header="型番,品名"))
    assert not result.ok
    assert "ヘッダー行が不正です。" in result.errors[0].reason


def test_空のCSVはエラーになる(app):
    result = import_parts_from_csv(b"")
    assert not result.ok
    assert result.errors[0].reason == "CSVが空です。"


def test_空行は無視される(app):
    result = import_parts_from_csv(csv_bytes("R-1,部品A,抵抗,5,10,A,", ",,,,,,", "R-2,部品B,抵抗,5,10,A,"))
    assert result.ok
    assert result.created == 2


def test_エラー行が画面に理由とともに表示される(client, auth):
    """FR-06."""
    auth.login()
    response = upload(client, csv_bytes(",品名あり,抵抗,5,10,A,"))
    html = response.get_data(as_text=True)
    assert "取込エラー（1 件）" in html
    assert "型番は必須です。" in html


def test_ファイル未選択ではエラーになる(client, auth):
    auth.login()
    response = client.post("/parts/import", data={}, follow_redirects=True)
    assert "CSVファイルを選択してください。" in response.get_data(as_text=True)


def test_CSVテンプレートをダウンロードできる(client, auth):
    """FR-06: 取込用の CSV テンプレートをダウンロードできる."""
    auth.login()
    response = client.get("/parts/template.csv")
    assert response.status_code == 200
    assert "parts_template.csv" in response.headers["Content-Disposition"]
    text = response.get_data(as_text=True).lstrip("﻿")
    assert text.splitlines()[0] == HEADER


def test_テンプレートはそのまま取り込める(app):
    result = import_parts_from_csv(build_template_csv().encode("utf-8"))
    assert result.ok
    assert result.created == 2
