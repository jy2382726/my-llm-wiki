# 设计 spec：raw 文件名标题化（BL-57）

- **日期**：2026-08-23
- **状态**：v1.0（方案呈报 + 两项裁定已获批；待用户复核 spec）
- **前置实证**：2026-08-23 会话（BL-56/54-55 收口后追加调查）
- **关联**：BL-54/55（raw 双轴 tag 体系，spec `2026-08-21-bl54-55-raw-tag-namespace-design.md` v1.1）、BL-56（wiki tag 前缀改名批）

## 0. 背景与问题

### 0.1 问题实证

- vault `raw/` 下 **190 个 md 文件全部名为 `index.md`**（vault-test 另有 6 个 index.md + 3 个扁平 slug 名 md）。
- 成因：协议文档化的 B2 目录式约定（`refs/ingest.md`）：带图源 = `raw/<type>/<id>/index.md`（目录里 index.md + images/）。飞书文档库（code秘密花园）190 篇全部带图 → 全部落此形态。
- 文档标题**一直存在**，只是不在文件名上：目录名即标题（`…/理论：什么是_RAG/index.md`），frontmatter 有 `title:`，正文有 h1。
- Obsidian tag 面板搜索结果只显示**文件名** → 点 `raw/ai/rag` 等 tag 出来一排 "index" 无法区分；Ctrl+O 快速切换器同样搜不到标题。

### 0.2 用户批准的方案（2026-08-23 两项裁定）

- **方案 A**：B2 目录式文件名改用文档标题（同目录 rename），同时改约定/引擎/判据，迁移存量，未来入库不再出现。
- **裁定①**：标题空格 → 下划线（与目录命名风格一致；markdown 链接免空格编码）。
- **裁定②**：三级取值链都取不到标题 → 保留 `index.md` 不动 + 迁移报告点名 + lint 新 rule 持续揪出（不硬阻塞、不静默）。

## 1. 目标 / 非目标

### 目标

1. 目录式 raw 文件名 = 文档标题（sanitize 后）；tag 面板、Ctrl+O、全局搜索均显示可辨识标题。
2. 名称来源健壮：不依赖任何单一来源（目录名/元数据/正文标题任一存在即可），取不到时 fail-safe + 可见。
3. 未来入库三入口全部防复发：约定、工具、lint 三层。
4. 存量迁移：双仓 rename + 卡联动 + manifest 同步，raw 内容字节零变化。

### 非目标

- **扁平形态**（`raw/<type>/<id>.md`，无图单文件，文件名 = 英文 slug）：可区分、不重复，不属于本问题；标题化另立批次（如需）。
- 不动 raw 正文内容字节（纯 rename + 卡内路径串重写）。
- 不改 tag 体系（BL-54/55 已收口）：本批后 raw tags 应**一根毫毛不动**。

## 2. 命名规则（存量迁移与未来入库同一条链）

### 2.1 三级取值链 + 兜底

对任一待命名 raw 文件，按序取第一个非空、sanitize 非空的：

| 优先级 | 来源 | 说明 |
|---|---|---|
| 1 | frontmatter `title:` | 入库元数据，最权威 |
| 2 | 正文首个 `# h1` | markdown 惯例；归一化管道本有「缺 h1 报告」约束 |
| 3 | 所在目录名 | 目录式布局目录名通常即标题；天然已是文件系统安全形态 |
| 兜底 | 全部失败 | 保留 `index.md` 不动 + 进迁移报告 + lint rule 揪出（裁定②） |

### 2.2 文件名 sanitize（独立 helper，同族不同则于 `_sanitize_tag_segment`）

1. 空格 / 全角空格 → `_`（裁定①）。
2. Windows 非法字符 `<>:"/\|?*` 及控制字符 → `_`（**替换**而非删除，保可读长度）。
3. 全角冒号 `：` **保留**（Windows 合法；与现有目录名一致。区别于 tag 段 sanitize 的 `：→_`——那条受 Obsidian tag 语法约束，文件名只受 Windows 约束，不得整体复用）。
4. 去首尾空格、去结尾 `.`。
5. 截断至 80 字符（实测 rename 后最长路径约 170 < 260，留足余量），截断后重复一次规则 4（截断切口可能落在结尾空格/点上）。
6. 结果撞 **Windows 保留设备名**（CON/PRN/AUX/NUL/COM1-9/LPT1-9，大小写不敏感）→ 追加 `_`。
7. 结果为空串 → 该级视为取值失败，降级到下一级；三级全空走兜底。

