# Phase III · M1 内容展现（INDEX summary + topic 三区）实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: 用 `superpowers:subagent-driven-development`（推荐，每 Task 派新 subagent + 两段评审）或 `superpowers:executing-plans`（批量 + checkpoint）按 Task 逐个实施。步骤用 `- [ ]` 勾选跟踪。**触碰 wiki 卡的 Task（T6/T11）必须走 `compile.py --commit`（AGENTS §3），不得手改 `wiki/` 卡。**

**来源 spec：** [`../specs/2026-07-13-phase-iii-backlog.md`](../specs/2026-07-13-phase-iii-backlog.md) §F1（topic 三区）+ §F2（INDEX summary）。F1/F2 经 brainstorm，规格完整。

**Goal:** 给 INDEX.md 每条加 `summary` 摘要列（Agent 检索入口自包含）+ 把 topic 枢纽页从两区固化成三区（静态列表 / Dataview TABLE / 核心导读嵌入），并用两条新 lint 规则（`summary` / `topic_structure`）兜底结构完整性。

**Architecture:** 协议 + 模板 + lint 三层落地，**不改 compile.py 的编译逻辑**（只改 `regen_index` 拼接 + 加两条 lint rule）。F2 先（`summary` 是更基础的 frontmatter 契约，F1 topic 定位句从它派生）→ F1 后。lint rule 序：`summary`=12、`topic_structure`=13。

**Tech Stack:** Python 3（runtime 零依赖，stdlib 优先）+ pytest（dev 依赖）+ Obsidian（+ Dataview）。卡 frontmatter 极简 YAML（`parse_card` 已覆盖所需子集）。

---

## 全局约束

下列为项目级硬约束，每个 Task 隐含包含（引用时只标 §X / 文件，不复述）：

- **语言中文**（根 `CLAUDE.md` 铁律）；代码 / 标识符 / 专有名词（RAG、slug、frontmatter 字段名 `summary`/`tag-of`、`.scripts/lint.py` 等）保留英文。
- **spec 是唯一真相源（当前 v1.4）**：本计划 Task 1 把 spec 升 **v1.5**（加 `summary` 定性）。F1 所需的 §5.5 topic 三区定性已**前置落盘**（v1.4 增订，见 [`../../LEARNINGS.md`](../../LEARNINGS.md)）—— 故本计划**不改 spec §5.5**，F1 从 SCHEMA §6.4 起。
- **契约纪律（铁律）**：契约变更「**先 spec 后 SCHEMA/AGENTS**」。故 Task 序固定：spec(T1) → SCHEMA(T2/T8) → AGENTS(T3/T9) → lint/compile 代码(T4/T5/T10) → 卡跟进(T6/T11)。
- **双仓 commit 规约**（cwd = 产品 repo 根 `my-llm-wiki/`）：
  - 产品 repo（`docs/` design spec + 本 plan）：`git add <path> && git commit -m "..."`
  - vault repo（`vault/AGENTS.md` / `vault/wiki/SCHEMA.md` / `vault/.scripts/*` / vault 卡）：`git -C vault add <path> && git -C vault commit -m "..."`
- **改 wiki 卡走 `compile.py --commit`**（AGENTS §3）：卡改写到 `.scripts/.staging/<slug>.md` + 写 session journal + `python .scripts/compile.py --commit <sid>` 落盘，**不手改 `wiki/`**；commit 后再 `git -C vault` 提交。
- **AGENTS.md <200 行（R2）**：当前 136 行，余量 ~64 行；T3/T9 各加一段，须精炼。
- **跨文档引用规约**：双标「spec §X / SCHEMA §Y」（如孤儿规则 = spec §7 / SCHEMA §10.2）。
- **9 张卡全 `origin=manual`、`raw_hashes={}`**（Phase II 经 `--sync` 注册，已验 `.compile-manifest.json`）→ retro-fit 走 `--commit` 时 journal `raw` 字段填 `null`，**无降级风险**（本就是 manual）。

---

## 文件结构（落点清单）

| 路径 | 创建/修改 Task | 仓 | 责任 |
|------|-----------|:---:|------|
| `docs/superpowers/specs/2026-07-12-llm-wiki-design.md` | T1（改） | 产品 | frontmatter 加 `summary` 定性 + INDEX 含 summary；升 v1.5 |
| `vault/wiki/SCHEMA.md` | T2（改：summary）/ T8（改：§6.4 三区） | vault | 卡片契约真相源 |
| `vault/AGENTS.md` | T3（改：summary 约定）/ T9（改：§2.5） | vault | 编译器协议 |
| `vault/.scripts/lint.py` | T4（`summary`）/ T10（`topic_structure`） | vault | 结构层 lint（11→13 rule） |
| `vault/.scripts/test_lint.py` | T4 / T10 | vault | lint TDD 测试 |
| `vault/.scripts/compile.py` | T5（`regen_index` 拼 summary） | vault | INDEX 机械重组 |
| `vault/.scripts/test_compile.py` | T5 | vault | compile TDD 测试 |
| `vault/wiki/{concepts,entities,sources,topics,comparisons,howtos,decisions,queries}/*.md`（9 卡） | T6（加 summary） | vault | retro-fit 现有卡 |
| `vault/wiki/topics/domain-ai-rag.md` | T11（区③补全） | vault | topic 跟进三区 |
| `vault/wiki/INDEX.md` | T6 / T11 自动重生（`commit_session` regen） | vault | INDEX 含 summary 列 |

**lint rule 枚举演进**：现 11 rule → T4 加 `summary`（=12）→ T10 加 `topic_structure`（=13）。`run_lint` 逐卡循环注册，rule 名为字符串（无数字枚举常量），"序号"指文档/清单计数。

---

## Task 序列（依赖序）

**F2 阶段（summary）**：T1 → T2 → T3 → T4 → T5 → T6 → T7
**F1 阶段（topic 三区）**：T8 → T9 → T10 → T11 → T12

依赖链内严格顺序（契约纪律 + lint 序号 + retro-fit 复用）；两阶段间 T7 回归过才进 T8。

---

### Task 1：design spec 升 v1.5（summary 定性）

**Files:**
- Modify: `docs/superpowers/specs/2026-07-12-llm-wiki-design.md`（frontmatter 字段定义处 + INDEX 相关段落 + 顶部版本/修订记录）

**Interfaces:**
- Consumes: spec F2 §1（要加的定性已敲定）
- Produces: spec v1.5 —— 后续 T2 SCHEMA / T3 AGENTS 的上位契约依据

- [ ] **Step 1：定位 spec 的 frontmatter 字段定义 + INDEX 段**

读 `docs/superpowers/specs/2026-07-12-llm-wiki-design.md`，定位：① 卡片契约 frontmatter 通用字段定义处（§6 卡片契约，`id/type/title/aliases/tags/...` 字段表）② `INDEX.md` 格式相关段落（描述 INDEX 条目 = `slug+title+status` 处）③ 文档顶部版本号 + 修订记录区。

- [ ] **Step 2：frontmatter 字段定义处加 `summary` 定性**

在 frontmatter 通用字段定义（字段表或字段列表）中，紧邻 `title` 字段加一行 `summary`：

```
summary: <一句话摘要，必填，纯文本不含 [[ ]]，≤60 字符（中英文均按字符计）；概括本卡核心；lint 不查长度阈值，靠约定>
```

并在该字段定义区补一句定性：「`summary` 是语义摘要唯一源——topic 枢纽页成员定位句从它派生；INDEX 每条内联 summary 服务 Agent 检索入口自包含。」

- [ ] **Step 3：INDEX 相关段落补「每条含 summary」**

