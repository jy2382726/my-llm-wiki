# adapter: paper

> **契约桩（T3 骨架）**。描述论文（PDF / arXiv / HTML 全文）→ `raw/paper/<id>.md` 的转换契约。由 the agent 按本契约执行（Claude Code 原生可读 PDF），Python 仅做确定性后处理。spec §4.3。
>
> 本文件钉死**产出结构契约**（复现性约束，spec §4.3）。PDF 解析 / 元数据抽取细节属 T4 充实范围。

## 输入

- PDF 论文 / arXiv 预印本 / 会议论文 HTML 全文。
- 元数据：标题、作者、年份、venue（DOI / arXiv ID）。

## 转换流程

```text
PDF / 论文 HTML
   │  ① the agent 抽全文 + 元数据（按本契约）
   ▼
raw/paper/<id>.md         # 中间产物：全文 markdown + 元数据 frontmatter
   │  ② 编译器（the agent 按 AGENTS.md）编成 wiki 卡
   ▼
wiki/sources/<id>.md      # 主产物：source 型卡（摘要唯一放此）
wiki/entities/<id>.md     # 可选：entity(paper) 卡（被多卡引用为实体时，§15）
```

## 论文 source vs entity 不重复原则（SCHEMA §15 / 附录 C5）

一篇论文按主要角色分两张卡，**摘要唯一放 `source` 卡**：

| 角色 | 卡型 | 内容 |
|------|------|------|
| 主要作为**输入来源** | `source` | 完整摘要 + `sources: [raw/paper/<id>.md]` |
| 被多卡引用为**实体** | `entity`（`entity-type: paper`） | **不放摘要**；只放 `primary-source: [[<source-slug>]]` 反链 + 元数据（作者 / 年份 / venue） |

两卡可并存；链接方向：entity → source（单向，Obsidian 反链自动补另一向）。

## 最终 wiki 卡 frontmatter 契约

### 主产物：source 型（SCHEMA §6.3）

~~~markdown
---
id: <slug>
type: source
title: <论文标题>
aliases: [<简称>, <arXiv id>]
tags: [...]                         # 3–8 个
sources: [raw/paper/<id>.md]        # 必填
status: stable
confidence: <high|medium|low>       # 学界定论=high；单一预印本=medium
created: YYYY-MM-DD
updated: YYYY-MM-DD
hash: <sha256-of-primary-raw>
---

# <论文标题>

<摘要 ≤200 字>

## 元数据
- 作者: ...
- 年份: ...
- venue: ...

## 相关
- [[...]]
~~~

### 可选：entity(paper) 型（SCHEMA §6.2 + §15）

~~~markdown
---
id: <slug>
type: entity
title: <论文标题>
aliases: [...]
tags: [...]
entity-type: paper                  # 枚举（SCHEMA §2）
primary-source: "[[<source-slug>]]" # 单向反链，不放摘要
authors: [...]
year: YYYY
venue: "..."
status: stable
confidence: <high|medium|low>
created: YYYY-MM-DD
updated: YYYY-MM-DD
hash: ""
---
~~~

## 占位默认（复现性约束 · spec §4.3）

| 项 | 默认规则 |
|----|----------|
| 标题来源 | 论文首页 `<h1>` / PDF metadata title；无则首个正文标题 |
| 摘要长度 | ≤200 字（摘要唯一放 source 卡，§15） |
| tag 数量 | 3–8 个 |
| frontmatter 必填 | SCHEMA §5 通用 10 字段 + `sources`（source）/ `entity-type`+`primary-source`（entity·paper） |
| slug 来源 | 第一作者姓 + 关键词（如 `vaswani-attention-2017`） |

**`sources` vs 外部链接区别**：frontmatter `sources: [raw/paper/<id>.md]` 是**内部 raw 路径**（机械用）；论文外部链接（arXiv / DOI / venue URL）放正文 `## 元数据` 或 `## 原文链接` 段（人读追溯）。两者不混。

## TODO(T4-充实)

- [ ] PDF → markdown 抽取工具选型（Claude Code 原生 vs 外部）
- [ ] 作者 / 年份 / venue 元数据抽取规则
- [ ] source vs entity 触发判据（何时只建 source、何时双建）
