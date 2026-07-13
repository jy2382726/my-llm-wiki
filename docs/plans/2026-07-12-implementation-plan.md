# my-llm-wiki 实施计划（v1.0 范围）

> **给执行 agent：** 本计划按 Task 0–7 推进（对应 spec §10 step0–7）。步骤用 `- [ ]` 勾选跟踪。授权实施时，用 `superpowers:subagent-driven-development`（每 Task 派新 subagent + 两段评审）或 `superpowers:executing-plans`（批量 + checkpoint）。**触碰主线（M1–M7）的 Task 末尾必须重跑对应 Gate（主线回归）。**
>
> **修订记录：** 2026-07-12 经 3 路并行 subagent 对抗审查后全量修订（修 4🔴阻塞 + 10🟡重要 + 8🔵次要）。主要变更：T5 子任务序调为 5a→5b→5c→5d→5e（regen_index 前移避免先用后定义）、测试基础设施约定补齐（pytest=dev 依赖 + fixture 落点）、`git -C` cwd 语境修正、观测类 Gate 补可观察判据。
>
> **二次核对修订（外部模型报告，同日）：** 逐条对照 spec 核对 18 条 finding，确认 5 簇必修 + 8 轻量、驳回 8（含误判 G3）。主要变更：共享接口加 `build_link_index`/`sync_manifest`/`main`、`plan_compile` 改 `vault_root` 入参（修 alias 预检缺数据源 L1）、`PlanResult` 加 `batch_limit_exceeded`/`journal_residue`、新增 **Task 5f** CLI main() 路由（G7）、T5 加 T4→T5 过渡步骤（L4）、`regen_index` 固定排序（I3）。
>
> **阶段视图修订（推进策略讨论后）：** 不改 Task / Gate / 依赖链，新增「阶段视图」section——把 T0–T7 重组成 Phase I（手工可用，T0–T4）/ Phase II（自动化，T5–T7）两个自闭环阶段；点透 spec §10 已隐含的「T4 后系统手工可用、T5 是自动化升级」；T4 Gate 标注为 Phase I 退出决策门。T6 遵 spec §10 顺序留 Phase II（用户授权确认不偏离锁定决策）。

**目标：** 把 spec（v1.4）§10 的 7 步路线图落成「有依赖顺序 / 有验证门 / 有风险标注」的可执行序列，交付一个 M1–M7 主线全部通过、≤5 篇源规模的可工作知识库雏形。

**架构：** 引用 spec §4。Path A —— Claude Code 即编译器（读 `vault/AGENTS.md`，无独立工具）+ Python 薄脚本（`vault/.scripts/`，stdlib 优先）；双仓（产品 repo + 独立 vault repo）；编译时 RAG · 三轴分类 · 纯双链 Tier 0 起步。本计划**不重开**任何 §3 已锁决策。

**技术栈：** 引用 spec §4.3。Claude Code（云 API）+ Python 3（**runtime 零依赖**，stdlib 优先；frontmatter 极简 YAML 解析，确需才加 `pyyaml`）+ pytest（**dev 依赖**，仅测试期）+ Obsidian（+ Dataview）。

---

## 全局约束

下列为 spec 的项目级硬约束，每个 Task 的要求都**隐含包含**本节（引用时只标 §X，不复述）：

- **语言中文**（根 `CLAUDE.md` 铁律）；代码 / 标识符 / 专有名词（RAG、Token、AGENTS.md、slug 等）保留英文。
- **spec 是唯一真相源（当前 v1.4）**：架构决策（§3）、执行契约（§4.3）、卡片契约（§5–§6）、工作流（§7）均为输入，**不重开**；想"顺便优化设计" → 拉回。
- **越界守则生效**（§2.3）：每行改动须可追溯到明确需求；"顺手做个 X" → 默认否决，记待办。
- **路径约定**（§4.1）：spec §5–§10 中 `raw/` `wiki/` `.scripts/` `.search/` 均**相对 vault 根**（即 `vault/raw/...`）；frontmatter `sources:` 同理。
- **8 type 锁定**（§5.2）：`concept entity source topic comparison howto decision query`，1:1 映射 `wiki/<复数>/` 子目录。
- **slug 规则锁定**（§5.4）：`[a-z0-9-]`、纯 ASCII、禁 Windows 保留字、全局唯一；中文走 `aliases` / `title`。
- **manifest 主键**（§6）：`.compile-manifest.json` 以 **card slug 为主键**，覆盖全库卡（含手写卡 `origin=manual`）。
- **平台 / cwd**：Windows 11 + Git Bash；脚本用 `pathlib`，`os.replace` 不跨卷。**所有命令假设 cwd = 产品 repo 根**（即 `my-llm-wiki/`）；vault 是其子目录，用 `git -C vault` 操作。（spec §4.4 原文 `cd my-llm-wiki && git init` 假设从父目录起；本计划按实际 cwd 语境改写。）
- **跨文档引用规约（v1.4 对齐）**：design spec（[`docs/superpowers/specs/2026-07-12-llm-wiki-design.md`](../superpowers/specs/2026-07-12-llm-wiki-design.md)，§0–§10 + 附录）与 `vault/wiki/SCHEMA.md`（§0–§16）是两份独立编号文档。跨文档引用一律**双标**「spec §X / SCHEMA §Y」（如孤儿规则 = spec §7 / SCHEMA §10.2），避免读者心算对照；SCHEMA §0 待补「↔ spec 章节」对照列（vault 仓，留待后续）。

---

## 三档（防"配套"挤占"主线"）

| 档 | 内容 | 本计划态度 |
|----|------|-----------|
| **主线 M1–M7** | 编译闭环 / SCHEMA 合规 / 双链 / 三轴分类 / 增量编译 / INDEX+Agent 查询 / 结构 lint | **不可砍**；每项绑一个 pass/fail Gate（见下表）；任一缺失 = 交付失败 |
| **范围内但非主线**（可延期 / 分阶段） | 4 个 adapter 充实；topic 静态列表自动重生成；Obsidian + Dataview topic 枢纽页全量铺开；`--recover` / `--refresh-topics` / `--rename` / log 轮转 / `--commit` 重算校验等 v1.3 健壮性项 | 计划标注落点 + 延期触发条件，**不进 M1–M7 首交付** |
| **非目标**（做了 = 越界，§2.2） | video adapter 实现 / 向量 Tier 1+ / 桌面 GUI / `src/` 产品代码 / 自动化 ingest 管线 / 预设 domain 词表 | **不做**；仅维护 stub 契约或留待触发条件 |

---

## 阶段视图（Phase · 自闭环交付门）

> Task 粒度不变；本节把 T0–T7 按「可暂停 / 可决策」重组成 2 个自闭环阶段。spec §10 step4→5「验证顺手后」即此两段之分界。

| 阶段 | Task | 阶段交付物 | 退出条件 | 可暂停 |
|---|---|---|---|---|
| **Phase I · 手工可用** | T0→T1→T2→T3→T4 | 协议三件套 + 骨架 + 3–5 张真实卡 + domain 词表 + **协议可工作证明** | Gate T0–T4 全过（M1–M4 手工核） | ✅ 硬门 |
| **Phase II · 自动化** | T5(5a–5f)→T6→T7 | compile.py/lint.py + Obsidian + M1–M7 全通过 | Gate T5–T7 全过 | 终验 |

**T4 = 决策门**：Phase I 后系统在手工模式已可用（M1–M4 + 人类侧读 wiki/INDEX/双链成立；T6 遵 spec §10 顺序留 Phase II）。进 Phase II 前评估：① 手工 ingest 顺不顺手、卡质量 / 成本可接受？② 三轴分类 + domain 词表种子够用？③ 手工模式成本 vs 自动化收益——是否急需 Phase II，还是长期手工够用？Phase II 是「自动化升级」，不是「能用」的前提。

---

## 主线 Gate 总表（M1–M7）

每个 Gate 给出**pass/fail 判据** + **首验 Task** + **机械复验方式**（手工核 vs 脚本/pytest）。任何 Task 触碰该主线 → 末尾"主线回归"步骤重跑此 Gate。

| 主线 | Gate（pass / fail） | 首验 | 机械复验 |
|------|---------------------|------|----------|
| **M1 编译闭环** | pass：≥1 张 `raw/<type>/<id>.md` 经 Claude Code（vault 内读 `AGENTS.md`）编译出 ≥1 张落盘 `wiki/<type>/<slug>.md`，且 frontmatter `hash` == 对该 raw 现场算出的 sha256（可机械核，堵手填假值）；fail：无卡产出 / hash 不符 | T4 | 观测（产卡为 LLM 行为；hash 比对可机械核）·**需人工签字** |
| **M2 SCHEMA 合规** | pass：每卡通用字段齐全（`id type title aliases tags status confidence created updated hash`）+ `type∈8` + `type↔目录`一致 + per-type 专属字段（§5.2）；fail：缺字段 / type↔目录不符 | T4 手工核 | T5e `lint.py` 自动 |
| **M3 双链成立且可解析** | pass：每卡 ≥2 出链（§6，全员）+ `[[x]]` 经 slug 精确或 alias 大小写不敏感命中现存卡 + alias 全库无冲突（大小写不敏感，§5.4）；fail：断链 / alias 冲突 / 出链 <2 | T4 手工核（alias 粗筛） | T5e lint + T5b `--plan` alias 前置（**权威**） |
| **M4 三轴分类生效** | pass：`type` 单选↔目录 + `aliases` 列表 + `tags` 全嵌套命名空间（`x/y/z`，**无裸 tag**，§5.3）；fail：裸 tag / 格式错 / 字段缺 | T4 手工核 | T5e lint |
| **M5 增量编译** | pass：`compile.py --plan` 对 `sha256 + adapter_version` 双未变的 raw 输出"跳过"；manifest 以 card-slug 主键覆盖全库（含手写卡）；`--commit <sid>` 据 session journal **成功路径原子**更新 manifest + INDEX + log（staging + `os.replace` + write-temp-rename）；fail：重复编译 / manifest 漏卡 / 成功路径非原子。**注**：损坏卡检测（`--commit` 重算 content_hash 校验 + `--recover`）= 配套延期；损坏卡的【发现】由 lint manifest 双向同步（M7/T5e）兜底，【自动恢复】延期 | T5b（plan）/ T5d（commit） | T5b/d pytest |
| **M6 INDEX + Agent 查询** | pass：`INDEX.md` 由 compile.py 机械重组（读全库 frontmatter、**不走 LLM**、纯文本罗列非 `[[ ]]`、保留人工批注）；模拟 Agent 只读 INDEX → 沿 `[[wikilink]]` **路径可达**目标卡正文（非判答题质量）；fail：INDEX 需 LLM / 批注丢失 / 双链断 | T5c（INDEX 机械）+ T7（Agent 路径端到端） | T5c pytest（机械）+ 观测（Agent 路径）·**需人工签字** |
| **M7 结构 lint** | pass：`lint.py` 对构造缺陷样本各报一项 —— 孤儿（type-aware，topic/source 豁免）、断链、缺 frontmatter、tag 近重复、manifest 双向不同步（卡存 manifest 缺 ＋ manifest 有卡缺失 / type / dir 不符）、conflicts 死链、未决 conflicts、stale（纯时间）、confidence 防塌缩统计；fail：漏报 | T5e | T5e pytest |

