#!/usr/bin/env bash
# reset.sh — 重置 vault-test 到 seed（每场景前后用）。
# 用法（任意 cwd）：bash docs/guides/phase-iii-test/reset.sh
set -e
# 锚定产品 repo 根（脚本位于 <root>/docs/guides/phase-iii-test/）
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
cd "$ROOT"
if [ ! -d vault-test/.git ]; then
  echo "vault-test 尚未建 seed，先跑：python docs/guides/phase-iii-test/setup_seed.py" >&2
  exit 1
fi
git -C vault-test reset --hard HEAD -q
git -C vault-test clean -fdq
echo "vault-test 已重置到 seed。"