在 INDEX 格式段落（条目 = `slug+title+status` 处）补：「每条 INDEX 内联 `summary`：`- slug — title (status) — summary`，纯文本、不含 `[[]]`（避孤儿规则 SCHEMA §10.2），Agent 一行解析、检索入口自包含。」

- [ ] **Step 4：顶部版本号升 v1.4 → v1.5 + 修订记录加一行**

spec 顶部版本标记升 `v1.5`；修订记录区追加：「v1.5（2026-07-13）：frontmatter 加 `summary`（必填、纯文本、≤60 字、唯一源）+ INDEX 每条内联 summary（Phase III · M1 · F2）。」

- [ ] **Step 5：验证**

```bash
grep -n "summary" docs/superpowers/specs/2026-07-12-llm-wiki-design.md | head    # 预期 ≥3 处命中（字段定义 + INDEX 段 + 修订记录）
grep -n "v1.5" docs/superpowers/specs/2026-07-12-llm-wiki-design.md | head       # 预期版本号 + 修订记录命中
```

- [ ] **Step 6：commit（产品 repo）**

```bash
git add docs/superpowers/specs/2026-07-12-llm-wiki-design.md && git commit -m "docs(spec): 升 v1.5 — frontmatter 加 summary 定性 + INDEX 内联 summary（F2）"
```

**验证门 T1：** grep 命中 summary ≥3 处 + v1.5 命中；定性文本与 spec F2 §1 一致。
**风险：** 无。

---

### Task 2：SCHEMA.md 加 `summary`（卡片契约·主战场）

**Files:**
- Modify: `vault/wiki/SCHEMA.md`（§5 字段总览表 + §5 通用模板示例 + §6.1–§6.8 八 type 模板 + §11 INDEX 格式 + §16 附录 C1-a 行）

**Interfaces:**
- Consumes: T1 spec v1.5（summary 定性）
- Produces: SCHEMA `summary` 字段定义 + INDEX 新格式 —— T3 AGENTS / T4 lint / T5 compile / T6 retro-fit 的契约依据

- [ ] **Step 1：§5 字段总览表加 `summary` 行**

在 `vault/wiki/SCHEMA.md` §5 的「字段总览」表格中，`title` 行之后插一行（位置紧邻 title，因 summary 是 title 的语义扩展）：

找到（§5 字段总览表，`title` 行）：
```
| `title` | 是 | string | 人类可读标题（可中文） |
```
改为（其下加 `summary` 行）：
```
| `title` | 是 | string | 人类可读标题（可中文） |
| `summary` | 是 | string | 一句话摘要；纯文本**不含 `[[ ]]`**；≤60 字符；概括本卡核心；topic 枢纽定位句的唯一源（F2） |
```

- [ ] **Step 2：§5 通用模板示例加 `summary` 行**

在 §5 通用模板代码块（`title: 编译时 RAG` 行之后）加 `summary` 行。找到：
```
title: 编译时 RAG
aliases: [Compile-Time RAG, 编译期RAG, ctrag]
```
改为：
```
title: 编译时 RAG
summary: 用 LLM 当编译器，把原始文档一次性编译成结构化双链知识卡，查询时只读 wiki
aliases: [Compile-Time RAG, 编译期RAG, ctrag]
```

- [ ] **Step 3：§6.1–§6.8 八个 type 模板各加 `summary` 行**

逐个 type 模板，在 `title:` 行之后、专属字段之前，加一行示例 `summary`。各 type 示例 summary（≤60 字、纯文本）：

| type | 模板 slug | 示例 summary |
|---|---|---|
| 6.1 concept | compile-time-rag | `用 LLM 当编译器，把文档一次性编译成双链知识卡，查询只读 wiki` |
| 6.2 entity | karpathy | `Andrej Karpathy：深度学习工程师，编译时 RAG 概念的提出者` |
| 6.3 source | karpathy-compile-time-rag-gist | `Karpathy 编译时 RAG gist 原文的摘要卡（反向链到 raw）` |
| 6.4 topic | domain-ai-rag | `domain/ai/rag 枢纽页，聚合该 tag 下全部成员卡` |
| 6.5 comparison | compile-time-rag-vs-runtime-rag | `对比编译时 RAG 与运行时向量 RAG 的成本/延迟/适用场景` |
| 6.6 howto | ingest-web-page | `把网页 ingest 成知识卡的操作步骤指南` |
| 6.7 decision | choose-compile-time-rag | `决策记录：采用编译时 RAG 而非运行时向量 RAG` |
| 6.8 query | what-is-compile-time-rag | `FAQ：什么是编译时 RAG，与运行时 RAG 有何区别` |

示例：§6.1 concept 模板找到：
```
title: 编译时 RAG
aliases: [Compile-Time RAG, 编译期RAG, ctrag]
```
改为：
```
title: 编译时 RAG
summary: 用 LLM 当编译器，把文档一次性编译成双链知识卡，查询只读 wiki
aliases: [Compile-Time RAG, 编译期RAG, ctrag]
```
其余 7 个 type 模板同法（在 `title:` 后插对应 `summary:` 行）。**注意 §6.4 topic 模板**：本 Task 只加 `summary` 行；其 body 三区重写在 T8 做（本 Task 不动 §6.4 body）。

- [ ] **Step 4：§11 INDEX 格式更新（条目加 summary + 示例）**

§11「格式规则」第 2 条 + 示例骨架都要改。找到第 2 条：
```
2. 每条目 = `slug + title + status`（+ 可选 `confidence` / `tags`）。
```
改为：
```
2. 每条目 = `slug + title + status + summary`（summary 必填，内联一行；纯文本不用 `[[ ]]`）。
```

找到 §11 示例骨架（concept 组两条）：
```
## concept
- compile-time-rag | 编译时 RAG | stable | high
- runtime-rag | 运行时 RAG | stable | high
```
改为（每条加 summary；用 `—` 分隔与 `regen_index` 实际输出对齐）：
```
## concept
- compile-time-rag — 编译时 RAG (stable) — 用 LLM 当编译器，把文档一次性编译成双链知识卡
- runtime-rag — 运行时 RAG (stable) — 查询时用向量检索实时取片段喂给生成器
```

- [ ] **Step 5：§16 附录 C 矩阵 C1-a 行更新**

找到 §16 矩阵 C1-a 行：
```
| **C1-a** INDEX.md 格式 | 附录 C1 | §11 | 按 type 分组；条目 = `slug+title+status(+confidence/tags)`；**纯文本不用 `[[ ]]`**；`<!-- human-notes:start -->…<!-- human-notes:end -->` 标记对 |
```
改为：
```
| **C1-a** INDEX.md 格式 | 附录 C1 | §11 | 按 type 分组；条目 = `slug+title+status+summary`（summary 必填、纯文本不用 `[[ ]]`）；`<!-- human-notes:start -->…<!-- human-notes:end -->` 标记对 |
```

- [ ] **Step 6：验证**

```bash
grep -n "summary" vault/wiki/SCHEMA.md | wc -l    # 预期 ≥12（字段表1 + 模板9 + §11 两处 + 矩阵1）
grep -n "slug+title+status+summary" vault/wiki/SCHEMA.md   # 预期 §11 + 矩阵命中
```

- [ ] **Step 7：commit（vault 仓）**

```bash
git -C vault add wiki/SCHEMA.md && git -C vault commit -m "docs(schema): frontmatter 加 summary（§5 字段+§6 八模板+§11 INDEX+附录 C1-a）（F2）"
```

**验证门 T2：** grep summary ≥12 处；§11 + 矩阵条目格式含 summary；八模板各一行。
**风险：** 无（纯文档）。

---

### Task 3：AGENTS.md 加 summary 编卡约定

