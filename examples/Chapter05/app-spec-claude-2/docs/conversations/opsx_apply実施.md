# ユーザの入力

/opsx:apply

# エージェントの応答

Using change: **add-inventory-value-history** (only active change; override with `/opsx:apply <other>`).

All planning artifacts complete, 0/18 tasks done. Let me read the context files (already have most in memory from this session, but re-reading fresh per instructions) plus the relevant existing app files before implementing.

Now I have a full picture. Let me implement, starting with the data model (tasks 1.1–1.2).

Now add `stock_map_as_of` and `price_map` functions at the end of models.py:

Now let's add the startup migration/backfill (task 1.2) — since this project has no migration framework (uses `db.create_all()`), I'll add a backfill routine analogous to `ensure_initial_admin`.

Now `services.py` — add `parse_date`, `add_initial_price`, `change_price`, and `historical_inventory_value`:

Let me clean up that duplicated cutoff logic:

Now update `import_parts_csv` to route through `add_initial_price` (task 2.1):

Now update `views/parts.py` — routes for create/edit (task 2.1/2.2):

Now remove the now-unused `_build_part` helper:

Good, clean. Now update the `parts/form.html` template to add the effective_date field (edit mode only):

Good — only `add_initial_price` and `change_price` write `Part.unit_price`; the write path is unified. Now let's implement tasks 3.x — the historical valuation logic tests and routes. First run the existing test suite to check nothing's broken so far.

All existing parts/inventory tests pass. Let's run the full suite too.

Let's mark progress and add tests for the price-history behavior (tasks 2.3, 2.4).

Now let's run these new tests to confirm the price-history logic works correctly.

All pass. Let's mark tasks 2.3, 2.4, 2.5 done and move to task 3.x (the query logic + its tests).

Now let's implement the view/route and template (tasks 4.1–4.3):

Now the template:

Now add a nav link in `base.html`:

Now let's write the comprehensive test suite covering the domain logic (task 3.x) and the view (task 4.x, 5.1).

Let me clean up that leftover dead line in `in_stock`:

Now run the new test suite.

Just need to wrap those two calls in `with app.app_context():`. Fixing:

All 15 tests pass. Now let's run the full suite to confirm no regressions.

Let's add the end-to-end scenario test for task 5.2 (edit price → query past date → edit again, entirely through HTTP):

All pass. Let's run the whole suite one more time as final confirmation.

## Implementation Complete

**Change:** add-inventory-value-history
**Schema:** spec-driven
**Progress:** 18/18 tasks complete ✓

### What was built

- **[app/models.py](app/models.py)** — new `PartPriceHistory` table (part_id・unit_price・effective_date), plus `price_map()` (適用開始日ベースの単価解決、同日重複は後勝ち) and `stock_map_as_of()` (指定日までの在庫数).
- **[app/services.py](app/services.py)** — `add_initial_price`（新規登録時、登録日を適用開始日として履歴を記録）, `change_price`（既存部品の単価変更、適用開始日の検証つき、価格不変なら履歴を追加しない）, `historical_inventory_value`（指定日の内訳＋合計を算出）, `parse_date`. `import_parts_csv` も統一経路に変更。
- **[app/views/parts.py](app/views/parts.py)** — 単価編集時に「適用開始日」入力を受け取り検証。単価を書き込む経路は全て履歴追記関数に一本化（直接カラム書き換えなし）。
- **[app/views/inventory.py](app/views/inventory.py)** / **[app/templates/inventory/valuation.html](app/templates/inventory/valuation.html)** — `GET /inventory/valuation` を追加。ログイン済み全ユーザーがアクセス可（管理者限定なし）。未指定/不正/未来日をエラー表示。
- **[app/templates/parts/form.html](app/templates/parts/form.html)** / **[app/templates/base.html](app/templates/base.html)** — 適用開始日入力欄とナビゲーションリンクを追加。
- **[app/__init__.py](app/__init__.py)** — `ensure_price_history()` で既存部品への初期履歴投入（マイグレーション代替、DBマイグレーションフレームワーク未導入のプロジェクトのため）。
- テスト: [tests/test_parts.py](tests/test_parts.py) に単価編集・履歴関連6件、新規 [tests/test_valuation.py](tests/test_valuation.py) に16件（バックデート適用・在庫数上限・内訳/合計・権限・エラー系・E2Eシナリオ）を追加。

### 検証

```
./.venv/Scripts/python -m pytest -q
```
97件全て成功（既存の76件含め回帰なし）。

全タスク完了です。アーカイブする際は `/opsx:archive` を実行してください。