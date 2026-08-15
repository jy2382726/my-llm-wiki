# BL-39…46 优化批次设计（编排抽取层修复：engine 机械命令 + 协议判据 + entity 建卡）

> **日期**：2026-08-15
> **状态**：已拍板（用户确认四项关键决策 + 三节设计分节确认）
> **覆盖**：BL-39 / BL-40 / BL-41 / BL-42 / BL-43 / BL-44 / BL-45 / BL-46（两轮飞书批量入库复盘产生，全部 ⬜ → 本批收口）
> **关联**：[登记册](../../backlog/future-work-and-tech-debt.md) BL-39…46 条目 · [飞书 md 入库 SOP](../../guides/feishu-md-ingest-sop.md) · AGENTS/SCHEMA（协议真相源）
> **pv 影响**：AGENTS + SCHEMA 字节变 → 触发 `protocol_stale` → 两 vault force migrate 回填（模块 D1）

---

## 0. 背景与目标

2026-08-15 两轮飞书批量入库（AI_模型部署 6 篇 12 卡 + AI_模型评估 13 篇 19 卡）复盘认定：**机制层稳定**（B2 raw 保真 / plan 前置 / F4 topic 重生 / 乐观锁 + 双重校验 / lint 兜底——两轮 0 suspect / 0 alias 冲突 / lint 0 finding），**编排抽取层** 8 点债登记 BL-39…46。本批一次性收口 8 条。

**本批解决的三个根性问题**：

1. **agent 机械功过多**（BL-39/44）：反链追加要整卡复制 + 手算 hash + 手写 journal；19 篇 raw 逐字搬运 ~70KB。→ engine 命令化。
2. **网络融入无检索入口**（BL-40）：BL-37 给了「融入」动作但没给「找谁融入」的入口，两轮 c 动作全退化成纯反链，0 次真正多源演化。→ 检索前置 + `--find-related` 命令。
3. **建卡判据三处空白**（BL-41/42/43）：entity 何时不建（两轮后 0 entity 卡）；系列同质文档聚合 vs 平铺；concept 证据出处格式。→ 协议判据补齐（前两条已用户拍板方向）。

### 已拍板决策（2026-08-15 用户确认）

| # | 决策 | 拍板 |
|---|------|------|
| D-1 | 批次范围：8 条全收口一批（量级对齐 BL-24/25/26 批次；协议改动一次触 pv 一次回填） | ✅ |
| D-2 | BL-40 形态：协议 + engine `--find-related` 命令（中文 token/alias 大小写/tag 层级 Grep 做不利索，engine 一次实现永久一致） | ✅ |
| D-3 | BL-41：`entity-type` 枚举加 `benchmark`（8→9，评估主题 8+ 基准候选有语义正确的家）；触发阈值统一 3；不加 lint rule；**顺带存量回填**（动主 vault 内容，新命令生产首跑即验收） | ✅ |
| D-4 | BL-42：平铺/聚合三触发判据落 **AGENTS 协议层**（通用建卡判据，非飞书特有；SOP 引用） | ✅ |
| D-5 | BL-43：证据出处格式钉**内联**（证据与主张同位；集中可扫性由 `## 相关` 反链承担）；不回改存量 | ✅ |
| D-6 | A2 参数序 `<link-slug> <to-slug>...`（新卡在前）；A4 落 `ingest_front.py`（归一化归前端管） | ✅ |

---

## 1. 批次总览：四模块

| 模块 | 内容 | 覆盖 | 触 pv | review |
|------|------|------|:--:|------|
| **A. engine 机械命令** | 6 项新命令/增强（compile.py ×4 + ingest_front.py ×1 + 派生防误 ×1） | BL-39 / 40(engine) / 44 / 46① | 否 | 模块级一次 |
| **B. 协议判据与措辞** | AGENTS 5 处 + SCHEMA 3 处 | BL-40(协议) / 41 / 42 / 43 / 45 / 44②(§1③) | **是**（一次） | 模块级一次 |
| **C. 流程文档** | 飞书 SOP + refs/ingest.md | BL-42(SOP) / 44(用法) / 46② | 否 | 随 D review |
| **D. 回填与验收** | 两 vault pv migrate + 存量 entity 卡 + 新命令真跑验收 | BL-41(回填) | — | final whole-branch |

