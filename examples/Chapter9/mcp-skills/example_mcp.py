"""Playwright MCPサーバーを使うブラウザ操作エージェント。

ブラウザ操作の各ステップがMCPツール呼び出しとして実行され、
ページのスナップショットが毎ステップ、モデルのコンテキストへ戻る。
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
        mcp_servers={
            "playwright": {
                "command": "npx",
                # file://のローカルページを開くため --allow-unrestricted-file-access を付ける
                "args": ["@playwright/mcp@latest", "--headless", "--allow-unrestricted-file-access"],
            }
        },
        allowed_tools=["mcp__playwright"],  # Playwrightサーバーの全ツールを事前承認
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
