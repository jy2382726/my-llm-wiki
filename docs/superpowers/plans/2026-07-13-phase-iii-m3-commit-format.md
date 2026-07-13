# Phase III · M3 commit/格式层（F5 commit 路径增强 + F9 YAML 风格统一）实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: 用 `superpowers:subagent-driven-development`（推荐，每 Task 派新 subagent + 两段评审）或 `superpowers:executing-plans`（批量 + checkpoint）按 Task 逐个实施。步骤用 `- [ ]` 勾选跟踪。**Task 1（step 0 决策）产出须先过我审，才排后续实现 Task。**

**来源 spec：** [`../specs/2026-07-13-phase-iii-backlog.md`](../specs/2026-07-13-phase-iii-backlog.md) §F5（commit 路径增强）+ §F9（YAML 风格统一）。F5/F9 为骨架（核心决策 + 改动范围 + 风险已定），详细规格本 plan 细化。

**Goal:** 把 `commit_session` 从「suspect 恒 [] / 不 bump updated / 不轮转 log」补齐为「附录 C2 v1.3 重算校验（suspect 真判）+ SCHEMA §14 实质变更才 bump updated + SCHEMA §12 log >1000 行轮转」（F5），并新写与 `parse_card` 对称的手写 `_serialize_frontmatter` 序列化器 + 一次性全量 reformat 所有 wiki 卡 frontmatter 风格（F9），全程守 runtime 零依赖。

**Architecture:** F5 三件套与 F9 序列化器都在 `compile.py:commit_session` 路径与同模块工具函数内闭环。**F5 先于 F9**——F5 把 `commit_session` 补全后，F9 的全量 reformat 复用 `commit_session` 原子提交（manifest/INDEX/log 一致），且 F9 reformat 只改 frontmatter 字节、解析后 fm/body 不变 → 被 F5 的 `_has_substantive_change` 判为非实质 → 不 bump `updated`（F5×F9 优雅正交，是本模块的关键不变式）。序列化器**手写**（守 runtime 零依赖，覆盖 SCHEMA §5/§6 frontmatter 子集：标量 / inline 列表 / 对象数组 conflicts / 空串空列表），**不加 pyyaml**。

**Tech Stack:** Python 3（runtime 零依赖，stdlib 优先：`hashlib`/`datetime`/`pathlib`/`re`/`json`/`os`）+ pytest（dev 依赖）。序列化器与 `parse_card` 对称（round-trip：`parse_card(serialize(fm)) == fm`）。

---

## 全局约束

下列为项目级硬约束，每个 Task 隐含包含（引用时只标 §X / 文件，不复述）：

- **语言中文**（根 `CLAUDE.md` 铁律）；代码 / 标识符 / 专有名词（RAG、slug、`commit_session`、`_serialize_frontmatter`、frontmatter 字段名 `conflicts`/`updated`/`hash` 等）保留英文。
- **spec 是唯一真相源（当前 v1.5）**：本模块**不升 spec 版本**——F5 的重算校验 / updated bump / log 轮转规则已在 spec 附录 C2 v1.3 / C7-b / C1-b 落定；F9 的序列化风格属 SCHEMA §5 卡片契约层（presentation 细节，非 spec 级设计决策）。故本计划只**精化 SCHEMA**（§5/§12/§14 现有规则的释义补充），不动 spec。
- **契约纪律（铁律）**：契约变更「**先 spec 后 SCHEMA/AGENTS 后代码**」。本模块无 spec 改动；SCHEMA 精化（T2）先于代码（T3+）。**AGENTS.md 本模块不改**（F5 的提交校验 / log 轮转 / bump 规则在 AGENTS §1④/§5/§2 已落定，F9 是 SCHEMA/compile 层；R2 <200 行自动维持）。
- **双仓 commit 规约**（cwd = 产品 repo 根 `my-llm-wiki/`，每条 bash 命令显式锚定 cwd，LEARNINGS L10）：
  - 产品 repo（本 plan）：`git add <path> && git commit -m "..."`
  - vault repo（`vault/wiki/SCHEMA.md` / `vault/.scripts/*` / vault 卡）：`git -C vault add <path> && git -C vault commit -m "..."`
- **改 wiki 卡走 `compile.py --commit`**（AGENTS §3）：F9 全量 reformat（T8）走 retro-fit 脚本写 staging + session journal + `python .scripts/compile.py --commit <sid>`，**不手改 `wiki/`**。
- **runtime 零依赖**（stdlib 优先）：F9 序列化器手写 `_serialize_frontmatter`，**不加 pyyaml**（破红线须用户批准；本 plan step 0 已评手写可行，不申请 pyyaml）。
- **AGENTS.md <200 行（R2）**：本模块不改 AGENTS.md（当前 ~154 行，M1 后），R2 自动维持。
- **TDD**：pytest 在 `vault/.scripts/`（`from compile import`，同目录直 import）；F5/F9 代码 Task 走 RED→GREEN→commit；fixture 用 pytest 内建 `tmp_path`。
- **越界守则**：每行改动可追溯到 spec F5/F9 明确需求；「顺手做个 X」默认否决。

---

## 文件结构（落点清单）

| 路径 | 创建/修改 Task | 仓 | 责任 |
|------|-----------|:---:|------|
| `vault/wiki/SCHEMA.md` | T2（改：§5/§12/§14 精化） | vault | 卡片契约真相源（F5/F9 规则释义补充） |
| `vault/.scripts/compile.py` | T3/T4/T5（F5 commit_session 三件套）/ T7（F9 序列化器） | vault | commit 路径增强 + 序列化器 |
| `vault/.scripts/test_compile.py` | T3/T4/T5/T7 | vault | F5/F9 TDD 测试（含修正既有 6 个假 hash 测试） |
| `vault/.scripts/_reformat_frontmatter.py` | T8（临时脚本，跑完即弃，不入 git） | vault | F9 一次性全量 reformat |
| `vault/wiki/*/9 张卡.md` | T8（frontmatter 风格归一，走 `--commit`） | vault | F9 全量 reformat 跟进 |
| `vault/wiki/INDEX.md` | T8 自动重生（`commit_session` regen） | vault | INDEX 含 summary 列（M1 已落地） |
| `vault/wiki/log.md` | T5/T8（log 轮转 + reformat session 记录） | vault | log 轮转门控 |
| `vault/AGENTS.md` | **不改** | — | F5/F9 规则已在 AGENTS §1④/§5/§2 落定 |

**lint rule 枚举演进**：M1 后 13 rule（含 `summary`/`topic_structure`）。**M3 不加 lint rule**（F5 改 `commit_session`，F9 改 frontmatter 字节 + 序列化器，均不引入新 lint 检查）。13 rule 不变。

**commit 字段语义演进**（`CommitResult`）：`suspect` 从恒 `[]`（compile.py:592/681）→ 真判（T3 重算校验）；`manifest[slug].updated` 从取 fm 原值（compile.py:659）→ 实质变更才 bump（T4）；`manifest[slug].content_hash` 从 journal `new_hash` → 经 bump 后的 `final_hash`（T4，bump 改写 staging 时 hash 漂移）。

---

## Task 序列（依赖序）

**F5 阶段（commit 路径增强）**：T1 → T2 → T3 → T4 → T5 → T6
**F9 阶段（YAML 风格统一）**：T7 → T8
**模块回归**：T9

依赖链内严格顺序：T1 决策过我审 → T2 SCHEMA 精化（契约先）→ T3 重算校验（修正既有测试）→ T4 bump（依赖 T3 的 final_hash 衔接）→ T5 log 轮转（独立）→ T6 F5 回归 → T7 序列化器（独立）→ T8 全量 reformat（复用 T3/T4 后的 commit_session）→ T9 模块回归。两阶段间 T6 回归过才进 T7。

---

### Task 1：step 0 决策记录 + 可行性评估

**Files:** 无代码改动（本 Task = 决策记录 + 过审 gate；决策文本即下方产出）。

**Interfaces:**
- Consumes: spec §F5 / §F9（骨架决策）+ 当前 `compile.py:parse_card`/`commit_session`/`_append_session_log` + `SCHEMA §5/§6/§12/§14` + `AGENTS §1④/§5`。
- Produces: 三项决策（序列化器路径 / diff 算法 / manifest 同步）—— 后续 T2–T8 的契约依据。

- [ ] **Step 1：F9 序列化器路径决策 —— 手写 `_serialize_frontmatter`（不加 pyyaml）**

  **决策**：手写。可行性已枚举 SCHEMA §5/§6 + 当前 9 卡 frontmatter 子集，手写覆盖全部类型，**不投降 pyyaml**。

  **须序列化的字段类型清单**（与 `parse_card` 的 `_parse_value`/`_parse_block_list`/`_parse_block_map_item`/`_parse_scalar` 对称）：

  | 类型 | 来源 | 序列化形态 | parse_card 对称点 |
  |------|------|-----------|------------------|
  | 标量 str/int/date | `id`/`type`/`title`/`status`/`created`/... | `key: value`（按需引号） | `_parse_value` → `_parse_scalar` 剥引号 |
  | 带引号标量（含 `: ` 或 `[[ ]]`） | `title: "Lewis et al. 2020: RAG"` / `aliases` 元素 `"[[x]]"` | `key: "value"`（双引号，内嵌 `"` 转义为 `""`） | `_parse_scalar` 剥首尾匹配引号 |
  | 空串 | `hash: ""` | `key: ""` | `_parse_value("")` → `""` |
  | 标量列表（inline） | `aliases: [a, b]` / `tags: [...]` / `compares: [...]` / `sources: [...]` | `key: [a, b, c]`（逗号空格分隔；空列表 `[]`） | `_parse_value` 检测 `[`...`]` → `_split_inline_list` |
  | 对象数组（block） | `conflicts:` 下 `- card: x\n  claim: y` | block 缩进：`key:` 换行 + `  - k: v` + `    k2: v2` | `_parse_block_list` + `_parse_block_map_item` |

  **引号策略**（`_needs_scalar_quote(s)`，仅以下情形引，最小化）：
  1. `s == ""`（空串，否则 `key:` 后空值被当 block list 前缀）。
  2. `s != s.strip()`（首尾含空白）。
  3. `": "` in `s`（colon-SPACE，YAML key 标志，否则被误解析为嵌套 key）。
  4. `s.startswith(("[", "{", "-", 双引号, 单引号))`（flow/block 指示符；**`[[wikilink]]` 落此条**（以 `[` 开头会被 `_parse_value` 误判 inline list），须引）。

  > 标点微调（逗号 vs 句号等）**不**触发引号——它们不是 YAML 结构字符，不影响 parse。引号策略只防「YAML 结构误解析」。

  **conflicts 对象数组 block 序列化方案**（手写难点，已定）：
  ```
  conflicts:
    - card: <slug>
      claim: "<claim 文本>"
      source: raw/<type>/<id>.md
      note: "<note 文本>"
  ```
  缩进：`- ` 占 2 列（`  - `），续 key 对齐到 `- ` 之后 2 列（`    `，共 4 列）。与 `parse_card:_parse_block_map_item` 的 `map_indent = list_indent + 2` 对称。

  **canonical 字段顺序**（`_FM_FIELD_ORDER`，源自 SCHEMA §5/§6 模板顺序，reformat 归一用）：
  `id, type, title, summary, aliases, tags, sources, entity-type, tag-of, compares, decision-status, question, status, confidence, created, updated, hash, conflicts`。未知字段按原序追加在末尾（保未知字段，reformat 不丢字段）。

  **round-trip 不变式**（T7 测试覆盖）：对 parse_card 产出的任意 fm dict，`_parse_card_text("---\n" + _serialize_frontmatter(fm) + "\n---\n" + body)[0] == fm`（值级相等，dict 比较顺序无关）。

