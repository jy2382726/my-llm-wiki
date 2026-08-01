# BL-37 设计：知识编译深度建模与网络整合（分层建模 + 主动融入）

> 版本 v1 · 2026-08-01 · 基础 commit `ba6d506`
> 真相源：[`protocol/AGENTS.md`](../../../.claude/skills/llm-wiki/protocol/AGENTS.md) §1②/§2/§2.6 + [`protocol/SCHEMA.md`](../../../.claude/skills/llm-wiki/protocol/SCHEMA.md) §6/§10.2 + [`engine/lint.py`](../../../.claude/skills/llm-wiki/engine/lint.py)（orphan 链接图）
> 前置：BL-36②（派生卡 `sources` 锚定约束 + `raw_unanchored` lint，已合并 `ba6d506`，BL-37 复用其约束）+ BL-32（source 建卡决策树 + `## 原文` 注入）+ BL-35（raw 同步机制 `raw_hashes_stale`）
> 范围：补齐协议工作流的「知识编译」维度——当前 §1②「1 主卡+关联卡」+ §2 关联启发式只支撑**文献入库**（1 raw → 1 source 卡 + 被动反链），不支撑 CLAUDE.md 宣称的**知识编译**（分层建模 concept/topic + 主动融入既有知识网络）。本设计在 §1② 扩展两个 agent 判断动作（分层建模 A + 网络融入 B），补 topic 触发判据，加 1 条 warning 级 lint 兜底（C）。engine 基本不动。

---

## 0. 背景与动机

CLAUDE.md 把 my-llm-wiki 定位为「用 LLM 当编译器，把原始文档一次性编译成结构化、双向链接的 Markdown 知识卡片」。但实测暴露：协议工作流只兑现了前半句（结构化卡），后半句（双向链接的知识网络）靠 Phase III 手工多 raw 堆，**不在单 raw 入库工作流里**。

vault-test 真实案例对照（详见 §1.3）：

| 案例 | 入库结果 | 问题 |
|---|---|---|
| **RAG 主题**（多 raw） | concept×2 + topic + source×4 + entity + comparison + decision + howto + query 完整网络 | ✅ 但这是 Phase III 手工多轮堆出来的，非入库工作流产物 |
| **agent-skill 课件**（单 raw · 47.6MB） | **1 张孤立 source 卡** | ❌ 三代范式/Function Calling/MCP/Harness 等核心概念全压在摘要里，未提炼 concept；tags 库内唯一 → §2 启发式 0 候选 → 静默孤立 |

**根因一句话**：「编译时 RAG」的「编译」在协议里只落到 raw→卡（文献层），没落到主题建模（知识层）——工作流缺一个主动的「主题结构化」步骤。

BL-36② 已为 BL-37 铺路：建立了「派生卡派生自 raw 必记 `sources`」的锚定约束 + `raw_unanchored` lint。BL-37 在此干净框架内引入大规模分层建模，不放大 orphan 噪音。

---

## 1. 现状分析

### 1.1 三维 gap

| 维度 | gap | 协议现状 |
|---|---|---|
| **A 建卡深度** | 分层建模缺位 | §1②「照模板写**一张**」+ type 判断「选一种」单选 → 1 raw ≈ 1 卡；无「按内容深度分层产出 source+concept+topic」约束 |
| **B 网络融入** | 语义整合缺位 | §2 关联启发式只「连**已有**卡」（共享 tag/alias/反链/标题术语），且仅追加 `## 相关` 反链 / 标 conflicts；①新主题 0 候选 → 静默孤立；②命中也只反链，无语义整合 |
| **C 工作流影响** | engine 基本不动 | plan `compile_batch_limit` 约束 **raw 数**（≤10，非卡数；1 raw 分层产多卡一次 commit 无额外限制）、topic regen（F4）已支持、concept 走正常 commit；唯一可能动：lint 加 1 条孤立 source 提示 |

### 1.2 当前 §1②/§2 的边界

- **主卡**：照 SCHEMA §6 type 模板写「一张」，type 判断单选。只有 `source` 卡有三判据决策树（独立性/摘要价值/唯一性，AGENTS §1②）；其它 type（concept/topic 等）**SCHEMA §6 只讲模板结构，不讲触发时机**。
- **关联卡**：§2 启发式选 5-15 张**已存在的卡**，仅两类更新（追加 `## 相关` 反链 / 标 conflicts）。
- **派生卡 sources 锚定**（BL-36② 新增）：派生卡派生自 raw 必记 `sources`——这是**事实性约束**（记不记），非**建模深度约束**（建几张）。BL-37 补的是后者。