> **孤儿规则（§7，type-aware）**：入链只计静态 `[[wikilink]]`（INDEX 用纯文本不计、Dataview 块不计）；`topic` / `source` 豁免"0 入链 = 孤儿"，孤儿规则适用于 concept/entity/comparison/howto/decision/query。**出链 ≥2 对全员**（§6 未设豁免）—— T4 关注 source/topic 是否自然达标，若不达标记为执行期发现，不擅自改 spec。
>
> **观测类 Gate（M1 产卡 / M6-Agent 路径 / T6 Dataview 渲染）需人工签字**，无脚本可机械回归；回归时须给可观察证据（M1：卡路径 + hash + 对应 raw sha256 清单；M6-Agent：固定黄金查询集命中核对；T6：topics/ 静态列表 `git diff` 或截图），避免"回归通过"流于主观。

---

## 文件结构（落点清单）

锁定每个文件的创建 Task 与单一职责。Files that change together live together —— 协议三件套（SCHEMA / AGENTS / CLAUDE）虽同改但职责不同，分文件。

| 路径 | 创建 Task | 责任 |
|------|-----------|------|
| 产品 repo `.gitignore`（含 `/vault/`） | T0 | 忽略 vault |
| `vault/.gitignore`（`.search/` `.scripts/.session/` `.scripts/.staging/` `.scripts/.cache/`） | T0 | 忽略运行期产物 |
| `vault/wiki/SCHEMA.md` | T1 | 卡片契约真相源（字段 / 模板 / 规则） |
| `vault/AGENTS.md` | T2 | 编译器协议真相源（agent 无关，<200 行） |
| `vault/CLAUDE.md`（**改**：顶部加 `@AGENTS.md`） | T2 | `@` 导入协议 + 知识库规范 |
| `vault/wiki/INDEX.md` | T3 空壳 / T5c 机械重组 | Agent 查询入口 |
| `vault/wiki/log.md` | T3 空壳 / T5d append | compile 日志（append-only） |
| `vault/raw/{web,paper,code,chat,video}/` | T3 | 原始层（video 仅占位目录） |
| `vault/wiki/{entities,concepts,topics,comparisons,howtos,decisions,sources,queries}/` | T3 | 编译层 8 目录 |
| `vault/.scripts/compile.py` | T3 桩 / T5 实现 | 增量编译（plan / commit / sync） |
| `vault/.scripts/lint.py` | T3 桩 / T5 实现 | 结构层 lint |
| `vault/.scripts/test_compile.py` / `test_lint.py` | T5 | pytest 测试（与被测同目录） |
| `vault/.scripts/requirements-dev.txt` | T5a | dev 依赖声明（`pytest`；runtime 仍零依赖，I6） |
| `vault/.scripts/config.example` | T3 桩 / T5 充实 | 运行参数 |
| `vault/.scripts/adapters/{web,paper,code,chat,video}.md` | T3 契约桩（可延期充实） | adapter 契约（video 仅 stub） |
| `vault/.search/UPGRADE.md` | T3 | Tier 0→3 升级说明 |
| `vault/.compile-manifest.json` | T5 运行期生成（committed） | card-slug 主键 manifest |
| `vault/.scripts/.session/` `.staging/` `.cache/` | T5 运行期（gitignored） | journal / 原子暂存 / LLM 缓存 |
| 根 `README.md` | T3 | 双仓初始化 + clone 指引 |
| 根 `src/` `tests/` | **不建** | spec §4.1 标注 Path A 下暂空、预留给 Path B；git 不跟踪空目录 |

---

## 附录 C 约束映射（C1–C8 → 落点）

> spec 附录 C 自述："每条是 step 1–2（SCHEMA.md / AGENTS.md）必须满足的可机器判别规则"。本表把每条 C 的**约束定义落点**（哪个文档承载规则）与**机械执行 / 验证落点**（哪个脚本 / 步骤落实）分开列 —— 因为有些约束在协议里定义、在脚本里强制。

| C# | 约束摘要（spec 引用） | 定义落点（Task） | 机械执行 / 验证落点（Task） |
|----|----------------------|------------------|-----------------------------|
| **C1** 核心文件格式 | `INDEX.md`（type 分组 / 纯文本 / 人工批注守护）、`log.md`（append-only / tokens+model 由 journal 承载 / >1000 行轮转）、`SCHEMA.md`（§5+§6 落盘） | **T1 SCHEMA.md**（定义三文件格式）+ **T2 AGENTS.md**（journal → log 的 tokens/model 承载契约） | **T5c** compile.py 机械重组 INDEX + 批注守护；**T5d** append log（tokens/model 取自 journal）；**log 轮转 = 配套延期** |
| **C2** 选卡 + 原子性 | 选卡启发式（共享 tag/alias/反链/术语，5–15，硬上限 15）、**Agent 写卡到 staging**、staging + `os.replace` 原子提交、`--commit` 重算 content_hash 校验、`--recover`、并发写乐观锁 | **T2 AGENTS.md**（选卡启发式 / 矛盾标注 / **写卡到 `.staging/` 指令** / 写前 baseline 比对 / journal 写入） | **T5d** compile.py（staging / `os.replace` / `--commit` 成功路径原子）；**`--recover` + `--commit` 重算校验 = 配套可延期**（损坏卡发现由 T5e lint manifest 双向同步兜底） |
| **C3** 状态机判据 | `status` 转换 / stale 纯时间驱动 + `domain_overrides` / confidence 判据表 / 防塌缩（>80% high 警告，分母=stable） | **T1 SCHEMA.md**（字段语义）+ **T2 AGENTS.md**（compile 时赋 confidence、矛盾降级） | **T5e** lint.py（stale 时间检测、防塌缩统计） |
| **C4** decision 状态 | `decision-status: proposed\|accepted\|rejected\|superseded`（与 `status` 解耦） | **T1 SCHEMA.md** | **T5e** lint.py（隐含字段校验） |
| **C5** 论文 source vs entity | 摘要唯一放 `source`；`entity` 仅 `primary-source` 反链 + 元数据，不复制摘要 | **T1 SCHEMA.md** | 协议约束为主（spec 未要求自动检） |
| **C6** Tier 触发可测 | `INDEX.md > 300 行` → 警告评估 Tier 1 | — | **T5e** lint.py |
| **C7** 运行细节 | `updated` bump 规则 / `config.example` 键（`model` `api_endpoint` `compile_batch_limit=10` `stale_days_default=90` `domain_overrides={}`）/ LLM 缓存键 / CLI 形态 / 批量上限语义（batch=commit 粒度、session=续编粒度） | **T1 SCHEMA.md**（config 键文档）+ **T2 AGENTS.md**（updated bump 规则） | **T5b** 脚本（config 键 + `--plan` 批量上限检测：`batch_limit_exceeded`）+ **T5f** CLI `main()` 路由。**LLM 响应缓存**：Agent 侧隐式管理（按 raw sha256 + adapter_version 键），compile.py 仅创建 `.cache/` 目录；缓存读写自动化非首交付 |
| **C8** 外部依赖 | topic 型 + §5.5 第③层需 Obsidian + Dataview；未装 lint 提示 | **T3 README.md** | **T6** Obsidian（lint 提示） |

---

## 实施期决策落位（带触发条件，非 TBD）

| 项 | 触发 | 落点 Task | 处置（spec §10） |
|----|------|-----------|------------------|
| `domain/*` 词表 | 首轮 ingest 完成 | **T4**（首轮 ingest 后） | 按实际内容定种子集，遵循 §5.3 命名规范；不预设 |
| `domain_overrides`（C3 stale 分域阈值） | 首轮 ingest 完成 | **T4**（随 `domain/*` 词表一并定） | 初值可空（fallback `stale_days_default=90`）；按首轮内容定 `{domain/x/*: N}` 映射 |
| 成本护栏阈值 | 首次批量 ingest 实测 | **T5d 后首次批量** | 机制已锁（sha256 增量 + 批量缓存）；硬上限已锁（单次 compile ≤10 篇 raw，超限拒绝 + 提示分批，**不自动切**）；告警阈值待实测校准 |

---

## 风险登记（显式标注，每条带触发判据 + 落点）

