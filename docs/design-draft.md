# my-llm-wiki 设计初稿

> **编译时 RAG / 双链 Wiki 本地知识库 — 设计文档**
> 版本：v0.2 ｜ 日期：2026-07-12 ｜ 状态：**设计阶段，尚未实施**

本文档是 `my-llm-wiki` 项目的奠基性设计稿。它综合了开源生态调研、架构选型与分类系统设计，作为后续实施的唯一蓝本。**本文档本身不构成实施**——实施时尚需在 `vault/` 下创建 `AGENTS.md`、`wiki/` 目录树、脚本等（见 §4），将在另行确认后进行。

> **v0.2 变更**：项目结构改为「产品 repo（根）+ 独立 vault repo」双仓模式——vault 作为独立 git 仓库，被产品 repo 的 `/vault/` 忽略；`CLAUDE.md` 拆为根（项目开发宪法）与 `vault/CLAUDE.md`（知识库管理规范）两份。详见 §4.2 / §4.4 / §9。

---

## 0. TL;DR

- **要做什么**：一个本地、个人使用的 LLM-Wiki 结构知识库，服务两类用户——**人类**（用 Obsidian 查阅）与 **Agent**（Claude Code / Codex / openclaw 等调用）。
- **核心理念**：采用 **编译时 RAG**（compile-time RAG）思路——LLM 当"编译器"，把 `raw/` 原始文档一次性编译成结构化、双向链接的 Markdown 知识卡片，查询时只读 wiki、不重新推导。区别于传统运行时向量 RAG。
- **三段式基座**：`raw/`（原始层，只读）+ `wiki/`（编译层，含 `INDEX.md` 总索引与 `log.md` 编译日志）。
- **关键扩展**：在基座上引入 **type / aliases / tags 三轴分类系统**，让预编译的知识卡片精细分类又不失控。
- **两条升级接缝**：视频摄入（端口+适配器）、向量检索（Tier 0→3 阶梯）——现在不做，但预留可插拔接入点。
- **双仓结构**：产品代码 repo（根）与知识库 vault（`vault/`，独立 git repo）分离——产品 repo 用 `/vault/` 忽略之，两者独立 commit / push、互不干扰（§4.4）。
- **两份 CLAUDE.md**：根 `CLAUDE.md` = 项目开发宪法；`vault/CLAUDE.md` = 知识库管理规范，顶部 `@AGENTS.md` 导入编译器协议。`vault/AGENTS.md` 为协议真相源、agent 无关，跨 Claude Code / Codex / openclaw 复用（§9）。

---

## 1. 背景与概念

### 1.1 什么是"编译时 RAG / LLM Wiki"

把 LLM 视为"编译器"：`raw/` 里的原始文档（网页、论文、代码、对话……）在**查询发生之前**就被 LLM 处理一次，产出结构化的知识制品（摘要、实体/概念页、关系图、交叉引用），存为可查询的 wiki 层。此后查询只读 wiki，不再每次重读原文、重新检索。

**与传统 RAG 的对立**：

| | 传统运行时 RAG（"解释器"） | 编译时 RAG（"编译器"） |
|---|---|---|
| 知识何时组织 | 查询时，每次重新检索+注入 | 编译时，一次性组织好 |
| 存储形态 | 向量库里的原始文本 chunk | 语义结构化、互链的 Markdown 卡片 |
| 长循环 Agent 成本 | 每轮迭代重新 embed/检索/注入，成本随迭代线性增长 | 编译成本付一次，后续查询 token 大幅下降（有报告称 ~90%） |
| 失败模式 | 架构性——重复的上下文重发现 | 主要在编译质量与增量维护 |

### 1.2 概念溯源

| 概念 | 提出者 | 时间 | 一句话 |
|------|--------|------|--------|
| **LLM Wiki / 编译时知识库** | Andrej Karpathy（GitHub gist） | 2026-04-03 | LLM 当编译器，`raw/` → 结构化互链 Markdown wiki |
| **Compile-Time RAG**（正式命名） | Jarek Wasowski（Medium） | 2026 | 把知识检索/综合移出运行时，预先编译；宣称单次请求 token ~90% 降幅 |

### 1.3 四层标准架构（开源生态共识）

1. **Source 层** `raw/` — 原始文档（只读，LLM 只读不改）
2. **Compilation 层** — LLM 处理，产出结构化制品
3. **Knowledge Store 层** `wiki/` — 语义结构化的知识卡片（非机械切片）
4. **Query 层** — 在编译产物上检索

### 1.4 七阶段工作流

```
Ingest → Compile → Lint → View → Query → Enhance → Repeat
```

