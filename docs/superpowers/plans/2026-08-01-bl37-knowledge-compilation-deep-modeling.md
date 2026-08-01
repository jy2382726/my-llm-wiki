# BL-37 知识编译深度建模与网络整合 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 补协议「知识编译」维度——分层建模 A + 网络融入 B + topic 触发 + lint `isolated_source` 兜底 C，让内容丰富的 raw 入库后产出 concept/topic 并融入既有网络，而非沦为孤立单 source 卡。

**Architecture:** 引导式（AGENTS/SCHEMA 加判据/启发式，agent 自主判断）+ lint warning 兜底（不阻断）。engine 基本不动：compile.py `_FM_FIELD_ORDER` 加 standalone 序列化镜像 + lint.py 加 1 条 `isolated_source` rule。AGENTS+SCHEMA 改动触 protocol_version，两 vault force migrate 回填。

**Tech Stack:** Python stdlib（compile/lint 零依赖）+ Markdown 协议文档。真相源：[spec](../specs/2026-08-01-bl37-knowledge-compilation-deep-modeling-design.md)。

## Global Constraints

- **中文**（除代码/标识符/专有名词 RAG/Token/Embedding 等）。
- **Skill 文档自闭环（铁律）**：AGENTS/SCHEMA 改动**禁引项目 docs**（specs/plans/LEARNINGS 链接 + BL-#/LEARNINGS L# 出处标注均算），内容内联。
- **engine 顶层零依赖**（compile/lint 不加第三方 import）。
- **frontmatter 值类型**：`parse_card._parse_scalar` 不解析 bool——所有标量值是字符串（status/confidence/standalone 同理）。bool 语义字段用字符串 `"true"`/`"false"`，lint 判定 `== "true"`。
- **content_hash/protocol_version 归一化行尾口径**（CRLF→LF，`compute_file_hash`）。
- **触 pv 改动**（AGENTS+SCHEMA 字节变）须两 vault `compile.py --migrate-protocol-version <vault> --force` 回填。
- **lint findings 格式** `{"rule": str, "slug": str, "severity": str, "msg": str}`（无 line 字段）。
- **TDD**（代码 task：RED 测 → 跑失败 → 实现 → 跑通过 → commit）。
- **pytest 全绿无回归**（220 → 预期 ~225-227）。

## File Structure

| 文件 | 改动 | 触 pv |
|---|---|---|
| `.claude/skills/llm-wiki/engine/compile.py` | `_FM_FIELD_ORDER`(L333) 加 standalone | 否 |
| `.claude/skills/llm-wiki/engine/lint.py` | `_check_isolated_source` + run_lint 接入(L600 后) + docstring(L16) | 否 |
| `.claude/skills/llm-wiki/protocol/AGENTS.md` | §1② 四动作扩展 + §2 新主题检测/语义整合 + §3.5 互补说明 | **是** |
| `.claude/skills/llm-wiki/protocol/SCHEMA.md` | §5 字段总览 + §5.1 canonical 顺序 + §6 触发判据 + §6.3 模板注释 + §8.5 rule 说明 | **是** |
| `tests/test_compile.py` | standalone 序列化测 | 否 |
| `tests/test_lint.py` | `isolated_source` 5 测 | 否 |
| `docs/backlog/future-work-and-tech-debt.md` | BL-37 ✅ + 维护日志 | 否 |
| `CLAUDE.md` | 现状同步（BL-37 段） | 否 |
| `vault-test/.compile-manifest.json` + `vault/.compile-manifest.json` | force migrate 刷 pv（脚本，不手改） | — |

**Task 依赖顺序**：Task 1（compile 序列化）→ Task 2（lint rule）→ Task 3（AGENTS）→ Task 4（SCHEMA）→ Task 5（pv 回填+验证）→ Task 6（backlog+CLAUDE）。代码（1/2）先 TDD 增量，协议（3/4）后一次性触 pv，回填（5）依赖协议定型。

---

### Task 1: compile.py `_FM_FIELD_ORDER` 加 standalone（序列化镜像，不触 pv）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py:333-338`（`_FM_FIELD_ORDER`）
- Test: `tests/test_compile.py`