执行序 A → B → C → D：engine 命令先落地，协议文字引用的命令名有据；触 pv 集中 B 一次；D2 的 entity 回填全流程走新命令（生产首跑即验收）。

---

## 2. 模块 A：engine 机械命令

### A1 `compile.py --find-related <vault> <slug>`（BL-40 检索前置）

**语义**：只读检索命令。读 staging 卡（`.staging/<slug>.md`；不存在则回退 wiki 卡）frontmatter 的 `tags` / `aliases` / `title` + 正文双链，按 AGENTS §2 四启发式扫全库 wiki 卡，输出候选清单。

**四信号实现**：

| 信号 | 实现 |
|------|------|
| 共享 tag | 精确相等 **或前缀包含**（`domain/ai` 命中 `domain/ai/*`）——对齐 F4「成员按 tag-of 反查含子 tag」先例 |
| alias 重叠 | 大小写不敏感（复用 `_card_aliases`） |
| 反链互指 | 候选卡正文含 `[[<slug>]]` 或本卡正文含 `[[<候选>]]` |
| 标题 token 交集 | 按空格/标点切 token 取交集（英文有效；中文天然弱，tags/alias 是主通道——协议如实说明，不假装覆盖） |

**输出**：候选清单（命中信号数降序，同数按 slug 字典序），每张标命中信号。不写盘、不进 journal。

**定位**：编卡检索统一入口——写完主卡 staging 后必跑（B2 协议化），c 网络融入 / d 关联卡从清单出发。

### A2 `compile.py --append-related <vault> <link-slug> <to-slug> [<to-slug>...]`（BL-39 反链机械命令）

**语义**：把 `[[<link-slug>]]` 追加到 N 张 **wiki 既有卡** 的 `## 相关` 下。一次调用覆盖 §1②d 典型场景（本批 1 张新卡 → 5-15 张关联卡）。

**逐张目标卡流程**：

1. 目标卡 `.staging/<to-slug>.md` 已存在（本批已被手编）→ **跳过 + 提示 agent 手工并入**（scope 钉死 wiki 既有卡，避免 staging 覆盖冲突）；
2. 读 wiki 卡 → 乐观锁检查（磁盘 hash ≠ manifest 记录 → 跳过该卡 + 报告，**不阻塞其余**，对齐 §3 不重试哲学）；
3. 写 staging 副本：`## 相关` 段追加 `- [[<link-slug>]]` 行——**幂等**（已存在则跳过该卡，无变化 → **不写 journal 行**）；卡无 `## 相关` 段 → 正文末尾自动创建（对齐模板结构）；
4. append journal 一行：`action=updated`、`baseline_content_hash`=manifest 现值、`new_content_hash`=staging 重算、`raw=""`、`tokens=0`、`model="engine"`；
5. **不 bump `updated`**（§14 非实质变更——机械追加与手编同口径）。

**不进本命令**：`conflicts` 标注（语义判断，保持手编）。

### A3 `compile.py --journal-append <vault> <sid> <card> <action> [--raw <path>] [--tokens N] [--model M]`（BL-44②）

**语义**：agent 只声明 card / action / raw / tokens / model，**hash 全由 engine 算**：

- `baseline_content_hash`：`created` → `null`；`updated` → manifest 当前值（写前乐观锁基线）；`skipped:*` → 读 wiki 卡磁盘现值；
- `new_content_hash`：读 staging 卡按归一口径（`compute_file_hash`）算；`skipped:*` → `null`。

**校验**：`created` / `updated` 要求 staging 卡存在（缺失 → 报错 rc=1，堵「journal 写了卡没写」的账实不符）；`skipped:*` 允许无 staging。

**DRY**：journal 行写入抽 helper `_append_journal_line(sid, vault, entry)`，A2 复用。

**收益**：从根上消除 hash 口径手算出错面（两轮实测：首轮靠读 engine 源码确认口径、一次手滑 `tags-note` 杂字段）。