| # | 风险 | 触发 / 判据 | 处置 | 落点 |
|---|------|-------------|------|------|
| **R1** 手写 YAML 解析投降点 | 真实卡 frontmatter 出现极简解析器无法处理的结构（多行字符串、嵌套映射、引号转义、`conflicts:` 对象数组） | 先写覆盖 §6 frontmatter 子集的最小解析器 + 黄金样本测试；命中未覆盖结构 → 加 `pyyaml`（记入 config / README，作为"零依赖"的显式例外） | T5a |
| **R2** AGENTS.md <200 行预算 | `wc -l AGENTS.md` ≥ 200 | 字段细节下沉到 `SCHEMA.md` / adapter 契约；AGENTS.md 只留"四段工作流 + 指针" | T2 |
| **R3** Windows / Git Bash / cwd | `os.replace` 跨卷不原子；`printf` 行为；中文 / 空格路径；路径分隔符；命令 cwd 语境 | 脚本统一 `pathlib` + forward-slash；staging 与 target 保证同卷（均在 `vault/` 内）；本地 Windows 实跑验证；**命令一律假设 cwd = 产品 repo 根**（见全局约束），vault 操作用 `git -C vault` | T0 / T5 |
| **R4** T4 测试源偏科 | 选源未覆盖 web/paper/code/chat 多类型 | 选源清单**必须含 4 类各 ≥1**（video 不要求，属非目标） | T4 |

---

## Task 序列（依赖序）

依赖链：**T0 → T1 → T2 → T3 → 【T4 验证门】→ T5 → T6 → T7**。

> **关键依赖纪律（spec §10 + 任务关注点 §7.2）**：SCHEMA(T1) → AGENTS(T2) → 骨架(T3) → **手工 ingest 验证门(T4)** → 脚本(T5)。T4 是 M1–M4 的**首次真验**；**T4 不过不进 T5** —— 顺序反了会把协议错误固化进代码。

---

### Task 0：双仓 git init（§10 step0 · §4.4）

**前置：** 以下命令假设 cwd = 产品 repo 根（即 `my-llm-wiki/`，已是本仓库实际 cwd）。vault 是其子目录。

**文件：**
- 创建：产品 repo `.gitignore`；`vault/.gitignore`
- 一并首次 commit：产品 repo 的 `docs/`（设计 spec + 本计划 + 调研稿 `design-draft.md`）+ 根 `CLAUDE.md`；vault 的 `CLAUDE.md`（预存规范文档）

**接口：**
- 消费：无（起点）
- 产出：两个独立 git 仓库 + 各自 `.gitignore`（后续 Task 的 commit 目标）

- [ ] **Step 1：产品 repo init**

```bash
git init && printf "/vault/\n" >> .gitignore
```

- [ ] **Step 2：vault 独立 repo init**

```bash
git -C vault init && printf ".search/\n.scripts/.session/\n.scripts/.staging/\n.scripts/.cache/\n" >> vault/.gitignore
```

- [ ] **Step 3：验证两仓独立**

```bash
git rev-parse --show-toplevel          # → 产品 repo 根
git -C vault rev-parse --show-toplevel  # → .../vault（独立 toplevel，不同于上者）
cat .gitignore                          # 含 /vault/
cat vault/.gitignore                    # 含 .search/ 与三条 .scripts/ 项
```

预期：两 `toplevel` 不同；根 gitignore 含 `/vault/`；vault gitignore 含 `.search/` 与三条 `.scripts/` 项。

- [ ] **Step 4：commit（各仓各自）**

```bash
git add .gitignore docs CLAUDE.md && git commit -m "chore: 产品 repo 初始化（docs/ = 设计 spec + 实施计划 + 调研稿）"
git -C vault add CLAUDE.md .gitignore && git -C vault commit -m "chore: vault 独立 repo 初始化"
```

**Gate T0：** 两仓 `toplevel` 独立；`.gitignore` 内容如上。
**风险：** R3（cwd 语境 / Git Bash `printf`）—— 前置 + Step 3 已含验证。
**主线回归：** 无（不触碰 M1–M7）。

---

### Task 1：写 `vault/wiki/SCHEMA.md`（§10 step1 · §5+§6 · 附录 C1/C3/C4/C5）

**文件：**
- 创建：`vault/wiki/SCHEMA.md`

**接口：**
- 消费：spec §5（三轴 + 8 type + per-type + tags 命名 + slug/alias）、§6（卡片契约 + status/confidence + hash 契约 + 矛盾标注 + 双链规则）
- 产出：`SCHEMA.md` —— 被 T2 AGENTS.md、T5 脚本、所有编译卡引用的**字段 / 模板 / 规则真相源**

- [ ] **Step 1：落 §6 完整 frontmatter 模板 + 8 type 各一完整模板示例**

照 spec §6 的 SCHEMA 块原样落通用模板；逐 type 补专属字段（§5.2）：`entity`→`entity-type` 枚举、`source`→`sources`（必填）、`topic`→`tag-of`、`comparison`→`compares`、`decision`→`decision-status`（C4）、`query`→`question`。

- [ ] **Step 2：落三轴 + tags 命名规范 + slug/alias 规则**

照 §5.1（三轴正交表）、§5.3（tag 嵌套命名空间、禁裸 tag、近重复巡检）、§5.4（slug 字符集 + 禁 Windows 保留字 + 全局唯一 + 改名机制 + `[[ ]]` 解析序 + alias 唯一性硬约束）。

- [ ] **Step 3：落 status/confidence 双轴 + hash 契约 + 矛盾标注**

照 §6：`status: draft|stable|stale`（时间驱动）与 `confidence: high|medium|low`（证据驱动，正交）；manifest 结构（card-slug 主键、覆盖全库含手写卡、`raw_hashes`/`content_hash`/`adapter_version`/`last_session`）；`conflicts` 可选字段格式（**§6 矛盾标注**：`conflicts: [{card, claim, source, note}]`）。

- [ ] **Step 4：落 INDEX.md / log.md / SCHEMA.md 三文件格式定义（C1）**

C1：`INDEX.md`（type 分组 / 每条 `slug+title+status`(+可选 confidence/tags) / **纯文本不用 `[[ ]]`** / `<!-- human-notes:start -->…<!-- human-notes:end -->` 批注守护）；`log.md`（append-only / 每条 `{date, sid, raw_path, sha256, card_ids[], tokens, model}` / >1000 行轮转为 `log-YYYY-MM.md`）；`config.example` 键清单（C7）。

- [ ] **Step 5：自检对附录 C 约束清单**

逐条核对 SCHEMA.md 是否满足：C1（三文件格式）、C3（status/confidence 语义 + stale 阈值来源 `stale_days_default=90` + `domain_overrides` + 防塌缩分母=stable）、C4（decision-status）、C5（论文 source/entity 不重复）、C7（config 键 + updated bump 规则）。任一缺失 → 补。

- [ ] **Step 6：commit（vault 仓）**

```bash
git -C vault add wiki/SCHEMA.md && git -C vault commit -m "feat: 落盘 SCHEMA.md 卡片契约（§5+§6 + 附录 C1/C3/C4/C5）"
```

**Gate T1（G-SCHEMA，pass/fail）：** pass = 上述 C1/C3/C4/C5/C7 约束在 SCHEMA.md 中均有可机器判别的落点（字段名 / 枚举 / 格式定义齐全）；fail = 任一约束缺定义。
**主线落点：** M2、M4 的**规则源**在此落定（机械复验在 T5e）；**首验留 T4**（本 Task 无卡可跑 Gate，不称"回归"）。
**风险：** 无新增。

---

### Task 2：写 `vault/AGENTS.md` + `vault/CLAUDE.md` `@` 导入（§10 step2 · §9 · 附录 C1/C2/C3）

**文件：**
- 创建：`vault/AGENTS.md`
- 修改：`vault/CLAUDE.md`（顶部加 `@AGENTS.md` 导入行）

**接口：**
- 消费：T1 的 `SCHEMA.md`（指针引用，不复制）、spec §4.3（执行模型 + session journal）、§9（协议可移植 + 去 Claude 化三原则）、附录 C1/C2/C3
- 产出：`AGENTS.md` —— 被 Claude Code / Codex / openclaw 直接读取的**编译器协议**（agent 无关、<200 行）

- [ ] **Step 1：写四段工作流（去 Claude 化，§9）**

四段：① 读 `SCHEMA.md` + 接 raw → ② 编译单卡（1 主卡 + 关联卡，选卡启发式 C2）→ ③ 每写/改一张卡 append session journal（§4.3 step③ 字段：`{card, action, baseline_content_hash, new_content_hash, raw, tokens, model}`）→ ④ 调 `compile.py --commit`。主语用 “the agent”；操作只用通用文件读写 + `.scripts/*.py`；MCP 标可选。另含一段**周期性语义 lint**（§7 第二层：术语归一 / tag 合并拆分建议 / 语义近重复 / stale 复查；触发周期与阈值随用随定，spec §10 末列为 AGENTS.md step2 实施细节，不写死 —— G6）。

- [ ] **Step 2：落选卡启发式 + staging 写卡 + 矛盾标注 + 写前乐观锁（C2）**

C2：候选 = 共享 ≥1 tag / alias 重叠 / 已有反链 / 标题术语重叠；选 5–15，硬上限 15（超出记"更多关系见 INDEX"）；更新仅限追加 `## 相关` 链接行 + 用 `conflicts` 标注直接冲突（§6）；**Agent 编译产出的卡写入 `.scripts/.staging/<slug>.md`（不直接写 `wiki/`）**，由 `compile.py --commit` 校验后 `os.replace` 落盘；写卡前比对 baseline `content_hash`，变化则放弃该卡、journal 标 `skipped:conflict`、不重试不阻塞整批。

- [ ] **Step 3：落 compile 时 confidence 赋值 + journal→log 承载（C1/C3）**

C3：compile 时按证据判据赋 confidence（权威一手=high / 单一或二手=medium / 存疑推测=low）；发现撤稿/反驳 → 降级 + 记 `conflicts`（非 recompile 触发）。C1：`tokens`/`model` 由 journal 承载，`compile.py --commit` 从 journal 取值落 log（AGENTS 写 journal、不直接写 log）。

- [ ] **Step 4：行数预算自检（R2）**

```bash
wc -l vault/AGENTS.md   # 预期 < 200
```

≥ 200 → 把字段细节下沉到 SCHEMA.md（T1）/ adapter 契约（T3），AGENTS.md 只留工作流 + 指针。

