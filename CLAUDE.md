# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 语言（铁律）

**本项目语言为中文。** 除以下情况可用英文外，一律使用中文：

- 代码、命令、标识符；
- 专有技术名词（如 RAG、Token、Embedding、AGENTS.md）；
- 为保持原义、避免歧义必须保留的英文描述（如本文件「工作规范」章节原文引入的提示词）。

## 项目概述

**my-llm-wiki** 是一个「编译时 RAG / compile-time RAG」知识库系统的开发项目：用 LLM 当"编译器"，把原始文档一次性编译成结构化、双向链接的 Markdown 知识卡片，查询时只读 wiki、不重新检索。

本仓库含两部分：
- **产品 repo 骨架**（`src/`、`tests/`）—— Path A 下**保持空**（预留给 Path B 产品化）；当前编译器 / lint 实现是 vault 内薄脚本（`vault/.scripts/`），不在产品 repo。
- **知识库实例 vault**（`vault/`）—— 自包含、可被 Obsidian 直接打开的知识库；**独立 git 仓库**，本 repo 用 `/vault/` 忽略之。

## 当前状态

Phase I（T0–T4 · 手工可用）+ Phase II（T5–T7 · `compile.py`/`lint.py` 自动化 + Obsidian + M1–M7 终验）**已完成**（vault 分支 `phase-ii` 验收 PASS）。Phase III（5 模块 M1–M5）**已完成**——M1 内容展现 + M2 topic 自动化 + M3 commit/格式层 + M4 库管理命令（F3 归档/恢复 + F6 改名 + F7 崩溃恢复）全实施，M5 lint 自动修经 step 0 评估**剔除**（可修 rule 已有独立命令 sync/refresh-topics/archive）。

Phase IV 技术债批次（2026-07-18）**收口**：精选 4 条债——BL-1（`manifest_hash_stale` lint rule，warning，堵 CRLF hash 漂移）+ BL-2（AGENTS §3 钉 `content_hash` 落盘字节口径 + §1③ 交叉引用）+ BL-11（`_derive_raw_hashes` helper，commit/recover 共用）+ BL-13（rename ③ skip old）。pytest 130 passed、真 vault lint 0 stale。lint rule 15→16。详见 [登记册](docs/backlog/future-work-and-tech-debt.md) + [plan](docs/superpowers/plans/2026-07-18-tech-debt-batch.md)。

**Skill / vault 解耦（Phase V · 2026-07-18）已完成**：KB 管理能力（engine + 协议）从 `vault/.scripts/` 搬入产品 repo `.claude/skills/llm-wiki/`（单一 Skill，5 动词入口）；vault 退化为纯内容（raw/wiki/manifest/config），无治理 md（`AGENTS.md` / `CLAUDE.md` / `.scripts/` 全移除）。lint rule 16→17（加 `protocol_stale`）；pytest 140 passed。详见 [重构 spec](docs/superpowers/specs/2026-07-18-skill-vault-decouple-design.md)。

- `vault/` **已完整实施**：`.scripts/compile.py`（plan/commit/sync + archive/restore/rename/recover）+ `.scripts/lint.py`（16 rule）+ `wiki/`（SCHEMA.md + 9 张卡）+ AGENTS.md + `.compile-manifest.json`。
- `src/` / `tests/` 仍空（Path A，预留 Path B）。
- **动手前先读**：[设计 spec](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)（版本号由文档内管理）；做 Phase III 加读 [Phase III backlog](docs/superpowers/specs/2026-07-13-phase-iii-backlog.md) + [开发流程手册](docs/prompts/2026-07-13-phase-iii-development-flow.md)；任何实施前读 [LEARNINGS.md](docs/LEARNINGS.md)（踩坑预警）。

## 仓库结构（双仓）

```
my-llm-wiki/            # 产品 repo（本仓库）
├── CLAUDE.md           # 本文件 = 项目开发宪法
├── docs/                # 契约/计划/复盘/手册（详见「关键指针」）
├── src/                # Path A 下保持空（预留给 Path B 产品化）
├── tests/              # Path A 下保持空（测试落 vault/.scripts/）
└── vault/              # 独立 git repo（被 /vault/ 忽略）
```

- 产品 repo 根 `.gitignore` 必含 `/vault/`；vault 有自己的 `.git` 与 `.gitignore`（忽略 `.search/`）。
- 新机器需**两步 clone**（产品 repo + vault repo 分别 clone），见 [设计 spec §4.4](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)。

## 开发约定

- **技术栈已锁定（Path A）**：编译器即 Claude Code（读 `vault/AGENTS.md`，无独立工具）；薄脚本用 **Python**（stdlib 优先、零依赖），落点 `vault/.scripts/`（`compile.py` / `lint.py`）；`src/` 在 Path A 下**保持空**（预留给 Path B 产品化）。详见 [设计 spec §4.3](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)。
- **Skill / vault 解耦**：KB 管理能力（engine + 协议）在产品 repo `.claude/skills/llm-wiki/`（单一 Skill，5 动词入口）；vault 是纯内容（raw/wiki/manifest/config），无治理 md。进 vault 子目录操作时，agent 靠已加载的 Skill（非 vault 内 CLAUDE.md）拿上下文。详见 [重构 spec](docs/superpowers/specs/2026-07-18-skill-vault-decouple-design.md)。
- 协议可移植：vault 的编译器协议真相源是 `vault/AGENTS.md`（agent 无关，跨 Codex / openclaw），见 [设计 spec §9](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)。

## 工作规范（原文引入 · 未翻译）

> 以下编码行为准则引自 [andrej-karpathy-skills](https://github.com/multica-ai/andrej-karpathy-skills/blob/main/CLAUDE.md) 仓库，保持英文原文以避免翻译歧义。

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

### 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

### 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

### 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.

## 关键指针

- 设计蓝本（确定性契约）：[`docs/superpowers/specs/2026-07-12-llm-wiki-design.md`](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)
- Phase III 功能积压（M1–M5 模块编排，已完成·M5 剔除）：[`docs/superpowers/specs/2026-07-13-phase-iii-backlog.md`](docs/superpowers/specs/2026-07-13-phase-iii-backlog.md)
- Phase IV 待办 + 遗留技术债登记册（向前看的未完成事项真相源）：[`docs/backlog/future-work-and-tech-debt.md`](docs/backlog/future-work-and-tech-debt.md)
- 实施计划：[`docs/superpowers/plans/`](docs/superpowers/plans/)（Phase II `2026-07-12-implementation-plan.md` + Phase III 各模块 plan + Phase IV 技术债批次 `2026-07-18-tech-debt-batch.md`）
- 开发流程手册：[`docs/prompts/`](docs/prompts/)（Phase II kickoff + Phase III 流程 + minor 积压）
- 踩坑预警（实施前必读）：[`docs/LEARNINGS.md`](docs/LEARNINGS.md)
- 源数据准备手册：[`docs/guides/source-preparation.md`](docs/guides/source-preparation.md)
- 调研稿（历史）：[`docs/design-draft.md`](docs/design-draft.md)
- 知识库管理规范（vault 语境）：[`vault/CLAUDE.md`](vault/CLAUDE.md)
