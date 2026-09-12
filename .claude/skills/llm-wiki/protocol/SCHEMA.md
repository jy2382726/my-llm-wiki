# SCHEMA.md — 卡片契约真相源

> **权威性**：本文档是 my-llm-wiki 知识库的**卡片契约真相源**——字段、模板、规则以本文档为准。被 `AGENTS.md`（编译器协议）、`.claude/skills/llm-wiki/engine/compile.py` / `lint.py`（机械复验）、所有编译产出的卡引用。
>
> **定位**：本文档是卡片契约的落盘真相源——字段、模板、规则的可机器判别约束钉到此文件，供 engine（compile.py / lint.py）机械复验、所有编译产出的卡遵循。
>
> **路径约定**：本文档内 `raw/` `wiki/` `.search/` 均相对 vault 根（即 `<vault>/raw/...`）；`.session/` `.staging/` `.cache/` 同（编译期瞬态，gitignored）。engine / protocol / templates 在 Skill（`.claude/skills/llm-wiki/`）。frontmatter `sources:` 同理。
>
> **语言**：中文叙述；代码 / 标识符 / 专有名词（RAG、slug、frontmatter 字段名 `type`/`aliases`/`tags`/`status`/`confidence`/`hash` 等）保留英文。

## 0. 目录

1. [三轴分类（type / aliases / tags）](#1-三轴分类type--aliases--tags)
2. [8 种 type + per-type 专属字段](#2-8-种-type--per-type-专属字段)
2.5. [raw type 标准集](#25-raw-type-标准集raw-路径首段)
3. [tags 命名规范](#3-tags-命名规范)
4. [aliases 与 slug 规则](#4-aliases-与-slug-规则)
5. [卡片 frontmatter 契约（通用模板）](#5-卡片-frontmatter-契约通用模板)
6. [8 种 type 完整模板示例](#6-8-种-type-完整模板示例)
7. [status / confidence 双轴](#7-status--confidence-双轴)
8. [hash 契约与 manifest 结构](#8-hash-契约与-manifest-结构)
9. [矛盾标注 conflicts](#9-矛盾标注-conflicts)
10. [双链与孤儿规则](#10-双链与孤儿规则)
11. [INDEX.md 格式](#11-indexmd-格式)
12. [log.md 格式](#12-logmd-格式)
13. [config.example 键清单](#13-configexample-键清单)
14. [updated bump 规则](#14-updated-bump-规则)
15. [entity 触发判据与不重复原则](#15-entity-触发判据与不重复原则)
16. [约束自检矩阵](#16-约束自检矩阵)

---

## 1. 三轴分类（type / aliases / tags）

三者不是"三种分类方式"，而是三个**不同维度**——结构 / 身份 / 语境，不在同一维度故不打架。

| 机制 | 本质 | 取值 | 物理体现 | 解决的问题 |
|------|------|------|----------|-----------|
| **type** | 卡的**种类**（结构） | 单选、互斥 | 物理子目录 + 模板 | 结构分类 |
| **aliases** | 卡的**其他名字**（身份） | 列表 | 双链名字解析层 | 同概念多命名归一 |
| **tags** | 卡属**哪些语境** | 多值、嵌套命名空间 | 虚拟分类（Obsidian 派生 + topic 物化） | 主题 / 领域 / 状态多维归属 |

**为什么必须 type + tags 两轴**：只用目录（单轴）→ 一张卡被迫挤进一个抽屉；只用 tags（单轴）→ 无模板约束。正交两轴 = 结构与语境解耦：一张卡只有一个 type（形状固定），可贴无数 tag（语境丰富）。**aliases 不参与分类**，只让 `[[RAG]]` / `[[ctrag]]` 坍缩到同一张卡。

---

## 2. 8 种 type + per-type 专属字段

**通用字段**（所有 type 必填）：`id` `type` `title` `aliases` `tags` `status` `confidence` `created` `updated`。（`hash` 非必填——人类可读镜像，compile/lint 不校验，见 §8.2）

**8 种 type 锁定**，每种 1:1 映射 `wiki/` 下的一个物理子目录：

| type | 含义 | 落盘目录 | 专属字段 |
|------|------|----------|----------|
| `concept` | 抽象概念 / 术语 / 原理 / 方法 | `wiki/concepts/` | — |
| `entity` | 具体实体（人 / 组织 / 产品 / 工具 / 基准 / 论文 / 项目） | `wiki/entities/` | `entity-type`（枚举：`person\|org\|product\|tool\|benchmark\|paper\|project\|other`） |
| `source` | 原始文献摘要卡（反向链到 raw） | `wiki/sources/` | `sources`（**必填**，指向 raw） |
| `topic` | 主题枢纽页（某 tag 的物理化身，Dataview 维护） | `wiki/topics/` | `tag-of`（物化的 tag） |
| `comparison` | 对比分析（X vs Y） | `wiki/comparisons/` | `compares`（被对比的 slug 列表） |
| `howto` | 操作指南 / 教程 / 最佳实践 | `wiki/howtos/` | — |
| `decision` | 决策记录 / 权衡（ADR 风格） | `wiki/decisions/` | `decision-status`（`proposed\|accepted\|rejected\|superseded`，见 §7） |
| `query` | FAQ（从反复提问中沉淀） | `wiki/queries/` | `question`（FAQ 问题文本） |

> type 集合**闭合**：新增 type 须用户显式批准（越界守则）。8 type 之外无其他值。

---

## 2.5 raw type 标准集（raw 路径首段）

**raw type**（raw 路径首段 `raw/<type>/`）与 card type（§2，编卡产物）是**两层**——raw type 定来源形态，card type 定知识形态。固定 **6 类封闭集**，`doc` 兼任本地办公文档主类 + 通用兜底：

| raw type | 覆盖 | adapter 桩 |
|---|---|---|
| `web` | 网页/博客/在线文章 | `adapters/web.md` |
| `paper` | 学术论文/研究报告 | `adapters/paper.md` |
| `code` | 代码仓库/技术文档/README | `adapters/code.md` |
| `chat` | 对话/讨论/QA | `adapters/chat.md` |
| `doc` | Word/Excel/PPT/PDF 报告/本地笔记 + **通用兜底** | `adapters/doc.md` |
| `video` | 视频/音频转录（占位，非目标） | `adapters/video.md` |

**单一源 + 镜像**：本表是 raw type 集合的真相源；`compile._BOOTSTRAP_RAW_TYPES`（bootstrap 建 raw 目录）与 `lint._RAW_TYPES`（`raw_type_unknown` 白名单）是镜像。`tests/test_lint.py` 契约测试断言三者一致。

**raw type ≠ card type**：`doc` 等仅定 raw 路径首段；编卡 card type（§2 八种）由 agent 按内容性质自主选——document 类 raw 常编 `source` 或 `concept`。`adapter_version` 按卡锚定的各 raw type 算（映射，§8.1）。

**护栏（lint `raw_type_unknown`，Task 2 实现）**：raw 路径首段 ∉ 上表 6 类 → lint warning。兜底自动归一化（ingest_front）误造第 7 个 type 时兜住。

`raw/type/<type>` tag 轴定义见 §3 双根 charter。

---

## 3. tags 命名规范

**命名规范（锁定）**：

1. **只允许嵌套命名空间**（`wiki/ai/rag`），**禁止裸 tag**（`rag`）——避免大小写 / 同义词爆炸。
2. tag 由 `lint.py` 巡检**近重复**（`wiki/AI` vs `wiki/ai`）。
3. **aliases 与 tags 分工**：别名 = 卡的其他名字；tag = 卡的归属语境。**不混用**。
4. 新增 tag 无需审批；lint 定期报告复查合并 / 拆分。

**种子示例（参考，非预设词表；随用随长）**：`wiki/ai` `wiki/knowledge-base` `wiki/tooling` `status/draft` `status/stable` `status/stale`。

> 预设 wiki 词表属实施期决策（首轮 ingest 后定），本文档**不预设**。

**首轮 ingest 实际产生的 wiki 词表种子**（T4 · RAG 主题 · 2026-07-13；随用随长，非锁死）：

- `wiki/ai/{embedding,llm,nlp,rag,reranking,retrieval,search}` — AI/ML 领域
- `wiki/source/{blog,code,forum,paper}` — 来源类型（对应 web/paper/code/chat 四类 raw）
- `wiki/code/python` — 编程语言
- `wiki/tooling/sentence-transformers` — 工具 / 库
- `wiki/anthropic` `wiki/method` `wiki/debate` — 组织 / 内容性质

**双根 charter**：vault tag 命名空间分两根、语义隔离——`wiki/…` 知识语境归属（wiki 卡专用，即本节规范管辖）；`raw/…` 归档分类（raw 文件专用）。真 tag 只活在 frontmatter `tags:` 键，正文 inline tag 形态一律非协议。raw 的 tags 由 engine 机械生成（`--commit` 内与 `compile.py --sync-raw-tags <vault>` 统一盖章，幂等），agent 落 raw **不写 tags 键**：

- **路径轴**（按**目录深度**分档，与文件名无关）：语义树 `raw/<type>/<src>/<topic>/…/<标题>.md`（≥2 目录段）→ `raw/type/<type>` + `raw/src/<src>` + `raw/topic/<topic>`；id 目录式 `raw/<type>/<id>/<标题>.md`（1 目录段）与扁平 `raw/<type>/<id>.md`（0 目录段）→ 仅 `raw/type/<type>`。目录式文件名 = 文档标题（取值链 frontmatter `title` → 首个 h1 → 目录名；空格→`_`、Windows 非法字符→`_`、全角冒号保留、>80 截断、保留设备名追加 `_`；三级全空保留 `index.md`，lint `raw_index_filename` 点名）。
- **语义轴**（纯镜像投影）：= 锚定该 raw 的 **source 型卡** frontmatter tags 投影——剔除 `wiki/source/*` 项，其余 `wiki/X` → `raw/X`，多卡并集。commit/盖章全量重同步：手改 raw 语义 tag 会被洗掉，语义诉求改锚定卡 tags。
- **sanitize**：tag 段空格/全角空格/全角冒号 → `_`，其余非法字符删除；结果为空该文件不落盘（报错，lint 兜底）。

**词表治理**：真相源 = wiki 卡 tags 集合（随用随长、近重复 lint 巡检）；tag 改名/合并/拆分在 wiki 侧完成后跑 `compile.py --sync-raw-tags <vault>` 全量重同步（lint `mirror_drift` 归零即验证）。

---

## 4. aliases 与 slug 规则

### 4.1 slug 字符集与唯一性（锁定）

- **字符集**：`[a-z0-9-]`（kebab-case、纯 ASCII）。中文概念用英文 slug，中文名走 `aliases` / `title`。
- **禁用 Windows 保留名**：`con` `prn` `aux` `nul` `com1`–`com9` `lpt1`–`lpt9` 等。理由：保证跨 agent / 跨平台（Windows 文件系统、Codex / openclaw）可移植。
- **全局唯一**：slug 跨**所有** type 目录唯一，由"文件名 = id"天然强制；重名 = 文件冲突。

### 4.2 卡片改名机制（slug 变更）

**禁止直接重命名文件**（断所有 `[[old-slug]]` 双链 + 留 manifest 死条目）。两条路径：

1. **手工**：新建卡 → 旧卡 `aliases` 加 `old-slug` 兜底 → 删旧卡；或
2. **脚本**：`compile.py --rename <old> <new>`（迁移 manifest 条目 + 全库替换双链 + 旧 slug 入 `aliases`）。

### 4.3 `[[wikilink]]` 解析序

**先精确匹配 slug，再大小写不敏感匹配 aliases；slug 优先级 > alias。**

### 4.4 alias 唯一性（硬约束）

同一 alias（**大小写不敏感**，与解析层一致）**不得被两张卡声明**。

- **检测前置到 `compile.py --plan`**（编译前扫全库 alias 命名空间）。
- 冲突卡**剔除出本次编译清单、其余照常编译**，journal / log 标记待人工归一。
- 避免歧义、保住"坍缩到同一张卡"的保证；**不阻断整批、不回滚已写卡**。
- **lint 亦报**（日常兜底）：`lint.py` 的 `alias_conflict` rule（warning）扫全库 alias 冲突——`--plan` 是编译前置门（编译前），lint 是体检（落盘后），两者互补；冲突即便绕过 plan 落盘，lint 仍能抓到（堵「lint 0 finding」对 alias 的盲区）。

---

## 5. 卡片 frontmatter 契约（通用模板）

通用模板（字段总览见下表）：

```markdown
---
id: compile-time-rag                    # 稳定 slug，文件名即 id
type: concept                           # concept|entity|source|topic|comparison|howto|decision|query
title: 编译时 RAG
summary: 用 LLM 当编译器，把原始文档一次性编译成结构化双链知识卡，查询时只读 wiki
aliases: [Compile-Time RAG, 编译期RAG, ctrag]
tags: [wiki/ai/rag, wiki/architecture]
# sources: [raw/papers/<id>.md]         # 仅 source 类型必填、反向链到 raw；本卡为 concept，不带
status: stable                          # draft|stable|stale（生命周期）
confidence: high                        # high|medium|low（认知可靠度，与 status 正交）
created: 2026-07-12
updated: 2026-07-12
hash: <sha256-of-raw>                   # 人类可读镜像，compile/lint 不校验
---

# 编译时 RAG

<正文，用 [[llm-wiki]] [[karpathy]] 这类双链互链>

## 相关
- [[runtime-rag]]
```

**字段总览**：

| 字段 | 必填 | 类型 | 取值 / 说明 |
|------|------|------|-------------|
| `id` | 是 | string | slug；文件名即 id；`[a-z0-9-]`，全局唯一（§4.1） |
| `type` | 是 | enum | `concept\|entity\|source\|topic\|comparison\|howto\|decision\|query`（§2） |
| `title` | 是 | string | 人类可读标题（可中文） |
| `summary` | 是 | string | 一句话摘要；纯文本**不含 `[[ ]]`**；≤60 字符；概括本卡核心；topic 枢纽定位句的唯一源（F2） |
| `aliases` | 是 | list | 其他名字；大小写不敏感全局唯一（§4.4） |
| `tags` | 是 | list | 嵌套命名空间，禁裸 tag（§3） |
| `sources` | **仅 `source` 型必填** | list | 指向 raw 路径——扁平 `raw/<type>/<id>.md` 或 B2 目录式 `raw/<type>/<id>/<标题>.md`（带图，文件名=标题）；其他型省略。`source` 卡正文 `## 原文` 段由 compile 机械注入（据本字段） |
| `status` | 是 | enum | `draft\|stable\|stale`（§7） |
| `confidence` | 是 | enum | `high\|medium\|low`（§7） |
| `created` | 是 | date | `YYYY-MM-DD` |
| `updated` | 是 | date | `YYYY-MM-DD`；bump 规则见 §14 |
| `hash` | 否 | string | 人类可读镜像，compile/lint 不校验；raw 真相见 manifest `raw_hashes`（§8.1） |
| `standalone` | 否（仅 `source`） | string | 取值 `"true"` / `"false"`（**字符串**，`parse_card._parse_scalar` 不解析 bool，与 `status`/`confidence` 同）；缺省 = 不豁免。`"true"` 声明本 source 卡是独立主题（如一次性评估报告），豁免 lint `isolated_source`（§8.5）。其他 type 省略 |
| `<per-type 专属字段>` | 视 type | — | 见 §2 与 §6 |

### 5.1 frontmatter 序列化规范（F9 · compile.py 序列化器统一）

`compile.py` 提供 `_serialize_frontmatter(fm)` 序列化器（与 `parse_card` 对称，round-trip），全库 frontmatter 风格以此为准（F9 一次性 reformat 全量归一）：

- **标量**：`key: value`；按需双引号（空串 / 首尾空白 / 含 `: ` / 以 `[`/`{`/`-`/`"`/`'` 开头 → 引，内嵌 `"` 转义为 `""`）。
- **标量列表**：inline `[a, b, c]`（空列表 `[]`）。
- **对象数组（`conflicts`）**：block 缩进 `- key: value`（`  - ` 2 列 + `    ` 4 列续 key）。
- **字段顺序**：`id, type, title, summary, aliases, tags, sources, entity-type, tag-of, compares, decision-status, question, standalone, status, confidence, created, updated, hash, conflicts`；未知字段原序追加末尾。（`standalone` 仅 `source` 型用，位 `question` 与 `status` 之间；`compile.py _FM_FIELD_ORDER` 是本顺序的机械镜像——序列化器与本文档须一致，否则 reformat 会挪字段产 git diff 噪音）

> 风格归一由 `compile.py` 序列化器机械执行（不走 LLM）；手工编卡允许任意合法 YAML，reformat 时统一。

---

## 6. 8 种 type 完整模板示例

> 以下每型给一个完整 frontmatter 示例（专属字段插入在 `tags` 与 `status` 之间，与 `sources` 同位）。slug / title / tags 仅为模板占位示例，**非预设词表**。

### 6.0 触发判据（何时建 concept / topic）

下列各 type 模板只讲**结构**（frontmatter 字段 + 正文骨架），不讲**何时建**。何时建由 AGENTS §1②（编译单卡四动作）引导，本节钉 SCHEMA 侧的判据要点（与 AGENTS §1②b/c 措辞一致，不矛盾）。

**concept 触发**（写完 source 主卡后评估，**三信号合取**——全满足才提炼）：

| 信号 | 含义 |
|------|------|
| **多独立概念** | raw 内 ≥2 个可独立成立的概念 / 原理 / 方法（非同一概念的展开） |
| **定义价值** | 候选概念是领域通用概念，离开本 raw 仍有独立意义、可被引用 |
| **预期复用** | 与库内主题相关，或属会持续增长的主题域 |

- **全满足 → 提炼为中粒度 concept**（核心概念各立卡，细节留 source 摘要，过场示例不立卡）。
- **任一不满足 → 单 source 卡即可**。
- **对照例**：① 多源 Agent 课件（三代 Agent 范式 + Function Calling + MCP + Agent Skill + Harness Engineering，均领域通用、项目核心会持续 ingest）→ 三信号全满足，提炼 concept；② 单一主题数据型报告（如某次两化融合评估，单一主题、报告特定指标无独立意义、一次性）→ 任一不满足，单 source 卡。
- concept 卡派生自本 raw → frontmatter `sources` 必记该 raw（复用 §8.2「派生卡 sources 锚定」，漏记被 `raw_unanchored` §8.5 提示）。

**topic 触发**（新主题域物化判据）：

- **判据**：一个**新主题域**（库内无对应 topic 卡的 tag）+ 该 tag 已有 ≥1 张 source / concept 卡 → 评估建 topic 卡物化（§6.4 三区结构）。
- **既有 topic 新增成员**：靠 F4 机械重生（`compile.py --commit` 后自动 / `lint.py --refresh-topics`，§6.4），**不重建**。
- topic 是纯派生卡（`origin=manual`、`raw_hashes={}`），复用 §8.2 现有机制。

### 6.1 concept（无专属字段）

```markdown
---
id: compile-time-rag
type: concept
title: 编译时 RAG
summary: 用 LLM 当编译器，把文档一次性编译成双链知识卡，查询只读 wiki
aliases: [Compile-Time RAG, 编译期RAG, ctrag]
tags: [wiki/ai/rag, wiki/architecture]
status: stable
confidence: high
created: 2026-07-12
updated: 2026-07-12
hash: <sha256-of-primary-raw>
---

# 编译时 RAG

<正文>

## 相关
- [[runtime-rag]]
```

### 6.2 entity（专属字段 `entity-type`）

```markdown
---
id: karpathy
type: entity
title: Andrej Karpathy
summary: Andrej Karpathy：深度学习工程师，编译时 RAG 概念的提出者
aliases: [Andrej Karpathy, 卡帕西]
tags: [wiki/ai, wiki/people]
entity-type: person                      # 枚举：person|org|product|tool|benchmark|paper|project|other
status: stable
confidence: high
created: 2026-07-12
updated: 2026-07-12
hash: <sha256-of-primary-raw>
---

# Andrej Karpathy

<正文>

## 相关
- [[compile-time-rag]]
```

`entity-type` 枚举（锁定）：`person` `org` `product` `tool` `benchmark` `paper` `project` `other`。

### 6.3 source（专属字段 `sources`，**必填**）

```markdown
---
id: karpathy-compile-time-rag-gist
type: source
title: Karpathy "Compile-Time RAG" gist
summary: Karpathy 编译时 RAG gist 原文的摘要卡（反向链到 raw）
aliases: [Karpathy CTRAG gist]
tags: [wiki/ai/rag, wiki/source]
sources: [raw/web/karpathy-ctrag.md]     # 必填，指向 raw；可多源
standalone: false                       # 可选；"true" 声明独立主题豁免 isolated_source（§8.5），缺省不豁免
status: stable
confidence: high
created: 2026-07-12
updated: 2026-07-12
hash: <sha256-of-primary-raw>
---

# Karpathy "Compile-Time RAG" gist

<摘要正文>

## 原文
<!-- 本段由 compile --commit 机械注入（据 frontmatter sources 生成 markdown link，agent 不手写） -->
- 📄 [Karpathy "Compile-Time RAG" gist](../../raw/web/karpathy-ctrag.md)

## 相关
- [[compile-time-rag]]
```

### 6.4 topic（专属字段 `tag-of`）

```markdown
---
id: wiki-ai-rag
type: topic
title: 主题：wiki/ai/rag
summary: wiki/ai/rag 枢纽页，聚合该 tag 下全部成员卡
aliases: [topic:rag]
tags: [wiki/ai/rag]
tag-of: wiki/ai/rag                      # 物化的 tag（本卡是该 tag 的物理化身）
status: stable
confidence: high
created: 2026-07-12
updated: 2026-07-12
hash: ""                                 # topic 为派生卡，origin=manual、raw_hashes={}
---

# 主题：wiki/ai/rag

（一句话简介：本页是 `wiki/ai/rag` tag 的枢纽页，聚合……）

## 成员卡（静态列表 · Agent 可读，编译期双写 · 全量）

（成员列表由 commit F4 机械重生填充）

## 成员卡（Dataview 表 · 人类扫全貌，实时刷新）

```dataview
TABLE title, status, confidence
FROM #wiki/ai/rag
WHERE file.name != "wiki-ai-rag"
SORT file.name ASC
```

## 核心导读（正文嵌入 · 人类精读，agent 自选若干）

![[<core-member-slug>]]
![[<core-member-slug>]]

（按主题重要性自选 2–4 张，非全量；嵌入只服务人类视图，Agent 检索读到 `![[slug]]` 字符串不展开）
```

> topic 枢纽页**三区结构**（v1.4）：① 静态成员列表（Agent 可读链接，编译期双写，**全量**）② Dataview 动态表（人类扫全貌，`TABLE title, status, confidence`，`WHERE` 排除自身）③ 核心导读嵌入（`![[slug]]` 整篇嵌入，人类精读；agent 编制时按主题重要性**自选若干、非全量**）。结构完整性由 lint `topic_structure` 规则保障（T10）。

> **前两区机械重生（F4 · compile.py）**：zone ①静态成员列表 + ②Dataview 表由 `compile.py` 机械重生——① `--commit` 后自动重生全库 topic 卡的前两区（成员按 `tag-of` 反查全库含子 tag，定位句派生成员卡 `summary`）；② `lint.py --refresh-topics` 手动触发（compile 间手改 tag 时刷前两区）。两入口复用同一重生函数（DRY）。zone ③核心导读嵌入由 agent 手编，机械重生**不触碰**；重生只改前两区，③原样保留。重生不 bump `updated`（机械重组非语义编辑，§14）。

> 新建 topic 时 zone ① 只写标题行 + 占位行（F4 立即重生）；zone ② Dataview 块照模板完整写出（F4 锚点）。

### 6.5 comparison（专属字段 `compares`）

```markdown
---
id: compile-time-rag-vs-runtime-rag
type: comparison
title: 编译时 RAG vs 运行时 RAG
summary: 对比编译时 RAG 与运行时向量 RAG 的成本/延迟/适用场景
aliases: [ctrag-vs-rrag]
tags: [wiki/ai/rag, wiki/architecture]
compares: [compile-time-rag, runtime-rag]   # 被对比的 slug 列表
status: stable
confidence: high
created: 2026-07-12
updated: 2026-07-12
hash: <sha256-of-primary-raw>
---

# 编译时 RAG vs 运行时 RAG

| 维度 | 编译时 RAG | 运行时 RAG |
|------|------------|------------|
| ... | ... | ... |

## 相关
- [[compile-time-rag]]
- [[runtime-rag]]
```

### 6.6 howto（无专属字段）

```markdown
---
id: ingest-web-page
type: howto
title: 如何把网页 ingest 成知识卡
summary: 把网页 ingest 成知识卡的操作步骤指南
aliases: [howto:web-ingest]
tags: [wiki/tooling, wiki/workflow]
status: stable
confidence: medium
created: 2026-07-12
updated: 2026-07-12
hash: <sha256-of-primary-raw>
---

# 如何把网页 ingest 成知识卡

<步骤正文>

## 相关
- [[web-adapter]]
```

### 6.7 decision（专属字段 `decision-status`）

```markdown
---
id: choose-compile-time-rag
type: decision
title: 决策：采用编译时 RAG 而非运行时向量 RAG
summary: 决策记录：采用编译时 RAG 而非运行时向量 RAG
aliases: [adr:ctrag]
tags: [wiki/architecture, wiki/decision]
decision-status: accepted                # 枚举：proposed|accepted|rejected|superseded
status: stable
confidence: high
created: 2026-07-12
updated: 2026-07-12
hash: <sha256-of-primary-raw>
---

# 决策：采用编译时 RAG

## 背景
<...>

## 决策
<...>

## 相关
- [[compile-time-rag]]
```

`decision-status` 枚举（锁定）：`proposed` `accepted` `rejected` `superseded`。

> `decision-status`（决策状态）与 `status`（生命周期）**解耦**——一张 `decision` 卡可 `decision-status: accepted` 且 `status: stale`。

### 6.8 query（专属字段 `question`）

```markdown
---
id: what-is-compile-time-rag
type: query
title: 什么是编译时 RAG？
summary: FAQ：什么是编译时 RAG，与运行时 RAG 有何区别
aliases: [faq:ctrag]
tags: [wiki/ai/rag, wiki/faq]
question: "什么是编译时 RAG？它与运行时 RAG 有什么区别？"   # FAQ 问题文本
status: stable
confidence: high
created: 2026-07-12
updated: 2026-07-12
hash: <sha256-of-primary-raw>
---

# 什么是编译时 RAG？

<回答正文>

## 相关
- [[compile-time-rag]]
- [[compile-time-rag-vs-runtime-rag]]
```

---

## 7. status / confidence 双轴

**正交，勿合并**。

### 7.1 `status` — 生命周期（时间驱动）

枚举：`draft` `stable` `stale`。

| 当前 → 目标 | 触发条件 |
|-------------|----------|
| `draft` → `stable` | 人工或 Agent 复核后 |
| `stable` → `stale` | 自 `updated` 起 > 阈值天（**纯时间驱动**，见 §7.3） |
| `stale` → `stable` | review 后重置 `updated` |

### 7.2 `confidence` — 认知可靠度（证据驱动）

枚举：`high` `medium` `low`。

| 证据 | 等级 |
|------|------|
| 权威一手 / 学界定论 | `high` |
| 单一或二手来源 | `medium` |
| 存疑 / 推测 / 无引用 | `low` |

- 由编译器 compile 时赋值；source sha256 变化重编译时**重评**。

**worked example**（降跨 agent 方差，T4 首轮校准）：

- NeurIPS / arXiv 奠基论文、官方工程博客（一手权威）→ `high`
- 官方仓库 README / 单一代码文档（单一来源但权威）→ `medium`（可验证事实占比高时可升 `high`）
- 论坛讨论 / 社区观点（多视角但非定论）→ `low`（即使结论看似合理）
- **非 recompile 触发**的降级：发现撤稿 / 反驳 → 人工或 Agent lint 降级 + 记 `conflicts`（§9）。

> 两轴可组合——如 `stable` + `low` = 定稿但内容存疑。

### 7.3 stale 阈值来源

- **默认**：`config.example` 的 `stale_days_default`（默认 **90**）。
- **覆盖**：`domain_overrides` 映射，键为 tag 通配、值为天数。例：`{wiki/ai/*: 30, wiki/math/*: 365}`。
- **选取规则**：卡的 `tags` 命中某 override 用其值；否则 fallback `stale_days_default`。
- `domain_overrides` 初值属实施期决策（首轮 ingest 后定）。

### 7.4 防塌缩

`lint.py` 统计 confidence 分布：

- **分母 = `status=stable` 的卡**（排除 `draft`）。
- 若 `> 80%` 为 `high` → 警告。

---

## 8. hash 契约与 manifest 结构

### 8.1 manifest 结构（锁定；v1.2 改 card-slug 主键）

committed 文件：`vault/.compile-manifest.json`（vault 根）。以 **card slug 为主键**（slug 全局唯一，§4.1），**覆盖全库卡**（含手写卡）：

```json
{ "<slug>": { "type": "<type>",
              "origin": "<raw_path>" | "manual",
              "raw_hashes": {"<raw_path>": "<sha256>"},
              "content_hash": "<sha256-of-card-file>",
              "adapter_version": {"<type>": "<sha256-of-adapter-md>"},
              "protocol_version": "<sha256-of-AGENTS+SCHEMA>",
              "last_session": "<sid>",
              "updated": "YYYY-MM-DD",
              "archived": false,
              "archived_at": null } }
```

| 字段 | 说明 |
|------|------|
| `<slug>` (key) | 卡 slug，全局唯一，主键 |
| `type` | 卡 type（§2） |
| `origin` | `<raw_path>`（编译卡）或 `"manual"`（手写卡） |
| `raw_hashes` | 本卡依赖的 raw → sha256 映射；**manual 卡为 `{}`** |
| `content_hash` | 卡文件内容的 sha256（**行尾归一 CRLF→LF**，同 protocol_version 口径）；乐观锁 / 并发检测 |
| `adapter_version` | 卡锚定各 raw type → `adapters/<type>.md` 内容 sha256 的**映射**（多源跨 type 各记一项、同 type 多源共一项；**manual 卡为 `{}`**）；复现性追溯——任一 type 项落后于当前该 type adapter 指纹 → lint `adapter_stale`（§8.5）；旧单值 str 格式 → lint `adapter_version_legacy` 提示迁移 |
| `protocol_version` | 编译时的协议指纹（`sha256(AGENTS.md+SCHEMA.md)` 内容字节，行尾归一 CRLF→LF）；落后于当前协议 → lint `protocol_stale`（§8.5）列入「待重编清单」 |
| `last_session` | 最近提交的 session id |
| `updated` | `YYYY-MM-DD` |
| `archived` | 是否已归档（软删除）；`false`（默认，活跃）或 `true`（归档，移至 `archive/`） |
| `archived_at` | 归档日期 `YYYY-MM-DD`；`null`（活跃）或归档时写、`--restore` 时清 |

**设计要点**：**手写卡也登记**（`origin=manual`、`raw_hashes={}`）。故"卡存在但 manifest 无条目"的 lint 规则只对真·未登记 / 损坏卡触发，**不再误报手写 / 派生卡**。

### 8.2 哈希对象

- **raw 侧** = `raw/<type>/<id>.md` 文件字节。
- **卡侧** = 卡文件字节（`content_hash`）。
- **frontmatter `hash` 字段**：人类可读镜像，**compile/lint 不校验**（非必填）；raw 真相见 manifest `raw_hashes`（§8.1）。既写则按以下惯例。
- **多源卡**：`raw_hashes` 记各源（真相源）；frontmatter `hash` 字段记**主源** hash。
- **衍生卡分两类**（**跨任意 type**——concept / query / howto / topic 等均可能）（**例外：entity 卡永不记 sources**，一律纯派生聚合，见 §15）：① **派生自 raw 的卡**（内容派生自某 raw）——`sources` 必记该 raw、`origin=<raw_path>`、`raw_hashes` 记源（随源 raw 变更重编）；② **纯派生卡**（无 raw 锚定，如 `topic` 枢纽、统领 `concept`）——`origin=manual`、`raw_hashes={}`，frontmatter `hash` 填 `""`（§6.4 topic 模板同此）。漏记 sources（raw 存在但无卡锚定）会被 lint `raw_unanchored`（§8.5）提示。

### 8.3 跳过判定（增量编译）

`compile.py --plan` 比对当前 raw 的 `sha256 + adapter_version`（映射，按该 raw 的 type 取项比对）与 manifest；**两者皆未变才跳过**（adapter 逻辑升级 → 重编译）。

### 8.4 raw 改名 / 移动

按 raw content hash 比对，命中则更新路径、**不重编译**。

### 8.5 归档目录与活跃集（v1.6 · F3）

**归档目录**：`vault/archive/<type>/<slug>.md`，与 `wiki/` 平级。归档卡原样保留（frontmatter 不改），由 `compile.py --archive` 从 `wiki/<type>/` 移入、`--restore` 移回。

**活跃集定义**：`wiki/` 内 + manifest `archived != true` 的卡。以下机制以此界定：
- `regen_index` 只扫 `wiki/`（`_iter_wiki_cards` 不扫 `archive/`）→ INDEX 自动排除归档卡，零额外适配。
- lint 链接图（orphan 入链计数 / broken_link）只扫 `wiki/` 卡 → 归档卡不参与 orphan 判定、入链不计。
- lint manifest 反向同步检查（`manifest_dangling_entry`）跳过 `archived=true` 条目：归档卡在 `archive/` 不在 `wiki/`，manifest 保留 `archived=true` 条目作软删除标记，非 dangling。
- lint manifest hash 一致性检查（`manifest_hash_stale`）：卡存在 + manifest 有 `content_hash` 但 ≠ 磁盘卡字节 hash（**归一化行尾后字节口径**，`compute_file_hash` 内 replace CRLF→LF）。warning。兜底被改未重 commit。（归一化口径免疫纯 CRLF 漂移）
- lint manifest 协议版本检查（`protocol_stale`）：卡 manifest 条目含 `protocol_version`（= `sha256(AGENTS.md+SCHEMA.md)` 内容字节、行尾归一 CRLF→LF，记录本卡编译时的协议版本）；条目无 `protocol_version` 或 ≠ 当前 `compute_protocol_version()` → 报 `protocol_stale`，列入「待重编清单」。warning。协议（AGENTS/SCHEMA）变更后，旧卡落此清单提示重编（重编 commit 刷新 `protocol_version`、自动掉出清单）。（Phase V）
- 引用归档卡的活跃卡（`[[archived-slug]]`）由 lint `references_archived` 报告（非 `broken_link`）：`broken_link` 先查 manifest，target 是 `archived=true` 的 slug → 报 `references_archived`。
- lint raw 失联检查（`raw_lost`）：卡 `raw_hashes` 键 ∪ `origin`（≠manual）指向的 raw 文件不存在 → warning（检查集并集去重不双报；全源失联 = 可归档候选、部分失联 = 仅警告）。
- lint raw 内容漂移检查（`raw_hashes_stale`）：raw 文件存在但 sha256 ≠ manifest 记录 → warning（raw 已改、source 卡待重编）。
- lint adapter 陈旧检查（`adapter_stale`）：卡锚定的**存在** raw 的 type 对应 `adapters/<type>.md` 当前指纹 ≠ manifest `adapter_version` 映射该项 → warning（adapter 文档改动后存量卡待重编；与 `--plan` 双比对同判据，多源卡逐 type 比对任一失配即报；**失联 raw 豁免**——文件不存在不参与比对，存在性信号归 `raw_lost`；manual 卡不涉及、archived 跳过）。
- lint adapter 版本旧格式检查（`adapter_version_legacy`）：manifest 条目 `adapter_version` 为 str（旧单值格式，含 `""`）→ warning，提示跑 `compile.py --rederive-raw-hashes` 一次性迁移（新格式恒映射、manual 为 `{}`；迁移后永久 0）。archived 跳过。
- lint raw 孤立检查（`raw_unanchored`）：raw 文件存在但无任何卡锚定（`raw_hashes`/`origin` 均未引用）→ warning（orphan raw；防派生卡漏记 `sources` 致 raw 无主）。raw 视角，与 `raw_lost`（卡→raw 不存在）/ `raw_hashes_stale`（卡→raw 内容变）互补。
- lint source 孤立检查（`isolated_source`）：source 卡同时满足 ① **全卡 `[[slug]]` 出链数 == 0**（经 `_strip_fenced_blocks` 去围栏后全卡正文扫描，与 orphan 入链口径对称；不限于 `## 相关` 段——source 正文引 concept 同样算主动关联）、② **入链数 == 0**（slug=本卡 slug，无其它活跃卡引用）、③ 未声明 `standalone: "true"` 豁免 → warning，提示分层建模（§6.0 concept 触发）/ 网络融入 / 或标 `standalone: "true"` 声明独立主题。**与 orphan（§10.2）互补，维度不同不重复**：orphan 豁免 source（靠被 concept/entity 反链衡量，§10.2 表），本 rule 专查 source 的连接度（出链 + 入链双零）；concept/entity 的孤立仍归 orphan。链接口径：入链复用 lint `_count_inbound`（只扫 `wiki/` 活跃卡、不计归档 / INDEX 纯文本 / Dataview 块，§10.2），出链用 `_extract_links` + `_strip_fenced_blocks`（去围栏防代码块 `[[ ]]` 误计）；两者对称。

**manifest 字段**：`archived: bool`（默认 `false`，归档时 `--archive` 写 `true`）；`archived_at: <date>`（归档时写、`--restore` 时清为 `null`）。既有卡条目不含此字段（默认 `false` = 活跃）。

---

## 9. 矛盾标注 conflicts

新 source 与既有卡冲突时，在持有较新 / 对立主张的卡的 frontmatter 写 `conflicts` 字段（锁定 B4）。

**格式**：

```yaml
conflicts:
  - card: <slug>              # 被冲突的对立卡 slug
    claim: "..."              # 对立主张摘要
    source: raw/<type>/<id>.md  # 引发冲突的 raw 来源
    note: "..."               # 人工 / Agent 备注（可选）
```

**规则**：

- `conflicts` 为**可选字段**，无冲突省略。
- `lint.py` 暴露**未决冲突** + `conflicts` 死链（引用了已删卡）。
- `conflicts` 可被查询过滤（如排除带 conflicts 的卡）。
- `conflicts` **双向写** / 自动清除的具体判据属 AGENTS.md 实施细节。

---

## 10. 双链与孤儿规则

### 10.1 双链规则

- 用 `[[slug]]`（解析序见 §4.3）。
- **每张卡 ≥ 2 出链**。

### 10.2 孤儿规则（type-aware）

**孤儿卡 = 0 入链 = lint 缺陷**，但以下两型**豁免**：

| type | 豁免理由 |
|------|----------|
| `topic` | 靠 tag 覆盖度衡量 |
| `source` | 靠被 concept / entity 反链衡量 |

孤儿规则适用于：`concept` `entity` `comparison` `howto` `decision` `query`。

**入链计数规则**：

- **只计静态 `[[wikilink]]`**。
- `INDEX.md` 用**纯文本罗列**（不用 `[[ ]]`），免得每卡被计 1 入链使孤儿失效（见 §11）。
- Dataview 块**不计**为静态入链。
- **归档卡不计入链 / 不判 orphan**（§8.5 活跃集：归档卡在 `archive/` 不被 `_iter_wiki_cards` 扫描；引用归档卡的活跃卡由 `references_archived` 报告而非计入入链）。

---

## 11. INDEX.md 格式

**文件位置**：`vault/wiki/INDEX.md`。

**生成方式**：由 `compile.py` **机械重组**（读全库 frontmatter 的 `slug` / `title` / `status` 字段，**不走 LLM**，省 token）。

**格式规则**：

1. **按 type 分组**（8 组，对应 §2）。
2. 每条目 = `slug + title + status + summary`（summary 必填，内联一行；纯文本不用 `[[ ]]`）。
3. **纯文本罗列，不用 `[[ ]]`**（见 §10.2 孤儿规则——避免每卡被计 1 入链）。
4. **人工批注守护**：重生成前 `compile.py` 从旧 INDEX 抽取 `<!-- human-notes:start -->` … `<!-- human-notes:end -->` 标记对内容；重生成后再注回。标记对**必须成对出现**，不成对视为格式错误。

**示例骨架**：

```markdown
# INDEX

## concept
- compile-time-rag — 编译时 RAG (stable) — 用 LLM 当编译器，把文档一次性编译成双链知识卡
- runtime-rag — 运行时 RAG (stable) — 查询时用向量检索实时取片段喂给生成器

## entity
- karpathy | Andrej Karpathy | stable | high

## source
- karpathy-compile-time-rag-gist | Karpathy "Compile-Time RAG" gist | stable | high

<!-- human-notes:start -->
（人工批注区，compile.py 重生成 INDEX 时保留并注回）
<!-- human-notes:end -->
```

---

## 12. log.md 格式

**文件位置**：`vault/wiki/log.md`。

**性质**：append-only；按 compile session 聚合。

**每条记录字段**：

| 字段 | 说明 |
|------|------|
| `date` | 编译日期 |
| `sid` | session id（对应 `.session/<sid>.jsonl`） |
| `raw_path` | 原始 raw 路径 |
| `sha256` | raw 的 sha256 |
| `card_ids[]` | 本次产出的卡 slug 列表 |
| `tokens` | LLM token 用量的 **the agent 估算值**（编译器即 the agent，无程序化用量接口，填报为数量级估算非精确值；由 session journal 承载，`compile.py --commit` 从 journal 取值落 log，自身不调 LLM）。跨批次确定性对比用 `raw_bytes` |
| `raw_bytes` | 本 session 处理的 raw 字节总量（`compile.py --commit` 对 log 行 `raw:` 清单内各 raw 文件 stat 求和——清单为去重后文件路径；确定性统计、不依赖 the agent 填报）。历史 session 行无此字段**不回填**（append-only 原则），自本字段引入后的 session 起记录 |
| `model` | 编译模型名（由 session journal 承载，`compile.py --commit` 取值落 log） |

**轮转（v1.3）**：`log.md` 超 **1000 行**自动归档为 `log-YYYY-MM.md`（由 `compile.py` 在 `--commit` 追加 session 前检查）。归档文件**已存在则 append**（同月多次轮转不覆盖），否则新建；归档后 `log.md` 重置为 header（`# log`），再追加新 session。Agent 查询走 `INDEX.md` 不读 log，token 成本可控。

---

## 13. config.example 键清单

**文件位置**：`templates/config.example`（在 Skill `.claude/skills/llm-wiki/templates/`，bootstrap 种子）；`<vault>/config` 是 committed partial override（用户从 example 拷贝并填值，残缺键回落 engine DEFAULTS）。

**键清单**：

| 键 | 默认值 | 说明 |
|----|--------|------|
| `model` | — | 编译模型名 |
| `api_endpoint` | env | API 端点（从环境变量取，不硬编码） |
| `compile_batch_limit` | `10` | 单次 `--commit` 的 raw 上限；超限 `--plan` 退出码非零 + 提示分批（**不自动切**）；session 可跨多个 batch |
| `stale_days_default` | `90` | stale 阈值默认值（见 §7.3） |
| `domain_overrides` | `{}` | stale 阈值按 tag 通配覆盖（见 §7.3） |

> `compile_batch_limit`（默认 10）= **单次 `--commit` 的 raw 上限**。session 可跨多个 batch（每 batch 后落 checkpoint 支持续编）。**batch = commit 粒度，session = 续编粒度，二者不同**。

---

## 14. updated bump 规则

**bump 条件**：**正文 / frontmatter 实质变更**才 bump `updated`。`compile.py --commit` 对 `action: updated` 的卡比对旧 wiki 卡与 staging 卡（`_has_substantive_change`），实质变更 → 改写 staging `updated: <today>` 后落盘。

**不 bump**：

- 纯 `## 相关` 追加链接行（`## 相关` 节变化不计实质）；
- lint 自动修（格式化 / 字段补全不改变语义）；
- **纯空白 / 空行差异**（比对前 `_normalize_text` 归一：去每行尾空白 + 去空行；归一后相等 = 非实质）。

> 标点 / 字符级差异（逗号 vs 句号、增删一字）**计实质**（可能改语义，保守 bump）。frontmatter 比对排除 `hash`/`updated` 本身（否则循环触发）。

---

## 15. entity 触发判据与不重复原则

**（锁定）**：一篇论文按其主要角色分两张卡，**摘要唯一放 `source` 卡**。

| 角色 | 卡型 | 内容 |
|------|------|------|
| 主要作为**输入来源** | `source` | 完整摘要 + `sources: [raw/...]` |
| 被多卡引用为**实体** | `entity`（`entity-type: paper`） | **不放摘要**；只放一行 `primary-source: [[<source-slug>]]` 反链 + 元数据（作者 / 年份 / venue） |

**entity 触发判据总表**（tool/product/benchmark/person/org/project/other 与 paper 统一）：

| entity-type | 触发判据 | 卡内容面 |
|------|------|------|
| `paper` | 反链 ≥3（上表两卡制） | 只放 `primary-source` 反链 + 元数据，不放摘要 |
| `tool` / `product` / `benchmark` | 被 ≥3 张卡**提及**（正文或反链；agent 语义判断——别名变体/中英文/顺带提及机器判别误报面大，不设 lint rule） | 简面：是什么 / 关键属性（benchmark：测什么、提出方、形式）/ `## 相关` 反链；**不放文献摘要**（摘要在 source 卡） |
| `person` / `org` / `project` / `other` | 按需（被多次引用时） | 同上简面 |

**三层分工**：entity（实体聚合）/ source（文献摘要·按篇平铺，判据见 AGENTS §1②a）/ concept（概念定义）各司其职。**entity 卡永不记 frontmatter `sources`，一律纯派生聚合**（`origin=manual`、`raw_hashes={}`；实体的一手文献走 source 卡，entity 聚合之——engine 派生对 entity 强制 manual）。

**benchmark 型示例片段**：

```yaml
type: entity
entity-type: benchmark
title: MMLU
summary: MMLU：大规模多任务语言理解基准，57 学科 4 选 1
aliases: [Massive Multitask Language Understanding]
tags: [wiki/ai/evaluation]
# 无 sources：纯派生聚合卡（origin=manual、raw_hashes={}，与 topic 同类聚合层）
```

**两卡可并存**。**链接方向**：entity → source（**单向**，Obsidian 反链自动补另一向）。

**何时双建 entity(paper) 卡**：触发判据见上表 paper 行（反链 ≥3、两卡制）——判定可借 `lint.py` 反链统计辅助，其余手工判定；未达阈值只留 `source` 卡。

**entity 卡示例片段**：

```yaml
type: entity
entity-type: paper
# 不写摘要；以下为元数据 + 反链
primary-source: "[[<source-slug>]]"   # 单向指向 source 卡
authors: [...]
year: 2026
venue: "..."
```

---

## 16. 约束自检矩阵

> C1 / C3 / C4 / C5 / C7 约束在本文档中均有**可机器判别落点**（字段名 / 枚举 / 格式定义齐全）。逐条对照如下。

| 约束 | SCHEMA.md 落点（section / 字段） | 机器判别要素 |
|------|----------------------------------|--------------|
| **C1-a** INDEX.md 格式 | §11 | 按 type 分组；条目 = `slug+title+status+summary`（summary 必填、纯文本不用 `[[ ]]`）；`<!-- human-notes:start -->…<!-- human-notes:end -->` 标记对 |
| **C1-b** log.md 格式 | §12 | append-only；字段集 `{date, sid, raw_path, sha256, card_ids[], tokens, raw_bytes, model}`；>1000 行轮转为 `log-YYYY-MM.md` |
| **C1-c** 完整模板落盘 | §1–§10（全文）+ §6（8 型完整模板） | — |
| **C3-a** status 语义 + 状态机 | §7.1 | 枚举 `draft\|stable\|stale`；转换表 |
| **C3-b** stale 阈值来源 | §7.3 | `stale_days_default=90`；`domain_overrides` 映射；命中规则 |
| **C3-c** confidence 语义 + 判据 | §7.2 | 枚举 `high\|medium\|low`；证据→等级判据表 |
| **C3-d** 防塌缩 | §7.4 | 分母 = `status=stable`；阈值 >80% high 警告 |
| **C4** decision-status | §2（字段行）+ §6.7（模板）+ §7（解耦声明） | 枚举 `proposed\|accepted\|rejected\|superseded`；与 `status` 解耦 |
| **C5** 论文 source vs entity 不重复 | §15 | entity 卡不复制摘要；`primary-source: [[<source-slug>]]` 单向反链；两卡可并存 |
| **C7-a** config.example 键 | §13 | `model` / `api_endpoint` / `compile_batch_limit=10` / `stale_days_default=90` / `domain_overrides={}` |
| **C7-b** updated bump 规则 | §14 | 正文/frontmatter 实质变更才 bump；`## 相关`追加 / lint 自动修不 bump |

> 本矩阵不含 C2（选卡启发式 / 编译原子性 → AGENTS.md）、C6（Tier 触发 → `lint.py`）、C8（Dataview 前置 → README）——这些不在 SCHEMA.md 落点范围。

---

*文档结束。本文件是卡片契约真相源；规则变更直接改本文件（并同步 engine 实现）。*