### 2.3 碰撞检查

- 目录式一目录一文，目录内天然无碰撞；防御性检查：目标文件名已存在且不是待改的 `index.md` → 不改 + 进报告（人工裁定）。

## 3. 引擎与工具改造

### 3.1 路径轴分档判据：从「文件名」改为「目录深度」（关键坑）

现状 `compile.py` `_path_axes_for_raw`（:715-727）：`parts[-1] == "index.md"` 是目录式判据——若只 rename 不改判据，190 篇会被全部误判「扁平」→ 下次盖章 src/topic 轴被批量抹掉，**tag 分类结构塌掉**（silent 事故）。

改造为纯目录深度（与文件名彻底解耦）：

- 目录段（`raw/<type>/` 与文件之间的段数）≥ 2 → 语义树 → `[raw/type/, raw/src/, raw/topic/]`
- 目录段 == 1 → id 目录式 → 仅 `raw/type/`
- 目录段 == 0 → 扁平 → 仅 `raw/type/`

**等价性论证**：旧判据下目录式必以 index.md 结尾、深层非 index 文件被误判扁平（bug 空间）；现存文件（vault 190 全深层 index + vault-test 3 深层/3 浅层 index + 3 扁平）新旧判据结论完全一致，零行为差异实例。函数注释同步改写。

### 3.2 `--place-raw-images`：与文件名解耦

现状硬定位 `raw/<type>/<id>/index.md`。改为**定位目录内唯一 md 文件**；目录内 0 个或 >1 个 md → fail loud（报告）。此后工具逻辑不再知道也不关心文件名。

### 3.3 `--normalize-md`：目标侧标题化

- 源侧**不动**（读 `src/index.md`——那是飞书导出格式，上游不变）。
- 目标侧写 `<dest>/<标题>.md`（标题走 §2.1 同一条链，从源 md 取）+ images 拷贝逻辑不变。

### 3.4 新增存量迁移能力（实现形式 plan 期定）

- 单文件 rename（os.replace）+ `.compile-manifest.json` 路径键同步 + 受影响卡报告；
- 卡联动重写（190 张 source 卡 frontmatter `sources:` + 正文 `## 原文` markdown 链接的旧路径串 → 新路径串）为机械替换；实现形式（engine 子命令 vs 编排脚本 + 双遍锚定 sed，参照 BL-56 先例）与卡 content_hash/manifest 同步机制 **plan 期从 BL-56 实作中提取核对后定**。
- 迁移报告口径：成功 / 跳过（无标题 / 碰撞 / 其他）分计数 + 跳过清单逐条列原因，不静默。

### 3.5 lint 第 28 条 rule：`raw_index_filename`

- 判据：目录式 raw（目录段 ≥ 1）下文件名仍为 `index.md` → finding（= 未走标题命名）。
- 语义：约定（文档）+ 工具（自动）+ lint（兜底揪漏网）三层防复发。
- lint docstring 计数 27 → 28；CLAUDE.md「27 rule」状态行同步（阶段事实变化）。

## 4. 协议文档联动（Skill 自闭环铁律：禁引本项目 docs，内容内联）

| 文件 | 改点 |
|---|---|
| `protocol/SCHEMA.md` :114 | 路径轴分档描述：形态示例 `…/index.md` → `…/<title>.md`，判据文字同步目录深度 |
| `protocol/SCHEMA.md` :190 | `sources` 字段两形态：B2 目录式 `raw/<type>/<id>/index.md` → `raw/<type>/<id>/<title>.md` |
| `refs/ingest.md` :16 | B2 约定：带图写 `<title>.md`；标题取值链一句内联 |
| `refs/ingest.md` :21 | 飞书批量：目标侧写 `<标题>.md` |
| `refs/ingest.md` :24 | 「compile 读 raw rglob 自动同步」段的形态示例 |
| `refs/lint.md` | rule 枚举 27→**28**（BL-54/55 已升至 27，本批再 +1） |

