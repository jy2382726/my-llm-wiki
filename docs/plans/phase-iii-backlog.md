# Phase III 待开发功能积压

> **状态**：积压（待凑齐批次后统一开发）。本文件**只记录规格，不实施**。
> **创建**：2026-07-13。
> **用法**：新增功能作为 F<n> 追加到本文件**末尾**；每条含完整可执行规格（背景 / 决策 / 改动 / 步骤 / 验收）。凑齐一批后，按 `superpowers:subagent-driven-development` 或 `executing-plans` 统一开发。
> **纪律**：实施时遵守项目铁律——契约变更「先 spec 后 SCHEMA/AGENTS」（[`../CLAUDE.md`](../../CLAUDE.md)）；wiki 卡改动走 staging→journal→commit（[`vault/AGENTS.md`](../../vault/AGENTS.md) §3）；TDD（[`implementation-plan.md`](2026-07-12-implementation-plan.md) T5 约定）。

---

## F1 · topic 卡「Dataview 表 + 正文嵌入」展现模板固化

### 背景

Phase II 首交付的 topic 枢纽页（[`vault/wiki/SCHEMA.md`](../../vault/wiki/SCHEMA.md) §6.4）双写为「静态成员列表（Agent）+ Dataview `list`（人类）」，但 Dataview `list` 只罗列链接、不显示正文，信息密度低。用户（2026-07-13 对话）要求固化成**高信息密度**展现：

- **A**：Dataview 升级为 `TABLE`（标题/status/confidence），人类一眼扫全貌；
- **B**：新增「核心成员卡正文嵌入」区（`![[slug]]` 整篇嵌入），人类直接读内容，不必逐卡点开。

并要求「编译 topic 时都这样操作」= 固化进 SCHEMA 模板 + AGENTS 协议。

### 已敲定决策（2026-07-13 对话）

1. **嵌入范围**：不固定全量。agent 编 topic 时按主题重要性**自选若干张**（非全量）。
2. **保留两区**：静态成员列表（`[[slug]]`，Agent 链接）与核心导读嵌入（`![[slug]]`，人类正文）**职能不同，并存**——不合并。
3. **章节顺序**：简介 → 静态成员列表 → Dataview 表 → 核心导读嵌入。（静态列表置顶：沿用原 §6.4 顺序 + Agent 顺序读文件时先拿到有效链接，Dataview 块对 Agent 是无意义代码块。）
4. **lint 三区结构检查**：**必做**（功能完整性的一部分，不延期），走 TDD。

### 技术前提（已验证 2026-07-13）

- `![[slug]]` 嵌入 → 被 `lint.py:_WIKILINK_RE`（`r"\[\[([^\]]+?)\]\]"`，不排除 `!` 前缀）计为**有效双链**：不制造 lint 问题，反给被嵌卡贡献入链。
- Dataview 围栏块内链接 → 被 `lint.py:_FENCED_RE`（`r"```.*?```"`）排除，**不计入**静态入链（符合 SCHEMA §10.2）。
- `compile.py:build_link_index` 只建 slug/alias 集合，链接图在 `lint.py`；topic 内容是 **agent 手工编**的（compile.py 不生成，`regen_topics` 是 Phase II 配套延期项）→ **本功能不改 compile.py**。

### 改动总览

| 文件 | 改动 | 性质 |
|------|------|------|
| `docs/superpowers/specs/2026-07-12-llm-wiki-design.md` §5.5 | 表格下方补一句「topic 三区结构」定性（v1.3→v1.4 增订） | 上位契约（先改） |
| `vault/wiki/SCHEMA.md` §6.4 | 重写 topic 模板示例：两区 → 三区 | 卡片契约·主战场 |
| `vault/AGENTS.md` | 新增 §2.5 topic 编制约定 + 导读选卡启发式 | 编译协议 |
| `vault/wiki/topics/domain-ai-rag.md` | 按新模板更新（走 staging→journal→commit） | 跟进现有卡 |
| `vault/.scripts/lint.py` | 新增 `topic_structure` 规则（第 12 条） | 结构 lint·必做 |
| `vault/.scripts/test_lint.py` | 新增 `topic_structure` 缺陷样本测试（TDD RED 先行） | 测试·必做 |
| `vault/.scripts/compile.py` | **不改** | — |