- [ ] **Step 2：F5 实质变更 diff 算法决策 —— 分节 hash + frontmatter 逐字段比**

  **决策**：`_has_substantive_change(old_text, new_text) -> bool`，按 SCHEMA §14 判定（正文/frontmatter 实质变更才 bump；`## 相关`追加 / lint 自动修不 bump）。

  **函数签名**：
  ```python
  def _has_substantive_change(old_text: str, new_text: str) -> bool: ...
  def _bump_updated_inplace(staging_path: Path) -> None: ...  # 改写 updated=today
  ```

  **分节策略**：
  1. **frontmatter 逐字段比**（排除 `hash`/`updated` 本身）：`_parse_card_text` 解析两边 fm；键集不同 → 实质；任一键值（经 `_normalize_text` 规范）不同 → 实质。
  2. **正文按 `## ` 顶级节分段比**：`_split_body_sections(body)` 切成 `{section_title: section_text}`；**`## 相关` 节排除**（永不触发 bump）；其他节键集不同或规范化文本不同 → 实质。首 `# title` 行 + 引言段归哨兵键 `<intro>`，参与比（标题/引言改 = 实质）。
  3. **`_normalize_text(s)`**：去每行尾空白 + 去空行 + 去首尾空白。**纯空白/空行差异经此归一后相等 → 不计实质**；标点/字符差异保留 → 计实质。

  **单字符级阈值（spec F5 候选算法留待 plan 定）—— 决策**：
  - **纯空白/换行/空行差异 → 不 bump**（`_normalize_text` 归一消除）。
  - **标点/字符级差异（逗号 vs 句号、增删一个字）→ bump**（可能改变语义，保守计实质）。
  - 理由：标点微调可能改变含义（定义里逗号变句号 = 断句改了），机械判定「标点不算」风险高于收益；只放纯空白。此判据可判、确定、可复审。

  **bump 执行**：`_has_substantive_change` 真 → `_bump_updated_inplace(staging_path)` 改写 staging frontmatter `updated: <today>`；重算 `final_hash = sha256(staging)`。bump 在 T3 重算校验**之后**执行（重算校验验 journal vs 原始 staging；bump 是 commit_session 自身变更，产 `final_hash` 记 manifest）。

- [ ] **Step 3：manifest 同步决策 —— F9 全量 reformat 走 `commit_session` 一次性提交**

  **决策**：走 `commit_session`（复用原子流程），**不独立造批量重算工具**。

  **理由**：
  - `commit_session` 已原子（staging→wiki + manifest + INDEX + log + journal 清空，manifest 最后写），F9 reformat 复用它天然拿到 manifest/INDEX/log 一致。
  - 独立工具须重写一遍原子逻辑（违反 DRY），且易漏 INDEX regen / log append / journal 清空。
  - F9 reformat 走 commit 路径还**顺带验证 F5**：reformat 的 staging 卡经 T3 重算校验（staging hash == journal）+ T4 bump 判定（只改 frontmatter 字节，解析后 fm/body 不变 → 非实质 → 不 bump `updated`）。

  **reformat 脚本流程**（T8 临时脚本，跑完即弃）：
  ```
  for each wiki 卡:
    fm, body = parse_card(卡)
    new_text = "---\n" + _serialize_frontmatter(fm) + "\n---\n" + body
    write staging/<slug>.md = new_text
    journal append {card, action:"updated", new_content_hash: sha256(new_text), raw:null}
  compile.py --commit m3-f9-reformat
  ```

  **F5×F9 正交不变式**（T8 验证）：reformat 后所有卡 `updated` **不**变（非实质），`content_hash` 变（字节变），manifest 两字段分别同步。

- [ ] **Step 4：过审 gate（无代码 commit）**

  本 Task 无代码改动，产出 = 上述三项决策文本（已在本 plan 内）。**验证闭环**：决策过我审 = 🔴🟡 清零（🔵 minor 可在审阅时补）。审过后进 T2。

  **停下等我审**：附本 Task 三项决策摘要（序列化器手写 + diff 分节算法 + reformat 走 commit_session），等我确认后才排 T2。

**验证门 T1：** 三项决策均给出确定方案（无 TBD）+ 我审过。无 commit。
**风险：** 无（纯决策）。

---

### Task 2：SCHEMA.md 精化（§5/§12/§14 释义补充 · 契约先于代码）

**Files:**
- Modify: `vault/wiki/SCHEMA.md`（§5 加 canonical 序列化规范 / §12 加轮转 append 释义 / §14 加 bump 规范化释义）

**Interfaces:**
- Consumes: T1 决策（序列化 canonical 风格 / diff 规范化 / 轮转 append）。
- Produces: SCHEMA 精化条款 —— T3/T4/T5/T7/T8 代码的契约依据。

> **范围说明**：本 Task 是**现有规则的释义补充**（§12 轮转 append 行为、§14 bump 规范化阈值、§5 序列化 canonical 风格），**不引入新决策**（决策源头在 spec 附录 C1-b/C7-b/§6）。AGENTS.md 不改（规则已在 §1④/§5/§2 落定）。

- [ ] **Step 1：§5 frontmatter 契约加 canonical 序列化规范**

  在 `vault/wiki/SCHEMA.md` §5「字段总览」表格**之后**（§6 之前）插一小段：

  ````markdown
  ### 5.1 frontmatter 序列化规范（F9 · compile.py 序列化器统一）

  `compile.py` 提供 `_serialize_frontmatter(fm)` 序列化器（与 `parse_card` 对称，round-trip），全库 frontmatter 风格以此为准（F9 一次性 reformat 全量归一）：

  - **标量**：`key: value`；按需双引号（空串 / 首尾空白 / 含 `: ` / 以 `[`/`{`/`-`/`"`/`'` 开头 → 引，内嵌 `"` 转义为 `""`）。
  - **标量列表**：inline `[a, b, c]`（空列表 `[]`）。
  - **对象数组（`conflicts`）**：block 缩进 `- key: value`（`  - ` 2 列 + `    ` 4 列续 key）。
  - **字段顺序**：`id, type, title, summary, aliases, tags, sources, entity-type, tag-of, compares, decision-status, question, status, confidence, created, updated, hash, conflicts`；未知字段原序追加末尾。

  > 风格归一由 `compile.py` 序列化器机械执行（不走 LLM）；手工编卡允许任意合法 YAML，reformat 时统一。
  ````