- [ ] **Step 5：`vault/CLAUDE.md` 顶部加 `@AGENTS.md` 导入**

把现有"协议导入"占位说明替换为实写 `@AGENTS.md` 导入行（§9）；正文保留知识库管理规范（去重，不漂移）。

- [ ] **Step 6：自检对附录 C2/C3 + 去 Claude 化三原则**

核对：C2（选卡 / staging 写卡 / 乐观锁 / journal 字段）、C3（confidence 赋值 / 矛盾降级）；主语中性、操作通用、MCP 可选。

- [ ] **Step 7：commit（vault 仓）**

```bash
git -C vault add AGENTS.md CLAUDE.md && git -C vault commit -m "feat: AGENTS.md 编译器协议 + CLAUDE.md @导入（§9 + 附录 C1/C2/C3）"
```

**Gate T2（G-AGENTS，pass/fail）：** pass = 四段工作流齐全 + `<200 行` + 去 Claude 化三原则命中 + C2/C3 约束可机器判别；fail = 超行 / 缺段 / Claude 专有依赖 / C2/C3 缺定义。
**主线落点：** M1 的**协议前提**在此成立（Claude Code 读 AGENTS 能编译 + 写 staging）；**首验留 T4**。
**风险：** R2（<200 行）—— Step 4 已含自检。

---

### Task 3：建骨架（§10 step3 · §4.1）

**文件：**
- 创建：`vault/wiki/INDEX.md`、`vault/wiki/log.md`（空壳）；`vault/raw/{web,paper,code,chat,video}/`（空目录，可放 `.gitkeep`）；`vault/wiki/{entities,concepts,topics,comparisons,howtos,decisions,sources,queries}/`（空目录）；`vault/.scripts/{compile.py,lint.py,config.example}`（桩文件，含 docstring 指 T5 实现）；`vault/.scripts/adapters/{web,paper,code,chat,video}.md`（契约桩，video 仅 stub）；`vault/.search/UPGRADE.md`；根 `README.md`

**接口：**
- 消费：T1 SCHEMA（目录 / 文件格式）、§4.1 目录树、§4.4 双仓指引
- 产出：完整空结构 —— T4 在此结构内手工 ingest；T5 在此桩上实现脚本

- [ ] **Step 1：建目录树（照 §4.1）**

`raw/{web,paper,code,chat,video}/` + `wiki/{INDEX.md,log.md}` + `wiki/<8 目录>/` + `.scripts/` + `.scripts/adapters/` + `.search/`。空目录用 `.gitkeep` 占位。（**不建**根 `src/` `tests/` —— Path A 下保持空。）

- [ ] **Step 2：INDEX.md / log.md 空壳（C1 格式）**

`INDEX.md`：按 8 type 分组的标题骨架（无条目）；`log.md`：append-only 头注释。格式照 T1 SCHEMA.md 的 C1 定义。

- [ ] **Step 3：`.scripts/` 桩文件**

`compile.py` / `lint.py`：仅 shebang + module docstring + `def main(): ...`（指 T5 实现，不写逻辑）。`config.example`：照 C7 键清单（`model` / `api_endpoint` / `compile_batch_limit=10` / `stale_days_default=90` / `domain_overrides={}`）。

- [ ] **Step 4：adapters 契约桩（C8 + §4.3，占位默认值）**

`web/paper/code/chat.md`：每个写"输入 → `raw/<type>/<id>.md` 转换"的契约骨架，含占位默认（标题来源 = 首个 `<h1>` 或 `<title>`；摘要 ≤200 字；tag 3–8 个；frontmatter 必填 = §6 通用 10 字段 + 该 type 专属；§4.3 复现性约束）。桩文件允许留 `TODO(T4-充实)`。`video.md`：仅接口契约 stub（§8.1，非目标，不实现）。**4 个 adapter 充实属"范围内非主线"，可延期到 T4 后按需补。**

- [ ] **Step 5：`.search/UPGRADE.md`（C7）**

照 C7 大纲：Tier 触发条件（§2.2）+ 各 Tier 升级步骤 + 索引产物布局。

- [ ] **Step 6：根 `README.md`（C8 + §4.4）**

双仓初始化指引（spec §4.4 init 命令，**按 cwd = 产品 repo 根语境**）+ 新机器两步 clone + Obsidian 打开 `vault/` + **Dataview 插件依赖说明（C8）**。

- [ ] **Step 7：验证结构完整**

```bash
# 目录齐、.gitignore 生效、桩文件可 parse（语法层）
python -c "import ast; ast.parse(open('vault/.scripts/compile.py').read()); ast.parse(open('vault/.scripts/lint.py').read()); print('syntax ok')"
```

- [ ] **Step 8：commit（两仓各自）**

```bash
git -C vault add -A && git -C vault commit -m "chore: vault 骨架（§4.1 目录树 + 桩文件）"
git add README.md && git commit -m "docs: README 双仓指引（§4.4 + C8）"
```

**Gate T3（G-SKELETON，pass/fail）：** pass = 目录树与 §4.1 一致 + `.gitignore` 覆盖运行期项 + 桩文件语法通过 + README 含双仓/Dataview 指引；fail = 缺目录 / 桩语法错 / 漏 Dataview 说明。
**主线回归：** 无（骨架不触碰 M1–M7；M1–M7 在 T4/T5 首验）。
**风险：** 无。

---

### Task 4：手工 ingest 验证门（§10 step4）【M1–M4 首验 · 不过不进 T5】

> **这是整份计划的验证门。** T1/T2 的协议（SCHEMA / AGENTS）= "协议即代码"，**唯一可信验证 = 真实 ingest**（任务关注点 §7.1）。T4 用 Claude Code 按 AGENTS.md 真编译 3–5 篇多类型源；过 M1–M4 才允许进 T5 写自动化，否则协议错误会被固化进脚本。

**文件：**
- 创建：`vault/raw/{web,paper,code,chat}/<id>.md`（3–5 篇测试源，手动备好 Markdown 入库）；相应 `wiki/<type>/<slug>.md` 卡（Claude Code 编译产出）

**接口：**
- 消费：T1 SCHEMA + T2 AGENTS + T3 骨架
- 产出：3–5 张落盘卡 + 首轮 ingest 经验 → **`domain/*` 词表 + `domain_overrides` 种子集（实施期决策）**；验证协议可工作

- [ ] **Step 1：选 3–5 篇代表性源（R4）**

**必须覆盖 web / paper / code / chat 四类各 ≥1**（video 不要求，属非目标）。源提前手工转成 `raw/<type>/<id>.md`（adapter 充实前手工剪藏 / 转换）。

- [ ] **Step 2：Claude Code 在 vault/ 内读 AGENTS.md 逐篇编译**

对每篇 raw：Claude Code 按 AGENTS.md 四段工作流 → 生成 1 主卡 + 更新关联卡（选卡启发式 C2，卡写 `.staging/`）→ 手工 append session journal（§4.3 step③ 字段；T5 前手工模拟）。

- [ ] **Step 3：手工核 M1（编译闭环）**

每篇 raw 产出 ≥1 张落盘 `wiki/<type>/<slug>.md`，frontmatter `hash` == 对该 raw 用 `sha256sum` 现场算出的值（**可机械核、堵手填假值**；T5 前 `compile.py --plan` 未实现，手算 sha256 填入并比对）。

- [ ] **Step 4：手工核 M2（SCHEMA 合规）**

每卡通用字段齐全 + type↔目录一致 + per-type 专属字段（entity 有 `entity-type` / source 有 `sources` / decision 有 `decision-status` 等）。

- [ ] **Step 5：手工核 M3（双链）**

每卡 ≥2 出链；`[[x]]` 经 slug 精确或 alias 大小写不敏感命中现存卡；alias 全库无冲突（**手工粗筛**；权威判定在 T5b `--plan` alias 前置，T5b 首跑若发现冲突 → 回 T4 归一 alias，不视为协议缺陷）。

- [ ] **Step 6：手工核 M4（三轴分类）**

type 单选↔目录；aliases 列表；tags 全嵌套命名空间、无裸 tag。

- [ ] **Step 7：落 `domain/*` 词表 + `domain_overrides` 种子集（实施期决策）**

据首轮实际内容，定 `domain/*` 种子 tag + `domain_overrides` 初值（遵循 §5.3 / C3）；写入 SCHEMA.md 的种子示例区（非预设词表，随用随长）。

- [ ] **Step 8：commit（vault 仓）**

```bash
git -C vault add -A && git -C vault commit -m "feat: 首轮手工 ingest 3–5 篇（M1–M4 验证门 + domain 种子）"
```

**Gate T4（G-INGEST = G-M1 ∧ G-M2 ∧ G-M3 ∧ G-M4，pass/fail）：** pass = M1–M4 四项手工核全过（Gate 总表判据）+ 测试源覆盖 web/paper/code/chat；fail = 任一不过。**回路（区分协议 vs 执行缺陷）：**
- M2/M4 fail（字段 / tag 结构）→ 多半协议表达不清 → **回 T1/T2 修协议**；
- M1（产卡）/ M3（双链命中）fail → 先**回 T4 Step 2 重编这批卡**；连续两批仍 fail 再回 T2 查选卡启发式。
- 任一情况：**不进 T5**。

**主线回归：** M1、M2、M3、M4 首验。**这是硬门 —— 不过则 T5 自动化的全部前提不成立。** 亦是 **Phase I（手工可用）的退出门**：过此门，系统在手工模式已可用（见「阶段视图」），可暂停评估再决定是否进 Phase II。
**风险：** R4（测试源偏科）—— Step 1 强制 4 类覆盖。

---

### Task 5：Python 薄脚本（§10 step5 · §4.3 · §6 · §7）【M5 + M6（机械）+ M7】

