from openai import OpenAI

client = OpenAI()
prompts = [
    "私の名前は佐藤です。1文であいさつしてください。",
    "私の名前は何ですか？前の発言を参照して答えてください。",
]

print("=== 履歴なし ===")
for prompt in prompts:
    res = client.chat.completions.create(
        model="gpt-5.6-luna",
        messages=[{"role": "user", "content": prompt}],
    )
    print("User>", prompt)
    print("Bot>", res.choices[0].message.content)

print("\n=== 履歴あり ===")
messages = []
for prompt in prompts:
    messages.append({"role": "user", "content": prompt})
    res = client.chat.completions.create(model="gpt-5.6-luna", messages=messages)
    answer = res.choices[0].message.content
    print("User>", prompt)
    print("Bot>", answer)
    messages.append({"role": "assistant", "content": answer})
