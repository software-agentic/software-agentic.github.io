import json

from openai import OpenAI

prompt = "a=123456789, b=987654321 をJSON形式に変換してください。"
schema = {
    "type": "json_schema",
    "name": "mul",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
        "required": ["a", "b"],
        "additionalProperties": False,
    },
}

client = OpenAI()
res = client.responses.create(
    model="gpt-5.6-luna",
    input=prompt,
    text={"format": schema},
)
data = json.loads(res.output_text)

print("User>", prompt)
print("JSON>", data)
print("Result>", data["a"] * data["b"])