### 1.5 规模天花板（重要约束）

约 **100–400 篇源 / 几十万字以内，无需向量库**——靠 `INDEX.md` + LLM 上下文窗口 + 双链导航即可。超过此量级才需要 hybrid（编译 wiki 存近期/高频 + RAG 存海量检索）。本项目定位为"个人知识库"，正落在甜点区。这一阈值直接决定了"先纯双链、向量后加"的策略。

---

## 2. 开源项目调研

> 以下调研来自多源检索（中英文社区 + GitHub）。项目信息均活跃于 2026 年。**对比表为调研速览，具体技术栈/许可证等细节在实施选型时应以各项目当前 README 为准**（该领域演进极快）。

### 2.1 项目对比表

| 项目 | 技术栈 | 目录结构 | 增量编译 | 双链 | Agent 接口 | 本地部署 | 对本设计的价值 |
|------|--------|----------|----------|------|-----------|----------|---------------|
| **karpathy-llm-wiki** (Astro-Han) | Agent Skills 标准技能 | raw/ + wiki/(index+log) | update.md 仅处理新文件 | ✅ | Claude Code/Cursor/Codex/OpenCode | ✅ npx 一键 | ⭐⭐⭐ 框架最纯，三段式完全吻合 |
| **simpread-karpathy-llm-wiki-compiler** (Kenshin) | AI agent + 文件读写 | raw/ + wiki/ + AGENT.md + skills/ + command/ | [ADD]/[FIX] 增量合并 | ✅ 溯源到 localhost 快照 | VS Code/Codex/Trae/OpenCode | ✅ MIT | ⭐⭐⭐ 中文社区最成熟，流式摄入长文本 |
| **llmwiki** (lucasastorian) | npm 包 | sources/ + wiki/(index.md) + log.md + .llmwiki/(SQLite) | `refresh --stale` | ✅ 脚注溯源 | **MCP server** `llmwiki serve` + SDK | ✅ 多 provider | ⭐⭐⭐ Agent 友好，MCP 开箱即用 |
| **nashsu/llm_wiki** | **Tauri v2 (Rust) + React 19** 桌面 App | raw/wiki/schema，**typed 子目录** | sha256 + 持久队列 + 崩溃恢复 | ✅ | 本地 HTTP API + MCP | ✅ 多 LLM，可选 LanceDB | ⭐⭐⭐⭐ **分类最精细**，有 GUI |
| **MehmetGoekce/llm-wiki** | Claude Code + **Logseq** | raw/ + wiki/ + SCHEMA.md | update 增量 | ✅ Logseq 自动反链 | Claude Code | ✅ | ⭐⭐⭐⭐ **8 命名空间 × 5 页面类型** 分类本体最成熟 |
| **llm-knowledge-base** (hoadoan1997) | **纯 Bash + Python 标准库** | raw/(inbox) + wiki/ + outputs/ + _brief.md | 标记已处理 | ✅ + Dataview | CLAUDE.md/AGENTS.md | ✅ MIT 零依赖 | ⭐⭐⭐ 最轻量，~400K 字阈值 |
| **wiki-llm** (Python) | Python + Pydantic v2 | 8 阶段管线 | **SHA-256 内容寻址 ID**（改名不断链） | ✅ [[wikilink]] | — | ✅ **BM25 而非向量** | ⭐⭐ 工程化最严谨 |
| **Hermes Agent llm-wiki skill** (Nous) | Agent skill | raw/ + wiki/(entities/concepts/comparisons/queries) + SCHEMA.md | frontmatter sha256 | ✅ 强制 ≥2 出链、孤儿检测 | Hermes agent | ✅ | ⭐⭐⭐ 分类 + lint 规则可直接借鉴 |
| **DAIR.AI demo** (dair-workshops) | 纯 Markdown + 编译 prompt | raw/ + wiki/ + derived/ | lint agent | ✅ 概念页串联论文 | — | ✅ | ⭐⭐⭐ 权威教程，最佳入门 |
| **Graphify** (Graphify-Labs) | tree-sitter + LLM | graph.html + GRAPH_REPORT.md + graph.json | `--update` | ✅ 可导出 Obsidian vault | **MCP** (query_graph/shortest_path) | ✅ Ollama | ⭐⭐ **偏代码图谱** |
| **Matryca Plumber** | Logseq AST 后端 | Logseq vault | 块级 Read-Modify-Write | ✅ | 守护进程 | ✅ | ⭐⭐ AST 块树 + X-Ray 35x 压缩 |
| **QMD** | MCP server | 任意 Markdown KB | — | — | **BM25+向量+HyDE+RRF** 重排 | ✅ | ⭐⭐ 纯检索增强，可后期叠加 |
| **PandaWiki** (长亭) | — | wiki | — | — | — | ✅ | ⭐ 国产，待深入 |
| **awesome-llm-knowledge-bases** (SingggggYee) | 精选清单 | — | — | — | — | — | ⭐⭐⭐ **生态索引**，值得收藏 |