### 1.3 案例对照（vault-test 实卡）

**agent-skill 课件**（`sources/agent-skill-harness-engineering.md`）：内容含三代 Agent 范式（Pipeline→React→Harness）+ 4 个关键技术节点（Function Calling/MCP/Agent Skill/Harness Engineering）+ 2 个项目（Skill Distiller/Evolver）。入库后仅 1 张 source 卡：
- tags（`domain/ai/agent`、`domain/ai/agent-skill`、`domain/ai/harness-engineering`）库内唯一 → §2 启发式 **0 候选** → 无关联卡；
- 这 3 个 tag **无 topic 卡物化**（库内仅 `domain-ai-rag` 一个 topic）；
- 卡内「与本知识库的关联」段是 agent **手工散文**（非结构化双链）——证明 agent 有整合意图，缺结构化机制。

**aorijing 食品评估**（`sources/aorijing-food-integration-assessment-2024.md`）：单一主题（两化融合评估）、数据型、无独立概念 → 单 source 卡**合理**，不应被逼分层。BL-37 须区分这两种情形。

---

## 2. 设计

### 2.0 核心决策（已与用户对齐）

| # | 决策 | 选项 |
|---|---|---|
| 1 | 范围 | **A+B 一起做**——分层建模与网络融入是同一「知识编译」动作的两阶段，不拆 |
| 2 | 约束强度 | **引导 + 软检查**——AGENTS 加判据/启发式（agent 自主判断）+ lint warning 兜底（提醒不阻断）。agent 判断密集 → 只能引导不能强制 |
| 3 | 提炼粒度 | **中粒度**——核心概念各立 concept 卡（~6-7 张/丰富 raw），细节留 source 摘要；不为每术语建卡 |
| 4 | 设计草案 | 整体认同，进 spec |

### 2.1 知识编译步骤定位（AGENTS §1② 扩展）

把 §1②「编卡」从「主卡 + 关联卡」两动作扩展为四动作：

```
② 编卡（扩展后）
  a. 写主卡（source/entity，照现有决策树）        ← 不变
  b. 分层建模：评估是否从本 raw 提炼 concept       ← 新增（A，§2.2）
  c. 网络融入：评估如何与既有卡语义整合            ← 新增（B，§2.3）
  d. 关联卡反链/conflicts（现 §2，保留）           ← 不变
```

b、c 是 agent 判断密集的语义工作 → **引导**（判据 + 启发式），协议给信号，agent 综合判断，**不强制数量/不阻断 commit**。

> a 主卡 type 单选照旧（source/entity，走现有决策树）；b/c 是在主卡基础上的**额外派生卡产出**（concept/topic），**非 type 替代**——不与 §1② 现有「raw → 1 个 card type」单选冲突。

### 2.2 分层建模（A）

#### 触发判据（写完 source 主卡后评估，三信号合取）

| 信号 | 含义 | agent-skill ✅ | aorijing ❌ |
|---|---|---|---|
| **多独立概念** | raw 内 ≥2 个可独立成立的概念/原理/方法（非同概念展开） | 三代范式 + Function Calling + MCP + Skill + Harness | 单一主题（两化评估） |
| **定义价值** | 候选概念是领域通用概念，离开本 raw 仍有独立意义、可被引用 | Function Calling/MCP 是 Agent 领域通用 | 报告特定指标无独立意义 |
| **预期复用** | 与库内主题相关，或属会持续增长的主题域 | Agent 是项目核心，会持续 ingest | 一次性评估报告 |

三信号**都满足** → 提炼为中粒度 concept（核心概念各立卡，细节留 source）。任一不满足 → 单 source 卡即可（如 aorijing）。

#### 产出约束

