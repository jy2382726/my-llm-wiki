# ingest：吃新/改源（四段编译）

目标 vault `<vault>`。cwd=repo 根。

1. 接 raw：异构来源先按 `protocol/adapters/<type>.md` 契约转成 `<vault>/raw/<type>/<id>.md`。
2. `python .claude/skills/llm-wiki/engine/compile.py --plan <vault>` → 算 sha256+adapter_version，输出待编译清单（未变跳过；alias 冲突前置；batch/journal 残留检测）。
3. **按 `protocol/AGENTS.md` 四段 ② 编卡**：写 1 主卡 + 更新 5-15 关联卡到 `<vault>/.staging/<slug>.md`；每写/改一张 append 一行到 `<vault>/.session/<sid>.jsonl`（字段见 AGENTS §1③）；confidence 按 AGENTS §4。
4. `python .claude/skills/llm-wiki/engine/compile.py --commit <sid> <vault>` → 原子落盘 + 更新 manifest/INDEX/log + 清空 journal。提交卡写当前 protocol_version。

## 协议变更后的重编

改了 `protocol/` 后，`lint <vault>` 的 `protocol_stale` 列出落后卡 → 对这些卡重跑 ingest（plan 会因 protocol 变 → adapter/内容判定而标 to_compile，或手动重写 staging + commit）→ 提交后其 protocol_version 刷新、掉出清单。