**Files:**
- Modify: `vault/AGENTS.md`（§2 选卡启发式之后，或 §1 编译工作流内编卡处，加 summary 约定）

**Interfaces:**
- Consumes: T2 SCHEMA summary 字段定义
- Produces: AGENTS 编卡协议约束（agent 编译时写 summary）

- [ ] **Step 1：在 AGENTS.md 加 summary 编卡约定**

在 `vault/AGENTS.md` §2「选卡启发式」末尾（§3 之前）加一小段（精炼，守 <200 行）：

```markdown
## 2.5 编卡写 summary（SCHEMA §5）

每张卡 frontmatter 写 `summary`：一句话（≤60 字）、纯文本**不含 `[[ ]]`**、概括本卡核心。`summary` 是语义摘要**唯一源**——topic 枢纽页（§2.6）成员定位句从它派生，不另写。缺 `summary` 由 lint `missing_frontmatter` 报；含双链由 lint `summary` 报。
```

> 注：本段同时为 T9 的 §2.6 topic 约定留引用钩子（"topic 枢纽页 §2.6"）；T9 落 §2.6 时本段已有指向。

- [ ] **Step 2：验证行数（R2）**

```bash
wc -l vault/AGENTS.md    # 预期 <200（当前 136 + 本段 ~6 行 ≈ 142）
```

- [ ] **Step 3：commit（vault 仓）**

```bash
git -C vault add AGENTS.md && git -C vault commit -m "docs(agents): 加 §2.5 编卡写 summary 约定（F2）"
```

**验证门 T3：** `wc -l` <200；含 summary 约定段。
**风险：** R2（<200 行）—— Step 2 自检。

---

### Task 4：lint.py `summary` 规则（TDD · rule=12）

**Files:**
- Modify: `vault/.scripts/lint.py`（`_REQUIRED_FIELDS` 加 summary + 新增 `_check_summary` + `run_lint` 注册）
- Test: `vault/.scripts/test_lint.py`（加 summary 测试 + 更新 `_FM_TEMPLATE`/`_fm` helper）

**Interfaces:**
- Consumes: T2 SCHEMA summary 字段（必填、禁双链）；`lint.py:_WIKILINK_RE`（已存在，复用）
- Produces: lint rule `summary`（has_wikilink 检测）；`_REQUIRED_FIELDS` 含 `summary`（缺 summary 由 `missing_frontmatter` 统一查，免双报）

- [ ] **Step 1：写失败测试（RED）**

在 `vault/.scripts/test_lint.py` 末尾加：

```python
# ============================================================================
# Phase III · M1 · F2 — summary 规则（has_wikilink 检测）
# ============================================================================

def test_lint_summary_wikilink_reported(tmp_path):
    """summary 含 [[ ]] → 报 summary（warning）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    fm = _fm("sumbad") + '\nsummary: "见 [[retrieval-augmented-generation]]"'
    _write_card(v, "concepts", "sumbad", fm, "# s\n")
    findings = run_lint(str(tmp_path / "vault"))
    assert any(f["rule"] == "summary" and f["slug"] == "sumbad" for f in findings)


def test_lint_summary_clean_not_reported(tmp_path):
    """summary 纯文本不含双链 → 不报 summary。"""
    v = _setup_lint_vault(tmp_path / "vault")
    fm = _fm("sumgood") + '\nsummary: 把检索与生成耦合的范式'
    _write_card(v, "concepts", "sumgood", fm, "# s\n")
    findings = run_lint(str(tmp_path / "vault"))
    assert all(f["rule"] != "summary" for f in findings)
```

- [ ] **Step 2：跑测试，确认失败**

```bash
cd vault && python -m pytest .scripts/test_lint.py::test_lint_summary_wikilink_reported .scripts/test_lint.py::test_lint_summary_clean_not_reported -v
```
预期：FAIL（`summary` rule 尚未实现 → 含双链卡不报 summary；同时 `_fm` 未含 summary → 可能触发 `missing_frontmatter`，但本断言针对 `summary` rule，仍 FAIL）。

- [ ] **Step 3：更新 `_FM_TEMPLATE` / `_fm` helper（让现有 fixture 卡合规）**

`summary` 进 `_REQUIRED_FIELDS` 后，所有用 `_fm()` 的卡若不含 summary 会报 `missing_frontmatter`。更新 helper 给 summary 默认值。找到 `test_lint.py` 的 `_FM_TEMPLATE`：

```python
_FM_TEMPLATE = (
    "id: {slug}\n"
    "type: {type}\n"
    "title: {title}\n"
    "aliases: []\n"
    "tags: [{tags}]\n"
    "status: {status}\n"
    "confidence: {confidence}\n"
    "created: 2026-07-13\n"
    "updated: {updated}\n"
    'hash: ""'
)
```
改为（`title` 后加 `summary` 行 + format 占位）：
```python
_FM_TEMPLATE = (
    "id: {slug}\n"
    "type: {type}\n"
    "title: {title}\n"
    "summary: {summary}\n"
    "aliases: []\n"
    "tags: [{tags}]\n"
    "status: {status}\n"
    "confidence: {confidence}\n"
    "created: 2026-07-13\n"
    "updated: {updated}\n"
    'hash: ""'
)
```

找到 `_fm` 函数：
```python
def _fm(slug, type="concept", tags="domain/x", status="stable",
        confidence="high", updated="2026-07-13", title=None):
    """生成完整通用 frontmatter 文本（9 必填字段齐）。"""
    return _FM_TEMPLATE.format(
        slug=slug, type=type, title=title or slug, tags=tags,
        status=status, confidence=confidence, updated=updated,
    )
```
改为（加 summary 参数，默认纯文本摘要）：
```python
def _fm(slug, type="concept", tags="domain/x", status="stable",
        confidence="high", updated="2026-07-13", title=None, summary="测试摘要"):
    """生成完整通用 frontmatter 文本（含 summary 共 10 必填字段齐）。"""
    return _FM_TEMPLATE.format(
        slug=slug, type=type, title=title or slug, tags=tags,
        status=status, confidence=confidence, updated=updated,
        summary=summary,
    )
```

- [ ] **Step 4：实现 `_check_summary` + `_REQUIRED_FIELDS` 加 summary + `run_lint` 注册（GREEN）**

在 `vault/.scripts/lint.py`：

(1) `_REQUIRED_FIELDS` 加 `"summary"`。找到：
```python
_REQUIRED_FIELDS = ("id", "type", "title", "aliases", "tags",
                    "status", "confidence", "created", "updated", "hash")
```
改为：
```python
_REQUIRED_FIELDS = ("id", "type", "title", "summary", "aliases", "tags",
                    "status", "confidence", "created", "updated", "hash")
```

(2) 新增 `_check_summary`（紧邻 `_check_missing_frontmatter` 之后）：
```python
def _check_summary(c, findings):
    """summary：summary 含 [[ ]] → has_wikilink（warning）。
    缺 summary 由 missing_frontmatter 统一查（summary 已入 _REQUIRED_FIELDS，免双报）。"""
    fm = c["fm"]
    if not fm:
        return
    summary = fm.get("summary")
    if isinstance(summary, str) and _WIKILINK_RE.search(summary):
        findings.append({"rule": "summary", "slug": c["slug"],
                         "severity": "warning",
                         "msg": "summary 含双链 [[ ]]（破坏 INDEX 纯文本孤儿规则 §10.2）"})
```

