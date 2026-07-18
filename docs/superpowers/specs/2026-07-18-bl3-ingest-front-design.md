# BL-3 入库前端 · 设计 spec

> **日期**：2026-07-18
> **锚点**：[backlog BL-3](../../backlog/future-work-and-tech-debt.md)（🟢 功能，Phase IV 主体）
> **状态**：设计已与用户对齐，待 writing-plans 转实施计划
> **关联**：[设计蓝本 spec §4.3](./2026-07-12-llm-wiki-design.md) · [Skill/vault 解耦 spec](./2026-07-18-skill-vault-decouple-design.md) · [源数据准备手册](../../guides/source-preparation.md) · [LEARNINGS](../../LEARNINGS.md)

---

## 0. 背景与目标

**BL-3 原始定义**：adapter 层充实 + URL/页面自动抓取清洗 → 标准 raw（低人工）。现状 `raw/` 只吃 Markdown、清洗靠 agent 手工操作（compile-time RAG，清洗用 LLM 属 by design）；adapter（web/paper/code/video/chat）是**契约桩（.md），非程序**。

**用户诉求（2026-07-18 锐化）**：把"文档交给 agent"做得更自动化——给 agent 一个**普通文件**（pdf/word/excel/ppt/markdown/图片）、或一个**文章 URL**、或一个**装满待入库文档的文件夹**，后续归一化与落 raw 由 agent 自动完成，减少手工。

**本 spec 范围**：在现有 ingest 第 1 步「接 raw」之前，加一个**入库前端**——把异构输入自动归一化成标准 raw。后端四段编译（plan→编卡→commit）不在本 spec 范围（已是成熟闭环）。

---

## 1. 设计决策（与用户对齐）

### 1.1 三条地基决策

| # | 决策 | 选项 | 理由 |
|---|---|---|---|
| D1 | **自动化边界** | 仅前端归一化（不碰编卡） | 职责单一，复用成熟 ingest 闭环，对齐 BL-3 原始定义「→ 标准 raw」 |
| D2 | **解析依赖** | 引入 markitdown（pdf/docx/xlsx/pptx/html/文本→md 统一）；图片走 agent 视觉；URL 用 web-reader | 自动化最彻底；markitdown 覆盖 Office 全家桶，engine 脚本仍零 import 依赖（subprocess 调 CLI） |
| D3 | **type 识别** | agent 识别，归不了的落新增 `doc` | 清洗用 LLM 属 by design；本地办公文档不属现有 5 类，需新 type |

### 1.2 封闭 raw type 标准集 + 兜底（核心约束）

**绝不让 type 无限扩展。** 固定 **6 类封闭集**，`doc` 兼任本地办公文档主类 + 通用兜底：

| raw type | 覆盖 | 备注 |
|---|---|---|
| `web` | 网页/博客/在线文章 | URL 抓取主力 |
| `paper` | 学术论文/研究报告 | arXiv 等 |
| `code` | 代码仓库/技术文档/README | |
| `chat` | 对话/讨论/QA | |
| `doc` | Word/Excel/PPT/PDF 报告/本地笔记 + **通用兜底** | 本地文档主力；agent 实在分不清的也落此 |
| `video` | 视频/音频转录 | 占位，当前非目标 |

**约束**：agent 识别时**只能 6 选 1**，禁止造第 7 个 type；分不清的一律落 `doc`。

### 1.3 配套 lint 护栏

加 `raw_type_unknown` rule（BL-3 配套）：raw 路径首段 ∉ 上述 6 类 → warning。把"封闭集"从口头约定升级为机械护栏，堵自动归一化批量跑偏（与 BL-1 `manifest_hash_stale` 堵 hash 漂移同性质）。

---

## 2. 架构与边界

```
┌──────────────── BL-3 前端（本次范围）─────────────────┐
│ 文件夹/文件/URL/图片                                    │
│   ├─ 文件夹·文件 ─→ ingest_front.py(markitdown) ─→ .ingest-in/ 暂存+清单
│   ├─ URL        ─→ agent(web-reader 抓+清洗) ─────┐    │
│   ├─ 图片       ─→ agent(视觉理解) ──────────────┤    │
│   └─────────────────────────────────────────────┤    │
│            agent 读暂存/抓取结果 → type 识别(6选1) → 去 chrome/提元数据 │
│                              └─→ raw/<type>/<id>.md  （doc 兜底）       │
└────────────────────────┬────────────────────────────────┘
                         ▼
┌──── 后端（现有 ingest，不改）────┐
│ plan → agent 编卡 → commit        │
└───────────────────────────────────┘
```

**铁律**：前端止步于 `raw/<type>/<id>.md`。编卡、manifest、双链全是后端既有闭环，不碰。

