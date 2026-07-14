# Phase III 待开发功能积压

> **状态**：积压（待凑齐批次后统一开发）。本文件**只记录规格，不实施**。
> **创建**：2026-07-13。
> **用法**：新增功能作为 F<n> 追加到本文件**末尾**；每条含完整可执行规格（背景 / 决策 / 改动 / 步骤 / 验收）。凑齐一批后，按 `superpowers:subagent-driven-development` 或 `executing-plans` 统一开发。
> **纪律**：实施时遵守项目铁律——契约变更「先 spec 后 SCHEMA/AGENTS」（[`../CLAUDE.md`](../../../CLAUDE.md)）；wiki 卡改动走 staging→journal→commit（[`vault/AGENTS.md`](../../../vault/AGENTS.md) §3）；TDD（[`implementation-plan.md`](../plans/2026-07-12-implementation-plan.md) T5 约定）。

---

## 模块编排总览（2026-07-13）

Phase III 待开发功能按**内在关联**整合为 5 模块（M1–M5），按依赖排序实施；每模块独立 writing-plans + 验收。

### 排除项
- **LLM 响应缓存**（C7）：**剔除**——Path A 下 compile.py 不调 LLM，缓存场景被 `--plan` sha256+adapter skip 完全覆盖，无价值。
- **4 adapter 充实**：转 **Phase IV · adapter 专项**（单独 Phase 好好设计），不在 Phase III。

### 依赖关系
```
F2(summary) → F1(topic 三区) → F4(topic 自动重生)
[F1,F2,F3 新增 lint 规则] → F8(--fix)
F5 / F3,F6,F7 / F9：功能独立（M3/M4 都碰 manifest 代码——F3 加 archived 字段、F5 改 commit_session，并行须注意 merge）
```

### 模块 · 顺序 · 工作量

| 模块 | F 项 | ~commit | 依赖 | 风险 |
|------|------|:---:|------|------|
| **M1 内容展现** | F2 → F1 | 13 | 无（奠基） | 低 |
| **M2 topic 自动化** | F4 | 6 | M1 | 低 |
| **M3 commit/格式层** | F5 + F9 | 10 | 无（独立） | 低（实现已规定规则） |
| **M4 库管理命令** | F3 → F6 → F7 | 16 | 无（独立） | **F7 高**（回滚点） |
| **M5 lint 自动修** | F8 | 6 | M1/M3/M4 lint 全稳定 | **前置评估** |

**关键路径**：`M1（奠基）→ M2 ∥ M3 ∥ M4（并行）→ M5（收尾）`。总 ~51 commit。

### F 项映射

| F | 功能 | 模块 | 来源 | 状态 |
|---|------|:---:|------|------|
| F1 | topic 三区 | M1 | 新功能 | **已实施**（M1·T8–T11，2026-07-14） |
| F2 | INDEX summary | M1 | 新功能 | **已实施**（M1·T1–T7，**F2 先**，2026-07-14） |
| F3 | 删 raw→归档 | M4 | 新功能 | **已实施**（M4·T2–T11，2026-07-14） |
| F4 | topic 自动重生（refresh + regen 归并） | M2 | Phase II 延期 | **已实施**（M2·T1–T8，2026-07-14） |
| F5 | commit 路径增强（重算校验 + updated bump + log 轮转） | M3 | Phase II 延期 | **已实施**（M3·T3–T6，2026-07-14） |
| F6 | `--rename` slug 改名 | M4 | Phase II 延期 | **已实施**（M4·T9，2026-07-14） |
| F7 | `--recover` 崩溃恢复 | M4 | Phase II 延期 | **已实施**（M4·T10，2026-07-14 · 方案三 journal 反演） |
| F8 | `--fix` lint 自动修 | M5 | Phase II 延期 | **剔除**（step 0 评估 2026-07-14：可机械修的 3 rule—manifest_missing/topic_structure/raw_lost—已有独立命令 sync/refresh-topics/archive，--fix 增量价值小；lint「报告为主」是既定设计） |
| F9 | YAML frontmatter 风格统一 | M3 | Phase II 延期 | **已实施**（M3·T7–T8，2026-07-14） |