> **状态注（2026-07-13）**：spec §5.5 的 v1.4 增订（topic 三区定性）已**前置落盘**（design spec 文档对齐时完成，见 [`docs/LEARNINGS.md`](../../LEARNINGS.md)）；下述实施顺序 step 1（改 spec）跳过，**F1 实施从 SCHEMA §6.4（step 2）起**。

### 详细改动

#### 1. spec §5.5（上位定性）

在 tags 三层物理实现表格（③ = topics/<slug>.md 枢纽页）**下方**补一句：

> **topic 枢纽页结构（v1.3 → v1.4 增订）**：topic 卡含三区——①静态成员列表（Agent 可读链接，编译期双写，**全量**）②Dataview 动态表（人类扫全貌，`TABLE title, status, confidence`，`WHERE` 排除自身）③核心成员卡正文嵌入导读（`![[slug]]` 整篇嵌入，人类精读；agent 编制时按主题重要性**自选若干张、非全量**）。具体模板见 SCHEMA §6.4；结构完整性由 lint `topic_structure` 规则保障。

> 理由：展现层细化，不改变 topic 的定位（tag 物化枢纽），不重开 §5.5 设计决策。

#### 2. SCHEMA §6.4（卡片契约·主战场）

**现状**（line 245-274）：两区（静态成员列表 `[[slug]]` + ` ```dataview list from #tag` ` ）。

**目标模板**（三区）：

````markdown
---
id: domain-ai-rag
type: topic
title: 主题：domain/ai/rag
aliases: [topic:rag]
tags: [domain/ai/rag]
tag-of: domain/ai/rag
status: stable
confidence: high
created: 2026-07-13
updated: 2026-07-13
hash: ""
---

# 主题：domain/ai/rag

（一句话简介：本页是 `domain/ai/rag` tag 的枢纽页，聚合……）

## 成员卡（静态列表 · Agent 可读，编译期双写 · 全量）

- [[retrieval-augmented-generation]] — concept：RAG 定义与标准管线
- [[lewis-rag-2020]] — source：RAG 奠基论文
- ……（全量成员，每条 `[[slug]] — <一句话定位>`）

## 成员卡（Dataview 表 · 人类扫全貌，实时刷新）

```dataview
TABLE title, status, confidence
FROM #domain/ai/rag
WHERE file.name != "domain-ai-rag"
SORT file.name ASC
```

## 核心导读（正文嵌入 · 人类精读，agent 自选若干）

![[retrieval-augmented-generation]]
![[lewis-rag-2020]]

（按主题重要性自选 2–4 张，非全量；嵌入只服务人类视图，Agent 检索读到 `![[slug]]` 字符串不展开）
````

#### 3. AGENTS.md §2.5（编译协议·约束 agent）

在 §2（选卡启发式）后新增（精炼，控篇幅避 R2 <200 行）：

> **§2.5 topic 卡编制约定（SCHEMA §6.4）**
>
> topic 卡是手工/派生卡（无 raw，`origin=manual`），不走 §1 raw→compile，但 agent 编制时须按 SCHEMA §6.4 **三区结构**：
>
> 1. **静态成员列表**：全量列出 `tag-of` 命中的卡（按 tag 反查），每条 `[[slug]] — <一句话定位>`。
> 2. **Dataview 表**：`TABLE title, status, confidence FROM #<tag-of> WHERE file.name != "<本卡 slug>"`。
> 3. **核心导读嵌入**：按主题重要性**自选若干张**（非全量），`![[slug]]` 整篇嵌入。
>
> **导读选卡启发式**：① 该主题的 concept 定义卡（必选）；② 奠基/关键 source；③ 直接相关的 comparison / decision；数量 **2–4 张**，避免页面过长。嵌入只服务人类视图——Agent 检索读到 `![[slug]]` 字符串**不展开**，不影响检索链 token。
>
> 结构完整性（缺区）由 `lint.py:topic_structure` 兜底（§6）。

#### 4. domain-ai-rag.md（跟进现有卡 · 走 commit）

按新模板更新：
- Dataview：`list` → `TABLE title, status, confidence` + `WHERE file.name != "domain-ai-rag"` + `SORT`；
- 新增「核心导读」区，自选嵌入 2 张：`![[retrieval-augmented-generation]]`（concept 定义卡·必选）+ `![[lewis-rag-2020]]`（奠基 source）；
- 静态成员列表保留全量 7 张。