**职责切分判据**（compile-time RAG by design）：确定性的（扫描/格式转换）归脚本，语义的（type 识别/去 chrome/URL 抓取）归 agent。web-reader 是 MCP 工具，**只有 agent 能调**——这条约束天然切开脚本与 agent 的职责。

---

## 3. 组件清单（5 个改动点）

| # | 组件 | 类型 | 说明 |
|---|---|---|---|
| 1 | `engine/ingest_front.py` | **新建**薄脚本 | 零 import 依赖；subprocess 调 `markitdown` CLI；递归扫文件夹→归一化→暂存+清单 |
| 2 | `protocol/adapters/doc.md` | **新建**契约桩 | 本地办公文档 + 兜底；agent 识别 type 时读它 |
| 3 | `protocol/adapters/web.md` | **充实** | 补 TODO(T4-充实) 的「HTML→md 清洗规则」（URL 路径要用） |
| 4 | `engine/lint.py` + SCHEMA | **加一条** rule | `raw_type_unknown`：raw 路径首段 ∉ 6 类 → warning |
| 5 | SKILL.md / refs / SCHEMA / AGENTS | **文档** | ingest 第 1 步「接 raw」指向新前端；raw type 标准集写进 SCHEMA |

---

## 4. 数据流（三条路径）

### 4.A 文件夹/文件（确定性管道 + 语义收尾）

```
python .claude/skills/llm-wiki/engine/ingest_front.py <input-path> <vault>
  ├─ 递归扫描 <input-path>，枚举文件
  ├─ 按扩展名分发：
  │    .md                                  → 直接拷
  │    pdf/docx/xlsx/pptx/html/txt/csv/json → subprocess `markitdown <f>` → md
  │    png/jpg/...(图片)                    → 清单标 status=image，不转换（走 4.C）
  │    非内容（.git/ 等）                    → 跳过
  └─ 产出 <vault>/.ingest-in/<id>.md（每份）+ <vault>/.ingest-in/_index.json
        _index.json 清单项：{id, source_path, ext, status: ok|failed|image, suggested_type}
↓
agent 读 _index.json → 逐份读暂存 md
  ├─ type 识别：6 选 1（扩展名候选仅参考，按内容性质定；分不清落 doc）
  ├─ 按 protocol/adapters/<type>.md 去 chrome + 提元数据
  └─ Write raw/<type>/<id>.md     （多份可并发，互相独立）
```

### 4.B URL（agent 直处理，不经脚本）

web-reader 是 MCP，只有 agent 能调，故 URL 不走 `ingest_front.py`：

```
agent: mcp__web-reader__webReader(url) → 按 adapters/web.md 清洗 chrome → Write raw/web/<id>.md
（JS 重渲染页失败 → 回退手工剪藏，沿用 web.md 现有能力边界，不引入 headless browser）
```

### 4.C 图片（特例：不过 markitdown）

markitdown 对图片需配 LLM 后端反而绕路；agent 原生具备视觉理解，直接处理更干净：

```
agent 视觉理解图片内容 → 提取/描述 → Write raw/doc/<id>.md
（ingest_front 把图片在清单标 status=image，不转换；agent 据清单逐张读图处理）
```

---

## 5. 错误处理

| 场景 | 行为 |
|---|---|
| markitdown 未装 | 脚本启动 `which markitdown` 检测；缺失给提示 `pip install 'markitdown[all]'` 并中止 |
| 单份转换失败/格式不支持 | 清单标 `failed`，跳过该份，**不阻塞其它份**；末尾汇总报给用户 |
| web-reader 抓取失败（404/超时/JS 重渲染） | agent 报「建议手工剪藏」，不落残缺 raw |
| type 识别不确定 | 落 `doc`（兜底），不阻塞 |
| 暂存区 `.ingest-in/` | 瞬态，加进 vault `.gitignore`（与 `.staging/` `.session/` 同性质）；落 raw 后可清 |
| raw id 冲突 | slug 生成按 adapter 契约（title→kebab-case；中文概念走 aliases），必要时加后缀保唯一 |

---

## 6. 测试策略（TDD）

- **`ingest_front.py` 单测**（mock subprocess，不真依赖 markitdown 装机）：
  - 递归扫描 + 跳过非内容；扩展名分发正确（md 直接拷 / 文档过 markitdown / 图片标 image）
  - markitdown 调用：mock 返回 md → 验证暂存文件 + `_index.json` 结构
  - 单份失败不阻塞其它份；幂等（重跑覆盖）
  - markitdown 未装检测分支
- **`raw_type_unknown` 单测**：`raw/web/`、`raw/doc/` 合法不报；`raw/report/` → warning
- **agent 编排**：LLM 行为不单测，靠端到端手册验证（沿用 `source-preparation.md` 范式）
- **集成**：小文件夹（1 md + 1 mock docx）→ 暂存 → 落 raw → `--plan` 能扫到