> **说明**：F1/F2/F3 经 brainstorm，规格完整（见下）。F4–F9 为骨架（模块归属 + 整合点 + 核心改动 + 风险已定），**详细规格待各模块 writing-plans 时细化**。F8 动手前必做「--fix 可修范围评估」小步（评估哪些 lint rule 可机械自动修，可能缩水甚至剔除，类 C3）。

---

## F1 · topic 卡「Dataview 表 + 正文嵌入」展现模板固化

### 背景

Phase II 首交付的 topic 枢纽页（[`vault/wiki/SCHEMA.md`](../../../vault/wiki/SCHEMA.md) §6.4）双写为「静态成员列表（Agent）+ Dataview `list`（人类）」，但 Dataview `list` 只罗列链接、不显示正文，信息密度低。用户（2026-07-13 对话）要求固化成**高信息密度**展现：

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
| rule 总数 | 11 → 13（**F2 `summary`=12 先落地**，本规则顺延为 13；M7 lint 样本清单追加） |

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
1. ✅ spec §5.5 补定性（**已完成**，v1.4 增订 2026-07-13）→ 跳过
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
- **compile.py 不动**（F1 本身）——方案落在「协议 + 模板 + lint」层，与「topic 是脚本生成」的猜测相反。**注**：F4（topic 自动重生）将在 compile.py 加 topic 重生逻辑，依赖 F1 三区结构先落地。
- **AGENTS.md 篇幅**：§2.5 须精炼，守住 <200 行（R2）。

### 与未来 `regen_topics` 的关系

本方案基于 **agent 手工编 topic**。将来若实施 `regen_topics` / `--refresh-topics`（Phase II 配套延期项，compile.py 自动生成 topic 成员列表），自动生成逻辑须遵循同样的**三区结构**；其中 ①静态成员列表 ②Dataview 表可机械生成，但 ③核心导读嵌入的「选卡」需 agent 语义判断，**难全自动**——届时自动化只生成前两区，嵌入区仍由 agent 在 compile session 内补。

---

## F2 · INDEX.md 加 `summary` 摘要列（方案 A 全量 · 必填）

### 背景

用户（2026-07-13 对话）认为 INDEX.md 信息密度低——每条仅 `slug — title (status)`，Agent 检索时无法从 INDEX 粗筛、须逐卡点开判断相关性。要求给 INDEX 加摘要性描述，服务 **Agent 检索为主**、要**完整功能**（summary 必填、全卡覆盖）。

INDEX 现有硬约束须保持：①机械生成（`regen_index` 读 frontmatter，零 LLM）；②纯文本不用 `[[]]`（避孤儿规则 §10.2）；③Tier 1 门槛 <300 行。

### 已敲定决策（2026-07-13 对话）

1. **方案 A 全量**：frontmatter 加 `summary`（**必填**），`regen_index` 机械读取进 INDEX。不走 LLM、不破坏机械性。
2. **内联一行**：`- slug — title (status) — summary`。行数不增、Tier 1 安全、Agent 一行解析。
3. **summary 纯文本禁双链**：含 `[[]]` 会进 INDEX 破坏孤儿规则（§10.2）。
4. **lint 1 条 `summary` 规则**：查 `missing` + `has_wikilink`，TDD。
5. **summary 作唯一源**：F1 topic 静态成员列表的「一句话定位」从成员卡 `summary` 派生（agent 编 topic 时引用，不重写）。

### 技术前提

- `regen_index` 现每条 `f"- {slug} — {title} ({status})"`（`compile.py:541`），加 `summary` 即拼接 `fm.get("summary")`。
- `parse_card` 已解析 frontmatter，`summary` 字段无额外解析成本（R1 极简 YAML 已覆盖）。
- summary 含双链 → `lint.py:_WIKILINK_RE` 可检出；且双链进纯文本 INDEX 会让被嵌卡 +1 入链、孤儿规则失真 → 必须拦。

