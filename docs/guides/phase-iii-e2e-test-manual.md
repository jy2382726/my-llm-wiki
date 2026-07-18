# Phase III 端到端测试手册（演示 + 教学）

> **状态**：测试用例规划（待审核 → 审核后双方共同执行）。
> **创建**：2026-07-14。
> **目的**：Phase III（M1–M4）由 agent 独立开发、用户未跟踪；本手册规划一套**端到端（E2E）演示**，在隔离测试 vault 上、用自建测试数据，逐条驱动真实命令、观察真实效果、留存证据，并**讲清这套「编译时 RAG」知识库的来龙去脉**。
> **与已有 126 个 pytest 的关系**：那 126 个是 unit 级（`tmp_path` 合成夹具，验证函数正确性）的**回归地基**；本手册在其之上补一层**端到端流程演示 + 教学维度**——回答「这套知识库到底怎么运转、每个功能点在真实流程里长什么样」。两者互补，不重复。

---

## 0. 怎么用这本手册

- **教学读者**：只读「§1 来龙去脉」+ 每幕开头的「这步在体系里干什么」即可理解全貌。
- **执行读者**（你 + 我共同跑）：按「§2 环境 → §5 生命周期演示」逐场景执行；每场景有 `前置 / 步骤 / 预期 / 证据 / 判定`，跑完填进 `REPORT.md`。
- **审核读者**：重点看「§4 覆盖矩阵」确认全部功能点（F1/F2/F4/F5/F9/F3/F6/F7）无遗漏 + §5 各场景设计合理。

**前置条件**：
- Python 3（stdlib 即可，runtime 零依赖）+ pytest（dev 依赖，已在 `tests/requirements-dev.txt`）。
- git（vault-test 用其自己的 git 仓库产出 diff 证据）。
- Obsidian + **Dataview 社区插件**（仅 §5 幕 2 的 2 张截图需要；无插件则跳过截图，结构证据仍成立）。

**铁律提醒**（来自 [LEARNINGS L10](../LEARNINGS.md)）：所有命令假设 cwd = 产品 repo 根（`/e/AIProject/my-llm-wiki`）；vault-test 操作一律 `git -C vault-test`，**不 `cd vault-test`**（避免 cwd 跨调用持久泄漏）。

---

## 1. 来龙去脉：这套知识库怎么运转（教学）

### 1.1 核心理念：编译时 RAG

传统 RAG 是**运行时**的——查询时才去向量库里检索片段喂给模型。这套系统反其道：把 LLM 当**编译器**，在**查询发生之前**一次性把原始文档（`raw/`）编译成结构化、双向链接的 Markdown 知识卡片（`wiki/`）；查询时**只读 wiki、不重新检索/推导**。

> 类比：源码（`raw/`）→ 编译器（LLM）→ 可执行产物（`wiki/`）。查询 = 运行产物，不是重新编译。

代价前置（ingest 时花 LLM），换来查询时零检索、零重算、可纯本地读。甜点规模：约 100–400 篇源以内，纯双链 + `INDEX.md` 足够，无需向量库。

### 1.2 数据流

```
raw/<type>/<id>.md  ──[① agent 按 adapter 契约清洗]──→  清洗后 markdown（带来源元数据 fm）
   │
   ② compile.py --plan   算 raw 的 sha256 + adapter_version，与 manifest 比对 → 待编译清单（未变则跳过）
   ③ agent 按 AGENTS.md 编卡：1 主卡（frontmatter + 正文 + 双链）+ 更新关联卡；每写一张 append session journal
   ④ compile.py --commit  读 journal 作变更集 → 原子落盘 staging→wiki + 更新 manifest/INDEX/log + 清空 journal
   ▼
wiki/<type>/<slug>.md  ──（查询：读 INDEX → 沿双链精读）──→  答案
```

**关键分工**（这套系统最重要的认知）：

| 阶段 | 谁干 | 性质 |
|---|---|---|
| ① 清洗来源（去网页导航/广告/页脚、抽正文、写来源元数据） | **agent（LLM）** | 语义工作，**非自动化工具** |
| ② 增量比对（sha256 + adapter_version） | `compile.py` | 自动化（Python） |
| ③ 编卡（重 frontmatter + 正文 + 选关联卡 + 双链） | **agent（LLM）** | 语义工作 |
| ④ 原子提交（落盘 + manifest/INDEX/log 同步） | `compile.py` | 自动化（Python） |
| lint 结构兜底（孤儿/断链/缺字段/…） | `lint.py` | 自动化（Python） |
| lint 语义层（术语归一/tag 合并/stale 复查） | **agent 周期跑** | 语义工作 |

