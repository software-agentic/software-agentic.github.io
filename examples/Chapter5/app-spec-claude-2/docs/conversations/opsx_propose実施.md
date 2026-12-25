# ユーザの入力

/opsx:propose
 以下の回答に基づいて仕様を書き起こしてください。

* 選択肢B（単価履歴）を選択します。在庫数と同様に、在庫金額も履歴から導出できるようにします。
* 照会する日付は月末日に限らず、任意の日付を指定できるようにします。
* 部品ごとの内訳（在庫一覧と同じ形式）と合計金額の両方を表示します。
* 締め処理は設けません。閲覧はログイン済みの全ユーザーに許可します。
* 単価の編集権限は現行のままとします。

# モデルの応答

Order: proposal → specs & design → tasks. Let's get proposal instructions.

Both `specs` and `design` are ready now. Let's fetch instructions for both.

全アーティファクトを作成し、検証も通りました。

## 作成した変更: `add-inventory-value-history`

[openspec/changes/add-inventory-value-history/](openspec/changes/add-inventory-value-history/) 配下に4点：

- **[proposal.md](openspec/changes/add-inventory-value-history/proposal.md)** — 単価履歴を持たせて任意日の在庫金額を遡及算出できるようにする、という変更の背景と範囲。締め処理なし・全ユーザー閲覧可・単価編集権限は現状維持、という回答をそのまま反映。
- **[specs/inventory-value-history/spec.md](openspec/changes/add-inventory-value-history/specs/inventory-value-history/spec.md)** — 新規capability。単価履歴保持、任意日照会（過去日/本日一致/未来日エラー/未登録部品除外/ゼロ在庫含む）、内訳と合計の整合性、閲覧権限（全ログインユーザー可、未ログインはリダイレクト）の4要求・11シナリオ。
- **[design.md](openspec/changes/add-inventory-value-history/design.md)** — 単価履歴を追記型の別テーブルとして持たせる方針、代替案（現在値のみログ／Part行複製）を却下した理由、UTC時刻境界のズレなど既知のリスクを記載。
- **[tasks.md](openspec/changes/add-inventory-value-history/tasks.md)** — データモデル→単価書き込み経路の一本化→算出ロジック→画面→受け入れ確認、の5グループ・19タスク。各タスクに検証方法を明記。

`openspec validate --strict` も通過しています。実装に進む際は `/opsx:apply` を実行してください。