(3) `run_lint` 逐卡循环注册。找到逐卡循环：
```python
    for c in cards:
        _check_missing_frontmatter(c, findings)
        _check_orphan(c, inbound, findings)
        _check_broken_link(c, slugs, alias_to_slug, findings)
        _check_conflicts(c, slugs, findings)
        _check_stale(c, config, findings)
```
改为（加 `_check_summary`）：
```python
    for c in cards:
        _check_missing_frontmatter(c, findings)
        _check_summary(c, findings)
        _check_orphan(c, inbound, findings)
        _check_broken_link(c, slugs, alias_to_slug, findings)
        _check_conflicts(c, slugs, findings)
        _check_stale(c, config, findings)
```

(4) 更新 lint.py 顶部 docstring 的「检查清单（11 rule …）」计数：`11 rule` → `12 rule`，并在清单末尾追加 `- summary（summary 含 [[ ]] 双链；缺 summary 由 missing_frontmatter 查）`。

- [ ] **Step 5：跑测试通过（GREEN）**

```bash
cd vault && python -m pytest .scripts/test_lint.py -v
```
预期：PASS（含新加的 2 个 summary 测试 + 全部既有测试仍绿——`_fm` 已含 summary 默认值，现有卡合规）。

- [ ] **Step 6：commit（vault 仓）**

```bash
git -C vault add .scripts/lint.py .scripts/test_lint.py && git -C vault commit -m "feat(lint): summary 规则（has_wikilink，rule=12）+ _fm helper 含 summary（F2）"
```

**验证门 T4：** summary 2 测试 PASS + 既有 lint 测试全绿（`_fm` 更新无回归）。
**风险：** `_REQUIRED_FIELDS` 加 summary 会让缺 summary 的卡报 `missing_frontmatter`——Step 3 更新 `_fm` 已让 fixture 合规；真实 9 卡的 summary 在 T6 retro-fit 补。

---

### Task 5：compile.py `regen_index` 拼 summary（TDD）

**Files:**
- Modify: `vault/.scripts/compile.py`（`regen_index`：entries 加 summary + 拼接）
- Test: `vault/.scripts/test_compile.py`（加 regen_index summary 测试）

**Interfaces:**
- Consumes: T2 SCHEMA §11 新格式（条目含 summary）；`parse_card`（已解析 summary 字段）
- Produces: `regen_index` 输出每条含 `— {summary}` 后缀

- [ ] **Step 1：写失败测试（RED）**

在 `vault/.scripts/test_compile.py` 的 T5c regen_index 区段末尾加：

```python
def test_index_regen_includes_summary(tmp_path):
    """F2：regen_index 每条拼接 summary（有 summary 时追加 — {summary}）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "alpha",
                "id: alpha\ntype: concept\ntitle: Alpha\nsummary: 一句话摘要\nstatus: stable\n",
                "# Alpha\n")
    new = regen_index(str(v), "")
    assert "一句话摘要" in new
    # 格式：- alpha — Alpha (stable) — 一句话摘要
    assert "- alpha — Alpha (stable) — 一句话摘要" in new


def test_index_regen_omits_summary_when_absent(tmp_path):
    """F2：卡缺 summary 时条目不追加 — 后缀（防御；必填后此分支极少触发）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "beta",
                "id: beta\ntype: concept\ntitle: Beta\nstatus: stable\n", "# Beta\n")
    new = regen_index(str(v), "")
    assert "- beta — Beta (stable)" in new      # 无 summary 后缀
    assert "- beta — Beta (stable) —" not in new  # 不留尾随分隔符
```

- [ ] **Step 2：跑测试，确认失败**

```bash
cd vault && python -m pytest .scripts/test_compile.py::test_index_regen_includes_summary .scripts/test_compile.py::test_index_regen_omits_summary_when_absent -v
```
预期：FAIL（`regen_index` 当前只拼 `- {slug} — {title} ({status})`，不含 summary）。

- [ ] **Step 3：实现 regen_index 拼 summary（GREEN）**

在 `vault/.scripts/compile.py` 的 `regen_index` 内：

(1) entries 构造加 summary。找到：
```python
                slug = card.stem
                title = fm.get("title") or slug
                status = fm.get("status") or "?"  # 缺失/空 → "?"（避免空括号 "()"，A12）
                entries.append((slug, title, status))
```
改为：
```python
                slug = card.stem
                title = fm.get("title") or slug
                status = fm.get("status") or "?"  # 缺失/空 → "?"（避免空括号 "()"，A12）
                summary = fm.get("summary") or ""
                entries.append((slug, title, status, summary))
```

(2) 输出拼接加 summary。找到：
```python
        if entries:
            for slug, title, status in entries:
                out.append(f"- {slug} — {title} ({status})")
```
改为：
```python
        if entries:
            for slug, title, status, summary in entries:
                line = f"- {slug} — {title} ({status})"
                if summary:
                    line += f" — {summary}"
                out.append(line)
```

> 注：`entries.sort(key=lambda e: e[0])`（按 slug）不受 4-tuple 影响，保持不变。

- [ ] **Step 4：跑测试通过（GREEN）**

```bash
cd vault && python -m pytest .scripts/test_compile.py -v
```
预期：PASS（含 2 个新 summary 测试 + 既有 regen_index 测试；既有测试卡的 frontmatter 多无 summary → 条目无后缀，断言 `"alpha" in new` 等仍成立）。

- [ ] **Step 5：commit（vault 仓）**

```bash
git -C vault add .scripts/compile.py .scripts/test_compile.py && git -C vault commit -m "feat(compile): regen_index 每条拼接 summary（F2）"
```

**验证门 T5：** regen_index 2 测试 PASS + 既有 compile 测试全绿。
**风险：** 无。

---

### Task 6：9 卡 retro-fit `summary`（staging→commit）

**Files:**
- Modify: 9 张 wiki 卡 frontmatter（走 staging→journal→commit，不手改 wiki/）
  - `concepts/retrieval-augmented-generation.md`
  - `entities/lewis-rag-2020-paper.md`
  - `sources/anthropic-contextual-retrieval.md`
  - `sources/lewis-rag-2020.md`
  - `topics/domain-ai-rag.md`（本 Task 只加 summary；body 三区留 T11）
  - `comparisons/compile-time-rag-vs-runtime-rag.md`
  - `howtos/semantic-search-with-sentence-transformers.md`
  - `decisions/decision-compile-time-rag-for-knowledge-base.md`
  - `queries/is-rag-the-future-of-llms.md`

**Interfaces:**
- Consumes: T4 lint（`summary` 必填，否则报 `missing_frontmatter`）；T5 `regen_index`（commit 时自动重生 INDEX 含 summary）；9 卡全 `origin=manual`（manifest 已验）
- Produces: 9 卡 frontmatter 各含一句 summary + INDEX 重生含 summary 列

- [ ] **Step 1：写一次性 retro-fit 脚本（临时，跑完即弃，不入库）**

在 `vault/` 下创建临时脚本 `vault/.scripts/_retrofit_summary.py`（**注意：`.scripts/` 下以 `_` 开头的临时文件，跑完删除，不入 git**）：

