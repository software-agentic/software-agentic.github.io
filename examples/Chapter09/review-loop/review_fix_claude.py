"""簡略版レビュー・修正ループ（Claude Agent SDK版）。

レビューと修正という意味的判断はエージェントに任せ、
反復回数、終了判定、状態の永続化、権限制御はコードで決定的に制御する。

使い方: uv run python review_fix_claude.py <対象リポジトリのパス>
環境変数 REVIEW_FIX_MODEL でモデルを指定できる（既定: claude-sonnet-5）。
終了時に、SDKが報告する入出力トークン数と料金の合計を表示する。
"""

import asyncio
import json
import os
import re
import sys

from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

MAX_ROUNDS = 5
MAX_REVIEW_ATTEMPTS = 3  # レビュー結果を解釈できないときの試行上限（初回を含む）
MODEL = os.environ.get("REVIEW_FIX_MODEL", "claude-sonnet-5")
TARGET_DIR = sys.argv[1] if len(sys.argv) > 1 else "."
STATE_PATH = os.path.join(TARGET_DIR, ".review-fix-state.json")

# レビュー担当に許可するツール。読み取り系とgitの参照系コマンドだけを許可し、
# EditやWriteを渡さないことで「編集できない実行環境」を作る。
REVIEW_TOOLS = [
    "Read", "Grep", "Glob",
    "Bash(git diff:*)", "Bash(git log:*)", "Bash(git show:*)", "Bash(git status:*)",
]
FIX_TOOLS = ["Read", "Grep", "Glob", "Edit", "Write", "Bash"]

REVIEW_PROMPT = """\
`git diff main...HEAD` を確認し、この変更が導入した欠陥（バグ、セキュリティ上の問題、
テスト不足）だけを指摘してください。変更と無関係な既存の問題は対象外です。
各指摘は、修正の指示ではなく調査の手がかりとして、コードに基づいて検証してください。

検証済みの結論（再調査は不要）:
{facts}

出力は次の形式のJSONのみとし、他の文章を含めないでください。
{{"findings": [{{"file": "...", "summary": "...", "severity": "high|low"}}],
  "new_facts": ["検証の結果、問題ないと確認した事項"]}}
欠陥がなければ findings を空配列にしてください。
"""

FIX_PROMPT = """\
以下のレビュー指摘を検証し、妥当なものだけ修正してください。
誤検出だと判断した指摘は修正せず、理由を説明してください。
修正後はリポジトリ内のテストを実行し、すべて成功することを確認してから
コミットしてください。コミットしないと、次のレビューが修正を確認できません。

指摘:
{findings}
"""


# SDKが返す使用量と料金を、エージェント実行（レビュー担当・修正担当）ごとに記録する。
# 入力は、キャッシュに関わらない入力（input）、キャッシュ書き込み（cache_write）、
# キャッシュ読み取り（cache_read）に分けて集計する。単価はそれぞれ異なる。
executions: list[dict] = []


async def run_agent(prompt: str, allowed_tools: list[str], permission_mode: str, label: str = "") -> str:
    options = ClaudeAgentOptions(
        model=MODEL,
        cwd=TARGET_DIR,
        allowed_tools=allowed_tools,
        permission_mode=permission_mode,
    )
    result = ""
    async for message in query(prompt=prompt, options=options):
        if isinstance(message, ResultMessage):
            result = message.result
            usage = message.usage or {}
            record = {
                "label": label,
                "input": usage.get("input_tokens", 0),
                "cache_write": usage.get("cache_creation_input_tokens", 0),
                "cache_read": usage.get("cache_read_input_tokens", 0),
                "output": usage.get("output_tokens", 0),
                "cost_usd": message.total_cost_usd or 0.0,
                "result_head": (result or "")[:2000],
            }
            executions.append(record)
            if os.environ.get("EXEC_LOG"):
                with open(os.environ["EXEC_LOG"], "a") as f:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return result


def print_totals() -> None:
    for e in executions:
        print(
            f"[実行] {e['label']}: "
            f"入力 {e['input'] + e['cache_write'] + e['cache_read']:,}トークン, "
            f"出力 {e['output']:,}トークン, 料金 ${e['cost_usd']:.4f}"
        )
    totals = {
        k: sum(e[k] for e in executions)
        for k in ("input", "cache_write", "cache_read", "output", "cost_usd")
    }
    total_input = totals["input"] + totals["cache_write"] + totals["cache_read"]
    print(
        f"[使用量] モデル: {MODEL}, 実行回数: {len(executions)}, "
        f"入力: {total_input:,}トークン"
        f"（非キャッシュ: {totals['input']:,}, "
        f"キャッシュ書き込み: {totals['cache_write']:,}, "
        f"キャッシュ読み取り: {totals['cache_read']:,}）, "
        f"出力: {totals['output']:,}トークン, "
        f"料金: ${totals['cost_usd']:.4f}"
    )


def load_state() -> dict:
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH) as f:
            return json.load(f)
    return {"round": 0, "facts": []}


def save_state(state: dict) -> None:
    tmp_path = STATE_PATH + ".tmp"
    with open(tmp_path, "w") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, STATE_PATH)  # write-then-renameで中断に耐える


def merge_new_facts(state: dict, review: dict) -> None:
    for fact in review.get("new_facts", []):
        if fact not in state["facts"]:  # 重複排除はコードで行う
            state["facts"].append(fact)
    save_state(state)


def parse_review(output: str) -> dict:
    match = re.search(r"\{.*\}", output, re.DOTALL)
    if match is None:
        raise ValueError(f"レビュー結果をJSONとして解釈できません: {output[:200]}")
    review = json.loads(match.group(0))
    if not isinstance(review, dict) or not isinstance(review.get("findings"), list):
        raise ValueError(f"レビュー結果にfindings配列がありません: {output[:200]}")
    if not isinstance(review.get("new_facts", []), list):
        raise ValueError(f"レビュー結果のnew_factsが配列ではありません: {output[:200]}")
    return review


async def main() -> None:
    state = load_state()
    while state["round"] < MAX_ROUNDS:
        state["round"] += 1
        print(f"=== Round {state['round']} ===")

        facts = "\n".join(f"- {fact}" for fact in state["facts"]) or "（なし）"
        review = None
        for attempt in range(1, MAX_REVIEW_ATTEMPTS + 1):
            review_output = await run_agent(
                REVIEW_PROMPT.format(facts=facts),
                allowed_tools=REVIEW_TOOLS,  # レビュー担当は読み取り専用
                permission_mode="default",  # 承認の仕組みを渡さないため許可外のツールは拒否される
                label=f"review round={state['round']} attempt={attempt}",
            )
            try:
                review = parse_review(review_output)
                break
            except (ValueError, json.JSONDecodeError) as e:
                print(f"レビューに失敗しました（{attempt}回目）: {e}")
        if review is None:
            print("レビューに失敗し続けたため停止します。人間が確認してください。")
            print_totals()
            return

        merge_new_facts(state, review)

        findings = review["findings"]
        if not findings:
            print("No concern. ループを終了します。")
            print_totals()
            return

        print(f"{len(findings)}件の指摘を修正します。")
        fix_output = await run_agent(
            FIX_PROMPT.format(findings=json.dumps(findings, ensure_ascii=False, indent=2)),
            allowed_tools=FIX_TOOLS,
            permission_mode="acceptEdits",
            label=f"fix round={state['round']}",
        )
        print(fix_output)

    print(f"最大ラウンド数（{MAX_ROUNDS}）に達したため停止します。残りは人間が確認してください。")
    print_totals()


asyncio.run(main())
