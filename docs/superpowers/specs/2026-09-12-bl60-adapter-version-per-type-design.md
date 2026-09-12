# BL-60 根治设计：manifest `adapter_version` 单值 → per-type 映射

> **状态**：已实施（2026-09-12，实施 plan `2026-09-12-bl60-adapter-version-per-type.md`）
> **日期**：2026-09-12
> **来源**：[登记册 BL-60](../../backlog/future-work-and-tech-debt.md)（2026-09-12 Archify 调研报告入库批次实测登记）
> **关联**：BL-50（`adapter_stale` lint rule 引入，暴露本张力）/ BL-36（`_derive_sources_fields` 四入口统一派生——本批兑现其单点改红利）/ BL-53（「零编卡规则影响」的 pv force-migrate 先例）

---

## 0. 问题重述

manifest 的 `adapter_version`（下称 av）是**单值**字段：`_derive_sources_fields`（compile.py:694）只记主源 `sources[0]` 所属 type 的 adapter 指纹。而 lint `adapter_stale`（lint.py:485，BL-50 引入）对卡锚定的**全部** raw 按各自 type 逐项比对这**一个**值。多源卡 sources 跨 >1 raw type 时（如 4 web + 1 doc），非主源 type 必失配且**重编无法消除**（av 重算仍只记主源单值）→ 永久无解 warning，违背「lint 0 finding」验收口径。

2026-09-12 Archify 批次首踩：`agent-skills` 概念卡按 AGENTS §2 多源演化锚入 doc raw → lint 报 `adapter_stale(doc)`；当批最小化处置为撤 sources 锚定、保双链（过渡约定）。过渡处置有隐性代价：**sources 锚定是机器契约，raw_hashes 变更检测全靠它**——撤锚后该 raw 变更不再触发此概念卡的重审信号（双链对人眼可见、对机器不可见）。

**根治理由（用户裁定）**：当前未普遍暴露只因信源同质（主 vault 以飞书 web 型为主）；信源多元化是既定方向，跨 type 多源卡会越来越多，单值 av 与全类型检测的口径错位将持续制造「噪声 or 盲区」的二选一。

**三选一取 ②**（① lint 判据收窄主源——治标且放弃检测力；② av 升级 per-type 映射——治本；③ 协议限制同 type 演化——语义收紧回避）。

## 1. 用户拍板记录（2026-09-12 brainstorm 三问）

| # | 分叉 | 拍板 |
|---|------|------|
| 0 | 宏观路线 | **② 映射化根治**（信源多元化论据，见 §0） |
| 1 | 旧格式兼容 | **干净切换 + 显式迁移**——engine 新逻辑只认 dict；旧 str 由 lint 专项提示 + plan 自愈双通道兜底；否决读侧自动归一（不留永久 legacy 分支） |
| 2 | 验收回锚 | **agent-skills 恢复 doc raw 锚定**——撤销过渡处置、恢复机器契约，兼作真实场景端到端验收 |
| 3 | pv 捎带 | **捎 BL-57 N1**（sanitize 句补「保留设备名追加 `_`」）+ **捎 BL-51 B-M3**（append-related 幂等出口枚举进协议文档） |
| 4 | 失联豁免静默边界（对抗审查 A-F1 修复的裁量，2026-09-12 复核轮） | **豁免 + `raw_lost` 扩查 origin**——adapter 检查跳过失联 raw（防镜像误报），同时把存在性真信号补到 origin 维度，消「rederive 后主源悬空无信号」边界 |
| 5 | project-overview.md 处置（同轮） | **A 全同步**——av 行 + rule 计数 + raw_lost 判据行（§4 触面表所列） |

## 2. 目标 / 非目标

**目标**：
- manifest av 忠实记录卡锚定的**全部** type 的 adapter 指纹（映射形态）；
- lint `adapter_stale` 对**存在的**锚定 raw 全类型检测力保持且**可满足**（跨 type 多源卡 lint 0 可达；失联项豁免见 §3.3）；
- plan 匹配口径同步映射化（顺带修正既有不精确：跨 type 卡现在能为它锚的每个 type 正确 vouch）；
- 旧格式显式迁移（两库一次性）+ 自愈通道（未迁移 vault 不损坏）+ 外部用户指引（upgrade.md）；
- 恢复 agent-skills 的 doc raw 锚定，过渡约定作废；
- 配套补齐存在性信号：`raw_lost` 检查集扩含 `origin`（拍板 #4）——消「rederive 后主源悬空静默」边界。

