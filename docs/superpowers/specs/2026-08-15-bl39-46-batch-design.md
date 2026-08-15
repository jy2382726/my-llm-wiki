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
| D-5 | BL-43：证据出处格式钉**专行**（`证据出处：[[slug]]`，**2026-08-15 二次拍板**——对抗审查实测两轮 5 张 concept 全专行、内联零先例，原「评估批内联」系复盘误记；存量 5 张零迁移全合规） | ✅ |
| D-6 | A2 参数序 `<link-slug> <to-slug>...`（新卡在前）+ 签名含 `<sid>`（对抗审查 I1：journal append 需 sid 定位 session 文件）；三个新命令 `<vault>` 统一**尾置**（对齐既有 CLI `vault_root = positionals[-1]` 约定）；A4 落 `ingest_front.py`（归一化归前端管） | ✅ |

> **对抗审查（2026-08-15 subagent，实测取证）**：1 Critical + 6 Important + 7 Minor 全吸收——C1（B5 zone 占位与 F4 锚点机制不兼容，改钉死占位形态）/ I1（A2 签名补 sid）/ I2（entity 永不挂 sources 协议收口，防 A6 短路与锚定约束冲突）/ I3（entity-type 枚举 SCHEMA 三处镜像漏 §2 表）/ I4（平铺判定序单向化）/ I5（B4 事实修正：两轮 5 张全专行、内联零先例 → 改钉专行二次拍板）/ I6（§2 tag 定义同步前缀语义）+ M1-M7（A2 跳过分支 journal 语义 / A4 diff 校验 / A5 扩返回结构 / 测试数字与缺口 / D2 表实测出入 / vault 尾置 / find-related 对 entity 验证局限）。总体判定 Ready after fixes。

---

## 1. 批次总览：四模块

| 模块 | 内容 | 覆盖 | 触 pv | review |
|------|------|------|:--:|------|
| **A. engine 机械命令** | 6 项新命令/增强（compile.py ×4 + ingest_front.py ×1 + 派生防误 ×1） | BL-39 / 40(engine) / 44 / 46① | 否 | 模块级一次 |
| **B. 协议判据与措辞** | AGENTS 5 处 + SCHEMA 5 节（§2 / §6.2 / §6.4 / §8.2 / §15） | BL-40(协议) / 41 / 42 / 43 / 45 / 44②(§1③) | **是**（一次） | 模块级一次 |
| **C. 流程文档** | 飞书 SOP + refs/ingest.md | BL-42(SOP) / 44(用法) / 46② | 否 | 随 D review |
| **D. 回填与验收** | 两 vault pv migrate + 存量 entity 卡 + 新命令真跑验收 | BL-41(回填) | — | final whole-branch |

执行序 A → B → C → D：engine 命令先落地，协议文字引用的命令名有据；触 pv 集中 B 一次；D2 的 entity 回填全流程走新命令（生产首跑即验收）。

---

## 2. 模块 A：engine 机械命令

### A1 `compile.py --find-related <slug> [vault]`（BL-40 检索前置）

**语义**：只读检索命令。读 staging 卡（`.staging/<slug>.md`；不存在则回退 wiki 卡）frontmatter 的 `tags` / `aliases` / `title` + 正文双链，按 AGENTS §2 四启发式扫全库 wiki 卡，输出候选清单。`<vault>` 尾置缺省 cwd（对齐既有 CLI 约定，B2/M6）。

**四信号实现**：

| 信号 | 实现 |
|------|------|
| 共享 tag | 精确相等 **或前缀包含**（`domain/ai` 命中 `domain/ai/*`）——对齐 F4「成员按 tag-of 反查含子 tag」先例 |
| alias 重叠 | 大小写不敏感（复用 `_card_aliases`） |
| 反链互指 | 候选卡正文含 `[[<slug>]]` 或本卡正文含 `[[<候选>]]` |
| 标题 token 交集 | 按空格/标点切 token 取交集（英文有效；中文天然弱，tags/alias 是主通道——协议如实说明，不假装覆盖） |

