# 修复计划：vault 别名冲突 + AGENTS §1① 陈旧（含 B1 lint 兜底）

> 2026-08-09。两个问题一次性收口：`--plan vault` 浮出的别名冲突 + project-overview.md 对抗审查发现的 AGENTS §1① 陈旧。
> 关联：project-overview.md 对抗审查 finding #1/#2、`--plan vault` 的 `alias_conflicts` 报告。

## 背景

1. `--plan vault` 报 `alias_conflicts (1): code-secret-garden-flash-attention <-> flash-attention`。
2. project-overview.md 对抗审查发现 AGENTS §1① 与代码不符（origin=manual 陈旧 + raw_unanchored 措辞以偏概全）。

## 根因（已 grep 核实）

### 问题 1　别名冲突（数据 + 检测盲区）
- **数据**：foundations 入库临时脚本绕过 `--plan`、直接 staging+journal+commit；两张卡同声明 `Flash Attention`（违反 SCHEMA §4.4 唯一性）。
  - `wiki/concepts/flash-attention.md` aliases 含 `Flash Attention`
  - `wiki/sources/code-secret-garden-flash-attention.md` aliases 含 `Flash Attention`（唯一交集）
- **机制（核实）**：alias 冲突检测**仅 `--plan`**——`compile.py:947` `_alias_conflict_pairs` 仅 `plan_compile` 调用；`commit_session` 不查；lint 21 rule 无 `alias_conflict`（`lint.py:285` broken_link 对冲突 alias 故意保守不报）→ **落盘后 lint 看不见**，ingest 后「lint 0 finding」误导（同 raw_hashes「lint 0 ≠ 干净」一类盲区）。

### 问题 2　AGENTS §1①（协议陈旧，触 pv）
- **2a（L33）**「（`origin=manual`）」：`sync_manifest`（compile.py:810）实从 frontmatter `sources` 派生 origin（有 sources → 主源 raw；无 sources → manual）。BL-36② 改的，括号没 sweep。
- **2b（L34）**「不扫未注册新 raw…lint 静默」：`raw_unanchored` 实 `rglob` 扫 `raw/` 全目录（lint.py:487）。以偏概全。
- 全文 grep 确认陈旧**仅 L33/L34**（L45/63/97/107/132 的 origin=manual / raw_unanchored 用法均准确）。

## 修复

### M1 — 别名数据修复（vault 数据，不触 pv）
- 改 `wiki/sources/code-secret-garden-flash-attention.md`：aliases 删 `Flash Attention` → `[code秘密花园 Flash Attention]`（concept 保留规范名，source 用源特化别名）。
- 经 **staging/journal/commit** 更新 manifest content_hash（commit 是唯一受校验写入路径；sync 不更新已登记卡；recover/rederive 不动 content_hash）。
- **验证**：`--plan vault` → `alias_conflicts (0)`；`lint vault` 0；grep 确认无 `[[Flash Attention]]` 链接受影响（改后解析到 concept，规范）。

### B1 — lint 加 `alias_conflict` rule（检测兜底，堵 lint 盲区）
- lint.py 新增 `_check_alias_conflict`：`run_lint` 已调 `build_link_index` 生成 `alias_to_slug`（冲突 alias → `None`，见 `_resolve` L143-144），扫 `None` 值发 **warning**（报而不拦，与 plan「不阻断整批」哲学一致）。
- lint rule **21→22**。
- SCHEMA §8.5 补一条 + §4.4 注「plan 前置门 + lint 日常兜底」→ 触 pv（并入 M2 一次 migrate）。
- project-overview.md §7.3 表 21→22 + 加 `alias_conflict` 行（doc，不触 pv）。
- **验证**：构造两张同 alias 卡 → `lint` 报 `alias_conflict`；pytest 全绿。

### M2 — AGENTS §1① 同步 + 全库 migrate（触 pv）
- 改 AGENTS L33（origin 派生口径：有 sources→主源 raw / 无 sources→manual）、L34（raw_unanchored 扫全目录，raw_hashes_stale/raw_lost 才只遍历已登记）。
- 触 pv → `compile.py --migrate-protocol-version --force` 对 **vault + vault-test**（若有登记卡）回填。
- **验证**：`lint vault`(+vault-test) protocol_stale 清零；`--plan vault` 正常。

## 执行顺序

M1（清数据）→ B1 lint 代码 + 测试 → B1/M2 协议文档（SCHEMA §4.4/§8.5 + AGENTS L33/L34）→ 一次 force-migrate（vault+vault-test）→ project-overview §7.3 更新。

> pv 触发点集中：SCHEMA + AGENTS 改完后一次 migrate。lint.py 代码 + project-overview.md 不触 pv。

## 风险与回退
- **M1**：alias 交集唯一，移除后 `[[Flash Attention]]`→concept（规范）；回退 git 还原 wiki 卡 + 重 commit。
- **B1**：新 lint rule 可能误报——severity=warning 不阻断，测试覆盖；回退删 rule。
- **M2**：措辞已逐字对照代码；force-migrate 非破坏（仅刷 pv 戳、不动卡内容）；回退 git 还原 AGENTS/SCHEMA + 重 migrate。

## 范围（不擅自扩）
仅这两个问题 + B1。**不**顺带修 `refs/lint.md`(17)、`refs/bootstrap.md`(漏 doc)、`SCHEMA §2/§11`——refs 在 Skill 内不触 pv 可另行单独修；SCHEMA §2/§11 若要修可叠进本批 M2 的一次 migrate（待定）。