> **重要澄清（用户最初疑问点）**：清洗来源（①）和编卡（③）是 **agent 干的**，不是无脑自动工具——这正是「编译时 RAG」的设计（LLM 就是编译器）。**全自动 adapter（给 URL 一键出 clean raw，无需 agent）是 Phase IV 的 BL-3，未实现**（见 §7）。你**不需要**人工把文档整理成卡的那种重 frontmatter；raw 只要轻量的来源元数据（URL/作者/日期），且连这个也是 agent 写。

### 1.3 三轴分类 + 双链 + 孤儿

- **type**（结构，单选互斥，物理子目录）：`concept/entity/source/topic/comparison/howto/decision/query` 共 8 种。
- **tags**（语境，多值嵌套命名空间，如 `domain/ai/rag`）：禁裸 tag。
- **aliases**（身份，列表）：让 `[[RAG]]`/`[[ctrag]]` 坍缩到同一张卡。
- **双链 `[[slug]]`**：每张卡 ≥2 出链；**孤儿卡（0 入链）= lint 缺陷**（topic/source 豁免）。INDEX 用纯文本不用 `[[]]`（否则每卡被计 1 入链、孤儿规则失效）。

### 1.4 两个真相源 + 薄脚本

- **`wiki/SCHEMA.md`** = 卡片契约真相源（字段/模板/枚举/规则）。
- **`vault/AGENTS.md`** = 编译器协议真相源（agent 无关，跨 Claude Code/Codex/openclaw）。
- **`.claude/skills/llm-wiki/engine/compile.py` + `lint.py`** = 薄胶水脚本（Python stdlib，runtime 零依赖），只做确定性机械工作，**不调 LLM**。
- 三层契约：spec（上位）→ SCHEMA（落盘）→ AGENTS（执行）。改规则**先 spec 后 SCHEMA/AGENTS**。

### 1.5 Phase III 做了什么

Phase I（手工可用）+ Phase II（compile.py/lint.py 自动化 + Obsidian）已完成。**Phase III 把系统从「能编译」推进到「内容展现好 + topic 自动化 + commit 严谨 + 库可运维」**，5 模块：

| 模块 | 功能 | 状态 |
|---|---|---|
| M1 内容展现 | F2 INDEX 加 `summary` 摘要列 + F1 topic 三区结构（静态列表/Dataview 表/嵌入导读） | ✅ |
| M2 topic 自动化 | F4 topic 前两区机械重生（compile `--commit` 后自动 + lint `--refresh-topics` 手动，两入口） | ✅ |
| M3 commit/格式层 | F5 提交重算校验(suspect) + `updated` bump(实质才 bump) + log 轮转 + F9 frontmatter 序列化器 | ✅ |
| M4 库管理命令 | F3 归档/恢复 + F6 改名 + F7 崩溃恢复 | ✅ |
| M5 lint 自动修 | F8 `--fix` | ❌ step 0 评估**剔除**（可修 rule 已有独立命令） |

本手册测 **M1–M4**（M5 已剔除，不测）。

---

## 2. 测试环境搭建（隔离 + 可复现）

### 2.1 架构

```
my-llm-wiki/                      # 产品 repo（cwd 根）
├── vault/                        # 真实 vault（master，只读，绝不跑破坏命令）
├── vault-test/                   # ← 测试 vault（gitignore，独立 git 仓库，纯数据）
│   ├── wiki/{concepts,sources,entities,comparisons,howtos,decisions,queries,topics}/
│   ├── raw/{web,paper}/
│   ├── archive/                  # （归档场景产生）
│   ├── {.session,.staging}/         # engine 瞬态写目标（根级，非 committed）；adapter 契约共用 protocol/adapters（不在 vault-test 内）
│   ├── .compile-manifest.json  wiki/INDEX.md  wiki/log.md
│   └── .git                      # 自己的 git 仓库 → git diff 作证据
└── docs/guides/phase-iii-test/
    ├── setup_seed.py             # 确定性重建 seed（自建测试数据，入仓可复现）
    ├── reset.sh                  # 每场景重置到 seed
    └── fixtures/messy-webpage.md # S1 的脏输入（模拟剪藏网页，含导航/广告/页脚 junk）
```

**核心设计**：测试 vault 是**纯数据**，**不含 `.py`**；命令用**真实**引擎脚本（master 上的 `.claude/skills/llm-wiki/engine/*.py`）+ 显式 `vault_path`（CLI 最后一个位置参数）跑：

```bash
python .claude/skills/llm-wiki/engine/compile.py --plan vault-test        # 测的就是真实引擎
python .claude/skills/llm-wiki/engine/lint.py vault-test
```

→ 零漂移（测真实 master 脚本）+ 零风险（绝不碰真实 vault）+ 可复现（setup_seed.py 确定性重建）。

### 2.2 一次性搭建步骤