> TDD 的确定性 Python（任务关注点 §7.1）。每个子 Task = 失败测试 → 实现 → 通过 → commit。**接口签名锁定，实现体留给执行**（spec §10 末声明：实施细节不预锁；本计划不写成第二份设计稿）。所有函数落 `vault/.scripts/`。
>
> **子任务序：5a → 5b → 5c → 5d → 5e → 5f**（`regen_index` 在 5c 创建供 5d 调用；`build_link_index`/`sync_manifest` 在 5b 创建供 5e lint 复用；5f `main()` 调 5a–5e 已测函数 —— 避免“先用后定义”）。
>
> **T4→T5 过渡（L4，阻塞 M7）**：T4 手工产出的 3–5 张卡 + 手工 journal 尚未进 manifest（manifest 在 5b 才生成）。5b 实现 `--sync` 后、5e 实跑 lint（Step 5）前，**必须**先把 T4 产出纳入 manifest：T4 journal 若已按 §4.3 step③ 格式手工写好 → 直接 `--commit <t4-sid>`（5d）；否则 `--sync` 注册 T4 wiki 卡（`origin=manual`）。否则：①`--plan` 把 T4 的 raw 全标 `to_compile`（重复编译）；②`lint` 对 T4 卡报 `manifest_missing_entry` → M7 Gate「T4 卡 0 finding」直接 fail。

**共享接口（T5 各子 Task 依赖）：**

```
# vault/.scripts/compile.py
parse_card(path) -> (frontmatter: dict, body: str)                       # 5a
compute_raw_hash(path) -> str                                             # 5b，raw 文件字节 sha256
compute_adapter_version(adapters_dir, type) -> str                        # 5b，adapters/<type>.md 内容 sha256
load_manifest(vault_root=None) -> dict                                    # 5b，card-slug 主键（覆盖全库含手写卡，§6）
build_link_index(vault_root) -> (slugs: set[str], alias_to_slug: dict)    # 5b，扫全库 wiki 卡 frontmatter（§5.4 解析序：精确 slug → 大小写不敏感 alias）；lint(5e) 与 5b alias 预检共享，避免各写一套
sync_manifest(vault_root) -> list[str]                                    # 5b（--sync）：扫 wiki/ 找 manifest 未登记卡，注册（origin=manual, raw_hashes={}），返回新登记 slug（§4.3/§6 —— manifest 覆盖全库的机制）
plan_compile(vault_root, raw_dir=None, adapters_dir=None) -> PlanResult   # 5b；内部 load_manifest + build_link_index；raw_hashes 多源首轮 1:1、多源为实施期演进（§6）
regen_index(vault_root, old_index_text) -> str                            # 5c，机械重组、不走 LLM
commit_session(sid, vault_root) -> CommitResult                           # 5d，读 journal→原子写 manifest+INDEX+log→清空 journal
main(argv) -> int                                                         # 5f，CLI 路由（--plan/--commit/--sync），调 5a–5e 已测函数（C7）
# vault/.scripts/lint.py
run_lint(vault_root) -> list[Finding]                                     # 5e，复用 compile.build_link_index（broken_link 解析）
main(argv) -> int                                                         # 5f，CLI 路由（--fix 配套延期）

# 最小数据契约
PlanResult:   { to_compile: list[str],               # 变更的 raw 名（raw 驱动，§4.3）
                skipped: list[str],
                alias_conflicts: list[tuple[str,str]],
                batch_limit_exceeded: bool,          # len(to_compile) > compile_batch_limit(默认10) → 提示分批、main 退出码非零（C7，G8）
                journal_residue: bool }              # .session/ 有非空 journal → 提示 --recover（§4.3；--recover 本身仍配套延期，G2）
CommitResult: { committed: list[str], skipped: list[str], suspect: list[str] }   # suspect 留给配套 --commit 重算校验
Finding:      { rule: str, slug: str, msg: str, severity: str }   # severity(error|warning|info) 由各 rule 实现定；lint 整体"以报告为主"、不阻断编译（§7，I1）
# Finding.rule 枚举（须与 5e 测试断言逐一对齐）：
#   orphan | broken_link | missing_frontmatter | tag_near_dup
#   | manifest_missing_entry | manifest_dangling_entry
#   | conflicts_dead_link | unresolved_conflicts | stale | confidence_collapse
#   | tier1_eval_suggested
```

**测试基础设施约定（T5 全程适用，避免测试无法运行）：**

- **Runner**：pytest（**dev 依赖**；runtime 仍零依赖 —— 仅测试期需要，与"零依赖"声明不冲突）。
- **落点**：测试文件统一 `vault/.scripts/test_<mod>.py`（与被测代码**同仓同目录**；**不**用产品 repo 根 `tests/`，spec §4.1 该目录 Path A 下保持空）。
- **import**：`from compile import parse_card, plan_compile, regen_index, commit_session` / `from lint import run_lint`（同目录直 import）。
- **fixture / helper**：用 pytest 内建 `tmp_path` 构造临时 vault；下文测试中 `_setup_minimal_vault` / `_write_journal` / `_write_staging_card` / `_journal_lines` / `manifest_with*` 等均为**测试本地 helper**（在各 test 文件顶部或 `conftest.py` 自定义），**不是被测接口**。
- **下文测试段为"带约定的示意"**：展示断言意图与驱动实现的契约，fixture 细节按上约定补；不是可逐字粘贴的成品。

---

#### Task 5a：frontmatter 解析（R1 投降点）

**文件：**
- 创建：`vault/.scripts/compile.py` 内 `parse_card`；`vault/.scripts/test_compile.py`

- [ ] **Step 1：写失败测试**

```python
from compile import parse_card

def test_parse_card_round_trip(tmp_path):
    p = tmp_path / "card.md"
    p.write_text("---\nid: foo\ntype: concept\ntitle: Foo\naliases: [F]\n"
                 "tags: [domain/x]\nstatus: draft\nconfidence: medium\n"
                 "created: 2026-07-12\nupdated: 2026-07-12\nhash: abc\n---\n# Foo\nbody\n",
                 encoding="utf-8")
    fm, body = parse_card(str(p))
    assert fm["id"] == "foo" and fm["type"] == "concept"
    assert fm["tags"] == ["domain/x"] and fm["aliases"] == ["F"]
    assert body.startswith("# Foo")

def test_parse_card_conflicts_array(tmp_path):   # 触发 R1 的结构
    p = tmp_path / "card.md"
    p.write_text("---\nconflicts: [{card: bar, claim: \"x\"}]\n---\nbody\n", encoding="utf-8")
    fm, _ = parse_card(str(p))
    assert fm["conflicts"][0]["card"] == "bar"

def test_parse_card_chinese_title_aliases(tmp_path):   # I2：中文走 aliases/title（slug 纯 ASCII，§5.4；Windows UTF-8）
    p = tmp_path / "card.md"
    p.write_text("---\nid: ctrag\ntype: concept\ntitle: 编译时RAG\naliases: [编译期RAG, 编译时检索]\n"
                 "tags: [domain/ai/rag]\nstatus: stable\nconfidence: high\n"
                 "created: 2026-07-12\nupdated: 2026-07-12\nhash: abc\n---\n# 编译时RAG\n正文\n",
                 encoding="utf-8")
    fm, body = parse_card(str(p))
    assert fm["title"] == "编译时RAG"
    assert fm["aliases"] == ["编译期RAG", "编译时检索"]
    assert body.startswith("# 编译时RAG")
```

- [ ] **Step 2：跑测试，确认失败**

`python -m pytest vault/.scripts/test_compile.py::test_parse_card_round_trip -v` → FAIL（`parse_card` 未定义 / ImportError）。

- [ ] **Step 3：写最小实现覆盖 §6 frontmatter 子集**

stdlib 手写极简 YAML（仅覆盖 §6 所用结构：标量 / 列表 `[a, b]` / 简单对象数组）。`test_parse_card_conflicts_array` 若无法覆盖 → **触发 R1**：加 `pyyaml`，记入 `config.example` + README。

- [ ] **Step 4：跑测试通过** → PASS。

- [ ] **Step 5：commit**

```bash
git -C vault add .scripts/compile.py .scripts/test_compile.py && git -C vault commit -m "feat(5a): frontmatter 解析（stdlib 优先，R1 投降点）"
```

**Gate T5a：** 两测试 PASS；若加 `pyyaml` → README / config 记录例外。
**主线回归：** 无（工具函数，未触 M；M5 在 5b）。
**风险：** R1 —— Step 3 明示投降判据。

---

#### Task 5b：`--plan` 双比对 + alias 前置 + `--sync`（M5 核心）

**文件：**
- 创建：`vault/.scripts/compile.py` 内 `compute_raw_hash` / `compute_adapter_version` / `load_manifest` / `build_link_index` / `sync_manifest` / `plan_compile`；`--plan` / `--sync` 行为（CLI 路由在 5f）；`test_compile.py` 加用例

- [ ] **Step 1：写失败测试（跳过判定 + adapter 重编 + alias 冲突前置 + --sync 注册 + batch 超限）**

```python
from compile import plan_compile, sync_manifest, load_manifest

def test_unchanged_raw_skipped(vault_with_raw):      # helper：建 manifest + 未变 raw
    r = plan_compile(str(vault_with_raw.root))        # vault_root；raw/adapters/manifest 内部解析
    assert r.to_compile == [] and "raw_a" in r.skipped

def test_adapter_version_change_recompiles(vault_with_raw):
    vault_with_raw.bump_adapter("web")                # helper：改写 adapters/web.md → adapter_version 变
    r = plan_compile(str(vault_with_raw.root))
    assert "raw_a" in r.to_compile

def test_alias_conflict_excluded_rest_proceed(vault_with_clash):   # helper：两卡同 alias(大小写不敏感)
    r = plan_compile(str(vault_with_clash.root))
    assert r.alias_conflicts != []
    assert vault_with_clash.clean_slug in r.to_compile           # 非冲突卡照常进清单

def test_sync_registers_manual_card(vault_with_manual_card):      # G1：手写卡入 manifest
    new = sync_manifest(str(vault_with_manual_card.root))
    assert vault_with_manual_card.manual_slug in new
    m = load_manifest(vault_root=str(vault_with_manual_card.root))
    assert m[vault_with_manual_card.manual_slug]["origin"] == "manual"
    assert m[vault_with_manual_card.manual_slug]["raw_hashes"] == {}

def test_plan_batch_limit_exceeded(vault_with_many_raw):          # G8：C7 超限检测
    r = plan_compile(str(vault_with_many_raw.root))   # helper：raw 数 > compile_batch_limit(10)
    assert r.batch_limit_exceeded is True
```

