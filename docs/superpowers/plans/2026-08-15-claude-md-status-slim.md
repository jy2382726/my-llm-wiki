# CLAUDE.md「当前状态」去流水账 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** CLAUDE.md「当前状态」段从约 20 段批次流水账瘦身为「阶段定位 + 事实清单」（≤12 行），历史依赖登记册/plans/git log 三重既有管理，并加防复发纪律（开发约定 + memory）。

**Architecture:** 纯文档变更，两个交付物——① CLAUDE.md 重写（删 L23–L63、新写状态段、开发约定加纪律条目、关键指针一行微调）；② memory 新记一条纪律。依据 [spec](../specs/2026-08-15-claude-md-status-slim-design.md)。

**Tech Stack:** Markdown 编辑 + git + grep/wc 验证（无代码、无测试框架）。

## Global Constraints

- 本项目语言为中文（CLAUDE.md「语言（铁律）」）；代码/命令/专有名词除外。
- **纯文档变更**：只改 CLAUDE.md 与 memory 目录；不触 engine、协议（SCHEMA/AGENTS/adapters）、vault、Skill 文档、登记册、plans、LEARNINGS。
- 删除安全性：只删「段落→既有管理处」映射表中已验证有锚点的段落；任何段落发现独有信息 → 中止并上报，不擅自处置。
- commit message 中文、`docs:` 前缀，结尾 `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`。
- memory 写入规范：一个文件一个事实，frontmatter `name/description/metadata.type`，写后更新 `MEMORY.md` 索引一行。

---

### Task 1: CLAUDE.md 状态段重写 + 防复发约定

**Files:**
- Modify: `CLAUDE.md`（L21–L67「当前状态」段整体重写；「开发约定」段插一条；「关键指针」段改一行）

**Interfaces:**
- Consumes: spec §3 目标形态、§4 指针微调、§5 不做清单。
- Produces: 新「当前状态」段（后续批次收口**不**再改此段，除非阶段/事实变化——Task 2 的 memory 依赖此语义）。

- [ ] **Step 1: 验证删除安全性（锚点核对）**

下表是 CLAUDE.md L23–L63 每段与既有管理处的映射（已预先比对，executor 只需验证锚点存在）。逐条跑 grep，任一锚点缺失 → 中止上报：

| # | CLAUDE.md 段落（行） | 既有管理处锚点 |
|---|---|---|
| 1 | Phase I+II+III 概述（L23） | 登记册 §1「成熟度快照」+ `plans/2026-07-12-implementation-plan.md` |
| 2 | Phase IV 技术债批次（L25） | 登记册 §4「2026-07-18 技术债批次收口」+ BL-1/2/11/13 条目 |
| 3 | Phase V Skill/vault 解耦（L27） | 登记册 §4「2026-07-18 Phase V…收口」+ `plans/2026-07-18-skill-vault-decouple.md` |
| 4 | BL-3 入库前端（L29） | 登记册 BL-3 条目（✅ 记录） |
| 5 | MinerU 精准解析（L31） | 登记册 BL-23 条目 |
| 6 | BL-24/25/26（L33） | 登记册 §4「2026-07-27 BL-24/25/26 收口」+ BL-24/25/26 条目 |
| 7 | BL-24 扩展 raw 图搬运（L35） | 登记册 §4「2026-07-27 BL-24 扩展」+ BL-28 条目 |
| 8 | BL-30 可选测试（L37） | 登记册 BL-30 条目 + §4 对应收口条 |
| 9 | BL-32 raw↔wiki 引用（L39） | 登记册 BL-32 条目 + §4 对应条 |
| 10 | Skill 文档自闭环（L41） | CLAUDE.md「开发约定」既有「Skill 文档自闭环」条目 + memory `skill-vault-self-contained-no-docs-refs`（**非登记册，归属已在文件内**） |
| 11 | BL-19/20/21/22（L43） | 登记册 §4「2026-08-01 BL-19/20/21/22 小修批次收口」+ 各条目 |
| 12 | 复盘清单修复批次（L45） | 登记册 §4「2026-08-01 复盘清单修复批次」 |
| 13 | 同步机制 P0-P1（L47） | 登记册 BL-35 条目（P0/P1 ✅ 记录） |
| 14 | B 根治 raw_hashes 派生（L49） | 登记册 §4「2026-08-01 B 根治」 |
| 15 | BL-34/36 收口（L51） | 登记册 §4「2026-08-01 BL-34/36 收口批次」 |
| 16 | BL-37 深度建模（L53） | 登记册 §4「2026-08-01 BL-37…完成」+ BL-37 条目 |
| 17 | BL-38 topic origin（L55） | 登记册 §4「2026-08-01 BL-38…根治完成」+ BL-38 条目 |
| 18 | 别名冲突根治（L57） | `plans/2026-08-09-alias-conflict-and-agents-sync.md` + git log（**登记册无此批条目，靠 plan + git 覆盖**） |
| 19 | BL-39…46（L59） | 登记册 §4「2026-08-15 BL-39…46 优化修复批次收口」+ 各条目 |
| 20 | BL-47/48（L61） | 登记册 §4「2026-08-15 BL-47/48 收口批次」+ 各条目 |
| 21 | BL-49 + 首轮编译验证（L63） | 登记册 §4「2026-08-15 BL-49 收口」+ BL-49/50 条目 |

