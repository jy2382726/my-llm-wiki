# 飞书 Markdown 文档批量入库 SOP

> 如何把「已下载为本地 md + 配套 images/」的批量文档（如飞书文档库、博客合集）入库 my-llm-wiki——保留信源隔离 + raw 图文保真 + wiki 卡纯文本的完整工作流。
>
> **适用**：源已是 md（非 PDF/Office）+ 带本地图片 + 批量（多文档/多主题）的场景。
> **来源**：2026-07-26 vault-test 实测（code秘密花园《AI 教程》· AI 知识库主题 4 篇）沉淀。
> **关联**：spec §4.3（数据流）、[SCHEMA §2.5](../superpowers/specs/2026-07-12-llm-wiki-design.md)（raw type）、AGENTS.md（编译器协议）、[源数据准备手册](source-preparation.md)（通用 raw 流程，本 SOP 是其「批量带图 md」专版）、[技术债登记册](../backlog/future-work-and-tech-debt.md)（BL-25/26）。

---

> **⚠️ 适用边界（防误用）**：本 SOP 只管 **raw 落地机制**（B2 信源隔离、绕过 ingest_front、图片保真、去 chrome）+ source 主卡的机械字段。**编卡深度——抽不抽 concept（分层建模）——一律按当前 [AGENTS.md §1②b](../../.claude/skills/llm-wiki/protocol/AGENTS.md) 三信号判据，不由本 SOP 决定**：博客教程只要内容丰富（多独立概念 / 定义价值 / 预期复用）同样要提炼 concept，本 SOP 不暗示 source-only。本 SOP 落于 BL-37（2026-08-01）之前，下方 §5 范例的「source-only」深度是历史产物，**勿照搬为标准**。

## 0. 背景

飞书等文档库爬取后，产物形态固定：

```
<主题>/<文档>/
  ├─ index.md          # 正文（HTML→md 转换）
  ├─ index.html        # 转换源（忽略，不入库）
  └─ images/0N.png|jpg # 配图（混 png/jpg，文档内从 01 重新编号）
```

这类源与 ingest_front 的设计场景（异构格式归一化）不同——**已是 md + 带配套图**，直接喂 ingest_front 会出问题（见 §1）。本 SOP 给出绕过 ingest_front、agent 直接编排落 raw 的工作流。

**核心决策（B2 方案）**：raw 留图保真（人查看原文）、wiki 卡纯文本（agent 检索）——图片对编译时 RAG 的文本检索零价值，但对「原始保真 + 人读还原」有价值，故留 raw、不进卡。

---

## 1. 为什么绕过 ingest_front

ingest_front（BL-3）设计给「异构格式 → md 归一化」（Office/PDF/图片 → md）。对「已是 md 的批量带图文档」不适用：

- `index.html` 会被 markitdown 再转一遍（重复 + 噪声）
- `images/` 的 png/jpg 会被送 MinerU OCR（烧配额，且这些是**配图非文字图**）
- `_unique_stem` 把同名 `index.md` 压平（`index.md` / `index-1.md` ...），丢失主题/文档目录结构

→ **结论**：这类源绕过 ingest_front，agent 直接读源 md 编排落 raw。ingest_front 留给真正的异构归一化（Office/PDF/图片）。

**归一化支撑**：绕的是 ingest_front 主管道；批量带图 md 的归一化现有专用命令 `ingest_front.py --normalize-md`（行级删 chrome 键 + images 全量拷 + 缺 h1 报告），步骤 1/2 用之。

---

## 2. raw 存储结构（信源隔离 + 深层级）

```
raw/web/<信源>/<主题>/<文档>/{index.md, images/}
```

| 层 | 取值 | 性质 | 命名 |
|---|---|---|---|
| type | `web` | 来源形态（SCHEMA §2.5 首段） | 英文（封闭 6 类） |
| **信源** | 博主/作者名 | **多信源隔离层** | 中文原名（或英文 slug） |
| 主题 | 信源内分节 | 保留源结构 | 中文源名 |
| 文档 | 具体一篇 | — | 中文源名 |
| 文件 | `index.md` + `images/` | 内容 | md=`index.md`（镜像源）；图按源名 |

