# 部品在庫管理システム

部署内で使用する部品在庫管理 Web アプリケーションです。`docs/srs.md`（SRS-ZAIKO-001 簡約版）の要求に基づいて実装しています。

- 言語/フレームワーク: Python 3 / Flask + Jinja2（サーバーサイドレンダリング）
- UI: Bootstrap 5（レスポンシブ / ハンバーガーメニュー）
- DB: SQLite（SQLAlchemy 経由。永続ボリュームに配置可能）
- 認証: ユーザー名・パスワードによるセッション認証（PBKDF2-SHA256 でハッシュ化）
- デプロイ: Railway（gunicorn）

## 主な機能

| 分類 | 機能 |
|:---|:---|
| 認証 | ログイン / ログアウト（確認ダイアログ）/ 未認証時のリダイレクト / 管理者ロール |
| 部品マスタ | 登録・編集・削除（履歴があれば拒否）・キーワード検索・CSV 一括登録・CSV テンプレート配布 |
| 在庫 | 在庫一覧（在庫数・単価・在庫金額）/ 在庫金額合計 / 在庫ゼロ警告 / 入庫・出庫（在庫超過は拒否）/ 備考記録 |
| 履歴 | 日時・部品・種別・数量・操作者・備考の一覧、部品/種別での絞り込み、新着順 最新 500 件 |
| ユーザー管理（管理者専用） | ユーザー追加 / 削除（自分以外）/ パスワードリセット（6 文字以上を検証） |

在庫数は入出庫履歴から導出しており（DR-01）、在庫数を直接書き換える手段や履歴を削除する手段は提供していません（DR-02）。

## セットアップ手順

前提: Python 3.11 以上（開発は 3.13 で確認）。

```bash
# 1. 仮想環境の作成と有効化
python3 -m venv .venv
source .venv/bin/activate          # Windows は .venv\Scripts\activate

# 2. 依存パッケージのインストール
pip install -r requirements.txt

# 3. 環境変数の設定（.env.example を参考に）
export SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
export DATA_DIR="./data"           # SQLite ファイルの保存先
export SESSION_COOKIE_SECURE=false # ローカルの HTTP 開発時のみ false
export ADMIN_USERNAME=admin        # 初回起動時に作成される管理者
export ADMIN_PASSWORD=admin123     # ログイン後に必ず変更してください
```

環境変数（すべて任意。未設定時は括弧内の既定値）:

| 変数名 | 説明 |
|:---|:---|
| `SECRET_KEY` | セッション Cookie の署名鍵（未設定時は起動ごとにランダム生成＝再起動でログアウト） |
| `DATA_DIR` | SQLite ファイルの保存ディレクトリ（`./data`） |
| `DATABASE_URL` | 任意の SQLAlchemy 接続 URI。設定時は `DATA_DIR` より優先 |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | ユーザーが 1 人もいないときに作成する初期管理者（`admin` / `admin123`） |
| `SESSION_COOKIE_SECURE` | Cookie の Secure 属性（本番は `true` のまま） |
| `MAX_CONTENT_LENGTH` | アップロード上限バイト数（8MB） |

DB のテーブルは初回起動時に自動作成されます。手動で行う場合は次を実行します。

```bash
FLASK_APP=wsgi.py flask init-db
FLASK_APP=wsgi.py flask create-admin <ユーザー名> <パスワード>   # 管理者を追加する場合
```

## 起動手順

開発用（Flask 開発サーバー）:

```bash
source .venv/bin/activate
python wsgi.py                     # http://localhost:5000 で起動
```

本番相当（gunicorn）:

```bash
gunicorn wsgi:app --bind 0.0.0.0:8000 --workers 2 --threads 4
```

ブラウザで `http://localhost:5000/` を開き、初期管理者（既定は `admin` / `admin123`）でログインしてください。ログイン後、ユーザー管理画面でパスワードを変更し、必要なメンバーを追加します。

## テスト

```bash
source .venv/bin/activate
pytest
```

`tests/` には機能要求（FR-*）・データ要求（DR-*）・非機能要求（NFR-*）・受け入れ基準の各シナリオに対応するテストが含まれます。

## CSV 一括登録の書式

列順は `部品名, 型番, 単価, 備考`（1 行目のヘッダー行は省略可）。文字コードは UTF-8（BOM 付き含む）と Shift-JIS を自動判定します。既存の型番と重複する行はスキップされ、件数と型番が画面に表示されます。テンプレートは画面の「CSVテンプレート」ボタン（`/parts/template.csv`）から取得できます。

## Railway へのデプロイ設定（デプロイ作業自体は未実施）

用意済みのファイル:

- `requirements.txt` — 依存パッケージ
- `Procfile` / `railway.json` — gunicorn による起動コマンドとヘルスチェック設定
- `runtime.txt` — Python バージョン指定

手順の概要:

1. Railway で新規プロジェクトを作成し、この GitHub リポジトリを接続する（push で自動デプロイ）。
2. サービスに永続ボリュームを追加し、マウントパスを例えば `/data` にする。
3. 環境変数を設定する: `SECRET_KEY`（長いランダム文字列）、`DATA_DIR=/data`、`ADMIN_USERNAME`、`ADMIN_PASSWORD`。
4. デプロイ後、公開ドメインを生成する。TLS 終端は Railway 側が行うため、通信は HTTPS になります。

`DATA_DIR` を永続ボリューム上にすることで、再起動・再デプロイ後もデータが保持されます。

## ディレクトリ構成

```
app/
  __init__.py      アプリケーションファクトリ、エラーハンドラ、CLI
  config.py        環境変数ベースの設定
  models.py        User / Part / Transaction、在庫数の導出
  security.py      認証・権限デコレータ、CSRF 対策
  services.py      在庫操作・CSV 取り込みのドメインロジック
  views/           auth / main / parts / inventory / history / admin の各ブループリント
  templates/       Jinja2 テンプレート（Bootstrap 5）
  static/style.css モバイル向けの補助スタイル
tests/             pytest によるテスト
wsgi.py            gunicorn エントリポイント
docs/srs.md        ソフトウェア要求仕様書
```

## セキュリティ上の実装

- パスワードは PBKDF2-SHA256 でハッシュ化して保存（平文保存なし）
- SQLAlchemy ORM によりプレースホルダ経由で SQL を発行（SQL インジェクション対策）
- Jinja2 のオートエスケープによる XSS 対策
- セッションは署名付き Cookie（HttpOnly / SameSite=Lax / 本番は Secure）
- すべての更新系リクエストに CSRF トークン検証
