# Skill / vault 解耦重构设计文档

> **把 KB 管理能力从 vault 抽成一套 Skill，vault 退化为纯内容——架构变更设计**
> 版本：v1.0 ｜ 日期：2026-07-18 ｜ 状态：**设计待实施**
>
> **与 spec v1.6 的关系**：本文档是 [`2026-07-12-llm-wiki-design.md`](2026-07-12-llm-wiki-design.md) v1.6 的**架构变更补丁**，聚焦「Skill / vault 解耦」。v1.6 锁定的**领域设计**（编译时 RAG 范式、三轴分类、8 种 type、卡片 SCHEMA、sha256 增量、lint 两层、归档/恢复/改名/崩溃恢复……）**全部不变**；本文只改**代码与协议的落点**（从 vault 内搬到 Skill 内）。凡本文与 v1.6 冲突处以本文为准，受影响章节见 §8。
>
> **触发来源**：v1.6 附录 C7 明写「多 vault 假设：Path A 假设单 vault；多 vault 时 `AGENTS.md` / 脚本需手工同步或未来抽到 `src/`」。引入 `vault-test`（E2E 测试库）后撞上该触发条件——切换 vault 操作时需同步脚本位置，摩擦明显。本文即对 C7 的正式回应。

---

## 0. TL;DR

- **做什么**：把当前散落在 `vault/.scripts/`（编译器胶水）+ `vault/AGENTS.md`（协议）+ `vault/wiki/SCHEMA.md`（卡片契约）的**管理能力与系统级协议**整体抽出，封装进**一个 Skill**（产品 repo 内 `skills/llm-wiki/`）；vault 退化为**纯内容**（`raw/` + `wiki/` 卡 + manifest + config）。
- **为什么**：脚本与协议是**系统级、跨 vault 共享**的，却物理住在每个 vault 里 → 多 vault 时重复 / 手工同步 / 切换时记路径。抽成 Skill 后：建第 N 个 vault 零脚本重复、零协议同步、agent 切换 vault 单一入口。
- **怎么用**：agent（任意 skill-compliant）加载 Skill → 5 个运维动词（`bootstrap` / `ingest` / `lint` / `curate` / `query`）× 目标 vault 路径，掩盖 CLI flag / journal / staging 机制。
- **关键取舍**：① 单 Skill，不拆（5 动词共享 engine + protocol + 同领域，拆则资产重复 + 触发歧义）；② 引擎作为 Skill 内 bundled 脚本，**不做独立可分发包**（无 agent 场景与单 vault 分发场景均明确排除，见 §2.2）。

---

## 1. 问题与动机

### 1.1 现状耦合

当前 `vault/.scripts/` 物理住在 vault repo 内（`compile.py` / `lint.py` / `test_*.py` / `adapters/*.md` / `config.example`），`AGENTS.md` 与 `wiki/SCHEMA.md` 也在 vault 内。脚本虽已支持 `vault_path` 位置参数（E2E 即以 `python vault/.scripts/compile.py --plan vault-test` 跨库跑），但：

- **脚本物理位置绑在真 vault**——操作别的 vault（如 `vault-test`）需用「真 vault 的脚本」反向指向目标，路径拼装反直觉；
- **系统级协议（AGENTS.md / SCHEMA.md）被复制进每个 vault**——多 vault 时协议演进需逐库手工同步（C7 预见的痛）；
- **「代码低频、知识高频」的双仓初衷**被部分抵消：脚本（代码）混在 vault（高频内容）repo 里。

### 1.2 目标体验

agent 切换操作任意 vault 时，**只通过 Skill 的动词入口 + vault 路径**，不再记忆脚本在哪、不再拼 `vault/.scripts/...` 路径。新建 vault 为一键脚手架。

---

## 2. 目标与范围

### 2.1 范围内

- 把 engine（`compile.py` / `lint.py`）+ 系统级协议（`AGENTS.md` / `SCHEMA.md` / `adapters/*.md`）+ bootstrap 模板，整体迁入产品 repo 内**一个 Skill**。
- vault 退化为纯内容：`raw/` + `wiki/`（卡 + `INDEX.md` + `log.md`）+ `.compile-manifest.json` + `config`，**无任何业务 `.md` / `.py`**。
- Skill 以 5 动词为入口，内部用渐进式披露（progressive disclosure）保持入口精简。
- 既有领域逻辑（hash 契约、lint 16 rule、归档/恢复/改名/崩溃恢复等）**原样搬迁、不改行为**。
- 130 个 pytest 迁入产品 repo `tests/`，回归通过。

