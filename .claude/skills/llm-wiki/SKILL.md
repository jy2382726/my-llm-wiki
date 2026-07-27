---
name: llm-wiki
description: 运维 my-llm-wiki 知识库 vault——bootstrap/ingest/lint/curate/query。经 engine 脚本操作指定 vault；协议与卡片契约见 protocol/。
---

# llm-wiki Skill

运维 my-llm-wiki 知识库（vault）。5 个动词 × 显式 `<vault>` 路径。**cwd 始终 = 产品 repo 根，绝不 cd 进 vault**（cd 进 vault 会让 engine 的 cwd 相对路径 + `git -C vault` 失效）。

## 何时用

操作一个 llm-wiki vault 时（编译、体检、归档/改名/恢复、检索、建库）。

## cwd 契约（硬约束）

- 所有 engine 调用 cwd = 产品 repo 根；**不 cd 进 vault**；vault 由位置参数给。
- 编辑卡用绝对 / repo 相对路径（Edit/Write 工具收绝对路径）。

## 5 动词分发表

| 动词 | 何时用 | 调 engine（cwd=repo 根） | 看 ref |
|------|--------|--------------------------|--------|
| `bootstrap <new-path>` | 新建空 vault | `python .claude/skills/llm-wiki/engine/compile.py --bootstrap <new-path>` | refs/bootstrap.md |
| `ingest <vault>` | 吃新/改源（四段编译） | `ingest_front.py`（归一化 raw）→ `compile.py --plan`→agent 编卡→journal→`--commit <sid>` | refs/ingest.md |
| `lint <vault>` | 体检（含 protocol_stale 待重编清单） | `python .claude/skills/llm-wiki/engine/lint.py <vault>` | refs/lint.md |
| `curate <vault>` | 归档/恢复/改名/崩溃恢复/手工卡入册 | `compile.py --archive/--restore/--rename/--recover/--sync` | refs/curate.md |
| `query <vault>` | Tier 0 检索（只读 INDEX 沿双链） | （只读 wiki/INDEX.md） | refs/query.md |

## 指针（指向，不复制）

- 编译协议（四段、选卡、confidence）：`protocol/AGENTS.md`
- 卡片契约（8 type、字段、slug 规则）：`protocol/SCHEMA.md`
- engine 胶水：`engine/compile.py`、`engine/lint.py`

## 协议变更后

改了 `protocol/AGENTS.md` 或 `protocol/SCHEMA.md` → 对各 vault 跑 `lint`，看 `protocol_stale` 出的「待重编清单」→ 重编（ingest）→ 提交卡刷新 protocol_version、掉出清单。详见 refs/ingest.md 末「协议变更」。