### 2.2 分类方案参考（三家最值得借鉴）

**① nashsu/llm_wiki — typed 子目录（最清爽）**
```
wiki/ entities/ concepts/ sources/ queries/ synthesis/ comparisons/
```

**② MehmetGoekce/llm-wiki — schema 本体（最成熟）**
- 8 顶层命名空间：Business / Tech / Content / Projects / People / Learning / Reference / Careers
- 5 页面类型：Entity / Project / Knowledge / Feedback / Hub（每种有必填字段）
- lint 规则：孤儿检测、stale 检测（>90 天且 high confidence）、凭据泄露正则、交叉引用下限

**③ Hermes skill — 约束**
- 强制每页 ≥2 出链；编译时把孤儿页（0 入链）当缺陷报错

### 2.3 关键教训（直接塑造本设计）

1. **分类必须正交两轴**：主轴 = 页面类型（互斥、稳定），副轴 = 领域标签（多值、灵活）。只按领域建深目录树 = 分类地狱。
2. **稳定 ID 是增量编译与未来检索的基础**：sha256 内容寻址或稳定 slug，保证改名/重编译不断链、不破坏未来索引。
3. **lint 是必备而非可选**：孤儿卡、断链、stale、术语不一致都会随规模积累，需周期性 LLM lint。
4. **Agent 接口要前置考虑**：`INDEX.md` + 双链导航足以让 Agent 在甜点区规模内工作，无需向量。
5. **规模天花板真实存在**：几百篇以内纯双链足够，超出才上检索层。

### 2.4 信息源清单

见**附录 A**。

---

## 3. 设计决策（已锁定）

| # | 决策项 | 选定 | 理由 |
|---|--------|------|------|
| 1 | **编译器** | Claude Code 读 `AGENTS.md` 协议（无独立工具） | 用户已在 Claude Code；零成本启动；karpathy-llm-wiki 等最契合项目均此路线 |
| 2 | **人类查看器** | Obsidian（已有） | 图谱视图 + 反向链接 + Dataview 最成熟 |
| 3 | **原始来源优先级** | 网页 > 论文 > 代码 > 对话 > 视频 | 决定 `raw/` 子目录优先级与适配器开发顺序；视频预留 |
| 4 | **检索策略** | 先纯双链 | <400 篇无需向量；预留 Tier 0→3 升级路径 |
| 5 | **LLM** | 云 API | 编译器即 Claude Code 所用 API；sha256 增量 + 批量缓存控成本 |
| 6 | **仓库结构** | 双仓：产品 repo（根）+ 独立 vault repo | 代码与知识库独立干净互不干扰；vault 高频变动、代码低频，避免 submodule 的双提交负担（§4.4） |
| 7 | **CLAUDE.md 责任** | 根 = 项目宪法；`vault/` = 知识库规范 | 两类工作（开发 vs 编知识）各自一份规范；Claude Code 进子目录自动叠加 |
| 8 | **协议可移植性** | `vault/AGENTS.md` 真相源 + `vault/CLAUDE.md` `@AGENTS.md` 导入 | 需接入 Codex / openclaw 等多 agent（§9） |

---

## 4. 总体架构

### 4.1 核心设计原则（三条地基）

> **① `raw/` 只吃 Markdown；② `wiki/` 是唯一真相源；③ 所有"重功能"都是可插拔的适配器或只读派生层。**

这三条同时解决了视频预留与向量预留两个诉求（详见 §8）。

### 4.2 目录结构

