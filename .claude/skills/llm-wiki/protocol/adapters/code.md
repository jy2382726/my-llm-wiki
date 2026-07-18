# adapter: code

> **契约桩（T3 骨架）**。描述代码来源（源文件 / 仓库片段 / 模块）→ `raw/code/<id>.md` 的转换契约。由 the agent 按本契约执行（Claude Code 原生可读代码），Python 仅做确定性后处理。spec §4.3。
>
> 本文件钉死**产出结构契约**（复现性约束，spec §4.3）。代码模式抽取 / 示例选取细节属 T4 充实范围。

## 输入

- 单文件源码 / 仓库片段 / 模块说明。
- 语言：随实际（Python / TS / Rust / ...）；语言标签入 frontmatter tag。

## 转换流程

```text
源文件 / 代码片段
   │  ① the agent 抽模式 / 抽象（按本契约）
   ▼
raw/code/<id>.md          # 中间产物：代码块 + 模式说明 markdown
   │  ② 编译器（the agent 按 AGENTS.md）编成 wiki 卡
   ▼
wiki/concepts/<id>.md     # 主产物（默认）：concept 型（代码模式 / 抽象）
wiki/howtos/<id>.md       # 次选：howto 型（操作指南 / 用法）
```

## type 选型

| 内容性质 | type | 专属字段 |
|----------|------|----------|
| 代码模式 / 抽象 / 原理（如某设计模式的实现套路） | `concept` | 无（SCHEMA §6.1） |
| 操作指南 / 用法教程 / 最佳实践 | `howto` | 无（SCHEMA §6.6） |

> 由 the agent 按内容性质选；一篇 raw 默认产 1 主卡。

## 最终 wiki 卡 frontmatter 契约（concept 型示例，SCHEMA §6.1）

~~~markdown
---
id: <slug>
type: concept                       # 或 howto（按内容）
title: <模式 / 指南标题>
aliases: [...]
tags: [...]                         # 3–8 个，含 domain/code/<lang> 命名空间
status: stable
confidence: <high|medium|low>       # 主流实践=high；特定场景=medium
created: YYYY-MM-DD
updated: YYYY-MM-DD
hash: <sha256-of-primary-raw>
---

# <标题>

<模式说明 / 摘要 ≤200 字>

## 示例
```<lang>
<代码片段>
```

## 相关
- [[...]]
~~~

## 占位默认（复现性约束 · spec §4.3）

| 项 | 默认规则 |
|----|----------|
| 标题来源 | 首个注释 docstring / `<h1>`；无则模式一句话概括 |
| 摘要长度 | ≤200 字 |
| tag 数量 | 3–8 个（建议含 `domain/code/<lang>`） |
| frontmatter 必填 | SCHEMA §5 通用 10 字段（concept / howto 均无专属字段） |
| slug 来源 | 模式英文名 → kebab-case |

## TODO(T4-充实)

- [ ] 代码块保留规则（保留关键片段 vs 仅引用路径）
- [ ] 语言标签命名空间约定（`domain/code/python` 等）
- [ ] concept vs howto 触发判据细化