### 改动总览

| 文件 | 改动 | 性质 |
|------|------|------|
| `docs/superpowers/specs/2026-07-12-llm-wiki-design.md` | frontmatter 加 `summary` 定性 + INDEX 含摘要一句（v1.4→v1.5） | 上位契约（先改） |
| `vault/wiki/SCHEMA.md` | frontmatter schema 加 `summary`（必填）+ **§5 通用字段表 + §6.1–§6.8 八个 type 模板示例各补 `summary` 行** + §11 条目格式 + 附录 C1-a | 卡片契约·主战场 |
| `vault/AGENTS.md` | 编卡约定加「写 summary（一句话/纯文本/≤60 字/唯一源）」 | 编译协议 |
| `vault/.scripts/compile.py` | `regen_index` 每条拼接 summary | 机械重组 |
| `vault/.scripts/lint.py` | 新增 `summary` 规则（missing + has_wikilink） | 结构 lint·必做 |
| `vault/.scripts/test_lint.py` | `summary` 规则 fixture（TDD RED） | 测试·必做 |
| 8 张卡 frontmatter | retro-fit 补 `summary`（staging→journal→commit） | 跟进现有卡 |
| `vault/wiki/INDEX.md` | `commit_session` regen 自动重生 | 自动 |

### 详细改动

#### 1. spec（上位定性，v1.5）
frontmatter 字段定义处加 `summary`（必填、一句话、纯文本、≤60 字符【中英文均按字符计】、不含双链；lint 不查长度阈值，靠约定）；INDEX 相关段落补「每条含 summary，Agent 检索入口自包含」。（§ 编号实施时定。）

#### 2. SCHEMA（卡片契约·主战场）
- **frontmatter schema**：加 `summary: <str, 必填>`，注明纯文本 / 无双链 / ≤60 字。
- **§11 INDEX 格式**：条目 `- slug — title (status) — summary`，示例更新。
- **附录 C1-a**：条目定义 `slug+title+status+summary`。

#### 3. AGENTS（编译协议）
编卡约定加（精炼，守 <200 行 R2）：

> 每张卡 frontmatter 写 `summary`：一句话（≤60 字中文）、纯文本**不含 `[[ ]]`**、概括本卡核心。`summary` 是语义摘要唯一源——topic 枢纽页成员定位句从它派生，不另写。

#### 4. compile.py:regen_index
```python
summary = fm.get("summary") or ""
line = f"- {slug} — {title} ({status})"
if summary:
    line += f" — {summary}"
out.append(line)
```
（必填后 summary 恒在；`if` 仅过渡期/防御。）

#### 5. lint.py `summary` 规则 + test_lint.py（TDD · 必做）

| 项 | 内容 |
|----|------|
| rule 名 | `summary` |
| 检查对象 | 所有卡（type 含 topic） |
| 检查项 | `summary` 含 `[[ ]]` → has_wikilink |
| 分工 | `summary` 进 `_REQUIRED_FIELDS`，**缺 `summary` 由 `missing_frontmatter` 统一查**（避免双报）；本规则**只查 has_wikilink** |
| finding | 报 `summary`（warning） |
| rule 总数 | 现 11 → **本规则 `summary`=12**（F1 `topic_structure` 顺延为 13） |

TDD：① RED 3 fixture（缺 summary / summary 含双链 / 合规不报）；② GREEN `_check_summary(card)` + rule 枚举 + `run_lint` 注册；③ 验证 pytest 全绿 + 8 卡（retro-fit 后）通过。

#### 6. 8 卡 retro-fit（staging→journal→commit）
8 张卡 frontmatter 各补一句 `summary`（走 AGENTS §3 commit 流程，不手改 wiki 卡）。示例：
- `retrieval-augmented-generation`（concept）：`把检索与生成耦合，先用检索器取相关片段再喂给生成器`
- `lewis-rag-2020`（source）：`RAG 奠基论文，提出检索+生成的联合训练框架`
- ……（余 6 卡各一句，retro-fit 时定；原则：概括本卡核心、≤60 字、纯文本）