### A4 `ingest_front.py --normalize-md <src_dir> <dest_dir> [--strip-keys k1,k2]`（BL-44①）

**语义**：飞书型批量 md 归一化专用薄命令。`<src_dir>/{index.md, images/}` → `<dest_dir>/{index.md, images/}`：

- **删 frontmatter 噪音键**（默认 `html_blocks,images`，`--strip-keys` 可扩展）——**行级删除，不做 YAML 解析重序列化**（raw 是保真层，重序列化会规范化格式破坏保真）；
- **防御**：删键后 frontmatter 解析失败（多行折叠值等异常形态）→ 报错不落盘；
- **images 全量拷**（含正文未引用的 orphan，对齐 SOP「全量保真」）；无 images/ 目录则跳过图拷；
- **报告**：删了哪些键 / 拷图数 / **缺 h1 警告**（检测报告不自动加，agent 决定）；
- **byte-preserving**：`read_bytes` / `write_bytes`，不碰行尾（对齐 `place_raw_images` 先例）。

**替代**：两轮 19 篇 raw 逐字 Write ~70KB 的 95% 无变化复制；agent 从此只编排 dest 路径（B2 深层级信源隔离路径仍是 agent 定）。

### A5 plan 输出打印 `batch_limit` 生效值（BL-46①）

`_print_plan` 加一行 `batch_limit: <生效值>`。评估批白做分批规划的教训（文档默认 10、config 覆盖 20）从根上消除——plan 自己报实际生效值。

### A6 `_derive_sources_fields` entity 短路（BL-38 同型防误兜底）

B3 判据钉死 entity 是**纯派生聚合卡**（无 raw sources，§15 三层分工）。BL-38 只对 `card_type=="topic"` 短路强制 manual——若 agent 误给 entity journal 填 `raw`（BL-38 的 topic 场景重演），fallback_raw 分支会误派 `origin=raw path`。同型硬兜底：短路判断 `card_type in ("topic", "entity")` 永远返回 `("manual", {}, "")`。四入口（commit/sync/recover/rederive）已统一传 `card_type`（BL-38 接线），改一处判断即可。

---

## 3. 模块 B：协议判据与措辞（触 pv · 一次）

### B1 AGENTS §1②a 决策树扩展——平铺/聚合三触发（BL-42）

判据③「唯一性」现措辞「已有 source 卡覆盖此 raw？是 → 并入既有卡 `sources`」——聚合入口开着但无判据。改为：

> ③ **唯一性**——已有 source 卡覆盖此 raw？是 → 评估**并入**（聚合仅限三触发：**①** 无独立标题的碎片/片段；**②** 主文档的附录/番外/引用材料；**③** 同一论题的增量短更（同篇 part 2/续篇））；**「独立成篇」（有标题 + 完整正文，无论长短）一律平铺新建 source 卡**。否 → 建新 source 卡。
>
> （注记：compile-time RAG 无 ranking，命中粒度=读取粒度=token 成本粒度；「持续更新」信源下重编影响面平铺锁单篇 vs 聚合 ×N；status/confidence/stale 按卡粒度独立演化；图谱双链按节点粒度可导航可 lint。四维依据全文见登记册 BL-42。）

### B2 AGENTS §1② 编卡序 + §2——检索前置 + 命令化措辞（BL-40/39）

- **§1② 编卡序加「第 0 步」**：写完主卡 staging 后，**必跑** `--find-related <vault> <slug>` 出候选清单；c 网络融入与 d 关联卡都**从清单出发**（替代「靠上下文记忆」——两轮 c 动作退化为纯反链的根因）。
- **§1②d 措辞**：反链追加**优先走** `--append-related`（engine 机械命令：乐观锁 + staging + journal + hash 一条龙）；conflicts 标注保持手编。
- **§2 选取规则同步**：候选集来源改为「`--find-related` 输出（四启发式与 §2 一致，单一真相源）」；§2 保留四启发式**定义**（命令的实现依据），删去与命令输出重复的选取描述。

### B3 SCHEMA §6.2 + §15——entity 判据体系（BL-41）