```bash
# 1) .gitignore 加 /vault-test/（已在本次随手册提交）
# 2) 建 seed
python docs/guides/phase-iii-test/setup_seed.py
#    → 建 vault-test/（11 卡 + 3 raw + manifest + INDEX + log + adapters + config.example）
#    → git -C vault-test init && add -A && commit -m "seed"
# 3) 验证 seed 干净
python .claude/skills/llm-wiki/engine/lint.py vault-test     # 期望：0 缺陷（或仅可接受警告）
```

### 2.3 每场景重置

```bash
bash docs/guides/phase-iii-test/reset.sh     # = git -C vault-test reset --hard HEAD && clean -fd
```

> 部分场景的「注入」本身会改文件；注入步骤算在场景 setup 内，reset 回 seed 即可。F7 崩溃恢复场景的注入较复杂，各场景步骤里给出精确命令。

---

## 3. Seed vault 卡片目录（11 卡 · RAG 主题 · 8 type 全覆盖）

| type | slug | tags | summary（节选） | 在场景里的角色 |
|---|---|---|---|---|
| concept | `retrieval-augmented-generation` | `domain/ai/rag` | RAG 定义与标准管线 | topic 必选嵌入；rename 目标候选 |
| concept | `fine-tuning` | `domain/ai/llm` | 微调定义 | comparison 对比项；非 domain/ai/rag 成员 |
| concept | `reranking` | `domain/ai/rag` + 子 `domain/ai/rag/reranking` | 重排序定义 | topic 成员（带子 tag，演示 F4 子 tag 反查命中） |
| source | `lewis-rag-2020` | `domain/ai/rag` | RAG 奠基论文 | **单源** origin=raw/paper/lewis2020.md（归档场景删 raw） |
| source | `anthropic-contextual-retrieval` | `domain/ai/rag` | Contextual Retrieval | **多源** raw_hashes={web/contextual.md, web/finetune-note.md}（部分失联场景） |
| entity | `lewis-rag-2020-paper` | `domain/ai/rag` | Lewis 2020 论文 entity | primary-source→lewis-rag-2020；引用归档卡场景 |
| comparison | `rag-vs-finetuning` | `domain/ai/rag` | RAG vs 微调 | compares=[retrieval-augmented-generation, fine-tuning] |
| howto | `build-rag-pipeline` | `domain/ai/rag` | 搭 RAG 管线步骤 | rename 目标（old→new）；bump 场景改正文 |
| decision | `choose-rag-over-finetuning` | `domain/ai/rag` | 决策：用 RAG | decision-status: accepted |
| query | `is-rag-the-future` | `domain/ai/rag` | FAQ | question 字段 |
| topic | `domain-ai-rag` | `domain/ai/rag` | 枢纽页 | **三区齐全**；嵌入 retrieval-augmented-generation + lewis-rag-2020 |

raw/（**来源元数据 frontmatter**，照真实 `vault/raw/paper/lewis-rag-2020.md` 格式，非卡的重 fm）：
- `raw/paper/lewis2020.md`、`raw/web/contextual.md`、`raw/web/finetune-note.md`。

> 卡片**完整内容**（frontmatter + 正文 + 双链，保证 lint 干净：每张非 topic/source 卡 ≥1 入链、全有 summary、tag 嵌套、confidence 分布不触发 collapse）在 `setup_seed.py` 里，本表只列角色。双链设计：topic 静态列表给所有 domain/ai/rag 成员贡献入链；comparison 卡链到 fine-tuning（补 fine-tuning 入链）。

---

## 4. 覆盖矩阵（功能点 → 场景 → 证据）