### 实施顺序
```
1. spec 加 summary 定性（v1.5）        → 验证：frontmatter 字段 + INDEX 一句
2. SCHEMA（frontmatter + §11 + C1-a）  → 验证：必填 + 新格式 + 无残留旧格式
3. AGENTS 加编卡约定                    → 验证：<200 行（R2）
4. test_lint.py 加 summary 测试（RED）  → 验证：测试先失败
5. lint.py 实现 summary（GREEN）        → 验证：测试转通过
6. compile.py:regen_index 拼 summary    → 验证：INDEX 含 summary 列
7. 8 卡 retro-fit（staging→commit）     → 验证：lint 0 新缺陷
8. 全量回归：pytest + lint 全库 + INDEX 重生
```
每步独立 commit：`docs(spec)` / `docs(schema)` / `docs(agents)` / `test(lint)` / `feat(lint)` / `feat(compile)` / `feat(vault)`。

### 验收标准
- [ ] `INDEX.md` 每条含 summary（内联），Obsidian 阅读视图可读。
- [ ] `lint.py:summary` 对 2 个缺陷样本各报 1 项、对合规卡不报。
- [ ] `pytest` 全绿（原计数 + summary 新增用例）。
- [ ] `lint` 全库：0 新缺陷；8 卡全过 `summary`。
- [ ] AGENTS.md 行数 <200（R2）；SCHEMA §11 无残留旧 INDEX 格式。
- [ ] Tier 1：INDEX <300 行（8 卡 + summary 后宽裕）。
- [ ] M7 lint 样本清单 / Gate 描述追加 `summary`。

### 风险与注意
- **契约纪律**：先 spec 后 SCHEMA/AGENTS（项目铁律）。
- **8 卡 retro-fit 走 commit**（AGENTS §3，不手改 wiki 卡）。
- **summary 禁双链**：含双链进 INDEX 破坏孤儿规则（§10.2），lint 强制。
- **陈旧**：summary 是手写语义，lint 不查准确性（零依赖红线，判准确性要 LLM），靠 agent 维护纪律（改卡顺带改 summary，与 title 同级）。
- **AGENTS 篇幅**：守 <200 行（R2）。

### 与 F1 的关系 / 实施先后
`summary` 是 F1 topic「一句话定位」的**唯一源**，两者耦合。

**已定：F2 先（2026-07-13 对话确认）**——`summary` 是更基础的 frontmatter 契约，F2 先落地后 F1 topic 定位句直接派生 `summary`、免返工；lint rule 序 `summary`=12、`topic_structure`=13（F1 实施时其 rule 编号顺延）。

---

## F3 · 删 raw → 单源卡归档（软删除 / 半自动）

### 背景

Phase II 只做正向（raw → 卡），**无反向清理**。删一份 raw 后，相关卡成「幽灵卡」：文件原样保留、manifest `raw_hashes` 悬空指向已删 raw、`--plan` 静默跳过（`rglob` 扫不到删掉的 raw）、lint 不报（无「raw 失联」规则）→ 无人察觉。用户（2026-07-13 对话）要求补反向操作。

`--recover`（Phase II 延期项）语义是「崩溃残留清理」（staging/journal、回滚 manifest），**与删 raw 清理不同**，不复用。

### 已敲定决策（2026-07-13 对话）

1. **归档（软删除）**：raw 失联的单源卡移 `vault/archive/<type>/<slug>.md`，manifest 标 `archived`，可 `--restore` 恢复。**不删文件、不删 manifest 条目**。
2. **半自动**：lint 加 `raw_lost` 规则**检测**（报告）；`compile.py --archive` **显式执行**（归档）。检测/执行分离，符合 lint「报告不修」+ compile「执行操作」分工。
3. **`--archive` 批量 + dry-run**：默认列「将归档卡 + 每卡断链后果」，`--archive --apply` 才执行（原子）。
4. **多源卡规则**：`raw_hashes` **所有源**都失联才归档；部分失联只警告；manual 卡（`raw_hashes={}`）不涉及。
5. **归档卡移出活跃集**：不参与 orphan 判定、入链不计；引用归档卡的活跃卡报 `references_archived`。
6. **`--restore <slug>`**：archive → wiki + 清 archived + regen INDEX；raw 仍缺则保留 `raw_hashes`（lint 重报 `raw_lost` 提醒，不静默降级 manual）。
7. **归档时卡 frontmatter 不改**（只移目录），便于 restore 零修改还原。

