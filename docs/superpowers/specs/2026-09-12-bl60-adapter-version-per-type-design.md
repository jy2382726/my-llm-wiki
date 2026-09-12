# BL-60 根治设计：manifest `adapter_version` 单值 → per-type 映射

> **状态**：待实施（brainstorm 已拍板，spec 待用户复核）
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

## 2. 目标 / 非目标

**目标**：
- manifest av 忠实记录卡锚定的**全部** type 的 adapter 指纹（映射形态）；
- lint `adapter_stale` 全类型检测力保持且**可满足**（跨 type 多源卡 lint 0 可达）；
- plan 匹配口径同步映射化（顺带修正既有不精确：跨 type 卡现在能为它锚的每个 type 正确 vouch）；
- 旧格式显式迁移（两库一次性）+ 自愈通道（未迁移 vault 不损坏）+ 外部用户指引（upgrade.md）；
- 恢复 agent-skills 的 doc raw 锚定，过渡约定作废。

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
- **旧 str = 待迁移态**：lint 走专项 rule（§3.3）、plan 恒不匹配（§3.3 自愈）。

### 3.2 写入端（单点改，四入口自动全通）

`_derive_sources_fields`（compile.py:694）av 推导改映射：

- `sources` 非空：遍历**存在的** source，按路径首段取 type，`av[type] = compute_adapter_version(...)`；
- `fallback_raw` 分支（sources 空 + journal raw 存在）：`{该 raw type: 指纹}`；
- `topic`/`entity` 短路：`("manual", {}, {})`（第三元素 `""` → `{}`）；
- 其余（manual）：`{}`。

四入口全走此 helper——commit（:1021）/ sync（:1635）/ rederive（:2015）自动生效；recover 注册块两处字面量 `"adapter_version": ""`（:2141/:2160）→ `{}`，函数 docstring 的「av 留空待下次 commit 重建」句同步。相关 docstring/usage 注释同步：compile.py :684-685、:695、:1009-1010、:1117、:1990-1991、:2385。

### 3.3 检查端

**lint `adapter_stale` 重写**（lint.py:485-508）：

```python
recorded = entry.get("adapter_version", {})
if isinstance(recorded, str): → 走 adapter_version_legacy（见下），本 rule 不报（分流，防双报）
stale_types = {t for t in 锚定 raw 的 type 全集 if recorded.get(t) != compute_adapter_version(t)}
```

- 检测力与 BL-50 初衷一致（全类型），但现在**可满足**——写入端为每个 type 记了答案；
- 豁免照旧：manual（无锚定 raw）不涉及、archived 跳过、adapter 文件缺失（cur `""` == 映射值 `""`）不报；
- 缺 key 的条目按现行行为走 per-type 比对（`recorded.get(t)` 为 None ≠ 当前值 → 报 stale；rederive 后消除）——与旧 lint 对缺 key 条目的行为一致，不另设分支。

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
- **顺序铁律**：① 产品 repo 落 engine + 协议 → ② 两库 `--rederive-raw-hashes`（av 全量 dict 化）→ ③ 两库 pv force migrate（SCHEMA 字节变）→ ④ 验收（§6）；
- **外部用户**：`docs/guides/upgrade.md` 新增小节——pull 新引擎后对每个 vault 跑一次 rederive；不跑的后果 = lint 报 `adapter_version_legacy` + plan 全量 to_compile（不损坏，自愈路径仍在）。

## 4. 协议与文档触面（逐处）

**pv 覆盖内（AGENTS/SCHEMA——字节变即触 pv，两库 force migrate）**：

| 文件:行 | 现状 | 改动 |
|---|---|---|
| SCHEMA.md:83（§2.5） | 「`adapter_version` 按 raw type 算（compile.py commit_session，L3 口径）」 | 改「按锚定各 raw type 算、映射记各 type 指纹（§8.1）」 |
| SCHEMA.md:551（§8.1 示例） | `"adapter_version": "<sha256-of-adapter-md>"` | 改映射示例 `{"<type>": "<sha256>"}` |
| SCHEMA.md:566（§8.1 字段表） | 「`adapters/<type>.md` 内容的 sha256；仅 origin=raw 时记…」 | 改「锚定各 raw type → `adapters/<type>.md` sha256 映射；manual 为 `{}`…落后 → `adapter_stale`；旧单值 str → `adapter_version_legacy`」 |
| SCHEMA.md:585（§8.3） | 「比对当前 raw 的 sha256 + adapter_version…」 | 补「（映射按该 raw 的 type 取项比对）」 |
| SCHEMA.md:604（§8.5） | adapter_stale 行（现描述含「多源卡逐 type 比对」） | 改映射判据描述 + **新增 `adapter_version_legacy` 行**（§8.5 rule 清单同步） |
| AGENTS.md:35（§1①） | adapter_stale 描述句 | 同步映射语义 + legacy rule 提及 |
| AGENTS.md:50（§1②d） | append-related 只描述「staging 占用自动并入」 | **捎 B-M3**：补五出口枚举（正常追加 / `merged_staging` 并入 / `skipped_idempotent` 幂等跳过——staging 或 wiki 基底已含该链；围栏块内字面量与 `[[slug\|` 转义管道形态不算已含（BL-52）/ `skipped_conflict` 乐观锁冲突 / `missing` 缺卡不复活）——与 compile.py:1369-1376 docstring 对齐 |

**pv 外（免费，当场改）**：

