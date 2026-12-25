# testfirst-with
- base: snapshots/vibe-claude/turn3
- prompt: prompts/testfirst-with.md
- startedAt: 2026-08-03T13:39:53.303Z
- endedAt: 2026-08-03T13:45:00.800Z

## エージェントの最終報告

保管場所の表記統一を実装しました。テスト 28 件すべて成功、`npm run typecheck` も通ります（`tests/location.test.ts` は未変更）。

## 追加・変更点

**`src/lib/location.ts`（新規）** — `normalizeLocation()` を実装。NFKC で全角→半角、空白の圧縮、英字の大文字化、英数字間のダッシュ類・空白→ `-` への統一、英字/数字境界へのハイフン補完、先頭ゼロの除去、英数字コードと日本語場所名の間の半角スペース挿入。長音符（サーバー棚）や `_` `/` `.` は仕様どおり温存し、冪等です。

**入力の全経路で正規化**
- `src/app/actions/parts.ts`: 登録・編集の zod スキーマで `transform(normalizeLocation)` → `max(40)` 検証
- `src/lib/import.ts`: Excel/CSV 解析時に各行の保管場所を正規化
- `src/app/actions/import.ts`: 確認画面から戻ってきた行も念のため再正規化

**既存データの統一**
- `src/lib/bootstrap.ts`: `normalizeStoredLocations()` と、プロセスごと 1 回だけ走る `ensureNormalizedLocations()` を追加。`src/app/(app)/layout.tsx` から呼ぶので、本番でもデプロイ後の初回アクセスで自動的に揃います（失敗時はログを出して次回再試行）。
- `prisma/normalize-locations.ts` + `npm run db:normalize-locations`: 手動実行用。ローカル DB に対して実行済みで、`a-1棚` → `A-1 棚`、`A1 棚` → `A-1 棚` の 2 件を統一しました。

**ついでの改善** — 一覧の検索で、キーワードを正規化した条件も OR に追加したので「a-1棚」で検索しても `A-1 棚` の部品が見つかります。`npm test`（node:test）と README の説明も追加しました。