**输出**：候选清单（命中信号数降序，同数按 slug 字典序），每张标命中信号。不写盘、不进 journal。

**定位**：编卡检索统一入口——写完主卡 staging 后必跑（B2 协议化），c 网络融入 / d 关联卡从清单出发。

### A2 `compile.py --append-related <sid> <link-slug> <to-slug> [<to-slug>...] [vault]`（BL-39 反链机械命令）

**语义**：把 `[[<link-slug>]]` 追加到 N 张 **wiki 既有卡** 的 `## 相关` 下。一次调用覆盖 §1②d 典型场景（本批 1 张新卡 → 5-15 张关联卡）。`<sid>` 定位 journal 文件（`<vault>/.session/<sid>.jsonl`）；`<vault>` 尾置缺省 cwd。

**逐张目标卡流程**（跳过分支 journal 语义钉死，M1）：

1. 目标卡 `.staging/<to-slug>.md` 已存在（本批已被手编）→ **跳过 + 提示 agent 手工并入，不写 journal 行**（scope 钉死 wiki 既有卡，避免 staging 覆盖冲突；无变更无行）；
2. 读 wiki 卡 → 乐观锁检查（磁盘 hash ≠ manifest 记录 → **写 journal `skipped:conflict` 行**（baseline=磁盘现值、new=null，对齐手编语义 §3）+ 报告，**不阻塞其余**）；
3. 写 staging 副本：`## 相关` 段追加 `- [[<link-slug>]]` 行——**幂等**（已存在则跳过该卡，无变化 → **不写 journal 行**）；卡无 `## 相关` 段 → 正文末尾自动创建（对齐模板结构）；
4. append journal 一行：`action=updated`、`baseline_content_hash`=manifest 现值、`new_content_hash`=staging 重算、`raw=""`、`tokens=0`、`model="engine"`；
5. **不 bump `updated`**（§14 非实质变更——机械追加与手编同口径；`_has_substantive_change` 已排除 `## 相关` 节，审查查证自洽）。

**不进本命令**：`conflicts` 标注（语义判断，保持手编）。

### A3 `compile.py --journal-append <sid> <card> <action> [--raw <path>] [--tokens N] [--model M] [vault]`（BL-44②）

**语义**：agent 只声明 card / action / raw / tokens / model，**hash 全由 engine 算**（`<vault>` 尾置缺省 cwd）：

- `baseline_content_hash`：`created` → `null`；`updated` → manifest 当前值（写前乐观锁基线）；`skipped:*` → 读 wiki 卡磁盘现值；
- `new_content_hash`：读 staging 卡按归一口径（`compute_file_hash`）算；`skipped:*` → `null`。

**校验**：`created` / `updated` 要求 staging 卡存在（缺失 → 报错 rc=1，堵「journal 写了卡没写」的账实不符）；`skipped:*` 允许无 staging。

**DRY**：journal 行写入抽 helper `_append_journal_line(sid, vault, entry)`，A2 复用。

**同卡多行**：agent 对同卡先 `created` 后补改再 `updated` 属正常流——`commit_session` 对同卡多行取 last-wins（既有行为，审查查证 L1084-1090），测试钉住。

**收益**：从根上消除 hash 口径手算出错面（两轮实测：首轮靠读 engine 源码确认口径、一次手滑 `tags-note` 杂字段）。

### A4 `ingest_front.py --normalize-md <src_dir> <dest_dir> [--strip-keys k1,k2]`（BL-44①）

**语义**：飞书型批量 md 归一化专用薄命令。`<src_dir>/{index.md, images/}` → `<dest_dir>/{index.md, images/}`：

