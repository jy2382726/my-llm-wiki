# 同步机制 P0-P1 修复 plan（+ BL-35 登记）

> base commit `bd28a2a` · 2026-08-01
> 来源：用户实测发现 raw 改动后 lint 不报（同步机制 gap）——「人为操作影响知识库同步性因素高」
> 范围：**P0**（lint `raw_hashes_stale` rule）+ **P1**（AGENTS 强化「编译前必 plan」）+ **BL-35 登记**。**P2/P3 不做**（延期）。
> 核心原则：同步基于文件内容（sha256），不依赖 git；lint = 统一质量入口；agent = 重编执行者；manifest = 真相源。

## 问题（为什么修）

当前 lint 报卡结构 + `manifest_hash_stale`（卡改）+ `protocol_stale`（协议改）+ `raw_lost`（raw 失联），但**不报 raw 内容改动**（manifest `raw_hashes` vs 当前 raw sha256 失配）。用户改 raw（不 commit）后跑 lint → **0 finding 误导**，必须记得单独跑 `compile --plan` 才知道 source 卡过期。同步检测靠人记得 plan，人为因素高——这次用户改 raw 格式后 lint 说一切正常，正是此 gap。

`compile --plan` 的 sha256 比对**已经是**同步机制（不依赖 git）——gap 在 lint 不报，用户没统一入口看同步状态。

## 前置约束

- cwd `E:\AIProject\my-llm-wiki`；`.venv/Scripts/python.exe`（禁系统 python）。
- **P1 改 AGENTS → 触 pv**（compute_protocol_version 算 AGENTS+SCHEMA）→ Task 4 回填两 vault。
- **自闭环**：AGENTS 改禁引项目 docs（BL-#/spec/LEARNINGS）。
- lint rule 18→19（P0 新增 `raw_hashes_stale`）。

---

## Task 1 · BL-35 登记（backlog）

`docs/backlog/future-work-and-tech-debt.md` 加 BL-35（同步机制 gap，P0-P3 全貌）：
- 描述：lint 不报 raw 内容改动（raw_hashes 失配），同步检测靠人记得 compile --plan。
- P0 lint `raw_hashes_stale`（本 plan 做 ✅）
- P1 AGENTS 强化「编译前必 plan」（本 plan 做 ✅）
- P2 manifest-only refresh 快速路径（adapter 无语义改时不重写卡只刷 manifest，延期 ⏸️）
- P3 Obsidian 插件 / cron 自动触发（BL-9 延伸，长期 ⏸️）
- 状态：P0/P1 实施中，P2/P3 ⏸️ 延期。

## Task 2 · P0 lint `raw_hashes_stale` rule（18→19）

`.claude/skills/llm-wiki/engine/lint.py` 加 rule：
- **`raw_hashes_stale`**：manifest 条目 `raw_hashes` 记录的 sha256 ≠ 当前 raw 文件 `compute_file_hash`（归一 LF 口径）→ warning「raw 已改，source 卡待重编」。
- **双覆盖**：① 用户改 raw（sha256 变）；② manifest 记录漂移（raw 没改但记录错）——都报。
- **边界**：raw 失联（文件不存在）→ 走既有 `raw_lost`，不重复报 `raw_hashes_stale`（raw_hashes_stale 只在文件存在但 hash 不匹配时报）。
- `compute_file_hash` 复用 compile 既有（BL-26 归一 LF 口径，与 manifest 记录口径一致）。
- 测试 `tests/test_lint.py`：
  - raw 改了（manifest 旧 hash）→ 报 raw_hashes_stale。
  - raw 未改（hash 同）→ 不报。
  - raw 失联 → raw_lost 报，raw_hashes_stale 不重复。

## Task 3 · P1 AGENTS §1① 强化「编译前必 plan」

`.claude/skills/llm-wiki/protocol/AGENTS.md` §1①「出清单」段强化：
- 编译前**必先 plan**（铁律），点明 plan 是 raw 同步检测的唯一入口——lint 不报 raw 内容改动（`raw_hashes` 失配），plan 算 sha256 vs manifest 才检测到。
- 清单空才停（既有，强化为"同步完整才停"）。
- 触 pv（AGENTS 改）→ Task 4 回填。
- 自闭环（AGENTS 禁引 docs）。

## Task 4 · 回填 + 验证 + commit + final review

- pv 变（AGENTS 改）→ `migrate_protocol_version force=True` 两 vault。
- pytest 全量（产品 repo，rule +1 测）+ lint 两 vault（`raw_hashes_stale` 应报当前 raw 改动——agent-skill 等用户改的 + adapter sweep 触发的 raw_hashes 失配）。
- commit：产品（lint.py + test_lint.py + AGENTS.md + backlog）+ vault/vault-test manifest 回填。
- final whole-branch review（opus）。

## 不做（延期）

- **P2** manifest-only refresh 快速路径（compile --commit 检测 staging == 现卡时只刷 manifest，省 LLM token）——触 compile 逻辑，需谨慎 + 测试，⏸️ 留 BL-35。
- **P3** Obsidian 插件 / cron 自动触发——BL-9 延伸，长期，⏸️。

---

## 验收

| 项 | 标准 |
|---|---|
| BL-35 | backlog 登记（同步机制 gap，P0-P3，P0/P1 ✅ P2/P3 ⏸️） |
| P0 | lint `raw_hashes_stale` rule（19）+ 3 测（改/未改/失联不重复）；用户改 raw 后 lint 报 |
| P1 | AGENTS §1① 强化「编译前必 plan」+ 点明 plan 是 raw 同步唯一入口 |
| 回填 | 两 vault pv 回填；lint 两 vault 报当前 raw_hashes_stale（验机制工作） |
| 全量 | pytest 绿；自闭环（AGENTS 不引 docs） |

---

*本 plan P0+P1（lint rule + AGENTS 强化）+ BL-35 登记。P2/P3 延期。base `bd28a2a`。*