### 技术前提

- `plan_compile` 已建 `raw_to_slugs` 反向索引（compile.py:419-426），但只用于正向比对。`raw_lost` 检测另走：扫每张卡 `raw_hashes` 键，查 `raw/<key>` 是否存在。
- `archive/` 与 `wiki/` 平级 → `regen_index` 只扫 `wiki/`，**INDEX 自动排除归档卡**，零额外适配。
- manifest 已有 `raw_hashes`，加 `archived`/`archived_at` 字段即可。
- `--archive --apply` 须原子（移文件 + manifest 标 + regen INDEX 一致），参考 `commit_session` 的原子写。

### 改动总览

| 文件 | 改动 | 性质 |
|------|------|------|
| `docs/superpowers/specs/2026-07-12-llm-wiki-design.md` | 归档机制定性（反向操作 / 生命周期），v1.5+ | 上位契约（先改） |
| `vault/wiki/SCHEMA.md` | `archive/` 目录约定 + manifest `archived`/`archived_at` 字段 + 活跃集定义 | 卡片契约·主战场 |
| `vault/AGENTS.md` | 删 raw 流程 + 归档/恢复操作约定 | 编译协议 |
| `vault/.scripts/compile.py` | `--archive [--apply]` + `--restore <slug>` + manifest archived + main 路由 | 新命令·主战场 |
| `vault/.scripts/lint.py` | `raw_lost` + `references_archived` 规则 + **`broken_link` 规则修改**（加 manifest 前置查询：target=archived slug → 报 `references_archived` 而非 `broken_link`）+ 活跃集排除归档卡 | 结构 lint·必做 |
| `vault/.scripts/test_compile.py` | `--archive`/`--restore` 测试（TDD RED） | 测试·必做 |
| `vault/.scripts/test_lint.py` | `raw_lost`/`references_archived` 测试（TDD RED） | 测试·必做 |

### 详细改动

#### 1. spec（上位定性，v1.5+）
归档机制定性：raw 失联的单源卡可归档（软删除），manifest 标 `archived`、可恢复；归档卡移出活跃集（INDEX/lint 排除）。归到「生命周期 / 反向操作」相关 §（编号实施时定）。

#### 2. SCHEMA（卡片契约·主战场）
- **`archive/` 目录**：`vault/archive/<type>/<slug>.md`，与 `wiki/` 平级；归档卡原样（frontmatter 不改）。
- **manifest 字段**：加 `archived: bool`（默认 false）+ `archived_at: <date>`（归档时写、restore 时清）。
- **活跃集定义**：`wiki/` 内 + manifest `archived != true` 的卡。INDEX 重组 / lint 链接图以此界定。

#### 3. AGENTS（编译协议）
删 raw 流程 + 归档/恢复（精炼，守 <200 行 R2）：

> 删 raw 后，相关单源卡（`raw_hashes` 所有源失联）由 lint `raw_lost` 报告；人工确认后 `compile.py --archive`（默认 dry-run，`--apply` 执行）归档至 `archive/<type>/`。归档卡移出活跃集（INDEX/lint 排除），`--restore <slug>` 可恢复。多源卡（部分源失联）只警告、不归档。

