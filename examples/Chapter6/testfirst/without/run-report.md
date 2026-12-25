# testfirst-without
- base: snapshots/vibe-claude/turn3
- prompt: prompts/testfirst-requirement.md
- startedAt: 2026-08-03T13:35:11.844Z
- endedAt: 2026-08-03T13:48:53.593Z

## エージェントの最終報告

保管場所の表記を一点に集約して統一するようにしました。

## 追加したもの

**`src/lib/location.ts`** — 正規化の唯一の実装 `normalizeLocation()`。以下を統一します。

| 統一する対象 | 例 |
|---|---|
| 全角英数字・全角記号（NFKC） | `Ａ－１棚` → `A-1 棚` |
| 英字の大文字小文字 | `a-1棚` → `A-1 棚` |
| ハイフンに見える記号と前後の空白 | `A — 1棚` / `A_1棚` / `Aー1棚` → `A-1 棚` |
| 英字と数字の境目 | `A1 棚` → `A-1 棚` |
| 数字の先頭のゼロ | `A-01 棚` → `A-1 棚` |
| 英数字と日本語の境目のスペース | `A-1棚` → `A-1 棚` |

日本語だけの場所は壊しません（`サーバー室` の長音記号は英数字に挟まれたときだけハイフン扱い）。何度適用しても結果が変わらない（冪等）ので、保存時にも既存データの一括変換にも同じ関数を使えます。

## 適用箇所（入力経路すべて）

- **部品の登録・編集** — `src/app/actions/parts.ts` の `partSchema.location` に `.transform(normalizeLocation)` を追加（`createPart` / `updatePart` の両方が通ります）
- **Excel / CSV 一括登録** — `src/lib/import.ts` の `validateTable()` で取り込み時に正規化（確認画面にも統一後の表記が出ます）＋ `src/app/actions/import.ts` の `rowSchema` でも保存直前に再適用
- **画面の案内** — 部品フォームと一括登録のヘルプに「「A-1 棚」の形に自動で揃います」を追記

## 既存データの統一

`src/lib/location-backfill.ts` の `normalizeStoredLocations()` を、新規追加した `src/instrumentation.ts`（Next.js のサーバー起動フック）から実行します。デプロイ後の初回起動で自動的に既存の全部品が揃い、2 回目以降は更新 0 件です。保管場所の種類だけを取り出して `updateMany` するので、部品数が増えても問い合わせ回数は増えません。失敗してもアプリの起動は妨げません（次回起動で再試行）。

なお `instrumentation.ts` から `bootstrap.ts` を読むと Edge ランタイム向けビルドが `node:crypto` を解決できず失敗したため、バックフィルは Prisma と正規化だけに依存する別ファイルに分けています。

## 検証

- `e2e/location.spec.ts`（新規）— 表記ゆれの集約、日本語の保護、先頭ゼロ、長さ制限、冪等性の 7 ケース
- `e2e/inventory.spec.ts`（追記）— `a1棚` で登録 → `A-1 棚` と表示 → 編集で `Ａ－０１　棚` を入れ直しても同じ表記 → `A-1 棚` で検索してヒットする、という実画面の流れ
- 既存データ変換は e2e.db のコピーに表記ゆれ 7 件を入れて実行し、4 件が `A-1 棚` に集約・2 回目は 0 件更新を確認（検証用ファイルは削除済み）
- `npm run typecheck` と `npx playwright test`（26 件）すべて成功

補足: `git status` に変更が出ないので、このアプリのディレクトリは gitignore 対象のようです。コミットが必要なら教えてください。