- [ ] **Step 2：§12 log.md 格式加轮转 append 释义**

  找到 §12「轮转（v1.3）」那句：
  ```
  **轮转（v1.3）**：`log.md` 超 **1000 行**自动归档为 `log-YYYY-MM.md`（由 `compile.py` 负责）。Agent 查询走 `INDEX.md` 不读 log，token 成本可控。
  ```
  改为（补 append 释义）：
  ```
  **轮转（v1.3）**：`log.md` 超 **1000 行**自动归档为 `log-YYYY-MM.md`（由 `compile.py` 在 `--commit` 追加 session 前检查）。归档文件**已存在则 append**（同月多次轮转不覆盖），否则新建；归档后 `log.md` 重置为 header（`# log`），再追加新 session。Agent 查询走 `INDEX.md` 不读 log，token 成本可控。
  ```

- [ ] **Step 3：§14 updated bump 规则加规范化释义**

  找到 §14 全文：
  ```
  ## 14. updated bump 规则

  **bump 条件**（附录 C7）：**正文 / frontmatter 实质变更**才 bump `updated`。

  **不 bump**：

  - 纯 `## 相关` 追加链接行；
  - lint 自动修（格式化 / 字段补全不改变语义）。
  ```
  改为（补规范化阈值 + 实现指针）：
  ```
  ## 14. updated bump 规则

  **bump 条件**（附录 C7）：**正文 / frontmatter 实质变更**才 bump `updated`。`compile.py --commit` 对 `action: updated` 的卡比对旧 wiki 卡与 staging 卡（`_has_substantive_change`），实质变更 → 改写 staging `updated: <today>` 后落盘。

  **不 bump**：

  - 纯 `## 相关` 追加链接行（`## 相关` 节变化不计实质）；
  - lint 自动修（格式化 / 字段补全不改变语义）；
  - **纯空白 / 空行差异**（比对前 `_normalize_text` 归一：去每行尾空白 + 去空行；归一后相等 = 非实质）。

  > 标点 / 字符级差异（逗号 vs 句号、增删一字）**计实质**（可能改语义，保守 bump）。frontmatter 比对排除 `hash`/`updated` 本身（否则循环触发）。
  ```

- [ ] **Step 4：验证（grep 命中 + 无残留旧文）**

  ```bash
  cd /e/AIProject/my-llm-wiki
  grep -n "5.1 frontmatter 序列化规范" vault/wiki/SCHEMA.md          # 预期命中
  grep -n "归档文件.*已存在则 append" vault/wiki/SCHEMA.md            # 预期 §12 命中
  grep -n "_normalize_text" vault/wiki/SCHEMA.md                      # 预期 §14 命中
  grep -n "## 14" vault/wiki/SCHEMA.md | head                         # 预期 §14 标题在
  ```

- [ ] **Step 5：验证闭环（按手册 §1.9）**

  1. 自验：Step 4 grep 三处命中。
  2. `/code-review`（effort=low，纯文档）：扫 diff 查 verbatim 准确（§12/§14 既有短语保留 + 新增释义自洽）。预期 🔴🟡 = 0（纯文档精化，低风险）。
  3. 🔴🟡 清零 → commit；🔵 minor 入 `docs/prompts/phase-iii-minor-backlog.md`。

- [ ] **Step 6：commit（vault 仓）**

  ```bash
  git -C vault add wiki/SCHEMA.md && git -C vault commit -m "docs(schema): §5 序列化规范 + §12 轮转 append + §14 bump 规范化释义（F5/F9）"
  ```

**验证门 T2：** grep 三处命中；§14 含 `_normalize_text` 释义；§12 含 append 释义；§5.1 含 canonical 字段顺序。
**风险：** 无（纯文档释义补充，不引入新决策）。

---
### Task 3：F5 重算校验（TDD · suspect 真判）

**Files:**
- Modify: `vault/.scripts/compile.py`（`commit_session` 把「staging 缺失 → skipped」改为「缺失/重算不一致 → suspect」）
- Test: `vault/.scripts/test_compile.py`（加 3 个重算校验测试 + **修正既有 6 个用假 hash 的测试**）

**Interfaces:**
- Consumes: spec 附录 C2 v1.3（逐条重算磁盘卡 content_hash == journal `new_content_hash` 且文件存在；不一致 → suspect、跳过提交、不提交损坏卡）+ AGENTS §1④。
- Produces: `commit_session` 的 `suspect` 从恒 `[]` → 真判；后续 T4 的 bump 逻辑在此之后衔接（重算通过 → 才考虑 bump）。

> **现状（M1 后 compile.py:611-621）**：`new_hash = entry.get("new_content_hash")`；skipped:conflict/new_hash=None → skipped；staging 缺失 → **skipped**（应 suspect）；**无重算比对**（suspect 恒 []）。
> **既有测试影响**：6 个 commit 测试用假 hash（`"deadbeef"`/`"old"`/`"new"`/`"h"`/`"abc"`，其中 `"h"` 用于 2 个测试），T3 后重算校验会让它们落 suspect → 测试挂。本 Task Step 4 修正它们用真实 sha256。

- [ ] **Step 1：写失败测试（RED，3 个新测试）**

  先在 `vault/.scripts/test_compile.py` **顶部 import 区之后、第一个测试之前**加 helper（供 T3/T4/T5 全部新测试复用）：

  ```python
  import datetime as _dt
  import hashlib as _hl


  def _staging_hash(root, slug):
      """算 .scripts/.staging/<slug>.md 的真实 sha256（重算校验测试用）。"""
      return _hl.sha256((root / ".scripts" / ".staging" / f"{slug}.md").read_bytes()).hexdigest()
  ```

  在 `vault/.scripts/test_compile.py` 末尾（T5d 区段之后）加 F5 区段：

  ```python
  # ============================================================================
  # Phase III · M3 · F5 — commit_session 重算校验（附录 C2 v1.3 · suspect 真判）
  # ============================================================================

  def test_commit_suspect_on_hash_mismatch(tmp_path):
      """F5：staging 重算 hash != journal new_content_hash → suspect（跳过提交、不落盘）。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      _write_journal(v, sid="s1", card="foo", new_content_hash="wronghash")
      _write_staging_card(v, "foo")
      result = commit_session("s1", str(v))
      assert "foo" in result["suspect"]
      assert "foo" not in result["committed"]
      assert not (v / "wiki" / "concepts" / "foo.md").exists()   # suspect 不落盘
      m = load_manifest(vault_root=str(v))
      assert "foo" not in m                                       # suspect 不进 manifest


  def test_commit_suspect_on_staging_missing(tmp_path):
      """F5：journal 有条目但 staging 文件缺失 → suspect（附录 C2 v1.3：文件须存在）。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      _write_journal(v, sid="s2", card="foo", new_content_hash="deadbeef")
      # 不写 staging
      result = commit_session("s2", str(v))
      assert "foo" in result["suspect"]
      assert result["committed"] == []


  def test_commit_recompute_match_passes(tmp_path):
      """F5：staging 重算 hash == journal new_content_hash → 正常 committed（不误判 suspect）。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      _write_staging_card(v, "foo")
      _write_journal(v, sid="s3", card="foo", new_content_hash=_staging_hash(v, "foo"))
      result = commit_session("s3", str(v))
      assert "foo" in result["committed"]
      assert result["suspect"] == []
      assert (v / "wiki" / "concepts" / "foo.md").exists()
  ```

- [ ] **Step 2：跑测试，确认失败**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -k "suspect_on_hash_mismatch or suspect_on_staging_missing" -v
  ```
  预期：FAIL（当前 staging 缺失/hash 不匹配均落 skipped 而非 suspect；`suspect` 恒 []）。

- [ ] **Step 3：实现重算校验（GREEN）**

  在 `vault/.scripts/compile.py` 的 `commit_session` 内，替换「staging 卡存在性」块。找到（compile.py:617-621）：
  ```python
          # staging 卡存在性（首交付简化：缺失 → skipped，不报 suspect，brief §4 step1）
          staging_path = staging_dir / f"{slug}.md"
          if not staging_path.exists():
              skipped.append(slug)
              continue
  ```
  改为（F5 提交校验 · 附录 C2 v1.3）：
  ```python
          # F5 提交校验（附录 C2 v1.3）：重算 staging 卡 content_hash == journal new_content_hash
          # 且文件存在；缺失 / 不一致 → suspect（跳过提交、报告），不提交损坏卡。
          staging_path = staging_dir / f"{slug}.md"
          if not staging_path.exists():
              suspect.append(slug)
              continue
          disk_hash = hashlib.sha256(staging_path.read_bytes()).hexdigest()
          if disk_hash != new_hash:
              suspect.append(slug)
              continue
  ```

  并更新 `commit_session` 的 docstring（compile.py:567-575）。找到 docstring 末句：
  ```
      suspect 首交付总为 []（重算校验配套延期，brief §7）。"""
  ```
  改为：
  ```
      suspect = staging 缺失 / 重算 hash != journal 的卡（附录 C2 v1.3，F5）。"""
  ```

- [ ] **Step 4：修正既有 6 个用假 hash 的测试（回归）**

  既有测试用假 hash 作 `new_content_hash`，T3 重算校验后落 suspect。逐个改为真实 sha256。

  > **两个顺序约束（关键，否则 `_staging_hash` 读不到文件）**：
  > 1. **staging 须先于 journal 写**——`_staging_hash` 读 `.scripts/.staging/<slug>.md` 的字节算 hash，文件须已存在。
  > 2. **hash 须在 commit 前 capture 到变量**——`commit_session` 内 `os.replace(staging_path, dest)` 把 staging 文件移走，commit 后 `_staging_hash` 再读会 FileNotFoundError。
  > 故每个测试的模式：`_write_staging_card(...)` → `h = _staging_hash(...)` → `_write_journal(..., new_content_hash=h)` → `commit_session(...)` → `assert m[...]["content_hash"] == h`。既有测试恰好都把 journal 写在 staging 之前，须调换顺序。

  (1) `test_commit_happy_path_atomic`：原序 journal→staging，改为 staging→capture→journal。原：
  ```python
      _write_journal(v, sid="s1", card="foo", new_content_hash="deadbeef", tokens=1234, model="m")
      _write_staging_card(v, "foo")
      result = commit_session("s1", str(v))
      assert "foo" in result["committed"]
      m = load_manifest(vault_root=str(v))
      assert m["foo"]["content_hash"] == "deadbeef"
  ```
  改为：
  ```python
      _write_staging_card(v, "foo")
      h_foo = _staging_hash(v, "foo")
      _write_journal(v, sid="s1", card="foo", new_content_hash=h_foo, tokens=1234, model="m")
      result = commit_session("s1", str(v))
      assert "foo" in result["committed"]
      m = load_manifest(vault_root=str(v))
      assert m["foo"]["content_hash"] == h_foo
  ```

  (2) `test_commit_same_card_last_journal_wins`：原两条 journal（"old"/"new"）均先于 staging。改为 staging 先，capture h；第一条 journal 保留假 hash "old"（验「by_card 取最后、第一条不参与」），第二条用 h。原：
  ```python
      _write_journal(v, sid="s2", card="foo", new_content_hash="old", tokens=10, model="m")
      _write_journal(v, sid="s2", card="foo", new_content_hash="new", tokens=20, model="m")  # 同卡第二条
      _write_staging_card(v, "foo")
      commit_session("s2", str(v))
      m = load_manifest(vault_root=str(v))
      assert m["foo"]["content_hash"] == "new"   # I5：取最后一条
  ```
  改为：
  ```python
      _write_staging_card(v, "foo")
      h_foo = _staging_hash(v, "foo")
      _write_journal(v, sid="s2", card="foo", new_content_hash="old", tokens=10, model="m")
      _write_journal(v, sid="s2", card="foo", new_content_hash=h_foo, tokens=20, model="m")  # 同卡第二条（last wins）
      commit_session("s2", str(v))
      m = load_manifest(vault_root=str(v))
      assert m["foo"]["content_hash"] == h_foo   # I5：取最后一条（== staging 真实 hash）
  ```

  (3) `test_commit_skipped_conflict_excluded`：baz 的 journal 须在 staging 之后。原：
  ```python
      _write_journal(v, sid="s3", card="bar", new_content_hash=None, action="skipped:conflict")
      _write_journal(v, sid="s3", card="baz", new_content_hash="h", action="created")
      _write_staging_card(v, "baz")
      result = commit_session("s3", str(v))
      assert "baz" in result["committed"] and "bar" in result["skipped"]
      assert not (v / "wiki" / "concepts" / "bar.md").exists()   # skipped 不落盘
  ```
  改为：
  ```python
      _write_journal(v, sid="s3", card="bar", new_content_hash=None, action="skipped:conflict")
      _write_staging_card(v, "baz")
      h_baz = _staging_hash(v, "baz")
      _write_journal(v, sid="s3", card="baz", new_content_hash=h_baz, action="created")
      result = commit_session("s3", str(v))
      assert "baz" in result["committed"] and "bar" in result["skipped"]
      assert not (v / "wiki" / "concepts" / "bar.md").exists()   # skipped 不落盘
  ```

  (4) `test_commit_manifest_atomic_last_write`：原序 journal→staging，改为 staging→capture→journal。原：
  ```python
      _write_journal(v, sid="s4", card="foo", new_content_hash="abc", tokens=5, model="m")
      _write_staging_card(v, "foo")
      commit_session("s4", str(v))
      m = load_manifest(vault_root=str(v))
      assert "foo" in m and m["foo"]["content_hash"] == "abc"
  ```
  改为：
  ```python
      _write_staging_card(v, "foo")
      h_foo = _staging_hash(v, "foo")
      _write_journal(v, sid="s4", card="foo", new_content_hash=h_foo, tokens=5, model="m")
      commit_session("s4", str(v))
      m = load_manifest(vault_root=str(v))
      assert "foo" in m and m["foo"]["content_hash"] == h_foo
  ```

  (5) `test_commit_plan_roundtrip_skips_unchanged`：原序 journal→staging，改为 staging→capture→journal（raw_rel 仍传）。原 journal 行：
  ```python
      _write_journal(v, sid="s1", card="foo", new_content_hash="deadbeef", raw=raw_rel)
      _write_staging_card(v, "foo")
  ```
  改为（staging 先、capture h、journal 用 h）：
  ```python
      _write_staging_card(v, "foo")
      h_foo = _staging_hash(v, "foo")
      _write_journal(v, sid="s1", card="foo", new_content_hash=h_foo, raw=raw_rel)
  ```
  （后续 `commit_session` / `plan_compile` 断言不变——plan skip 判据是 raw_hashes + adapter_version，与卡 content_hash 无关；adapter_version 用 raw_type 的 L3 不变式也不受 hash 修正影响。）

  (6) `test_cli_commit_routes`（CLI 测试，也走 commit_session）：原序 journal→staging + 假 hash "h"。原：
  ```python
      _write_journal(v, sid="s1", card="foo", new_content_hash="h")
      _write_staging_card(v, "foo")
      monkeypatch.chdir(v)
      rc = compile.main(["--commit", "s1"])
      assert rc == 0
      assert (v / "wiki" / "concepts" / "foo.md").exists()
  ```
  改为（staging 先、capture h、journal 用 h——否则 T3 后落 suspect、卡不落盘、第 5 行断言挂）：
  ```python
      _write_staging_card(v, "foo")
      h_foo = _staging_hash(v, "foo")
      _write_journal(v, sid="s1", card="foo", new_content_hash=h_foo)
      monkeypatch.chdir(v)
      rc = compile.main(["--commit", "s1"])
      assert rc == 0
      assert (v / "wiki" / "concepts" / "foo.md").exists()
  ```

  > **helper 顶部位置**：`_staging_hash`/`_hl`/`_dt` 在 Step 1 已加到 test_compile.py 顶部（import 区之后、第一个测试之前），全文件可见。

- [ ] **Step 5：跑测试通过（GREEN）**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -v
  ```
  预期：PASS（3 个新重算校验测试 + 6 个修正后的既有 commit 测试 + 全部既有测试仍绿）。

- [ ] **Step 6：lint 全库（触 manifest 自洽，0 新缺陷）**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py
  ```
  预期：0 新缺陷（仅 `confidence_collapse` 统计警告；compile.py 改动不触 lint rule）。

- [ ] **Step 7：验证闭环（按手册 §1.9）**

  1. 自验：Step 5 pytest PASS + Step 6 lint 0 新缺陷。
  2. `/code-review`（effort=medium，触 commit_session 核心路径）：扫 diff。重点核：suspect 逻辑正确（缺失/不一致均入 suspect、不落盘、不进 manifest）；既有测试修正后语义不变（happy path 仍验原子性 / last-wins 仍验取最后 / roundtrip 仍验 skip）。
  3. 🔴🟡 → 本 Task 内全部修复 → 重跑 `/code-review` 确认清零。
  4. 🔵 minor → 入 `docs/prompts/phase-iii-minor-backlog.md`。
  5. 闭环判据：pytest PASS + lint 0 新缺陷 + /code-review 🔴🟡 清零。

- [ ] **Step 8：commit（vault 仓）**

  ```bash
  git -C vault add .scripts/compile.py .scripts/test_compile.py && git -C vault commit -m "feat(compile): F5 重算校验（附录 C2 v1.3 · suspect 真判）+ 修正 6 个假 hash 测试"
  ```

**验证门 T3：** 3 个重算校验测试 PASS（mismatch/missing→suspect，match→committed）+ 6 个修正测试 PASS + 既有全绿 + lint 0 新缺陷。
**风险：** 既有测试用假 hash 是预期回归（重算校验本就该拦假 hash）；Step 4 修正后语义不变。

---
### Task 4：F5 updated bump（TDD · 实质变更才 bump）

**Files:**
- Modify: `vault/.scripts/compile.py`（`parse_card` 抽 `_parse_card_text` 复用 + 新增 `_has_substantive_change`/`_split_body_sections`/`_normalize_text`/`_bump_updated_inplace` + `commit_session` 接 bump 逻辑）
- Test: `vault/.scripts/test_compile.py`（加 5 个 bump 测试）

**Interfaces:**
- Consumes: T3 重算校验（bump 在重算通过后执行）；SCHEMA §14（T2 精化后）。
- Produces: `commit_session` 对 `action: updated` 的卡按实质变更 bump `updated`；`manifest[slug].content_hash` 用 bump 后的 `final_hash`（bump 改写 staging 致 hash 漂移）；`manifest[slug].updated` 用 bump 后值。

> **关键不变式**：bump 在 T3 重算校验**之后**——重算校验验 journal vs 原始 staging（通过 → 无篡改），bump 是 commit_session 自身变更（产 `final_hash` 记 manifest），两者不冲突。

- [ ] **Step 1：写失败测试（RED，5 个新测试）**

  在 `vault/.scripts/test_compile.py` 的 F5 区段末尾加：

  ```python
  # ============================================================================
  # Phase III · M3 · F5 — updated bump（SCHEMA §14 · 实质变更才 bump）
  # ============================================================================
  from compile import _has_substantive_change


  def _write_staging_full(root, slug, fm_text, body="# T\n"):
      """写完整 frontmatter + body 的 staging 卡（bump 测试用，控制 body 节内容）。"""
      p = root / ".scripts" / ".staging" / f"{slug}.md"
      p.parent.mkdir(parents=True, exist_ok=True)
      p.write_text(f"---\n{fm_text}\n---\n{body}", encoding="utf-8")
      return p


  def _old_card(root, type_dir, slug, fm_text, body="# T\n"):
      """预写一张旧 wiki 卡（模拟 commit 前已存在的卡，供 bump 比对）。"""
      p = root / "wiki" / type_dir / f"{slug}.md"
      p.parent.mkdir(parents=True, exist_ok=True)
      p.write_text(f"---\n{fm_text}\n---\n{body}", encoding="utf-8")
      return p


  def test_bump_on_substantive_body_change(tmp_path):
      """F5：非 ##相关 节正文改 → bump updated=today。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      old_fm = 'id: foo\ntype: concept\ntitle: Foo\nstatus: stable\nupdated: 2026-01-01\nhash: ""'
      _old_card(v, "concepts", "foo", old_fm, body="# Foo\n## 定义\n旧定义。\n")
      new_fm = 'id: foo\ntype: concept\ntitle: Foo\nstatus: stable\nupdated: 2026-01-01\nhash: ""'
      _write_staging_full(v, "foo", new_fm, body="# Foo\n## 定义\n新定义（实质改）。\n")
      _write_journal(v, sid="sb1", card="foo", new_content_hash=_staging_hash(v, "foo"), action="updated")
      commit_session("sb1", str(v))
      today = _dt.date.today().isoformat()
      m = load_manifest(vault_root=str(v))
      assert m["foo"]["updated"] == today                       # bump
      on_disk = (v / "wiki" / "concepts" / "foo.md").read_text(encoding="utf-8")
      assert f"updated: {today}" in on_disk                     # 卡 frontmatter 也 bump


  def test_no_bump_on_related_only(tmp_path):
      """F5：仅 ##相关 节追加链接 → 不 bump（SCHEMA §14）。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      old_fm = 'id: foo\ntype: concept\ntitle: Foo\nstatus: stable\nupdated: 2026-01-01\nhash: ""'
      _old_card(v, "concepts", "foo", old_fm, body="# Foo\n## 定义\n定义。\n## 相关\n- [[a]]\n")
      new_fm = 'id: foo\ntype: concept\ntitle: Foo\nstatus: stable\nupdated: 2026-01-01\nhash: ""'
      _write_staging_full(v, "foo", new_fm, body="# Foo\n## 定义\n定义。\n## 相关\n- [[a]]\n- [[b]]\n")
      _write_journal(v, sid="sb2", card="foo", new_content_hash=_staging_hash(v, "foo"), action="updated")
      commit_session("sb2", str(v))
      m = load_manifest(vault_root=str(v))
      assert m["foo"]["updated"] == "2026-01-01"                # 不 bump


  def test_no_bump_on_whitespace_only(tmp_path):
      """F5：仅空白/空行差异 → 不 bump（_normalize_text 归一）。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      old_fm = 'id: foo\ntype: concept\ntitle: Foo\nstatus: stable\nupdated: 2026-01-01\nhash: ""'
      _old_card(v, "concepts", "foo", old_fm, body="# Foo\n## 定义\n定义。\n\n\n")
      new_fm = 'id: foo\ntype: concept\ntitle: Foo\nstatus: stable\nupdated: 2026-01-01\nhash: ""'
      _write_staging_full(v, "foo", new_fm, body="# Foo\n## 定义\n  定义。  \n")
      _write_journal(v, sid="sb3", card="foo", new_content_hash=_staging_hash(v, "foo"), action="updated")
      commit_session("sb3", str(v))
      m = load_manifest(vault_root=str(v))
      assert m["foo"]["updated"] == "2026-01-01"                # 不 bump


  def test_no_bump_on_created_action(tmp_path):
      """F5：action=created（无旧卡）→ 不 bump（agent 已设 updated）。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      _write_staging_card(v, "foo", updated="2026-01-01")       # default action=created
      _write_journal(v, sid="sb4", card="foo", new_content_hash=_staging_hash(v, "foo"), action="created")
      commit_session("sb4", str(v))
      m = load_manifest(vault_root=str(v))
      assert m["foo"]["updated"] == "2026-01-01"                # 不 bump


  def test_bump_on_frontmatter_field_change(tmp_path):
      """F5：frontmatter 实质字段（非 hash/updated）改 → bump。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      old_fm = 'id: foo\ntype: concept\ntitle: 旧标题\nstatus: stable\nupdated: 2026-01-01\nhash: ""'
      _old_card(v, "concepts", "foo", old_fm, body="# Foo\n")
      new_fm = 'id: foo\ntype: concept\ntitle: 新标题\nstatus: stable\nupdated: 2026-01-01\nhash: ""'
      _write_staging_full(v, "foo", new_fm, body="# Foo\n")
      _write_journal(v, sid="sb5", card="foo", new_content_hash=_staging_hash(v, "foo"), action="updated")
      commit_session("sb5", str(v))
      today = _dt.date.today().isoformat()
      m = load_manifest(vault_root=str(v))
      assert m["foo"]["updated"] == today                       # title 改 = 实质 → bump
  ```

- [ ] **Step 2：跑测试，确认失败**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -k "bump_on or no_bump_on" -v
  ```
  预期：FAIL（`_has_substantive_change` 未实现 / commit_session 不 bump）。