**为什么信源隔离**：不同博主写同主题（如多个 RAG 教程）不会混——`raw/web/code秘密花园/...` 与 `raw/web/karpathy/...` 天然分仓。

**为什么文档目录保留中文名**：人打开 raw 即对应飞书原文，零认知负担。全角冒号 `：` 在 Windows 文件系统合法（仅半角 `:` 非法）。

**兼容性**：`compile.py:851` 用 `rglob("*.md")` 递归扫，`parts[0]` 取 type 首段 → 深层级 + 信源层完全兼容，lint `raw_type_unknown` 不报子目录（实测确认）。

---

## 3. 七步流程

### 0. 源识别 + 文档分诊
- **普通图文**（md 有正文）→ 走完整流程
- **Bitable/多维表格**（md 空 + html 含 `suite-bitable`）→ 跳过或单独抽表
- **占位空文档**（仅标题 / "写作用..."）→ **跳过**（无内容，入库零价值）

### 1-2. 落 raw（--normalize-md 一条龙）
- agent 定 dest 路径（B2 信源隔离：`raw/web/<信源>/<主题>/<文档>`）；
- `python .claude/skills/llm-wiki/engine/ingest_front.py --normalize-md <src_dir> <dest_dir>`（cwd = repo 根）——行级删 `html_blocks`/`images` 键 + images 全量拷（含 orphan）+ 缺 h1 报告；
- 报告 `missing_h1: True` → agent 补 h1（源无首个 `#` 时）；**质量体检**仍逐篇看（重复段落/丢块 → `quality_note`）。

### 3. compile --plan
- 验证深层级 raw 被 `rglob` 识别（`to_compile` 含新 raw）
- 确认 `alias_conflicts: 0`、`batch_limit_exceeded: False`
- plan 输出含 `batch_limit: <生效值>`（config 实际值，无需另查 config 文件）

### 4. 编 wiki 卡（纯文本，B2 去图占位）
- **主卡 = source 型**（web 默认，每篇文档一张摘要卡）；slug = `<信源>-<描述>`（如 `code-secret-garden-rag-architecture`，和 `lewis-rag-2020` / `anthropic-contextual-retrieval` 前缀风格一致，多信源不撞）
- **分层建模（concept 提炼）按当前 AGENTS §1②b 三信号**——博客教程内容丰富时（多独立概念 / 定义价值 / 预期复用，三信号全满足）**同样要抽 concept，不是 source-only**。本步只钉 source 主卡的机械字段；抽不抽 concept、抽几张，一律以 AGENTS §1②b 为准，本 SOP 不规约、不弱化、不暗示。
- confidence：博主教程 = `medium`（二手）；论文/官方 = `high`
- summary ≤60 字符，纯文本**不含 `[[ ]]`**
- tags：`domain/ai/*` + `domain/source/blog` + 工具 tag（如 `domain/tooling/xxx`）
- **关联卡**：选 5-15 张追加 `## 相关` 链接行（**不 bump `updated`**，SCHEMA §14）
- **topic 枢纽**：**不手编**——新卡 tag 命中即被 compile `--commit` 自动重生进成员列表（zone ①②）
- 主卡 staging 后必跑 `--find-related <slug> <vault>` 出候选清单（c/d 动作从清单出发）
- 关联卡反链走 `--append-related`（不 bump updated）
- 平铺/聚合按 AGENTS §1②a 判定序（独立成篇一律平铺；聚合仅限碎片三形态）
- 工具/基准高频主题按 SCHEMA §15 entity 触发判据评估（被 ≥3 张卡提及 → 建 entity 卡）

### 5. journal + commit
- `.session/<日期-信源-主题>.jsonl`，每卡一行 JSON（AGENTS §1③）
- 逐卡调 `compile.py --journal-append <sid> <card> <action> [--raw ...] [--tokens ...] [--model ...] <vault>`（hash 由 engine 算，不手写 jsonl）
- `content_hash` 基于**归一化行尾后字节**（`read_bytes()` 后 `replace(b"\r\n", b"\n")`，非 `.encode()`——BL-26 升级，免疫 CRLF 漂移）
- 多主卡 + 关联卡可**批量**一次 journal + commit
- `python .claude/skills/llm-wiki/engine/compile.py --commit <sid> <vault>`

