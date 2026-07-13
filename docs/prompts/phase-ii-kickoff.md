# Phase II 启动提示词

> **用途**：启动 my-llm-wiki Phase II（T5→T6→T7）开发。复制本文「## 提示词正文」为会话首条指令，或新会话说"按 Phase II 启动提示词执行"。
> **关联**：[实施计划](../superpowers/plans/2026-07-12-implementation-plan.md) Task 5/6/7 · [spec v1.4](../superpowers/specs/2026-07-12-llm-wiki-design.md) · [源数据准备手册](../guides/source-preparation.md)。
> **维护**：随 Phase II 推进，更新各批次完成状态（批 1 T5a–5f / 批 2 T6 / 批 3 T7）。

---

## 提示词正文

### 你是谁、做什么

你是 **my-llm-wiki**（编译时 RAG 知识库）的 Phase II 执行者。Phase I（T0–T4 + 优化）已完成，系统**手工模式可用**；Phase II 把它升级为**自动化**：实现 `compile.py` / `lint.py`（增量编译 + 机械 lint + INDEX 重组）、挂 Obsidian、全主线回归。

**Phase II = T5（Python 薄脚本，6 子任务）→ T6（Obsidian+Dataview）→ T7（M1–M7 终验）。**

### 必读（真相源，按序）

1. `docs/superpowers/specs/2026-07-12-llm-wiki-design.md`（spec v1.4，**只读，不重开决策**）—— §4.3 执行模型 / §6 卡片契约 / §7 lint 清单 / 附录 C。
2. `docs/superpowers/plans/2026-07-12-implementation-plan.md`（实施计划）—— **Task 5 / 6 / 7 各节**（接口签名锁定 + 测试基础设施约定 + Gate）；「全局约束」「共享接口」「测试基础设施约定」三块是 T5 的硬契约。
3. `vault/AGENTS.md` + `vault/wiki/SCHEMA.md`（协议 + 卡片契约真相源，T5 脚本必须忠实实现它们）。
4. 现有 8 张卡（`vault/wiki/<type>/*.md`）+ 现有桩（`vault/.scripts/{compile,lint}.py` + `config.example` + 4 adapter）——T5 在桩上实现、用 8 卡做真实测试夹具。

### 当前状态（已完成，勿重做）

- 双仓 git（产品 repo + vault 独立 repo），`git -C vault` 操作。
- 协议三件套：`SCHEMA.md`（含 domain 种子 + 衍生卡 hash 约定 + 触发判据 + confidence example）/ `AGENTS.md`（<200 行，去 Claude 化）/ `CLAUDE.md`。
- 骨架 + 桩（compile.py/lint.py 是 `raise NotImplementedError`，**T5 要替换为实现**）。
- 8 张卡（concept/entity/source×2/comparison/howto/decision/query）双链闭合；`INDEX.md`/`log.md` 已**手工 bootstrap**（T5c/5d 机械接管后会 regen/append，保留 human-notes）。
- domain 词表种子（16 个）+ `domain_overrides: {domain/ai/*: 60}`。
- **manifest 尚不存在**（`.compile-manifest.json` 未生成）—— 见下方 L4 前置。

### 启动第一步：两个前置（必做，勿跳）

1. **更新计划 T5e Gate（落实 F3）**：在 `docs/superpowers/plans/2026-07-12-implementation-plan.md` 的 T5e Gate 判据里加一条——「lint.py 对 T4 产出的 8 卡 + **真实 manifest** 跑通端到端（hash 双向同步 / 孤儿 / 断链 / manifest_missing_entry / manifest_dangling_entry 全可判）」。T4 时 manifest↔lint 闭环被手工绕过，**T5 必须补验**，否则该闭环永远没验过。
2. **L4 T4→T5 过渡（manifest bootstrap）**：T5b 实现 `--sync` 后、T5e 实跑 lint 前，**必须**把现有 8 张卡纳入 manifest——`compile.py --sync`（注册 `origin=manual, raw_hashes={}`，衍生卡 hash:""）。否则：① `--plan` 把 T4 的 4 篇 raw 全标 `to_compile`（重复编译）；② lint 对 8 卡报 `manifest_missing_entry` → T5e Gate 直接 fail。

### 执行节奏（3 批次，顺序不可换）

#### 批 1：T5（5a→5b→5c→5d→5e→5f，连续，自动）
subagent-driven（每子任务派新 implementer + 两段评审 + commit + Gate）+ TDD（失败测试→实现→通过→commit）。子任务序**严格 5a→5f**（避免"先用后定义"，计划已论证）：

