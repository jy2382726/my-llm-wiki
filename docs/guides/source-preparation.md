# 源数据准备手册（raw ingestion 前置）

> 如何为 my-llm-wiki 知识库准备 raw 源数据——从网络 / 本地材料到 `vault/raw/<type>/<id>.md` 的完整流程。
>
> **适用**：T4 手工 ingest 验证门 + adapter 充实前的所有手工 ingest。
> **关联**：spec [§4.3](../superpowers/specs/2026-07-12-llm-wiki-design.md)（数据流 + adapter）、[`vault/wiki/SCHEMA.md`](../../vault/wiki/SCHEMA.md) §6（卡片契约）、[`vault/AGENTS.md`](../../vault/AGENTS.md)（编译器协议）、[实施计划 Task 4](../superpowers/plans/2026-07-12-implementation-plan.md)。

---

## 0. 背景与定位

**raw 是编译器的输入**（中间产物）。数据流：

```
异构来源（网页/论文/代码/对话）
   │  adapter（T5 充实）或 本手册的手工流程
   ▼
vault/raw/<type>/<id>.md      ← 本手册的产物
   │  编译器（the agent 读 AGENTS.md + SCHEMA.md）
   ▼
vault/wiki/<type>/<slug>.md   ← 卡片（最终产物）
```

本手册覆盖 **adapter 充实前**的手工准备（T4 验证门 + 首轮 ingest）。adapter 自动化（Phase II，T5+）后，可抓取类型由 adapter 接管，但手工流程仍是补充（adapter 处理不了的源、需判断的清洗仍手工）。

**铁律：raw 一经入库，字节固定**（sha256 锁定，编译出的卡 `hash` 字段据此核验，M1）。入库后勿再改内容。

---

## 1. 四步流程总览

| 步骤 | 做什么 | 关键判据 |
|---|---|---|
| **① 选源** | 定主题 + 每类挑真实源 | 真实 / 权威 / 可抓 / 主题相关 |
| **② 抓取** | 拉源全文 | 工具按源类型选 |
| **③ 清洗** | 去 chrome + 保留精华 | 留正文 + 来源元数据 |
| **④ 落 raw** | frontmatter + markdown 存盘 | 落 `vault/raw/<type>/<id>.md` |

---

## 2. ① 选源

### 主题选择

选**一个主题领域**，让多篇源围绕它——便于编译出的卡互相双链（M3 要求每卡 ≥2 出链）。

- ❌ 反例：4 篇互不相干 → 双链建不起来，验不出协议。
- ✅ 正例：4 篇都讲 RAG → concept / source / howto / query 卡能互相 `[[链接]]`，还能衍生 comparison 卡。

### 四类覆盖（硬要求 R4）

`web` / `paper` / `code` / `chat` **各 ≥1**（`video` 非目标，不要求）。每类选真实、权威、可抓的源：

| type | 推荐来源 | 优选 |
|---|---|---|
| **web** | 博客 / 文档 / 技术文章 | 官方工程博客（如 Anthropic/OpenAI） |
| **paper** | arXiv / 会议论文 | 奠基论文或权威综述 |
| **code** | 知名仓库的 README / 示例 | 官方 repo（如 huggingface/xxx） |
| **chat** | 公开讨论 / AI 对话导出 | HN / Reddit Q&A / Stack Overflow，或自己的 AI 对话 |

### 选源判据

- **真实有用**：用你真想入库的内容，非编造测试数据——真实场景才验得出协议可靠性。
- **内容足够**：能编出 ≥1 张有标题 + 实质内容的卡（一两句话的源编不出合格卡）。
- **主题相关**：便于双链 + 分类测试。
- **可抓取**：URL 公开可达。

### 工具：WebSearch

用 WebSearch 找候选 URL（每类一个 query）。多个 query 可**并行**（一次发多个 WebSearch 调用，加快）。

---

## 3. ② 抓取

### 工具选择（按源类型）