- **删 frontmatter 噪音键**（默认 `html_blocks,images`，`--strip-keys` 可扩展）——**行级删除，不做 YAML 解析重序列化**（raw 是保真层，重序列化会规范化格式破坏保真）；
- **防御（M2，diff 校验，不依赖「单行值」假设）**：删键前后各跑一次 `parse_card` 做字段级 diff——结果须为「仅少指定键、其余字段不变」才放行落盘；否则（多行折叠值删不干净等异常形态）报错不落盘（`_parse_frontmatter` 对残缺形态静默防御不抛异常，「解析失败」不能作判据）；
- **images 全量拷**（含正文未引用的 orphan，对齐 SOP「全量保真」）；无 images/ 目录则跳过图拷；
- **报告**：删了哪些键 / 拷图数 / **缺 h1 警告**（检测报告不自动加，agent 决定）；
- **byte-preserving**：`read_bytes` / `write_bytes`，不碰行尾（对齐 `place_raw_images` 先例）。

**替代**：两轮 19 篇 raw 逐字 Write ~70KB 的 95% 无变化复制；agent 从此只编排 dest 路径（B2 深层级信源隔离路径仍是 agent 定）。

### A5 plan 输出打印 `batch_limit` 生效值（BL-46①）

改两处（M3）：`plan_compile` 返回 dict 加 `batch_limit` 字段（现仅函数内局部变量，返回结构不含）+ `_print_plan` 打印 `batch_limit: <生效值>`。评估批白做分批规划的教训（文档默认 10、config 覆盖 20）从根上消除——plan 自己报实际生效值。

### A6 `_derive_sources_fields` entity 短路（BL-38 同型防误兜底）

B3 判据钉死 entity 是**纯派生聚合卡**（无 raw sources，§15 三层分工）。BL-38 只对 `card_type=="topic"` 短路强制 manual——若 agent 误给 entity journal 填 `raw`（BL-38 的 topic 场景重演），fallback_raw 分支会误派 `origin=raw path`。同型硬兜底：短路判断 `card_type in ("topic", "entity")` 永远返回 `("manual", {}, "")`。四入口（commit/sync/recover/rederive）已统一传 `card_type`（BL-38 接线），改一处判断即可。

---

## 3. 模块 B：协议判据与措辞（触 pv · 一次）

### B1 AGENTS §1②a 决策树扩展——平铺/聚合判定序（BL-42）

判据③「唯一性」现措辞「已有 source 卡覆盖此 raw？是 → 并入既有卡 `sources`」——聚合入口开着但无判据。改为**单向判定序**（I4 修订：原三触发与「独立成篇一律平铺」可对同一文档（有标题的 part 2）同时命中给出相反裁决，改为先判独立成篇、终判短路）：

> ③ **唯一性**——已有 source 卡覆盖此 raw？是 → 按判定序处理：
> - **先判独立成篇**：有独立标题 + 完整正文（无论长短，含同篇 part 2/续篇）→ **平铺新建 source 卡，终判**（slug/tag 与系列前篇呼应，如 `-part2`，图谱自然聚合）；
> - **非独立成篇** → **并入**既有卡 `sources`，仅限三形态：**①** 无独立标题的碎片/片段；**②** 主文档的附录/番外/引用材料；**③** 同一论题的增量短更（不构成完整文章的短补充）。
> 否（无卡覆盖）→ 建新 source 卡。
>
> （注记：compile-time RAG 无 ranking，命中粒度=读取粒度=token 成本粒度；「持续更新」信源下重编影响面平铺锁单篇 vs 聚合 ×N；status/confidence/stale 按卡粒度独立演化；图谱双链按节点粒度可导航可 lint。四维依据全文见登记册 BL-42。）

### B2 AGENTS §1② 编卡序 + §2——检索前置 + 命令化措辞（BL-40/39）

- **§1② 编卡序加「第 0 步」**：写完主卡 staging 后，**必跑** `--find-related <vault> <slug>` 出候选清单；c 网络融入与 d 关联卡都**从清单出发**（替代「靠上下文记忆」——两轮 c 动作退化为纯反链的根因）。
- **§1②d 措辞**：反链追加**优先走** `--append-related`（engine 机械命令：乐观锁 + staging + journal + hash 一条龙）；conflicts 标注保持手编。
- **§2 选取规则同步**：候选集来源改为「`--find-related` 输出（四启发式与 §2 一致，单一真相源）」；§2 保留四启发式**定义**（命令的实现依据），删去与命令输出重复的选取描述；**共享 tag 定义同步升级**为「精确相等或前缀包含（`domain/ai` 命中 `domain/ai/*`，对齐 F4 成员反查含子 tag）」——A1 实现口径与 §2 定义必须一致（I6，防文档镜像漂移）。