Run: `grep -c "BL-3\|BL-23\|BL-24\|BL-28\|BL-30\|BL-32\|BL-35\|BL-37\|BL-38\|BL-49\|BL-50" docs/backlog/future-work-and-tech-debt.md`
Expected: ≥11（登记册条目锚点全部存在）
Run: `ls docs/superpowers/plans/2026-07-12-implementation-plan.md docs/superpowers/plans/2026-07-18-skill-vault-decouple.md docs/superpowers/plans/2026-08-09-alias-conflict-and-agents-sync.md`
Expected: 三文件均存在（无 "No such file"）

- [ ] **Step 2: 重写「当前状态」段**

将 CLAUDE.md 从 `## 当前状态`（L21）到 L67（「动手前先读」条目，含）的整段替换为：

```markdown
## 当前状态（2026-08-15）

**阶段**：Phase I–V 全部完成，当前处于运维优化期——按登记册滚动批次收口（最近批次见登记册维护日志）。

- engine 已完整实施（产品 repo `.claude/skills/llm-wiki/engine/`）：`compile.py`（plan/commit/sync + archive/restore/rename/recover + journal-append/append-related/find-related）+ `lint.py`（**22 rule**）+ `ingest_front.py`（归一化前端 + normalize-md）+ `protocol/`（SCHEMA + AGENTS + adapters/）。
- 测试基线：pytest **266 passed + 5 skipped**（L2 integration）。
- `src/` 仍空（Path A，预留 Path B）；`tests/` 含 test_compile/lint/ingest_front* + fixtures + conftest + requirements-dev.txt。
- **动手前先读**：[设计 spec](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)（版本号由文档内管理）；任何实施前读 [LEARNINGS.md](docs/LEARNINGS.md)（踩坑预警）。
- 向前看的未完成事项真相源：[登记册](docs/backlog/future-work-and-tech-debt.md)。
```

注意：L65–L67 原三条的内容已并入上文的 bullet 1/3/4，整段替换不丢信息；原 L67 中「做 Phase III 加读…」的过时条件句不保留（Phase III 已完成）。

- [ ] **Step 3: 「开发约定」加防复发纪律条目**

在「开发约定」列表「**Skill 文档自闭环**（铁律）」条目之后、「协议可移植」条目之前插入：

```markdown
- **CLAUDE.md 状态段纪律**：批次收口记录只进登记册（登记表状态列 + 维护日志），**不进 CLAUDE.md**；「当前状态」段仅在阶段或事实变化时更新（如 pytest 基线变、engine 新命令落成、阶段切换），**禁止追加批次段落**。
```

- [ ] **Step 4: 「关键指针」段微调一行**

将：

```markdown
- 实施计划：[`docs/superpowers/plans/`](docs/superpowers/plans/)（Phase II `2026-07-12-implementation-plan.md` + Phase III 各模块 plan + Phase IV 技术债批次 `2026-07-18-tech-debt-batch.md`）
```

改为：

```markdown
- 实施计划：[`docs/superpowers/plans/`](docs/superpowers/plans/)（Phase II 起各批次实施 plan，按日期文件名归档）
```