### 2.2 明确非目标（已排除，附排除理由）

| 项 | 排除理由 |
|----|----------|
| 引擎做成独立可分发 Python 包（`python -m llm_wiki` / console-script / PyPI） | 用户明确：**无 agent 场景不会用本方案**。引擎只需被 agent 经 Skill 调用，不必脱离 agent 独立运行。包化是 Path B 产品化的事，届时再把 `skills/llm-wiki/engine/` 毕业到 `src/`。 |
| vault 可独立分发 / 裸 clone 自编译 | 用户明确：**只做本地整体运维闭环，不考虑单 vault 分发**。故 vault 不必自带引擎，可接受「vault 自描述、但不自编译」。 |
| 跨 NO-agent 可移植（CI / cron / 人手敲跑引擎） | 同上，无 agent 场景排除。pytest 是 dev 期质量基建，不属「运行期无 agent」，保留。 |
| Skill 拆分（compile / lint / curate / query 各成 skill） | 见 §9.2：5 动词强耦合共享资产，拆则重复 + 触发歧义。渐进式披露已提供等价的上下文经济性。 |
| 修改领域设计（分类轴、type、SCHEMA 字段、hash 契约、lint 规则语义） | 不属本次范围；v1.6 领域设计不变。 |

### 2.3 越界守则

继承 v1.6 §2.3：本次只搬「落点」，不顺手改领域逻辑、不扩字段、不加 type。每行改动可追溯到「Skill/vault 解耦」这一明确需求。

---

## 3. 解耦边界

