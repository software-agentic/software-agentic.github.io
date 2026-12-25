# 第11章「エージェンティックAIにおける実行時拡張と進化」配布コード

本ディレクトリは，書籍の第11章で説明するスキルルータとスキル進化の実行例です．第6章の部品在庫管理システムを最小構成で同梱しているため，第6章の配布コードを別途取得せずに実行できます．

第6章のアプリケーションは，Flask-SQLAlchemyによるデータモデル，サービス層，Blueprintによる画面処理から構成され，部品，入出庫，利用者をSQLiteで管理します．第11章のコードは，この基準実装の一時コピーだけを変更し，利用モデルと参照データの分類にもとづくスキル選択，Codex CLIによる開発，実行軌跡を用いたスキル候補の作成・評価・反映を示します．

## ディレクトリ構成

```text
chapter11-agent-extension-case/
├── app/                    第6章の部品在庫管理システム
│   ├── models.py           SQLAlchemyデータモデル
│   ├── services.py         在庫更新・CSV処理
│   └── views/              Blueprintによる画面処理
├── tests/                  第6章の回帰テスト
├── chapter11_case/
│   ├── runtime_extension/  スキルルータとLLM実行器
│   ├── skill_evolution/    軌跡集計，候補作成，評価，反映
│   ├── skills/             公開スキルと架空の社内専用スキル
│   ├── fixtures/           実行軌跡と評価用タスク
│   ├── tests/              第11章のテスト
│   └── runs/               実行時に生成する結果（Git管理対象外）
├── requirements.txt
├── pytest.ini
├── .env.example
└── wsgi.py
```

各モジュールと処理の詳細は，`chapter11_case/README.md`にも記載しています．

## 動作要件

- Python 3.12以上
- [uv](https://docs.astral.sh/uv/)
- Git
- OpenAI Codex CLI（`develop`，`evolve`，`smoke`を実行する場合）

以下のコマンドは，このREADMEがあるディレクトリで実行します．依存関係は`uv`の隔離環境へインストールされるため，既存のPython環境を変更しません．

## 部品在庫管理システムの起動

```bash
uv run --isolated --with-requirements requirements.txt \
  python wsgi.py
```

ブラウザで`http://127.0.0.1:5000`を開き，教材用の初期アカウント`admin`／`admin1234`でログインします．初回起動時には`instance/inventory.db`を作成します．停止するには端末で`Ctrl-C`を押します．

## 1. 実行時のスキル選択

公開データだけを参照する場合，利用モデルにかかわらず公開コアスキルだけを許可します．社内モデルでも，不要な社内情報をスキル経由で追加しないためです．以下は外部商業モデルを使う例です．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m chapter11_case route \
  --model external-commercial \
  --reference repository:public
```

社内モデルが社内データを参照する場合，公開コアスキルと社内専用スキルを許可します．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m chapter11_case route \
  --model internal-local \
  --reference repository:internal
```

外部商業モデルへ社内データを指定した場合，スキルルータはスキルを一つも渡さず，エラー終了します．モデルを自動で切り替えることもありません．このコマンドの終了コードは`2`です．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m chapter11_case route \
  --model external-commercial \
  --reference repository:internal
```

## 2. 仕入先項目の実装デモ

`develop`は，基準アプリケーションを一時Gitリポジトリへコピーし，許可されたスキルだけを`.agents/skills/`へ配置します．その後，Codex CLIを`workspace-write`サンドボックスで起動し，仕入先項目の実装とテストを依頼します．元の基準アプリケーションは変更しません．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m chapter11_case develop \
  --model external-commercial \
  --reference repository:public \
  --attempts 2
```

ルータの判断，CodexのJSONLイベント，標準エラー，Git差分，テスト結果，実行軌跡は`chapter11_case/runs/develop-*/`へ保存されます．

`run_development_demo`をPythonから呼び出す場合，`context_for_attempt`には試行番号と直前の`DevelopmentAttempt`が渡されます．呼出し側のハーネスは，前回結果と現在の参照対象のメタデータにもとづいて，次の試行で利用する`RoutingContext`を返せます．これにより，同じタスクの最初の試行では外部商業モデルと公開コアスキルを使い，後続の試行では承認済みの社内モデルと社内専用スキルへ切り替える流れを構成できます．

外部商業モデルと社内データのような許可されない組合せでは，`ReconfigurationRequired`を返し，スキル配置とLLM実行を開始しません．CLIは`reconfiguration_required: true`を含むJSONを出力します．ルータ自身はモデルを切り替えず，社内モデル用の実行器も本パッケージには同梱していないため，実際の切替えには外部ハーネスまたは開発者による承認と実行器の設定が必要です．

## 3. 実行軌跡にもとづくスキル進化

`evolve`は，`fixtures/evolution-traces.jsonl`に関連付けて記録した三つの同種問題をCodexへ渡します．Codexは変更前の`SKILL.md`と軌跡を分析し，`SKILL.md`だけを変更した候補を作ります．続いて，候補作成に使わなかったタスクで機能テストと回帰テストを実行します．評価を通過しても，既定版は自動で切り替わりません．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m chapter11_case evolve \
  --executor codex-cli \
  --skill sqlite-schema-change-core \
  --from-version 1 \
  --traces chapter11_case/fixtures/evolution-traces.jsonl \
  --output chapter11_case/runs/candidate-v2
```

候補差分と評価結果を人が確認した後，承認者名を指定して，`runs/`内のレジストリコピーだけを変更します．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m chapter11_case promote \
  --candidate chapter11_case/runs/candidate-v2 \
  --approved-by reviewer-name \
  --registry-copy chapter11_case/runs/skill-registry.json
```

反映後に問題が見つかった場合は，保存した第1版へ戻せます．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m chapter11_case rollback \
  --skill sqlite-schema-change-core \
  --to-version 1 \
  --approved-by reviewer-name \
  --registry-copy chapter11_case/runs/skill-registry.json
```

## 4. Codexの最小動作確認

`smoke`は一時Gitリポジトリへ公開コアスキルを配置し，Codexがスキルを参照して所定のJSONファイルを作れるかを確認します．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m chapter11_case smoke
```

## 5. テスト

第6章と第11章の全テストを実行します．単体テストではCodexの外部呼出しをテスト用実行器に置き換えます．

```bash
uv run --isolated --with-requirements requirements.txt \
  python -m pytest -o addopts='' \
  tests chapter11_case/tests -p no:cacheprovider
```

## 公開・利用上の注意

- `inventory-schema-internal`に含まれる社内方針と事故記録は，すべて架空の教材用データです．実在する組織の秘密情報を含みません．
- `admin`／`admin1234`と`dev-secret-key-change-me`はローカルデモ専用の初期値です．公開環境や本番環境では利用しないでください．
- Codexを使うコマンドは，利用者のCodex CLIのログイン状態を再利用します．本パッケージはAPIキーやCodexの認証ファイルを読みません．
- `chapter11_case/runtime_extension/llm_executor.py`の`OpenAIAPIExecutor`は，実装を追加するための空のインタフェースです．現時点では呼び出すと`NotImplementedError`を返し，CLIからも選択できません．
- LLMが生成したコードとスキル候補は，正しさを保証しません．テスト結果と差分を開発者が確認してから利用してください．
- 本ディレクトリは書籍の配布資料です．現時点ではオープンソースライセンスを付与していません．利用・再配布条件は書籍または配布元の案内に従ってください．
