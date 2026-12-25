# 第11章「エージェンティックAIにおける実行時拡張と進化」実行パッケージ

『エージェンティックAIによるソフトウェア開発』第11章の11.1.2「実行時拡張の実装例」と11.2.2「進化の実装例」に対応する実行例です．Flask-SQLAlchemy，サービス層，Blueprintで構成された第6章の部品在庫管理システムを一時ディレクトリへ複製し，スキルルータとLLMエージェントの処理を確認できます．

## 本パッケージで確認できる内容

- 利用モデルと参照データの分類にもとづくスキルへのアクセス許可
- 外部商業モデルが社内データを参照する場合のエラー終了
- 公開コアスキルと架空の社内専用スキルのアクセス制御
- Codex CLIによる仕入先項目の実装とテスト
- タスク，利用スキル，エラーを記録時に関連付けた実行軌跡
- 三つの異なるタスクで確認した同種問題からのスキル候補作成
- 未使用タスクの機能テスト，回帰テスト，人間の承認，既定版の切替えとロールバック

## ディレクトリ構成

```text
chapter11_case/
├── README.md
├── __main__.py
├── runtime_extension/           … 11.1.2 実行時拡張
│   ├── router.py                … モデルと参照データによる判断
│   ├── llm_executor.py          … LLM実行器の共通インタフェース
│   ├── codex_runner.py          … Codex CLIの非対話実行
│   ├── development.py           … 仕入先項目の実装デモ
│   ├── workspace.py             … 一時Gitワークスペース
│   └── smoke.py                 … CodexとSkill検出の最小確認
├── skill_evolution/             … 11.2.2 スキル進化
│   ├── trace_store.py           … 軌跡の関連付け，集計，取得
│   ├── evolution.py             … LLM候補作成，承認，切替え
│   └── evaluation.py            … 変更前後の機能・回帰評価
├── skills/                      … 公開コアと架空の社内専用スキル
├── fixtures/                    … 受入テストと実行軌跡例
├── tests/                       … Router，実行器，軌跡，進化のテスト
├── runs/                        … 実行結果（Git管理対象外）
└── skill-registry.json          … スキルルータが参照するレジストリ
```

## 動作要件

- Python 3.12以上
- `uv`
- Git
- OpenAI Codex CLI

Codexを呼び出す処理は，Codex CLIの現在のログイン状態を利用します．本パッケージはAPIキーやCodexの認証ファイルを読みません．`llm_executor.py`の`OpenAIAPIExecutor`は将来のAPI実装に向けた空のインタフェースであり，CLIからは選択できません．

以下のコマンドは，配布コードのルートディレクトリで実行します．

## 11.1.2 実行時拡張

公開データだけを参照する場合は，社内モデルでも公開コアスキルだけを許可し，不要な社内情報を追加しません．以下は外部商業モデルの例です．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m chapter11_case route \
  --model external-commercial \
  --reference repository:public
```

社内モデルが社内データを参照する場合，公開コアと社内専用スキルを許可します．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m chapter11_case route \
  --model internal-local \
  --reference repository:internal
```

外部商業モデルに社内データを与えた場合，終了コード`2`と`error`を返し，どのスキルも配置しません．モデルの自動切替えも実施しません．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m chapter11_case route \
  --model external-commercial \
  --reference repository:internal
```

仕入先項目の実装デモでは，公開コアスキルだけを一時リポジトリの`.agents/skills/`へ配置し，Codex CLIを`workspace-write`サンドボックスで起動します．受入テストは，仕入先項目がSQLAlchemyモデル，新規登録・編集画面，CSVテンプレートとCSV取込へ反映されることに加え，旧SQLiteデータベースをデータ損失なく繰り返し移行できることを検査します．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m chapter11_case develop \
  --model external-commercial \
  --reference repository:public \
  --attempts 2
```

実行後は，Routerの判断，CodexのJSONLイベント，標準エラー，Git差分，テスト結果，標準化した実行軌跡を`runs/develop-*/`へ保存します．

`run_development_demo`は，各実行試行の開始前にその時点の`RoutingContext`から利用可能なスキルを判断します．CLIでは指定したモデルと`--reference`を全試行で利用しますが，Pythonから呼び出す場合は`context_for_attempt(attempt_number, previous_attempt)`を指定できます．呼出し側のハーネスは，直前の`DevelopmentAttempt`に含まれる成否，テスト結果，利用したContextおよびRoute判断を確認し，参照対象の変化を次の試行の`RoutingContext`へ反映できます．データ分類には，メタデータまたはプロジェクト設定で明示した値を与え，Router自身は分類を推測しません．

