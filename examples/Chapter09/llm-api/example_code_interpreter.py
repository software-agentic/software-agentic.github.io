from openai import OpenAI

prompt = "123456789 * 987654321 を python tool で計算し、計算式と結果を示してください。"

client = OpenAI()
res = client.responses.create(
    model="gpt-5.6-luna",
    input=prompt,
    tools=[{"type": "code_interpreter", "container": {"type": "auto"}}],
    tool_choice="required",
)

print("User>", prompt)
print("Bot>", res.output_text)