- [ ] **Step 3：抽 `_parse_card_text`（复用 refactor）**

  在 `vault/.scripts/compile.py`，把 `parse_card` 的解析逻辑抽到 `_parse_card_text`。找到 `parse_card`（compile.py:46-74）：
  ```python
  def parse_card(path) -> tuple[dict, str]:
      """解析 Markdown 卡：返回 (frontmatter_dict, body_str)。
      ...
      """
      text = Path(path).read_text(encoding="utf-8-sig")  # utf-8-sig 自动剥 BOM（与非 BOM 文件兼容）
      lines = text.split("\n")

      # 首个非空行必须是 ---
      start = 0
      while start < len(lines) and lines[start].strip() == "":
          start += 1
      if start >= len(lines) or lines[start].strip() != "---":
          return ({}, text)

      # 闭合 ---
      end = None
      for idx in range(start + 1, len(lines)):
          if lines[idx].strip() == "---":
              end = idx
              break
      if end is None:  # 无闭合 → 视为缺 frontmatter
          return ({}, text)

      fm_lines = lines[start + 1:end]
      body = "\n".join(lines[end + 1:]).lstrip()  # strip 首部换行，保证 body.startswith("# ")
      return (_parse_frontmatter(fm_lines), body)
  ```
  改为（抽 `_parse_card_text`）：
  ```python
  def parse_card(path) -> tuple[dict, str]:
      """解析 Markdown 卡：返回 (frontmatter_dict, body_str)。

      frontmatter 在首对 --- 之间（YAML）；body 是其后的正文（含标题行）。
      path: 卡文件路径（str 或 Path）。
      无 frontmatter 的文件返回 ({}, 全文)。
      """
      text = Path(path).read_text(encoding="utf-8-sig")  # utf-8-sig 自动剥 BOM
      return _parse_card_text(text)


  def _parse_card_text(text) -> tuple[dict, str]:
      """解析 Markdown 卡文本（不含文件 IO）→ (frontmatter_dict, body_str)。
      被 parse_card 与 _has_substantive_change（F5 bump diff）复用。"""
      lines = text.split("\n")

      # 首个非空行必须是 ---
      start = 0
      while start < len(lines) and lines[start].strip() == "":
          start += 1
      if start >= len(lines) or lines[start].strip() != "---":
          return ({}, text)

      # 闭合 ---
      end = None
      for idx in range(start + 1, len(lines)):
          if lines[idx].strip() == "---":
              end = idx
              break
      if end is None:  # 无闭合 → 视为缺 frontmatter
          return ({}, text)

      fm_lines = lines[start + 1:end]
      body = "\n".join(lines[end + 1:]).lstrip()  # strip 首部换行，保证 body.startswith("# ")
      return (_parse_frontmatter(fm_lines), body)
  ```

