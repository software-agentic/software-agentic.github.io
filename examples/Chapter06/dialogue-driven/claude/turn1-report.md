# vibe-claude turn 1
- prompt: prompts/vibe-turn1.md
- startedAt: 2026-08-03T04:43:50.134Z
- endedAt: 2026-08-03T05:06:37.499Z

## エージェントの最終報告

このディレクトリに、提案どおりの構成でアプリを作成し、動作確認まで済ませました。

## 提案した技術構成

| 領域 | 採用 | 理由 |
|---|---|---|
| フレームワーク | **Next.js 15（App Router）+ TypeScript** | 画面と API が 1 プロジェクトで完結し、Railway に Docker でそのまま載る |
| データ更新 | **Server Actions** | フォーム送信＝サーバー処理。API 層を書かずに済み、在庫更新は DB トランザクションで整合性を担保 |
| DB | **SQLite + Prisma** | 部署規模（同時数人・数千件）に十分。ファイル 1 つでバックアップも容易 |
| UI | **Tailwind CSS v4** | モバイルファースト。下部タブ・44px タップ領域・iOS の自動ズーム対策込み |
| 認証 | **共有パスワード＋HMAC 署名 Cookie** | アカウント管理をせず「名前＋合言葉」だけ。名前は履歴の記録者として残る |
| テスト | **Playwright（iPhone 13 相当）** | 実利用に近いモバイル Safari で主要導線を自動検証 |
| 配置 | **Railway（Dockerfile + Volume、replica 1）** | SQLite を永続ボリューム `/data` に置く。SQLite なので複数レプリカ不可 |

## 主な仕様

- **在庫一覧** `/` — 部品種類数・要発注件数・在庫金額の集計、インクリメンタル検索（型番/部品名/カテゴリ/メーカー/保管場所）、要発注のみ表示
- **部品詳細** `/parts/[id]` — 部品情報、**入庫/出庫/棚卸**のタブ式記録フォーム（± ボタン付き数量入力）、直近履歴
- **入出庫履歴** `/history` — 全履歴・種別絞り込み・ページング・**CSV 出力**（Excel で開ける UTF-8 BOM 付き）
- **データモデル** — Part（型番一意・単価・単位・発注点・保管場所・論理削除）/ Transaction（種別・増減数・その時点の単価・操作後在庫・操作者・メモ・日時）
- **業務ルール** — 在庫数は必ず入出庫経由で変化（編集画面から直接変更不可）、棚卸は差分を履歴化、マイナス在庫は拒否、在庫更新と履歴作成は同一トランザクション、発注点以下は「要発注」表示

## 検証済みの内容

- `npx tsc --noEmit` / `npm run build`：エラーなし
- Playwright E2E **7 件すべて成功**（登録→入庫→出庫→履歴、在庫不足エラー、棚卸、検索、型番重複、認証まわり）
- モバイル表示をスクリーンショットで確認

途中、実機テストで見つけて直した実バグが 2 件あります：**壊れた Cookie があると middleware とレイアウトの間で無限リダイレクトになる問題**（middleware 側で Web Crypto により署名検証し、無効なら Cookie を削除する方式に変更）と、**http の localhost で Secure Cookie が保存されない問題**（`x-forwarded-proto` を見て Secure を決定）です。

デプロイは未実施です。Railway 側の手順（Volume を `/data` にマウント、`DATABASE_URL=file:/data/prod.db`、`APP_PASSWORD`、`SESSION_SECRET` の設定、バックアップ方法）は README.md にまとめてあります。ローカルでは `npm install && cp .env.example .env && npm run db:migrate && npm run db:seed && npm run dev` で起動できます（初期合言葉は `parts`）。