```
my-llm-wiki/                              # ── 产品 repo（开发 llm-wiki 工具）
├── CLAUDE.md                             # 【项目开发宪法】构建/测试/开发规范
├── README.md                             # 项目说明（含双仓初始化指引）
├── .gitignore                            # 含 /vault/（见 §4.4）
├── docs/
│   └── design-draft.md                   # 本文档
├── src/                                  # 开发代码（技术栈待定，另行会话）
├── tests/                                # 随技术栈而定
│
└── vault/                                # ── 独立 git repo（产品 repo 忽略之；Obsidian 打开此目录）
    ├── .gitignore                        #   忽略 .search/ 等
    ├── CLAUDE.md                         # 【知识库管理规范】顶部 @AGENTS.md 导入协议
    ├── AGENTS.md                         # 【编译器协议·真相源】agent 无关，<200 行
    ├── raw/                              #   【原始层】只读，LLM 只读不改；按来源优先级
    │   ├── web/                          #     ① 网页（剪藏/简悦导出直放）
    │   ├── papers/                       #     ② 论文（PDF→文本适配器）
    │   ├── code/                         #     ③ 代码（源码/仓库摘要）
    │   ├── chats/                        #     ④ 对话沉淀
    │   └── videos/                       #     ⑤ 预留（只有接口契约，暂不实现）
    ├── wiki/                             #   【编译层】唯一真相源
    │   ├── INDEX.md                      #     总索引（按 type 分组，每次 ingest 更新）
    │   ├── log.md                        #     append-only 编译日志
    │   ├── SCHEMA.md                     #     卡片模板 + 8 类定义 + tags 词表 + 双链规则
    │   ├── entities/                     #     实体卡（人/组织/产品/工具/论文/项目）
    │   ├── concepts/                     #     概念卡（术语/原理/方法）
    │   ├── topics/                       #     主题枢纽页（hub，物化 tag，Dataview 维护）
    │   ├── comparisons/                  #     对比卡（X vs Y）
    │   ├── howtos/                       #     操作指南/最佳实践
    │   ├── decisions/                    #     决策记录（ADR 风格）
    │   ├── sources/                      #     原始文献摘要卡（反向链到 raw/）
    │   └── queries/                      #     FAQ（从反复提问中沉淀）
    ├── .scripts/                         #   vault 本地入口（调用产品二进制；脚本就绪前手工占位）
    │   ├── compile.sh                    #     增量编译入口（sha256 去重 → 调 LLM）
    │   ├── lint.sh                       #     孤儿/断链/stale/缺元数据检测
    │   ├── config.example                #     云 API 配置模板（model/key 走环境变量）
    │   └── adapters/                     #     端口适配器契约
    │       ├── web.md  paper.md  code.md  chat.md   # 现用
    │       └── video.md                  #     接口契约 stub（预留）
    └── .search/                          #   预留：未来向量/全文索引产物（gitignored）
        └── UPGRADE.md                    #     Tier 0→3 升级说明

> **路径约定**：本文档后续（§5–§10）出现的 `raw/` `wiki/` `.scripts/` `.search/` 路径均**相对于 vault 根**（即实际为 `vault/raw/...`）。卡片 frontmatter 的 `sources:` 字段同理为 vault 相对路径。
```

### 4.3 数据流

> 以下全部发生在 `vault/` 内（vault 是自包含的编译单元；路径见 §4.2 约定）。

```
raw/<type>/<id>.md  ──[adapter]──→  Markdown（统一入口）
        │
        ▼
   [编译器 Agent]  读 AGENTS.md 协议 + SCHEMA.md
        │  - sha256 增量：未变则跳过
        │  - 分析抽取 → 生成 1 张主卡 + 更新 5–15 张关联卡（标注矛盾）
        │  - 更新 INDEX.md + 追加 log.md
        ▼
   wiki/  （人类经 Obsidian 查阅；Agent 经 INDEX.md + 双链查询）
        │
        ▼ （未来，只读派生）
   .search/  向量/全文索引
```

### 4.4 双 repo 结构与初始化

本项目采用**双仓模式**：产品代码仓库（项目根 `my-llm-wiki/`）与知识库仓库（`vault/`）是两个**互相独立**的 git 仓库。

**为什么独立**：知识库（raw + wiki）是**高频变动**的个人内容，产品代码是**低频迭代**。若用 git submodule 耦合，每次 vault 提交都要回产品 repo 再 bump 一次指针——对笔记是纯负担。独立 repo + gitignore 让两者各自 commit / push、互不感知，最干净。

**两仓分工**：

| 仓库 | 内容 | 远端建议 |
|------|------|----------|
| 产品 repo（根 `my-llm-wiki/`） | `src/` `tests/` `docs/` 根 `CLAUDE.md` `README.md` | 公开或私有均可 |
| vault repo（`vault/`） | `raw/` `wiki/` `.scripts/` `.search/` `vault/CLAUDE.md` `AGENTS.md` | **私有**（个人知识） |

**关键 gitignore**：

产品 repo 根 `.gitignore`：
```gitignore
/vault/
```
（锚定根目录，避免误伤同名子目录。）

vault 自己的 `vault/.gitignore`：
```gitignore
.search/
```

**初始化**：
```bash
# ① 产品 repo（项目根）
cd my-llm-wiki
git init
echo "/vault/" >> .gitignore

# ② vault 独立 repo
cd vault
git init                       # 或：git clone <vault-private-remote> .
echo ".search/" >> .gitignore
```