- concept 卡走正常 commit——plan 阶段 `compile_batch_limit`（默认 10）约束 **raw 数**（非卡数），1 raw 分层产出的多卡一次 commit 无额外限制（**engine 无需改**）。
- concept 卡派生自本 raw → frontmatter `sources` **必记**该 raw（**复用 BL-36②「派生卡 sources 锚定」约束**：`origin=<raw_path>`、`raw_hashes` 记源；漏记触发 `raw_unanchored`）。**concept 卡随源 raw 变更重编** = agent 重新读 raw 重新提炼概念（语义工作，走 AGENTS §1 正常流程），非 `compute_file_hash` 式机械重算。
- concept ↔ source **双向链**：source 的 `## 相关` 列 concept；concept 正文引 source 作证据出处。**hash 交互**（SCHEMA §14）：source 卡 `## 相关` 追加 concept 反链 = 非实质变更 → **不 bump `updated`**，但 `commit_session` 重算 `content_hash` 落 manifest（manifest 自洽、`manifest_hash_stale` 不报）；若同时改 source 正文/摘要（融入新证据）= 实质 → bump `updated`。
- 中粒度原则：每张 concept 对应一个**有独立定义价值**的核心概念；课件里的过场示例（如某个特定 SQL 审查 task）不立卡，留在 source 摘要。

### 2.3 网络融入（B）

现 §2 只「连已有卡 + 追加反链」。补两类主动动作：

#### (a) 新主题检测

当 §2 关联启发式对本次主卡返回 **0 候选**（库内无共享 tag/alias/反链/标题术语的卡）→ 这是**新主题信号**，触发 agent 评估：
- 是否提炼 concept（接 §2.2 三信号判据）；
- 是否建 topic 物化（接 §2.4）。

> agent-skill 入库时正是 0 候选 → 应触发 §2.2 分层 + §2.4 建 topic，而非静默孤立。

#### (b) 语义整合（命中相关卡时，不止追加反链）

| 动作 | 说明 | 现状 |
|---|---|---|
| **更新既有 concept** | 新证据补充/修正既有 concept 定义（如新 raw 带来 RAG 新细节 → 更新 `retrieval-augmented-generation`）；**frontmatter `sources` 须追加新 raw 路径**（多源演化，`_derive_sources_fields` 多源派生 raw_hashes），否则新 raw 失锚（lint `raw_unanchored` 兜底） | §2 无（现仅反链） |
| **标 conflicts** | 新证据与既有卡主张冲突 → 写 `conflicts` | §2 已有（强调**主动评估**，非被动） |
| **并入 topic** | 新卡属于既有 topic 的 tag → 成员列表靠 F4 机械重生自动纳入 | F4 已支持（agent 只需确认 tag 正确） |

### 2.4 topic 触发（SCHEMA §6.4 触发判据补充）

**判据**：一个**新主题域**（库内无对应 topic 卡的 tag）+ 该 tag 已有 ≥1 张 source/concept 卡 → 评估建 topic 物化。

- agent-skill：`domain/ai/agent` 新主题域 + 有 source + concept → 建 `domain-ai-agent` topic（三区结构，AGENTS §2.6）。
- 既有 topic 新增成员：F4 机械重生（`--commit` 后自动 / `--refresh-topics`），**不重建**。
- topic 是纯派生卡（`origin=manual`、`raw_hashes={}`），复用现有机制（SCHEMA §8.2）。

### 2.5 lint 兜底（C）—— 孤立 source 提示

新增可选 lint rule（**warning 级，不阻断**）：

**`isolated_source`**：source 卡同时满足 → warning，提示 agent 评估分层建模/网络融入：
1. **全卡 `[[slug]]` 出链数 == 0**（经 `_strip_fenced_blocks` 去围栏后全卡正文扫描，与 orphan 入链口径对称；不限于 `## 相关` 段——source 正文引 concept 同样算主动关联）；
2. 入链数 == 0（无其它活跃卡引用本卡 slug）；
3. 未声明 `standalone: true` 豁免。

```python
def _check_isolated_source(c, inbound, findings):
    """isolated_source：source 卡既无出链又无入链 → warning（BL-37）。
    提示 agent 评估分层建模（§2.2）/ 网络融入（§2.3）。与 orphan lint 不同——
    orphan（SCHEMA §10.2）豁免 source（靠被反链衡量）；本 rule 专查 source 连接度。
    standalone: true 声明独立主题（如 aorijing 评估报告）豁免。
    签名同构 _check_orphan(c, inbound, findings)——c["fm"]/c["body"]/c["slug"]，
    inbound 由 run_lint 统一算好（_count_inbound）。"""
    if not c["fm"] or c["fm"].get("type") != "source":
        return
    if c["fm"].get("standalone") == "true":                # 豁免（字符串，parse_card 不解析 bool）
        return
    outlinks = list(_extract_links(_strip_fenced_blocks(c["body"])))  # 全卡出链（去围栏）
    if not outlinks and inbound.get(c["slug"], 0) == 0:    # 无出链且无入链
        findings.append({"rule": "isolated_source", "slug": c["slug"],
                         "severity": "warning",
                         "msg": "source 卡孤立（无出链/入链）：评估分层建模或网络融入，或标 standalone: true 声明独立主题"})
```