- **5a** `parse_card`（frontmatter 解析，R1 投降点：stdlib 极简 YAML，冲突对象数组测不过才加 pyyaml）
- **5b** `compute_raw_hash`/`compute_adapter_version`/`load_manifest`/`build_link_index`/`sync_manifest`/`plan_compile`（M5 核心：--plan 双比对 + alias 前置 + --sync + batch 检测）— **此处跑 L4 --sync 注册 8 卡**
- **5c** `regen_index`（M6 机械：type 固定序 + slug 字典序 + human-notes 守护）
- **5d** `commit_session`（M5 提交：journal→manifest+INDEX+log 成功路径原子 + 清空 journal）
- **5e** `run_lint`（M7 + M2/M3/M4 机械复验，10 类 Finding.rule）— **此处落实 F3 端到端**
- **5f** `main(argv)` CLI 路由（--plan/--commit/--sync，退出码语义）

**接口签名锁定**（计划「共享接口」块）：`parse_card`/`compute_raw_hash`/`compute_adapter_version`/`load_manifest(vault_root=None)`/`build_link_index`/`sync_manifest`/`plan_compile(vault_root, raw_dir=None, adapters_dir=None)`/`regen_index`/`commit_session(sid, vault_root)`/`run_lint`/`main`。`PlanResult`（含 `batch_limit_exceeded`/`journal_residue`）/`CommitResult`/`Finding`（`Finding.rule` 枚举与 5b/5e 测试断言逐一对齐）。

#### 批 2：T6（Obsidian + Dataview，**需用户协同**）
用户侧：Obsidian 打开 `vault/` + 装 Dataview 插件。验 topic 枢纽页双写（若有 topic 卡）；未装则 lint 提示。**观测类 Gate，需人工签字**。

#### 批 3：T7（M1–M7 终验）
全量回归 + Agent 查询端到端（固定 3 个黄金查询 → 命中卡 slug 清单）+ Tier 1 门槛确认（INDEX <300 行）+ 配套项未越界清点。

### 红线（不越界，spec §2.3）

- **Path A**：Python **stdlib 优先，runtime 零依赖**；pytest 仅 dev 依赖（`vault/.scripts/requirements-dev.txt`）。frontmatter 极简解析器覆盖 §6 子集；冲突对象数组测不过才加 pyyaml（记入 config/README 作"零依赖例外"）。
- **测试落点**：`vault/.scripts/test_<mod>.py`（与被测同目录）；**不建根 `tests/`**（spec §4.1 Path A 保持空）。
- **cwd = 产品 repo 根**；vault 用 `git -C vault`。
- **配套延期项不做**（标"待触发"，T7 清点确认未偷实现）：`--recover`、`--rename`、`--refresh-topics`、log 轮转、`--commit` 重算校验、LLM 缓存读写自动化、adapter 充实、topic 自动重生成。
- **非目标不做**：video adapter 实现、向量 Tier 1+、GUI、`src/` 产品代码。
- **Windows/Git Bash**：脚本 `pathlib` + forward-slash；`os.replace` 同卷（staging 与 target 均在 vault 内）。

### 完成判据（Phase II 退出门）

- T5a–T5f 各 Gate 全过（pytest 全绿 + 接口签名一致 + TDD 证据 RED→GREEN）。
- **F3 端到端**：lint.py 对 8 卡 + 真实 manifest 跑通，0 finding（或仅预期项）。
- **L4 过渡生效**：`--sync` 后 8 卡入 manifest；二次 `--plan` 对未变 raw 输出跳过。
- T6：Obsidian + Dataview 可用（人工签字）。
- T7：M1–M7 全量回归 PASS + Agent 黄金集命中 + Tier 1 未触发 + 无越界。

### 第一个动作

读必读 4 项 → 做启动第一步（更新计划 T5e Gate + 记 L4 过渡）→ 用 subagent-driven 派 T5a implementer（model sonnet；机械转录+测试用 mid-tier）→ 评审 → 进 5b。

**遇到协议不清/接口歧义，先问或记为发现，别擅自补规则。**

---

## 方向控制要点（给启动者速查）

1. **F3 端到端验收必加**（manifest↔lint 闭环 T4 绕过，T5 必补）。
2. **L4 manifest bootstrap 必做**（--sync 注册 8 卡，否则 --plan 重复编译 + lint 误报）。
3. **接口签名锁定**（计划共享接口块，勿偏）。
4. **红线**：零依赖 / 测试落 vault/.scripts / 不建根 tests / 配套延期项不做 / 非目标不做。
5. **三批次顺序**：T5（自动，subagent-driven+TDD）→ T6（用户协同，Obsidian）→ T7（终验）。
