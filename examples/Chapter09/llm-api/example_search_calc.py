import os

from openai import OpenAI
from tavily import TavilyClient

prompt = (
    "OpenAI公式のAPI pricingを検索し、gpt-5.6-lunaの標準の入力100万トークン単価と"
    "出力100万トークン単価を調べてください（Batch APIや長文コンテキストの"
    "割増・割引は考慮しない）。入力250万トークン、出力80万トークンの場合の"
    "合計料金を python tool で計算し、参照URLも示してください。"
)

tavily = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
results = tavily.search(prompt, search_depth="advanced", include_answer=True, max_results=7)
context = "\n\n".join(
    f"{r['title']}\n{r['url']}\n{r['content']}" for r in results["results"]
)

client = OpenAI()
res = client.responses.create(
    model="gpt-5.6-luna",
    input=f"質問:\n{prompt}\n\n検索結果:\n{context}",
    tools=[{"type": "code_interpreter", "container": {"type": "auto"}}],
    tool_choice="auto",
)

print("User>", prompt)
print("Bot>", res.output_text)