**新机器两步 clone**（产品 repo 不携带 vault）：
```bash
git clone <product-remote> my-llm-wiki
cd my-llm-wiki
git clone <vault-private-remote> vault   # 落在被忽略的 /vault/ 位置
```

> Obsidian 直接把 `my-llm-wiki/vault/` 当作 vault 根打开即可；嵌套 `.git` + 外层 gitignore 是标准模式，无副作用。

---

## 5. 分类系统设计（核心）

### 5.1 三轴模型：type / aliases / tags

**关键认知**：这三者不是"三种分类方式"，而是三个不同维度的东西——结构 / 身份 / 语境。它们不打架，因为不在同一维度。

| 机制 | 本质 | 取值 | 物理体现 | 解决的问题 |
|------|------|------|----------|-----------|
| **type** | 这张卡是**什么种类的制品** | 单选、互斥 | **物理子目录** + 模板 | 结构分类 |
| **aliases** | 这张卡**还叫什么名字** | 列表（多别名） | 双链的**名字解析层** | 同概念多命名归一 |
| **tags** | 这张卡**属于哪些语境** | 多值、可嵌套 `domain/ai/rag` | **虚拟分类**（Obsidian 派生 + topic 页物化） | 主题/领域/状态多维归属 |

**三轴坐标系**——定位一张卡 = 三个坐标各取一值：

```
type（结构轴：在哪层货架）          ← 互斥，决定目录与模板
tags（语境轴：贴了哪些标签）        ← 多值，决定"和谁是一伙的"
aliases（身份轴：有哪些曾用名）     ← 让双链能命中
```

**为什么必须 type + tags 两轴（避免分类地狱）**：
- 只用目录（type 单轴）→ "RAG 的成本经济学"是 concept 还是 howto？一张卡被迫挤进一个抽屉。
- 只用 tags（tags 单轴）→ 没有 type 就没有模板约束，entity 卡该有的字段无从强制。
- **正交两轴 = 结构与语境解耦**：一张卡只有一个 type（形状固定），但可贴无数 tag（语境丰富）。

**aliases 不参与分类**：它是双链的"路由表"，让 `[[RAG]]` / `[[检索增强生成]]` / `[[Retrieval Augmented Generation]]` 坍缩成同一张卡。

### 5.2 type — 8 种卡片类型

| type | 含义 | 落盘目录 | 必填字段（除通用外） |
|------|------|----------|---------------------|
| `concept` | 抽象概念/术语/原理/方法 | `concepts/` | — |
| `entity` | 具体实体（人/组织/产品/工具/论文/项目） | `entities/` | `entity-type` |
| `source` | 原始文献摘要卡（反向链到 raw） | `sources/` | `sources`（必填，指向 raw） |
| `topic` | 主题枢纽页（某 tag 的物理化身，Dataview 维护） | `topics/` | `tag-of` |
| `comparison` | 对比分析（X vs Y） | `comparisons/` | `compares` |
| `howto` | 操作指南/教程/最佳实践 | `howtos/` | — |
| `decision` | 决策记录/权衡（ADR 风格） | `decisions/` | `status`（决定状态） |
| `query` | FAQ（从反复提问中沉淀） | `queries/` | `question` |

### 5.3 tags — 语境轴 + 起步词表

**起步最小集**（随用随长，不要前置设计满）：

```
domain/*      领域        domain/ai  domain/web-dev  domain/infra   ← 主力轴
status/*      生命周期    status/draft  status/stable  status/stale  ← lint 用
source/*      来源类型    source/paper  source/web  source/chat     ← 可选，与 raw/ 呼应
project/*     关联项目    project/my-llm-wiki                          ← 可选
```

**卫生原则**（写进 `SCHEMA.md` + lint 强制）：
1. 只允许嵌套命名空间（`domain/ai/rag`），禁止裸 tag（`rag`）——避免大小写/同义词爆炸。
2. tag 由 lint 巡检：检测 `domain/AI` vs `domain/ai`、`ai` vs `AI` 近重复。
3. aliases 与 tags 分工：别名 = 这张卡的其他名字；tag = 这张卡归属的语境。不混用。
4. 新增 tag 无需审批，但每季度 lint 报告复查是否合并/拆分。

### 5.4 aliases — 身份轴

用于双链模糊解析。示例：卡片 `compile-time-rag` 的 `aliases: [Compile-Time RAG, 编译期RAG, ctrag]` → 任何位置写 `[[ctrag]]` 都链到此卡。无此机制会导致同概念多张重复卡互不知情。