| 源类型 | 工具 | 说明 |
|---|---|---|
| 普通网页（博客 / 文章 / arXiv abs） | `mcp__web-reader__webReader` | 抓渲染后 markdown |
| GitHub 文件（README / 源码） | `mcp__zread__read_file` | 读 raw 文件，比 webReader 干净（无 GitHub chrome） |
| 论文 PDF | **抓 arXiv abs 页**（HTML） | PDF 抓取质量差；abstract 页含摘要 + 元数据，足够编 source 卡 |
| 讨论（HN / Reddit） | `webReader` | 抓帖子 + 评论树 |

### webReader 参数

```
url=<目标>, return_format="markdown", retain_images=false（去图省 token）, timeout=30（慢站）
```

返回 JSON：`title` + `content` + `metadata`。取 `content`。

### 抓取质量注意

- webReader 抓的是渲染后 HTML→markdown，**含导航/广告/metadata chrome**——需后续清洗。
- GitHub blob 页 webReader 抓含 GitHub chrome——**用 zread read_file 读 raw 更干净**。
- PDF 难抓全文——抓 arXiv abs 页（含 abstract + 作者 + 元数据）足够。

---

## 4. ③ 清洗

### 通用原则

- **去**：导航 / 广告 / footer / sidebar、metadata chrome（og:title 等）、图片占位 `![...](...)`、JS / 样式。
- **留**：正文段落、标题层级、代码块、关键数字 / 结论、列表 / 表格。
- **加**：来源元数据（URL / 作者 / 年份 / venue）。

### 每类源的清洗要点

#### web（博客 / 文章）
- 去 `![Image](…)` 占位、去页面 chrome。
- 保留正文段落 + 数字 + 代码示例（如 prompt 模板、命令）。
- 元数据：URL + 作者 + 发布日期。

#### paper（论文）
- **只留 abstract + 元数据**（作者 / venue / arxiv id / 年份），不抓全文 PDF。
- abstract 足够编 source 卡；全文留 arXiv 链接追溯。
- 元数据：`authors` 列表 + `venue` + `arxiv_id` + `published`。

#### code（代码文档 / 示例）
- 去 `{eval-rst}` 等文档工具指令、去图片。
- 保留：原理叙述 + 代码块（**标语言**）+ 示例输出。
- 元数据：`repo` + `source_url` + `language`。

#### chat（对话 / 讨论）
- 多轮讨论**精选代表性观点**（去寒暄 / 噪声 / 重复）。
- 保留**多视角碰撞**（正反方 / 不同角度）——这种碰撞适合编 query / decision 卡。
- 转成评论列表（`## 评论 N：主题` + 内容；回复用 `> 引用`）。
- 元数据：`forum` + `source_url`。

### 清洗判据

- 够编译出 ≥1 张合格卡（有标题 + 实质内容）。
- 不丢关键信息（数字 / 结论 / 代码 / 正反观点）。
- 去纯 chrome（导航 / 广告 / 占位图）。

---

## 5. ④ 落 raw

### 文件路径

```
vault/raw/<type>/<id>.md
```

- `<type>` ∈ {web, paper, code, chat}（video 非目标）。
- `<id>`：描述性英文 kebab-case，如 `anthropic-contextual-retrieval`、`lewis-rag-2020`。

### 文件格式（轻量 frontmatter + 正文）

```markdown
---
title: "<原标题>"
source_url: <完整 URL>
source_type: <web|paper|code|chat>
retrieved_on: <抓取日期 YYYY-MM-DD>
# 按类型选填：
author: <web 单作者>
authors: [<paper 作者列表>]
published: <YYYY-MM 或 YYYY>
venue: <会议/期刊>          # paper
arxiv_id: "<id>"            # paper
repo: <owner/repo>          # code
language: <Python|...>      # code
forum: <Hacker News|...>    # chat
---

# <标题>

> 来源说明（一句话）。

<清洗后正文>
```

### frontmatter 字段说明