**Interfaces:**
- Consumes: `_serialize_frontmatter` / `_ordered_items`（L398，按 `_FM_FIELD_ORDER` yield 已知字段，未知原序追加末尾）
- Produces: `_FM_FIELD_ORDER` 含 `standalone`（定位在 `status` 前），使 source 卡 frontmatter 的 standalone 经 reformat 后位置稳定

- [ ] **Step 1: 写失败测试**（`tests/test_compile.py`，参考现有 `_serialize_frontmatter` 测的 fm 构造模式）

```python
def test_serialize_frontmatter_standalone_before_status():
    """standalone 进 _FM_FIELD_ORDER，定位 status 前（source 专属可选字段）。
    reformat 后位置稳定，不落未知字段末尾区。"""
    from compile import _serialize_frontmatter
    fm = {"id": "aorijing-x", "type": "source", "title": "T", "summary": "s",
          "aliases": [], "tags": [], "sources": ["raw/doc/x.md"],
          "standalone": "true",
          "status": "stable", "confidence": "medium",
          "created": "2026-08-01", "updated": "2026-08-01"}
    out = _serialize_frontmatter(fm)
    assert out.index("standalone:") < out.index("status:")


def test_serialize_frontmatter_omits_standalone_when_absent():
    """非 source 卡 fm 无 standalone → 序列化不出现 standalone 行。"""
    from compile import _serialize_frontmatter
    fm = {"id": "rag", "type": "concept", "title": "T", "summary": "s",
          "aliases": [], "tags": [], "status": "stable", "confidence": "high",
          "created": "2026-08-01", "updated": "2026-08-01"}
    out = _serialize_frontmatter(fm)
    assert "standalone" not in out
```

- [ ] **Step 2: 跑测试验证失败**

Run: `python -m pytest tests/test_compile.py::test_serialize_frontmatter_standalone_before_status -v`
Expected: FAIL（`standalone` 不在 `_FM_FIELD_ORDER` → 落未知字段末尾区，在 status 后 → index 断言失败）

- [ ] **Step 3: 改 `_FM_FIELD_ORDER` 加 standalone**（compile.py:333-338）

```python
# 前（L333-338）:
_FM_FIELD_ORDER = (
    "id", "type", "title", "summary", "aliases", "tags",
    "sources", "entity-type", "tag-of", "compares",
    "decision-status", "question",
    "status", "confidence", "created", "updated", "hash", "conflicts",
)

# 后（standalone 插在 question 与 status 之间，作 source 专属可选字段）:
_FM_FIELD_ORDER = (
    "id", "type", "title", "summary", "aliases", "tags",
    "sources", "entity-type", "tag-of", "compares",
    "decision-status", "question", "standalone",
    "status", "confidence", "created", "updated", "hash", "conflicts",
)
```

- [ ] **Step 4: 跑测试验证通过**

Run: `python -m pytest tests/test_compile.py::test_serialize_frontmatter_standalone_before_status tests/test_compile.py::test_serialize_frontmatter_omits_standalone_when_absent -v`
Expected: PASS（两条）

- [ ] **Step 5: 跑 compile 全测无回归**

Run: `python -m pytest tests/test_compile.py -q`
Expected: PASS（现有全绿，序列化 round-trip 测不受影响——standalone 是字符串走 `_scalar_str("true")`→`"true"`）

- [ ] **Step 6: Commit**

```bash
git add .claude/skills/llm-wiki/engine/compile.py tests/test_compile.py
git commit -m "feat(compile): _FM_FIELD_ORDER 加 standalone 字段（BL-37 序列化镜像）

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 2: lint.py `_check_isolated_source` rule（rule 20→21，不触 pv）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/lint.py`（新增 `_check_isolated_source` 置于 `_check_orphan` L263 后；run_lint 逐卡循环 L600 后接入；docstring L16 rule 清单）
- Test: `tests/test_lint.py`

