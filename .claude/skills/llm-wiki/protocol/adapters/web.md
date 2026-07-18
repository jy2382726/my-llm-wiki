# adapter: web

> **契约桩（T3 骨架）**。描述网页来源 → `raw/web/<id>.md` 的转换契约。由 the agent 按本契约执行（Claude Code 原生 WebFetch / 手工剪藏），Python 仅做确定性后处理（markdown 清洗 / frontmatter 注入）。spec §4.3。
>
> 本文件钉死**产出结构契约**（复现性约束，spec §4.3），把跨 agent 的 LLM 输出方差框在结构层。抓取 / 清洗细节属 T4 充实范围（首篇 web ingest 时按实际补）。

## 输入

- 网页 URL 或本地剪存的 HTML / Markdown。
- **能力边界（spec §4.3）**：不自动抓 JS 渲染页——靠手工剪藏入库 + 后处理清洗。自动抓任意网页属非目标。

## 转换流程

```text
URL / HTML 剪存
   │  ① the agent 抓取 / 解析（按本契约）
   ▼
raw/web/<id>.md          # 中间产物：清洗后 markdown + 来源元数据 frontmatter
   │  ② 编译器（the agent 按 AGENTS.md）编成 wiki 卡
   ▼
wiki/sources/<id>.md     # 最终产物：source 型卡
```

## 最终 wiki 卡 frontmatter 契约（source 型，SCHEMA §6.3）

~~~markdown
---
id: <slug>                          # [a-z0-9-]，SCHEMA §4.1
type: source                        # web 来源默认产 source 卡
title: <首个 <h1> 或 <title>>
aliases: [...]
tags: [...]                         # 3–8 个，嵌套命名空间（SCHEMA §3）
sources: [raw/web/<id>.md]          # 必填（source 型专属，SCHEMA §6.3）
status: stable                      # draft|stable|stale
confidence: <high|medium|low>       # the agent 按证据赋（AGENTS §4）
created: YYYY-MM-DD
updated: YYYY-MM-DD
hash: <sha256-of-primary-raw>
---

# <标题>

<摘要 ≤200 字>

## 原文链接
<url>

## 相关
- [[...]]
~~~

## 占位默认（复现性约束 · spec §4.3）

| 项 | 默认规则 |
|----|----------|
| 标题来源 | 首个 `<h1>`；无则 `<title>` |
| 摘要长度 | ≤200 字（中文计字符） |
| tag 数量 | 3–8 个（嵌套命名空间，禁裸 tag，SCHEMA §3） |
| frontmatter 必填 | SCHEMA §5 通用 10 字段 + `sources`（source 型专属） |
| slug 来源 | title → 英文 kebab-case（中文概念走 aliases，SCHEMA §4.1） |

**`sources` vs `## 原文链接` 区别**：frontmatter `sources: [raw/web/<id>.md]` 是**内部 raw 路径**（机械用：hash 比对 / manifest 追溯，编译器读）；正文 `## 原文链接` 下的 URL 是**外部原文链接**（人读：溯源源网页）。两者不混。

## 清洗规则（BL-3 充实，原 T4-充实）

**web-reader 输出含 chrome，agent 落 raw/web/ 前按此清洗**：

- **去**：站点导航 / 面包屑 / sidebar、"分享/收藏/订阅"按钮、评论区（除非是 chat 型讨论）、广告位、cookie 提示、页脚 copyright、"上一篇/下一篇"、og:* / twitter:* meta 残留、图片占位 `![alt](...)`（除非图是内容核心）。
- **留**：标题层级（h1-h3）、正文段落、代码块（**标语言**）、关键数字 / 结论、列表 / 表格、作者 / 发布日期（落 frontmatter）。
- **标题来源**：首个 `<h1>`；无则 `<title>`。
- **摘要**：≤200 字（中文计字符），纯文本不含 `[[ ]]`。
- **元数据**：URL（落正文 `## 原文链接`）+ author + published（落 frontmatter）。
- **JS 重渲染页**：web-reader 抓不全 → 回退手工剪藏（不引入 headless browser）。
