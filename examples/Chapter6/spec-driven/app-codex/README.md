# PARTS LEDGER — 部品在庫管理システム

Flask + Jinja2 + SQLite で構築した、部署内向けの部品在庫管理 Web アプリケーションです。部品マスタ、CSV一括登録、入出庫、履歴、管理者向けユーザー管理を備えています。在庫数は入出庫履歴から都度導出し、直接変更する項目はありません。

## 必要環境

- Python 3.10 以上（Railway では `.python-version` により 3.12 を使用）
- PC またはスマートフォンのモダンブラウザ

## セットアップ

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export DATABASE_PATH="$PWD/instance/inventory.sqlite3"
flask --app inventory create-admin admin
```

`create-admin` は対話形式でパスワード（6文字以上）を2回尋ねます。データベースとテーブルはアプリ起動時に自動作成されます。

## 起動

開発サーバー:

```bash
flask --app inventory run --debug
```

本番相当の gunicorn:

```bash
gunicorn "inventory:create_app()" --bind 0.0.0.0:8000 --workers 2 --threads 10
```

ブラウザで `http://127.0.0.1:5000`（開発サーバー）または `http://127.0.0.1:8000`（gunicorn）を開き、作成した管理者でログインします。

## テスト

```bash
pytest
```

テストは一時データベースを使用し、認証・アクセス制御、部品管理、UTF-8/Shift-JIS CSV、入出庫、在庫超過拒否、監査履歴、ユーザー管理、CSRF・XSS対策を HTTP フローで検証します。

## Railway 用設定（デプロイは行いません）

`railway.toml` と `Procfile` に gunicorn の起動設定があります。Railway 側では次を設定してください。

1. 永続ボリュームを `/data` にマウントする。
2. `DATABASE_PATH=/data/inventory.sqlite3` を設定する。
3. 十分に長いランダム値を `SECRET_KEY` に設定する。
4. `SESSION_COOKIE_SECURE=1` を設定する。
5. 初回のみ Railway のサービスシェルで `flask --app inventory create-admin <ユーザー名>` を実行する。

TLS 終端は Railway が担当します。SQLite は WAL モード、10秒の busy timeout を使用し、gunicorn は2ワーカー×10スレッドで最大20名程度の同時利用を想定しています。アプリやボリュームのデプロイ操作はこのリポジトリ作成作業には含まれていません。

## 環境変数

| 変数 | 必須 | 説明 |
|---|---:|---|
| `SECRET_KEY` | はい | Flask の署名付きセッション Cookie と CSRF 保護に使用 |
| `DATABASE_PATH` | 推奨 | SQLite ファイルの保存先。未設定時はローカルの `instance/`、`/data` が存在する環境では `/data/inventory.sqlite3` |
| `SESSION_COOKIE_SECURE` | Railway では必須 | `1` で Cookie を HTTPS のみに限定 |
| `PORT` | Railway が設定 | gunicorn の待受ポート |
