# BL-3 入库前端 · 设计 spec

> **日期**：2026-07-18
> **锚点**：[backlog BL-3](../../backlog/future-work-and-tech-debt.md)（🟢 功能，Phase IV 主体）
> **状态**：设计已与用户对齐 + 经三轮对抗审查修订，待 writing-plans 转实施计划
> **关联**：[设计蓝本 spec §4.3](./2026-07-12-llm-wiki-design.md) · [Skill/vault 解耦 spec](./2026-07-18-skill-vault-decouple-design.md) · [源数据准备手册](../../guides/source-preparation.md) · [LEARNINGS](../../LEARNINGS.md)

---

## 0. 背景与修订记录

**BL-3 原始定义**：adapter 层充实 + URL/页面自动抓取清洗 → 标准 raw（低人工）。现状 `raw/` 只吃 Markdown、清洗靠 agent 手工（compile-time RAG，清洗用 LLM 属 by design）；adapter（web/paper/code/video/chat）是**契约桩（.md），非程序**。

**用户诉求（2026-07-18 锐化）**：给 agent 一个普通文件（pdf/word/excel/ppt/markdown/图片）、或一个文章 URL、或一个装满待入库文档的文件夹，后续归一化与落 raw 自动完成。

**本 spec 范围**：在现有 ingest 第 1 步「接 raw」之前加一个**入库前端**——异构输入自动归一化成标准 raw。后端四段编译（plan→编卡→commit）不在范围。

### 修订记录

- **v1（2026-07-18）**：初版，归一化后端选 markitdown 一刀切。
- **v2（2026-07-18，对抗审查修订）**：经两路子代理对抗审查（技术选型 + 工程可行性），发现 markitdown 在 PDF 是硬伤（12 工具倒数第二、无 OCR、扫描静默失败）+ Windows 编码必崩 + 测试不真等一系列工程缺口。归一化后端改为**分层**（PDF/图片→MinerU 在线，Office/文本→markitdown 本地）；补 subprocess UTF-8 编码契约、测试 L1/L2 分层、SCHEMA raw type 章节 + 镜像契约测试、暂存/slug/Python 版本等明确化。
- **v3（2026-07-18，二轮对抗审查修订）**：经第三路审查（项目历史对齐视角）筛出 10 项 v2 真缺口并修——`_index.json` 不进 manifest、未识别扩展名 fallback、`INGEST_PDF_BACKEND` env 开关（本地 LLM 场景）、v1 PDF 限额无 auto-fallback 直接跳过、source-preparation paper 衔接、xlsx 行为标注实施时验、PDF 测试样本固化 fixtures、doc raw→card type 映射澄清、测试落点 `tests/test_ingest_front.py`、agent 编排成本说明。**驳回 15 项**（误引 LEARNINGS L3/L11 / 违背用户封闭集决策 / spec 已涵盖 / 属 writing-plans 实施细节），详见交付说明。

---

## 1. 设计决策（与用户对齐）

### 1.1 三条地基决策

| # | 决策 | 选定 | 理由 |
|---|---|---|---|
| D1 | **自动化边界** | 仅前端归一化（不碰编卡） | 职责单一，复用成熟 ingest 闭环，对齐 BL-3「→ 标准 raw」 |
| D2 | **归一化后端（分层）** | **PDF/图片 → MinerU 在线免费 API**（可关，见 §9）；**Office/文本 → markitdown 本地 CLI**；**URL → web-reader MCP（agent）** | 见 §1.1.1。每格式走最强后端 |
| D3 | **type 识别** | agent 识别（6 选 1），归不了落 `doc` | 清洗用 LLM 属 by design；本地办公文档落新增 `doc` |

#### 1.1.1 D2 分层后端详述

**判据**：Path A「零 import」是**集成模式**约束（subprocess 调 CLI / stdlib 调 HTTP），**不锁定具体工具**。按格式实测质量 + 依赖轻重 + 隐私分流：