- **链接口径**：入链复用 lint 现有 `_count_inbound`（内部用 `build_link_index`，只扫 `wiki/` 活跃卡、不计归档/INDEX 纯文本/Dataview 块，SCHEMA §10.2）；出链用 `_extract_links` + `_strip_fenced_blocks`（去围栏防代码块 `[[ ]]` 误计）。两者对称。
- **与 orphan 区分**：orphan lint 豁免 source（§10.2）；`isolated_source` 专查 source（concept/entity 的孤立仍归 orphan）。两者 rule 名/维度不同，不重复。
- **豁免字段 `standalone`**：新增可选 frontmatter 字段（取值 `true`/`false`，缺省=不豁免）。声明独立主题（aorijing 类）豁免 `isolated_source`。lint 判定 `fm.get("standalone") == "true"`（**字符串比较**——`parse_card._parse_scalar` 不解析 bool，与 `status`/`confidence` 同为字符串字段，故无需改 `_scalar_str`/`_parse_scalar`，round-trip 稳定）。**三处同步**：SCHEMA §5 字段总览 + **§5.1 canonical 字段顺序表**（建议列在 `status` 前，作 source 专属可选字段）+ §6.3 source 模板注释；engine 侧 compile.py `_FM_FIELD_ORDER`（§5.1 序列化器镜像）同步加 standalone，否则 `rename_card` 等 reformat 会把 standalone 挪到末尾（不破坏 parse，但与模板位置不一致 + git diff 噪音）。

### 2.6 engine 不动的论证

| 能力 | 现状 | BL-37 是否需改 |
|---|---|---|
| commit 多卡 batch（≤10） | AGENTS §1④ 已支持 | 否——分层产出的多卡一次 commit |
| topic regen（F4 前两区机械重生） | AGENTS §2.6 已支持 | 否——新 topic 自动重生 |
| concept/entity 卡 commit | 走正常 commit | 否 |
| 派生卡 sources 锚定 | BL-36② 已建 | 否——复用 |
| lint 孤立检测 | 无 | **是**——加 `isolated_source` rule（rule 20→**21**）+ `standalone` 字段 |

→ **engine 只动 `lint.py`**（+1 rule）；`compile.py`/`ingest_front.py` 不动。

---

## 3. 改动面汇总（触 pv）

| 子项 | 改动文件 | 触 pv | 两 vault 回填 |
|---|---|---|---|
| §2.1/§2.2/§2.3 AGENTS §1② 扩展（分层+融入动作）+ §2 新主题检测/语义整合 | `protocol/AGENTS.md` | **是** | **是** |
| §2.4/§2.5 SCHEMA §6 concept/topic 触发判据 + §5 字段总览 + **§5.1 canonical 字段顺序** + §6.3 模板注释（`standalone`） | `protocol/SCHEMA.md` | **是** | **是** |
| §2.5 lint `isolated_source` rule + `standalone` 读取 | `engine/lint.py` + `tests/test_lint.py` | 否 | 否（lint 报告，不改卡） |
| `standalone` 序列化镜像 | `engine/compile.py` `_FM_FIELD_ORDER` + `tests/test_compile.py` | 否 | 否（engine 实现，不触 pv） |

→ AGENTS + SCHEMA 文本改触 pv（`compute_protocol_version()` 变）→ 两 vault 全卡 `protocol_stale` → 跑 `compile.py --migrate-protocol-version <vault> --force` 刷 `protocol_version` 到当前指纹。lint rule 是 engine 实现，不触 pv。

---

## 4. 测试策略

### 4.1 lint `isolated_source`（test_lint.py）

- `test_isolated_source_warns_on_zero_links`：source 卡无出链无入链 → warning。
- `test_isolated_source_silent_when_has_outlinks`：source 卡有 `## 相关` 出链 → 不报。
- `test_isolated_source_silent_when_has_inlinks`：source 卡被其它卡引用 → 不报。
- `test_isolated_source_standalone_exempt`：source 卡 `standalone: true` + 无链 → 不报（豁免）。
- `test_isolated_source_only_source_type`：concept/entity 卡孤立 → 不触发本 rule（归 orphan，不重复）。
- 现有 lint fixture 加 source 卡 + `standalone` 字段，确保不误报。