### 6. lint 复验
- `raw_type_unknown` 不报子目录（验证信源层结构）
- 新卡 orphan / broken_link / manifest hash 检查
- `protocol_stale`：旧卡既有债，登记不擅改（非本轮引入）
- **query 抽查（可选但推荐）**：挑本批 1-2 个典型问题，从 INDEX/topic 沿双链走到答案卡确认路径通——lint 抓不住 tag 与 tag-of 拼写不一致导致的枢纽死胡同（F4 重生空成员列表但结构完整）

---

## 4. 关键经验（实测沉淀）

| 经验 | 说明 |
|---|---|
| frontmatter 图数 ≠ 正文引用数 | 源 `images:N` 但正文常只引部分（封面/未引用/跳号）。raw 全拷保真 |
| 图片可能重复 | 实测 `04.png` 与 `05.png` 字节完全相同（源冗余）。不影响入库 |
| 质量参差 | 同批 HTML→md 质量不一（有严重重复、有干净）。**须逐篇体检**，不能假设统一质量 |
| 占位文档跳过 | 仅标题 / "写作用..." 的空文档不入库（无内容） |
| Obsidian 浏览触发 hash stale | 浏览 vault 可能 normalize 卡字节 → `manifest_hash_stale` 误报（BL-26） |
| engine stdout 中文乱码 | Windows 控制台 GBK 解 UTF-8 → 中文路径显示乱码，不影响逻辑（BL-25） |

---

## 5. 示例（code秘密花园《AI 教程》· AI 知识库主题）

源：飞书文档库「code秘密花园 - AI 教程」· AI_知识库主题 4 篇（2026-07-26 实测）。

| 文档 | 处理 | 卡 slug | 图 |
|---|---|---|---|
| 理论：RAG 架构介绍 | ✅ 入库 | `code-secret-garden-rag-architecture` | 6 |
| 实战：本地模型接入知识库 | ✅ 入库 | `code-secret-garden-anythingllm-guide` | 36 |
| 观点：传统RAG局限性 | ✅ 入库 | `code-secret-garden-rag-limitations` | 4 |
| 实战：在 RAG 中应用知识图谱 | ⏭️ 跳过（空占位） | — | 6 |

raw 落地（信源隔离）：

```
vault-test/raw/web/code秘密花园/AI_知识库/
  ├─ 理论：RAG_架构介绍/{index.md, images/×6}
  ├─ 实战：本地模型接入知识库/{index.md, images/×36}
  └─ 观点：传统RAG_技术的局限性/{index.md, images/×4}
```

commit session：`2026-07-26-csg-rag-architecture`（首篇）+ `2026-07-26-csg-rag-kb-batch`（批量 2 篇主卡 + 2 关联卡）。

topic `domain-ai-rag` 经 compile 自动重生，3 张新卡全进成员列表（定位句派生自各卡 `summary`）。

> **深度 caveat（重要）**：本范例（2026-07-26）落于 BL-37 之前，3 篇只出了 source 卡、**未抽 concept**——这是**历史产物，非深度标准**。按当前 AGENTS §1②b，若这批 RAG 博客满足三信号，同样应提炼 concept（如「混合检索」「reranking 实践」等可复用方法）。本例只展示 raw 落地 + source 主卡机制，不示范建模深度。

---

## 附录：工具速查

| 工具 | 用途 |
|---|---|
| `Read` | 读源 md（去 chrome 前看内容 + 质量） |
| `Write` | 落 staging 卡（raw md 由归一命令产） |
| `ingest_front.py --normalize-md <src> <dest>` | 飞书型 md 归一（行级删 chrome 键 + `images/` 全量拷含 orphan + 缺 h1 报告） |
| `compile.py --plan / --commit` | 编译流程（plan 输出 `batch_limit` 生效值） |
| `compile.py --journal-append` | 每写/改一张卡后记 journal 行（hash 由 engine 算，不手写 jsonl 不手算 sha256） |
| `compile.py --append-related` | 关联卡反链追加（乐观锁 + staging + journal 一条龙） |
| `compile.py --find-related` | 编卡前既有卡候选检索（四信号） |
| `lint.py` | 复验 |

---

*SOP 结束。流程改进或新源类型按需更新本文档；相关技术债见 [backlog](../backlog/future-work-and-tech-debt.md) BL-25/26。*