| 功能点 | 场景 | 验证什么 | 证据形式 |
|---|---|---|---|
| 回归地基 | S0 | 126 unit 全绿 + seed lint 干净 | pytest 输出、lint 汇总 |
| ingest 生命周期 | S1 | raw 诞生→plan→compile→commit 全链；增量 skip；INDEX/log/manifest 同步 | git diff（多文件） |
| **F2 summary 列** | S2 | INDEX 每条含 summary | INDEX diff + Obsidian 截图② |
| **F1 topic 三区** | S2 | 静态列表 + Dataview TABLE + `![[嵌入]]` 三区齐全；lint `topic_structure` 过 | topic 卡 + Obsidian 截图① |
| F2/F1 缺陷检测 | S3 | summary 含双链→报；topic 缺区→报 | lint stdout |
| **F4 compile 期重生** | S4 | commit 新成员→topic zone①② 自动重生（派生 summary）；不 bump updated | git diff（topic 卡） |
| **F4 手动 refresh** | S5 | `--refresh-topics` 刷前两区；zone③ 不动；幂等（二次无 diff） | git diff |
| **F5 updated bump** | S6 | 正文/frontmatter 实质改→updated=today | git diff |
| **F5 不 bump** | S7 | 仅 `## 相关`追加 / 仅空白→不 bump | git diff（updated 不变） |
| **F5 suspect** | S8 | journal hash≠staging→suspect 不落盘 | git diff（wiki 无变化） |
| **F5 log 轮转** | S9 | log.md>1000 行→归档 log-YYYY-MM.md | git diff（log 文件） |
| **F9 序列化** | S10 | parse→serialize→parse==原；canonical 字段序/引号 | python 片段输出 |
| **F3 归档** | S11 | 删 raw→raw_lost→`--archive` dry-run→`--apply` 移卡+manifest 标+INDEX 排除 | git diff + lint |
| **F3 恢复** | S12 | `--restore` 移回+清 archived+INDEX 含 | git diff |
| **F3 部分失联** | S13 | 多源卡掉一源→只警告、不归档 | archive stdout（无候选）+ lint |
| **F3 引用归档** | S14 | 活跃卡引用归档卡→`references_archived`（非 broken_link） | lint stdout |
| **F6 改名** | S15 | manifest 迁移+全库 `[[old]]`/`[[old\|x]]`/`[[old#h]]` 替换+aliases+INDEX；rename 用序列化器（含 F9） | git diff（多卡） |
| **F6 碰撞** | S16 | rename→已存在 slug→rc=1 不覆盖 | 退出码 |
| **F7 recover 窗口A** | S17 | staging 残留+journal 非空+wiki 未变→MAINTAIN（删 staging+清 journal） | git diff |
| **F7 recover 窗口B** | S18 | 卡已落盘 manifest 仍旧→FORWARD 收敛 | git diff（manifest） |
| **F7 recover ROLLBACK** | S19 | created 未落盘→ROLLBACK 删 staging | git diff |
| **F7 recover 救数据** | S20 | 旧卡被删+staging 新在→RECOVER 落盘 | git diff |
| **F7 recover 幂等** | S21 | recover 两次→二次无变化 | git diff（空） |

**覆盖自检**：F1✓ F2✓ F4(两入口)✓ F5(suspect/bump/不 bump/轮转)✓ F9✓ F3(归档/恢复/部分失联/引用)✓ F6(改名/碰撞/三种双链)✓ F7(四窗口+救数据+幂等)✓ —— Phase III 全部功能点命中，无遗漏。

---

## 5. 生命周期演示（5 幕 · runbook）

> 每场景执行模板：`reset → [注入] → 跑命令 → git diff/stdout 拍证据 → 填 REPORT.md → reset`。
> 命令均从产品 repo 根执行；vault-test 操作用 `git -C vault-test`。

### 幕 0 · 地基

#### S0 · 回归地基 + seed 干净
- **前置**：seed 已建（§2.2）。
- **步骤**：
  ```bash
  python -m pytest tests/ -q          # 期望 126 passed
  python .claude/skills/llm-wiki/engine/lint.py vault-test     # 期望 0 缺陷
  ```
- **预期**：pytest `126 passed`；lint `汇总: 无 finding`（或仅设计内可接受项）。
- **教学**：unit 测试是回归地基（函数级正确）；E2E 在其上演示真实流程。两者都要绿。

### 幕 1 · 诞生（ingest 生命周期）

#### S1 · agent 驱动 ingest（你点名的「加 raw」）
- **前置**：reset；脏输入 `docs/guides/phase-iii-test/fixtures/messy-webpage.md`（模拟剪藏网页，含导航/广告/页脚 junk）。
- **步骤**（**① 清洗由我 agent 现场做**，演示编译时 RAG 的精髓）：
  1. 我读脏文档 → 去 junk、抽正文 → 写 `vault-test/raw/web/chunking-strategies.md`（**来源元数据 fm**：title/source_url/source_type/retrieved_on + 清洗后正文）。
  2. `python .claude/skills/llm-wiki/engine/compile.py --plan vault-test`
     → **预期**：`to_compile` 含 `raw/web/chunking-strategies.md`（新 raw，未登记）。
  3. 我按 SCHEMA 编卡：写 `vault-test/.staging/chunking-strategies.md`（**重 fm** + 正文 + 双链到 `[[anthropic-contextual-retrieval]]`），算其 `sha256`（`read_bytes`），append 一行到 `vault-test/.session/s1.jsonl`（`action: created, new_content_hash: <hash>, raw: raw/web/chunking-strategies.md, tokens/model`）。
  4. `python .claude/skills/llm-wiki/engine/compile.py --commit s1 vault-test`
     → **预期**：`committed: [chunking-strategies]`；staging 落盘到 `wiki/concepts/`（concept 卡，见 `_evidence.txt`；web adapter「默认 source」可被 agent 语义决定覆盖）。
  5. 再 `--plan` → **预期**：该 raw 进 `skipped`（增量成立，sha256+adapter_version 未变）。
