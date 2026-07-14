---
title: "(CLIPPED) Chunking Strategies for RAG"
source_url: https://example.com/blog/chunking-strategies-rag
source_type: web
retrieved_on: 2026-07-14
note: "本文件模拟一份「未清洗的网页剪藏」——含导航/面包屑/广告/分享按钮/相关推荐/页脚 cookie 声明等 junk，正文埋在中间。S1 场景里 agent（我）演示清洗：去 junk、抽正文，产出干净的 raw/web/<id>.md。"
---

[Home](/) > [Blog](/blog) > [AI](/blog/ai) > Chunking Strategies for RAG

# Chunking Strategies for RAG

[Subscribe](/subscribe) | [Twitter](https://twitter.com) | [RSS](/rss.xml)

> 📢 **广告**：用我们的云端向量数据库！免费试用 14 天 → [立即注册](/signup)（这是广告 junk，清洗时删）

<share-buttons>
[tweet](#) [linkedin](#) [facebook](#) [email](#)
</share-buttons>

## 正文从这里开始

检索增强生成（RAG）的效果，很大程度取决于**切片（chunking）**策略——把文档切成多大、怎么切，直接决定检索能否命中相关片段。

### 固定大小切片

最简单：按固定 token 数（如 512）滑动窗口切片，带重叠（如 50 token）防切断句子。缺点：可能把一个完整论点切成两半。

### 语义切片

按段落/标题/语义边界切，保每个 chunk 语义完整。质量高，但需解析文档结构。

### 递归切片

先按大结构（章/节）切，超长再按段落，再按句子——层层下钻，兼顾结构与上限。

### 与 Contextual Retrieval 配合

给每个 chunk 前置一段针对该 chunk 的上下文（见 [[anthropic-contextual-retrieval]]），检索准确率显著提升。

## 结论

无银弹：短 chunk 精确但缺上下文，长 chunk 上下文足但噪声多。实践上**语义切片 + 适当重叠 + context 前置**是当前较稳的组合。

---

### 相关推荐（junk，清洗时删）

- 你可能喜欢：[10 个 LLM 技巧](/blog/10-llm-tips)
- 热门：[向量数据库横评](/blog/vector-db-comparison)

---

#### 评论 (3)

- 用户A：写得好！
- 用户B：求代码示例
- 用户C：mark

---

[关于我们](/about) | [隐私政策](/privacy) | [条款](/terms) | [Cookie 设置](/cookie)

© 2026 Example Blog. 保留所有权利。本站使用 cookie 改善体验，继续浏览即同意。🚫 本行及以下均为页脚/法律 junk，清洗时删。

> 下方「相关推荐 / 评论 / 页脚 / cookie 声明」全是网页 chrome，与正文无关。干净 raw 应只保留：标题 + 正文小节（固定/语义/递归切片 + 与 Contextual Retrieval 配合 + 结论）。