```python
"""一次性 retro-fit 脚本（M1 · F2 · T6）：给 9 张卡 frontmatter 加 summary，
走 staging→journal→commit。跑完即弃，不入库。cwd = vault 根。"""
import hashlib
import json
from pathlib import Path

ROOT = Path(".")
TYPE_DIR = {"concept": "concepts", "entity": "entities", "source": "sources",
            "topic": "topics", "comparison": "comparisons", "howto": "howtos",
            "decision": "decisions", "query": "queries"}

# 9 卡 summary（基于卡 title + 主题推断；≤60 字、纯文本、不含 [[ ]]）。
# 执行者：读每张卡正文核对，若与卡实际核心有偏差则微调此 dict 后重跑。
SUMMARIES = {
    "retrieval-augmented-generation": "把检索与生成耦合，先用检索器取相关片段再喂给生成器",
    "lewis-rag-2020": "RAG 奠基论文，提出检索+生成的端到端联合训练框架",
    "anthropic-contextual-retrieval": "Anthropic Contextual Retrieval，为每个片段补上下文前缀降低检索失败率",
    "lewis-rag-2020-paper": "Lewis 2020 RAG 论文的实体面，被多卡引用时使用，摘要见 source 卡",
    "domain-ai-rag": "domain/ai/rag 枢纽页，聚合 RAG 的概念、源头、对比、决策与辩论",
    "compile-time-rag-vs-runtime-rag": "对比编译时 RAG 与运行时向量 RAG 的成本、延迟与适用场景",
    "semantic-search-with-sentence-transformers": "用 sentence-transformers 做 embeddings 语义搜索的操作指南",
    "decision-compile-time-rag-for-knowledge-base": "决策记录，个人知识库采用编译时 RAG 而非运行时向量 RAG",
    "is-rag-the-future-of-llms": "RAG 是否是 LLM 的未来，大 context window 时代 RAG 的价值辩论",
}

manifest = json.loads((ROOT / ".compile-manifest.json").read_text(encoding="utf-8"))
staging = ROOT / ".scripts" / ".staging"
staging.mkdir(parents=True, exist_ok=True)
session_dir = ROOT / ".scripts" / ".session"
session_dir.mkdir(parents=True, exist_ok=True)
SID = "m1-summary-retrofit"
journal = session_dir / f"{SID}.jsonl"
journal_lines = []

for slug, summ in SUMMARIES.items():
    ctype = manifest[slug]["type"]
    src = ROOT / "wiki" / TYPE_DIR[ctype] / f"{slug}.md"
    text = src.read_text(encoding="utf-8")
    assert "\nsummary:" not in text, f"{slug} 已含 summary，跳过或手工核对"

    # 在 frontmatter 的 title 行之后插 summary 行（frontmatter = 首对 --- 之间）
    lines = text.split("\n")
    # 定位闭合 ---（第二个独占 ---）
    close_idx, seen_open = None, False
    for i, ln in enumerate(lines):
        if ln.strip() == "---":
            if not seen_open:
                seen_open = True
            else:
                close_idx = i
                break
    assert close_idx is not None, f"{slug} frontmatter 无闭合 ---"
    # 在 frontmatter 内找 title 行，其后插 summary
    insert_at = None
    for i in range(0, close_idx):
        if lines[i].startswith("title:"):
            insert_at = i + 1
            break
    assert insert_at is not None, f"{slug} frontmatter 无 title 行"
    lines.insert(insert_at, f"summary: {summ}")
    new_text = "\n".join(lines)

    stg = staging / f"{slug}.md"
    stg.write_text(new_text, encoding="utf-8")
    new_hash = hashlib.sha256(new_text.encode("utf-8")).hexdigest()
    journal_lines.append(json.dumps({
        "card": slug, "action": "updated",
        "baseline_content_hash": manifest[slug]["content_hash"],
        "new_content_hash": new_hash, "raw": None,       # manual 卡，raw 留 null
        "tokens": 0, "model": "retrofit-summary",
    }, ensure_ascii=False))

journal.write_text("\n".join(journal_lines) + "\n", encoding="utf-8")
print(f"已写 staging {len(SUMMARIES)} 卡 + journal {journal.name}")
print(f"下一步: python .scripts/compile.py --commit {SID}")
```

- [ ] **Step 2：读 9 卡正文核对 summary（语义校对）**

逐张打开 9 卡，核对 `SUMMARIES` dict 里每条 summary 是否概括该卡核心（原则：≤60 字、纯文本、无双链）。若有偏差，**改 `SUMMARIES` dict 后重跑 Step 3**。这一步保证 summary 准确（lint 不查准确性，靠人工）。

- [ ] **Step 3：跑 retro-fit 脚本 + commit**

```bash
cd vault && python .scripts/_retrofit_summary.py
python .scripts/compile.py --commit m1-summary-retrofit
```
预期输出：commit 结果 `committed` 含 9 卡、`skipped`/`suspect` 空；INDEX.md 重生（每条含 summary）；log.md 追加一条 session 记录。

- [ ] **Step 4：验证（lint 0 新缺陷 + INDEX 含 summary）**

```bash
cd vault && python .scripts/lint.py
```
预期：9 卡全过 `summary`（无 has_wikilink）+ 无 `missing_frontmatter`（summary 已补）；仅原有 `confidence_collapse` 统计警告（6/7 stable≈86% high，SCHEMA §7.4 预期项，非卡缺陷）。

```bash
grep -c " — " vault/wiki/INDEX.md    # 预期 9（每条含 " — {summary}"；不含组标题行）
head -8 vault/wiki/INDEX.md          # 人工核：每条格式 "- slug — title (status) — summary"
```

- [ ] **Step 5：删除临时脚本**

```bash
rm vault/.scripts/_retrofit_summary.py    # 临时脚本，不入库
```

- [ ] **Step 6：commit（vault 仓）**

```bash
git -C vault add wiki/ .compile-manifest.json && git -C vault commit -m "feat(vault): 9 卡 retro-fit summary + INDEX 重生（F2）"
```

**验证门 T6：** lint 全库 0 新缺陷（仅 `confidence_collapse`）；INDEX 每条含 summary；9 卡 frontmatter 各一句 summary；临时脚本已删。
**风险：** summary 准确性靠 Step 2 人工核（lint 不查）；9 卡全 manual → journal `raw=null` 无降级（已验 manifest）。

---

### Task 7：F2 阶段回归

**Files:** 无（验收 + 测试计数更新）

- [ ] **Step 1：pytest 全绿 + 计数**

```bash
cd vault && python -m pytest .scripts/ -v
```
预期：全绿。计数 = Phase II 基线（test_compile 24 + test_lint 9 ≈ 33，以实际为准）+ F2 新增（test_lint +2 summary、test_compile +2 regen summary）。

- [ ] **Step 2：lint 全库**

```bash
cd vault && python .scripts/lint.py
```
预期：0 新缺陷（仅 `confidence_collapse` 统计警告）；9 卡全过 `summary`。

- [ ] **Step 3：INDEX 机械性 + Tier 1**

```bash
wc -l vault/wiki/INDEX.md    # 预期 <300（Tier 1 不触发；9 卡 + summary 后宽裕）
```

- [ ] **Step 4：commit 回归标记（若有测试计数文档更新）**

若本仓库无测试计数文档，跳过；否则更新后 commit。本 Task 主要为验收门，无代码改动则无 commit。

**验证门 T7（F2 阶段退出门）：** pytest 全绿 + lint 0 新缺陷 + INDEX <300 行 + 每条含 summary。过此门才进 F1（T8）。

---

### Task 8：SCHEMA §6.4 重写 topic 三区模板

**Files:**
- Modify: `vault/wiki/SCHEMA.md` §6.4（line 245-274 区段：两区 → 三区）

**Interfaces:**
- Consumes: spec §5.5 v1.4 增订（topic 三区定性，已前置落盘）
- Produces: §6.4 三区模板 —— T9 AGENTS §2.6 / T10 lint `topic_structure` / T11 domain-ai-rag 跟进的契约依据

- [ ] **Step 1：重写 §6.4 topic 模板（两区 → 三区）**

找到 `vault/wiki/SCHEMA.md` §6.4（line 245-274 整段，从 `### 6.4 topic` 到 §6.5 之前）。将该段的模板代码块 + 末尾说明整段替换为：

````markdown
### 6.4 topic（专属字段 `tag-of`）