- [ ] **Step 4：实现 `_has_substantive_change` + 辅助函数（GREEN）**

  在 `vault/.scripts/compile.py` 的 `_parse_scalar` 之后（T5a 区段末）加 F5 bump diff 区段：

  ```python
  # ---- F5 updated bump diff（SCHEMA §14）----------------------------------------
  # 实质变更判定（updated bump 用）：frontmatter 逐字段比（排除 hash/updated）+
  # 正文按 ## 顶级节分段比（排除 ## 相关）；_normalize_text 归一纯空白差异。
  # 与 parse_card 对称（复用 _parse_card_text）。truth: SCHEMA §14（T2 精化后）。
  # ------------------------------------------------------------------------------

  _RELATED_SECTION = "## 相关"


  def _normalize_text(s):
      """规范化文本用于实质比对：去每行尾空白 + 去空行 + 去首尾空白。
      纯空白/空行差异经此归一后相等 → 不计实质（SCHEMA §14 单字符阈值）。"""
      lines = [ln.rstrip() for ln in str(s).split("\n")]
      lines = [ln for ln in lines if ln.strip()]
      return "\n".join(lines).strip()


  def _split_body_sections(body):
      """按顶级 `## ` 节切分 body → dict[section_title, section_text]。
      节标题 = `## xxx` 行；节内容 = 标题行到下一 `## ` 或文末。
      非 `## ` 开头的内容（首 `# title` 行、引言段）归哨兵键 '<intro>'。"""
      sections = {}
      current_key = "<intro>"
      current_lines = []
      for line in body.split("\n"):
          if line.startswith("## "):
              sections.setdefault(current_key, []).append("\n".join(current_lines))
              current_key = line.strip()
              current_lines = []
          else:
              current_lines.append(line)
      sections.setdefault(current_key, []).append("\n".join(current_lines))
      return {k: v[0] for k, v in sections.items()}


  def _has_substantive_change(old_text, new_text):
      """SCHEMA §14 实质变更判定（updated bump 用）。
      (1) frontmatter 逐字段比（排除 hash/updated；值经 _normalize_text 规范）；
      (2) 正文按 ## 节分段比（排除 ## 相关 节）；任一非相关节规范化后不同 → 实质。
      纯空白/空行/##相关 追加 → 非实质（不 bump）。"""
      old_fm, old_body = _parse_card_text(old_text)
      new_fm, new_body = _parse_card_text(new_text)
      # (1) frontmatter 字段比（排除 hash/updated）
      old_keys = {k for k in old_fm.keys() if k not in ("hash", "updated")}
      new_keys = {k for k in new_fm.keys() if k not in ("hash", "updated")}
      if old_keys != new_keys:
          return True
      for k in old_keys:
          if _normalize_text(old_fm[k]) != _normalize_text(new_fm[k]):
              return True
      # (2) body 节比（排除 ## 相关）
      old_secs = _split_body_sections(old_body)
      new_secs = _split_body_sections(new_body)
      non_rel_old = {k: v for k, v in old_secs.items() if k != _RELATED_SECTION}
      non_rel_new = {k: v for k, v in new_secs.items() if k != _RELATED_SECTION}
      if set(non_rel_old.keys()) != set(non_rel_new.keys()):
          return True
      for k in non_rel_old:
          if _normalize_text(non_rel_old[k]) != _normalize_text(non_rel_new[k]):
              return True
      return False


  def _bump_updated_inplace(staging_path):
      """读 staging 卡 → 把 frontmatter updated 改为 today → 写回。
      供 commit_session updated bump 用（SCHEMA §14）。today = datetime.date.today().isoformat()。
      无 frontmatter / 无 updated 字段 → 防御性不动（missing_frontmatter lint 另报）。"""
      text = staging_path.read_text(encoding="utf-8-sig")
      lines = text.split("\n")
      end = None
      for idx in range(1, len(lines)):
          if lines[idx].strip() == "---":
              end = idx
              break
      if end is None:
          return
      today = datetime.date.today().isoformat()
      bumped = False
      for idx in range(0, end):
          if lines[idx].startswith("updated:"):
              lines[idx] = f"updated: {today}"
              bumped = True
              break
      if not bumped:
          lines.insert(end, f"updated: {today}")
      staging_path.write_text("\n".join(lines), encoding="utf-8")
  ```

- [ ] **Step 5：`commit_session` 接 bump 逻辑**

  在 `vault/.scripts/compile.py` 的 `commit_session` per-card 循环内，T3 重算校验通过、dir_name 解析之后，os.replace 之前，插 bump；并改 manifest_updates 的 content_hash/updated。

  找到（T3 后的 commit_session，dir_name 解析之后到 manifest_updates 之间）：
  ```python
          # 读 staging frontmatter：type（→复数目录）+ updated（不造日期）
          fm, _ = parse_card(str(staging_path))
          card_type = fm.get("type", "")
          dir_name = _TYPE_TO_DIR.get(card_type)
          if dir_name is None:          # type 无效 → skipped（不阻塞其余卡）
              skipped.append(slug)
              continue

          # os.replace 原子落盘（staging 先落盘；同卷，R3）
          dest = root / "wiki" / dir_name / f"{slug}.md"
          dest.parent.mkdir(parents=True, exist_ok=True)
          os.replace(staging_path, dest)
  ```
  改为（插 F5 updated bump）：
  ```python
          # 读 staging frontmatter：type（→复数目录）+ updated（不造日期）
          fm, _ = parse_card(str(staging_path))
          card_type = fm.get("type", "")
          dir_name = _TYPE_TO_DIR.get(card_type)
          if dir_name is None:          # type 无效 → skipped（不阻塞其余卡）
              skipped.append(slug)
              continue

          # F5 updated bump（SCHEMA §14）：action=updated 且旧 wiki 卡存在 → 比对；
          # 实质变更 → _bump_updated_inplace 改写 staging updated=today + 重算 final_hash。
          # 否则 final_hash = disk_hash（T3 重算通过的值）。created / 旧卡缺失 → 不 bump。
          final_hash = disk_hash
          if entry.get("action") != "created":
              old_path = root / "wiki" / dir_name / f"{slug}.md"
              if old_path.exists():
                  old_text = old_path.read_text(encoding="utf-8")
                  new_text = staging_path.read_text(encoding="utf-8")
                  if _has_substantive_change(old_text, new_text):
                      _bump_updated_inplace(staging_path)
                      final_hash = hashlib.sha256(staging_path.read_bytes()).hexdigest()

          # bump 后 updated 值（final_hash != disk_hash 当作 bump 发生 → today；否则原 fm updated）
          updated_val = (datetime.date.today().isoformat()
                         if final_hash != disk_hash
                         else (fm.get("updated", "") or ""))

          # os.replace 原子落盘（staging 先落盘；同卷，R3）
          dest = root / "wiki" / dir_name / f"{slug}.md"
          dest.parent.mkdir(parents=True, exist_ok=True)
          os.replace(staging_path, dest)
  ```
  并改 manifest_updates 的两个字段。找到：
  ```python
          manifest_updates[slug] = {
              "type": card_type,
              "origin": origin,
              "raw_hashes": raw_hashes,
              "content_hash": new_hash,
              "adapter_version": adapter_version,
              "last_session": sid,
              "updated": fm.get("updated", "") or "",
          }
  ```
  改为：
  ```python
          manifest_updates[slug] = {
              "type": card_type,
              "origin": origin,
              "raw_hashes": raw_hashes,
              "content_hash": final_hash,       # F5：bump 改写 staging 则用 final_hash
              "adapter_version": adapter_version,
              "last_session": sid,
              "updated": updated_val,            # F5：实质变更 bump 到 today，否则原值
          }
  ```

- [ ] **Step 6：跑测试通过（GREEN）**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -v
  ```
  预期：PASS（5 个新 bump 测试 + T3 重算校验测试 + 全部既有测试绿）。T3 修正后的测试用真实 hash + action=created（默认）→ 不 bump → 不影响。

