# B 根治：raw_hashes 从 source 卡 frontmatter `sources` 派生

> base commit 见 SDD 执行期记录 · 2026-08-01
> 来源：vault-test 实测发现 source 卡 manifest `raw_hashes` 与 frontmatter `sources` 不一致（sync 注册卡整卡空 + 多源 commit 漏次要源）。
> 范围：engine 核心（`_derive_raw_hashes` 多源 + sync/commit/recover 三入口）+ 测试 + 存量修复（rederive CLI）。
> 核心原则：raw_hashes 真相源 = source 卡 frontmatter `sources`（非单一 raw）；**不触 pv**（协议文档不改）。

## Context（为什么改）

vault-test 实测发现 2 张 source 卡的 manifest `raw_hashes` 与 frontmatter `sources` 不一致：

- `code-secret-garden-rag-architecture`（`--sync` 注册）：`raw_hashes={}`，但 `sources=[理论：RAG_架构介绍]` → **整卡空**（Gap1）
- `anthropic-contextual-retrieval`（commit 注册）：`raw_hashes={contextual.md}`，但 `sources=[contextual.md, finetune-note.md]` → **漏次要源**（Gap2）

**根因**：compile 的 manifest `raw_hashes` 从**单一 raw**派生（`_derive_raw_hashes(root, raw)` 单字符串签名），不从 source 卡 frontmatter `sources`（权威多源列表）派生。两处表现：
- **Gap1** `sync_manifest`(L756-783)：注册未登记卡一律 `raw_hashes={}`（L773 硬编码 + L760「L4 裁决」注释），不读 source 卡 `sources`
- **Gap2** `commit_session`(L1127-1136) + `recover`(L1559/L1578)：`_derive_raw_hashes` 只接 journal/entry 的单 `raw`（主源），多源卡次要源漏记

**后果**：漏记的 raw 即使被改（`raw_hashes_stale`）或被删（`raw_lost`），lint **都不报**——manifest 没记录就没锚点。P0 刚修的同步机制对漏记 raw 失效；plan 永远报这些 raw 为 to_compile。

**SCHEMA §8.2 L543 已明文要求「多源卡 raw_hashes 记各源」——当前实现违约。** 本根治让实现满足既有契约。

**预期结果**：raw_hashes 始终 = source 卡 frontmatter `sources` 各源 sha256 映射；sync/commit/recover 三入口口径一致；lint 对所有已声明 raw 全覆盖；plan to_compile 清零（无漏记 raw）。

## 关键设计决策

1. **raw_hashes 真相源切到卡 frontmatter `sources`**（非 journal `raw`）。journal `raw` 字段退化为 origin/主源/adapter_type 的线索（AGENTS §1③ journal schema **不动**——避免改协议）。
2. **`_derive_raw_hashes` 改签名接 `sources: list[str]`**，对每个存在文件 produce 一项（不存在的源不记，与现状单源逻辑一致）。
3. **origin / adapter_version 仍从主源派生**（commit 用 journal `raw`；sync/rederive 用 `sources[0]`），与 SCHEMA §8.2 L543「origin=主源」一致。adapter_version 单值取主源 raw_type。
4. **sync 顺带区分 source/manual**：有 `sources` → source 卡（origin=主源、raw_hashes=derive(sources)、adapter_version=主源 type）；无 `sources` → manual 卡（origin=manual、raw_hashes={}、adapter_version=""）。
5. **不触 pv**：SCHEMA L543 已正确，L544「开放问题」针对 manual 衍生卡与 source 编译卡无关——**协议文档（SCHEMA/AGENTS）不改**。
6. **plan_compile / archive 无需改**：已按 `raw_hashes.keys()` 多源遍历（L878/L896/L1251-1255）。

## 改动清单

### engine：`.claude/skills/llm-wiki/engine/compile.py`

**a. 新 helper `_normalize_sources(sources) -> list[str]`**（紧邻 `_derive_raw_hashes`）：抽出 `_inject_source_links` L354-355 既有的规范化（list 化 + 过滤非 str/空）；`_inject_source_links` 改调它。