- **必填**：`title`、`source_url`、`source_type`、`retrieved_on`。
- **按类型选填**：web→`author`/`published`；paper→`authors`/`venue`/`arxiv_id`/`published`；code→`repo`/`language`；chat→`forum`。
- `retrieved_on`：抓取日期（网络内容可能过时，记抓取时间便于日后复查）。
- 这是**手工版 frontmatter**（adapter 充实前的约定）。T5 adapter 自动生成时格式可能演进，但**已入库 raw 的 hash 已锁、不改**。

---

## 6. 入库 + hash

### commit（vault 仓）

```bash
git -C vault add raw/ && git -C vault commit -m "feat: <主题> 测试源（<type> 各 1）"
```

raw 是知识库内容，入库（committed）。

### sha256（M1 核验用）

```bash
sha256sum raw/<type>/<id>.md
```

编译出的 wiki 主卡 `hash` 字段 = 对应 raw 的 sha256（堵手填假值，M1 机械核：`hash == sha256(raw)`）。

**raw 入库后勿改字节**——改了 hash 变，已编卡的 `hash` 失配，M1 fail。

---

## 7. 注意事项

### 版权

- 网络抓取的 raw **有版权**（博客 / 论文 / 代码 / 讨论）。
- **仅作个人知识库用途**；编译成 wiki 卡（提炼）后，raw 可留作来源追溯，**不要公开分发 raw 原文**。
- 优先抓公开 / 开源内容（arXiv / GitHub README / 官方博客）。

### hash 稳定性（跨平台）

- Windows git `autocrlf` 可能把 LF→CRLF，改变文件字节 → sha256 变。
- 本地编译一致（只要文件不改 + 不重 checkout）。
- 跨平台协作时需 `.gitattributes` 锁 LF（非当前范围，spec 未要求）。

### adapter 充实衔接

- 本手册是 adapter 充实前的**手工流程**（T4 验证门）。
- T5 后 adapter 自动化可抓取类型（web/paper/code/chat）的抓取 + 清洗，raw 生成由 adapter 接管。
- 但手工流程仍是补充：adapter 处理不了的源（需登录 / JS 渲染 / 需判断的清洗）仍走本手册。

---

## 8. 示例（RAG 主题 4 篇，commit `6461c0a`）

围绕「RAG / 检索增强生成」主题选的 4 篇，互相能双链：

| type | 文件 | 来源 | sha256（前 12） |
|---|---|---|---|
| web | `raw/web/anthropic-contextual-retrieval.md` | [Anthropic Engineering](https://www.anthropic.com/engineering/contextual-retrieval) | `561b30dcc1f9` |
| paper | `raw/paper/lewis-rag-2020.md` | [arXiv:2005.11401](https://arxiv.org/abs/2005.11401) | `db7c44f95499` |
| code | `raw/code/sentence-transformers-semantic-search.md` | [huggingface/sentence-transformers](https://github.com/huggingface/sentence-transformers) | `8d528133608e` |
| chat | `raw/chat/hn-rag-future-of-llms.md` | [HN 40034972](https://news.ycombinator.com/item?id=40034972) | `95d60bfe3769` |

预期编译产物（双链网络）：

```
concept: RAG / 检索增强生成（统领概念）
├── source: Lewis 2020 RAG 论文（奠基）
├── source: Anthropic Contextual Retrieval（改进方法）
├── concept: semantic search / embedding（技术基础，from code）
├── howto: semantic search 实现（from code）
├── concept: BM25 / reranking（from web）
└── query: RAG 是 LLM 的未来吗？（from chat）
```

---

## 附录：工具速查

| 工具 | 用途 |
|---|---|
| `WebSearch` | 找候选 URL（每类一个 query，可并行） |
| `mcp__web-reader__webReader` | 抓网页 → markdown（retain_images=false 省图） |
| `mcp__zread__read_file` | 读 GitHub repo 文件（raw，无 chrome） |
| `sha256sum` | 算 raw 的 hash（填 wiki 卡 `hash` 字段，M1 核验） |
| `Write` | 落 raw 文件 |
| `git -C vault add/commit` | raw 入库 |

---

*手册结束。流程改进或新源类型（如 adapter 充实后的自动化衔接）按需更新本文档。*
