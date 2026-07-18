# adapter: chat

> **契约桩（T3 骨架）**。描述对话日志（ChatGPT / Claude 导出 JSONL / Markdown 对话）→ `raw/chat/<id>.md` 的转换契约。由 the agent 按本契约执行，Python 仅做确定性后处理。spec §4.3。
>
> 本文件钉死**产出结构契约**（复现性约束，spec §4.3）。对话清洗 / Q&A 抽取细节属 T4 充实范围。

## 输入

- 对话导出（JSONL / Markdown / 纯文本）。
- 多轮对话；可含 tool call / 代码块 / 引用。

## 转换流程

```text
对话日志
   │  ① the agent 抽 Q&A / 决策 / 概念（按本契约）
   ▼
raw/chat/<id>.md          # 中间产物：清洗后对话 markdown + 主题 frontmatter
   │  ② 编译器（the agent 按 AGENTS.md）编成 wiki 卡
   ▼
wiki/queries/<id>.md      # 主产物（默认）：query 型（FAQ 沉淀）
wiki/decisions/<id>.md    # 次选：decision 型（决策记录）
wiki/concepts/<id>.md     # 次选：concept 型（概念澄清）
```

## type 选型

| 内容性质 | type | 专属字段 |
|----------|------|----------|
| 反复提问沉淀的 FAQ | `query` | `question`（FAQ 问题文本，SCHEMA §6.8） |
| 对话中达成的决策 / 权衡 | `decision` | `decision-status`（SCHEMA §6.7 + 附录 C4） |
| 概念澄清 / 解释 | `concept` | 无（SCHEMA §6.1） |

> 由 the agent 按内容性质选；一篇 raw 默认产 1 主卡。

## 最终 wiki 卡 frontmatter 契约（query 型示例，SCHEMA §6.8）

~~~markdown
---
id: <slug>
type: query                         # 或 decision / concept（按内容）
title: <问题 / 决策标题>
aliases: [...]
tags: [...]                         # 3–8 个
question: "<FAQ 问题原文>"           # query 型专属（SCHEMA §6.8）
status: stable
confidence: <high|medium|low>       # 对话结论有据=high；推测=low
created: YYYY-MM-DD
updated: YYYY-MM-DD
hash: <sha256-of-primary-raw>
---

# <标题>

<回答 / 摘要 ≤200 字>

## 相关
- [[...]]
~~~

## 占位默认（复现性约束 · spec §4.3）

| 项 | 默认规则 |
|----|----------|
| 标题来源 | 用户首条提问 / 决策一句话概括 |
| 摘要长度 | ≤200 字 |
| tag 数量 | 3–8 个 |
| frontmatter 必填 | SCHEMA §5 通用 10 字段 + 该 type 专属（`question` / `decision-status`） |
| slug 来源 | 问题关键词 → kebab-case（如 `what-is-compile-time-rag`） |

**slug 长度建议**：≤6 段 / ≤40 字符；超长时精简（如 `is-rag-the-future-of-llms` 7 段偏长，可缩为 `rag-future-of-llms`），原标题进 `aliases`。

## TODO(T4-充实)

- [ ] 对话清洗规则（去寒暄 / 去工具噪声 / 保留结论）
- [ ] 多轮对话 → 单 FAQ 的合并规则
- [ ] query / decision / concept 触发判据细化