- **证据**：`git -C vault-test diff --stat` + 关键文件 diff（新增 raw、新增 wiki/sources/chunking-strategies.md、INDEX 多一条、log.md 多一段、manifest 多一项）。
- **教学**：① 清洗 + ③ 编卡是 agent 干的（LLM 即编译器）；②④ 是自动的。重活一次性前置，之后查询只读 wiki。**全自动 adapter（无 agent）= BL-3 未做**（§7）。

### 幕 2 · 结构与可发现性

#### S2 · INDEX summary 列 + topic 三区（含 Obsidian 截图）
- **前置**：reset（seed 本就含这些）。
- **步骤**：
  1. 看 `vault-test/wiki/INDEX.md`：每条 `- slug — title (status) — summary`（**F2**）。
  2. 看 `vault-test/wiki/topics/domain-ai-rag.md`：三区齐全——①静态成员列表 ②Dataview TABLE ③`![[嵌入]]`（**F1**）。
  3. `python .claude/skills/llm-wiki/engine/lint.py vault-test` → topic 卡**不报** `topic_structure`。
  4. **Obsidian**：打开 `vault-test/`（需 Dataview 插件）→ **截图①** topic 页（Dataview 表渲染成表 + 嵌入导读渲染出正文）；**截图②** INDEX（summary 列可读）。
- **证据**：INDEX/topic 文件内容 + 2 张截图。
- **教学**：summary 是 Agent 检索入口的自包含摘要（F2）；topic 三区分别服务 Agent（静态列表·可读链接）/ 人类扫全貌（Dataview 表）/ 人类精读（嵌入）。`![[slug]]` 对 Agent 是字符串不展开，不计检索 token。

#### S3 · 缺陷注入：summary 双链 / topic 缺区
- **前置**：reset。
- **步骤**：
  1. 改某卡 summary 含 `[[x]]` → `lint` → **预期**报 `summary`。
  2. reset；改 topic 卡删掉 Dataview 块 → `lint` → **预期**报 `topic_structure`（缺 Dataview 围栏块）。
- **证据**：lint stdout（各 1 条 finding）。
- **教学**：lint 是结构兜底——summary 禁双链（进 INDEX 破坏孤儿规则）；topic 缺区报。缺陷注入证明规则真在守门。

### 幕 3 · 演进

#### S4 · F4 compile 期自动重生 topic（commit 新成员）
- **前置**：reset。我写一张新 domain/ai/rag 成员卡的 staging + journal（`action: created`）。
- **步骤**：`compile.py --commit <sid> vault-test`。
- **预期**：commit 后 topic `domain-ai-rag` 的 zone① 静态列表**自动含新成员**（定位句派生其 summary）、zone② Dataview 不变、zone③ 不动；topic 卡 `updated` **不 bump**（机械重组非语义编辑）。
- **证据**：`git -C vault-test diff wiki/topics/domain-ai-rag.md`（静态列表多一行 + manifest content_hash 同步）。
- **教学**：commit 内部跑 `_regen_topics_two_zones`——成员按 `tag-of` 反查全库（含子 tag），定位句派生成员 summary。这是 F4 的 compile 期入口。

#### S5 · F4 手动 refresh-topics + 幂等
- **前置**：reset；手改某成员卡的 summary（模拟 compile 间手改）。
- **步骤**：
  1. `python .claude/skills/llm-wiki/engine/lint.py --refresh-topics vault-test` → **预期**：topic zone① 定位句更新为新 summary；zone③ 不动。
  2. 再跑一次 → **预期**：`重生 0 张`，`git diff` 空（幂等）。
- **证据**：第一次 diff（topic 静态列表变）+ 第二次无 diff。
- **教学**：`--refresh-topics` 是 F4 的手动入口（compile 间手改 tag/summary 时刷前两区）；两入口复用同一 `_regen_topics_two_zones`（DRY）。

#### S6 · F5 updated bump（实质变更）
- **前置**：reset；我重写 `build-rag-pipeline` 的 staging（正文加一个新 `##` 节，实质改），journal `action: updated`，`new_content_hash` = staging 真实 hash。
- **步骤**：`compile.py --commit <sid> vault-test`。
- **预期**：卡 frontmatter `updated` = today；manifest `updated` = today。
- **证据**：`git diff wiki/howtos/build-rag-pipeline.md`（`updated: <today>`）。
- **教学**：`_has_substantive_change` 按 `##` 节分段比（排除 `## 相关`）+ frontmatter 逐字段比（排除 hash/updated）；实质变才 bump。

#### S7 · F5 不 bump（`## 相关` / 空白）
- **前置**：reset。两子例：
  - (a) staging 仅在 `## 相关` 追加一行链接（正文不变）。
  - (b) staging 仅空白/空行差异（`_normalize_text` 归一后相等）。