```markdown
---
id: domain-ai-rag
type: topic
title: 主题：domain/ai/rag
summary: domain/ai/rag 枢纽页，聚合该 tag 下全部成员卡
aliases: [topic:rag]
tags: [domain/ai/rag]
tag-of: domain/ai/rag                    # 物化的 tag（本卡是该 tag 的物理化身）
status: stable
confidence: high
created: 2026-07-12
updated: 2026-07-12
hash: ""                                 # topic 为派生卡，origin=manual、raw_hashes={}
---

# 主题：domain/ai/rag

（一句话简介：本页是 `domain/ai/rag` tag 的枢纽页，聚合……）

## 成员卡（静态列表 · Agent 可读，编译期双写 · 全量）

- [[<member-slug>]] — <一句话定位，派生自成员卡 summary>
- ……（全量成员，每条 `[[slug]] — <定位>`）

## 成员卡（Dataview 表 · 人类扫全貌，实时刷新）

```dataview
TABLE title, status, confidence
FROM #domain/ai/rag
WHERE file.name != "domain-ai-rag"
SORT file.name ASC
```

## 核心导读（正文嵌入 · 人类精读，agent 自选若干）

![[<core-member-slug>]]
![[<core-member-slug>]]

（按主题重要性自选 2–4 张，非全量；嵌入只服务人类视图，Agent 检索读到 `![[slug]]` 字符串不展开）
```

> topic 枢纽页**三区结构**（spec §5.5 v1.4）：① 静态成员列表（Agent 可读链接，编译期双写，**全量**）② Dataview 动态表（人类扫全貌，`TABLE title, status, confidence`，`WHERE` 排除自身）③ 核心导读嵌入（`![[slug]]` 整篇嵌入，人类精读；agent 编制时按主题重要性**自选若干、非全量**）。结构完整性由 lint `topic_structure` 规则保障（T10）。
````

- [ ] **Step 2：验证（无残留旧两区 + 三区齐）**

```bash
grep -n "list from #" vault/wiki/SCHEMA.md          # 预期 §6.4 无残留旧 list 查询（仅可能在别处举例，应为 0 或可解释）
grep -n "核心导读" vault/wiki/SCHEMA.md              # 预期 §6.4 命中
grep -n "TABLE title, status, confidence" vault/wiki/SCHEMA.md   # 预期 §6.4 命中
```

- [ ] **Step 3：commit（vault 仓）**

```bash
git -C vault add wiki/SCHEMA.md && git -C vault commit -m "docs(schema): §6.4 topic 模板两区→三区（静态列表+Dataview TABLE+核心导读嵌入）（F1）"
```

**验证门 T8：** §6.4 含三区（静态列表 / Dataview TABLE / 核心导读嵌入）；无旧 `list from #` 残留。
**风险：** 无（纯文档；spec §5.5 v1.4 已上位定性）。

---

### Task 9：AGENTS.md 加 §2.6 topic 编制约定

**Files:**
- Modify: `vault/AGENTS.md`（§2.5 之后加 §2.6）

**Interfaces:**
- Consumes: T8 SCHEMA §6.4 三区模板
- Produces: AGENTS §2.6 topic 编制协议（约束 agent 编 topic 时按三区）

> **章节号说明（与 spec F1 §3 的差异）**：spec F1 §3 原写「AGENTS 加 §2.5 topic 编制约定」（假设 F1 先做）。本 plan **F2 先做**——T3 占用 §2.5 写 summary 约定，并在其中预留「topic 枢纽页（§2.6）」引用钩子；故 F1 的 topic 约定顺延为 **§2.6**。**内容与 spec F1 §3 完全一致，仅编号机械顺延**（spec 设想的 §2.5 内容 → 本 plan §2.6）。

- [ ] **Step 1：在 AGENTS.md §2.5 之后加 §2.6**

在 `vault/AGENTS.md` §2.5 末尾之后（§3 之前）加：

```markdown
## 2.6 topic 卡编制约定（SCHEMA §6.4）

topic 卡是手工/派生卡（无 raw，`origin=manual`），不走 §1 raw→compile，但 agent 编制时须按 SCHEMA §6.4 **三区结构**：

1. **静态成员列表**：全量列出 `tag-of` 命中的卡（按 tag 反查），每条 `[[slug]] — <一句话定位>`（定位句**派生自成员卡 `summary`**，不另写）。
2. **Dataview 表**：`TABLE title, status, confidence FROM #<tag-of> WHERE file.name != "<本卡 slug>" SORT file.name ASC`。
3. **核心导读嵌入**：按主题重要性**自选若干张**（非全量，2–4 张），`![[slug]]` 整篇嵌入。

**导读选卡启发式**：① 该主题的 concept 定义卡（必选）；② 奠基/关键 source；③ 直接相关的 comparison / decision。嵌入只服务人类视图——Agent 检索读到 `![[slug]]` 字符串**不展开**，不影响检索链 token。结构完整性（缺区）由 `lint.py:topic_structure` 兜底（§6）。
```

- [ ] **Step 2：验证行数（R2）**

```bash
wc -l vault/AGENTS.md    # 预期 <200（T3 后 ~142 + 本段 ~12 行 ≈ 154）
```

- [ ] **Step 3：commit（vault 仓）**

```bash
git -C vault add AGENTS.md && git -C vault commit -m "docs(agents): 加 §2.6 topic 卡编制三区约定（F1）"
```

**验证门 T9：** `wc -l` <200；含 §2.6 三区约定 + 导读选卡启发式。
**风险：** R2（<200 行）—— Step 2 自检；余量充足。

---

### Task 10：lint.py `topic_structure` 规则（TDD · rule=13）

**Files:**
- Modify: `vault/.scripts/lint.py`（新增 `_check_topic_structure` + 3 个正则常量 + `run_lint` 注册）
- Test: `vault/.scripts/test_lint.py`（加 topic_structure 4 fixture 测试）

**Interfaces:**
- Consumes: T8 SCHEMA §6.4 三区定义；`lint.py:_strip_fenced_blocks`（已存在，区分围栏内外）
- Produces: lint rule `topic_structure`（type=topic 卡缺任一区 → warning）

- [ ] **Step 1：写失败测试（RED，4 fixture）**

在 `vault/.scripts/test_lint.py` 末尾加：

```python
# ============================================================================
# Phase III · M1 · F1 — topic_structure 规则（type=topic 三区完整性）
# ============================================================================

def _topic_fm(slug="t1", title="T"):
    """topic 卡完整 frontmatter（含 summary）。"""
    return (f"id: {slug}\ntype: topic\ntitle: {title}\nsummary: 主题枢纽\n"
            f"aliases: []\ntags: [domain/ai/rag]\ntag-of: domain/ai/rag\n"
            f"status: stable\nconfidence: high\ncreated: 2026-07-13\n"
            f'updated: 2026-07-13\nhash: ""')