- AGENTS.md 经 grep 无 index.md 硬编码，预计不改；若 plan 期发现则同批处理。
- **pv 影响**：SCHEMA 变 → protocol_version 变 → 两 vault force migrate（BL-56 先例同款，回填卡 protocol_version）。

## 5. 存量迁移编排

1. 引擎/协议/测试全部就位（TDD 先行，pytest 绿）。
2. 双仓批量 rename：vault 190 + vault-test 6（预期全成功；报告若有「跳过」逐条人工核）。
3. 卡联动：vault 190 张 source 卡 `sources:` + `## 原文` 链接重写（vault-test 对应张数）。
4. manifest 同步 + force migrate（pv 回填）。
5. 双仓 git 各自提交（vault / vault-test 独立仓纪律）。

### 验证口径（全部须实测通过）

- **raw 内容字节零变化**：git status/diff 识别为 100% rename（`git diff -M` 抽查 + 计数）。
- **tags 前后不变**：rename + 判据改造后 `--sync-raw-tags`/commit 重算，路径轴结论与迁移前一致（语义树三轴维持）；lint 双 vault **0 finding**（含新 rule——存量应零命中，命中即迁移漏网）。
- **pytest** 基线 289+5 → 新增测试后上涨，全绿。
- **`[[index` 裸链检查**：双仓 grep `[[index` 零命中（若有 Obsidian wikilink 引用 raw 文件，逐一处理——预期零，源 md 链接为 http 形态）。
- **Obsidian 实看检查点**（用户协作）：tag 面板点 `raw/…` tag → 结果列表显示中文标题；Ctrl+O 输标题可命中。

## 6. 测试策略（TDD）

1. 判据改造：语义树（深 2+）/ id 目录式（深 1）/ 扁平（深 0）三形态分档；rename 前后同路径 tags 不变（判据解耦回归）。
2. sanitize：空格、半角冒号、全角冒号保留、结尾 `.`、超 80 截断、保留名（`CON`）、全非法降级、碰撞，各 ≥1 测。
3. 取值链：三级顺序（title 优先于 h1 优先于目录名）、三级全空兜底保留 index.md，各 1 测。
4. `--place-raw-images`：目录内唯一 md 定位（非 index 名也能规整图链）；0/多 md fail loud。
5. `--normalize-md`：目标侧产出 `<标题>.md`。
6. lint `raw_index_filename` 正/反例。

## 7. 风险与边界

| 风险 | 处置 |
|---|---|
| 判据不改先 rename → tags 塌 | §3.1 判据改造是**前置项**，迁移步骤强依赖引擎就位（TDD 顺序保证） |
| Windows 路径长度 | 实测最长约 170 < 260；80 字符截断兜底 |
| 保留设备名 / 非法字符 | §2.2 规则 2/6 |
| 卡 hash / manifest 同步 | 复用 BL-56 卡批量重写先例机制（plan 期提取核对） |
| Obsidian wikilink 引用 raw | 迁移前 grep `[[index` 预检 + 零命中验证 |
| INDEX.md / log.md 旧路径 | INDEX 由 commit 自动重生（自愈）；log.md 历史留痕不改（与 BL-56 处理一致） |
| 协议文档自闭环 | §4 改动内容内联，禁引 spec/plan/BL 编号（Skill 文档内） |

## 8. 登记与后续

- 登记册（`docs/backlog/future-work-and-tech-debt.md`）新行 **BL-57**（编号以登记时实际顺延为准）。
- 批次收口后：CLAUDE.md 状态段「27 rule」→「28 rule」、pytest 基线随实测更新（阶段事实变化，符合状态段纪律）。
- 真实链路验证（与 BL-54/55 遗留 #3 同点）：下个入库批次实际观察新约定落盘形态。