---

## 7. 范围边界（YAGNI）

**这次做**：前端管道（`ingest_front.py` + agent 编排 ref）+ `adapters/doc.md`（新建）+ `web.md`（清洗规则充实）+ `raw_type_unknown` 护栏 + 文档对齐。

**这次不做**：
- `paper/code/chat` 的 adapter 不强行充实——现有契约桩 + `source-preparation.md` 流程够 agent 用
- 不碰后端编译闭环（plan/commit/lint 主干）
- 不引入 headless browser（JS 页回退手工剪藏）
- `video` 仍占位非目标

---

## 8. raw type 变更的爆炸半径（前向兼容）

**结论：极小，主干零改动。** 现有设计把 raw type 做成"路径驱动 + 文件驱动"的开放体系：

- **plan 扫描开放**（`compile.py:846`）：`raw_root.rglob("*.md")` 递归扫所有 raw，`rtype = parts[0]`（路径首段）动态解析（`compile.py:850`），**无白名单**。
- **adapter_version 文件驱动**（`compile.py:618-623`）：按 `adapters/<type>.md` 的 sha256 算；**adapter 文件不存在就返回 `""`**，不报错不拒绝。
- **lint 无 raw type 白名单**（`lint.py:58` 的 `_ORPHAN_EXEMPT_TYPES` 是卡 type 的孤儿豁免，不掺 raw）。

**因此加/改/删一个 type 实际只要**：
1. 写 `adapters/<type>.md` 契约桩（主工作量）
2. `bootstrap_vault` 目录列表加一项（`compile.py:1364`，**唯一真正硬编码 raw type 处**，且只影响新 vault 骨架；老 vault 手动 `mkdir` 即可）
3. 文档（SCHEMA/AGENTS）更新 raw type 标准集
4. 若要机械强制封闭：`raw_type_unknown` 的白名单（本 spec 已含）

**自愈**：改 `adapters/<type>.md` → 该 type 的 `adapter_version` 变 → plan 自动标该 type 的 raw 为 to_compile → 重编。type 体系调整无需手动触发全库重编。

> 这套设计正是"封闭靠约定 + 契约桩 + lint 护栏，开放靠代码"——封闭是协议层纪律，代码层天然支持任意 type，故 BL-3 加一个 `doc` 几乎零代价。

---

## 9. 实现层关键决策

| 决策 | 选定 | 备注 |
|---|---|---|
| markitdown 接入方式 | **subprocess 调 CLI**（`markitdown <file>`），engine 脚本不 import | 保住「engine 薄脚本零依赖」Path A 铁律；markitdown 是环境装的外部工具（与 git 同地位） |
| markitdown 安装 | `pip install 'markitdown[all]'`（含全格式支持） | 脚本启动检测，缺失给提示 |
| 暂存区 | `<vault>/.ingest-in/`，瞬态，进 vault `.gitignore` | 清单 `_index.json` + 每份归一化 md |
| 图片处理 | 不过 markitdown，agent 视觉理解 | markitdown 图片需 LLM 后端绕路 |
| raw type 集合单一源 | **SCHEMA.md 是真相源**；`compile.py` bootstrap 列表 + `lint.py` `_RAW_TYPES` 是镜像，注释指向 SCHEMA | 呼应 BL-17「config 镜像契约」思路，避免三处常量漂移 |

---

## 10. 验收标准

1. **文件夹路径**：给一个含 md + docx + 图片的文件夹 → `ingest_front.py` 产出正确暂存清单（md 拷贝 / docx 过 markitdown / 图片标 image）→ agent 落 `raw/<type>/<id>.md` → `compile.py --plan` 能扫到 → 编卡 commit 全绿
2. **URL 路径**：给一个静态文章 URL → agent 抓取清洗 → 落 `raw/web/` → 同上全绿
3. **lint 护栏**：`raw/report/` → 报 `raw_type_unknown` warning；`raw/doc/` 不报
4. **type 封闭**：agent 识别全程只用 6 类，无第 7 类出现
5. **pytest 全绿**：含新增 `ingest_front.py` 测试 + `raw_type_unknown` 测试（基线 143 → 增加）
6. **零依赖不破**：`engine/ingest_front.py` 不 import 任何第三方库（仅 subprocess + stdlib）

---

## 11. 后续（不在本 spec）

- `paper/code/chat` adapter 按需充实（待真实 ingest 触发）
- BL-4 规模实测：BL-3 落地后把卡量推上去验前端管道在百卡级的表现
- `video` 转录入库（若未来需要）

---

*本 spec 是 BL-3 入库前端的设计真相源；实施计划由 writing-plans 承接。*