#### 4. compile.py（新命令·主战场）
- **`--archive [--apply]`**：扫 `raw_lost` 单源卡；dry-run 打印「将归档 N 卡 + 每卡断链」；`--apply` 移文件（`wiki/<type>/` → `archive/<type>/`）+ manifest 标 `archived`/`archived_at` + regen INDEX + 记 log。原子（全做或全不做）。
- **`--restore <slug>`**：`archive/<type>/` → `wiki/<type>/` + 清 `archived` + regen INDEX + 记 log。raw 仍缺则保留 `raw_hashes`（lint 重报提醒）。
- **main 路由**：注册 `--archive`/`--restore`；`--recover` 友好提示保留（语义不同）。

#### 5. lint.py（TDD · 必做）

| 项 | 内容 |
|----|------|
| `raw_lost` | 扫卡 `raw_hashes` 键，`raw/<key>` 不存在 → finding。全源失联 = 可归档候选；部分失联 = 警告 |
| `references_archived` | 活跃卡 `[[slug]]` 指向归档卡（manifest `archived=true`）→ warning |
| 活跃集 | lint 链接图排除归档卡：orphan 判定 / 入链不计归档卡；**`broken_link` 须先查 manifest，target 是 `archived=true` 的 slug → 报 `references_archived` 而非 `broken_link`**（归档卡移出 `wiki/` 后其 slug 不在 `slugs` 集合，否则活跃卡 `[[archived-slug]]` 会被误报断链） |
| rule 总数 | 现 11 → F2 `summary`=12 → F1 `topic_structure`=13 → 本规则 +2（`raw_lost`=14, `references_archived`=15） |

#### 6. 测试（TDD）
- `test_lint.py`：`raw_lost`（全失联 / 部分失联 / 合规）+ `references_archived` + 归档卡不触发 orphan + **活跃卡引用归档卡 → 只报 `references_archived`、不报 `broken_link`**。
- `test_compile.py`：`--archive` dry-run 输出 / `--apply` 归档（文件移 + manifest 标 + INDEX 排除）/ `--restore` 反向 / 原子性。

### 实施顺序
```
1. spec 归档定性（v1.5+）              → 验证：反向操作定性
2. SCHEMA（archive/ + manifest 字段 + 活跃集）→ 验证：目录约定 + 字段
3. AGENTS 删 raw/归档/恢复流程          → 验证：<200 行（R2）
4. test_lint.py raw_lost/references_archived（RED）→ 验证：先失败
5. lint.py 实现（GREEN）                → 验证：转通过 + 活跃集排除归档卡
6. test_compile.py --archive/--restore（RED）→ 验证：先失败
7. compile.py 实现 --archive/--restore（GREEN）→ 验证：dry-run + 原子 + INDEX 排除
8. 全量回归：pytest + lint 全库
```
每步独立 commit：`docs(spec)` / `docs(schema)` / `docs(agents)` / `test(lint)` / `feat(lint)` / `test(compile)` / `feat(compile)`。

### 验收标准
- [ ] 删一份 raw → lint 报 `raw_lost`（相关单源卡）。
- [ ] `--archive` dry-run 列「将归档卡 + 断链」；`--apply` 移文件 + manifest 标 `archived` + INDEX 排除。
- [ ] `--restore <slug>` 移回 wiki + 清 `archived` + INDEX 重新包含。
- [ ] 多源卡删一源：只警告、不归档。
- [ ] 归档卡被引用：lint 报 `references_archived`。
- [ ] pytest 全绿；lint 全库归档卡不触发 orphan/missing/dangling。
- [ ] AGENTS.md 行数 <200（R2）。

### 风险与注意
- **契约纪律**：先 spec 后 SCHEMA/AGENTS（项目铁律）。
- **原子性**：`--archive --apply` 须原子（移文件 + manifest + INDEX 一致），参考 `commit_session`；多文件移动无法单次 rename 原子化，**须先备份待移文件、任一步失败回滚还原**（具体策略 plan 时定）。
- **`--recover` 不复用**：语义不同（崩溃残留 vs 删 raw 清理），各自独立。
- **restore raw 缺失**：保留 `raw_hashes` + lint 重报（提醒），不静默降级 manual。
- **归档 ≠ 删 manifest 条目**：保留条目（`archived` 标）便于 restore + 审计。
- **AGENTS 篇幅**：守 <200 行（R2）。