**§6.2** 枚举 8→9：`person | org | product | tool | benchmark | paper | project | other`（向后兼容加值，零存量迁移；engine 零改动——`entity-type` 无枚举 lint 校验，纯文档约束）。

**§15 重构**：现标题「论文 source vs entity（不重复原则）」只覆盖 paper。扩为 **entity 触发判据总表 + 不重复原则**：

| entity-type | 触发判据 | 卡内容面 |
|------|------|------|
| `paper` | 反链 ≥3（现有判据，不变） | 只放 `primary-source` 反链 + 元数据，**不放摘要** |
| `tool` / `product` / `benchmark` | 被 ≥3 张卡**提及**（正文或反链，agent 语义判断——别名变体/中英文/顺带提及机器判别误报面大，不设 lint rule） | 简面：是什么 / 关键属性（benchmark：测什么、提出方、形式）/ `## 相关` 反链，**不放文献摘要**（摘要在 source 卡） |
| `person` / `org` | 按需（被多次引用时） | 同上简面 |
| `project` / `other` | 按需 | 同上 |

- 阈值统一 **3**（与 paper 反链 ≥3 对齐）；
- **三层分工**一句话进 §15 开头：entity（实体聚合）/ source（文献摘要·按篇平铺）/ concept（概念定义）——与 BL-42 拍板配套，三层各司其职；
- AGENTS §1②a type 判断「具体实体 → entity」处加交叉引用 §15 判据；
- **不加 lint rule**（引导式哲学，与 BL-37 一致：建卡深度是语义判断，`isolated_source` warning 兜底模式已够）。

**benchmark 型示例片段**（进 §15，对齐 paper 示例先例）：

```yaml
type: entity
entity-type: benchmark
title: MMLU
summary: MMLU：大规模多任务语言理解基准，57 学科 4 选 1
aliases: [Massive Multitask Language Understanding]
tags: [domain/ai/evaluation]
# 无 sources：纯派生聚合卡（origin=manual、raw_hashes={}，与 topic 同类聚合层）
```

正文简面：是什么（57 学科 / 4 选 1 / 答对得分）/ 变体线索（MMLU-Pro 10 选 1 + CoT / MMMLU 多语言）/ `## 相关` 反链提及它的 source/concept 卡。

### B4 AGENTS §1②b——证据出处格式钉死（BL-43）

现措辞「concept 正文引 source 作证据出处」没钉格式，两轮自创两种（部署批专行 vs 评估批内联）。钉**内联**：

> concept 正文**内联**引 source 作证据出处（如「据 [[code-secret-garden-eval-benchmarks]]，MMLU 已趋饱和……」），**不另设专行**——证据与主张同位，正文流不被打断；出处的集中可扫性由 `## 相关` 反链承担（本就有）。

**不回改存量**（部署批 3 张专行保留；统一约束新卡，存量下次实质编辑时顺手改，不开专项）。

### B5 AGENTS §2.6 + SCHEMA §6.4——topic zone ①② 免手写（BL-45）

- §2.6「agent 编 topic 时写全三区」→「agent 编 topic 时写**一句话简介 + zone ③ 导读**（语义部分）；zone ①② 写**占位符**（如 `（成员列表由 commit F4 机械重生填充）`）——手写静态列表是**立刻失效的缓存**（staging 无读者，commit F4 立即整段重写；评估批实测手写 16 行抄错 1 行）」。
- SCHEMA §6.4 模板 zone ①② 示例改占位注释。
- **engine 无需改**：F4 整段替换前两区（`_strip_trailing_static_section` + 重建），占位符天然被替换；模块 A 测试补端到端验证钉住此行为（新 topic 带 zone ①②占位 → commit → 三区完整）。

### B6 AGENTS §1③——journal 走 engine 命令（BL-44② 协议侧）

§1③ 改为：每写/改一张卡后**调 `--journal-append`**（hash 由 engine 按归一口径计算），agent **不手写 jsonl、不手算 hash**；字段语义表（card / action / raw / tokens / model）不变；`raw` 字段语义（纯派生卡留空）不变。

---

## 4. 模块 C：流程文档（不触 pv）

