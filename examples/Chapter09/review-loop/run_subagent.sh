#!/bin/bash
# 実験装置: サブエージェントを1回起動し、応答本文だけを標準出力へ返す。
# 使用量（キャッシュ内訳を含む）は環境変数 EXEC_LOG のファイルへ追記する。
# ループの制御には関与しない（制御は呼び出し側が行う）。
#
# 使い方: bash run_subagent.sh "<プロンプト>" "<allowedTools>"
# 環境変数 REVIEW_FIX_MODEL でモデルを指定できる（既定: claude-sonnet-5）。
set -euo pipefail

json=$(claude -p "$1" --model "${REVIEW_FIX_MODEL:-claude-sonnet-5}" \
  --allowedTools "$2" --output-format json)
if [ -n "${EXEC_LOG:-}" ]; then
  printf '%s\n' "$json" | PROMPT="$1" python3 -c 'import json,os,sys
d = json.load(sys.stdin); d["prompt"] = os.environ["PROMPT"]
print(json.dumps(d, ensure_ascii=False))' >> "$EXEC_LOG"
fi
printf '%s' "$json" | python3 -c 'import json,sys; print(json.load(sys.stdin)["result"])'