### B3 SCHEMA §6.2 + §15——entity 判据体系（BL-41）

**§6.2** 枚举 8→9：`person | org | product | tool | benchmark | paper | project | other`（向后兼容加值，零存量迁移；engine 零改动——`entity-type` 无枚举 lint 校验，纯文档约束）。**枚举在 SCHEMA 出现三处须同步**（I3 镜像契约）：§2 type 表（L57 `entity-type（枚举：…）`）+ §6.2 模板注释（L264）+ §6.2 锁定声明（L280）。

**entity sources 协议收口（I2）**：entity 卡**永不记 frontmatter `sources`，一律纯派生聚合**（`origin=manual`、`raw_hashes={}`）——在 AGENTS §1②「派生卡 sources 锚定」bullet 与 SCHEMA §8.2「衍生卡分两类（跨任意 type）」处显式排除 entity，防 agent 依锚定约束给 entity 挂 sources 后被 A6 短路强写 manual 造成 frontmatter 与 manifest 脱节。实体的一手文献走 source 卡（决策树「独立完整文献 → source」），entity 聚合 source 卡（paper 型经正文 `primary-source` 反链，同构）。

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

### B4 AGENTS §1②b——证据出处格式钉死（BL-43，2026-08-15 二次拍板钉专行）

**事实修正（I5，对抗审查实测）**：复盘登记 BL-43 称「部署批专行 vs 评估批内联两种格式」系**误记**——vault 实测 5 张 concept 卡（部署批 quantization / knowledge-distillation + 评估批 llm-benchmark / llm-as-a-judge / human-preference-evaluation）**全部为专行格式**，内联零命中。两轮 agent 自发收敛到了同一种格式；真问题是「协议未钉、统一纯属巧合，第三批可能漂移」。登记册 BL-43 条目同步订正（D2 收口时）。

钉**专行**（把自发惯例明文化；存量 5 张零迁移全合规）：

> concept 正文引 source 作证据出处用**专行格式**：观点写正文，出处集中一行 `证据出处：[[<source-slug>]]`（多源空格分隔）；不内联嵌句。

### B5 AGENTS §2.6 + SCHEMA §6.4——topic zone ① 静态列表免手写（BL-45，C1 修订）

**F4 锚点机制约束（对抗审查 C1 查证）**：`_regen_topic_body` 以 **Dataview 围栏块为唯一锚点**（无围栏 → 整卡跳过重生）；`_strip_trailing_static_section` 剥除规则是「head 中首个 `## ` 行起剥除」（无 `## ` 头的裸文本占位会被当 intro 永久保留）。故占位形态必须**钉死**，否则按字面实施产出永久残缺 topic 卡。

- **占位形态（唯一合法形态，写进 AGENTS §2.6）**：
  - zone ①：保留标准标题行 `## 成员卡（静态列表 · Agent 可读，编译期双写 · 全量）` + 单行占位内容（如 `（成员列表由 commit F4 机械重生填充）`）——带 `## ` 头才会被剥除重写；
  - zone ②：**完整写出 Dataview 块**（照 §6.4 模板抄，`tag-of` 填实际值）——它是确定性文本且是 F4 锚点，**不能占位**；
  - zone ③：agent 语义选卡照旧。