### C1 飞书 SOP（`docs/guides/feishu-md-ingest-sop.md`）

| SOP 位置 | 改动 | 对应 |
|------|------|------|
| §1 绕过理由 | 补注：绕的是 ingest_front **主管道**，归一化现有专用命令 `--normalize-md` 支撑（不再纯手工编排） | BL-44① |
| 步骤 1/2 落 raw | Write+cp 手工 → 调 `--normalize-md`（agent 只定 dest 路径 + 看 h1 报告；质量体检逐篇看仍保留） | BL-44① |
| 步骤 3 plan | 提示输出含 `batch_limit` 生效值，不再须查 config | BL-46① |
| 步骤 4 编卡 | 加：主卡 staging 后必跑 `--find-related`；反链走 `--append-related`；平铺/聚合按 AGENTS §1②a 三触发；工具/基准高频主题按 SCHEMA §15 评估 entity | BL-40/39/42/41 |
| 步骤 5 journal | 手写 jsonl → 调 `--journal-append` | BL-44② |
| 步骤 6 验收 | 补**可选 query 抽查**：挑本批 1-2 个典型问题，从 INDEX/topic 沿双链走到答案卡确认路径通（lint 抓不住 tag/tag-of 拼写不一致导致的枢纽死胡同） | BL-46② |

### C2 refs/ingest.md（Skill 自闭环，只引协议不引 docs）

- 第 1 步接 raw：补 `--normalize-md` 分支（飞书型批量带图 md 的专用入口，`--strip-keys` 默认值说明）；
- 第 3 步编卡：补 `--find-related`（编卡检索入口，写完主卡 staging 后必跑）+ `--append-related`（反链机械命令）；
- journal 段：补 `--journal-append` 用法（参数表 + hash 由 engine 算的说明）。

**自闭环铁律**：refs/ingest.md 新增内容只描述命令用法，不引用 docs/（spec/plan/BL 编号/LEARNINGS）。

---

## 5. 模块 D：回填与验收

### D1 pv 回填（惯例）

协议字节变（AGENTS + SCHEMA）→ 两 vault `--migrate-protocol-version --force` → lint `protocol_stale` 清零。

### D2 存量 entity 回填（主 vault，新命令生产首跑即验收）

按 §15 新判据（≥3 提及）逐个实测，**不硬凑**——达标才建：

| 候选 | entity-type | 提及现状（复盘实测） | 预期 |
|------|------|------|------|
| Easy Dataset | tool | 3 张 source 卡围绕（数据集生成 / 自动评估 / 盲测） | 建 ✓ |
| MMLU | benchmark | 4+ 张卡提及（学科知识 / 基准卡） | 建 ✓ |
| Ollama | tool | 3 张（why-local-deploy / deploy-deepseek / vs-vllm） | 建 ✓ |
| vLLM / DeepSeek | tool / org | 实测定（不足 3 不建——判据自身一致性的检验） | 视实测 |

- entity 卡**纯派生**（无 raw sources，`origin=manual`，与 topic 同类聚合层——A6 加 entity 短路兜底防 journal 误填 raw，与 BL-38 topic 同型）；
- journal `raw=""`（AGENTS §1③ 纯派生卡语义）；
- **全流程走新命令**：`--find-related` 验证候选连通性 → 编卡（简面，含 §6.2 frontmatter）→ `--append-related` 给提及它的 source 卡补反链 → `--journal-append` → `--commit`。A1/A2/A3 首跑即生产用途，替代专门 smoke；
- 回填后跑一次 C1 步骤 6 的 query 抽查（「Easy Dataset 是什么、哪些实践围绕它」沿双链走通）。

### D3 全批验收

- pytest 全绿（基线 234 passed + 5 skipped，预计 +19 → ~253）；
- 两 vault lint：0 新 finding（vault-test 余 7 条既有 `raw_hashes_stale` 测试数据漂移非本批引入）；
- 新命令输出样例（find-related 候选清单 / normalize-md 报告 / journal-append 行）录进 plan 执行记录；
- CLAUDE.md「当前状态」追加本批段落（pytest 计数 / lint rule 数——本批**不加 lint rule，21→22 后保持 22**）。

