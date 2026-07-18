# BL-3 入库前端 · 设计 spec

> **日期**：2026-07-18
> **锚点**：[backlog BL-3](../../backlog/future-work-and-tech-debt.md)（🟢 功能，Phase IV 主体）
> **状态**：设计已与用户对齐 + 经两路子代理对抗审查修订，待 writing-plans 转实施计划
> **关联**：[设计蓝本 spec §4.3](./2026-07-12-llm-wiki-design.md) · [Skill/vault 解耦 spec](./2026-07-18-skill-vault-decouple-design.md) · [源数据准备手册](../../guides/source-preparation.md) · [LEARNINGS](../../LEARNINGS.md)

---

## 0. 背景与修订记录

**BL-3 原始定义**：adapter 层充实 + URL/页面自动抓取清洗 → 标准 raw（低人工）。现状 `raw/` 只吃 Markdown、清洗靠 agent 手工（compile-time RAG，清洗用 LLM 属 by design）；adapter（web/paper/code/video/chat）是**契约桩（.md），非程序**。

**用户诉求（2026-07-18 锐化）**：给 agent 一个普通文件（pdf/word/excel/ppt/markdown/图片）、或一个文章 URL、或一个装满待入库文档的文件夹，后续归一化与落 raw 自动完成。

**本 spec 范围**：在现有 ingest 第 1 步「接 raw」之前加一个**入库前端**——异构输入自动归一化成标准 raw。后端四段编译（plan→编卡→commit）不在范围。

### 修订记录

- **v1（2026-07-18）**：初版，归一化后端选 markitdown 一刀切。
- **v2（2026-07-18，对抗审查修订）**：经两路子代理对抗审查（技术选型 + 工程可行性），发现 markitdown 在 PDF 是硬伤（12 工具倒数第二、无 OCR、扫描静默失败）+ Windows 编码必崩 + 测试不真等一系列工程缺口。**核心修订**：
  1. 归一化后端由「markitdown 一刀切」改为**分层**：PDF/图片→MinerU 在线免费 API，Office/文本→markitdown 本地。每格式走其最强后端，且私密 Office 文档留本地、公开学术 PDF 上云（编卡本就用云 LLM，同性质）。
  2. 补 subprocess UTF-8 编码契约（修 Windows 首崩）。
  3. 测试分 L1(mock)/L2(真跑) 两层，明文「pytest 全绿 ≠ 可用」。
  4. SCHEMA 新增 raw type 章节 + 白名单镜像契约测试。
  5. 暂存区契约、slug 冲突规则、Python 版本检测等一批明确化。

---

## 1. 设计决策（与用户对齐）

### 1.1 三条地基决策

| # | 决策 | 选定 | 理由 |
|---|---|---|---|
| D1 | **自动化边界** | 仅前端归一化（不碰编卡） | 职责单一，复用成熟 ingest 闭环，对齐 BL-3「→ 标准 raw」 |
| D2 | **归一化后端（分层）** | **PDF/图片 → MinerU 在线免费 API**；**Office/文本 → markitdown 本地 CLI**；**URL → web-reader MCP（agent）** | 见 §1.1.1 详述。每格式走最强后端 |
| D3 | **type 识别** | agent 识别（6 选 1），归不了落 `doc` | 清洗用 LLM 属 by design；本地办公文档落新增 `doc` |

#### 1.1.1 D2 分层后端详述（对抗审查后修订）

**判据**：Path A「零 import」是**集成模式**约束（subprocess 调 CLI / stdlib 调 HTTP），**不锁定具体工具**。按格式的实测质量 + 依赖轻重 + 隐私分流：