**走 staging→journal→commit**（它是已 commit 卡，手改会让 manifest hash 不同步、lint 报错，AGENTS §3）。

#### 5. lint.py `topic_structure` 规则 + test_lint.py（TDD · 必做）

**规则设计**：

| 项 | 内容 |
|----|------|
| rule 名 | `topic_structure` |
| 检查对象 | `type: topic` 的卡 |
| 检查项（须全满足） | ① 含 ≥1 个 Dataview 围栏块（` ```dataview `）<br>② 含 ≥1 个 `![[ ]]` 嵌入（核心导读）<br>③ 含静态成员列表（≥1 个**非围栏区**的 `[[ ]]`） |
| 缺任一 | 报 `topic_structure` finding（warning） |
| 豁免 | 无（所有 topic 卡都应有三区） |
| rule 总数 | 11 → 12（M7 lint 样本清单追加此项） |

**TDD 步骤**：

1. **RED**（test_lint.py 先行）：构造 4 个 fixture——
   - topic 缺 Dataview 块 → 断言报 `topic_structure`；
   - topic 缺 `![[ ]]` 嵌入 → 断言报 `topic_structure`；
   - topic 缺静态成员 `[[ ]]` → 断言报 `topic_structure`；
   - 合规 topic（三区齐全）→ 断言**不报** `topic_structure`。
2. **GREEN**（lint.py）：加 `_check_topic_structure(card)` + rule 枚举 + `run_lint` 注册；复用 `_FENCED_RE` 区分围栏内外。
3. **验证**：`pytest` 全绿 + 真实 `domain-ai-rag.md`（F1-4 更新后）通过该规则。

### 实施顺序

```
1. spec §5.5 补定性             → 验证：表格下多一句，不冲突原决策
2. SCHEMA §6.4 重写模板         → 验证：三区 + grep 确认无残留旧两区引用
3. AGENTS.md 加 §2.5            → 验证：行数 <200（R2）；风格同 §2
4. test_lint.py 加 topic_structure 测试（RED）→ 验证：测试先失败
5. lint.py 实现 topic_structure（GREEN）      → 验证：测试转通过
6. domain-ai-rag.md 跟进（staging→journal→commit）→ 验证：lint 0 新缺陷
7. 全量回归：pytest 全绿 + lint 全库 + 47→? 测试计数更新
```

每步独立 commit（语义清晰）：`docs(spec)` / `docs(schema)` / `docs(agents)` / `test(lint)` / `feat(lint)` / `feat(vault)`。

### 验收标准

- [ ] Obsidian 阅读视图打开 `domain-ai-rag.md`：Dataview 渲染成 TABLE（7 行，排除自身）；核心导读区渲染出嵌入的 2 张卡正文。
- [ ] `lint.py:topic_structure` 对 3 个缺陷样本各报 1 项、对合规 topic 不报。
- [ ] `pytest` 全绿（原 47 + topic_structure 新增用例）。
- [ ] `lint` 全库：仅原有 `confidence_collapse` 统计警告，**0 新缺陷**；`domain-ai-rag` 通过 `topic_structure`。
- [ ] AGENTS.md 行数 <200（R2）；SCHEMA §6.4 无残留旧两区模板。
- [ ] M7 lint 样本清单 / Gate 描述追加 `topic_structure`。

### 风险与注意

- **契约纪律**：先 spec 后 SCHEMA/AGENTS（项目铁律）。
- **domain-ai-rag 改动走 commit**（AGENTS §3，不手改 wiki 卡）。
- **嵌入对 lint 无害**（已验证：计入双链、给被嵌卡加入链、不制造孤儿/断链）。
- **compile.py 不动**——方案落在「协议 + 模板 + lint」层，与「topic 是脚本生成」的猜测相反。
- **AGENTS.md 篇幅**：§2.5 须精炼，守住 <200 行（R2）。

### 与未来 `regen_topics` 的关系

本方案基于 **agent 手工编 topic**。将来若实施 `regen_topics` / `--refresh-topics`（Phase II 配套延期项，compile.py 自动生成 topic 成员列表），自动生成逻辑须遵循同样的**三区结构**；其中 ①静态成员列表 ②Dataview 表可机械生成，但 ③核心导读嵌入的「选卡」需 agent 语义判断，**难全自动**——届时自动化只生成前两区，嵌入区仍由 agent 在 compile session 内补。
