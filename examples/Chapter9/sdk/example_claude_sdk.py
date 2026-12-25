import asyncio

from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

prompt = (
    "OpenAI公式のAPI pricingを検索し、gpt-5.6-lunaの標準の入力100万トークン単価と"
    "出力100万トークン単価を調べてください（Batch APIや長文コンテキストの"
    "割増・割引は考慮しない）。入力250万トークン、出力80万トークンの場合の"
    "合計料金を python tool で計算し、参照URLも示してください。"
)


async def main():
    options = ClaudeAgentOptions(allowed_tools=["WebSearch", "Bash"])
    async for message in query(prompt=prompt, options=options):
        if isinstance(message, ResultMessage):
            print("User>", prompt)
            print("Bot>", message.result)


asyncio.run(main())