def _setup_topic_vault(tmp_path):
    """建 lint vault + 一张 concept 卡 a（供 topic 测试的 [[a]] / ![[a]] 命中，免 broken_link 噪音）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "a", _fm("a"), "# a\n")
    return v


def test_topic_structure_missing_dataview(tmp_path):
    """缺 Dataview 围栏块 → 报 topic_structure。"""
    v = _setup_topic_vault(tmp_path)
    body = "# T\n## 静态\n- [[a]]\n## 导读\n![[a]]\n"   # 有静态 [[]] + 嵌入，缺 ```dataview
    _write_card(v, "topics", "t1", _topic_fm(), body)
    findings = run_lint(str(tmp_path / "vault"))
    assert any(f["rule"] == "topic_structure" and f["slug"] == "t1" for f in findings)


def test_topic_structure_missing_embed(tmp_path):
    """缺 ![[ ]] 嵌入 → 报 topic_structure。"""
    v = _setup_topic_vault(tmp_path)
    body = "# T\n## 静态\n- [[a]]\n```dataview\nTABLE title FROM #domain/ai/rag\n```\n"  # 缺嵌入
    _write_card(v, "topics", "t2", _topic_fm("t2"), body)
    findings = run_lint(str(tmp_path / "vault"))
    assert any(f["rule"] == "topic_structure" and f["slug"] == "t2" for f in findings)


def test_topic_structure_missing_static_link(tmp_path):
    """缺非围栏区静态 [[ ]] → 报 topic_structure（![[ 不算静态列表链接）。"""
    v = _setup_topic_vault(tmp_path)
    body = "# T\n```dataview\nTABLE title FROM #domain/ai/rag\n```\n## 导读\n![[a]]\n"  # 缺静态 [[]]
    _write_card(v, "topics", "t3", _topic_fm("t3"), body)
    findings = run_lint(str(tmp_path / "vault"))
    assert any(f["rule"] == "topic_structure" and f["slug"] == "t3" for f in findings)


def test_topic_structure_compliant_not_reported(tmp_path):
    """三区齐全 → 不报 topic_structure。"""
    v = _setup_topic_vault(tmp_path)
    body = ("# T\n## 静态\n- [[a]]\n"
            "```dataview\nTABLE title FROM #domain/ai/rag\n```\n"
            "## 导读\n![[a]]\n")
    _write_card(v, "topics", "t4", _topic_fm("t4"), body)
    findings = run_lint(str(tmp_path / "vault"))
    assert all(not (f["rule"] == "topic_structure" and f["slug"] == "t4") for f in findings)
```

> 注：4 个 fixture 共用 `_setup_topic_vault`（预建 concept 卡 `a`），使 `[[a]]` / `![[a]]` 均命中现存卡，避免 `broken_link` 噪音干扰 `topic_structure` 断言。

- [ ] **Step 2：跑测试，确认失败**

```bash
cd vault && python -m pytest .scripts/test_lint.py -k topic_structure -v
```
预期：FAIL（`topic_structure` rule 尚未实现 → 3 个缺陷 fixture 不报、合规 fixture 不断言；4 个都 FAIL）。

- [ ] **Step 3：实现 `_check_topic_structure` + 正则 + `run_lint` 注册（GREEN）**

在 `vault/.scripts/lint.py`：

(1) 加 3 个正则常量（紧邻 `_FENCED_RE` 定义之后）：
```python
# topic_structure 规则用（F1 §6.4 三区）：Dataview 围栏块 / 嵌入 / 非围栏静态链接。
# Dataview 块首行 ```dataview（不区分大小写，容忍 ```dataviewjs 等）。
_DATAVIEW_RE = re.compile(r"```dataview", re.IGNORECASE)
# 核心导读嵌入 ![[slug]]（区别于静态 [[slug]]）。
_EMBED_RE = re.compile(r"!\[\[")
# 静态成员列表链接 [[slug]]（负向后顾：排除 ![[ 前缀）。
_STATIC_LINK_RE = re.compile(r"(?<!!)\[\[")
```

(2) 新增 `_check_topic_structure`（紧邻 `_check_summary` 之后）：
```python
def _check_topic_structure(c, findings):
    """topic_structure：type=topic 的卡须含三区（Dataview 围栏块 + ![[嵌入]] + 非围栏静态 [[]]）。
    缺任一 → warning（SCHEMA §6.4 / spec §5.5）。复用 _strip_fenced_blocks 区分围栏内外：
    ① Dataview 块查原始 body；②③ 嵌入与静态链接查去围栏后的 body（嵌入/静态均在正文区）。"""
    if not c["fm"] or c["fm"].get("type") != "topic":
        return
    body = c["body"]
    issues = []
    if not _DATAVIEW_RE.search(body):
        issues.append("缺 Dataview 围栏块")
    non_fenced = _strip_fenced_blocks(body)
    if not _EMBED_RE.search(non_fenced):
        issues.append("缺核心导读嵌入 ![[ ]]")
    if not _STATIC_LINK_RE.search(non_fenced):
        issues.append("缺静态成员列表 [[ ]]")
    if issues:
        findings.append({"rule": "topic_structure", "slug": c["slug"],
                         "severity": "warning",
                         "msg": "topic 三区结构不完整：" + "；".join(issues)})
```

(3) `run_lint` 逐卡循环注册。找到逐卡循环（T4 已加 `_check_summary`）：
```python
    for c in cards:
        _check_missing_frontmatter(c, findings)
        _check_summary(c, findings)
        _check_orphan(c, inbound, findings)
        _check_broken_link(c, slugs, alias_to_slug, findings)
        _check_conflicts(c, slugs, findings)
        _check_stale(c, config, findings)
```
改为（加 `_check_topic_structure`）：
```python
    for c in cards:
        _check_missing_frontmatter(c, findings)
        _check_summary(c, findings)
        _check_topic_structure(c, findings)
        _check_orphan(c, inbound, findings)
        _check_broken_link(c, slugs, alias_to_slug, findings)
        _check_conflicts(c, slugs, findings)
        _check_stale(c, config, findings)
```

(4) 更新 lint.py docstring 检查清单：`12 rule` → `13 rule`，追加 `- topic_structure（type=topic 卡缺 Dataview 块 / ![[嵌入]] / 静态 [[列表]] 任一区）`。

- [ ] **Step 4：跑测试通过（GREEN）**

```bash
cd vault && python -m pytest .scripts/test_lint.py -v
```
预期：PASS（4 个 topic_structure 测试 + 全部既有测试绿）。

- [ ] **Step 5：commit（vault 仓）**

```bash
git -C vault add .scripts/lint.py .scripts/test_lint.py && git -C vault commit -m "feat(lint): topic_structure 规则（type=topic 三区完整性，rule=13）（F1）"
```

**验证门 T10：** topic_structure 4 测试 PASS（3 缺陷各报 + 合规不报）+ 既有全绿。
**风险：** `_STATIC_LINK_RE` 用负向后顾 `(?<!!)`——Python `re` 支持，已验；区分 `[[slug]]`（静态）与 `![[slug]]`（嵌入）正交。

---

### Task 11：domain-ai-rag.md 跟进三区（staging→commit）

**Files:**
- Modify: `vault/wiki/topics/domain-ai-rag.md`（区③补全：加章节标题 + 第 2 张嵌入；走 staging→commit）

**Interfaces:**
- Consumes: T8 SCHEMA §6.4 三区模板；T10 lint `topic_structure`（改后须通过）
- Produces: domain-ai-rag.md 三区齐全（区①静态列表✓已有 / 区②Dataview TABLE✓已是 / 区③核心导读补全）

> **现状（已读 domain-ai-rag.md）**：区①静态列表 7 张全量 ✓；区②已是 `TABLE title, status, confidence` + `WHERE file.name != "domain-ai-rag"` + `SORT` ✓；**区③仅 `![[retrieval-augmented-generation]]` 一行，无章节标题、只 1 张**（spec 要 2 张：concept 定义卡 + 奠基 source）。本 Task 只补区③ + 章节命名对齐。

- [ ] **Step 1：准备 staging 卡（复制 + 改区③）**

```bash
cd vault && cp wiki/topics/domain-ai-rag.md .scripts/.staging/domain-ai-rag.md
```

编辑 `.scripts/.staging/domain-ai-rag.md`：

(1) 区②章节标题对齐 SCHEMA §6.4 命名。找到：
```markdown
## Dataview（Obsidian 实时刷新）
```
改为：
```markdown
## 成员卡（Dataview 表 · 人类扫全貌，实时刷新）
```

(2) 区③补全：把末尾孤立的 `![[retrieval-augmented-generation]]` 替换为完整的「核心导读」区（含章节标题 + 2 张嵌入）。找到文件末尾：
```markdown
![[retrieval-augmented-generation]]
```
改为：
```markdown
## 核心导读（正文嵌入 · 人类精读，agent 自选若干）

![[retrieval-augmented-generation]]
![[lewis-rag-2020]]
```

> 选卡依据（AGENTS §2.6 启发式）：① `retrieval-augmented-generation`（concept 定义卡，必选）；② `lewis-rag-2020`（RAG 奠基 source）。2 张，符合 2–4 张区间。

- [ ] **Step 2：写 session journal + commit**

算 staging 卡 sha256 + 写 journal（raw=null，manual 卡）：

```bash
cd vault && python -c "
import hashlib, json
from pathlib import Path
root = Path('.')
stg = root / '.scripts' / '.staging' / 'domain-ai-rag.md'
new_hash = hashlib.sha256(stg.read_bytes()).hexdigest()
old_hash = json.loads((root / '.compile-manifest.json').read_text(encoding='utf-8'))['domain-ai-rag']['content_hash']
entry = {'card': 'domain-ai-rag', 'action': 'updated',
         'baseline_content_hash': old_hash, 'new_content_hash': new_hash,
         'raw': None, 'tokens': 0, 'model': 'topic-three-zone'}
out = root / '.scripts' / '.session' / 'm1-topic-threezone.jsonl'
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(entry, ensure_ascii=False) + '\n', encoding='utf-8')
print('journal 写好; new_hash=', new_hash)
"
python .scripts/compile.py --commit m1-topic-threezone
```
预期：`committed` 含 `domain-ai-rag`；INDEX 重生（domain-ai-rag 条目 summary 不变，本 Task 未改 summary）。

- [ ] **Step 3：验证（lint 通过 topic_structure + 三区齐）**

```bash
cd vault && python .scripts/lint.py 2>&1 | grep -E "topic_structure|domain-ai-rag" || echo "domain-ai-rag 无 topic_structure 缺陷（通过）"
```
预期：domain-ai-rag **不报** `topic_structure`（三区齐全）；无 `broken_link`（两张嵌入 `![[retrieval-augmented-generation]]` / `![[lewis-rag-2020]]` 均命中现存卡）。

人工核（Obsidian 阅读视图，可选）：打开 domain-ai-rag.md，Dataview 渲染成 TABLE（7 行排除自身）；核心导读区渲染出嵌入的 2 张卡正文。

- [ ] **Step 4：commit（vault 仓）**

```bash
git -C vault add wiki/ .compile-manifest.json && git -C vault commit -m "feat(vault): domain-ai-rag 跟进 topic 三区（区③核心导读补全，2 张嵌入）（F1）"
```

**验证门 T11：** domain-ai-rag 过 `topic_structure`（不报）；无新 `broken_link`；区③含章节标题 + 2 张嵌入。
**风险：** 嵌入 `![[slug]]` 对 lint 无害（已验：`_WIKILINK_RE` 不排除 `!` 前缀，计为有效双链、给被嵌卡加入链、不制造孤儿/断链）；两张被嵌卡均现存。

---

### Task 12：F1 + M1 总回归

**Files:** 无（验收 + 测试计数 + M7 lint 样本清单更新）

- [ ] **Step 1：pytest 全绿 + 计数**

```bash
cd vault && python -m pytest .scripts/ -v
```
预期：全绿。计数 = T7 基线 + F1 新增（test_lint +4 topic_structure）。

- [ ] **Step 2：lint 全库（13 rule 全可用）**

```bash
cd vault && python .scripts/lint.py
```
预期：0 新缺陷（仅 `confidence_collapse` 统计警告）；9 卡全过 `summary`；domain-ai-rag 过 `topic_structure`。

- [ ] **Step 3：M7 lint 样本清单 / Gate 描述追加（若存在该文档）**

若 `docs/superpowers/plans/2026-07-12-implementation-plan.md` 的 M7 Gate / lint 样本清单需同步新增的 `summary` / `topic_structure` 两条 rule，追加（11→13 rule）。若该 plan 已封档不改，跳过。

- [ ] **Step 4：INDEX + Tier 1 最终确认**

```bash
wc -l vault/wiki/INDEX.md    # <300（Tier 1 不触发）
grep -c " — " vault/wiki/INDEX.md    # 9 条 summary
```

- [ ] **Step 5：最终 commit（若有文档同步）**

```bash
# 若 Step 3 改了 docs/superpowers/plans/...：
git add docs/superpowers/plans/2026-07-12-implementation-plan.md && git commit -m "docs(plan): M7 lint 样本追加 summary/topic_structure（M1 收尾）"
```

**验证门 T12（M1 模块退出门）：**
- [ ] `INDEX.md` 每条含 summary（内联），Obsidian 阅读视图可读。
- [ ] `lint.py:summary` 对双链样本报、对合规卡不报；`lint.py:topic_structure` 对 3 个缺陷样本各报、对合规 topic 不报。
- [ ] `pytest` 全绿（Phase II 基线 + F2 新增 4 + F1 新增 4）。
- [ ] `lint` 全库：0 新缺陷（仅 `confidence_collapse`）；9 卡过 `summary`；domain-ai-rag 过 `topic_structure`。
- [ ] AGENTS.md <200 行（R2）；SCHEMA §6.4 无旧两区残留、§11 含 summary 格式。
- [ ] spec v1.5（summary 定性）。

**风险：** 无新增。M1 全程不改 compile.py 编译逻辑（仅 regen_index 拼接 + 2 条 lint rule），低风险。

---

## 自审清单（落盘后填）

- [ ] **spec 覆盖**：F2（spec v1.5→SCHEMA→AGENTS→lint summary→compile regen→9 卡 retro-fit→回归）= T1–T7 全覆盖；F1（SCHEMA §6.4→AGENTS §2.6→lint topic_structure→domain-ai-rag→回归）= T8–T12 全覆盖。F1 的 spec §5.5 增订已前置落盘（v1.4），故无 Task 改 spec §5.5（与 spec F1 §状态注一致）。
- [ ] **占位扫描**：无 TBD / TODO / 空 code 块。9 卡 summary 在 T6 给完整 dict（基于 title 推断 + Step 2 人工核）；domain-ai-rag 区③改动给精确 old→new。
- [ ] **类型一致性**：`_check_summary(c, findings)` / `_check_topic_structure(c, findings)` 签名与既有 `_check_xxx` 一致；`_REQUIRED_FIELDS` 含 `summary`（T4 加）；`_FM_TEMPLATE`/`_fm` 含 summary 参数（T4 改，默认 `"测试摘要"`）；`regen_index` entries 4-tuple `(slug,title,status,summary)`（T5 改，sort key 不变）；rule 名 `summary` / `topic_structure` 在 test 断言与 impl 一致。
- [ ] **契约纪律**：spec(T1)→SCHEMA(T2/T8)→AGENTS(T3/T9)→代码(T4/T5/T10)→卡(T6/T11)，铁律顺序守住。
- [ ] **双仓 commit**：产品 repo（T1 design spec / T12 plan 同步）用 `git add`；vault（T2–T11）用 `git -C vault`；改卡走 `compile.py --commit`（T6/T11）。
- [ ] **R2 行数**：T3 后 ~142 行、T9 后 ~154 行，均 <200。
- [ ] **lint rule 序**：11→12（T4 summary）→13（T10 topic_structure），与 spec F1/F2 约定一致。

---

*计划结束。下一步：用户复审本文档 → 确认后由用户对实施时机发话（本次止于 M1 计划，不动任何实施动作）。M1 交付后，按 M3→M2→M4→M5 推进后续模块 plan（各模块单独 writing-plans）。*