| 格式 | 后端 | 集成 | 质量 | 隐私 |
|---|---|---|---|---|
| **PDF（文字/扫描/复杂版式）** | **MinerU 在线免费 API**（[mineru.net](https://mineru.net/)，可关） | stdlib `urllib`（零依赖） | 顶尖（97.5 mAP，双栏/表格/公式/OCR） | PDF 上 mineru.net 云 |
| **图片（png/jpg/...）** | **MinerU 在线免费 API**（可关；关后回退 agent 视觉） | stdlib `urllib` | 顶尖 OCR | 同上 |
| **Office（docx/xlsx/pptx）** | **markitdown 本地 CLI** | subprocess | 好/中（docx 好、xlsx 中-好、pptx 中） | 本地，不上云 |
| **文本（html/csv/json/txt）** | **markitdown 本地 CLI** | subprocess | 好 | 本地 |
| `.md` | 直接拷 | — | — | 本地 |
| **URL（网页）** | **web-reader MCP**（agent 调） | MCP | 渲染后页干净 | URL 内容过 agent |

**为什么 PDF/图片走 MinerU 在线而非 markitdown**：markitdown 在 PDF 是已知硬伤（[issue #41](https://github.com/microsoft/markitdown/issues/41)/[#293](https://github.com/microsoft/markitdown/issues/293)/[#1845](https://github.com/microsoft/markitdown/issues/1845) 集群、12 工具倒数第二、无 OCR、扫描 PDF 静默出空 md 且 `status=ok`）。MinerU 在线同引擎质量顶尖、零本地依赖（纯 HTTP）、无 Windows torch 坑。

**为什么 Office/文本走 markitdown 本地而非 MinerU**：Office 是 markitdown 强项（够用）；且 Office 多为私密工作文档，留本地保护隐私。MinerU 在线免费层只覆盖 PDF/图片，Office 要付费 API——不必。

**隐私口径（关键澄清）**：compile-time RAG 若用云端 LLM（如 Claude Code）编卡，raw 本就发云；PDF 上传 mineru.net 与 raw 发给 Claude 是同性质云依赖。但 config `api_endpoint`（SCHEMA §13）**不锁云**——用户可能用**本地 LLM**（Ollama 等）追求全本地，此时 PDF 上 mineru 云就破坏一致性。**故 MinerU 在线设为可关后端**：env `INGEST_PDF_BACKEND=mineru`（默认，PDF/图片走 MinerU 在线）/ `markitdown`（关 MinerU：PDF 走本地 markitdown 质量降、图片回退 agent 视觉，全本地）。Office/文本始终本地。

**显式排除**：LlamaParse 等付费云 OCR（无本地价值）；MinerU/Docling **本地 GPU 部署**（torch 重依赖、Windows 坑，个人项目不值）。

### 1.2 封闭 raw type 标准集 + 兜底

**绝不让 type 无限扩展。** 固定 **6 类封闭集**，`doc` 兼任本地办公文档主类 + 通用兜底：

| raw type | 覆盖 | 备注 |
|---|---|---|
| `web` | 网页/博客/在线文章 | URL 抓取主力 |
| `paper` | 学术论文/研究报告 | arXiv 等 |
| `code` | 代码仓库/技术文档/README | |
| `chat` | 对话/讨论/QA | |
| `doc` | Word/Excel/PPT/PDF 报告/本地笔记 + **通用兜底** | 本地文档主力；agent 分不清的也落此 |
| `video` | 视频/音频转录 | 占位，当前非目标 |

**约束**：agent 识别只能 6 选 1，禁止造第 7 个 type；分不清的一律落 `doc`。

**raw type ≠ card type**（LEARNINGS L3 已区分两层，非混用）：`doc` 等 6 类仅定 raw 路径首段（`raw/<type>/`）；编卡时 card type（concept/entity/source/topic/comparison/howto/decision/query 8 种，SCHEMA §2）由 agent **按内容性质**自主选定——document 类 raw 常编 `source` 或 `concept`，不锁死。`adapter_version` 按 raw type 算（`compile.py:1075`，L3 修正后口径）。

### 1.3 配套 lint 护栏 `raw_type_unknown` + 白名单镜像契约

加 `raw_type_unknown` rule（BL-3 配套）：raw 路径首段 ∉ 上述 6 类 → warning。把"封闭集"从约定升级为机械护栏。

**白名单单一源 + 契约测试**（学 [BL-17](../../backlog/future-work-and-tech-debt.md) 思路）：raw type 集合的真相源是 **SCHEMA.md 新增的 raw type 章节**（SCHEMA 现有 §0–§16 全是 card type 契约，无 raw type 段，需新增）；`compile.py` bootstrap 列表（`compile.py:1363-1364`）+ `lint.py` 新增 `_RAW_TYPES` 是镜像。**pytest 加镜像契约测试**：解析 SCHEMA raw type 集，断言 `== compile._BOOTSTRAP_RAW_TYPES == lint._RAW_TYPES`，防三处漂移。具体章节插入位置 / 常量签名属 writing-plans step 0 定。

---

## 2. 架构与边界

```
┌──────────────── BL-3 前端（本次范围）──────────────────┐
│ 文件夹/文件/URL                                         │
│   ├─ 文件夹·文件 ─→ ingest_front.py 分流：              │
│   │     pdf/图片  → MinerU 在线 API(stdlib urllib) ─┐   │
│   │     Office/文本 → markitdown(subprocess)       ├─→ .ingest-in/ 暂存+清单
│   │     .md       → 直接拷                         │   │
│   ├─ URL        ─→ agent(web-reader 抓+清洗) ───────┤   │
│   └────────────────────────────────────────────────┤   │
│            agent 读暂存/抓取结果 → type 识别(6选1) → 去 chrome/提元数据
│                              └─→ raw/<type>/<id>.md  （doc 兜底）       │
└────────────────────────┬────────────────────────────────┘
                         ▼
┌──── 后端（现有 ingest，不改）────┐
│ plan → agent 编卡 → commit        │
└───────────────────────────────────┘
```

**铁律**：前端止步于 `raw/<type>/<id>.md`。编卡、manifest、双链是后端既有闭环，不碰。

**职责切分判据**：确定性的（扫描/格式转换，含 MinerU HTTP + markitdown CLI）归脚本；语义的（type 识别/去 chrome/URL 抓取）归 agent。web-reader 是 MCP，只有 agent 能调。

---

## 3. 组件清单（6 个改动点）

| # | 组件 | 类型 | 说明 |
|---|---|---|---|
| 1 | `.claude/skills/llm-wiki/engine/ingest_front.py` | **新建**薄脚本 | 零 import 依赖；分流：pdf/图片→MinerU 在线（stdlib urllib，受 `INGEST_PDF_BACKEND` 控制）、Office/文本→markitdown（subprocess）；递归扫→暂存+清单 |
| 2 | `.claude/skills/llm-wiki/protocol/adapters/doc.md` | **新建**契约桩 | 本地办公文档 + 兜底；含 markitdown 输出常见 chrome 模式（页眉页脚/目录/批注）+ 各 Office 格式质量预期 |
| 3 | `.claude/skills/llm-wiki/protocol/adapters/web.md` | **充实** | 补 TODO(T4-充实) 的「HTML→md 清洗规则」 |
| 4 | `.claude/skills/llm-wiki/engine/lint.py` + `protocol/SCHEMA.md` | **加 rule + 加章节** | `raw_type_unknown` rule；SCHEMA 新增 raw type 章节（单一源） |
| 5 | `SKILL.md` / `refs/` / `AGENTS.md` | **文档** | `refs/ingest.md` 第 1 步「接 raw」指向新前端（调 ingest_front 归一化）；raw type 标准集对齐 |
| 6 | vault `.gitignore` | **加一行** | `.ingest-in/`（瞬态暂存区） |

---

## 4. 数据流

### 4.A 文件夹/文件（确定性管道 + 语义收尾）

```
python .claude/skills/llm-wiki/engine/ingest_front.py <input-path> <vault>
  ├─ 启动自检：Python ≥3.10；shutil.which("markitdown")；MinerU 在线可达 ping（仅 INGEST_PDF_BACKEND=mineru 时）
  ├─ 清空 <vault>/.ingest-in/（瞬态，每次 run 重建，不累积）
  ├─ 递归扫描 <input-path>，按扩展名分流：
  │    .md                       → 直接拷
  │    .pdf / 图片(png/jpg/...)  → MinerU 在线免费 API（受 INGEST_PDF_BACKEND 控制；关则 PDF→markitdown、图片→agent 视觉）
  │    .docx/.xlsx/.pptx/.html/.csv/.json/.txt → subprocess `markitdown <f>`（UTF-8 契约，见 §9）
  │    非内容（.git/ 等）         → 跳过
  │    其他未识别（.zip/.py 等）  → 清单标 unsupported 跳过（代码仓库走 code adapter 的 zread read_file，不入 ingest_front）
  └─ 产出 <vault>/.ingest-in/<id>.md（每份）+ <vault>/.ingest-in/_index.json
        清单项：{id, source_path, ext, converter, converter_version, converted_at,
                 status: ok|failed|rate_limited|low_text|unsupported, suggested_type, quality_note?}
        （_index.json 是瞬态 agent 决策清单，不进 manifest；manifest 只记后端字段 raw_hashes/adapter_version 等）
↓
agent 读 _index.json → 逐份读暂存 md（多份可并发，互相独立）
  ├─ type 识别：6 选 1（扩展名候选仅参考，按内容性质定；分不清落 doc）
  ├─ 按 protocol/adapters/<type>.md 去 chrome + 提元数据
  └─ Write raw/<type>/<id>.md     （落 raw 后清理对应暂存是 agent 编排责任，写进 refs）
```

**agent 编排成本**：N 份待落 raw 触发 N 次 type 识别（约一次 LLM 调用/份，是本方案主要 token 开销）；超 `compile_batch_limit`（默认 10）分多次 commit。归一化（MinerU/markitdown）是确定性管道，不烧 LLM token。

### 4.B URL（agent 直处理，不经脚本）

web-reader 是 MCP，只有 agent 能调——这正是 BL-3「URL/页面自动抓取清洗 → 标准 raw」的实现（用户给 URL → 自动抓 + 清洗 + 落 raw，低人工；「自动」≠「脚本」，agent 调 MCP 即自动化）：

```
agent: mcp__web-reader__webReader(url) → 按 adapters/web.md 清洗 chrome → Write raw/web/<id>.md
（JS 重渲染页失败 → 回退手工剪藏，沿用 web.md 现有能力边界，不引入 headless browser）
```

> 注：URL 路径依赖 web-reader MCP，**非交互/headless 环境不可用**——降级为 agent 手工剪藏。

### 4.C 图片

**图片并入 4.A 的 MinerU 在线路径**（不再是独立 agent 视觉路径——对抗审查后修订）。MinerU 在线免费层覆盖图片 OCR，质量顶尖且省 agent token。`INGEST_PDF_BACKEND=markitdown`（关 MinerU）时，图片回退 agent 视觉。

---

## 5. 错误处理

| 场景 | 行为 |
|---|---|
| Python < 3.10 | 启动检测 `sys.version_info`，友好报错中止（对齐 markitdown 下限） |
| markitdown 未装 | `shutil.which("markitdown")`（**不用 `which`**，Windows 无），缺失给提示 `pip install 'markitdown[all]'` 并中止 |
| MinerU 在线不可达（网络/服务 down，且 `INGEST_PDF_BACKEND=mineru`） | 启动 ping 失败 → 报「PDF/图片路径需网络」，**仅中止 pdf/图片分支**，Office/文本分支照常 |
| MinerU 限流（免费额度撞顶） | 清单标 `status=rate_limited`，**该份跳过不阻塞**，末尾汇总。**v1 无 auto-fallback**（不降级 markitdown，避免与 §1.1.1「PDF 质量」论证冲突）；用户可手动改 `INGEST_PDF_BACKEND=markitdown` 重跑该批 |
| 单份转换失败/格式不支持 | 清单标 `failed`，跳过该份，**不阻塞其它份**；末尾汇总 |
| MinerU PDF 输出低文本量（疑似空/异常） | 清单标 `status=low_text` + `quality_note`，提示 agent 回看 |
| markitdown Office 降级（嵌套表格拍平 #1248 / pptx 图内文字不抽 #1125） | 清单加 `quality_note`，agent 读到可降级处理 |
| web-reader 抓取失败 | agent 报「建议手工剪藏」，不落残缺 raw |
| type 识别不确定（agent 行为） | 落 `doc`（兜底），不阻塞 |
| 暂存区 `.ingest-in/` | 瞬态，进 vault `.gitignore`；**ingest_front 启动清空重建**（本次 run 快照，不支持并发写——ingest_front 跑时 agent 不应同时跑 ingest_front） |
| raw id/slug 冲突 | slug 按 adapter 契约（title→kebab-case；中文概念走 aliases 不进 slug）；冲突时加 `-<n>` 顺序数字后缀保唯一 |

---

## 6. 测试策略（TDD · 分层）

**测试落点**：产品 repo `tests/test_ingest_front.py`（新建）+ 扩展 `tests/test_lint.py`（加 `raw_type_unknown` + 镜像契约测试），与现有 `tests/test_compile.py` / `tests/test_lint.py` 同级（Phase V 约定）。

**关键原则**：mock 只验管道结构，验不了真实转换质量。故分两层：

- **L1 单测（mock，CI 必跑）**：
  - `ingest_front.py`：mock MinerU HTTP（fake urllib 响应）+ mock markitdown subprocess；验证分流逻辑（pdf→MinerU、docx→markitdown、md→拷、未识别→unsupported）、暂存产出、`_index.json` 结构、单份失败不阻塞、幂等（启动清空）、**Windows UTF-8 编码分支**、`INGEST_PDF_BACKEND` 开关分支、slug 冲突 `-<n>`、Python 版本/shutil.which 检测
  - `raw_type_unknown` 单测：`raw/web/`、`raw/doc/` 合法不报；`raw/report/` → warning
  - **白名单镜像契约测试**：解析 SCHEMA raw type 集 == compile bootstrap 集 == lint `_RAW_TYPES`
- **L2 集成（真跑，CI 跳过、本地必跑，`pytest -m integration`）**：
  - 真装 markitdown：1 docx + 1 xlsx → 验产出非空 md
  - 真调 MinerU 在线（需网络）：固化 `tests/fixtures/` 下 3 份 PDF 样本（**文字型 / 扫描型 / 含表格型**）→ 验输出含表格语法 + 非空正文（扫描型验 OCR）
  - **明文警告**：「pytest 全绿 ≠ ingest_front 可用；新机器须手跑 L2 验真」
- **agent 编排**：LLM 行为不单测，靠端到端手册验证（沿用 `source-preparation.md` 范式）
- **集成**：小文件夹（1 md + 1 mock docx）→ 暂存 → 落 raw → `--plan` 能扫到

---

## 7. 范围边界（YAGNI）

**这次做**：前端管道（`ingest_front.py` 双后端 + `INGEST_PDF_BACKEND` 开关 + agent 编排 ref）+ `adapters/doc.md`（新建）+ `web.md`（清洗规则充实）+ `raw_type_unknown` 护栏 + SCHEMA raw type 章节 + 镜像契约测试 + 文档对齐。

**这次不做**（显式声明）：
- `paper/code/chat` adapter 不强行充实——现有契约桩 + `source-preparation.md` 够用
- 不碰后端编译闭环（plan/commit/lint 主干）
- **并行处理 / 断点续传**（串行扫描够 v1；BL-4 规模实测前再登记加）
- **headless browser**（JS 页回退手工剪藏）
- MinerU/markitdown **本地 GPU 部署**（用在线免费 + markitdown pip 足矣）
- `video` 仍占位非目标

---

## 8. raw type 变更的爆炸半径（前向兼容）

**结论：主干（plan/commit/lint）零改动，加 type 的边际改动少。** 现有设计把 raw type 做成"路径驱动 + 文件驱动"的开放体系：

- **plan 扫描开放**（`compile.py:846`）：`raw_root.rglob("*.md")` 递归扫，`rtype = parts[0]` 动态解析（`compile.py:850`），**无白名单**。
- **adapter_version 文件驱动**（`compile.py:618-623`）：按 `adapters/<type>.md` sha256 算；adapter 文件不存在返回 `""`，不报错。
- **lint 无 raw type 白名单**（`lint.py` 现有规则约 17 条，`_ORPHAN_EXEMPT_TYPES` 是 card type 孤儿豁免，不掺 raw）。

**加一个 type 的边际改动**：① 写 `adapters/<type>.md` 契约桩；② `bootstrap_vault` 目录列表加一项（`compile.py:1363-1364`，唯一硬编码处，只影响新 vault 骨架）；③ SCHEMA raw type 章节 + compile/lint 镜像常量同步（契约测试兜底）。BL-3 自身的整体工作量（ingest_front/refs/契约测试/文档）另计，不属「加 type 的边际代价」。

**自愈**：改 `adapters/<type>.md` → adapter_version 变 → plan 自动标该 type raw 为 to_compile → 重编。

> 「封闭靠约定 + 契约桩 + lint 护栏 + 镜像契约测试，开放靠代码」——封闭是协议层纪律，代码层天然支持任意 type，故加 `doc` 的边际代价低。

---

## 9. 实现层关键决策

| 决策 | 选定 | 备注 |
|---|---|---|
| markitdown 接入 | subprocess 调 CLI，engine 不 import | 保「engine 薄脚本零依赖」 |
| **markitdown subprocess 编码契约（修 Windows 首崩）** | `subprocess.run([...], capture_output=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})` | 中文 Windows 默认 GBK 解码会 `UnicodeDecodeError`（[CPython #105312](https://github.com/python/cpython/issues/105312)） |
| MinerU 在线接入 | **精准解析 API（2026-07-19 重构，见 [`2026-07-19-mineru-precision-api-design.md`](./2026-07-19-mineru-precision-api-design.md)）**：curl_cffi 3 步 + urllib 1 步（PUT 例外）——POST `/api/v4/file-urls/batch`（Bearer token）申请上传 URL（curl_cffi）→ PUT 上传 OSS 签名 URL（**urllib 空 CT 例外**，curl_cffi PUT+data 强制 octet-stream 破坏 OSS 空 CT 签名，LEARNINGS L23）→ GET `/api/v4/extract-results/batch/{batch_id}` 轮询（state 含 converting，curl_cffi）→ curl_cffi 下载 `full_zip_url` zip + `zipfile` 解压 `full.md`（cdn-mineru CDN TLS 指纹，L20）。`MINERU_API_KEY`（必需，缺失分支跳过）/ `MINERU_MODEL`（默认 vlm）env 配置。轻量 API 退役。 | 本机实测 mineru.net api 域 ✅ / cdn-mineru CDN 仅 curl_cffi 通；官方 `mineru-open-sdk` 下载 zip 用 httpx（同 OpenSSL 栈撞墙 + `download()` 不可 hook）→ SDK 出局；L2 mineru table/scan 真跑 PASS（2026-07-19） |
| **`INGEST_PDF_BACKEND` env 开关** | `mineru`（默认：PDF/图片→MinerU 在线）/ `markitdown`（关 MinerU：PDF→本地 markitdown 质量降、图片→agent 视觉，全本地） | 为本地 LLM 用户提供全本地选项（§1.1.1 隐私口径）；Office/文本不受此开关影响（始终 markitdown 本地） |
| 工具检测 | `shutil.which("markitdown")`（跨平台）+ MinerU 启动 ping（仅 mineru 模式） | 不用 POSIX `which`（Windows 无）；ping 具体 verb/超时/重试属实施细节 |
| 暂存区 | `<vault>/.ingest-in/`，瞬态，进 vault `.gitignore`，**启动清空重建** | 本次 run 快照，禁并发写；**不进 manifest** |
| `_index.json` 可复现元数据 | 加 `converter`/`converter_version`/`converted_at` | `converter` 区分 `mineru-online`/`markitdown-local`；版本升级可追溯 |
| slug 冲突 | `-<n>` 顺序数字后缀 | 可机器复算；中文概念走 aliases 不进 slug（SCHEMA §4.1） |
| xlsx 口径 | 取**计算值**（非公式串） | **实施时验** markitdown 真实行为；若取公式串则接受或换 openpyxl（非计算值 = 质量降） |
| Python 版本下限 | 3.10（对齐 markitdown） | ingest_front 启动检测 |
| raw type 单一源 | SCHEMA.md raw type 章节；compile bootstrap + lint `_RAW_TYPES` 镜像 + 契约测试 | 防 [BL-17](../../backlog/future-work-and-tech-debt.md) 式漂移 |

---

## 10. 验收标准

1. **文件夹路径**：含 md + docx + pdf + 图片的文件夹 → `ingest_front.py` 正确分流（md 拷 / docx markitdown / pdf+图片 MinerU）→ 暂存清单正确 → agent 落 `raw/<type>/<id>.md` → `--plan` 能扫到 → 编卡 commit 全绿
2. **PDF 质量（L2）**：`tests/fixtures/` 3 份样本——含表格多页 PDF → MinerU 输出含表格语法 md ✅（L2 真跑 PASS）；扫描 PDF → OCR 输出含正文（非空白）⏳ **partial**（本机无 ImageMagick，`scan_type.pdf` 降级文字型，OCR 路径未真验，`fixtures/README.md` 记，待 IM 环境补——见 [backlog BL-20](../../backlog/future-work-and-tech-debt.md)）
3. **Office（L2）**：docx/xlsx → markitdown 输出非空 md
4. **URL 路径**：静态文章 URL → agent 抓取清洗 → 落 `raw/web/` → 全绿
5. **Windows 编码**：中文路径 + 中文内容在 Windows 11 不崩（L1 编码分支 + L2 真跑）
6. **`INGEST_PDF_BACKEND` 开关**：`=markitdown` 时 PDF 走本地、不触 MinerU（L1 验分支）
7. **lint 护栏**：`raw/report/` → `raw_type_unknown` warning；`raw/doc/` 不报
8. **type 封闭**：agent 识别全程只用 6 类，无第 7 类
9. **镜像契约**：SCHEMA raw type == compile bootstrap == lint `_RAW_TYPES`（测试断言）
10. **pytest 全绿**（含新增 L1 测试，基线 143 → 增加）；**L2 本地手跑通过**

---

## 11. 后续（不在本 spec）

- `paper/code/chat` adapter 按需充实（待真实 ingest 触发）
- **`source-preparation.md` §3 论文 PDF 策略**（手工抓 arXiv abs 页，避免 PDF 质量差）需与 BL-3（paper 走 MinerU 全文 PDF）同步——paper adapter 充实时统一该手册
- **BL-4 规模实测前**：ingest_front 加并行 + 断点续传（v1 串行够用，百卡级再上）
- MinerU 在线免费层额度实测 + `INGEST_PDF_BACKEND=markitdown` 下 PDF 质量基线
- `video` 转录入库（若未来需要）

---

## 附录：对抗审查证据（2026-07-18）

三轮对抗审查（技术选型 + 工程可行性 + 项目历史对齐），关键证据：

- **markitdown PDF 弱**：[issue #41](https://github.com/microsoft/markitdown/issues/41)/[#293](https://github.com/microsoft/markitdown/issues/293)/[#1845](https://github.com/microsoft/markitdown/issues/1845)/[#1419](https://github.com/microsoft/markitdown/issues/1419)/[#2214](https://github.com/microsoft/markitdown/issues/2214)；[12 工具评测倒数第二](https://yage.ai/share/markitdown-survey-en-20260412.html)；扫描 PDF 无 OCR（[discussion #1361](https://github.com/microsoft/markitdown/discussions/1361)）
- **Office 降级**：docx 嵌套表格（[#1248](https://github.com/microsoft/markitdown/issues/1248)）、pptx 图内文字（[#1125](https://github.com/microsoft/markitdown/issues/1125)）
- **Windows 编码崩**：[CPython #105312](https://github.com/python/cpython/issues/105312)
- **MinerU 在线**：[mineru.net](https://mineru.net/)、[API 文档](https://mineru.net/apiManage/docs)（免费轻量 API：PDF/图片，免登录）、[97.5 mAP 版面检测](https://codesota.com/ocr/docling-vs-mineru)
- **docling 对比**：[docling vs MinerU](https://codesota.com/ocr/docling-vs-mineru)（MinerU 版面更准、docling 更轻）
- **项目历史对齐**：SCHEMA §0–§16（card type 契约，无 raw type 章节）；compile.py raw type 路径驱动（:846/:850/:618-623/:1363-1364）；LEARNINGS L3（adapter_version 用 raw_type 非 card_type）/L11（content_hash read_bytes）/L16（文档引用核对真相源）/L18（文件搬家扫链接）

---

*本 spec 是 BL-3 入库前端的设计真相源；实施计划由 writing-plans 承接。*
