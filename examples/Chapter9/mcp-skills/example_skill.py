"""playwright-scriptスキルを使うブラウザ操作エージェント。

エージェントはスキルの手順に従い、タスク全体を1本のPlaywrightスクリプトへ
まとめて実行する。モデルのコンテキストへ戻るのはスクリプトの標準出力だけ。
"""

import asyncio
import os

from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

SITE_URL = "file://" + os.path.join(os.path.dirname(os.path.abspath(__file__)), "site", "index.html")
PROMPT = (
    f"Playwrightでブラウザを操作して調べてください。{SITE_URL} の商品一覧から"
    "最も安い商品を見つけ、その詳細ページを開いて、商品名、価格、在庫数を報告してください。"
)


async def main() -> None:
    options = ClaudeAgentOptions(
        model=os.environ.get("BROWSER_MODEL", "claude-sonnet-5"),
        cwd=os.path.dirname(os.path.abspath(__file__)),  # .claude/skills を含むディレクトリ
        skills=["playwright-script"],  # スキルを有効化（Skillツールも自動で承認される）
        allowed_tools=["Bash", "Write"],  # スクリプトの作成と実行に使うツールを事前承認
        permission_mode="acceptEdits",
    )
    async for message in query(prompt=PROMPT, options=options):
        if isinstance(message, ResultMessage):
            print("Bot>", message.result)
            usage = message.usage or {}
            input_tokens = (
                usage.get("input_tokens", 0)
                + usage.get("cache_creation_input_tokens", 0)
                + usage.get("cache_read_input_tokens", 0)
            )
            print(
                f"[使用量] ターン: {message.num_turns}, "
                f"入力: {input_tokens:,}トークン, "
                f"出力: {usage.get('output_tokens', 0):,}トークン, "
                f"料金: ${message.total_cost_usd or 0:.4f}"
            )


asyncio.run(main())