**Interfaces:**
- Consumes: `_check_orphan(c, inbound, findings)` 签名模板；`_extract_links(body)`(L147)；`_strip_fenced_blocks(text)`(L153)；`inbound`（run_lint L585 由 `_count_inbound` 算好的 dict）；卡片字段 `c["fm"]`/`c["body"]`/`c["slug"]`
- Produces: `_check_isolated_source(c, inbound, findings)`；rule 数 20→21

- [ ] **Step 1: 写失败测试**（`tests/test_lint.py`，参考现有 lint 测的 vault fixture 构造模式）

```python
def _make_isolated_vault(tmp_path, source_slug, fm_extra=None, body="正文无出链"):
    """造最小 vault：1 张 source 卡（可定制 fm/body）。"""
    import yaml  # 或手写 frontmatter；参考现有 test_lint fixture
    root = tmp_path / "v"
    (root / "wiki" / "sources").mkdir(parents=True)
    fm = {"id": source_slug, "type": "source", "title": "T", "summary": "s",
          "aliases": [], "tags": [], "sources": [],
          "status": "stable", "confidence": "high",
          "created": "2026-08-01", "updated": "2026-08-01"}
    if fm_extra:
        fm.update(fm_extra)
    card = "---\n" + _fm_to_yaml(fm) + "\n---\n# T\n" + body
    (root / "wiki" / "sources" / f"{source_slug}.md").write_text(card, encoding="utf-8")
    (root / ".compile-manifest.json").write_text("{}", encoding="utf-8")
    return root


def test_isolated_source_warns_zero_links(tmp_path):
    """source 卡无出链无入链 → warning。"""
    root = _make_isolated_vault(tmp_path, "iso-src")
    findings = [f for f in run_lint(str(root)) if f["rule"] == "isolated_source"]
    assert len(findings) == 1 and findings[0]["slug"] == "iso-src"


def test_isolated_source_silent_with_outlink(tmp_path):
    """source 正文/相关引 [[x]] → 出链>0 → 不报。"""
    root = _make_isolated_vault(tmp_path, "iso-src",
                                body="正文引 [[retrieval-augmented-generation]]")
    findings = [f for f in run_lint(str(root)) if f["rule"] == "isolated_source"]
    assert not findings


def test_isolated_source_silent_with_inlink(tmp_path):
    """另一卡引用本 source → 入链>0 → 不报。"""
    root = _make_isolated_vault(tmp_path, "iso-src")
    # 加一张 concept 卡引用 iso-src
    (root / "wiki" / "concepts").mkdir(parents=True)
    (root / "wiki" / "concepts" / "c.md").write_text(
        "---\nid: c\ntype: concept\ntitle: C\nsummary: s\naliases: []\ntags: []\n"
        "status: stable\nconfidence: high\ncreated: 2026-08-01\nupdated: 2026-08-01\n"
        "---\n# C\n[[iso-src]]", encoding="utf-8")
    findings = [f for f in run_lint(str(root)) if f["rule"] == "isolated_source"]
    assert not findings


def test_isolated_source_standalone_exempt(tmp_path):
    """source 卡 standalone: true + 无链 → 豁免不报。"""
    root = _make_isolated_vault(tmp_path, "iso-src", fm_extra={"standalone": "true"})
    findings = [f for f in run_lint(str(root)) if f["rule"] == "isolated_source"]
    assert not findings


def test_isolated_source_only_source_type(tmp_path):
    """concept 卡孤立 → 不触发 isolated_source（归 orphan，不重复）。"""
    root = tmp_path
    (root / "wiki" / "concepts").mkdir(parents=True)
    (root / "wiki" / "concepts" / "c.md").write_text(
        "---\nid: c\ntype: concept\ntitle: C\nsummary: s\naliases: []\ntags: []\n"
        "status: stable\nconfidence: high\ncreated: 2026-08-01\nupdated: 2026-08-01\n"
        "---\n# C\n正文", encoding="utf-8")
    (root / ".compile-manifest.json").write_text("{}", encoding="utf-8")
    findings = [f for f in run_lint(str(root)) if f["rule"] == "isolated_source"]
    assert not findings
```

> 注：`_fm_to_yaml` helper 据现有 test_lint fixture 风格定（手写或复用现有 helper）；若现有 fixture 已有造卡工具，复用之。

- [ ] **Step 2: 跑测试验证失败**

