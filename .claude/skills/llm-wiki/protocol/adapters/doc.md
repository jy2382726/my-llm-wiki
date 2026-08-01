# adapter: doc

> **契约桩（BL-3）**。描述本地办公文档（Word/Excel/PPT/PDF 报告/本地笔记）+ 通用兜底 → `raw/doc/<id>.md` 的转换契约。ingest_front 归一化（Office→markitdown、PDF/图片→MinerU）产出中间 md；agent 按本契约去 chrome + 提元数据后落 raw。
>
> `doc` 兼两职：本地办公文档主类 + agent 分不清 type 时的通用兜底（SCHEMA §2.5）。

## 输入

- Office（docx/xlsx/pptx）：ingest_front 经 markitdown CLI 转 md。
- PDF 报告 / 图片：ingest_front 经 MinerU 在线转 md（`INGEST_PDF_BACKEND=mineru`，默认）。
- markitdown 输出含 chrome（页眉页脚 / 目录 / 修订标记 / 批注），需 agent 清洗。

## 转换流程

```text
本地文件（.docx/.xlsx/.pptx/.pdf/图片）
   │  ① ingest_front 归一化（markitdown / MinerU）→ .ingest-in/<id>.md
   ▼
agent 按 doc.md 去 chrome + 提元数据
   │  ② Write raw/doc/<id>.md
   ▼
（编卡：card type 按内容性质定，常 source/concept；非锁死）
```

## raw frontmatter（落 `raw/doc/<id>.md`）

~~~markdown
---
title: "<原标题或文件名>"
source_type: doc
source_path: <原始文件名>
converted_via: <markitdown|mineru-online>
retrieved_on: <YYYY-MM-DD>
---
# <标题>
<清洗后正文>
~~~

## markitdown 输出 chrome 清洗要点（Office）

- **去**：页眉/页脚、自动生成的目录、修订标记（accept all changes 后再转）、批注、空标题。
- **docx 嵌套表格被拍平**（markitdown #1248）：agent 如发现表格断列，回看原文件或标 `quality_note`。
- **pptx 图内文字不抽**（#1125）：SmartArt/图表内文字丢失，如关键需回看原图。
- **xlsx**：取计算值（实施时验 markitdown 行为；非计算值则接受降级）。

## 编卡指引

- document 类 raw 常编 `source`（若作输入来源）或 `concept`（若讲方法/原理）；按内容定。
- 兜底落 doc 的（agent 分不清 type）：confidence 倾向 `medium`/`low`（分类未定）。

## TODO（首篇 doc ingest 后校准）

- [x] PDF/MinerU 分支实测（2026-08-01，Agent Skill 课件 PDF 47.6MB → 171KB / 2351 行 + 49 图，lint 0 finding；orphan 图全落盘）
- [ ] markitdown 各 Office 格式实测质量基线（PDF 分支已验，Office 分支待测）
- [ ] doc 默认 tag 集