| | **Skill**（产品 repo 内 · 能力 + 系统级协议） | **vault**（独立 git repo · 纯内容） |
|---|---|---|
| 物理位置 | `my-llm-wiki/skills/llm-wiki/` | `my-llm-wiki/vault/`（产品 repo 忽略）+ `vault-test/` |
| 内含 | `SKILL.md`（5 动词入口）<br>`engine/`（compile.py / lint.py）<br>`protocol/`（AGENTS.md / SCHEMA.md / adapters/*.md）<br>`templates/`（bootstrap 种子） | `raw/`（原始层）<br>`wiki/`（卡 + INDEX.md + log.md）<br>`.compile-manifest.json`（本库索引）<br>`config`（本库设置） |
| 性质 | 跨 vault 共享 · 唯一一套 · 产品 repo 版本化 | 每库一份 · 纯数据 + 本库状态 |
| 运行态（gitignored） | — | `.session/` `.staging/` `.cache/`（编译期瞬态，引擎写入，不提交） |

**解耦判据**（日后判「这东西该放哪」用）：

- **逻辑只有一个家（Skill），内容只有一个家（vault）。** 引擎代码永不进 vault，卡片内容永不进 Skill。
- **系统级（跨 vault 一套）→ Skill；实例级（每库不同）→ vault。** AGENTS.md / SCHEMA.md / adapters 是系统级 → Skill；manifest / config / 卡 / raw 是实例级 → vault。
- **vault 内零业务 `.md` / `.py`**：无 `AGENTS.md`、无 `SCHEMA.md`、无 `CLAUDE.md`。agent 进 vault 子目录时靠**已加载的 Skill** 拿上下文，不再靠 vault 内治理文件——这**顺带消除了 v1.6「两个 CLAUDE.md、两个语境」的复杂度**。

**编译期瞬态为何留在 vault**（不破坏「vault 纯内容」）：`.session/` journal、`.staging/` 暂存是「该 vault 在途编译事务」的状态，与该 vault 强绑定；co-locate 比在 Skill 侧按 vault 路径建缓存映射更直观。它们 gitignored，不进入提交，故提交层的 vault 仍是纯内容。

---

## 4. 产品 repo 布局

```
my-llm-wiki/                    # 产品 repo（开发本工具）
├── CLAUDE.md                   # 开发宪法（删除「vault 语境 / 两个 CLAUDE.md」段；改为指向 Skill）
├── docs/                       # spec / plan / learnings（含本文档）
├── skills/
│   └── llm-wiki/               # ★ Skill = 全部 KB 管理能力 + 系统级协议
│       ├── SKILL.md            #   精简入口：5 动词分发表 + 何时用 + 指针（常驻）
│       ├── refs/               #   各动词详细工作流（按需加载）
│       │   ├── bootstrap.md
│       │   ├── ingest.md       #   四段编译编排 → 指向 protocol/AGENTS.md
│       │   ├── lint.md
│       │   ├── curate.md       #   archive / restore / rename / recover / sync
│       │   └── query.md
│       ├── engine/             #   compile.py / lint.py（确定性，零 LLM）
│       ├── protocol/           #   AGENTS.md / SCHEMA.md / adapters/*.md（跨 vault 共享）
│       └── templates/          #   bootstrap 种子（空 manifest / config 模板 / 目录骨架）
├── tests/                      # 引擎测试（dev 期 pytest，130 个迁入）
├── src/                        # 仍空（Path B 预留；未来从 skills/llm-wiki/engine/ 毕业成正式包）
├── vault/                      # 独立 git repo（忽略）—— 真知识库实例
│   ├── raw/  wiki/  .compile-manifest.json  config
│   └── (.session/ .staging/ .cache/   gitignored 瞬态)
└── vault-test/                 # 独立 git repo（忽略）—— 测试 vault（同构纯内容）
```

> **Skill 发现机制**（实施细节，落 plan）：Claude Code 经 `.claude/skills/` 发现 skill；source-of-truth 为 `skills/llm-wiki/`，以软链或安装落入 agent 发现路径。跨 agent（皆遵守 Agent Skills 协议标准、仅 frontmatter metadata 分叉）同理。

### 引擎如何定位「协议」与「目标 vault」（解耦的具体机制）

搬迁后 engine 的两个路径解析职责分离：

- **协议路径**（`protocol/AGENTS.md` / `SCHEMA.md` / `adapters/*.md`）：engine 相对**自身位置**解析（`engine/../protocol/`）——协议随 Skill 走，与目标 vault 无关。
- **目标 vault 路径**：engine 从 verb 入口接收 `vault_path` 参数（既有 `vault_path` 位置参数机制不变），所有内容读写（raw / wiki / manifest / config / 瞬态）相对该 vault。

> **adapter_version 口径不变**：仍 = `adapters/<type>.md` 内容 sha256，只是文件位置从 `vault/.scripts/adapters/` 改为 `skill/protocol/adapters/`。adapter 逻辑升级 → 所有 vault 重编译（正确行为）。

---

## 5. Skill 内部结构（渐进式披露）

**核心纪律**：`SKILL.md` 是**唯一常驻入口**，须精简（目标 <120 行）；`refs/` 各动词工作流、`engine/`、`protocol/`、`templates/` 全部**按需加载**。故「Skill 目录文件多」≠「运行时臃肿」——常驻内存的只有 `SKILL.md` 的分发表。

`SKILL.md` 只承载：

1. **何时触发本 Skill**（操作 llm-wiki vault 时）；
2. **5 动词分发表**：每动词一行 = 何时用 / 调哪个 `engine/` 命令 / 看哪个 `refs/`；
3. **指针**：协议语义指向 `protocol/AGENTS.md`，卡片契约指向 `protocol/SCHEMA.md`（**指向，不复制**——否则 Skill 与 v1.6 协议会各写一份然后漂移）。

---

## 6. 5 动词 → engine / protocol 映射

| 动词 | 干什么 | 调 engine | 读 protocol |
|------|--------|-----------|-------------|
| **`bootstrap`** | 新建空 vault：建目录骨架 + 落 manifest/config + 初始化 gitignore | 脚手架（`templates/`） | `templates/`（种子） |
| **`ingest`** | 吃新/改源：四段（plan → agent 编卡 → journal → commit） | `compile.py --plan` / `--commit` / `--sync` | `AGENTS.md` 四段 + `SCHEMA.md` |
| **`lint`** | 结构层体检 + 提示语义层待办 + 可选刷 topic | `lint.py` / `--refresh-topics` | `AGENTS.md` §6 语义 lint |
| **`curate`** | 库运维族：archive / restore / rename / recover / sync | `compile.py --archive` / `--restore` / `--rename` / `--recover` / `--sync` | — |
| **`query`** | Tier 0 检索：读 INDEX 沿双链精读 | （只读，agent 读 wiki/INDEX.md） | `AGENTS.md` query 段 |

每个动词 = `refs/<verb>.md` 一段编排：确定性步骤委派 `engine/`，语义步骤（编卡 / 选卡 / confidence / 语义 lint）指向 `protocol/AGENTS.md` 对应章节由 agent 执行。**四段工作流的 LLM 部分仍由 agent 按 AGENTS.md 跑**，Skill 只编排顺序与交接。

---

## 7. 迁移 delta（现状 → 目标）

| 现位置 | 迁去 | 备注 |
|--------|------|------|
| `vault/.scripts/compile.py` | `skills/llm-wiki/engine/compile.py` | 改协议路径解析为相对自身（§4） |
| `vault/.scripts/lint.py` | `skills/llm-wiki/engine/lint.py` | 同上 |
| `vault/.scripts/test_compile.py` / `test_lint.py` | `tests/` | 改 import 路径；conftest 把 `skills/llm-wiki/engine/` 入 sys.path |
| `vault/.scripts/adapters/*.md` | `skills/llm-wiki/protocol/adapters/` | adapter_version 口径不变（§4） |
| `vault/.scripts/config.example` | `skills/llm-wiki/templates/config.example` | 作 bootstrap 种子模板 |
| `vault/AGENTS.md` | `skills/llm-wiki/protocol/AGENTS.md` | 内容不变，仅搬家 |
| `vault/wiki/SCHEMA.md` | `skills/llm-wiki/protocol/SCHEMA.md` | 离开 wiki/，归 protocol/ |
| `vault/CLAUDE.md` | **删除** | 治理归 Skill；vault 零业务 md |
| `vault/.scripts/.session` / `.staging` / `.cache` | `vault/.session` / `.staging` / `.cache`（vault 根，gitignored） | 瞬态留 vault 侧 |
| `vault-test/` | 重对齐为同构纯内容 | 删其 `.scripts/`，结构与 `vault/` 一致 |
| 所有文档中的 `python vault/.scripts/compile.py …` 调用 | 改为经 Skill 动词入口（或新 engine 路径） | E2E 手册、AGENTS.md、spec 全面改 |

---

## 8. 对 v1.6 的影响（受影响章节）

| v1.6 章节 | 原文要点 | 本次变更 |
|-----------|----------|----------|
| §3 决策 #9 技术栈 | 薄脚本落 `vault/.scripts/`，`src/` 空 | 引擎落 **Skill 内** `skills/llm-wiki/engine/`；`src/` 仍空 |
| §4.1 目录结构 | vault 含 `.scripts/`、`AGENTS.md`、`wiki/SCHEMA.md` | vault 删 `.scripts/` / `AGENTS.md` / `wiki/SCHEMA.md`；产品 repo 新增 `skills/` |
| §4.3 执行模型 | `python .scripts/compile.py …`（vault 内） | 经 Skill 动词入口；engine 协议路径改相对自身解析 |
| §4.4 双 repo | vault repo 含 `.scripts/` | vault repo 纯内容；脚本协议归产品 repo `skills/` |
| §9 协议可移植性 | `AGENTS.md` 在 vault，agent 进 vault 自动读 | `AGENTS.md` 在 **Skill/protocol/**；agent 经已加载 Skill 取协议。跨 agent 靠 Agent Skills 协议标准（业界已普遍遵守，仅 frontmatter metadata 分叉） |
| 附录 C7 多 vault 假设 | 「多 vault 时脚本抽到 `src/`」 | **本次正式实施**；落点定为 Skill（非 src/，src/ 留 Path B） |
| §2.2 非目标 `src/` 正式产品代码 | 保持空 | 仍成立（引擎在 `skills/`，`src/` 仍空） |

> v1.6 的**领域设计章节**（§1 理念、§5 分类、§6 SCHEMA 字段、§7 工作流语义、§8 升级接缝、附录 C1–C8 的机器判别约束）**全部不受影响**——本次只动落点与调用入口。

---

## 9. 关键决策记录

### 9.1 引擎落 Skill 内、不做独立包（B'）

- **选项 A**：引擎成产品 repo 正经 Python 包（`src/llm_wiki/`），Skill 引用它。
- **选项 B（B'，选定）**：引擎作为 **Skill 内 bundled 脚本**（`skills/llm-wiki/engine/`），不独立成包。
- **理由**：用户明确排除「无 agent 场景」与「单 vault 分发」，故引擎无需脱离 agent 独立运行 / 可分发。Skill 是业界标准、跨 agent 可迁移的统一 artifact，引擎作为其资产随 Skill 走，管理与迁移最统一。`src/` 继续空着，留给未来 Path B 把 engine 毕业成正式包。

### 9.2 单 Skill，不拆

- **考虑过的拆法**：`bootstrap` / `ingest` / `lint` / `curate` / `query` 各成独立 skill。
- **不拆的理由**：5 动词**共享同一 engine + 同一 protocol + 同一领域**（运维一个 llm-wiki vault），是「一个能力的五个面」，非五个独立能力。拆则：① engine/protocol 跨 skill 包无法干净共享（symlink 不可移植）→ 资产重复；② 5 动词触发条件相同 → 拆开造成「唤哪个」的选择歧义；③ 共享基础（8 type、manifest、sha256 增量）须在各 skill 入口重复。
- **渐进式披露已提供等价的上下文经济性**：ingest 时只加载 `refs/ingest.md` + 相关 protocol，不碰 `refs/curate.md`。拆分在「按需加载」面前零增益、纯增成本。
- **保持不臃肿的手段**：`SKILL.md` 仅放 5 动词分发表 + 指针（<120 行）；深度全甩 `refs/`。

### 9.3 何时该重新考虑拆分（触发条件）

出现**不共享 compile engine 的独立能力**时才拆——典型：

- **向量检索 Tier 1+**（`.search/` 那套，自己的索引引擎，不依赖 compile protocol）；
- **导出 / 发布**能力（独立产出层）。

这些有自己的引擎、不消费 compile 协议，天然独立。现无此类能力，不拆。

---

## 10. 实施路线（高层；细则由后续 writing-plans 出）

本文档只定**设计与决策**；分步实施计划（含每步验证）由后续 `superpowers:writing-plans` 产出，落 `docs/superpowers/plans/2026-07-18-skill-vault-decouple.md`。高层顺序：

0. **建 Skill 骨架**：`skills/llm-wiki/{SKILL.md,refs/,engine/,protocol/,templates/}` → verify: 目录就位、SKILL.md 分发表成文。
1. **搬 engine + 协议**：按 §7 delta 迁文件；改 engine 的协议路径解析（相对自身）→ verify: 单元测试迁 `tests/` 后 130 passed。
2. **写 SKILL.md + refs/**：5 动词入口与各工作流 → verify: 每动词 ref 指向正确的 engine 命令与 protocol 章节。
3. **vault / vault-test 重对齐**：删 vault 内业务 md/py，瞬态归 vault 根 gitignored → verify: 真 vault + vault-test 结构同构纯内容、lint 0 缺陷。
4. **改文档交叉引用**：CLAUDE.md（删 vault 语境段 / 指向 Skill）、AGENTS.md（调用入口）、spec v1.6（标注 §8 受影响章节）、E2E 手册（调用改动词入口）、LEARNINGS（记搬迁踩坑）→ verify: 全库 grep 无残留 `vault/.scripts/` 旧路径。
5. **端到端验收**：经 Skill 动词入口对 vault-test 跑一轮 ingest→lint→curate→query → verify: 与旧路径行为一致。

---

## 附录：开放问题 / 待 plan 决

- **Skill 发现 / 安装机制**：`skills/llm-wiki/` → `.claude/skills/` 软链 vs plugin 形式 vs 直接落 `.claude/skills/`。落 plan 时定（§4 已声明 source-of-truth）。
- **engine 跨平台调用**：Windows 下 agent 经 Skill 调 `python engine/compile.py` 的 cwd / 路径稳定性（参考既有 LEARNINGS L10「cwd = 产品 repo 根、不 cd」）。落 plan 验证。
- **config 模板与实例关系**：`templates/config.example` 经 `bootstrap` 复制为各 vault 的 `config`；后续协议若新增 config 键，旧 vault 如何感知（提示 vs 自动补默认）。非阻塞，落 plan 或后续 backlog。

---

*文档结束。下一步：用户复审本文档 → 确认后进入 writing-plans 出实施计划。*