- §2.6「agent 编 topic 时写全三区」→「agent 编 topic 时写**一句话简介 + zone ② Dataview 块（照模板）+ zone ③ 导读**；zone ① 只写标题行 + 占位行——手写静态成员列表是**立刻失效的缓存**（staging 无读者，commit F4 立即整段重写；评估批实测手写 16 行抄错 1 行）」。
- SCHEMA §6.4 模板 zone ① 示例改「标题行 + 占位行」形态。
- **engine 无需改**（C1 修法 a：钉占位形态而非加固 engine）；测试钉住：① 端到端——新 topic 按合法占位形态 → commit → F4 重生三区完整（占位行消失、成员列表填充）；② 对照——裸文本占位（无 `## ` 头错误形态）不被剥除的行为钉住（防未来「善意」改成裸占位）。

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

| 候选 | entity-type | 提及现状（对抗审查 grep 实测修正，M5） | 预期 |
|------|------|------|------|
| Easy Dataset | tool | 3 张 source 卡（数据集生成 / 自动+盲测同卡 eval-auto-and-blind / 垂直领域评估 vertical-domain-eval） | 建 ✓ |
| MMLU | benchmark | 4 张卡提及（llm-benchmark + eval-benchmarks / eval-knowledge / eval-vision） | 建 ✓ |
| Ollama | tool | **4 张**卡提及（why-local-deploy / deploy-deepseek / vs-vllm / quantization） | 建 ✓ |
| vLLM / DeepSeek | tool / org | 实测定（不足 3 不建——判据自身一致性的检验） | 视实测 |

- entity 卡**纯派生**（无 raw sources，`origin=manual`，与 topic 同类聚合层——A6 加 entity 短路兜底防 journal 误填 raw，与 BL-38 topic 同型）；
- journal `raw=""`（AGENTS §1③ 纯派生卡语义）；
- **全流程走新命令**：agent 正文 grep 验证提及数（**判据计数主体**，M7：提及是正文文本不产生 alias/反链信号，`--find-related` 对新 entity 卡信号弱——tags 连通是**补充**信号非验证手段）→ 编卡（简面，含 §6.2 frontmatter）→ `--append-related` 给提及它的 source 卡补反链 → `--journal-append` → `--commit`。A2/A3 首跑即生产用途，替代专门 smoke；
- 回填后跑一次 C1 步骤 6 的 query 抽查（「Easy Dataset 是什么、哪些实践围绕它」沿双链走通）。

### D3 全批验收

- pytest 全绿（基线 234 passed + 5 skipped，预计 +20 → ~254）；
- 两 vault lint：0 新 finding（vault-test 余 7 条既有 `raw_hashes_stale` 测试数据漂移非本批引入）；
- 新命令输出样例（find-related 候选清单 / normalize-md 报告 / journal-append 行）录进 plan 执行记录；
- CLAUDE.md「当前状态」追加本批段落（pytest 计数 / lint rule 数——本批**不加 lint rule，21→22 后保持 22**）。

---

## 6. 测试计划（预计 +20 → ~254）

| 命令/行为 | 测试 | 数 |
|------|------|---|
| A1 `--find-related` | 五信号各 1（tag 精确 / tag 前缀 / alias 大小写 / 反链互指 / 标题 token）+ 命中数排序 + 空候选 + CLI 参数错误 rc=1 | 8 |
| A2 `--append-related` | 追加成功 / 幂等（已存在跳过不写行）/ 无 `## 相关` 自动建段 / 乐观锁冲突写 `skipped:conflict` 行不阻塞 / staging 已有跳过不写行 / journal 行字段 | 6 |
| A2 × commit 集成 | `--append-related` → `--commit` 端到端：updated 不 bump + manifest content_hash 更新（M4：此二者是 commit_session 行为，须跑 commit 断言） | 1 |
| A3 `--journal-append` | created（baseline null）/ updated（baseline=manifest）/ skipped（new null，无 staging 允许）/ staging 缺失 rc=1 / 同卡多行 last-wins（M4） | 5 |
| A4 `--normalize-md` | 删键 + 缺 h1 报告 / images 全拷含 orphan / CRLF byte-preserving / diff 校验拦异常形态（删后字段级 diff ≠ 仅少该键）报错不落盘 | 4 |
| A5 plan | `plan_compile` 返回含 `batch_limit` + 输出打印 | 1 |
| A6 entity 短路 | commit 回归：entity journal 误填 raw 仍 origin=manual / sync 或 rederive 入口 entity 短路（四入口至少再钉 1，M4） | 2 |
| B5 端到端 | 新 topic 合法占位形态（zone ① 标题+占位行 / zone ② 完整 Dataview）→ commit → F4 重生三区完整占位消失 / 裸文本占位（无 `## ` 头错误形态）不被剥除的对照钉住（C1） | 2 |