Run: `python -m pytest tests/test_lint.py -k isolated_source -v`
Expected: FAIL（`isolated_source` rule 不存在 → findings 永远空 → `test_isolated_source_warns_zero_links` 的 `len==1` 断言失败）

- [ ] **Step 3: 加 `_check_isolated_source`**（lint.py，置于 `_check_orphan` L263 后）

```python
def _check_isolated_source(c, inbound, findings):
    """isolated_source：source 卡全卡 [[slug]] 出链 == 0 且入链 == 0 → warning（BL-37）。
    提示 agent 评估分层建模（AGENTS §1②b）/ 网络融入（§1②c）。与 orphan 不同——
    orphan（§10.2）豁免 source（靠被反链衡量）；本 rule 专查 source 连接度。
    standalone: true 声明独立主题（如 aorijing 评估报告）豁免。签名同构 _check_orphan。"""
    if not c["fm"] or c["fm"].get("type") != "source":
        return
    if c["fm"].get("standalone") == "true":               # 豁免（字符串，parse_card 不解析 bool）
        return
    outlinks = list(_extract_links(_strip_fenced_blocks(c["body"])))  # 全卡出链（去围栏）
    if not outlinks and inbound.get(c["slug"], 0) == 0:   # 无出链且无入链
        findings.append({"rule": "isolated_source", "slug": c["slug"],
                         "severity": "warning",
                         "msg": "source 卡孤立（无出链/入链）：评估分层建模或网络融入，或标 standalone: true 声明独立主题"})
```

- [ ] **Step 4: run_lint 接入**（lint.py，逐卡循环 `_check_orphan(c, inbound, findings)` L600 后加一行）

```python
    for c in cards:
        _check_missing_frontmatter(c, findings)
        _check_summary(c, findings)
        _check_topic_structure(c, findings)
        _check_orphan(c, inbound, findings)
        _check_isolated_source(c, inbound, findings)   # BL-37：source 连接度兜底
        _check_broken_link(c, slugs, alias_to_slug, archived_slugs, findings)
        _check_conflicts(c, slugs, findings)
        _check_stale(c, config, findings)
```

- [ ] **Step 5: 更新 docstring rule 清单**（lint.py L8 + L16）

L8 `run_lint（20 类结构 Finding）` → `run_lint（21 类结构 Finding）`；L16 检查清单加一行（orphan 附近）：

```
    - isolated_source（source 卡无出链无入链 = 孤立；提示分层建模/融入或标 standalone；warning；BL-37；与 orphan 互补——orphan 豁免 source，本 rule 专查 source）
```

- [ ] **Step 6: 跑测试验证通过**

Run: `python -m pytest tests/test_lint.py -k isolated_source -v`
Expected: 5 PASS

- [ ] **Step 7: 跑 lint 全测无回归**

Run: `python -m pytest tests/test_lint.py -q`
Expected: PASS（现有全绿；orphan 对 source 仍豁免，不与 isolated_source 冲突）

- [ ] **Step 8: Commit**