### 与 F1/F2 的关系 / 实施先后
F3 独立于 F1/F2（不依赖 `summary` / topic 三区）。已定 F2 先于 F1；F3 是**运维向**功能（库管理），优先级低于内容展现（F1/F2），建议 **F1/F2 先、F3 随后**。lint rule 序：`summary`=12、`topic_structure`=13、`raw_lost`=14、`references_archived`=15（实施时按实际先后定）。

---

## F4 · topic 自动重生（M2 · refresh + regen 归并）

### 整合理由
Phase II 延期项 `lint.py --refresh-topics`（tag 漂移手动刷）与 `regen_topics`（compile 期自动生）本质同一机制——topic 前两区的机械重生。**归并为一个功能、两入口**，免重复实现。

### 核心决策
- **两入口**：① compile 期（`--commit` 后）自动生 topic 的 ①静态成员列表②Dataview（regen）；② `lint.py --refresh-topics` 手动触发（compile 间手动改 tag 时刷前两区）。
- **不动③核心导读嵌入**（agent 手编，机械重生不碰）。
- 依赖 **F1 三区结构**（M1 先）。

### 改动范围
compile.py（topic 重生逻辑，compile 期入口）+ lint.py（`--refresh-topics` 手动入口）+ AGENTS（topic 重生约定）+ 测试。

### 风险
- 低（机械生前两区，嵌入区保留）。
- 触发：有 ≥1 topic 卡需 Agent 可读静态列表。

---

## F5 · commit 路径增强（M3 · 重算校验 + updated bump + log 轮转）

### 整合理由
三者都在 `commit_session` 路径加判断/轮转，**复用 content_hash 计算 + 卡 diff**，同批设计实现。且**重算校验 / updated bump 的设计规则已在 AGENTS/SCHEMA 规定**（设计在、实现缺），纯实现。

### 核心决策
- **重算校验**：实现 AGENTS §1④ + 附录 C2 v1.3 已规定的提交校验（逐条重算 content_hash == journal、不一致标 suspect 跳过提交）。现状 `CommitResult.suspect` 恒 `[]`（compile.py:571）。
- **updated bump**：实现 SCHEMA §14 已规定规则（正文/frontmatter 实质变更才 bump；`## 相关` 追加 / lint 自动修不 bump）。
- **log 轮转**：`commit_session` 时 log.md >1000 行 → 归档 `log-YYYY-MM.md`（SCHEMA §12）。

### 改动范围
compile.py:commit_session（重算校验 + updated bump 判断 + log 轮转）+ 测试。

### 实质变更 diff 候选算法（updated bump 用）
按 `## ` 分节 hash 对比：① frontmatter 逐字段比（排除 `hash`/`updated` 本身）；② 正文按 `## ` 顶级节分段 hash——**`## 相关` 节变化不触发 bump**（SCHEMA §14），其他节（正文/frontmatter 实质字段）变化才 bump；③ lint 自动修（F8）产生的变更同理不 bump。单字符级阈值（如纯空白/标点微调）plan 时定。

### 风险
- 低（实现已规定规则）。「实质变更」diff（区分实质区 vs `## 相关`/lint 修）是唯一难点，候选算法见上。

---

## F6 · `--rename` slug 改名（M4）

### 核心决策（spec §5.4 已规定）
`compile.py --rename <old> <new>`：迁移 manifest 条目 + 全库替换 `[[old-slug]]`→`[[new-slug]]` + 旧 slug 入新卡 `aliases` 兜底。

### 改动范围
compile.py（`--rename` 命令 + 全库双链替换 + manifest 迁移 + aliases）+ AGENTS（改名流程）+ 测试。走 staging→journal→commit（改 wiki 卡）。

### 风险
- 中（全库双链替换须不遗漏；alias 冲突）。
- 触发：首次需给卡改名。

---

## F7 · `--recover` 崩溃恢复（M4 · **高风险**）

### 核心决策（附录 C2 已规定语义）
`compile.py --recover`：检测 staging 残留 / 非空 session journal，清理未提交卡，**回滚 manifest 到上一致态**。

