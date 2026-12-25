"""自作MCPサーバー（search_server.py）を接続するエージェント。

9.2節・9.3節と同じ価格調査の課題を、自作MCPサーバー経由の検索で解く。
検索ツールの実装はサーバー側にあり、エージェント側は接続の宣言だけを行う。
"""

import asyncio
import os

from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

SERVER_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "search_server.py")
PROMPT = (
    "OpenAI公式のAPI pricingを検索し、gpt-5.6-lunaの標準の入力100万トークン単価と"
    "出力100万トークン単価を調べてください（Batch APIや長文コンテキストの割増・割引は"
    "考慮しない）。入力250万トークン、出力80万トークンの場合の合計料金を計算し、"
    "参照URLも示してください。"
)


async def main() -> None:
    options = ClaudeAgentOptions(
        model=os.environ.get("SEARCH_MODEL", "claude-sonnet-5"),
        mcp_servers={
            "search": {"command": "uv", "args": ["run", "python", SERVER_PATH]},
        },
        allowed_tools=["mcp__search__search", "Bash"],  # 自作サーバーの検索ツールと計算用のBash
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