### 5.5 tags 的物理层实现（三层）

| 层 | 实现 | 维护成本 |
|----|------|----------|
| **① 逻辑层** | frontmatter `tags: [...]`（纯 YAML） | 手写一次 |
| **② Obsidian 自动派生** | 标签面板（层级树+计数）/ 图谱着色过滤 / `tag:#x` 搜索 / Dataview 查询 | **零维护**，自动扫描 |
| **③ tag 物化为页面** | `topics/<slug>.md` 枢纽页，用 Dataview 自动列出该 tag 下全部卡 | 一次性建页，内容自动 |

**第 ③ 层示意**——把 `domain/ai/rag` 物化成可双链的物理页面：

```markdown
// wiki/topics/ai-rag.md
---
type: topic
title: AI · RAG 主题
tags: [domain/ai/rag]
---
## 本主题卡片（Dataview 自动生成）
```dataview
LIST FROM #domain/ai/rag SORT status DESC
```
```

> `type: topic` 就是为这个准备的：它不是知识卡，而是某 tag 的物理化身 / 人类入口。

### 5.6 人类查找的七条路径（互补，不强迫一条）

| 心智模式 | "我想要…" | 入口 |
|---------|----------|------|
| 按类别浏览 | "看看我有哪些概念卡" | `INDEX.md`（按 type 分组） |
| 按主题浏览 | "AI 领域我都攒了啥" | 标签面板点 `domain/ai`，或 `topics/ai.md` 枢纽页 |
| 看关系 | "这个概念连着哪些" | 图谱视图 + 反向链接面板 |
| 关键词搜 | "讲 token 成本的那篇" | Obsidian 全文搜索 |
| 按标签筛 | "所有 status/stale 的卡" | 搜索 `tag:#status/stale` |
| 按曾用名找 | "那个叫 ctrag 的" | 搜 `ctrag` → aliases 命中 |
| Agent 帮找 | "帮我找讲 X 的卡" | Agent 读 `INDEX.md` + frontmatter tags 路由 |

七条路径共用同一份 `wiki/`，无重复数据。

---

## 6. 卡片模板（SCHEMA 契约）

```markdown
---
id: compile-time-rag                    # 稳定 slug，文件名即 id
type: concept                           # concept|entity|source|topic|comparison|howto|decision|query
title: 编译时 RAG
aliases: [Compile-Time RAG, 编译期RAG, ctrag]   # 双链模糊匹配
tags: [domain/ai/rag, domain/architecture]      # 语境（多值）
sources: [raw/papers/wasowski.md]       # 溯源到 raw（source 类型必填）
confidence: high                        # high|medium|low
status: stable                          # draft|stable|stale
created: 2026-07-12
updated: 2026-07-12
hash: <sha256-of-raw>                   # 增量编译用
---

# 编译时 RAG

<正文，用 [[llm-wiki]] [[karpathy]] 这类双链互链>

## 相关
- [[runtime-rag]]
```

---

## 7. 工作流

### 7.1 Ingest（增量编译）
1. 新文件入 `raw/<类型>/`（或经适配器转为 Markdown 入库）。
2. `.scripts/compile.sh` 算 sha256 → **未变则跳过**。
3. Agent 读原文 → 生成 1 张主卡 + 更新 5–15 张关联卡（标注矛盾）。
4. 更新 `INDEX.md` + 追加 `log.md`。

### 7.2 Lint
检测：孤儿卡（0 入链）、断链、缺 frontmatter、stale（>90 天且 confidence=high）、术语不一致、tag 近重复。报告或自动修。

### 7.3 Query
Agent 读 `INDEX.md` → 沿 `[[wikilinks]]` 导航（甜点区规模内无需向量）。人类经 Obsidian 七条路径（§5.6）。

---

## 8. 两个升级接缝（现在不做，预留可插拔）

### 8.1 视频摄入（端口 + 适配器模式）

**设计**：编译器内核**只读 Markdown**。任何异构来源先由前置适配器转成 `raw/<类型>/<id>.md`，编译器下游不变（hexagonal architecture）。

```
[网页]──web adapter────┐
[论文]──paper adapter──┤
[代码]──code adapter───┼──→ raw/<type>/<id>.md ──→ [编译器内核，永不改]
[对话]──chat adapter───┤
[视频]──video adapter──┘   ← stub，只定义接口
```

- 现在建：web / paper / code / chat 四个轻适配器。
- 视频只留**接口契约** `.scripts/adapters/video.md`：输入（URL/文件）、输出（`raw/videos/<id>.md` = 字幕 + 时间戳 + 元数据）、推荐实现（Whisper/funasr ASR，复用 chat adapter 模板）。日后接入时**编译器/lint/索引/Obsidian 一行不改**。

