from openai import OpenAI

client = OpenAI()
prompts = [
    "私の名前は佐藤です。1文であいさつしてください。",
    "私の名前は何ですか？前の発言を参照して答えてください。",
]

print("=== 履歴なし ===")
for prompt in prompts:
    res = client.responses.create(model="gpt-5.6-luna", input=prompt)
    print("User>", prompt)
    print("Bot>", res.output_text)

print("\n=== 履歴あり ===")
previous_response_id = None
for prompt in prompts:
    res = client.responses.create(
        model="gpt-5.6-luna",
        input=prompt,
        previous_response_id=previous_response_id,
    )
    print("User>", prompt)
    print("Bot>", res.output_text)
    previous_response_id = res.id