| 格式 | 后端 | 集成 | 质量 | 隐私 |
|---|---|---|---|---|
| **PDF（文字/扫描/复杂版式）** | **MinerU 在线免费 API**（[mineru.net](https://mineru.net/)） | stdlib `urllib`（零依赖） | 顶尖（97.5 mAP，双栏/表格/公式/OCR） | PDF 上 mineru.net 云 |
| **图片（png/jpg/...）** | **MinerU 在线免费 API** | stdlib `urllib` | 顶尖 OCR | 同上 |
| **Office（docx/xlsx/pptx）** | **markitdown 本地 CLI** | subprocess | 好/中（docx 好、xlsx 中-好、pptx 中） | 本地，不上云 |
| **文本（html/csv/json/txt）** | **markitdown 本地 CLI** | subprocess | 好 | 本地 |
| `.md` | 直接拷 | — | — | 本地 |
| **URL（网页）** | **web-reader MCP**（agent 调） | MCP | 渲染后页干净 | URL 内容过 agent |

**为什么 PDF/图片走 MinerU 在线而非 markitdown**：markitdown 在 PDF 是已知硬伤（[issue #41](https://github.com/microsoft/markitdown/issues/41)/[#293](https://github.com/microsoft/markitdown/issues/293)/[#1845](https://github.com/microsoft/markitdown/issues/1845) 集群、12 工具倒数第二、无 OCR、扫描 PDF 静默出空 md 且 `status=ok`）。MinerU 在线同引擎质量顶尖、且零本地依赖（纯 HTTP）、无 Windows torch 坑。

**为什么 Office/文本走 markitdown 本地而非 MinerU**：Office 是 markitdown 强项（够用）；且 Office 多为私密工作文档，留本地保护隐私。MinerU 在线免费层只覆盖 PDF/图片，Office 要付费 API——不必。

**隐私口径（关键澄清）**：compile-time RAG 用 Claude Code 当编译器，**raw 本来就要发给云端 LLM 编卡**。PDF 上传 mineru.net 解析与 raw 发给 Claude 编卡是**同性质云依赖**——「云方案破坏隐私」在本项目不构成否决 MinerU 的理由（除非文档是「绝不上任何云」机密，那整个项目对其都不适用）。故 Office 走本地是「能省则省」，PDF 走云是「质量换便利、可接受」。

**显式排除**：LlamaParse 等付费云 OCR（无本地价值、增加外部账号依赖）；MinerU/Docling **本地部署**（torch 重依赖、Windows 安装坑，个人项目不值）。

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

### 1.3 配套 lint 护栏 `raw_type_unknown` + 白名单镜像契约

加 `raw_type_unknown` rule（BL-3 配套）：raw 路径首段 ∉ 上述 6 类 → warning。把"封闭集"从约定升级为机械护栏。

**白名单单一源 + 契约测试**（学 [BL-17](../../backlog/future-work-and-tech-debt.md) 思路）：raw type 集合的真相源是 **SCHEMA.md 新增的 raw type 章节**；`compile.py` bootstrap 列表（`compile.py:1364`）+ `lint.py` 新增 `_RAW_TYPES` 是镜像。**pytest 加镜像契约测试**：解析 SCHEMA raw type 集合，断言 `== compile._BOOTSTRAP_RAW_TYPES == lint._RAW_TYPES`，防三处漂移。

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
| 1 | `engine/ingest_front.py` | **新建**薄脚本 | 零 import 依赖；分流：pdf/图片→MinerU 在线（stdlib urllib）、Office/文本→markitdown（subprocess）；递归扫→暂存+清单 |
| 2 | `protocol/adapters/doc.md` | **新建**契约桩 | 本地办公文档 + 兜底；含 markitdown 输出的常见 chrome 模式（页眉页脚/目录/批注）+ 各 Office 格式质量预期 |
| 3 | `protocol/adapters/web.md` | **充实** | 补 TODO(T4-充实) 的「HTML→md 清洗规则」 |
| 4 | `engine/lint.py` + `protocol/SCHEMA.md` | **加 rule + 加章节** | `raw_type_unknown` rule；SCHEMA 新增 raw type 章节（单一源） |
| 5 | SKILL.md / refs / AGENTS | **文档** | ingest 第 1 步「接 raw」指向新前端；raw type 标准集对齐 |
| 6 | vault `.gitignore` | **加一行** | `.ingest-in/`（瞬态暂存区） |

---

## 4. 数据流

### 4.A 文件夹/文件（确定性管道 + 语义收尾）

```
python .claude/skills/llm-wiki/engine/ingest_front.py <input-path> <vault>
  ├─ 启动自检：Python ≥3.10；shutil.which("markitdown")；MinerU 在线可达 ping
  ├─ 清空 <vault>/.ingest-in/（瞬态，每次 run 重建，不累积）
  ├─ 递归扫描 <input-path>，按扩展名分流：
  │    .md                       → 直接拷
  │    .pdf / 图片(png/jpg/...)  → MinerU 在线免费 API（stdlib urllib 上传 → 取 markdown）
  │    .docx/.xlsx/.pptx/.html/.csv/.json/.txt → subprocess `markitdown <f>`（UTF-8 契约，见 §9）
  │    非内容（.git/ 等）         → 跳过
  └─ 产出 <vault>/.ingest-in/<id>.md（每份）+ <vault>/.ingest-in/_index.json
        清单项：{id, source_path, ext, converter, converter_version, converted_at,
                 status: ok|failed|rate_limited|low_text, suggested_type, quality_note?}
↓
agent 读 _index.json → 逐份读暂存 md（多份可并发，互相独立）
  ├─ type 识别：6 选 1（扩展名候选仅参考，按内容性质定；分不清落 doc）
  ├─ 按 protocol/adapters/<type>.md 去 chrome + 提元数据
  └─ Write raw/<type>/<id>.md     （落 raw 后清理对应暂存是 agent 编排责任，写进 refs）
```

### 4.B URL（agent 直处理，不经脚本）

web-reader 是 MCP，只有 agent 能调：

```
agent: mcp__web-reader__webReader(url) → 按 adapters/web.md 清洗 chrome → Write raw/web/<id>.md
（JS 重渲染页失败 → 回退手工剪藏，沿用 web.md 现有能力边界，不引入 headless browser）
```

> 注：URL 路径依赖 web-reader MCP，**非交互/headless 环境不可用**——降级为 agent 手工剪藏。MinerU 在线也支持 URL 解析，可作备选（实施时核实其 JS 渲染能力）。

### 4.C 图片

**图片并入 4.A 的 MinerU 在线路径**（不再是独立 agent 视觉路径——对抗审查后修订）。MinerU 在线免费层覆盖图片 OCR，质量顶尖且省 agent token。ingest_front 把图片与 PDF 同走 MinerU 在线，清单标 `converter=mineru-online`。

---

## 5. 错误处理

| 场景 | 行为 |
|---|---|
| Python < 3.10 | 启动检测 `sys.version_info`，友好报错中止（对齐 markitdown 下限） |
| markitdown 未装 | `shutil.which("markitdown")`（**不用 `which`**，Windows 无），缺失给提示 `pip install 'markitdown[all]'` 并中止 |
| MinerU 在线不可达（网络/服务 down） | 启动 ping 失败 → 报「PDF/图片路径需网络」，**仅中止 pdf/图片分支**，Office/文本分支照常 |
| MinerU 限流（免费额度撞顶） | 清单标 `status=rate_limited`，该份跳过不阻塞；末尾汇总。**fallback 策略（可选）**：限额时 PDF 降级走本地 markitdown（质量降但可用），实施时定是否启用 |
| 单份转换失败/格式不支持 | 清单标 `failed`，跳过该份，**不阻塞其它份**；末尾汇总 |
| MinerU PDF 输出低文本量（疑似空/异常） | 清单标 `status=low_text` + `quality_note`，提示 agent 回看 |
| markitdown Office 降级（嵌套表格拍平 #1248 / pptx 图内文字不抽 #1125） | 清单加 `quality_note`，agent 读到可降级处理 |
| web-reader 抓取失败 | agent 报「建议手工剪藏」，不落残缺 raw |
| type 识别不确定 | 落 `doc`（兜底），不阻塞 |
| 暂存区 `.ingest-in/` | 瞬态，进 vault `.gitignore`；**ingest_front 启动清空重建**（本次 run 快照，不支持并发写——ingest_front 跑时 agent 不应同时跑 ingest_front） |
| raw id/slug 冲突 | slug 按 adapter 契约（title→kebab-case；中文概念走 aliases 不进 slug）；冲突时加 `-<n>` 顺序数字后缀保唯一 |

---

## 6. 测试策略（TDD · 分层）

**关键原则**：mock 只验管道结构，验不了真实转换质量。故分两层：

- **L1 单测（mock，CI 必跑）**：
  - `ingest_front.py`：mock MinerU HTTP（fake urllib 响应）+ mock markitdown subprocess；验证分流逻辑（pdf→MinerU、docx→markitdown、md→拷）、暂存产出、`_index.json` 结构、单份失败不阻塞、幂等（启动清空）、**Windows UTF-8 编码分支**、slug 冲突 `-<n>`、Python 版本/shutil.which 检测
  - `raw_type_unknown` 单测：`raw/web/`、`raw/doc/` 合法不报；`raw/report/` → warning
  - **白名单镜像契约测试**：解析 SCHEMA raw type 集 == compile bootstrap 集 == lint `_RAW_TYPES`
- **L2 集成（真跑，CI 跳过、本地必跑，`pytest -m integration`）**：
  - 真装 markitdown：1 docx + 1 xlsx → 验产出非空 md
  - 真调 MinerU 在线（需网络）：1 含表格多页 PDF → 验输出含表格语法；1 扫描 PDF → 验 OCR 输出含正文（非空）
  - **明文警告**：「pytest 全绿 ≠ ingest_front 可用；新机器须手跑 L2 验真」
- **agent 编排**：LLM 行为不单测，靠端到端手册验证（沿用 `source-preparation.md` 范式）
- **集成**：小文件夹（1 md + 1 mock docx）→ 暂存 → 落 raw → `--plan` 能扫到

---

## 7. 范围边界（YAGNI）

**这次做**：前端管道（`ingest_front.py` 双后端 + agent 编排 ref）+ `adapters/doc.md`（新建）+ `web.md`（清洗规则充实）+ `raw_type_unknown` 护栏 + SCHEMA raw type 章节 + 镜像契约测试 + 文档对齐。

**这次不做**（显式声明）：
- `paper/code/chat` adapter 不强行充实——现有契约桩 + `source-preparation.md` 够用
- 不碰后端编译闭环（plan/commit/lint 主干）
- **并行处理 / 断点续传**（串行扫描够 v1；BL-4 规模实测前再登记加）
- **headless browser**（JS 页回退手工剪藏）
- MinerU/markitdown **本地 GPU 部署**（用在线免费 + markitdown pip 足矣）
- `video` 仍占位非目标

---

## 8. raw type 变更的爆炸半径（前向兼容）

**结论：极小，主干零改动。** 现有设计把 raw type 做成"路径驱动 + 文件驱动"的开放体系：

- **plan 扫描开放**（`compile.py:846`）：`raw_root.rglob("*.md")` 递归扫，`rtype = parts[0]` 动态解析（`compile.py:850`），**无白名单**。
- **adapter_version 文件驱动**（`compile.py:618-623`）：按 `adapters/<type>.md` sha256 算；adapter 文件不存在返回 `""`，不报错。
- **lint 无 raw type 白名单**（`lint.py:58` 的 `_ORPHAN_EXEMPT_TYPES` 是卡 type 孤儿豁免，不掺 raw）。

**加/改/删一个 type 实际只要**：① 写 `adapters/<type>.md` 契约桩；② `bootstrap_vault` 目录列表加一项（`compile.py:1364`，唯一硬编码处，只影响新 vault 骨架）；③ SCHEMA raw type 章节 + compile/lint 镜像常量同步（契约测试兜底）；④ `raw_type_unknown` 白名单已是 6 类。

**自愈**：改 `adapters/<type>.md` → adapter_version 变 → plan 自动标该 type raw 为 to_compile → 重编。无需手动触发全库重编。

> 「封闭靠约定 + 契约桩 + lint 护栏 + 镜像契约测试，开放靠代码」——封闭是协议层纪律，代码层天然支持任意 type，故 BL-3 加 `doc` 几乎零代价。

---

## 9. 实现层关键决策

| 决策 | 选定 | 备注 |
|---|---|---|
| markitdown 接入 | subprocess 调 CLI，engine 不 import | 保「engine 薄脚本零依赖」 |
| **markitdown subprocess 编码契约（修 Windows 首崩）** | `subprocess.run([...], capture_output=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})` | 中文 Windows 默认 GBK 解码会 `UnicodeDecodeError`（[CPython #105312](https://github.com/python/cpython/issues/105312)）；不修则用户机器首跑即崩 |
| MinerU 在线接入 | stdlib `urllib.request`（multipart POST 上传 → 解析 JSON 取 markdown） | 零依赖，最守 Path A；免费轻量 API（PDF/图片，免登录），完整 API 细节（额度/是否需 token）实施时核实 |
| 工具检测 | `shutil.which("markitdown")`（跨平台）+ MinerU 启动 ping | 不用 POSIX `which`（Windows 无） |
| 暂存区 | `<vault>/.ingest-in/`，瞬态，进 vault `.gitignore`，**启动清空重建** | 本次 run 快照，禁并发写 |
| `_index.json` 可复现元数据 | 加 `converter`/`converter_version`/`converted_at` | 版本升级可追溯 |
| slug 冲突 | `-<n>` 顺序数字后缀 | 可机器复算；中文概念走 aliases 不进 slug（SCHEMA §4.1） |
| xlsx 口径 | 取**计算值**（非公式串） | markitdown 默认 |
| Python 版本下限 | 3.10（对齐 markitdown） | ingest_front 启动检测 |
| raw type 单一源 | SCHEMA.md raw type 章节；compile bootstrap + lint `_RAW_TYPES` 镜像 + 契约测试 | 防 [BL-17](../../backlog/future-work-and-tech-debt.md) 式漂移 |

---

## 10. 验收标准

1. **文件夹路径**：含 md + docx + pdf + 图片的文件夹 → `ingest_front.py` 正确分流（md 拷 / docx markitdown / pdf+图片 MinerU）→ 暂存清单正确 → agent 落 `raw/<type>/<id>.md` → `--plan` 能扫到 → 编卡 commit 全绿
2. **PDF 质量（L2）**：含表格多页 PDF → MinerU 输出含表格语法 md；扫描 PDF → OCR 输出含正文（非空白）
3. **Office（L2）**：docx/xlsx → markitdown 输出非空 md
4. **URL 路径**：静态文章 URL → agent 抓取清洗 → 落 `raw/web/` → 全绿
5. **Windows 编码**：中文路径 + 中文内容在 Windows 11 不崩（L1 编码分支 + L2 真跑）
6. **lint 护栏**：`raw/report/` → `raw_type_unknown` warning；`raw/doc/` 不报
7. **type 封闭**：agent 识别全程只用 6 类，无第 7 类
8. **镜像契约**：SCHEMA raw type == compile bootstrap == lint `_RAW_TYPES`（测试断言）
9. **pytest 全绿**（含新增 L1 测试，基线 143 → 增加）；**L2 本地手跑通过**

---

## 11. 后续（不在本 spec）

- `paper/code/chat` adapter 按需充实（待真实 ingest 触发）
- **BL-4 规模实测前**：ingest_front 加并行 + 断点续传（v1 串行够用，百卡级再上）
- MinerU 在线免费层额度实测 + 限流 fallback 策略定稿
- `video` 转录入库（若未来需要）

---

## 附录：对抗审查证据（2026-07-18）

两路子代理独立查证（技术选型 + 工程可行性），关键证据：

- **markitdown PDF 弱**：[issue #41](https://github.com/microsoft/markitdown/issues/41)/[#293](https://github.com/microsoft/markitdown/issues/293)/[#1845](https://github.com/microsoft/markitdown/issues/1845)/[#1419](https://github.com/microsoft/markitdown/issues/1419)/[#2214](https://github.com/microsoft/markitdown/issues/2214)；[12 工具评测倒数第二](https://yage.ai/share/markitdown-survey-en-20260412.html)；扫描 PDF 无 OCR（[discussion #1361](https://github.com/microsoft/markitdown/discussions/1361)）
- **Office 降级**：docx 嵌套表格（[#1248](https://github.com/microsoft/markitdown/issues/1248)）、pptx 图内文字（[#1125](https://github.com/microsoft/markitdown/issues/1125)）
- **Windows 编码崩**：[CPython #105312](https://github.com/python/cpython/issues/105312)
- **MinerU 在线**：[mineru.net](https://mineru.net/)、[API 文档](https://mineru.net/apiManage/docs)（免费轻量 API：PDF/图片，免登录）、[97.5 mAP 版面检测](https://codesota.com/ocr/docling-vs-mineru)
- **docling 对比**：[docling vs MinerU](https://codesota.com/ocr/docling-vs-mineru)（MinerU 版面更准、docling 更轻）

---

*本 spec 是 BL-3 入库前端的设计真相源；实施计划由 writing-plans 承接。*