- [ ] **Step 2：跑测试，确认失败** → FAIL。

- [ ] **Step 3：实现**：
  - `--plan`（`plan_compile`）：算每 raw `sha256 + adapter_version`（= `adapters/<type>.md` 内容 sha256，§6），与 manifest 比，**两者皆未变才跳过**（§6）；
  - alias 唯一性预检**调 `build_link_index(vault_root)`** 扫全库（§5.4），冲突卡剔除、其余照常（修 L1：原签名无 wiki 数据源，现由 `vault_root` 内部解析；manifest 不含 aliases，§6）；
  - `--sync`（`sync_manifest`）：扫 `wiki/` 找 manifest 未登记卡，注册（`origin=manual, raw_hashes={}`，§4.3/§6）—— manifest 覆盖全库的机制；
  - `len(to_compile) > compile_batch_limit`（默认 10）→ `batch_limit_exceeded=True`（C7：main 退出码非零、提示分批、不自动切）；
  - `.session/` 有非空 journal → `journal_residue=True`（§4.3：提示 `--recover`；`--recover` 本身仍配套延期，G2）。

- [ ] **Step 4：跑测试通过** → PASS。

- [ ] **Step 5：主线回归 G-M5（跳过判定 + manifest 覆盖全库）**

二次 `--plan` 对未变 raw 输出跳过；`--sync` 后 manifest 以 card-slug 主键、覆盖全库（含手写卡）。

- [ ] **Step 6：commit**

```bash
git -C vault add .scripts/compile.py .scripts/test_compile.py && git -C vault commit -m "feat(5b): --plan 双比对 + alias 前置 + --sync + batch 检测（M5）"
```

**Gate T5b（G-M5 跳过判定 + manifest 覆盖，pass/fail）：** pass = 五测试 PASS（跳过/重编/alias 剔除/--sync 注册/batch 超限）+ 行为符合 §4.3/§6/§5.4/C7；fail = 重复编译 / 漏 alias 冲突 / 手写卡不入 manifest / 漏 batch 超限 / 阻断整批。
**主线回归：** M5（跳过判定 + manifest 主键 + 覆盖全库）首验。
**风险：** R3（路径，`pathlib`）。

---

#### Task 5c：`regen_index` / INDEX 机械重组（M6 机械）

**文件：**
- 创建：`vault/.scripts/compile.py` 内 `regen_index`；`test_compile.py` 加 INDEX 专项

- [ ] **Step 1：写失败测试**

```python
from compile import regen_index

def test_index_regen_preserves_human_notes(vault_with_cards):   # helper：建几张卡 + 旧 INDEX 含批注
    old = "# INDEX\n## concepts\n<!-- human-notes:start -->\n保留这段\n<!-- human-notes:end -->\n"
    new = regen_index(str(vault_with_cards.root), old)
    assert "保留这段" in new
    assert "<!-- human-notes:start -->" in new and "<!-- human-notes:end -->" in new

def test_index_uses_plain_text_not_wikilinks(vault_with_cards):
    new = regen_index(str(vault_with_cards.root), "")
    assert "[[" not in new   # C1 / §7 孤儿规则：INDEX 不用双链
```

- [ ] **Step 2：跑测试，确认失败** → FAIL。

- [ ] **Step 3：实现**：`regen_index` 读全库 frontmatter 的 `slug/title/status`，按 type 分组纯文本输出；**type 顺序固定为 §5.2 列举序（concept/entity/source/topic/comparison/howto/decision/query）、组内按 slug 字典序** —— 保证重组确定（同输入同输出），避免无意义 git diff（I3）；从旧 INDEX 抽 `<!-- human-notes:start -->…<!-- end -->` 标记对内容重生成后注回（不走 LLM）。

- [ ] **Step 4：跑测试通过** → PASS。

- [ ] **Step 5：commit**

```bash
git -C vault add .scripts/compile.py .scripts/test_compile.py && git -C vault commit -m "feat(5c): regen_index 机械重组 + 人工批注守护（M6 机械）"
```

**Gate T5c（G-M6 机械，pass/fail）：** pass = 两测试 PASS（批注守护 + 纯文本不用 `[[ ]]`）；fail = 用了 `[[ ]]` / 批注丢失。
**主线回归：** M6（机械层）首验。Agent 路径层在 T7 整体验。
**风险：** R1（复用 `parse_card`）。

---

#### Task 5d：session journal + `--commit` 成功路径原子提交（M5 提交半）+ log 落盘

**文件：**
- 创建：`vault/.scripts/compile.py` 内 `commit_session`；`--commit <sid>` CLI

- [ ] **Step 1：写失败测试（journal → manifest + INDEX + log，成功路径原子）**

```python
from compile import commit_session, load_manifest

def test_commit_happy_path_atomic(tmp_path):
    v = tmp_path / "vault"
    _setup_minimal_vault(v)                                   # helper：建 wiki/INDEX.md+log.md、.scripts/.staging/.session/
    slug, new_hash = "foo", "deadbeef"
    _write_journal(v, sid="s1", card=slug, new_content_hash=new_hash, tokens=1234, model="m")  # helper
    _write_staging_card(v, slug, body="# Foo")                # helper：卡写 .staging/<slug>.md
    result = commit_session(sid="s1", vault_root=str(v))
    assert slug in result.committed
    m = load_manifest(vault_root=str(v))
    assert m[slug]["content_hash"] == new_hash and m[slug]["last_session"] == "s1"
    idx = (v / "wiki" / "INDEX.md").read_text(encoding="utf-8")
    assert "<!-- human-notes" in idx or "## " in idx          # INDEX 经 regen_index（5c）重组
    log = (v / "wiki" / "log.md").read_text(encoding="utf-8")
    assert "s1" in log and "1234" in log                       # tokens/model 取自 journal
    assert _journal_lines(v) == 0                              # 提交后清空 journal
```

- [ ] **Step 2：跑测试，确认失败** → FAIL。

- [ ] **Step 3：实现**：`--commit <sid>` 读 session journal 作变更集（§4.3 step④，**不靠 git diff**）→ **同一 card 的多条 journal 记录取最后一条**（`new_content_hash` 最新，I5）→ `.staging/<slug>.md` 逐个 `os.replace` 到目标（同卷，R3），最后 write-temp + rename 原子写 manifest 正本（hash/manifest **最后写**）→ 调 `regen_index`（5c 已实现，C1 机械重组 + 人工批注守护）→ append `log.md`（tokens/model 取自 journal）→ **清空 journal（`.jsonl` 截断至 0 行；空 journal 不被 `--plan` 的 `journal_residue` 误报，G13）**。

- [ ] **Step 4：跑测试通过** → PASS。

- [ ] **Step 5：成本护栏落位（实施期决策）**

首次批量后实测：硬上限已锁（单次 `--commit` ≤10 篇 raw，超限退出码非零 + 提示分批，**不自动切**，C7）；告警阈值记入 `config.example` 待校准。

- [ ] **Step 6：主线回归 G-M5（提交）**

manifest/INDEX/log 成功路径原子一致；INDEX 机械重组（regen_index）、不走 LLM、批注保留。

- [ ] **Step 7：commit**

```bash
git -C vault add .scripts/compile.py .scripts/test_compile.py && git -C vault commit -m "feat(5d): --commit journal→manifest+INDEX+log 成功路径原子提交（M5 提交）"
```

**Gate T5d（G-M5 提交，pass/fail）：** pass = journal 空则无事可提交、非空则**成功路径**原子落盘三处一致 + journal 清空 + INDEX 经 regen_index 机械生成 + log tokens 来自 journal；fail = 非原子 / INDEX 需 LLM / 批注丢失。
**主线回归：** M5（提交）首验。
**风险：** R3（`os.replace` 同卷）。
**配套（延期）：** `--commit` 重算磁盘 content_hash 校验 + `--recover`（C2）—— 损坏卡的【检测】由 lint manifest 双向同步（5e）兜底，【自动恢复】整体延期、首交付不做。

---

#### Task 5e：`lint.py` 结构层（M7 + M2/M3/M4 机械复验）

**文件：**
- 创建：`vault/.scripts/lint.py` 内 `run_lint`；`vault/.scripts/test_lint.py`

- [ ] **Step 1：写失败测试（构造缺陷样本，各报一项）**

```python
from lint import run_lint

def test_lint_orphan_brokenlink_missingmeta_tagdup(vault_with_defects):
    rules = {f["rule"] for f in run_lint(str(vault_with_defects.root))}
    assert {"orphan", "broken_link", "missing_frontmatter", "tag_near_dup"} <= rules

def test_lint_manifest_bidirectional(vault_with_manifest_mismatch):
    rules = {f["rule"] for f in run_lint(str(vault_with_manifest_mismatch.root))}
    assert "manifest_missing_entry" in rules and "manifest_dangling_entry" in rules

def test_lint_conflicts_stale_collapse(vault_with_semantic_defects):
    rules = {f["rule"] for f in run_lint(str(vault_with_semantic_defects.root))}
    assert {"conflicts_dead_link", "unresolved_conflicts", "stale", "confidence_collapse"} <= rules

def test_lint_topic_source_exempt_from_orphan(vault_topic_source):
    findings = run_lint(str(vault_topic_source.root))
    assert all(f["rule"] != "orphan" for f in findings)       # topic/source 0 入链不报 orphan（§7）

def test_lint_tier1_warn_index_size(vault_big_index):
    rules = {f["rule"] for f in run_lint(str(vault_big_index.root))}
    assert "tier1_eval_suggested" in rules                     # INDEX >300 行（C6）
```