- [ ] **Step 7：lint 全库**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py
  ```
  预期：0 新缺陷。

- [ ] **Step 8：验证闭环（按手册 §1.9）**

  1. 自验：Step 6 pytest PASS + Step 7 lint 0 新缺陷。
  2. `/code-review`（**effort=high**，触 commit_session 核心路径 + manifest 字段裁决）：重点核：bump 只在 action=updated 且旧卡存在时触发；`final_hash`/`updated_val` 衔接正确（bump→today，否则原值）；manifest content_hash 用 final_hash（不是 journal new_hash，因 bump 可能改写）；created 不 bump；既有 happy path（action=created）未被 bump 污染。
  3. 🔴🟡 → 本 Task 内全部修复 → 重跑 `/code-review` 确认清零。
  4. 🔵 minor → 入 backlog。
  5. 闭环判据：pytest PASS + lint 0 新缺陷 + /code-review 🔴🟡 清零。

- [ ] **Step 9：commit（vault 仓）**

  ```bash
  git -C vault add .scripts/compile.py .scripts/test_compile.py && git -C vault commit -m "feat(compile): F5 updated bump（SCHEMA §14 · 实质变更才 bump，##相关/空白不 bump）"
  ```

**验证门 T4：** 5 个 bump 测试 PASS（实质正文→bump / 仅相关→不bump / 仅空白→不bump / created→不bump / frontmatter字段→bump）+ 既有全绿 + lint 0 新缺陷。
**风险：** `final_hash != disk_hash` 作 bump 判据 —— 仅当 `_bump_updated_inplace` 真改写；边界：旧 updated 已是 today → bump 重写但 hash 可能不变 → updated_val 误判为原值=today，结果仍是 today，正确。边界自洽。

---

### Task 5：F5 log 轮转（TDD · log.md >1000 行归档）

**Files:**
- Modify: `vault/.scripts/compile.py`（新增 `_rotate_log_if_needed` + `_append_session_log` 前置调它）
- Test: `vault/.scripts/test_compile.py`（加 2 个轮转测试）

**Interfaces:**
- Consumes: SCHEMA §12（T2 精化后：>1000 行 → `log-YYYY-MM.md`，已存在则 append）。
- Produces: `commit_session`（经 `_append_session_log`）在 append session 前检查行数并轮转。

> **现状**：`_append_session_log`（compile.py:683-707）直接 `open(log_path, "a")` 写，无轮转。

- [ ] **Step 1：写失败测试（RED，2 个新测试）**

  在 `vault/.scripts/test_compile.py` 的 F5 区段末尾加：

  ```python
  # ============================================================================
  # Phase III · M3 · F5 — log 轮转（SCHEMA §12 · >1000 行归档 log-YYYY-MM.md）
  # ============================================================================

  def test_log_rotates_over_1000_lines(tmp_path):
      """F5：log.md >1000 行 → append session 前归档到 log-YYYY-MM.md，log.md 重置。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      # 预写 1001 行 log
      (v / "wiki" / "log.md").write_text("\n".join(f"line {i}" for i in range(1001)) + "\n", encoding="utf-8")
      _write_staging_card(v, "foo")
      _write_journal(v, sid="sr1", card="foo", new_content_hash=_staging_hash(v, "foo"))
      commit_session("sr1", str(v))
      ym = _dt.date.today().strftime("%Y-%m")
      archive = v / "wiki" / f"log-{ym}.md"
      assert archive.exists()                          # 归档生成
      assert "line 0" in archive.read_text(encoding="utf-8")   # 旧内容进归档
      log_after = (v / "wiki" / "log.md").read_text(encoding="utf-8")
      assert "line 0" not in log_after                 # log.md 已重置
      assert "sr1" in log_after                        # 新 session 在重置后的 log.md


  def test_log_no_rotate_under_threshold(tmp_path):
      """F5：log.md ≤1000 行 → 不轮转，session 直接 append。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      (v / "wiki" / "log.md").write_text("\n".join(f"line {i}" for i in range(500)) + "\n", encoding="utf-8")
      _write_staging_card(v, "foo")
      _write_journal(v, sid="sr2", card="foo", new_content_hash=_staging_hash(v, "foo"))
      commit_session("sr2", str(v))
      ym = _dt.date.today().strftime("%Y-%m")
      assert not (v / "wiki" / f"log-{ym}.md").exists()   # 无归档
      log_after = (v / "wiki" / "log.md").read_text(encoding="utf-8")
      assert "line 0" in log_after and "sr2" in log_after  # 原内容 + 新 session 共在
  ```

- [ ] **Step 2：跑测试，确认失败**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -k "log_rotates or log_no_rotate" -v
  ```
  预期：FAIL（无轮转；1001 行的 log 不产生归档）。

- [ ] **Step 3：实现 `_rotate_log_if_needed` + 接入 `_append_session_log`（GREEN）**

  在 `vault/.scripts/compile.py` 的 `_append_session_log` 之前加：
  ```python
  _LOG_ROTATE_LINES = 1000


  def _rotate_log_if_needed(log_path):
      """F5 log 轮转（SCHEMA §12）：log.md 行数 > 1000 → 内容并入 log-YYYY-MM.md（当月），
      log.md 重置为 header（'# log'）。archive 已存在 → append（同月多次轮转不覆盖）；
      不存在 → 新建。log_path 不存在 → 空操作（_append_session_log 会创建）。"""
      if not log_path.exists():
          return
      n = len(log_path.read_text(encoding="utf-8").splitlines())
      if n <= _LOG_ROTATE_LINES:
          return
      archive_path = log_path.parent / f"log-{datetime.date.today().strftime('%Y-%m')}.md"
      old_content = log_path.read_text(encoding="utf-8")
      if archive_path.exists():
          archive_path.write_text(
              archive_path.read_text(encoding="utf-8").rstrip("\n") + "\n\n" + old_content,
              encoding="utf-8")
      else:
          archive_path.write_text(old_content, encoding="utf-8")
      log_path.write_text("# log\n", encoding="utf-8")
  ```

  并在 `_append_session_log` 开头调它。找到 `_append_session_log`（compile.py:683-707）的 docstring 之后、第一行逻辑 `date_str = datetime.date.today().isoformat()` 之前插：
  ```python
      _rotate_log_if_needed(log_path)
  ```

  并更新 `_append_session_log` 的 docstring。找到 docstring：
  ```
      """append 一条 session 记录到 log.md（SCHEMA §12 / 现有 log.md 风格）。
      append-only（不重写历史）；date 用 datetime.date.today().isoformat()
      （log date = 提交时间，非"造日期"——与 sync_manifest 的 updated 不造日期原则不冲突）。"""
  ```
  改为：
  ```
      """append 一条 session 记录到 log.md（SCHEMA §12 / 现有 log.md 风格）。
      append-only（不重写历史）；append 前先 _rotate_log_if_needed：log.md >1000 行则归档
      （F5，SCHEMA §12）。date 用 datetime.date.today().isoformat()
      （log date = 提交时间，非"造日期"——与 sync_manifest 的 updated 不造日期原则不冲突）。"""
  ```

- [ ] **Step 4：跑测试通过（GREEN）**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -v
  ```
  预期：PASS（2 个新轮转测试 + 全部既有绿）。

- [ ] **Step 5：lint 全库**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py
  ```
  预期：0 新缺陷。

- [ ] **Step 6：验证闭环（按手册 §1.9）**

  1. 自验：Step 4 pytest PASS + Step 5 lint 0 新缺陷。
  2. `/code-review`（effort=medium）：重点核：阈值边界（`n <= 1000` 不触发、`n > 1000` 触发；1001 行触发，1000 行不触发）；archive append 不覆盖；log.md 重置为 `# log\n` 与 `_setup_minimal_vault` 初始一致。
  3. 🔴🟡 → 本 Task 内修复 → 重跑确认清零。
  4. 🔵 minor → 入 backlog。
  5. 闭环判据：pytest PASS + lint 0 新缺陷 + /code-review 🔴🟡 清零。

- [ ] **Step 7：commit（vault 仓）**

  ```bash
  git -C vault add .scripts/compile.py .scripts/test_compile.py && git -C vault commit -m "feat(compile): F5 log 轮转（SCHEMA §12 · >1000 行归档 log-YYYY-MM.md，已存在 append）"
  ```

**验证门 T5：** 2 个轮转测试 PASS（>1000→归档+重置 / ≤1000→不轮转）+ 既有全绿 + lint 0 新缺陷。
**风险：** 阈值边界 `n <= 1000` 不触发、`n > 1000` 触发——`test_log_rotates_over_1000_lines` 用 1001 行触发、`test_log_no_rotate_under_threshold` 用 500 行不触发，边界明确。

---

### Task 6：F5 阶段回归

**Files:** 无（验收 + 全量回归）。

- [ ] **Step 1：pytest 全绿 + 计数**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/ -v
  ```
  预期：全绿。计数 = M1 后基线 + F5 新增（test_compile +3 重算 +5 bump +2 轮转 = +10）。

- [ ] **Step 2：lint 全库（13 rule）**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py
  ```
  预期：0 新缺陷（仅 `confidence_collapse` 统计警告）。

- [ ] **Step 3：真实 vault manifest 自洽烟测**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py 2>&1 | grep -E "manifest_missing|manifest_dangling" || echo "manifest 自洽（无 missing/dangling）"
  ```
  预期：manifest 自洽（F5 改动未触现有卡 manifest 失同步）。

- [ ] **Step 4：验证闭环（按手册 §1.9）**

  本 Task 无代码 diff（回归门），`/code-review` 跳过（无 diff）。闭环判据 = Step 1 pytest PASS + Step 2 lint 0 新缺陷。无 commit（无代码改动）。

**验证门 T6（F5 阶段退出门）：** pytest 全绿（+10 新）+ lint 0 新缺陷 + manifest 自洽。过此门才进 F9（T7）。
**风险：** 无新增。

---
### Task 7：F9 手写 `_serialize_frontmatter`（TDD · 与 parse_card round-trip）

**Files:**
- Modify: `vault/.scripts/compile.py`（新增 `_serialize_frontmatter` + `_scalar_str`/`_needs_scalar_quote`/`_ordered_items`/`_serialize_value_block` + canonical 字段顺序常量）
- Test: `vault/.scripts/test_compile.py`（加 7 个 round-trip / 风格测试）

**Interfaces:**
- Consumes: T1 序列化决策（canonical 风格 + 引号策略 + conflicts block 方案）；`parse_card`/`_parse_frontmatter`（round-trip 对称）。
- Produces: `_serialize_frontmatter(fm) -> str`（YAML 文本，--- 之间，不含围栏）；T8 reformat 脚本复用。

> **round-trip 不变式**：`_parse_card_text("---\n" + _serialize_frontmatter(fm) + "\n---\n" + body)[0] == fm`（值级；dict 比较顺序无关）。fm = parse_card 产出（str/list/list[dict]）。

- [ ] **Step 1：写失败测试（RED，7 个新测试）**

  在 `vault/.scripts/test_compile.py` 的 F5 区段之后加 F9 区段：

  ```python
  # ============================================================================
  # Phase III · M3 · F9 — _serialize_frontmatter（与 parse_card round-trip）
  # ============================================================================
  from compile import _serialize_frontmatter, _parse_card_text


  def _round_trip(fm, body="# T\n"):
      """serialize fm → 包围栏 → parse_card → 返回解析后的 fm。"""
      text = f"---\n{_serialize_frontmatter(fm)}\n---\n{body}"
      return _parse_card_text(text)[0]


  def test_serialize_round_trip_scalars(tmp_path):
      fm = {"id": "foo", "type": "concept", "title": "编译时 RAG",
            "status": "stable", "created": "2026-07-12", "hash": "abc123"}
      assert _round_trip(fm) == fm


  def test_serialize_round_trip_inline_list(tmp_path):
      fm = {"id": "foo", "aliases": ["Compile-Time RAG", "编译期RAG", "ctrag"],
            "tags": ["domain/ai/rag", "domain/architecture"]}
      out = _round_trip(fm)
      assert out["aliases"] == fm["aliases"]
      assert out["tags"] == fm["tags"]


  def test_serialize_round_trip_conflicts_object_array(tmp_path):
      """对象数组（conflicts）block 序列化 → parse 回 list[dict]。"""
      fm = {"id": "foo", "conflicts": [
          {"card": "bar", "claim": "x: y", "source": "raw/web/a.md", "note": "n"}]}
      out = _round_trip(fm)
      assert out["conflicts"] == fm["conflicts"]


  def test_serialize_round_trip_empty_string_and_empty_list(tmp_path):
      fm = {"id": "foo", "hash": "", "aliases": [], "tags": []}
      out = _round_trip(fm)
      assert out["hash"] == ""
      assert out["aliases"] == []
      assert out["tags"] == []


  def test_serialize_quotes_colon_space_value(tmp_path):
      """含 ': ' 的标量 → 双引号（避免被当 YAML key）。"""
      fm = {"id": "foo", "title": "Lewis et al. 2020: RAG"}
      text = _serialize_frontmatter(fm)
      assert 'title: "Lewis et al. 2020: RAG"' in text
      assert _round_trip(fm)["title"] == fm["title"]


  def test_serialize_quotes_wikilink_element(tmp_path):
      """[[wikilink]] 以 [ 开头 → 引号（避免被当 inline list）。"""
      fm = {"id": "foo", "aliases": ["[[x]]", "domain/y"]}
      text = _serialize_frontmatter(fm)
      assert '"[[x]]"' in text
      out = _round_trip(fm)
      assert out["aliases"] == ["[[x]]", "domain/y"]


  def test_serialize_canonical_field_order(tmp_path):
      """已知字段按 _FM_FIELD_ORDER 输出（id 在前，conflicts 在后）。"""
      fm = {"conflicts": [{"card": "b"}], "hash": "", "id": "foo", "type": "concept",
            "title": "T", "updated": "2026-07-12", "created": "2026-07-12"}
      text = _serialize_frontmatter(fm)
      # id 在 type 前，type 在 title 前，...，hash 在 conflicts 前
      assert text.index("id:") < text.index("type:") < text.index("title:")
      assert text.index("hash:") < text.index("conflicts:")
      # created 在 updated 前（canonical 序）
      assert text.index("created:") < text.index("updated:")
  ```

- [ ] **Step 2：跑测试，确认失败**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -k "serialize" -v
  ```
  预期：FAIL（`_serialize_frontmatter` 未实现 → ImportError）。

