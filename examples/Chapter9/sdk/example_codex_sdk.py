from openai_codex import Codex, Sandbox

prompt = (
    "OpenAI公式のAPI pricingを検索し、gpt-5.6-lunaの標準の入力100万トークン単価と"
    "出力100万トークン単価を調べてください（Batch APIや長文コンテキストの"
    "割増・割引は考慮しない）。入力250万トークン、出力80万トークンの場合の"
    "合計料金を python tool で計算し、参照URLも示してください。"
)

with Codex() as codex:
    thread = codex.thread_start(sandbox=Sandbox.read_only)
    result = thread.run(prompt)

print("User>", prompt)
print("Bot>", result.final_response)