- [ ] **Step 2：跑测试，确认失败** → FAIL。

- [ ] **Step 3：实现**（§7 清单）：孤儿（type-aware，topic/source 豁免）、断链、缺 frontmatter、tag 大小写近重复、manifest 双向同步、conflicts 死链 + 未决 conflicts、stale（纯时间驱动 + `domain_overrides`，C3）、confidence 防塌缩（分母=stable，>80% high 警告，C3）、INDEX >300 行 Tier 1 预警（C6）。返回 `list[Finding]`（结构见共享接口）。**以报告为主**；破坏性自动修需显式 `--fix`。

- [ ] **Step 4：跑测试通过** → PASS。

- [ ] **Step 5：L4 过渡（manifest bootstrap）→ 对 T4 的 8 卡实跑 lint（F3 端到端）**

**前置（L4，启动第一步强制）**：实跑 `python .scripts/compile.py --sync`（cwd = vault）把 T4 的 8 张卡注册进 manifest（`origin=manual, raw_hashes={}`，衍生/手写卡 frontmatter `hash:""`）。否则 lint 对 8 卡报 `manifest_missing_entry` 误报。**L4 核心生效判据**：`--sync` 后 lint 对 8 卡不再报 `manifest_missing_entry`。**注**：manual 卡 `raw_hashes={}` 不建立 raw 关联，故 `--plan` 对 T4 的 4 raw 仍标 `to_compile`（预期，非 bug——Phase II 后经真实 `--commit` 才建 `origin=raw` 关联；M5 跳过判定由 T5b helper 测试覆盖，不依赖 T4 真实卡）。

然后 `python .scripts/lint.py` → 对 T4 的 8 卡 + **真实 manifest** 跑通端到端：应 0 finding（或仅预期项）。**F3（落实启动第一步）**：manifest↔lint 闭环在 T4 被手工绕过，此处补验——hash 双向同步 / 孤儿 / 断链 / manifest_missing_entry / manifest_dangling_entry 全可判，否则该闭环永不验证。

- [ ] **Step 6：主线回归 G-M7 + G-M2 + G-M3 + G-M4**

用 lint 机械复验 T4 的卡：M2（字段/type↔目录）、M3（断链/alias/出链）、M4（tag 规范）、M7（全缺陷类型可检出）。

- [ ] **Step 7：commit**

```bash
git -C vault add .scripts/lint.py .scripts/test_lint.py && git -C vault commit -m "feat(5e): lint.py 结构层（M7 + M2/M3/M4 机械复验）"
```

**Gate T5e（G-M7 ∧ G-M2 ∧ G-M3 ∧ G-M4 机械复验 + F3 端到端，pass/fail）：** pass = 五测试 PASS + **F3 端到端**：lint.py 对 T4 的 8 卡 + **真实 manifest**（经 L4 `--sync` 注册）跑通 0 finding，且 hash 双向同步 / 孤儿 / 断链 / manifest_missing_entry / manifest_dangling_entry 全可判（manifest↔lint 闭环在 T4 被手工绕过，T5 补验，否则该闭环永不验证）；fail = 漏报缺陷类型 / T4 卡误报 / manifest↔lint 闭环未验 / L4 未执行（8 卡未入 manifest）。
**主线回归：** M7 首验；M2/M3/M4 从手工核升级为机械复验。
**风险：** R1（lint 复用 `parse_card`）。
**配套（延期）：** `--refresh-topics`（§5.5）/ `--rename`（§5.4）—— 标 T5 配套，首交付不做。

---

#### Task 5f：CLI `main()` 路由（C7 · M6 端到端前提）

> 5a–5e 的函数都测过，但 Claude Code 靠 `python .scripts/compile.py --plan` 调用 —— **没有 `main()` 路由则脚本不可调用**，T7 Agent 端到端跑不了（G7）。本 Task 是薄胶水：argv → 调已测函数 → stdout + 退出码。

**文件：**
- 创建：`vault/.scripts/compile.py` 内 `main(argv)`；`vault/.scripts/lint.py` 内 `main(argv)`；`test_compile.py` 加 smoke

- [ ] **Step 1：写失败测试（CLI 可调用 + argv 路由 + 退出码）**

```python
import compile, lint

def test_cli_plan_routes_and_exit_code(tmp_path, monkeypatch):
    v = tmp_path / "vault"; _setup_minimal_vault(v)                 # helper
    monkeypatch.chdir(v)
    rc = compile.main(["--plan"])                                    # 默认 cwd=vault
    assert rc in (0, 2)                                              # 0=无事、2=batch 超限（C7）

def test_cli_sync_routes(tmp_path, monkeypatch):
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    monkeypatch.chdir(v)
    rc = compile.main(["--sync"])
    assert rc == 0
```

- [ ] **Step 2：跑测试，确认失败** → FAIL（`main` 未定义）。

- [ ] **Step 3：实现**：`main(argv)` 解析 `--plan` / `--commit <sid>` / `--sync` → 调 5b/5d 已测函数；`batch_limit_exceeded` 或 `journal_residue` → 退出码非零 + stdout 提示（C7/§4.3）；输出走 stdout + 写 log。`lint.main(argv)` 解析 `--fix`（配套延期，首交付 `--fix` 走"仅报告不修"）。

- [ ] **Step 4：跑测试通过** → PASS。

- [ ] **Step 5：手动 smoke**

```bash
cd vault && python .scripts/compile.py --plan && python .scripts/lint.py    # Claude Code 实际调用形态
```

- [ ] **Step 6：commit**

```bash
git -C vault add .scripts/compile.py .scripts/lint.py .scripts/test_compile.py && git -C vault commit -m "feat(5f): CLI main() 路由（C7，M6 端到端前提）"
```

**Gate T5f（G-CLI，pass/fail）：** pass = smoke 通过（`--plan`/`--sync`/`--commit`/lint 可被 Claude Code 调用）+ 路由测试 PASS；fail = 脚本不可调用 / 退出码语义错。
**主线回归：** 无直接 Gate（胶水层），但 **M6 端到端（T7）此前提**：无 `main()` 则 T7 Agent 跑不了命令。
**风险：** R3（cwd 语境；`--plan` 默认 cwd=vault，或显式 `[path]` 入参，C7）。

---

### Task 6：挂 Obsidian（§10 step6 · §5.5 · 附录 C8）【M6 人类侧】

**文件：**
- 无新建（Obsidian 配置 + Dataview 视图）；可能微调 `topics/<slug>.md` 枢纽页格式

**接口：**
- 消费：T5 产出的 wiki + INDEX；§5.5 topic 双写（静态列表 + Dataview 块）
- 产出：人类可读视图（Obsidian 图谱 / 反链 / Dataview topic 枢纽页）

- [ ] **Step 1：Obsidian 打开 `vault/` 当 vault 根**

确认嵌套 `.git` + 外层 gitignore 无副作用（§4.4）。

- [ ] **Step 2：装 Dataview 插件（C8）**

未装 → lint 提示（T5e）。topic 页静态列表对 Agent 仍可用，Dataview 仅增强人类视图。

- [ ] **Step 3：验 topic 枢纽页双写（若已存在 topic 卡）**

§5.5：topic 页含 ① 静态成员卡列表（Agent 可读）② Dataview 查询块（Obsidian 实时刷新）。**若首轮 ingest 未产生 topic 卡，本步降级为"双写格式约定已在 SCHEMA 落定、暂无 topic 卡可验"**；topic 静态列表的**自动重生成**（`regen_topics` / `--refresh-topics`）属配套延期，首交付不验生成机制，**不计入 M1–M7 首交付**。

- [ ] **Step 4：commit（若有 topics 格式微调）**

```bash
git -C vault add -A && git -C vault commit -m "chore(6): Obsidian + Dataview 挂载（§5.5 + C8）"   # 无改动可跳过
```

**Gate T6（pass/fail）：** pass = Obsidian 能打开 vault + Dataview 块（若装）渲染 + 静态列表与 Dataview 一致（若有 topic 卡）；fail = Dataview 未装且未提示 / 双写不一致（有 topic 卡时）。**需人工签字**（观测类）。
**主线回归：** M6（人类侧视图）补齐；Agent 侧路径在 T7 整体验。
**风险：** 无。
**配套（延期）：** topic 枢纽页全量铺开 + 静态列表自动重生成（§5.5）—— 分阶段，首交付只验双写格式约定成立。

---

### Task 7：主线回归 + 规模化门槛（§10 step7 · §2.2 · 附录 C6）

**文件：**
- 无新建（验收 + 门槛确认）

**接口：**
- 消费：T0–T6 全部产出
- 产出：M1–M7 全通过的验收记录；Tier 1 触发条件确认（暂不达）

- [ ] **Step 1：M1–M7 全量回归**

逐项跑 Gate 总表：M1（产卡 + hash==raw sha256 清单，人工签字）、M2/M3/M4/M7（`lint.py` + 缺陷样本测试）、M5（`--plan`/`--commit` 测试）、M6（INDEX 机械测试 + Agent 路径观测）。

- [ ] **Step 2：Agent 查询路径端到端验（M6 Agent 侧）**

**预先固定 3 个查询问题 + 期望命中的卡 slug 清单（黄金集）**；模拟 Agent（Claude Code / Codex / openclaw 任一）：只读 `INDEX.md` → 沿 `[[wikilink]]` → 定位目标卡正文。pass = 黄金集命中、路径可达、无需向量（§7）。

- [ ] **Step 3：Tier 1 门槛确认（C6）**

`INDEX.md` 行数 < 300 → Tier 1 **不触发**（§2.2）。记录当前规模；超 300 行 / 200–300 篇再评估。

- [ ] **Step 4：配套项状态清点（防越界）**