許可されないモデルとデータ分類の組合せを検出した場合，`run_development_demo`は`ReconfigurationRequired`を返し，スキル配置とLLM実行を開始しません．CLIでは`reconfiguration_required: true`，試行番号および理由をJSONで出力します．Router自身はモデルを自動で切り替えません．社内モデル用の実行器も本パッケージには含まないため，実際の切替えには外部ハーネスまたは開発者による承認と実行器の設定が必要です．

### 書稿の擬似コードとの対応
| 書稿の表現 | 配布コードの実装 |
|---|---|
| `execution.attempts(task)` | `run_development_demo`内の試行ループ |
| `previous_result` | 直前の`DevelopmentAttempt` |
| `attempt.approved_model` | `context_for_attempt`が返す`RoutingContext.model` |
| 現在の参照対象と分類 | `RoutingContext.referenced_data` |
| `request_reconfiguration` | `ReconfigurationRequired`とCLIの構造化JSON |
| 一時的なSkill配置 | `TemporaryDevelopmentWorkspace`と`SkillRouter.materialize` |

代表的な流れは，最初の試行で外部商業モデルと公開コアスキルを使い，その結果から社内参照の必要性が判明した後，外部ハーネスが承認済みの社内モデルと社内データを表すContextを次の試行へ渡すものです．テストでは実行器を差し替えてこの二段階を再現し，二回目だけに社内専用スキルが配置されること，一時Workspaceが削除されること，配布時のRegistryが変更されないことを検証します．

## 11.2.2 スキル進化

`fixtures/evolution-traces.jsonl`は，保管場所，調達リードタイム，発注単位の三つの異なるタスクで生じた`duplicate_column`を収録しています．別の`migration_timeout`も一件含むため，`TraceStore`が同一のSkill版とエラー種別だけを集計することを確認できます．`fixtures/book-trace.json`は，書稿から参照しやすい単一の軌跡例です．

実運用では11.1.2の実行記録を`evolve`の入力に利用できますが，本例では複数タスクの証拠を再現可能にするため，あらかじめ用意した擬似履歴を用います．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m chapter11_case evolve \
  --executor codex-cli \
  --skill sqlite-schema-change-core \
  --from-version 1 \
  --traces chapter11_case/fixtures/evolution-traces.jsonl \
  --output chapter11_case/runs/candidate-v2
```

`evolve`はCodexを三回起動します．最初の呼出しで関連軌跡と変更前の`SKILL.md`から候補を作り，続く二回の呼出しで変更前と候補をそれぞれ未使用の`warehouse_zone`列追加タスクへ適用します．機能テストはSQLAlchemyアプリケーションへ組み込んだ軽量SQLiteマイグレーションの初回実行，再実行，列定義の衝突を検査し，回帰テストは既存データと第6章の既存機能を検査します．

LLMが変更できるのは候補の`SKILL.md`だけです．評価にスキル内の実行スクリプトは使いません．`evolve`は候補と評価レポートを作りますが，既定版を自動変更しません．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m chapter11_case promote \
  --candidate chapter11_case/runs/candidate-v2 \
  --approved-by reviewer-name \
  --registry-copy chapter11_case/runs/skill-registry.json
```

`promote`は評価通過と承認者名を確認し，`SKILL.md`と`agents/openai.yaml`だけを`runs/promoted/`へ配置したうえで，`runs/`内のレジストリコピーを切り替えます．変更前のスキル，関連軌跡，候補差分，評価レポートは`runs/archive/`へ保管します．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m chapter11_case rollback \
  --skill sqlite-schema-change-core \
  --to-version 1 \
  --approved-by reviewer-name \
  --registry-copy chapter11_case/runs/skill-registry.json
```

## Codex smoke

スキル進化全体より軽量な実行確認です．一時Gitリポジトリに公開コアスキルを配置し，Codexから明示的に`$sqlite-schema-change-core`を読み，固定形式のJSONファイルを作成します．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m chapter11_case smoke
```

JSONLイベント，CLI警告，結果JSON，実行概要は`runs/smoke-*/`へ保存し，一時ワークスペースは実行後に削除します．

## テスト

第6章と第11章のテストをまとめて実行します．単体テストはCodexの外部呼出しをテスト用実行器に置き換えますが，一時アプリの変更とpytestの機能・回帰テストは実際に実行します．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m pytest -q tests chapter11_case/tests -p no:cacheprovider
```

## 注意事項

- `inventory-schema-internal`の方針と事故記録は，すべて架空の教材用データです．
- スキルルータは参照データの分類を推測しません．メタデータまたはプロジェクト設定から明示的に与えます．
- Codexが生成したコードとスキル候補の正しさは保証されません．決定的なテストと開発者による差分レビューを必要とします．
- `promote`と`rollback`は`runs/`内のレジストリコピーだけを変更し，配布時の`skill-registry.json`と変更前のスキルを保持します．