**非目标**：
- 不改 adapters/*.md 本身、不改 sources 字段语义、不改 6 类 raw type 封闭集；
- 不做读侧 str→dict 自动归一（拍板 #1）；
- 不动 protocol_version 机制（pv 变更属文档描述更新的例行后果，非机制改动）；
- 不重编两库任何卡（本批协议变更零编卡规则影响，见 §7）。

## 3. 设计

### 3.1 字段形态

```json
"adapter_version": {"web": "<sha256-of-adapters/web.md>", "doc": "<sha256-of-adapters/doc.md>"}
```

- **key = raw type**，value = 该 type 的 adapter 文件当前指纹（`compute_adapter_version` 本身不变，变的只是聚合形态）；
- **映射项 = 卡 sources 中全部存在 raw 的 type 全集**——与 `raw_hashes` 同源派生、同「文件存在才记」口径（`_derive_raw_hashes` 先例）；同 type 多 raw 只一项（adapter 按 type 组织，per-raw 粒度冗余）；
- **字段恒为 dict**：manual 卡 / topic / entity 短路卡 = `{}`——消除 str/dict 混形（混形正是单字段承载两种语义的温床）；
- **旧 str = 待迁移态**：lint 走专项 rule（§3.3）、plan 恒不匹配（§3.3 自愈）；
- **检查集与映射口径对齐**：lint / plan 只对**磁盘存在**的锚定 raw 做 adapter 比对（§3.3 失联豁免）——否则「映射=存在源 type」×「检查集含 origin（不看存在性）」相乘，主源 raw 被删的卡会因 origin type ∉ 映射产生**新的永久误报**（BL-60 镜像回归，对抗审查 A-F1）。

### 3.2 写入端（单点改，四入口自动全通）

`_derive_sources_fields`（compile.py:694）av 推导改映射：

- `sources` 非空：遍历**存在的** source，按路径首段取 type，`av[type] = compute_adapter_version(...)`；
- `fallback_raw` 分支（sources 空 + journal raw 存在）：`{该 raw type: 指纹}`；
- `topic`/`entity` 短路：`("manual", {}, {})`（第三元素 `""` → `{}`）；
- 其余（manual）：`{}`。

四入口全走此 helper——sync（:1021）/ commit（:1635）/ rederive（:2015）自动生效；recover 注册块两处字面量 `"adapter_version": ""`（:2141/:2160）→ `{}`，函数 docstring 的「av 留空待下次 commit 重建」句同步。相关 docstring/usage 注释同步：compile.py :684-685、:695、:1009-1010、:1117、:1990-1991、:2385。

**搬运口袋注记（审查 A-F7）**：`rename_card` 改名时整条目搬运（`manifest[new] = dict(entry)`，:1898）不经 helper——旧格式 str 会随改名存活至 rederive，由 `adapter_version_legacy` + rederive 兜住，无需改代码。

### 3.3 检查端

**lint `adapter_stale` 重写**（lint.py:485-508）：

```python
recorded = entry.get("adapter_version", {})
if isinstance(recorded, str): → 走 adapter_version_legacy（见下），本 rule 不报（分流，防双报）
stale_types = {t for t in 存在的锚定 raw（raw_hashes 键 + origin，磁盘存在者）的 type 全集
               if recorded.get(t) != compute_adapter_version(t)}
```

- **失联豁免（显式设计，非顺带）**：raw 文件不存在则不参与 adapter 比对——对齐 `raw_hashes_stale` 的「失联走 raw_lost 不重复报」先例（lint.py:475-476 同款 `if not p.exists(): continue`）。不豁免则主源已删的卡因 origin type ∉ 映射产生**新的永久误报**（§3.1，审查 A-F1）；现状对照：旧 lint 对已删 origin 恒 match（同 type 指纹）静默——豁免后行为等价，**检测力无净损**；
- 检测力与 BL-50 初衷一致（对存在的锚定 raw 全类型），但现在**可满足**——写入端为每个 type 记了答案；
- manual（无锚定 raw）不涉及、archived 跳过；adapter 文件缺失豁免改精确口径：「**键存在且值为 `""`** 才与 cur `""` 相抵不报，**键缺失一律报**」（缺 key = 旧格式/异常态，rederive 后消除；与旧 lint 的唯一分歧角——缺 key 且该 type 无 adapter 文件——因 6 类 adapter 桩俱在而不可达，审查 A-F2/B-F13）；
- **配套扩展（拍板 #4）：`raw_lost` 扩查 origin**——检查集从「raw_hashes 键」扩为「raw_hashes 键 ∪ origin（≠manual）」，origin 指向不存在的 raw 也报。设计动机：§3.3 失联豁免把「主源已删」上的**假** adapter 信号拿掉，本扩展把**真**存在性信号补到 origin 维度（`raw_lost` 本就是存在性信号的独占归属，「失联走 raw_lost」由此真正完备）。细节：① 集合并集天然去重（origin 与 raw_hashes 指向同文件不双报）；②「全源失联=可归档候选 / 部分失联=仅警告」的判定基数改为**并集**；③ fallback 分支卡（origin 有值、`raw_hashes={}`）origin 失联从静默变报——行为增强非回归（旧代码该状态静默属检测面缺口）；④ frontmatter sources 悬空项（manifest 视角之外的声明失配）仍非本批——`raw_lost` 是 manifest 视角。

**新 rule `adapter_version_legacy`**（lint 第 **29** rule，warning）：manifest 条目 av 为 str（旧单值格式，含 `""`——新格式下 str 不再出现，检测无歧义）→「manifest adapter_version 为旧单值格式，跑 `compile.py --rederive-raw-hashes <vault>` 一次性迁移」。独立于 `adapter_stale` 的理由：迁移期一眼可辨「格式问题 ≠ 真 stale」；迁移完成后永久 0。archived 跳过（与其他 manifest rule 一致）。

**plan 匹配升级**（compile.py:1147-1153）：raw 侧 matched 条件改

```python
av_rec = entry.get("adapter_version")
matched = raw_hashes.get(rel) == h and isinstance(av_rec, dict) and av_rec.get(rtype) == av
```

- 旧 str 恒不匹配 → 该 raw 进 to_compile → commit 后自动写成映射（**自愈通道**：未跑 rederive 的 vault 逐批重编即就地迁移，不损坏）；
- 顺带修正既有不精确：旧逻辑跨 type 卡对非主源 type 的 raw 永远 vouch 不上（被主 source 卡掩盖）；新逻辑下跨 type 卡正确为自己锚的每个 type 背书。

### 3.4 迁移

- **工具 = 现有 `--rederive-raw-hashes`**（零新命令）：helper 改后它自动产出 dict、幂等（重算值 == 现值不改 entry）、不动 content_hash/protocol_version；
- **顺序铁律**：① 产品 repo 落 engine + 协议 → ② 两库 `--rederive-raw-hashes`（av 全量 dict 化）→ ③ 两库 pv force migrate（SCHEMA 字节变）→ ④ 验收（§6）。**migrate 前不设 lint 验收点**——协议字节已变，中间态 lint 必然全卡 `protocol_stale`（终态单点验收，审查 B-F1）；
- **外部用户**：`docs/guides/upgrade.md` 新增小节——pull 新引擎后对每个 vault 跑一次 rederive **+ `--migrate-protocol-version --force`**（pull 同时带来协议字节变，rederive 不动 pv，不配 migrate 则 lint 另报全卡 `protocol_stale`——后者 upgrade.md §3 既有指引）。不跑的后果 = lint 报 `adapter_version_legacy` + 全卡 `protocol_stale` + plan 全量 to_compile（不损坏，自愈路径仍在，审查 B-F6）。

## 4. 协议与文档触面（逐处）

**pv 覆盖内（AGENTS/SCHEMA——字节变即触 pv，两库 force migrate）**：

| 文件:行 | 现状 | 改动 |
|---|---|---|
| SCHEMA.md:83（§2.5） | 「`adapter_version` 按 raw type 算（compile.py commit_session，L3 口径）」 | 改「按锚定各 raw type 算、映射记各 type 指纹（§8.1）」 |
| SCHEMA.md:551（§8.1 示例） | `"adapter_version": "<sha256-of-adapter-md>"` | 改映射示例 `{"<type>": "<sha256>"}` |
| SCHEMA.md:566（§8.1 字段表） | 「`adapters/<type>.md` 内容的 sha256；仅 origin=raw 时记…」 | 改「锚定各 raw type → `adapters/<type>.md` sha256 映射；manual 为 `{}`…落后 → `adapter_stale`；旧单值 str → `adapter_version_legacy`」 |
| SCHEMA.md:585（§8.3） | 「比对当前 raw 的 sha256 + adapter_version…」 | 补「（映射按该 raw 的 type 取项比对）」 |
| SCHEMA.md:602（§8.5） | raw_lost 行「卡 `raw_hashes` 指向的 raw 文件不存在」 | 扩为「`raw_hashes` 键 ∪ `origin`（≠manual）指向的 raw 文件不存在」（§3.3 配套扩展，拍板 #4） |
| SCHEMA.md:604（§8.5） | adapter_stale 行（现描述含「多源卡逐 type 比对」） | 改映射判据描述 + **新增 `adapter_version_legacy` 行**（§8.5 rule 清单同步） |
| AGENTS.md:35（§1①） | adapter_stale 描述句 | 同步映射语义 + legacy rule 提及 |
| AGENTS.md:50（§1②d） | append-related 只描述「staging 占用自动并入」 | **捎 B-M3**：补五出口枚举——正常追加 / `merged_staging`（staging 占用自动并入）/ `skipped_idempotent`（staging 或 wiki 基底已含该链：`[[slug]]`、`[[slug|alias]]`、转义管道 `[[slug\|alias]]`、锚点 `[[slug#h]]` 均**算**已含；**围栏代码块内字面量不算**——剥围栏后判定）/ `skipped_conflict`（**双触发**：乐观锁基底失配；manifest 无条目→提示先 `--sync`）/ `missing`（wiki 卡缺失不复活）——与 compile.py:1366-1377 docstring 对齐（审查 B-F5/F8：v1.0 把转义管道写成「不算已含」，系笔误反了） |
| SCHEMA.md:114（§3） | 标题化 sanitize 句已有「>80 截断」、缺「保留设备名」 | **捎 N1（SCHEMA 半句，触 pv）**：补「保留设备名追加 `_`」——与实现 `sanitize_filename`（ingest_front.py:143-157）对齐（审查 B-F2：v1.0 误放 pv 外表） |

**pv 外（免费，当场改）**：

| 文件:行 | 改动 |
|---|---|
| refs/ingest.md:16 | **捎 N1（refs 半句，pv 外）**：同款句补「保留设备名追加 `_`」+「>80 截断」（对齐实现 ingest_front.py:143-157；SCHEMA:114 已有截断、其半句在 pv 内表） |
| refs/ingest.md:26-27 | av 描述句对齐映射 + **捎 B-M3**（append-related 五出口，与 AGENTS §1②d 同步） |
| refs/lint.md:3/:5 | 「28 rule」→ **29** + rule 名单加 `adapter_version_legacy` |
| lint.py:8/:16-43 | docstring「28 类」→ 29；检查清单补两行——`raw_index_filename`（**BL-57 滚存欠账**：第 28 rule 落地时未加清单行）+ `adapter_version_legacy`；另 :33 raw_lost 行描述同步扩查 origin（§3.3 配套扩展） |
| docs/guides/upgrade.md | §3 末追加小节（不重排既有编号）：迁移配方 = rederive + `--migrate-protocol-version --force`（§3.4）；**顺手修 §1 :9-10 既有事实错**——现文称 pv 含 `adapters/*.md`，实只 AGENTS+SCHEMA（compile.py:913-923；审查 B-F12） |
| CHANGELOG.md | `[Unreleased]` 记 manifest av 映射化（变更）+ lint 第 29 rule `adapter_version_legacy`（新增）+ 升级迁移步骤（审查 B-F3） |
| docs/project-overview.md | ① av 单值语义描述同步：:322（manifest 字段表）/ :761 / :780 / :905-939（--plan 伪代码贴了 `entry["adapter_version"] == av` 单值比对，须随引擎改）/ :1276（rule 表 adapter_stale 行）；② lint rule 计数陈旧表述 23→29 机械同步（:25/:201/:1259-1301/:1431/:1663/:1681/:1744 等 ~7 处，滞后三批）；③ raw_lost 判据行同步扩查 origin（:889/:1079 两表 raw_lost 行，§3.3 配套扩展）。**该文件更广的历史滞后非本批范围**（审查 B-F4/A-F6；拍板 #5 = A 全同步） |
| docs/guides/phase-iii-test/setup_seed.py:334/:339 | 两行改产 `{}` 形态。**裁定：改**——BL-29 先例是「措辞不改」，本处是功能格式（不改则脚本产出旧格式 manifest，与新 engine 判定相抵）；2 行成本，不构成「解冻 Phase III 测试」 |

**Skill 自闭环铁律**：上述协议/Skill 文档改动不引入任何项目 docs 引用。**表格「改动」单元格中的出处标注（BL-#/审查编号/行号引证）仅属 spec 元信息，落盘文本须另行起草、不含任何 BL-#/L#/spec 引用**——整格照抄即违约（2026-08-01 sweep 实测先例；engine 脚本注释按既有授权例外）。

## 5. 测试计划（TDD，RED→GREEN 判别性）

**新增（~13 条）**：

1. `_derive_sources_fields` 多 type：4 web + 1 doc sources → `{"web": W, "doc": D}`；
2. 单源 → `{"web": W}`；fallback_raw → `{该 type: 指纹}`；topic/entity 短路 → `{}`；manual → `{}`；
3. sources 含不存在 raw → 该项不进映射（存在才记口径）；
4. lint 跨 type 多源卡全匹配 → 0 finding（**本批核心判别**：旧代码下此测试必挂——RED 即 BL-60 复现）；
5. lint 改 doc adapter 指纹 → 只报 doc、不报 web；
6. lint 旧 str av → `adapter_version_legacy` 专项（且**不**误报 `adapter_stale`）；
7. plan 映射匹配 → skipped；旧 str → to_compile（自愈）；跨 type 卡为非主源 type raw 正确 vouch；
8. 端到端：staging 跨 type 卡 commit → manifest 映射正确 → lint 0 → 改 `adapters/doc.md` 一字节 → lint 报该卡（doc）→ 还原 → 0；
9. **raw_lost 扩查 origin（拍板 #4）**：① rederive 后 origin 悬空（raw_hashes 已除名）→ raw_lost 报（判别性：旧代码该状态静默）；② origin == raw_hashes 同文件 → 不双报；③ fallback 分支卡（origin 有值、raw_hashes={}）origin 失联 → 报。

**存量改造（审查 A-F3/A-F5/B-F11 校正）**：test_compile.py 实挂约 **11 处断言 / 8 个测试**——:202-240（plan 往返）/ :559-586（Critical#1 回归）/ :1954-1985（derive 组）/ :2010-2052（rederive）/ :2328-2348（多源 commit）**+ v1.0 漏列 3 测**：:1988-2005 `test_derive_sources_fields_topic_always_manual`（三断言 `av == ""`）、:2112 `test_commit_topic_origin_manual`、:2131 `test_recover_topic_origin_manual`——都钉 `""` 短路值，改 `{}` 后必挂；fixture `"adapter_version": ""` 全量 **45 处**（test_compile 28 + test_lint 17）逐条甄别——test_lint 的 ~11 处因断言按 rule 名过滤**不需改**；test_lint.py BL-50 六测区间实为 **:756-841**（第六测断言到 :841）；setup_seed.py 2 行（§4）。

**基线**：309 passed + 5 skipped → 309 + N（≈13）passed + 5 skipped。

## 6. 迁移与验收（真实链路，不为验证造数据）

**前置（spec 获批后即时，不待收口）**：更新登记册 BL-60 行——「三选一（未定）…倾向①」→「已拍板②（本 spec 链接）」+ 维护日志登记条目（BL-57 先例；审查 B-F7——防真相源与实施方向相左的矛盾窗口）。

1. **pytest 全绿**（新基线）；
2. **vault-test 先行**：rederive → pv force migrate → **lint 0**（终态单点验收；migrate 前不设 lint 验收点，§3.4 顺序铁律）；
3. **主 vault**：同法（rederive → migrate → lint 0）；
4. **回锚 agent-skills**（拍板 #2）：doc raw 加回 frontmatter sources → staging + `--journal-append updated` + `--commit`（走正规编卡路径）→ **lint 0 + plan 0**——旧结构下此操作必报 `adapter_stale(doc)`，测试 #4 已钉住该语义，真机验收以「回锚后双 0」收口；
5. **检测力验证**：改真 `adapters/doc.md` 一字节 → 主 vault lint 报**全部 doc 锚定卡（含回锚后的 agent-skills——过渡约定下被盲掉的信号恢复）** → 还原 → 0（BL-50 同款真实验证法）；
6. **收口**：登记册 BL-60 → ✅（commit/日期/本 spec 链接）+ 过渡约定标注「已作废（回锚恢复锚定）」；CLAUDE.md 事实行更新（lint 28→29 rule / pytest 基线数）；CHANGELOG `[Unreleased]` 与 project-overview.md 按 §4 触面随批完成；BL-57 滚存项（lint.py 清单行）与 BL-51 B-M3、BL-57 N1 随批 ✅。

## 7. 风险与边界

- **未迁移 vault 的 plan 全量 to_compile**（含 `batch_limit_exceeded` 提示）——预期行为非 bug：upgrade.md 指引跑 rederive 即消；自愈路径保证不损坏；两库当日迁移消除自有影响；
- **rederive 幂等性**：已有机制（重算值 == 现值不改 entry）天然覆盖 dict 重算；
- **pv force migrate 盲刷安全性**：本批协议变更仅 manifest 存储格式描述与 rule 文档，**零编卡规则影响**（卡内容不因 av 存储格式变）——BL-53 同型先例，force migrate 刷指纹即可、无需重编；
- **adapter 文件缺失边界**：映射值 `""`（该 type 无 adapter 文件）与当前 `""` 相等不报；adapter 文件后来出现 → 报 stale（正确：该卡编于无 adapter 时代，语义已变）；
- **主源被删边界（§3.1/§3.3）**：失联豁免防新增 adapter 误报；`raw_lost` 扩查 origin 把 rederive 后的悬空真信号补回（拍板 #4，§3.3 配套扩展）；frontmatter sources 悬空项（manifest 视角之外）仍非本批；`rename_card` 整条目搬运使旧格式 str 随改名存活至 rederive（§3.2 注，legacy rule 兜住）；
- **回滚**：两库 manifest 变更在 vault git 管理下可回滚；产品 repo 正常 revert。

## 8. 修订记录

- v1.0（2026-09-12）：brainstorm 三问拍板后初稿落盘。
- v1.1（2026-09-12）：双 subagent 对抗审查（引擎机制 A / 协议触面 B）19 条 findings 经主会话逐条独立复核**全部成立、零误报、全吸收**——A-F1（Critical）：失联豁免显式设计（防「主源已删 × origin 无存在性检查」的 BL-60 镜像误报）；A-F2/B-F13 缺 key 豁免精确口径；A-F3/A-F5/B-F11 测试清单与计数校正（11 断言/8 测、区间 :756-841、fixture 45 处）；A-F4/B-F9 commit/sync 行号标签互换；A-F7 rename_card 搬运口袋注记；B-F1 验收中间态「lint 0」不可达（改终态单点验收）；B-F2 SCHEMA:114 归位 pv 内表；B-F3/B-F4(A-F6) 补 CHANGELOG 与 project-overview.md 触面；B-F5 转义管道语义订正（**算**已含）；B-F6 外部用户配方补 migrate --force + protocol_stale 后果；B-F7 登记册即时更新前置步；B-F8 skipped_conflict 双触发器；B-F10 自闭环落点约束加强；B-F12 upgrade.md 插入点 + 顺手修 §1 既有 pv 描述错。
- v1.2（2026-09-12）：用户复核裁量二裁定（§1 拍板 #4/#5）——① `raw_lost` 扩查 origin 配套扩展（消「rederive 后主源悬空静默」边界；§2/§3.3/§4[+SCHEMA:602、lint.py:33、overview raw_lost 行]/§5[+第 9 组测]/§7 联动）；② project-overview.md 维持 A 全同步（含 raw_lost 判据行）。