**b. `_derive_raw_hashes` 改签名**（L647-654）：`(root, raw: str)` → `(root, sources: list[str])`；遍历 sources，每个存在文件记 `{规范路径: compute_file_hash}`。docstring 更新。

**c. commit_session 调用点**（L1127-1136）：`raw_hashes = _derive_raw_hashes(root, _normalize_sources(fm.get("sources")))`（`fm` L1085 已 parse）。origin/adapter_version 仍用 journal `raw`。

**d. sync_manifest**（L766-780）：读 `sources = _normalize_sources(fm.get("sources"))`；有 sources → origin=`sources[0]`、raw_hashes=derive(sources)、adapter_version=主源 type；无 → origin=manual、raw_hashes={}、adapter_version=""。删 L760「L4 裁决」注释 + 更新 docstring。

**e. recover 两分支**（FORWARD L1559 / DEGRADE L1578）：注册块前补 `parse_card(str(card_path))` 读 sources；`raw_hashes = _derive_raw_hashes(root, _normalize_sources(fm.get("sources")))`；parse 异常 fallback 用 `entry.get("raw")` 单源。origin 仍 `entry.get("raw") or "manual"`。

**f. 模块 docstring L15**：`--sync ... raw_hashes={}` → 反映新行为。

**g. 新增 `rederive_raw_hashes(vault_root) -> dict`**（仿 `migrate_protocol_version` L1441-1460）：遍历 manifest 全条目，按对应 wiki 卡 sources 重算 `raw_hashes` + 配套 `origin`/`adapter_version`（content_hash/pv/last_session 不动）；CLI `--rederive-raw-hashes`。

### 测试：`tests/test_compile.py`

- **改 `test_source_links_multi_sources`**(L1992)：加 `assert m["src1"]["raw_hashes"] == {a_rel: ha, b_rel: hb}`（核心回归）。
- **新 `test_sync_registers_source_card_raw_hashes`**：sync 注册带 sources 的 source 卡 → origin=主源、raw_hashes=derive(sources)、adapter_version=主源 type。
- **新 `test_recover_derives_multi_source_raw_hashes`**：recover FORWARD 分支多源 source 卡 → raw_hashes 全源。
- **回归**：单源 source 卡 commit/sync/recover 不破。

### 存量修复（vault-test + vault）

两 vault 跑 `--rederive-raw-hashes` 重算所有卡 raw_hashes/origin/adapter_version（content_hash/pv 不变）。验证：vault-test to_compile 2→0、lint 0；vault 主库同步。各自 vault repo commit。

## 不改（明确边界）

- 协议文档（SCHEMA/AGENTS）→ 不触 pv、不回填
- plan_compile / archive / alias 逻辑（已多源感知）
- journal schema（AGENTS §1③）
- P2 manifest-only refresh / P3 cron（仍延期，BL-35）

## 验证

1. `pytest`（`.venv/Scripts/python.exe`）：新增/改动测试通过 + 全量无回归
2. `compile --plan vault-test`：to_compile 2→0
3. `lint vault-test`：0 finding
4. `compile --plan vault`：rederive 后无新 to_compile
5. 自检：grep `_derive_raw_hashes` 调用点全传 list；Skill 文档无新 docs 引用（自闭环）

## SDD task 划分

- **T1** engine 核心：`_normalize_sources` + `_derive_raw_hashes` 多源 + commit/sync/recover 3 调用点 + sync origin 配套 + docstring/注释
- **T2** 测试：改 multi_sources 断言 + 2 新测（sync source / recover 多源）+ 单源回归
- **T3** `rederive_raw_hashes` + CLI + 存量修复两 vault + pytest 全量 + commit

走 SDD（implementer + reviewer per task + final whole-branch review）。

---

*本 plan B 根治 raw_hashes 派生（从单一 raw → source 卡 sources）。不触 pv。*