### 8.2 向量检索（Tier 0→3 阶梯）

**设计**：检索层永远**只读** `wiki/`，从不回写。双链导航与向量检索是两个并存的只读视图，叠在同一份真相源上。

```
Tier 0  纯双链（现在）
        Agent 读 INDEX.md → 沿 [[wikilinks]] 精读
        零索引 · 精度极高 · 召回靠显式链
──────────────────────────────────────────────
Tier 1  路由式向量（轻量）
        只对 INDEX.md + log.md（+ 可选 tags 索引）建索引
        作用 = 路由：告诉 Agent 去哪个区域找，再靠双链精读
        索引量极小 · 几乎免费 · 解决"INDEX 大到读不完"
──────────────────────────────────────────────
Tier 2  全量语义向量
        对 wiki/**/*.md 所有卡片建向量索引
        自然语言查询直接召回，不依赖双链路径
        需 embedding · 召回补盲
──────────────────────────────────────────────
Tier 3  混合重排（QMD 式）
        Tier 2 + RRF 重排 + 双链图扩展召回
        最强 · 最重
```

**向量检索的真正价值**：双链只连接"被显式连过"的卡；向量能发现"语义相关但从未互链"的卡。双链 = 高精度（显式策展），向量 = 高召回（补语义盲区）。两者互补，非替代。

**升级触发时机**：Tier 0→1 在 INDEX.md 大到 Agent 一次读不完时（约 200–300 篇）；Tier 1→2 在出现"明知有卡却翻不到"时。Tier 1 甚至可只用 SQLite **FTS5**（BM25，无向量）实现。

**预留桩**：`.search/` 目录（gitignored）+ 卡片稳定 slug + 结构化 frontmatter（保证未来索引稳定引用、embedding 质量高）——**升级时 wiki 一字不改**。

---

## 9. 协议可移植性（AGENTS.md 模式）

**目标**：一套协议，跨 Claude Code / Codex / openclaw / Cursor / VS Code Agent Mode 通用。

**方案**（均位于 `vault/` 内）：
```
vault/AGENTS.md     # 【唯一真相源】通用编译器协议，agent 无关，<200 行
vault/CLAUDE.md     # 顶部 @AGENTS.md 导入协议 + 知识库管理规范
```

- `vault/CLAUDE.md` 用 `@AGENTS.md` 导入语法（Claude Code 支持），无重复、不漂移；即便某 agent 不解析 `@` 导入，正文也明确指示"去读 AGENTS.md"。
- **根 `CLAUDE.md` 是另一回事**：它是产品代码的**开发宪法**（构建/测试/约定），与 vault 协议无关。Claude Code 进入 `vault/` 子目录时会自动叠加 `vault/CLAUDE.md`，两者天然分工、互不干扰。
- 不用软链接：Windows 11 上需开发者模式/管理员权限，且部分工具会把符号链接当异常文件。
- 协议正文三条去 Claude 化原则：

| 原则 | 不要写 | 要写 |
|------|--------|------|
| 主语中性 | "Claude Code 会…" | "**The agent** 会…" |
| 操作通用 | 依赖 Claude 专有 skill | 通用文件读写 + `.scripts/*.sh` |
| 能力分层 | 把 MCP 当必需 | 标为可选增强 |

**各 agent 加载情况**：

| Agent | 在 vault/ 内自动读 | 处理 |
|-------|--------|------|
| Claude Code | `vault/CLAUDE.md` | `@AGENTS.md` 导入 ✅ |
| Codex CLI | `vault/AGENTS.md` | 直接命中 ✅ |
| OpenCode / openclaw | `vault/AGENTS.md` | 直接命中 ✅ |
| Cursor | `cursor.rules` / `AGENTS.md`（新版） | 需要时加 `vault/cursor.rules` 指针 |
| VS Code Agent Mode | `vault/AGENTS.md` | 直接命中 ✅ |

---

## 10. 选型与落地路线图（待实施）

**选型结论**：Path A —— Claude Code 即编译器，`AGENTS.md` 协议驱动，Obsidian 查看，纯双链起步。日后若需带 GUI 成品，可上 nashsu/llm_wiki。

**实施步骤（另行确认后执行，本次不实施）**：