```bash
git add .claude/skills/llm-wiki/engine/lint.py tests/test_lint.py
git commit -m "feat(lint): isolated_source rule 兜底孤立 source 卡（BL-37，rule 20→21）

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 3: AGENTS §1② 扩展 + §2 新主题检测/语义整合 + §3.5（触 pv）

**Files:**
- Modify: `.claude/skills/llm-wiki/protocol/AGENTS.md`（§1② + §2 + §3.5）

**Interfaces:**
- Consumes: spec §2.1（四动作）/ §2.2（分层建模判据）/ §2.3（网络融入）/ §2.4（topic 触发）
- Produces: AGENTS §1② 四动作（主卡/分层建模/网络融入/关联卡）+ §2 新主题检测/语义整合 + §3.5 isolated_source 互补说明

> **自闭环铁律**：AGENTS 改动禁引项目 docs（spec/plan/BL-#/LEARNINGS），判据文字内联。

- [ ] **Step 1: §1② 扩展四动作**（在现有「主卡」段后、「关联卡」段前，插入「分层建模」「网络融入」两子段）

加内容要点（据 spec §2.1/§2.2/§2.3 组织语言，对齐 AGENTS 现有风格）：

- **② 编卡**（扩展为四动作）开篇一句：主卡 type 单选照旧（source/entity），b/c 是主卡基础上的**额外派生卡产出**（concept/topic），非 type 替代。
- **b. 分层建模**（spec §2.2）：
  - 触发判据三信号合取（多独立概念 / 定义价值 / 预期复用），三信号都满足才提炼 concept；任一不满足（如单一主题数据型报告）→ 单 source 卡即可。
  - 中粒度产出：核心概念各立 concept 卡，细节留 source 摘要；过场示例不立卡。
  - 产出约束：①concept 卡派生自本 raw → frontmatter `sources` 必记该 raw（复用现有「派生卡 sources 锚定」约束，`origin`/`raw_hashes` 记源）；②concept 卡随源 raw 变更重编 = agent 重新提炼（语义工作，走 §1 正常流程）；③concept ↔ source 双向链（source `## 相关` 列 concept、concept 正文引 source）；④hash 交互（§14）：source `## 相关` 追加 concept 反链不 bump `updated`，但 `content_hash` 正常更新；改 source 正文则 bump。
- **c. 网络融入**（spec §2.3）：①新主题检测（§2 启发式 0 候选 → 新主题信号 → 评估分层 + 建 topic）；②语义整合（命中相关卡时不止反链：更新既有 concept 定义 + sources 追加新 raw、标 conflicts、并入 topic）。

- [ ] **Step 2: §2 补新主题检测 + 语义整合**

在现有 §2「选卡启发式」末尾补：
- **新主题检测**：候选集为空（0 候选）→ 这是新主题信号 → 触发 §1②b 分层建模评估 + §2.6 topic 枢纽评估（非静默孤立）。
- **语义整合**（命中候选时，不止追加 `## 相关` 反链）：①更新既有 concept 定义（新证据补充/修正）；②concept 更新时 frontmatter `sources` 追加新 raw（多源演化）；③标 `conflicts`（主张冲突）；④并入既有 topic（确认 tag 正确，成员靠 F4 重生）。

- [ ] **Step 3: §3.5 加 isolated_source 互补说明**

在 §3.5 现有 raw 三 rule（raw_lost/raw_hashes_stale/raw_unanchored）互补说明后，加一句：
- lint 另有 `isolated_source`（source 卡无出链无入链 → warning，提示分层建模/融入或标 `standalone: true` 声明独立主题；与 orphan 互补——orphan 豁免 source，本 rule 专查 source）。

- [ ] **Step 4: 验证自闭环 + 文字**

- grep AGENTS.md 确认无 `spec §`/`plan`/`BL-37`/`LEARNINGS` 等项目 docs 引用。
- 读改后 §1②/§2/§3.5 确认四动作/判据/动作清单落位清晰、与现有 type 判断/source 决策树不冲突。

- [ ] **Step 5: 暂不 commit**（与 Task 4 SCHEMA 一起 commit，统一触 pv；或单独 commit 均可——按提交粒度偏好）。本 task 改动随 Task 5 回填前定型。

---

### Task 4: SCHEMA §5/§5.1/§6/§6.3/§8.5（触 pv）

**Files:**
- Modify: `.claude/skills/llm-wiki/protocol/SCHEMA.md`（§5 + §5.1 + §6 + §6.3 + §8.5）

**Interfaces:**
- Consumes: spec §2.2（concept 三信号）/ §2.4（topic 触发）/ §2.5（standalone + isolated_source）
- Produces: SCHEMA §5 standalone 字段 + §5.1 canonical 顺序 + §6 concept/topic 触发判据 + §6.3 模板注释 + §8.5 rule 说明

- [ ] **Step 1: §5 字段总览加 standalone**

在 §5 字段总览表（`<per-type 专属字段>` 行附近）加一行：
- `standalone` | 否（仅 source） | string | `true`/`false`，缺省=不豁免；`true` 声明独立主题豁免 lint `isolated_source`（§8.5）

- [ ] **Step 2: §5.1 canonical 字段顺序加 standalone**