确认延期项未被偷偷实现：4 adapter 充实、topic 静态列表自动重生成、`--recover` / `--refresh-topics` / `--rename` / log 轮转 / `--commit` 重算校验（C1/C2/§5.4/§5.5）—— 均标"待触发"，未进首交付。非目标（video / 向量 Tier 1+ / GUI / `src/`）确认未越界。

- [ ] **Step 5：最终 commit + 验收标记**

```bash
git -C vault add -A && git -C vault commit -m "test(7): M1–M7 主线全量回归通过（v1.0 雏形交付）"
```

**Gate T7（= 全部主线收口，pass/fail）：** pass = M1–M7 全部 Gate 过 + Agent 端到端黄金集命中 + Tier 1 未触发 + 无越界；fail = 任一主线不过 → 回对应 Task 修。
**主线回归：** M1–M7 终验（本 Task 即回归本身）。
**风险：** 无。

---

## 配套项 / 非目标 延期清单（防越界，spec §2.2 / §2.3）

> **索引**：本清单收「已设计但延期的健壮性项」；**新功能规格 + Phase III 模块编排（M1–M5）**见 [`2026-07-13-phase-iii-backlog.md`](../superpowers/specs/2026-07-13-phase-iii-backlog.md) §模块编排总览。spec 已升 **v1.4**：§5.5 topic 三区 / §5.2 type 单复数映射 / §10 step4→step5 阶段过渡 bootstrap 显式化（与本计划 T5e「L4 manifest bootstrap」一致）。
>
> **2026-07-13 复盘决议**：① **LLM 响应缓存剔除**（Path A 下 compile.py 不调 LLM，缓存场景被 `--plan` sha256+adapter skip 完全覆盖，无价值）；② **4 adapter 充实转 Phase IV · adapter 专项**（单独 Phase 好好设计）；③ 其余延期项按 Phase III 模块 M1–M5 编排（依赖 + 顺序 + 整合见 backlog §模块编排总览）。

**范围内但非主线（首交付不做，待触发）：**
- ~~4 个 adapter（web/paper/code/chat）契约充实~~ → **转 Phase IV · adapter 专项**（2026-07-13：单独 Phase 设计，移出 Phase III）
- topic 静态列表自动重生成（`regen_topics` / compile 期双写）→ 触发：首次有 topic 卡需 Agent 可读静态列表（§5.5）
- Obsidian + Dataview topic 枢纽页全量铺开 → 触发：双写格式约定验过后分阶段（§5.5）
- `compile.py --recover`（崩溃恢复，C2）→ 触发：出现 staging 残留 / journal 中断
- `compile.py --commit` 重算磁盘 content_hash 校验（C2）→ 触发：怀疑部分写入 / 中途被改（损坏卡【发现】已由 lint 兜底，此处为提交时拦截 + 自动恢复）
- `compile.py --rename <old> <new>`（slug 变更，§5.4）→ 触发：首次需要给卡改名
- `lint.py --refresh-topics`（tag 漂移刷新，§5.5）→ 触发：compile 间手动改 tag
- `log.md` >1000 行轮转（C1）→ 触发：log 首次超 1000 行
- ~~LLM 响应缓存读写自动化（C7）~~ → **剔除**（2026-07-13：Path A 下 compile.py 不调 LLM，缓存场景被 `--plan` sha256+adapter skip 完全覆盖，无价值）
- YAML frontmatter 风格统一（序列化配置 + 全量 reformat）→ 触发：首次需统一卡 frontmatter 格式（inline/block 混用引发 parse/lint 困惑，或手工改格式反复拉锯）；落点：`compile.py` 加 YAML 序列化配置（统一 block style 或 flow style，二选一）或独立工具脚本，一次性全量 reformat 作独立 "style normalization" commit——格式决策集中脚本（不靠手工）、一次性完成（不拉锯）、与内容变更 commit 历史分离

**非目标（做了 = 越界，须用户显式批准）：**
- video adapter 实现（仅 stub，§8.1）
- 向量 Tier 1+（§8.2，触发：INDEX >300 行 / 明知有卡翻不到）
- 桌面 GUI / Tauri（§2.2）
- `src/` 产品代码（Path A 下保持空，§4.3）
- 自动化 ingest 管线（§2.2，触发：手工吃 3–5 篇验证分类顺手后）
- 预设 domain 词表（§5.3，实施期 T4 定种子）

---

## 自审清单（落盘后填 · 含对抗审查修订）

- [x] **占位扫描**：无 TBD / TODO（桩文件允许的 `TODO(T4-充实)` 已显式标注、非隐藏占位）/ 空 code 块。T5 测试段为"带测试基础设施约定的示意"（fixture/helper 见 T5 约定块），非可逐字粘贴成品，也非空壳。
- [x] **主线 Gate 齐**：M1–M7 各一个 pass/fail Gate（Gate 总表 + 各 Task Gate），且每 Task 标注主线回归；观测类 Gate 标"需人工签字" + 可观察证据要求。
- [x] **附录 C 映射全**：C1–C8 各有"定义落点 + 机械执行/验证落点"（附录 C 映射表），延期项（log 轮转 / `--commit` 重算 / LLM 缓存）显式标注。
- [x] **依赖顺序**：T0→T1→T2→T3→【T4 验证门】→T5→T6→T7；T5 内 5a→5b→5c→5d→5e（regen_index 在 5c 创建、供 5d 调用，无先用后定义）；T4 不过不进 T5 已显式标注。
- [x] **两类交付物**：Markdown 协议（T1/T2）靠 T4 真实 ingest 验；Python 脚本（T5）走 TDD pytest（dev 依赖）。
- [x] **风险标注**：R1 手写 YAML / R2 AGENTS <200 行 / R3 Windows-Bash-cwd / R4 测试源代表性，各带触发判据 + 落点。
- [x] **不重开决策 / 不越界 / 不过度规划**：全文引用 §X，未引入新设计；配套 / 非目标单列；`src/` `tests/` 明示不建。
- [x] **类型一致性**：`parse_card` / `compute_raw_hash` / `compute_adapter_version` / `load_manifest` / `build_link_index` / `sync_manifest` / `plan_compile(vault_root,…)` / `regen_index` / `commit_session` / `run_lint` / `main` 签名在 T5 各子 Task 与“共享接口”块一致；`PlanResult`（含 `batch_limit_exceeded`/`journal_residue`）/ `CommitResult` / `Finding` 结构 + `Finding.rule` 枚举已定义并与 5b/5e 测试断言对齐。
- [x] **对抗审查修订**：4🔴（T5 测试可运行 + pytest 锁 dev 依赖、`git -C` cwd、5c↔5d 互换 + `commit_session` 入接口 + M6 首验三处对齐）+ 10🟡 + 8🔵 已应用。
- [x] **外部模型报告二次核对（同日）**：18 条逐条对照 spec，确认 5 簇必修（G1+L1+G5 manifest/索引簇、L4 T4→T5 过渡、G7 `main()`、G8 batch 落点、I3 regen 排序）+ 8 轻量（G2/G6/G4/I2/I1/I5/I6/G13）已应用；**驳回 8**（G3 `--commit` 校验：plan 已分“成功路径原子 vs 损坏检测延期”两语义 + 任务规范 §6 授权延期；G9 语义约定 Python 测不了；G10 spec 自身用 printf；G11 路径已约定；G12 已引 §4.3；L2 随 G1；L3 未登记卡 lint 报之符合 §6；I4 vault/ 已存在）。
- [x] **阶段视图（推进策略）：** 新增 Phase I（手工可用）/ Phase II（自动化）section，纯表述层、Task / Gate / 依赖链不变；T4 标为 Phase I 退出决策门；T6 遵 spec 留 Phase II（不偏离锁定决策）。

---

*计划结束。下一步：用户复审本文档 → 确认后等用户对实施时机发话（本次止于计划，不动 §10 step0 等任何实施动作）。*

---

## Phase II 验收记录（2026-07-13 · T7 终验 PASS）

**Phase II 退出门全部满足**（启动第一步判据）：

- **T5a–T5f 各 Gate 全过**：39/39 pytest 全绿 + 接口签名锁定一致 + TDD RED→GREEN 证据。compile.py（parse_card + plan/sync/regen/commit/main）+ lint.py（run_lint 11 rule + main）全实现，runtime 零依赖。
- **F3 端到端**：lint.py 对 T4 的 8 卡 + 真实 manifest（经 L4 `--sync` 注册）跑通，仅 1 finding = `confidence_collapse`（6/7 stable=86% high，SCHEMA §7.4 预期项非卡缺陷），manifest↔lint 闭环 0 missing/dangling（T4 手工绕过处补验成立）。
- **L4 过渡生效**：`--sync` 后 8 卡入 manifest（count==8，全 origin=manual/type 一致）。
- **final whole-branch review（opus）Critical 已修**：`commit_session` 的 `adapter_version` 改用 raw_type（从 raw 路径派生，与 plan_compile.rtype 一致）——修前用 card_type 致 M5 跳过在 --commit 路径失效；新增 commit→plan 往返测试（修前 fail 修后 pass）。
- **T6**：Obsidian 打开 vault + Dataview 装载（用户人工签字）；无 topic 卡 → 双写验证降级（格式约定已落 SCHEMA §5.5/§6.4）。
- **T7 终验**：M1–M7 全量回归 PASS（M1 source 卡 hash==raw sha256 机械核；M2/M3/M4 lint 0；M5 plan+commit+manifest+往返测试；M6 regen 机械+Agent 黄金集；M7 11 rule F3）+ Agent 黄金集 3 查询命中、路径可达、无需向量 + Tier 1 未触发（INDEX 43 行 <300）+ 配套项无越界（compile.py 11 处 + lint.py 9 处"配套延期"友好提示，未偷实现；非目标 video/向量/src/ 未越界）。

**交付物**：vault 分支 `phase-ii`（11 commits，`4592362`..`21d64de`）。配套延期项（--recover/--rename/--refresh-topics/--commit 重算校验/log 轮转/LLM 缓存/adapter 充实/topic 自动重生）均标"待触发"未实现，留 final review defer 清单待后续触发。
