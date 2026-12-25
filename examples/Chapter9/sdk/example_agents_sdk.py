import os

from agents import Agent, CodeInterpreterTool, Runner, function_tool
from tavily import TavilyClient

prompt = (
    "OpenAI公式のAPI pricingを検索し、gpt-5.6-lunaの標準の入力100万トークン単価と"
    "出力100万トークン単価を調べてください（Batch APIや長文コンテキストの"
    "割増・割引は考慮しない）。入力250万トークン、出力80万トークンの場合の"
    "合計料金を python tool で計算し、参照URLも示してください。"
)


@function_tool
def search(query: str) -> str:
    """Search the web with Tavily."""
    tavily = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
    results = tavily.search(query, search_depth="advanced", max_results=7)
    return "\n\n".join(f"{r['title']}\n{r['url']}\n{r['content']}" for r in results["results"])


agent = Agent(
    name="Pricing agent",
    model="gpt-5.6-luna",
    tools=[
        search,
        CodeInterpreterTool({"type": "code_interpreter", "container": {"type": "auto"}}),
    ],
)
result = Runner.run_sync(agent, prompt)

print("User>", prompt)
print("Bot>", result.final_output)