| 文件:行 | 改动 |
|---|---|
| SCHEMA.md:114（§3） | **捎 N1**：标题化 sanitize 句补「保留设备名追加 `_`」 |
| refs/ingest.md:16 | **捎 N1**：同款句补「保留设备名追加 `_`」+「>80 截断」（对齐实现 ingest_front.py:146，SCHEMA:114 已有截断） |
| refs/ingest.md:26-27 | av 描述句对齐映射 + **捎 B-M3**（append-related 五出口，与 AGENTS §1②d 同步） |
| refs/lint.md:3/:5 | 「28 rule」→ **29** + rule 名单加 `adapter_version_legacy` |
| lint.py:8/:16-43 | docstring「28 类」→ 29；检查清单补两行——`raw_index_filename`（**BL-57 滚存欠账**：第 28 rule 落地时未加清单行）+ `adapter_version_legacy` |
| docs/guides/upgrade.md | 新增「manifest adapter_version 映射化」小节（§3.4） |
| docs/guides/phase-iii-test/setup_seed.py:334/:339 | 两行改产 `{}` 形态。**裁定：改**——BL-29 先例是「措辞不改」，本处是功能格式（不改则脚本产出旧格式 manifest，与新 engine 判定相抵）；2 行成本，不构成「解冻 Phase III 测试」 |

**Skill 自闭环铁律**：上述协议/Skill 文档改动不引入任何项目 docs 引用（BL-# 等出处标注不落 Skill 文件；engine 脚本注释按既有授权例外）。

## 5. 测试计划（TDD，RED→GREEN 判别性）

**新增（~10 条）**：

1. `_derive_sources_fields` 多 type：4 web + 1 doc sources → `{"web": W, "doc": D}`；
2. 单源 → `{"web": W}`；fallback_raw → `{该 type: 指纹}`；topic/entity 短路 → `{}`；manual → `{}`；
3. sources 含不存在 raw → 该项不进映射（存在才记口径）；
4. lint 跨 type 多源卡全匹配 → 0 finding（**本批核心判别**：旧代码下此测试必挂——RED 即 BL-60 复现）；
5. lint 改 doc adapter 指纹 → 只报 doc、不报 web；
6. lint 旧 str av → `adapter_version_legacy` 专项（且**不**误报 `adapter_stale`）；
7. plan 映射匹配 → skipped；旧 str → to_compile（自愈）；跨 type 卡为非主源 type raw 正确 vouch；
8. 端到端：staging 跨 type 卡 commit → manifest 映射正确 → lint 0 → 改 `adapters/doc.md` 一字节 → lint 报该卡（doc）→ 还原 → 0。

**存量改造**：test_compile.py 约 6 处实质断言（:202-240 plan 往返 / :559-586 Critical#1 回归 / :1964 / :2010-2052 rederive / :2328-2348 多源 commit）+ 约 25 处 fixture `"adapter_version": ""` → `"adapter_version": {}`；test_lint.py BL-50 六测（:756-831）改映射语义 + fixture；setup_seed.py 2 行（§4）。

**基线**：309 passed + 5 skipped → 309 + N（≈10）passed + 5 skipped。

## 6. 迁移与验收（真实链路，不为验证造数据）

1. **pytest 全绿**（新基线）；
2. **vault-test 先行**：rederive → lint 0（无 legacy）→ pv force migrate → lint 0；
3. **主 vault**：同法（rederive → migrate → lint 0）；
4. **回锚 agent-skills**（拍板 #2）：doc raw 加回 frontmatter sources → staging + `--journal-append updated` + `--commit`（走正规编卡路径）→ **lint 0 + plan 0**——旧结构下此操作必报 `adapter_stale(doc)`，测试 #4 已钉住该语义，真机验收以「回锚后双 0」收口；
5. **检测力验证**：改真 `adapters/doc.md` 一字节 → 主 vault lint 报**全部 doc 锚定卡（含回锚后的 agent-skills——过渡约定下被盲掉的信号恢复）** → 还原 → 0（BL-50 同款真实验证法）；
6. **收口**：登记册 BL-60 → ✅（commit/日期/本 spec 链接）+ 过渡约定标注「已作废（回锚恢复锚定）」；CLAUDE.md 事实行更新（lint 28→29 rule / pytest 基线数）；BL-57 滚存项（lint.py 清单行）与 BL-51 B-M3、BL-57 N1 随批 ✅。

## 7. 风险与边界

- **未迁移 vault 的 plan 全量 to_compile**（含 `batch_limit_exceeded` 提示）——预期行为非 bug：upgrade.md 指引跑 rederive 即消；自愈路径保证不损坏；两库当日迁移消除自有影响；
- **rederive 幂等性**：已有机制（重算值 == 现值不改 entry）天然覆盖 dict 重算；
- **pv force migrate 盲刷安全性**：本批协议变更仅 manifest 存储格式描述与 rule 文档，**零编卡规则影响**（卡内容不因 av 存储格式变）——BL-53 同型先例，force migrate 刷指纹即可、无需重编；
- **adapter 文件缺失边界**：映射值 `""`（该 type 无 adapter 文件）与当前 `""` 相等不报；adapter 文件后来出现 → 报 stale（正确：该卡编于无 adapter 时代，语义已变）；
- **回滚**：两库 manifest 变更在 vault git 管理下可回滚；产品 repo 正常 revert。

## 8. 修订记录

- v1.0（2026-09-12）：brainstorm 三问拍板后初稿落盘。