§5.1 字段顺序行（`id, type, title, summary, aliases, tags, sources, entity-type, tag-of, compares, decision-status, question, status, confidence, ...`）在 `question` 与 `status` 之间插 `standalone`。注明 compile.py `_FM_FIELD_ORDER` 是镜像。

- [ ] **Step 3: §6 补 concept/topic 触发判据**

在 §6 开头（8 型模板之前）加一节「§6.0 触发判据（何时建 concept/topic）」：
- **concept 触发**（spec §2.2 三信号合取）：raw 内 ≥2 个可独立成立的概念（多独立概念）+ 概念有定义价值（领域通用，离开 raw 仍有意义）+ 预期复用（与库内主题相关或属持续增长主题域）。三信号都满足 → 提炼中粒度 concept；任一不满足 → 单 source 卡。配 agent-skill ✅ / aorijing ❌ 对照例。
- **topic 触发**（spec §2.4）：新主题域（库内无对应 topic 卡的 tag）+ 该 tag 已有 ≥1 张 source/concept 卡 → 评估建 topic 物化（§6.4 三区结构）。既有 topic 新成员靠 F4 重生。

- [ ] **Step 4: §6.3 source 模板加 standalone 注释**

§6.3 source 模板 frontmatter 示例加注释行（在 status 附近）：
```
standalone: false                    # 可选；true 声明独立主题豁免 isolated_source（§8.5）
```
（模板示例加该行 + 注释说明）

- [ ] **Step 5: §8.5 加 isolated_source rule 说明**

§8.5 现有 raw 三 rule 组（raw_lost/raw_hashes_stale/raw_unanchored）后，加 `isolated_source` rule 段：
- `isolated_source`：source 卡全卡 `[[slug]]` 出链 == 0 且入链 == 0（经 `_strip_fenced_blocks` 去围栏，与 orphan 入链口径对称）→ warning，提示分层建模/融入或标 `standalone: true`。与 orphan（§10.2 豁免 source）互补，维度不同不重复。slug=卡 slug。

- [ ] **Step 6: 验证自闭环 + 一致性**

- grep SCHEMA.md 确认无项目 docs 引用。
- 核 standalone 在 §5/§5.1/§6.3 三处一致（字符串 true/false，缺省不豁免）。
- 核 §6.0 触发判据与 AGENTS §1②b（Task 3）措辞一致。

- [ ] **Step 7: Commit（AGENTS + SCHEMA 一起，统一触 pv）**