### 改动范围
compile.py（`--recover` 命令 + 回滚逻辑）+ AGENTS + 测试。

### 风险（模块最高）
- **writing-plans step 0 · 回滚点机制设计**：「回滚 manifest 到上一致态」——上一致态怎么定（manifest 快照？git ref？session journal 反演？三选一 + 一致性证明）。**必须先出回滚点设计、通过后再排实现步骤**，否则没法实现。
  - **三方案 trade-off**：

    | 方案 | 优势 | 劣势 |
    |------|------|------|
    | manifest 快照 | 简单直接 | 快照本身可能损坏；额外存储 |
    | git ref | 利用现有 VCS | 依赖 git（非 agent 环境不可用）；与 Path A 零依赖精神冲突 |
    | session journal 反演 | 精确到操作级；守零依赖 | 实现复杂；需 journal 记足够信息 |

  - **推荐倾向：session journal 反演**——守零依赖、精确到操作级、复用现有 journal；git ref 与零依赖精神冲突、非 agent 环境不可用。step 0 据此细化 + 一致性证明。
- 误回滚 → manifest 损坏 → 全库 lint 爆雷。
- 与 F3 `--archive`/`--restore` 同属库管理命令族，设计须一致（F3 已 spec'd 作模式参考）。

---

## F8 · `--fix` lint 自动修（M5 · **前置评估**）

### writing-plans step 0 · 可修范围评估
**「--fix 可修范围评估」小步**：逐 lint rule 评估哪些可机械自动修。多数 finding 是语义/结构性（孤儿 / 断链 / confidence_collapse），不宜机械修；`--fix` 可能只覆盖少数机械项（格式、frontmatter 顺序）。**评估后可能缩水甚至剔除（类 C3）**。
- **决策标准**：可机械自动修的 rule ≥2 条才实施 `--fix`，否则剔除（类 C3，标 Path A 不适用）。评估限 writing-plans step 0 内完成，不无限延期。

### 核心决策（评估通过的部分）
lint.py --fix：仅对评估通过的 finding 自动修；走 staging→commit（修 wiki 卡）。

### 改动范围
可修范围评估报告 → lint.py --fix（仅可修项）+ 测试。

### 风险
- 自动修错 → 引入新问题。
- **依赖 M1/M3/M4 所有 lint 规则稳定**（最后做）。

---

## F9 · YAML frontmatter 风格统一（M3 · 格式层）

### 核心决策
统一 frontmatter 序列化风格（block style 或 flow style 二选一）+ 一次性全量 reformat。格式决策集中脚本（不靠手工）、一次性完成（不拉锯）、与内容变更 commit 历史分离。

### 改动范围
compile.py **新写 `_serialize_frontmatter`**（与 `parse_card` 对称的逆向序列化器；`parse_card` 只解析、**不可复用为序列化器**）或独立工具脚本 + 一次性全量 reformat 作独立 "style normalization" commit。

### 风险（writing-plans 必先解决两点）
- **序列化器实现路径（R1 触发判据）**：手写 `_serialize_frontmatter`（守 runtime 零依赖，须覆盖 §6 frontmatter 子集的序列化）vs 加 `pyyaml`（**破零依赖红线**，须用户显式批准 + 记 config/README「零依赖例外」）。writing-plans 时先评手写可行性，冲突对象数组才投降 pyyaml（同 R1 判据）。
  - **须序列化的字段类型**（手写可行性枚举）：标量（str/int/date）、inline 列表 `[a, b]`、block 列表 `- item`、对象数组（`conflicts`）、空串 `""`。对象数组是手写难点（同 R1 冲突点）。
- **manifest 同步**：全量 reformat 改所有卡字节 → `content_hash` 全变 → manifest 须批量重算同步（走 `commit_session` 一次性提交，或独立 manifest 批量重算工具；二者 writing-plans 时定）。
- 触发：inline/block 混用引发 parse/lint 困惑，或手工改格式反复拉锯。