0. **建双仓**：产品 repo `git init`（`.gitignore` 加 `/vault/`）；`vault/` 内独立 `git init`（`.gitignore` 加 `.search/`）。见 §4.4。
1. **定 schema**：写 `vault/wiki/SCHEMA.md`（8 类定义 + 完整 frontmatter 模板 + tags 词表 + 双链/孤儿规则）。
2. **写协议与规范**：写 `vault/AGENTS.md`（agent 无关四段工作流）+ `vault/CLAUDE.md`（`@AGENTS.md` 导入 + 知识库管理规范）；另写根 `CLAUDE.md`（项目开发宪法）。
3. **建骨架**：`vault/` 下建 `wiki/INDEX.md`、`log.md`、`raw/{web,papers,code,chats,videos}/`、`wiki/<8 types>/`、`.scripts/{compile.sh,lint.sh,config.example,adapters/*.md}`、`.search/UPGRADE.md`；根建 `README.md`。
4. **手工吃 3–5 篇**：先不写自动化，手动 ingest 几篇典型来源，验证分类顺手、双链自然。
5. **写脚本**：`vault/.scripts/` 增量编译 + lint（技术栈待定，见另行会话；倾向零依赖）。
6. **挂 Obsidian**：打开 `vault/` 当查看器；装 Dataview 插件启用 topic 枢纽页。
7. **规模化后**：超 ~400 篇再考虑 Tier 1 检索层。

---

## 11. 待定 / 开放问题

- [ ] **tag 起步词表的 `domain/*` 具体领域**：需结合用户实际关注方向（AI/Web/基建/…）预置，建议实施时第一轮 ingest 后再定。
- [ ] **是否纳入 `confidence` 字段**：当前模板含 `confidence`，但与 `status` 有部分重叠，实施时可合并简化。
- [ ] **`entity-type` / `compares` 等类型专属字段**：8 种 type 的专属字段需在 SCHEMA.md 细化。
- [ ] **PandaWiki / Graphify 的深入评估**：本次调研未深扒源码，若来源偏代码场景可补充评估。
- [ ] **成本护栏的具体阈值**：sha256 增量 + 批量缓存已定方向，具体模型选择、单次 ingest 上限待实测。

---

## 附录 A：信息源清单

> 以下来源均为 2026 年活跃；本次调研经多源检索 + 抓取，部分论点未完成对抗式验证（工作流在 Verify 阶段中止），主体架构结论来自多源交叉印证，置信度高；个别项目技术栈细节实施前应以最新 README 为准。

**概念溯源**
- Karpathy 原始 gist — https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f
- Wasowski: Compile-Time RAG (Medium) — https://medium.com/@wasowski.jarek/rag-is-a-knowledge-interpreter-time-for-a-compiler-compile-time-rag-ad3c8cba66a1
- DAIR.AI: How to build an LLM knowledge base — https://academy.dair.ai/blog/how-to-build-an-llm-knowledge-base
- Atlan: LLM Wiki vs RAG — https://atlan.com/know/llm-wiki-vs-rag-knowledge-base/
- MindStudio: 编译器类比 — https://www.mindstudio.ai/blog/karpathy-llm-knowledge-base-architecture-compiler-analogy
- Verdent: LLM KB for coding agents — https://www.verdent.ai/guides/llm-knowledge-base-coding-agents
- TowardsAI: 两次实现对比 — https://pub.towardsai.net/i-built-karpathys-llm-wiki-twice-once-as-code-once-as-a-md-heres-what-each-one-gives-up-08b31170999a

**具体项目**
- nashsu/llm_wiki (Tauri 桌面 App) — https://github.com/nashsu/llm_wiki/blob/main/README_CN.md
- MehmetGoekce: Claude Code + Logseq 实现 — https://mehmetgoekce.substack.com/p/i-built-karpathys-llm-wiki-with-claude
- simpread-karpathy-llm-wiki-compiler — https://github.com/Kenshin/simpread-karpathy-llm-wiki-compiler
- karpathy-llm-wiki (Astro-Han) — https://github.com/Astro-Han/karpathy-llm-wiki
- llmwiki (lucasastorian) — https://github.com/lucasastorian/llmwiki
- llm-wiki-compiler (atomicstrata) — https://github.com/atomicstrata/llm-wiki-compiler
- Graphify — https://github.com/Graphify-Labs/graphify
- llm-knowledge-base (hoadoan1997) — https://github.com/hoadoan1997/llm-knowledge-base
- Hermes Agent llm-wiki skill — https://hermes-agent.nousresearch.com/docs/user-guide/skills/bundled/research/research-llm-wiki
- awesome-llm-knowledge-bases（生态索引） — https://github.com/SingggggYee/awesome-llm-knowledge-bases
- PandaWiki (长亭) — https://github.com/chaitin/PandaWiki

---

*文档结束。下一步：用户确认后进入实施（§10）。*