```bash
git add .claude/skills/llm-wiki/protocol/AGENTS.md .claude/skills/llm-wiki/protocol/SCHEMA.md
git commit -m "docs(protocol): BL-37 知识编译引导——分层建模+网络融入+isolated_source（触 pv）

AGENTS §1② 扩展四动作 + §2 新主题检测/语义整合 + §3.5 互补说明；
SCHEMA §6.0 concept/topic 触发判据 + §5/§5.1/§6.3 standalone + §8.5 rule。

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 5: pv 回填两 vault + 全局验证

**Files:**
- 运行：`compile.py --migrate-protocol-version`；`lint.py`；`pytest`
- 改（脚本刷，不手改）：`vault-test/.compile-manifest.json` + `vault/.compile-manifest.json`

**Interfaces:**
- Consumes: Task 3/4 协议定型（pv 变）+ Task 1/2 engine 就绪
- Produces: 两 vault protocol_stale 清零 + isolated_source 报告符合预期 + pytest 全绿

- [ ] **Step 1: 跑全测**

Run: `python -m pytest -q`
Expected: 全绿（~225-227，含 Task 1 +2 测 + Task 3/4 文档无测）

- [ ] **Step 2: vault-test force migrate**

Run: `python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version vault-test --force`
Expected: 刷 vault-test 全卡 `protocol_version` 到当前协议指纹。

- [ ] **Step 3: vault force migrate**（生产库，授权后动）

Run: `python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version vault --force`
Expected: 刷 vault 全卡 `protocol_version`。

- [ ] **Step 4: lint 两 vault 验证**

Run: `python .claude/skills/llm-wiki/engine/lint.py vault-test` + `python .claude/skills/llm-wiki/engine/lint.py vault`
Expected:
- `protocol_stale` 清零（两 vault）。
- `isolated_source`：vault-test 的 `agent-skill-harness-engineering` 命中（孤立 source，提示分层）；aorijing 若孤立则需标 `standalone: true`（或接受 warning 作提示）—— 据实际报告定。
- 无新增意外 finding。

- [ ] **Step 5: Commit 两 vault manifest**（vault-test/vault 各自 git）

```bash
git -C vault-test add .compile-manifest.json && git -C vault-test commit -m "chore: BL-37 协议 pv 回填（force migrate）"
git -C vault add .compile-manifest.json && git -C vault commit -m "chore: BL-37 协议 pv 回填（force migrate）"
```

---

### Task 6: backlog + CLAUDE.md 同步

**Files:**
- Modify: `docs/backlog/future-work-and-tech-debt.md`（BL-37 行 + 维护日志）
- Modify: `CLAUDE.md`（现状段加 BL-37）

- [ ] **Step 1: backlog BL-37 状态 ⬜→✅ + 补完成描述**

BL-37 行状态列 ⬜→✅；描述列补「✅ 已实施（2026-08-01，产品 master + 两 vault pv 回填）」+ 实施摘要（分层建模+融入引导 + isolated_source rule 20→21 + standalone 字段 + 中粒度）。

- [ ] **Step 2: backlog 维护日志加一条**

维护日志（§4）末尾加「2026-08-01 BL-37 知识编译深度建模与网络整合完成」条目，记：引导式（AGENTS §1② 四动作 + §2 新主题检测/语义整合）/ SCHEMA §6.0 触发判据 + standalone / lint isolated_source（rule 20→21）/ engine 基本不动（compile _FM_FIELD_ORDER + lint +1 rule）/ 触 pv 两 vault 回填 / pytest 220→~225。

- [ ] **Step 3: CLAUDE.md 现状段加 BL-37**

CLAUDE.md「当前状态」段（BL-34/36 段后）加 BL-37 完成段（对齐现有 BL-xx 段风格：问题/方案/触 pv/pytest/lint rule 数）。

- [ ] **Step 4: Commit**

```bash
git add docs/backlog/future-work-and-tech-debt.md CLAUDE.md
git commit -m "docs(backlog): BL-37 知识编译深度建模完成登记 + CLAUDE.md 现状同步

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Self-Review（plan 写后自检）

- **Spec 覆盖**：spec §2.1（四动作）→ Task 3 §1②；§2.2（分层建模）→ Task 3 §1②b + Task 4 §6.0；§2.3（融入）→ Task 3 §1②c + §2；§2.4（topic）→ Task 4 §6.0；§2.5（lint + standalone）→ Task 2 + Task 1 + Task 4 §5/§5.1/§6.3/§8.5；§3 改动面 → File Structure 表；§5 验收 → 各 task steps + Task 5；§6 风险（引导方差/过度建模/误报/standalone 滥用）→ 判据三信号合取 + standalone warning + 中粒度锚 各 task 已落实。
- **Placeholder**：无 TBD；文档 task（3/4）的措辞给要点 + 据组织（协议文字非代码，设计明确非 placeholder）；lint 测试 fixture `_fm_to_yaml` 标注"复用现有/参考现有"（实施者对照 test_lint 现有 fixture）。
- **类型一致**：standalone 全程字符串（`== "true"`），Task 1 序列化 / Task 2 lint / Task 4 SCHEMA 三处一致；`_check_isolated_source(c, inbound, findings)` 签名贯穿 spec→Task 2。
- **触 pv 边界**：Task 1/2（engine）不触 pv；Task 3/4（协议）触 pv；Task 5 回填。回填依赖 3/4 定型。

## 执行选择

Plan complete and saved to `docs/superpowers/plans/2026-08-01-bl37-knowledge-compilation-deep-modeling.md`。两种执行方式：

1. **Subagent-Driven（推荐）** — 每 task 派 fresh subagent + task review，快迭代
2. **Inline Execution** — 本 session 内 executing-plans 批量执行 + checkpoint

Which approach?