- **步骤**：各 `--commit`。
- **预期**：`updated` **不变**（仍为 seed 原值）。
- **证据**：`git diff`（updated 行不变；只 `## 相关`/空白变）。
- **教学**：`## 相关` 追加链接、lint 自动修、纯空白都不算实质（SCHEMA §14）——避免关联卡维护刷掉 updated。

#### S8 · F5 suspect（hash 不匹配）
- **前置**：reset；写 staging 卡 + journal `new_content_hash: "wronghash"`（≠ staging 真实 hash）。
- **步骤**：`compile.py --commit <sid> vault-test`。
- **预期**：`suspect: [该卡]`；**不落盘**（wiki 无新文件）、不进 manifest。
- **证据**：commit stdout（suspect）+ `git diff`（wiki/manifest 无变化）。
- **教学**：`--commit` 重算 staging 字节 hash，须 == journal 的 `new_content_hash`（附录 C2 v1.3）——防 journal 记错/卡被改。不一致跳过、报告、不提交损坏卡。

#### S9 · F5 log 轮转
- **前置**：reset；把 `vault-test/wiki/log.md` 预填到 >1000 行。
- **步骤**：commit 一张卡。
- **预期**：旧 log 内容进 `wiki/log-<YYYY-MM>.md`；`log.md` 重置为 `# log` + 新 session。
- **证据**：`git diff --stat`（新增 log-YYYY-MM.md + log.md 重写）。
- **教学**：log append-only，>1000 行轮转（SCHEMA §12）；Agent 查询走 INDEX 不读 log，token 可控。

#### S10 · F9 序列化器 round-trip + canonical
- **前置**：无（纯函数测）。
- **步骤**：
  ```bash
  python -c "import sys; sys.path.insert(0,'.claude/skills/llm-wiki/engine'); from compile import _serialize_frontmatter, _parse_card_text; \
    fm={'id':'x','type':'concept','title':'Lewis et al. 2020: RAG','aliases':['[[x]]'],'tags':['domain/ai/rag'],'hash':''}; \
    t='---\n'+_serialize_frontmatter(fm)+'\n---\nbody'; print(t); print('round-trip ok:', _parse_card_text(t)[0]==fm)"
  ```
- **预期**：打印 canonical 输出（含 `: ` 引号、`[[x]]` 引号、字段序）+ `round-trip ok: True`。
- **证据**：python 输出。
- **教学**：`_serialize_frontmatter` 与 `parse_card` 对称（round-trip == fm）；canonical 字段序/引号规则（SCHEMA §5.1）。rename（S15）内部用它重写改名卡。

### 幕 4 · 运维

#### S11 · F3 归档（删 raw → raw_lost → archive）
- **前置**：reset；`rm vault-test/raw/paper/lewis2020.md`（lewis-rag-2020 单源卡的 raw 失联）。
- **步骤**：
  1. `lint vault-test` → **预期**报 `raw_lost`（lewis-rag-2020，全源失联，可归档候选）。
  2. `compile.py --archive vault-test`（dry-run）→ **预期**列候选 `lewis-rag-2020`，不移文件。
  3. `compile.py --archive --apply vault-test` → **预期**移 `wiki/sources/lewis-rag-2020.md` → `archive/sources/`；manifest `archived: true`；INDEX 排除。
- **证据**：lint stdout + `git diff`（文件移动 + manifest + INDEX）。
- **教学**：lint 检测（raw_lost）/ compile 执行（archive）分工；归档=软删除（移目录 + 标 archived，不删文件/manifest 条目），可恢复。

#### S12 · F3 恢复
- **前置**：S11 的 apply 后状态。
- **步骤**：`compile.py --restore lewis-rag-2020 vault-test`。
- **预期**：移回 `wiki/sources/`；清 `archived`/`archived_at`；INDEX 重新包含。
- **证据**：`git diff`（S11 的逆操作）。
- **教学**：restore 是 archive 的逆；raw 仍缺则保留 raw_hashes（lint 重报 raw_lost 提醒，不静默降级 manual）。

#### S13 · F3 多源部分失联（只警告不归档）
- **前置**：reset；删 `anthropic-contextual-retrieval` 的**两个 raw 之一**（`rm vault-test/raw/web/finetune-note.md`）。
- **步骤**：`lint` → **预期**报 `raw_lost`（部分失联，警告）；`compile.py --archive --apply` → **预期**「无可归档卡」（部分失联不归档）。
- **证据**：lint stdout（部分失联）+ archive stdout（无候选）。
- **教学**：多源卡只有**所有源**失联才归档；部分失联只警告——避免误删仍有一源支撑的卡。