- [ ] **Step 3：实现 `_serialize_frontmatter` + 辅助（GREEN）**

  在 `vault/.scripts/compile.py` 的 F5 bump diff 区段之后（`_bump_updated_inplace` 之后、`commit_session` 之前）加 F9 序列化器区段：

  ```python
  # ---- F9 frontmatter 序列化器（与 parse_card 对称 · SCHEMA §5.1）-----------------
  # 手写（守 runtime 零依赖，不加 pyyaml）。canonical 风格：标量按需引号 / 标量列表 inline /
  # 对象数组（conflicts）block / canonical 字段顺序。round-trip：parse_card(serialize(fm)) == fm。
  # ------------------------------------------------------------------------------

  # canonical 字段顺序（SCHEMA §5 / §6 模板）。未知字段原序追加末尾。
  _FM_FIELD_ORDER = (
      "id", "type", "title", "summary", "aliases", "tags",
      "sources", "entity-type", "tag-of", "compares",
      "decision-status", "question",
      "status", "confidence", "created", "updated", "hash", "conflicts",
  )

  # 标量需引号的前缀（flow/block 指示符；[[wikilink]] 以 [ 开头落此）。
  _FM_SCALAR_QUOTE_PREFIXES = ("[", "{", "-", '"', "'")


  def _needs_scalar_quote(s):
      """标量是否需双引号（与 parse_card 对称：避免被误解析）。
      空 / 首尾空白 / 含 ': ' / 以 flow-block 指示符开头 → 引。"""
      if s == "":
          return True
      if s != s.strip():
          return True
      if ": " in s:
          return True
      if s.startswith(_FM_SCALAR_QUOTE_PREFIXES):
          return True
      return False


  def _scalar_str(val):
      """标量 → YAML 文本片段（按需双引号，内嵌双引号转义为 ""）。非 str → str(val)。"""
      s = val if isinstance(val, str) else str(val)
      if _needs_scalar_quote(s):
          return '"' + s.replace('"', '""') + '"'
      return s


  def _ordered_items(fm):
      """按 _FM_FIELD_ORDER yield 已知字段；未知字段按原序追加（reformat 保未知字段）。"""
      seen = set()
      for k in _FM_FIELD_ORDER:
          if k in fm:
              seen.add(k)
              yield k, fm[k]
      for k, v in fm.items():
          if k not in seen:
              yield k, v


  def _serialize_value_block(key, value):
      """对象数组（list[dict]）→ block YAML 文本（含 key: 行 + 缩进项）。conflicts 走此。"""
      lines = [f"{key}:"]
      for obj in value:
          if not isinstance(obj, dict):
              lines.append(f"  - {_scalar_str(obj)}")
              continue
          first = True
          for ok, ov in obj.items():
              prefix = "  - " if first else "    "
              lines.append(f"{prefix}{ok}: {_scalar_str(ov)}")
              first = False
      return "\n".join(lines)


  def _serialize_frontmatter(fm):
      """dict → 极简 YAML frontmatter 文本（--- 之间，不含 --- 围栏）。
      与 parse_card 对称：_parse_card_text("---\n"+_serialize_frontmatter(fm)+"\n---\n"+body)[0] == fm。
      规范（SCHEMA §5.1）：标量按需引号；标量列表 inline `[a, b]`（空 `[]`）；
      对象数组 block `- key: value`；字段顺序 _FM_FIELD_ORDER（未知字段原序追加）。"""
      out = []
      for key, value in _ordered_items(fm):
          if isinstance(value, list) and value and all(isinstance(e, dict) for e in value):
              out.append(_serialize_value_block(key, value))
          elif isinstance(value, list):
              if not value:
                  out.append(f"{key}: []")
              else:
                  items = ", ".join(_scalar_str(e) for e in value)
                  out.append(f"{key}: [{items}]")
          else:
              sval = "" if value is None else value
              out.append(f"{key}: {_scalar_str(sval)}")
      return "\n".join(out)
  ```

- [ ] **Step 4：跑测试通过（GREEN）**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -v
  ```
  预期：PASS（7 个新 serialize 测试 + 全部既有绿）。

- [ ] **Step 5：lint 全库**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py
  ```
  预期：0 新缺陷。

- [ ] **Step 6：验证闭环（按手册 §1.9）**

  1. 自验：Step 4 pytest PASS + Step 5 lint 0 新缺陷。
  2. `/code-review`（effort=medium）：重点核 round-trip 全覆盖（标量/列表/对象数组/空串空列表/colon-space/wikilink/字段顺序）；引号策略与 parse_card 对称（`_needs_scalar_quote` 四条 vs `_parse_value`/`_parse_scalar` 解析能力）；conflicts block 缩进与 `_parse_block_map_item` 的 `map_indent = list_indent + 2` 对齐。
  3. 🔴🟡 → 本 Task 内修复 → 重跑确认清零。
  4. 🔵 minor → 入 backlog。
  5. 闭环判据：pytest PASS + lint 0 新缺陷 + /code-review 🔴🟡 清零。

- [ ] **Step 7：commit（vault 仓）**

  ```bash
  git -C vault add .scripts/compile.py .scripts/test_compile.py && git -C vault commit -m "feat(compile): F9 _serialize_frontmatter 手写序列化器（与 parse_card round-trip · SCHEMA §5.1 canonical 风格）"
  ```

**验证门 T7：** 7 个 serialize 测试 PASS（round-trip 全类型 + 引号 + 字段顺序）+ 既有全绿 + lint 0 新缺陷。
**风险：** round-trip 失败 = 序列化器与 parse_card 不对称 → T8 reformat 会误 bump（fm 值漂移）。Step 4 全绿即兜底；T8 Step 4 的正交不变式断言再兜一层。

---

### Task 8：F9 全量 reformat（retro-fit 脚本 + 走 commit_session + 回归）

**Files:**
- Create: `vault/.scripts/_reformat_frontmatter.py`（临时脚本，跑完即弃，不入 git）
- Modify: 9 张 wiki 卡 frontmatter（走 staging→journal→commit，不手改 wiki/）+ INDEX/log 自动重生

**Interfaces:**
- Consumes: T7 `_serialize_frontmatter`；T3 重算校验 + T4 bump（F5×F9 正交不变式：reformat 非实质 → 不 bump updated）。
- Produces: 全库 9 卡 frontmatter 风格归一（canonical 字段顺序 + 引号 + inline/block）；manifest content_hash 同步（字节变）；updated **不**变（非实质）。

> **F5×F9 正交验证**：reformat 后所有卡 `updated` 不变（_has_substantive_change 判 fm/body 解析后相同 → 非实质），`content_hash` 变。本 Task Step 4 显式断言此不变式。

- [ ] **Step 1：写一次性 reformat 脚本（临时，跑完即弃，不入库）**

  在 `vault/` 下创建 `vault/.scripts/_reformat_frontmatter.py`（以 `_` 开头，跑完删，不入 git）：

  ```python
  """一次性 reformat 脚本（M3 · F9 · T8）：全量重序列化 wiki 卡 frontmatter 走 commit。
  复用 compile.py 的 _serialize_frontmatter + commit_session 原子流程（manifest/INDEX/log 一致）。
  跑完即弃，不入库。cwd = vault 根。"""
  import hashlib
  import json
  from pathlib import Path
  from compile import _iter_wiki_cards, parse_card, _serialize_frontmatter

  ROOT = Path(".")
  staging = ROOT / ".scripts" / ".staging"
  staging.mkdir(parents=True, exist_ok=True)
  session_dir = ROOT / ".scripts" / ".session"
  session_dir.mkdir(parents=True, exist_ok=True)
  SID = "m3-f9-reformat"
  journal = session_dir / f"{SID}.jsonl"
  journal_lines = []
  manifest = json.loads((ROOT / ".compile-manifest.json").read_text(encoding="utf-8"))

  for slug, tdir, _fm in _iter_wiki_cards(ROOT):
      src = ROOT / "wiki" / tdir / f"{slug}.md"
      fm, body = parse_card(str(src))
      new_fm_text = _serialize_frontmatter(fm)
      new_text = f"---\n{new_fm_text}\n---\n{body}"
      stg = staging / f"{slug}.md"
      stg.write_text(new_text, encoding="utf-8")
      new_hash = hashlib.sha256(new_text.encode("utf-8")).hexdigest()
      journal_lines.append(json.dumps({
          "card": slug, "action": "updated",
          "baseline_content_hash": manifest[slug]["content_hash"],
          "new_content_hash": new_hash, "raw": None,
          "tokens": 0, "model": "f9-reformat",
      }, ensure_ascii=False))

  journal.write_text("\n".join(journal_lines) + "\n", encoding="utf-8")
  print(f"staging {len(journal_lines)} 卡 + journal 写好")
  print(f"下一步: python .scripts/compile.py --commit {SID}")
  ```