### 4.2 全局

- pytest 220 → 预期 ~225-226（+5-6 lint 测）。
- 两 vault 实测：
  - vault-test：`isolated_source` 应报 `agent-skill-harness-engineering`（孤立 source，提示分层）；`aorijing-food-integration-assessment-2024` 若孤立需标 `standalone: true` 豁免（或接受 warning 作提示）。
  - force migrate 刷两 vault pv（protocol_stale 清零）。

### 4.3 引导有效性验证（非自动化）

- 协议引导的真正验收是**agent 按新协议重跑 agent-skill 课件入库**，产出中粒度多卡（source + concept×N + topic）并挂 `domain-ai-agent`——这是 spec 落地后的手工验收，非 pytest 范畴（记入验收清单）。

---

## 5. 验收清单

- [ ] AGENTS §1② 扩展四动作（主卡/分层建模/网络融入/关联卡）+ §2 补新主题检测/语义整合。
- [ ] SCHEMA §6 补 concept/topic 触发判据 + §5 字段总览 + **§5.1 canonical 顺序**加 `standalone` + §6.3 source 模板注释；compile.py `_FM_FIELD_ORDER` 同步。
- [ ] lint `isolated_source` rule（rule 20→21，warning）+ `standalone` 读取。
- [ ] pytest 全绿（~225+），无回归。
- [ ] 两 vault：force migrate 刷 pv（protocol_stale 清零）+ lint 报告符合预期（agent-skill 命中 isolated_source）。
- [ ] lint rule 数 20→21 文档同步（lint.py docstring / SCHEMA §8.5 / AGENTS §3.5 加 isolated_source 互补说明，类似现有 raw 三 rule 提法）。
- [ ] backlog BL-37 状态改 ✅ + CLAUDE.md 现状同步 + 维护日志。
- [ ] （手工验收）agent 按新协议重跑 agent-skill 课件入库 → 产出 source + concept×N + topic-domain-ai-agent，挂网络非孤立。

---

## 6. 风险与权衡

| 风险 | 评估 | 缓解 |
|---|---|---|
| 引导式判据方差大（不同 agent/次建卡数不一） | 引导本质接受方差（核心决策 2） | 判据用「三信号合取」降模糊；lint 兜底防漏建；中粒度原则给锚（非每术语建卡） |
| 过度建模（简单 raw 被拆卡） | 三信号合取 + aorijing 反例约束 | 「任一不满足 → 单 source 卡」明文；`isolated_source` 是提示非强制 |
| `isolated_source` 误报合理孤立 | aorijing 类独立主题 | `standalone: true` 豁免字段；warning 非阻断 |
| concept 卡 sources 锚定漏记 | BL-36② 已有 `raw_unanchored` 兜底 | 复用 BL-36② 约束，不新增机制 |
| `standalone` 字段被滥用（agent 偷懒标豁免逃避建模） | 字段是声明性，靠 agent 自律 | warning 提示 + 人甄别；`standalone` 卡若实际有相关卡仍可被人工 review 质疑 |
| 协议文本改动面大（AGENTS+SCHEMA 多节） | 设计决策性大改，预期内 | 分 task 落地（AGENTS / SCHEMA / lint 各一 task）+ writing-plans 细化 |

---

## 7. 非目标

- **不强制建模深度**——协议只引导（判据+启发式），不规定「丰富 raw 必须建 ≥N concept」、不阻断 commit（核心决策 2）。
- **不动 engine 核心**（compile/ingest_front）——BL-37 是协议引导层；engine 只 +1 lint rule。
- **不做语义整合的自动化**——更新既有 concept/标 conflicts/并入 topic 是 agent 语义判断，协议给动作清单，不自动化。
- **不做 Obsidian 插件 / cron 自动建模**（BL-9 / BL-35 P3 范畴，长期）。
- **不改 orphan lint**（§10.2）——`isolated_source` 是新增维度，与 orphan 互补不替代。

---

*本 spec 是 BL-37 实施的契约；实施计划由 writing-plans 据此产出。每处改动可追溯至 §2 设计点。*