合计 ~29 个用例（预计净增 20-22 个测试函数）。

---

## 7. 风险与已知边界（设计内消化，不留暗坑）

1. **A2 scope 钉死「wiki 既有卡」**：目标卡本批已有 staging 手编版本 → 跳过 + 提示 agent 手工并入（避免 staging 覆盖冲突；§1②d 场景本来就是既有卡，新卡自身的反链在编卡时写）。
2. **A4 防御用字段级 diff 校验**（M2）：不依赖「飞书键值皆单行」经验假设（vault 内已是清洗后形态无法复核源形态）；删键前后 `parse_card` diff ≠ 「仅少指定键」→ 报错不落盘。
3. **B4 专行格式存量零迁移**：5 张既有 concept 卡全合规（审查实测），新约定纯增量约束。
4. **`--find-related` 中文标题信号天然弱**：token 化对中文无效，tags/alias 是主通道——协议如实说明，不假装覆盖；对无 tag 连通的新 entity 卡信号弱（M7），判据计数靠 agent 正文 grep。
5. **A2 journal `model="engine"` / `tokens=0`**：机械操作的诚实记录，log.md 可辨识（非 LLM 操作零 token 是事实陈述）。
6. **entity 存量回填 alias 冲突风险**：实体名（如 MMLU）与既有卡 alias 撞 → plan 预检会报，逐张验证后处理。
7. **B5 占位形态唯一合法**：zone ② Dataview 块不可占位（F4 唯一锚点）；zone ① 占位必须带 `## ` 标题头——协议钉死 + 对照测试钉住（C1）。

## 8. 明确不做（out of scope）

- **不加 entity 相关 lint rule**（判据是 agent 语义判断入口，机器数「提及」误报面大；`isolated_source` 兜底已够）；
- **`conflicts` 标注不进 `--append-related`**（语义判断保持手编）；
- **BL-37 zone ③ 导读选卡不变**（agent 语义工作，BL-45 只免 zone ① 静态列表手写，zone ② 照模板抄、zone ③ 照选）；
- **不迁移存量 concept 卡格式**（B4 钉专行后 5 张存量天然合规，零迁移）；
- **B5 不加固 engine 重生逻辑**（C1 修法 a：钉占位形态即可，不给 `_regen_topic_body` 加无锚点重建分支——现库 topic 卡全有 Dataview 块，无锚点是违规形态，用协议 + 对照测试防）；
- **lint `--fix` 自动修仍不做**（M5 评估剔除决议不变）。

## 9. 验收清单

- [ ] 模块 A：6 项落地 + 测试全绿（pytest ~254 passed + 5 skipped）
- [ ] 模块 B：AGENTS/SCHEMA 修订（含 entity-type 三处镜像 + entity sources 排除 + B5 占位形态）+ 触 pv + 两 vault force migrate（`protocol_stale` 清零）
- [ ] 模块 C：SOP 六处 + refs/ingest.md 三处修订（Skill 自闭环复核——无 docs 引用）
- [ ] 模块 D：entity 存量回填 ≥3 张（Easy Dataset / MMLU / Ollama）+ query 抽查走通 + 两 vault lint 0 新 finding
- [ ] 登记册 BL-39…46 全 ✅ + BL-43 条目事实订正（「评估批内联」误记 → 实测全专行）+ 维护日志条目 + CLAUDE.md 状态段更新
- [ ] 产品 repo + vault 各自 git commit（vault 按批提交惯例）

---

*spec 结束。实施 plan 由 writing-plans 产出；执行中偏离本设计须回本文件修订（单一真相源）。*