- [ ] **Step 2：跑 reformat 脚本 + commit**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python .scripts/_reformat_frontmatter.py
  python .scripts/compile.py --commit m3-f9-reformat
  ```
  预期输出：commit 结果 `committed` 含 9 卡、`suspect` 空、`skipped` 空；INDEX.md 重生（每条含 summary）；log.md 追加一条 session（date/sid=today·m3-f9-reformat / card_ids=9 卡 / tokens=0 / model=f9-reformat）。

- [ ] **Step 3：验证（lint 0 新缺陷 + manifest 自洽）**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py
  ```
  预期：0 新缺陷（reformat 只改 frontmatter 字节，解析后 fm 值不变 → lint 全部 rule 判定不变；仅 `confidence_collapse` 统计警告）。

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py 2>&1 | grep -E "manifest_missing|manifest_dangling" || echo "manifest 自洽"
  ```
  预期：manifest 自洽（commit_session 已同步 content_hash）。

- [ ] **Step 4：F5×F9 正交不变式验证（updated 不 bump）**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -c "
  import json, datetime
  m = json.loads(open('.compile-manifest.json', encoding='utf-8').read())
  today = datetime.date.today().isoformat()
  bumped = [s for s,e in m.items() if e['updated'] == today and e['last_session'] == 'm3-f9-reformat']
  print('reformat session 中 updated 被改为 today 的卡数:', len(bumped))
  print('（预期 0：reformat 只改 frontmatter 字节，解析后 fm/body 不变 → 非实质 → 不 bump）')
  assert len(bumped) == 0, 'F5xF9 正交破坏：' + str(bumped) + ' 被误 bump'
  print('OK: updated 全部不变（content_hash 已同步字节变化）')
  "
  ```
  预期：`reformat session 中 updated 被改为 today 的卡数: 0`（reformat 非实质 → 不 bump；content_hash 因字节变而已同步）。

  人工抽检（可选）：`head -20 vault/wiki/concepts/retrieval-augmented-generation.md` 看 frontmatter 字段顺序是否符合 canonical（id → type → title → summary → aliases → tags → ...）。

- [ ] **Step 5：删除临时脚本**

  ```bash
  rm /e/AIProject/my-llm-wiki/vault/.scripts/_reformat_frontmatter.py
  ```

- [ ] **Step 6：验证闭环（按手册 §1.9）**

  1. 自验：Step 3 lint 0 新缺陷 + manifest 自洽；Step 4 正交不变式断言通过（bumped==0）。
  2. `/code-review`（effort=medium）：本 Task 主要 diff 在 wiki 卡（走 commit）+ 删临时脚本；review 重点核 commit_session 输出（9 卡 committed / 0 suspect / INDEX 含 summary / log 追加）+ 正交不变式（updated 不变）+ 临时脚本已删（不入 git）。
  3. 🔴🟡 → 修复 → 重跑确认清零。
  4. 🔵 minor → 入 backlog。
  5. 闭环判据：lint 0 新缺陷 + manifest 自洽 + 正交不变式通过 + 临时脚本已删。

- [ ] **Step 7：commit（vault 仓）**

  ```bash
  git -C vault add wiki/ .compile-manifest.json && git -C vault commit -m "feat(vault): F9 全量 reformat 9 卡 frontmatter（canonical 风格，走 commit_session；updated 不 bump · content_hash 同步）"
  ```

**验证门 T8：** lint 0 新缺陷 + manifest 自洽 + **正交不变式（reformat session 0 卡 updated 被 bump）** + 临时脚本已删 + INDEX 含 summary。
**风险：** 若 T7 round-trip 有漏（某字段值漂移）→ Step 4 正交断言会捕到（误 bump）→ 回 T7 修序列化器。这是 F5×F9 互相兜底的设计意图。

---

### Task 9：M3 模块回归（F5 + F9 退出门）

**Files:** 无（验收 + 测试计数 + 模块清单）。

- [ ] **Step 1：pytest 全绿 + 计数**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/ -v
  ```
  预期：全绿。计数 = M1 后基线 + F5（+10：3 重算 + 5 bump + 2 轮转）+ F9（+7 serialize）= +17。

- [ ] **Step 2：lint 全库（13 rule，M3 未加 rule）**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py
  ```
  预期：0 新缺陷（仅 `confidence_collapse` 统计警告）。

- [ ] **Step 3：契约一致性核对**

  ```bash
  cd /e/AIProject/my-llm-wiki
  grep -n "suspect 首交付总为" vault/.scripts/compile.py && echo "FAIL: 残留旧 docstring" || echo "OK: commit_session docstring 已更新"
  grep -n "_serialize_frontmatter" vault/.scripts/compile.py | head        # 预期 ≥2（定义 + 调用）
  grep -n "5.1 frontmatter 序列化规范" vault/wiki/SCHEMA.md                # 预期命中
  wc -l vault/AGENTS.md                                                    # 预期 <200（本模块未改）
  ```

- [ ] **Step 4：spec 版本确认（本模块不升 spec）**

  ```bash
  cd /e/AIProject/my-llm-wiki
  grep -n "^> 版本：v1.5" docs/superpowers/specs/2026-07-12-llm-wiki-design.md   # 预期仍 v1.5（M3 不升 spec）
  ```

- [ ] **Step 5：踩坑入册（若有）**

  若实施中遇新踩坑，追加入 [`docs/LEARNINGS.md`](../../LEARNINGS.md) Phase III 段（按 L<n> 编号）。若无，跳过。

- [ ] **Step 6：验证闭环（按手册 §1.9）**

  本 Task 为回归门（无代码 diff），`/code-review` 跳过。闭环判据 = Step 1 pytest 全绿 + Step 2 lint 0 新缺陷 + Step 3 契约一致 + Step 4 spec 版本正确。无 commit（无代码改动）；若 Step 5 补 LEARNINGS，则 commit 产品 repo：

  ```bash
  # 若 Step 5 补了 LEARNINGS：
  git add docs/LEARNINGS.md && git commit -m "docs(learnings): Phase III M3 踩坑追加"
  ```

**验证门 T9（M3 模块退出门）：**
- [ ] `pytest` 全绿（M1 后基线 + F5 +10 + F9 +7 = +17）。
- [ ] `lint` 全库：0 新缺陷（13 rule 不变）；9 卡 frontmatter 风格归一。
- [ ] `commit_session`：suspect 真判（重算校验）+ 实质变更才 bump updated + log >1000 行轮转。
- [ ] F5×F9 正交不变式：reformat session 0 卡 updated 被 bump（T8 Step 4 验过）。
- [ ] AGENTS.md <200 行（本模块未改）；SCHEMA §5.1/§12/§14 精化落盘。
- [ ] spec 版本仍 v1.5（本模块不升 spec）。
- [ ] manifest 自洽（9 卡 content_hash 同步 reformat 后字节）。

**风险：** 无新增。M3 全程改 `compile.py:commit_session` + 新增序列化器，触核心路径但 TDD 全覆盖（重算/bump/轮转/round-trip）+ F5×F9 互相兜底。

---

## 自审清单（落盘后填）

- [ ] **spec 覆盖**：F5（重算校验 = T3 / updated bump = T4 / log 轮转 = T5 / 回归 = T6）= spec §F5 三件套全覆盖；F9（序列化器 = T7 / 全量 reformat = T8）= spec §F9 两点（序列化器路径 + manifest 同步）全覆盖。F5 的规则源头（附录 C2 v1.3 / SCHEMA §14/§12 / AGENTS §1④/§5）已在契约层就绪，本 plan 只补实现 + SCHEMA 释义精化（T2）。F9 序列化器路径（手写 vs pyyaml）经 T1 step 0 评手写可行、不申请 pyyaml（守零依赖）。manifest 同步走 commit_session（T1 step 0 决策，T8 实现）。**无 spec 遗漏项**。
- [ ] **占位扫描**：无 TBD / TODO / 空 code 块。每 Task 的 TDD 测试代码 + 实现代码 verbatim 给出（含 `_serialize_frontmatter` 全函数、`_has_substantive_change` 全函数、`_rotate_log_if_needed` 全函数、reformat 脚本全文）。既有 6 个假 hash 测试的修正（T3 Step 4）逐个给 old→new（含 staging/journal 顺序约束 + hash capture）。序列化字段类型清单（T1）+ 引号策略 + canonical 字段顺序全列入文。
- [ ] **类型一致**：`_serialize_frontmatter(fm: dict) -> str` / `_has_substantive_change(old_text: str, new_text: str) -> bool` / `_bump_updated_inplace(staging_path: Path) -> None` / `_rotate_log_if_needed(log_path: Path) -> None` / `_parse_card_text(text: str) -> tuple[dict, str]` 签名贯穿 T3–T8 一致；`CommitResult` 字段 `committed/skipped/suspect` 不变；`manifest[slug]` 字段 `content_hash`（T4 改用 `final_hash`）/ `updated`（T4 改用 `updated_val`）一致；`_FM_FIELD_ORDER` / `_FM_SCALAR_QUOTE_PREFIXES` 仅在 F9 区段定义一次。`_staging_hash`/`_hl`/`_dt` helper 在 test_compile.py 顶部定义供 T3/T4/T5 测试复用。
- [ ] **契约纪律**：T2 SCHEMA 精化（§5/§12/§14）先于 T3+ 代码；本模块无 spec 改动（规则已在 spec 附录 C2/C7 落定）；AGENTS.md 不改（规则已在 §1④/§5/§2）。**先 spec 后 SCHEMA/AGENTS 后代码** 守住。
- [ ] **双仓 commit**：产品 repo（本 plan / LEARNINGS T9 Step 5）用 `git add`；vault（T2 SCHEMA / T3–T8 compile.py+test+卡）用 `git -C vault`；F9 reformat 改卡走 `compile.py --commit`（T8）。
- [ ] **R2 行数**：AGENTS.md 本模块不改（~154 行，<200 自动维持）。
- [ ] **lint rule 序**：M3 不加 lint rule（13 rule 不变，M1 后基线）。
- [ ] **F5×F9 正交不变式**：T8 Step 4 显式断言 reformat session 0 卡 updated 被 bump（F5 bump 判 reformat 非实质）—— 互相兜底，防 T7 round-trip 漏。

---

*计划结束。下一步：用户复审本文档（重点 T1 step 0 三项决策 + T3 既有测试修正清单 + F5×F9 正交不变式）→ 确认后由用户对实施时机发话（本次止于 M3 计划，不动任何实施动作）。M3 交付后，按推荐序 M3→M2→M4→M5 推进后续模块 plan。*