指针段其余行不动。

- [ ] **Step 5: 验收（spec §6 命令）**

Run: `wc -l CLAUDE.md`
Expected: 约 115–125 行（原 168）。

Run: `sed -n '/^## 当前状态/,/^## 仓库结构/p' CLAUDE.md | grep -c "BL-"`
Expected: 0（状态段零批次残留）。

Run: `sed -n '/^## 当前状态/,/^## 仓库结构/p' CLAUDE.md | wc -l`
Expected: ≤14（段含首尾空行，正文 ≤12）。

Run: `git diff --stat`
Expected: 仅 `CLAUDE.md` 一个文件变更。

- [ ] **Step 6: Commit**

```bash
git add CLAUDE.md
git commit -m "docs: CLAUDE.md「当前状态」去流水账——20 段批次历史删（登记册/plans/git 三重管理）+ 阶段定位/事实清单重写 + 状态段纪律进开发约定

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 2: memory 记录防复发纪律

**Files:**
- Create: `C:\Users\jy238\.claude\projects\E--AIProject-my-llm-wiki\memory\claude-md-status-no-batch-log.md`
- Modify: `C:\Users\jy238\.claude\projects\E--AIProject-my-llm-wiki\memory\MEMORY.md`（索引加一行）

**Interfaces:**
- Consumes: Task 1 落地的新「当前状态」段语义（纪律的所指对象）。
- Produces: 跨会话行为约束（后续任何批次收口会话都可被此 memory 纠偏）。

- [ ] **Step 1: 写 memory 文件**

```markdown
---
name: claude-md-status-no-batch-log
description: CLAUDE.md「当前状态」禁批次流水账——收口只写登记册，状态段仅阶段/事实变化时更新
metadata:
  type: feedback
---

CLAUDE.md「当前状态」段在 2026-08-15 前累积约 20 段批次流水账（占全文约四分之一），用户要求只记当前里程碑；历史已由登记册 §4 维护日志 + plans + git log 三重管理，CLAUDE.md 里的批次段是纯重复，当日重写为「阶段定位 + 事实清单」并在「开发约定」立了状态段纪律。

**Why:** CLAUDE.md 是每会话必载的项目宪法，批次流水账徒增 token 与噪音；批次历史的正式管理处是登记册（向前看的未完成事项真相源也是它）。

**How to apply:** 批次收口时记录只进登记册（登记表状态列 + §4 维护日志）；CLAUDE.md「当前状态」仅在阶段或事实变化时更新（pytest 基线变、engine 新命令落成、阶段切换），禁止追加批次段落。与 [[skill-vault-self-contained-no-docs-refs]] 同属文档职责边界类约束。
```

- [ ] **Step 2: 更新 MEMORY.md 索引**

在 `MEMORY.md` 索引列表末尾加一行：

```markdown
- [CLAUDE.md 状态段禁批次流水账](claude-md-status-no-batch-log.md) — 收口只写登记册；状态段仅阶段/事实变化时更新
```

- [ ] **Step 3: 验证**

Run: `ls "C:\Users\jy238\.claude\projects\E--AIProject-my-llm-wiki\memory\"`（或 Glob `claude-md-status-no-batch-log.md`）
Expected: 文件存在。
Run: `grep -c "claude-md-status-no-batch-log" "C:\Users\jy238\.claude\projects\E--AIProject-my-llm-wiki\memory\MEMORY.md"`
Expected: 1

（memory 目录在 git 仓库外，无 commit 步。）

---

## Self-Review 结果

- **Spec 覆盖**：spec §3① 删（Task 1 Step 1-2）/ §3② 新段（Step 2）/ §3③ 约定（Step 3）/ §3④ memory（Task 2）/ §4 指针微调（Step 4）/ §6 验收（Task 1 Step 5 + Task 2 Step 3）——全覆盖；§5 不做清单进 Global Constraints。
- **占位扫描**：无 TBD/「适当处理」类措辞；所有文本给全文。
- **一致性**：memory 文件名/索引行/[[链接]] 三处名称一致（`claude-md-status-no-batch-log`）；Task 1 commit 与 Task 2 无交叉依赖。
