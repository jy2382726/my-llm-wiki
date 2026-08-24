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
- **产品 repo**（`src/`）—— Path A 下 `src/` **保持空**（预留给 Path B 产品化）；engine（compile/lint/ingest_front）+ 协议（SCHEMA/AGENTS/adapters）+ 测试在 `.claude/skills/llm-wiki/` 与 `tests/`（Phase V 从 vault 搬入产品 repo，vault 退化为纯内容）。
- **知识库实例 vault**（`vault/`）—— 自包含、可被 Obsidian 直接打开的知识库；**独立 git 仓库**，本 repo 用 `/vault/` 忽略之。

## 当前状态（2026-08-24）

**阶段**：Phase I–V 全部完成，当前处于运维优化期——按登记册滚动批次收口（最近批次见登记册维护日志）。

- engine 已完整实施（产品 repo `.claude/skills/llm-wiki/engine/`）：`compile.py`（plan/commit/sync + archive/restore/rename/recover + journal-append/append-related/find-related + rename-raw-titled + bootstrap[种 `.obsidian/` 基础配置]）+ `lint.py`（**28 rule**）+ `ingest_front.py`（归一化前端 + normalize-md）+ `protocol/`（SCHEMA + AGENTS + adapters/）。
- 测试基线：pytest **308 passed + 5 skipped**（L2 integration；用 `.venv/Scripts/python.exe -m pytest` 跑，dev 依赖见 `tests/requirements-dev.txt`）。
- repo 根 `install.py`：一键安装/自检（venv + dev 依赖 + `.env` 骨架 + 就绪报告；`--check` 只体检零副作用）——公开分发地基（BL-58 批 1；批 2 = BL-59 CI + 发布管理）。
- `src/` 仍空（Path A，预留 Path B）；`tests/` 含 test_compile/lint/ingest_front* + fixtures + conftest + requirements-dev.txt。
- **动手前先读**：[设计 spec](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)（版本号由文档内管理）；任何实施前读 [LEARNINGS.md](docs/LEARNINGS.md)（踩坑预警）。
- 向前看的未完成事项真相源：[登记册](docs/backlog/future-work-and-tech-debt.md)。

## 仓库结构（双仓）

```
my-llm-wiki/            # 产品 repo（本仓库）
├── CLAUDE.md           # 本文件 = 项目开发宪法
├── docs/                # 契约/计划/复盘/手册（详见「关键指针」）
├── src/                # Path A 下保持空（预留给 Path B 产品化）
├── tests/              # engine 单测 + L2 集成 + fixtures（test_compile/lint/ingest_front* + conftest + requirements-dev.txt）
└── vault/              # 独立 git repo（被 /vault/ 忽略）
```

- 产品 repo 根 `.gitignore` 必含 `/vault/`；vault 有自己的 `.git` 与 `.gitignore`（忽略 `.search/`）。
- 新机器需**两步 clone**（产品 repo + vault repo 分别 clone），见 [设计 spec §4.4](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)。

## 开发约定

- **技术栈已锁定（Path A）**：编译器即 Claude Code（读 `.claude/skills/llm-wiki/protocol/AGENTS.md`，无独立工具）；engine 薄脚本用 **Python**（stdlib 优先、**基本零依赖**——compile/lint 零第三方 import；`ingest_front.convert_mineru`/`check_mineru_reachable` 用 `curl_cffi`（精准解析 API 3 步：POST / GET 轮询 / CDN zip + **Step 2 PUT urllib 空 CT 例外**），因本机 Windows OpenSSL vs cdn-mineru CDN TLS 栈级不兼容 + 官方 SDK 用 httpx 同撞墙且不可 hook，无纯 stdlib/requests 解，2026-07-18 用户授权 BL-3 局部用、2026-07-19 扩精准解析全栈；详见 LEARNINGS L20/L23），落点 `.claude/skills/llm-wiki/engine/`（`compile.py` / `lint.py` / `ingest_front.py`）；markitdown 经 subprocess CLI 调（不 import）。`src/` 在 Path A 下**保持空**（预留给 Path B 产品化）。详见 [设计 spec §4.3](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)。
- **Skill / vault 解耦**：KB 管理能力（engine + 协议）在产品 repo `.claude/skills/llm-wiki/`（单一 Skill，5 动词入口）；vault 是纯内容（raw/wiki/manifest/config），无治理 md。进 vault 子目录操作时，agent 靠已加载的 Skill（非 vault 内 CLAUDE.md）拿上下文。详见 [重构 spec](docs/superpowers/specs/2026-07-18-skill-vault-decouple-design.md)。
- **Skill 文档自闭环**（铁律）：Skill/vault 说明文档（AGENTS/SCHEMA/adapters/refs/templates/SKILL）**禁含项目 docs 的任何引用**——链接（`spec §x.x`、plan 路径）**和**出处标注（`BL-#` 编号、`LEARNINGS L#`、`附录 C` 等）均算，内容直接内联，迁移不断链。**任何修改 Skill 的内容都要保持整个 Skill 自闭环**（持续约束，非一次性 sweep——改一处也要复核不引入新 docs 引用；2026-08-01 sweep 补了 `BL-#` 出处标注遗漏）。engine 脚本注释例外（按授权保留）。详见 memory `skill-vault-self-contained-no-docs-refs`。
- **CLAUDE.md 状态段纪律**：批次收口记录只进登记册（登记表状态列 + 维护日志），**不进 CLAUDE.md**；「当前状态」段仅在阶段或事实变化时更新（如 pytest 基线变、engine 新命令落成、阶段切换），**禁止追加批次段落**。
- 协议可移植：编译器协议真相源是产品 repo `.claude/skills/llm-wiki/protocol/AGENTS.md`（Phase V 起 vault 无 AGENTS.md、纯内容；agent 无关，跨 Codex / openclaw），见 [设计 spec §9](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)。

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
- 实施计划：[`docs/superpowers/plans/`](docs/superpowers/plans/)（Phase II 起各批次实施 plan，按日期文件名归档）
- 开发流程手册：[`docs/prompts/`](docs/prompts/)（Phase II kickoff + Phase III 流程 + minor 积压）
- 踩坑预警（实施前必读）：[`docs/LEARNINGS.md`](docs/LEARNINGS.md)
- 源数据准备手册：[`docs/guides/source-preparation.md`](docs/guides/source-preparation.md)
- 调研稿（历史）：[`docs/design-draft.md`](docs/design-draft.md)
- 知识库管理规范（vault 语境）：[`vault/CLAUDE.md`](vault/CLAUDE.md)