#### S14 · F3 引用归档卡（references_archived）
- **前置**：S11 apply 后（lewis-rag-2020 已归档）；entity 卡 `lewis-rag-2020-paper` 的 `primary-source`/双链指向它。
- **步骤**：`lint vault-test`。
- **预期**：对 `lewis-rag-2020-paper` 报 `references_archived`（**非** `broken_link`）。
- **证据**：lint stdout。
- **教学**：归档卡移出 wiki/ 后其 slug 不在 slugs 集；`broken_link` 先查 manifest，target 是 `archived=true` → 改报 `references_archived`（区分「引用了归档卡」vs「真断链」）。

#### S15 · F6 改名（manifest 迁移 + 三种双链替换 + aliases + 含 F9 序列化）
- **前置**：reset；先在某 referrer 卡注入三种双链形态：`[[build-rag-pipeline]]`、`[[build-rag-pipeline|搭管线]]`、`[[build-rag-pipeline#步骤]]`。
- **步骤**：`compile.py --rename build-rag-pipeline construct-rag-pipeline vault-test`。
- **预期**：
  - `wiki/howtos/construct-rag-pipeline.md` 新（frontmatter 经 `_serialize_frontmatter` canonical 化、`aliases` 含 `build-rag-pipeline`）；旧卡删。
  - referrer 三种双链全替换为 `construct-rag-pipeline`（保留 `|display`/`#heading`）。
  - manifest：del old、add new；INDEX 更新。
- **证据**：`git diff`（多卡：新卡、referrer、manifest、INDEX）。
- **教学**：改名须迁移 manifest + 全库替换双链（含 `[[old|display]]`/`[[old#heading]]`，M4 review Y1 补的）+ 旧 slug 入 aliases 兜底（旧双链仍可解析）。**rename 内部用 F9 序列化器**重写改名卡 → 顺带验证 F9。

#### S16 · F6 改名碰撞
- **前置**：reset。
- **步骤**：`compile.py --rename retrieval-augmented-generation lewis-rag-2020 vault-test`（new 已存在）。
- **预期**：报「已存在（slug 碰撞），不覆盖」；退出码 1；旧卡未删。
- **证据**：stdout + 退出码。
- **教学**：防 slug 碰撞覆盖（SCHEMA §4.1 全局唯一）。

#### S17 · F7 recover 窗口 A（MAINTAIN）
- **前置**：reset；注入崩溃态——`build-rag-pipeline` 卡在 wiki 未变（=manifest baseline）+ `.staging/build-rag-pipeline.md` 残留 + `.session/crash.jsonl` 非空（`action: updated, new_content_hash: <staging hash>`）。
- **步骤**：`compile.py --recover vault-test`。
- **预期**：`MAINTAIN`（wiki=baseline → manifest 保 baseline）；删 staging；清 journal。
- **证据**：`git diff`（staging 删、journal 清空、manifest 不变）。
- **教学**：recover 按磁盘真值 + journal 意图四态收敛。窗口 A = 卡未被触及（磁盘=baseline），回退 staging、保 baseline。

#### S18 · F7 recover 窗口 B（FORWARD）
- **前置**：reset；注入——`build-rag-pipeline` wiki 卡 = **新** hash（模拟 commit 已 os.replace 落盘但崩在写 manifest 前）+ manifest 仍记旧 baseline + journal `new_content_hash: <新 hash>`。
- **步骤**：`compile.py --recover vault-test`。
- **预期**：`FORWARD`（磁盘=new → manifest content_hash 收敛到 new）；清 journal。
- **证据**：`git diff`（manifest content_hash 改为新值）。
- **教学**：窗口 B = 卡已落盘新版（磁盘=new）；旧版被覆盖永久丢，故「收敛到磁盘一致态」而非「回滚」（spec C2 v1.6 精确化，F7 设计死穴）。

#### S19 · F7 recover ROLLBACK（created 未落盘）
- **前置**：reset；注入——`.staging/newcard.md` + `.session/crash.jsonl`（`action: created`）+ wiki 无 newcard + manifest 无 newcard。
- **步骤**：`compile.py --recover vault-test`。
- **预期**：`ROLLBACK`（created 不在磁盘 → 删 staging，不建 manifest 条目）；清 journal。
- **证据**：`git diff`（staging 删；wiki/manifest 无变化）。
- **教学**：created 卡未落盘 = 无旧版可丢 → 回退（删 staging）。幂等：staging 已删也不误报 SUSPECT（按 journal `action` 判，非 staging 存在性）。

#### S20 · F7 recover 救数据（RECOVER）
- **前置**：reset；注入——`build-rag-pipeline` wiki 卡**被外部删** + `.staging/build-rag-pipeline.md` 在（agent 重写的新版）+ journal `action: updated` + manifest 记 baseline。
- **步骤**：`compile.py --recover vault-test`。
- **预期**：`RECOVER`（staging 是唯一副本 → os.replace 落盘救数据 + manifest=new）。
- **证据**：`git diff`（wiki 卡从 staging 恢复 + manifest=new）。
- **教学**：updated 卡旧版被外部删 + staging 新版在 → 救数据（落盘 staging），与 commit_session 同构。防「新版只在 staging、丢了就没了」。