---

## 6. 测试计划（预计 +18）

| 命令/行为 | 测试 | 数 |
|------|------|---|
| A1 `--find-related` | 四信号各 1（tag 精确 / tag 前缀 / alias 大小写 / 反链互指 / 标题 token）+ 命中数排序 + 空候选 | 6 |
| A2 `--append-related` | 追加成功 / 幂等（已存在跳过）/ 无 `## 相关` 自动建段 / 乐观锁冲突跳过不阻塞 / staging 已有跳过提示 / journal 行字段 + updated 不 bump | 6 |
| A3 `--journal-append` | created（baseline null）/ updated（baseline=manifest）/ skipped（new null，无 staging 允许）/ staging 缺失 rc=1 | 4 |
| A4 `--normalize-md` | 删键 + 缺 h1 报告 / images 全拷含 orphan / CRLF byte-preserving / 异常形态（删后解析失败）报错不落盘 | 4 |
| A5 plan | 输出含 `batch_limit` 生效值 | 1 |
| A6 entity 短路 | commit 回归：entity journal 误填 raw 仍 origin=manual（BL-38 topic 同型） | 1 |
| B5 端到端 | 新 topic zone ①②占位 → commit → F4 重生三区完整 | 1 |
| A1 CLI 路由 | 参数错误 rc=1（对齐 BL-30 CLI smoke 模式） | 1 |

合计 ~24 个用例（预计净增 19-21 个测试函数）。

---

## 7. 风险与已知边界（设计内消化，不留暗坑）

1. **A2 scope 钉死「wiki 既有卡」**：目标卡本批已有 staging 手编版本 → 跳过 + 提示 agent 手工并入（避免 staging 覆盖冲突；§1②d 场景本来就是既有卡，新卡自身的反链在编卡时写）。
2. **A4 多行 YAML 值防御**：飞书实测 `html_blocks` 单行长 JSON、`images` 单行；删键后 frontmatter 解析失败 → 报错不落盘（测试钉住）。
3. **B4 内联格式不回改存量**：部署批 3 张专行保留，统一约束新卡。
4. **`--find-related` 中文标题信号天然弱**：token 化对中文无效，tags/alias 是主通道——协议如实说明，不假装覆盖。
5. **A2 journal `model="engine"` / `tokens=0`**：机械操作的诚实记录，log.md 可辨识（非 LLM 操作零 token 是事实陈述）。
6. **entity 存量回填 alias 冲突风险**：实体名（如 MMLU）与既有卡 alias 撞 → plan 预检会报，逐张验证后处理。

## 8. 明确不做（out of scope）

- **不加 entity 相关 lint rule**（判据是 agent 语义判断入口，机器数「提及」误报面大；`isolated_source` 兜底已够）；
- **`conflicts` 标注不进 `--append-related`**（语义判断保持手编）；
- **BL-37 zone ③ 导读选卡不变**（agent 语义工作，BL-45 只免 zone ①②手写）；
- **不回改部署批 concept 卡专行格式**（B4 只约束新卡）；
- **lint `--fix` 自动修仍不做**（M5 评估剔除决议不变）。

## 9. 验收清单

- [ ] 模块 A：5 命令落地 + 测试全绿（pytest ~252 passed + 5 skipped）
- [ ] 模块 B：AGENTS/SCHEMA 修订 + 触 pv + 两 vault force migrate（`protocol_stale` 清零）
- [ ] 模块 C：SOP 六处 + refs/ingest.md 三处修订（Skill 自闭环复核——无 docs 引用）
- [ ] 模块 D：entity 存量回填 ≥3 张（Easy Dataset / MMLU / Ollama）+ query 抽查走通 + 两 vault lint 0 新 finding
- [ ] 登记册 BL-39…46 全 ✅ + 维护日志条目 + CLAUDE.md 状态段更新
- [ ] 产品 repo + vault 各自 git commit（vault 按批提交惯例）

---

*spec 结束。实施 plan 由 writing-plans 产出；执行中偏离本设计须回本文件修订（单一真相源）。*
