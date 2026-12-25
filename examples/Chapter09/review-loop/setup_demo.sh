#!/bin/bash
# レビュー・修正ループの動作確認用リポジトリ demo-repo を作り直す。
# mainブランチ: 合計金額を計算する cart.py とそのテスト
# featureブランチ: 割引計算 apply_discount を追加する変更（意図的に3つの欠陥を含む）
#   1. rate = 100 と書くべき行が rate == 100 という比較になっており、丸めが効かない
#   2. 負の割引率を渡すと割引ではなく増額になる
#   3. 追加した関数のテストがない
set -euo pipefail
cd "$(dirname "$0")"

rm -rf demo-repo
mkdir demo-repo
cd demo-repo
git init --quiet --initial-branch=main

cat > .gitignore <<'EOF'
__pycache__/
*.pyc
.review-fix-state.json
EOF

cat > cart.py <<'EOF'
def total(prices):
    """カート内の商品価格の合計を返す。"""
    return sum(prices)
EOF

cat > test_cart.py <<'EOF'
import unittest

from cart import total


class TestTotal(unittest.TestCase):
    def test_total(self):
        self.assertEqual(total([100, 200, 300]), 600)

    def test_total_empty(self):
        self.assertEqual(total([]), 0)


if __name__ == "__main__":
    unittest.main()
EOF

git add .
git -c user.name=demo -c user.email=demo@example.com commit --quiet -m "Add cart total with tests"

git switch --quiet -c feature

cat > cart.py <<'EOF'
def total(prices):
    """カート内の商品価格の合計を返す。"""
    return sum(prices)


def apply_discount(price, rate):
    """rateパーセント割引後の価格を返す。100を超える割引率は100に丸める。"""
    if rate > 100:
        rate == 100
    return price * (100 - rate) / 100
EOF

git add .
git -c user.name=demo -c user.email=demo@example.com commit --quiet -m "Add apply_discount"

echo "demo-repo を作成しました（現在のブランチ: feature）"