#### S21 · F7 recover 幂等
- **前置**：任意 recover 后（journal 已清）。
- **步骤**：再 `compile.py --recover vault-test`。
- **预期**：「无崩溃残留，无事可做」；`git diff` 空。
- **证据**：stdout + 空 diff。
- **教学**：recover 全基于磁盘真值裁决 → 幂等（重复跑无副作用）。这是它能安全反复跑的保证。

---

## 6. 证据与报告

### 6.1 REPORT.md（执行时填，模板）
每场景一节：
```
### S<n> · <标题>
- 判定：✅ PASS / ❌ FAIL / ⏭ SKIP
- 命令输出（摘）：<stdout 关键行>
- git diff（摘）：<关键 diff>
- 偏差/备注：<若 FAIL，现象 + 怀疑>
```
末尾「覆盖矩阵核对」：逐功能点 ✅。

### 6.2 Obsidian 截图清单（2 张）
- **截图①** topic `domain-ai-rag`：Dataview TABLE 渲染成表（成员行）+ 核心导读嵌入渲染出被嵌卡正文。看什么：表有行、嵌入显示正文（不是 `![[...]]` 字符串）。
- **截图②** INDEX：每条含 summary 列、可读。看什么：`- slug — title (status) — summary` 一行可读。
- 无 Dataview 插件 → 标 SKIP，结构证据（文件内容 + lint）仍成立。

---

## 7. 已知边界 / 未实现项（诚实声明）

| 项 | 状态 | 说明 |
|---|---|---|
| **全自动 adapter（URL→clean raw，无 agent）** | ❌ Phase IV **BL-3** | 清洗由 agent（LLM）做（by design，编译时 RAG）；`adapters/*.md` 是契约桩，确定性 HTML→md 清洗脚本未做（`web.md` TODO T4-充实）。本手册 S1 演示的是**已实现的 agent 驱动** ingest。 |
| M5 `lint --fix` 自动修 | ❌ step 0 **剔除** | 可机械修的 rule 已有独立命令（sync/refresh-topics/archive），`--fix` 增量价值小。 |
| `manifest_hash_stale` lint | ⬜ Phase IV BL-1 | 现 lint 只查 manifest 存在性、不查 hash 相等（CRLF 漂移潜伏债，LEARNINGS L11/L13）。 |
| 语义 lint 触发周期/阈值 | ⬜ Phase IV BL-5 | 术语归一/tag 合并/stale 复查由 agent 周期手动跑，周期「随用随定」。 |
| 规模实测（>9 卡） | ⬜ Phase IV BL-4 | 甜点区 100–400 卡性能未实测。 |

> 完整待办见 [`docs/backlog/future-work-and-tech-debt.md`](../backlog/future-work-and-tech-debt.md)（BL-1…BL-14）。

---

## 附录 A · 命令速查

```bash
# 路径约定：cwd = 产品 repo 根；vault-test 用 git -C
python docs/guides/phase-iii-test/setup_seed.py        # 建 seed
bash   docs/guides/phase-iii-test/reset.sh             # 重置到 seed
python -m pytest tests/ -q                    # unit 回归（126）
python .claude/skills/llm-wiki/engine/lint.py vault-test               # lint 测试 vault
python .claude/skills/llm-wiki/engine/lint.py --refresh-topics vault-test   # F4 手动刷 topic
python .claude/skills/llm-wiki/engine/compile.py --plan vault-test
python .claude/skills/llm-wiki/engine/compile.py --commit <sid> vault-test
python .claude/skills/llm-wiki/engine/compile.py --sync vault-test
python .claude/skills/llm-wiki/engine/compile.py --archive [--apply] vault-test   # F3
python .claude/skills/llm-wiki/engine/compile.py --restore <slug> vault-test      # F3
python .claude/skills/llm-wiki/engine/compile.py --rename <old> <new> vault-test  # F6
python .claude/skills/llm-wiki/engine/compile.py --recover vault-test             # F7
git -C vault-test diff [--stat]                          # 拍证据
git -C vault-test status
```

## 附录 B · session journal 一行格式（S1/S4/S6 用）
```json
{"card": "<slug>", "action": "created|updated", "baseline_content_hash": "<sha256>", "new_content_hash": "<sha256>", "raw": "raw/<type>/<id>.md", "tokens": <int>, "model": "<name>"}
```
hash 一律用 `read_bytes()`（落盘字节，CRLF 口径，LEARNINGS L11/L13）。staging 卡须**先于** journal 写、hash 须在 commit 前 capture（commit 后 staging 被移走）。

---

*本手册是 Phase III E2E 测试规划；审核通过后，双方按 §5 共同执行，证据入 REPORT.md。*
