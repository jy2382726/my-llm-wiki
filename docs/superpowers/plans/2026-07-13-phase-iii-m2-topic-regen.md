# Phase III · M2 topic 自动化（F4 refresh + regen 归并）实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: 用 `superpowers:subagent-driven-development`（推荐，每 Task 派新 subagent + 两段评审）或 `superpowers:executing-plans`（批量 + checkpoint）按 Task 逐个实施。步骤用 `- [ ]` 勾选跟踪。**触碰 wiki 卡的 Task（T8）必须走 `compile.py --commit` 或 `lint.py --refresh-topics`（显式写动作），不得手改 `wiki/` 卡。**

**来源 spec：** [`../specs/2026-07-13-phase-iii-backlog.md`](../specs/2026-07-13-phase-iii-backlog.md) §F4（topic 自动重生：refresh + regen 归并，两入口）。F4 为骨架（核心决策 + 改动范围 + 风险已定），详细规格本 plan 细化。

**Goal:** 把 Phase II 延期的 `lint.py --refresh-topics`（tag 漂移手动刷）与 compile 期 topic 自动重生归并为**同一机制、两入口**：① `compile.py --commit` 后自动重生全库 topic 卡的 **zone ①静态成员列表 + zone ②Dataview TABLE**（前两区）；② `lint.py --refresh-topics` 手动触发（compile 间手改 tag 时刷前两区）。两入口复用同一重生函数（DRY）。**zone ③核心导读嵌入（`![[slug]]`）由 agent 手编，机械重生不触碰**。

**Architecture:** 重生逻辑全部落 `compile.py`（已有 `_iter_wiki_cards` / `_parse_card_text` / `_serialize_frontmatter` / `_write_manifest` / `load_manifest` 等基础设施，M1+M3 后）。核心是一个**纯函数** `_regen_topic_body`：以 Dataview 围栏块为唯一锚点，切出 `intro + zone① + zone② + tail(③)`，重写前两区、原样保留 tail。成员按 `tag-of` 反查（含子 tag），定位句**派生自成员卡 `summary`**（M1 F2 已落）。lint.py 只新增「手动入口」路由（import compile 的共享函数）。**不加 lint rule**（13 rule 不变）；**不碰 zone ③**；**不 bump `updated`**（机械重组非语义编辑，同 SCHEMA §14 `## 相关` 精神）。

**Tech Stack:** Python 3（runtime 零依赖，stdlib 优先：`pathlib` / `re` / `hashlib`）+ pytest（dev 依赖）。无新依赖。

---

## 全局约束

下列为项目级硬约束，每个 Task 隐含包含（引用时只标 §X / 文件，不复述）：

- **语言中文**（根 `CLAUDE.md` 铁律）；代码 / 标识符 / 专有名词（RAG、slug、`tag-of`、`summary`、`_regen_topic_body`、`--refresh-topics` 等）保留英文。
- **spec 是唯一真相源（当前 v1.5）**：本模块**不升 spec 版本**——F4 的两入口归并 / 只生前两区 / 不碰③导读 / 定位句派生 summary 已在 spec §F4 敲定，本 plan 只细化实现，不重开决策。
- **契约纪律（铁律）**：契约变更「**先 spec 后 SCHEMA/AGENTS 后代码**」。本模块无 spec 改动；SCHEMA/AGENTS 释义补充（T1/T2）先于代码（T3+）。
- **双仓 commit 规约**（cwd = 产品 repo 根 `my-llm-wiki/`，每条 bash 命令显式锚定 cwd，LEARNINGS L10）：
  - 产品 repo（本 plan）：`git add <path> && git commit -m "..."`
  - vault repo（`vault/wiki/SCHEMA.md` / `vault/AGENTS.md` / `vault/.scripts/*` / vault 卡）：`git -C vault add <path> && git -C vault commit -m "..."`
- **改 wiki 卡走显式写动作**（AGENTS §3 / F4）：T8 domain-ai-rag 跟进由 `lint.py --refresh-topics` 触发（已同步 manifest），不手改 `wiki/`。本模块 T3–T7 不直接改真实 wiki 卡（纯函数 + 集成 + 单元测试用 tmp_path fixture）。
- **runtime 零依赖**（stdlib 优先）：本模块只用 `pathlib`/`re`/`hashlib`，**不加任何依赖**。
- **AGENTS.md <200 行（R2）**：当前 149 行，T2 加约 3 行 → 约 152 行，余量充足。
- **TDD**：pytest 在 `vault/.scripts/`（`from compile import ...` / `from lint import ...`，同目录直 import）；代码 Task 走 RED→GREEN→commit；fixture 用 pytest 内建 `tmp_path`。
- **越界守则**：每行改动可追溯到 spec F4 明确需求；「顺手做个 X」默认否决。
- **不动 zone ③**：重生只改前两区；若 topic 卡无③导读，重生**不补**③（③是 agent 手编，spec F4 红线）。
- **lint rule 序**：M2 **不加 lint rule**（13 rule 不变，M1 后基线）。

---

## 文件结构（落点清单）

| 路径 | 创建/修改 Task | 仓 | 责任 |
|------|-----------|:---:|------|
| `vault/wiki/SCHEMA.md` | T1（改：§6.4 释义） | vault | 卡片契约·补 topic 重生约定（机械生前两区、不碰③） |
| `vault/AGENTS.md` | T2（改：§2.6 补段） | vault | 编译协议·补 topic 重生约定 |
| `vault/.scripts/compile.py` | T3/T4/T5/T6（zone 构造 + body 重建 + 成员反查 + 共享重生函数 + commit_session 集成） | vault | topic 前两区机械重生·主战场 |
| `vault/.scripts/test_compile.py` | T3/T4/T5/T6 | vault | compile TDD 测试 |
| `vault/.scripts/lint.py` | T7（`--refresh-topics` 实现 + docstring/usage 更新） | vault | 手动入口·调 compile 共享函数 |
| `vault/.scripts/test_lint.py` | T7 | vault | lint TDD 测试 |
| `vault/wiki/topics/domain-ai-rag.md` | T8（regen 后跟进验证） | vault | 真实 topic 卡·重生后核对 |

**lint rule 枚举演进**：M1 后 13 rule。**M2 不加 lint rule**（F4 是 compile 期重组 + lint 手动入口，均不引入新 lint 检查）。13 rule 不变。

**commit_session 字段语义**（F4 增量）：被 regen 改动的 topic 卡，manifest `content_hash` 同步到新磁盘字节；`updated` **不 bump**（机械重组）；`last_session` **不改**（反映 agent 语义编辑历史，regen 是机械重整）。

---

## Task 序列（依赖序）

**T1（SCHEMA）→ T2（AGENTS）→ T3（zone 构造纯函数）→ T4（body 重建纯函数）→ T5（成员反查 + 共享重生函数）→ T6（commit_session 集成 compile 期入口）→ T7（lint --refresh-topics 手动入口）→ T8（domain-ai-rag 跟进 + 模块回归）**

依赖链内严格顺序：契约（T1/T2）→ 纯函数（T3/T4，无副作用）→ 共享函数（T5，依赖 T3/T4）→ 两入口（T6/T7，依赖 T5）→ 真实卡跟进（T8，依赖 T6/T7）。**无 step 0**（M2 低风险，依赖 M1 三区结构已落地，机械生前两区、不碰③，手册 §1.7）。

---

### Task 1：SCHEMA §6.4 释义补充（topic 前两区机械重生）

**Files:**
- Modify: `vault/wiki/SCHEMA.md`（§6.4 末尾现有 `> topic 枢纽页三区结构…` 注释段之后追加一段 F4 释义）

**Interfaces:**
- Consumes: spec §F4（两入口归并 / 机械生前两区 / 不碰③ / 定位句派生 summary）。
- Produces: SCHEMA §6.4 重生约定 —— T3–T7 代码 + T8 跟进的契约依据。

- [ ] **Step 1：定位 §6.4 末尾注释段**

读 `vault/wiki/SCHEMA.md`，定位 §6.4 末尾（§6.5 `### 6.5 comparison` 之前）这句注释：

```
> topic 枢纽页**三区结构**（spec §5.5 v1.4）：① 静态成员列表（Agent 可读链接，编译期双写，**全量**）② Dataview 动态表（人类扫全貌，`TABLE title, status, confidence`，`WHERE` 排除自身）③ 核心导读嵌入（`![[slug]]` 整篇嵌入，人类精读；agent 编制时按主题重要性**自选若干、非全量**）。结构完整性由 lint `topic_structure` 规则保障（T10）。
```

- [ ] **Step 2：在该注释段之后追加一段 F4 释义**

在上述 `> topic 枢纽页三区结构…` 注释段**之后**（§6.5 之前）追加：

```
> **前两区机械重生（F4 · compile.py）**：zone ①静态成员列表 + ②Dataview 表由 `compile.py` 机械重生——① `--commit` 后自动重生全库 topic 卡的前两区（成员按 `tag-of` 反查全库含子 tag，定位句派生成员卡 `summary`）；② `lint.py --refresh-topics` 手动触发（compile 间手改 tag 时刷前两区）。两入口复用同一重生函数（DRY）。zone ③核心导读嵌入由 agent 手编，机械重生**不触碰**；重生只改前两区，③原样保留。重生不 bump `updated`（机械重组非语义编辑，§14）。
```

- [ ] **Step 3：验证（grep 命中 + 无残留）**

```bash
cd /e/AIProject/my-llm-wiki
grep -n "前两区机械重生" vault/wiki/SCHEMA.md          # 预期 §6.4 命中
grep -n "refresh-topics\|派生成员卡.*summary" vault/wiki/SCHEMA.md   # 预期命中
```

- [ ] **Step 4：验证闭环（按手册 §1.9）**

1. 自验：Step 3 grep 命中。
2. `/code-review`（effort=low，纯文档）：扫 diff 查 verbatim 准确（em dash `—` / 反引号 / `![[slug]]` 字符级正确）。预期 🔴🟡 = 0。
3. 🔴🟡 清零 → commit；🔵 minor 入 `docs/prompts/phase-iii-minor-backlog.md`。

- [ ] **Step 5：commit（vault 仓）**

```bash
git -C vault add wiki/SCHEMA.md && git -C vault commit -m "docs(schema): §6.4 补 topic 前两区机械重生约定（F4 · 两入口 / 不碰③ / 派生 summary）"
```

**验证门 T1：** grep 命中「前两区机械重生」；§6.4 含 F4 释义；无 spec 改动（本模块不升 spec）。
**风险：** 无（纯文档释义补充）。

---

### Task 2：AGENTS §2.6 补 topic 重生约定

**Files:**
- Modify: `vault/AGENTS.md`（§2.6 末尾，`结构完整性（缺区）由 lint.py:topic_structure 兜底（§6）。` 之后追加一段）

**Interfaces:**
- Consumes: T1 SCHEMA §6.4 重生约定。
- Produces: AGENTS §2.6 重生协议（约束 agent：知悉前两区会被机械重生，③ 自己维护）。

- [ ] **Step 1：在 AGENTS.md §2.6 末尾追加重生段**

读 `vault/AGENTS.md` §2.6，定位其末句：

```
**导读选卡启发式**：① 该主题的 concept 定义卡（必选）；② 奠基/关键 source；③ 直接相关的 comparison / decision。嵌入只服务人类视图——Agent 检索读到 `![[slug]]` 字符串**不展开**，不影响检索链 token。结构完整性（缺区）由 `lint.py:topic_structure` 兜底（§6）。
```

在其后追加（精炼，守 <200 行 R2）：

```

**前两区机械重生（F4）**：zone ①②由 `compile.py` 机械重生（`--commit` 后自动 + `lint.py --refresh-topics` 手动）——成员按 `tag-of` 反查全库（含子 tag），定位句派生成员卡 `summary`，Dataview 用 `#<tag-of>` + `WHERE file.name != "<本卡 slug>"`。zone ③导读嵌入是 agent 语义选卡，**重生不触碰**——重生只改前两区，③原样保留。agent 编 topic 时写全三区；之后改了成员卡的 tag / summary，下次 `--commit` 或手动 `--refresh-topics` 自动刷前两区。
```

- [ ] **Step 2：验证行数（R2）**

```bash
wc -l vault/AGENTS.md    # 预期 <200（当前 149 + 本段约 3 行 ≈ 152）
```

- [ ] **Step 3：验证闭环（按手册 §1.9）**

1. 自验：Step 2 `wc -l` <200；含重生段。
2. `/code-review`（effort=low，纯文档）：核对 verbatim（em dash / 反引号 / `![[slug]]`）。预期 🔴🟡 = 0。
3. 🔴🟡 清零 → commit；🔵 minor 入 backlog。

- [ ] **Step 4：commit（vault 仓）**

```bash
git -C vault add AGENTS.md && git -C vault commit -m "docs(agents): §2.6 补 topic 前两区机械重生约定（F4）"
```

**验证门 T2：** `wc -l` <200；§2.6 含重生段（两入口 / 不碰③ / 派生 summary）。
**风险：** R2（<200 行）—— Step 2 自检；余量充足。

---

### Task 3：compile.py zone 构造纯函数（TDD）

**Files:**
- Modify: `vault/.scripts/compile.py`（新增 `_ZONE1_HEADER` / `_ZONE2_HEADER` 常量 + `_build_topic_static_list` / `_build_topic_dataview` 纯函数）
- Test: `vault/.scripts/test_compile.py`（加 zone 构造测试）

**Interfaces:**
- Consumes: T1 SCHEMA §6.4 canonical 三区格式（zone① header / zone② `TABLE title, status, confidence FROM #<tag-of> WHERE file.name != "<slug>" SORT file.name ASC`）。
- Produces:
  - `_build_topic_static_list(members)`：members = list[(slug, summary)]，返回 zone① 文本（canonical header + 全量 `- [[slug]] — summary`，按入参序）。
  - `_build_topic_dataview(topic_slug, tag_of)`：返回 zone② 文本（canonical header + Dataview 围栏块）。

> **em dash 约定（L9 预警）**：zone① 每行 `- [[slug]] — summary` 的 `—` 是 **em dash U+2014**（与 `regen_index` 的 `f"- {slug} — {title}"` 及 SCHEMA §6.4 一致，非 en dash / 连字符）。下文代码块的 `—` 均为 em dash。

- [ ] **Step 1：写失败测试（RED）**

在 `vault/.scripts/test_compile.py` 末尾加 F4 zone 构造区段：

```python
# ============================================================================
# Phase III · M2 · F4 — topic zone 构造纯函数（_build_topic_static_list / _build_topic_dataview）
# ============================================================================
from compile import _build_topic_static_list, _build_topic_dataview


def test_build_topic_static_list_with_summaries(tmp_path):
    """F4：zone① 全量成员，每行 [[slug]] — summary。"""
    members = [("zeta", "Z 摘要"), ("alpha", "A 摘要"), ("mid", "M 摘要")]
    out = _build_topic_static_list(members)
    assert out.startswith("## 成员卡（静态列表 · Agent 可读，编译期双写 · 全量）")
    assert "- [[zeta]] — Z 摘要" in out
    assert "- [[alpha]] — A 摘要" in out


def test_build_topic_static_list_empty_members(tmp_path):
    """F4：无成员 → 占位行（暂无成员卡）。"""
    out = _build_topic_static_list([])
    assert "（暂无成员卡）" in out


def test_build_topic_static_list_member_without_summary(tmp_path):
    """F4：成员缺 summary → 行不追加 — 后缀（防御；M1 后 summary 必填此分支极少）。"""
    members = [("nosum", "")]
    out = _build_topic_static_list(members)
    assert "- [[nosum]]" in out
    assert "- [[nosum]] —" not in out   # 不留尾随分隔符


def test_build_topic_dataview_canonical_format(tmp_path):
    """F4：zone② = canonical header + TABLE title,status,confidence FROM #tag WHERE!=slug SORT。"""
    out = _build_topic_dataview("domain-ai-rag", "domain/ai/rag")
    assert out.startswith("## 成员卡（Dataview 表 · 人类扫全貌，实时刷新）")
    assert "```dataview" in out and "```" in out
    assert "TABLE title, status, confidence" in out
    assert "FROM #domain/ai/rag" in out
    assert 'WHERE file.name != "domain-ai-rag"' in out
    assert "SORT file.name ASC" in out
```

- [ ] **Step 2：跑测试，确认失败**

```bash
cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -k "build_topic" -v
```
预期：FAIL（`_build_topic_static_list` / `_build_topic_dataview` 未实现 → ImportError）。

- [ ] **Step 3：实现 zone 构造函数（GREEN）**

在 `vault/.scripts/compile.py` 的 F9 序列化器区段之后（`_serialize_frontmatter` 之后、`_iter_wiki_cards` 的 T5b 区段之前）加 F4 topic 重生区段：

```python
# ---- F4 topic 前两区机械重生（spec §F4 / SCHEMA §6.4）------------------------
# compile 期（--commit 后）自动 + lint.py --refresh-topics 手动，两入口复用同一函数（DRY）。
# zone ①静态列表 + ②Dataview 机械生；zone ③导读嵌入 agent 手编，重生不触碰。
# 成员按 tag-of 反查（含子 tag）；定位句派生成员卡 summary。不 bump updated（机械重组）。
# ------------------------------------------------------------------------------

# zone canonical 标题（SCHEMA §6.4）。
_ZONE1_HEADER = "## 成员卡（静态列表 · Agent 可读，编译期双写 · 全量）"
_ZONE2_HEADER = "## 成员卡（Dataview 表 · 人类扫全貌，实时刷新）"


def _build_topic_static_list(members):
    """构造 zone① 静态成员列表文本（SCHEMA §6.4）。
    members: list[(slug, summary)]（已按 slug 字典序；调用方 sort）。
    每行 `- [[slug]] — <summary>`（em dash U+2014，与 regen_index 一致）；
    成员缺 summary → `- [[slug]]`（不留尾随分隔符）；空列表 → 占位「（暂无成员卡）」。"""
    lines = [_ZONE1_HEADER, ""]
    for slug, summary in members:
        summary = (summary or "").strip()
        if summary:
            lines.append(f"- [[{slug}]] — {summary}")
        else:
            lines.append(f"- [[{slug}]]")
    if not members:
        lines.append("（暂无成员卡）")
    return "\n".join(lines)


def _build_topic_dataview(topic_slug, tag_of):
    """构造 zone② Dataview TABLE 文本（SCHEMA §6.4）。
    `TABLE title, status, confidence FROM #<tag-of> WHERE file.name != "<slug>" SORT file.name ASC`。"""
    return "\n".join([
        _ZONE2_HEADER, "",
        "```dataview",
        "TABLE title, status, confidence",
        f"FROM #{tag_of}",
        f'WHERE file.name != "{topic_slug}"',
        "SORT file.name ASC",
        "```",
    ])
```

- [ ] **Step 4：跑测试通过（GREEN）**

```bash
cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -k "build_topic" -v
```
预期：PASS（4 个 zone 构造测试）。

- [ ] **Step 5：lint 全库**

```bash
cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py
```
预期：0 新缺陷（纯新增函数，不触 lint rule；仅 `confidence_collapse` 统计警告）。

- [ ] **Step 6：验证闭环（按手册 §1.9）**

1. 自验：Step 4 pytest PASS + Step 5 lint 0 新缺陷。
2. `/code-review`（effort=low，纯函数无副作用）：核对 Dataview 块格式与 SCHEMA §6.4 verbatim 一致（`TABLE title, status, confidence` / `FROM #` / `WHERE file.name !=` / `SORT file.name ASC`）；em dash U+2014。
3. 🔴🟡 → 本 Task 内修复 → 重跑 `/code-review` 确认清零。
4. 🔵 minor → 入 backlog。

- [ ] **Step 7：commit（vault 仓）**

```bash
git -C vault add .scripts/compile.py .scripts/test_compile.py && git -C vault commit -m "feat(compile): F4 topic zone①② 构造纯函数（_build_topic_static_list / _build_topic_dataview）"
```

**验证门 T3：** 4 个 zone 构造测试 PASS + 既有全绿 + lint 0 新缺陷。
**风险：** em dash 字符（L9）—— Step 3 用 em dash U+2014，code-review codepoint 核对。

---

### Task 4：compile.py body 重建纯函数（TDD · 以 Dataview 块为锚点）

**Files:**
- Modify: `vault/.scripts/compile.py`（新增 `_DATAVIEW_BLOCK_RE` / `_STATIC_LINK_RE` 常量 + `_strip_trailing_static_section` / `_regen_topic_body` 纯函数）
- Test: `vault/.scripts/test_compile.py`（加 body 重建测试）

**Interfaces:**
- Consumes: T3 `_build_topic_static_list` / `_build_topic_dataview`。
- Produces: `_regen_topic_body(topic_slug, tag_of, members, old_body) -> str`：重写 zone①②、保留 intro + zone③（tail）。无 Dataview 锚点 → 返回 old_body 不变（lint `topic_structure` 另报）。

> **锚点策略**：Dataview 围栏块（三反引号 dataview ... 三反引号）是 topic 卡唯一机械可辨的结构标志。`tail` = Dataview 块闭合三反引号之后全部（zone ③ + 余），原样保留；`head` = Dataview 块之前，剥其末尾 `## ` 节（zone ①，判据：该节含非围栏静态 `[[(?<!!)` 链接）。重组 = `intro + zone① + zone② + tail`。

- [ ] **Step 1：写失败测试（RED）**

在 `vault/.scripts/test_compile.py` 的 F4 zone 构造区段之后加 body 重建区段：

```python
# ============================================================================
# Phase III · M2 · F4 — topic body 重建（_regen_topic_body · 以 Dataview 块为锚点）
# ============================================================================
from compile import _regen_topic_body


def _topic_body_with(dv_block, static_section="", embed_section="## 核心导读\n\n![[keep-a]]\n"):
    """组装 topic body 测试骨架：intro + 可选 zone① + zone②(DV) + zone③(embed)。"""
    intro = "# T\n\nintro para.\n"
    parts = [intro]
    if static_section:
        parts.append(static_section)
    parts.append("## 成员卡（Dataview 表）\n\n" + dv_block)
    if embed_section:
        parts.append(embed_section)
    return "\n\n".join(parts) + "\n"


def test_regen_topic_body_replaces_zone1_and_preserves_zone3(tmp_path):
    """F4：重生替换 zone①（含旧成员）+ zone②，zone③嵌入原样保留。"""
    dv = '```dataview\nTABLE title\nFROM #domain/x\nWHERE file.name != "t1"\n```'
    old_static = "## 静态成员卡\n\n- [[old]] — stale text\n- [[gone]] — removed\n"
    body = _topic_body_with(dv, static_section=old_static)
    members = [("alpha", "A 摘要"), ("beta", "B 摘要")]
    new_body = _regen_topic_body("t1", "domain/x", members, body)
    assert "- [[alpha]] — A 摘要" in new_body
    assert "- [[beta]] — B 摘要" in new_body
    assert "stale text" not in new_body
    assert "[[gone]]" not in new_body
    assert "TABLE title, status, confidence" in new_body
    assert "FROM #domain/x" in new_body
    assert "## 核心导读" in new_body
    assert "![[keep-a]]" in new_body


def test_regen_topic_body_canonical_zone_headers(tmp_path):
    """F4：重生后 zone①② header 归一到 SCHEMA §6.4 canonical（即便旧 header 不同名）。"""
    dv = "```dataview\nTABLE title FROM #domain/x\n```"
    old_static = "## 静态成员卡（编译期双写，Agent 可读）\n\n- [[a]] — x\n"
    body = _topic_body_with(dv, static_section=old_static)
    new_body = _regen_topic_body("t1", "domain/x", [("a", "x")], body)
    assert "## 成员卡（静态列表 · Agent 可读，编译期双写 · 全量）" in new_body
    assert "## 成员卡（Dataview 表 · 人类扫全貌，实时刷新）" in new_body


def test_regen_topic_body_inserts_zone1_when_missing(tmp_path):
    """F4：缺 zone①（intro 直接接 DV）→ 重生补 zone①。"""
    dv = "```dataview\nTABLE title FROM #domain/x\n```"
    body = _topic_body_with(dv, static_section="")
    new_body = _regen_topic_body("t1", "domain/x", [("a", "A 摘要")], body)
    assert "- [[a]] — A 摘要" in new_body
    assert "## 核心导读" in new_body


def test_regen_topic_body_no_dataview_returns_unchanged(tmp_path):
    """F4：无 Dataview 锚点 → body 原样返回（不重生；lint topic_structure 另报缺区）。"""
    body = "# T\n\nintro\n\n## 静态\n- [[a]]\n\n## 导读\n![[a]]\n"
    new_body = _regen_topic_body("t1", "domain/x", [("a", "A")], body)
    assert new_body == body


def test_regen_topic_body_preserves_intro_paragraphs(tmp_path):
    """F4：intro（# title + 段落，无 ## ）原样保留。"""
    dv = "```dataview\nTABLE title FROM #domain/x\n```"
    body = ("# T\n\n这是 intro 第一段。\n\n这是 intro 第二段。\n\n"
            "## 静态\n- [[a]] — x\n\n## 成员卡（Dataview 表）\n\n" + dv + "\n\n## 导读\n![[a]]\n")
    new_body = _regen_topic_body("t1", "domain/x", [("a", "x")], body)
    assert "这是 intro 第一段。" in new_body
    assert "这是 intro 第二段。" in new_body
```

- [ ] **Step 2：跑测试，确认失败**

```bash
cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -k "regen_topic_body" -v
```
预期：FAIL（`_regen_topic_body` / `_strip_trailing_static_section` 未实现 → ImportError）。

- [ ] **Step 3：实现 body 重建函数（GREEN）**

在 `vault/.scripts/compile.py` 的 F4 topic 区段（T3 加的 `_build_topic_dataview` 之后）追加。**注意**：下文 `_DATAVIEW_BLOCK_RE` 的正则含三反引号字面量，`r"```dataview[\s\S]*?```"` 匹配首个 dataview 围栏块到其闭合三反引号：

```python
# Dataview 围栏块（zone② 锚点）：匹配 ```dataview ... ``` ，非贪婪到首个闭合三反引号。
# IGNORECASE 容忍 ```dataviewjs（topic 卡用 ```dataview，防御性放宽）。
_DATAVIEW_BLOCK_RE = re.compile(r"```dataview[\s\S]*?```", re.IGNORECASE)
# 静态成员列表链接 [[slug]]（负向后顾排除 ![[嵌入]]；与 lint._STATIC_LINK_RE 同义）。
_STATIC_LINK_RE = re.compile(r"(?<!!)\[\[")


def _strip_trailing_static_section(head):
    """从 head（Dataview 块之前的文本）剥除末尾的 zone① `## ` 节。
    判据：head 中最后一个 `## ` 开头的节，若其文本含非围栏静态 [[ ]] 链接 → 视为 zone①，剥除；
    否则（无 ## 节 / 末节无静态链接）→ 原样返回（保守，不误伤 intro 内容）。
    返回剥除后的 head（rstrip 尾空白）。"""
    lines = head.split("\n")
    last_sec_idx = None
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].startswith("## "):
            last_sec_idx = i
            break
    if last_sec_idx is None:
        return head
    section_text = "\n".join(lines[last_sec_idx:])
    if _STATIC_LINK_RE.search(section_text):
        return "\n".join(lines[:last_sec_idx]).rstrip()
    return head


def _regen_topic_body(topic_slug, tag_of, members, old_body):
    """重写 topic 卡 body 的 zone①②，保留 intro + zone③（SCHEMA §6.4 / spec §F4）。
    以 Dataview 围栏块为唯一锚点：tail=DV 块之后（zone③ + 余，原样）；head=DV 块之前，
    剥其末尾 zone① 节得 intro。重组 = intro + zone① + zone② + tail。
    无 Dataview 锚点 → 返回 old_body 不变（不重生；lint topic_structure 另报）。"""
    zone1 = _build_topic_static_list(members)
    zone2 = _build_topic_dataview(topic_slug, tag_of)
    dv = _DATAVIEW_BLOCK_RE.search(old_body)
    if not dv:
        return old_body
    tail = old_body[dv.end():].strip("\n")
    head = old_body[:dv.start()].rstrip()
    intro = _strip_trailing_static_section(head).rstrip()
    parts = [p for p in (intro, zone1, zone2, tail) if p]
    return "\n\n".join(parts) + "\n"
```

- [ ] **Step 4：跑测试通过（GREEN）**

```bash
cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -k "regen_topic_body" -v
```
预期：PASS（5 个 body 重建测试）。

- [ ] **Step 5：lint 全库**

```bash
cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py
```
预期：0 新缺陷。

- [ ] **Step 6：验证闭环（按手册 §1.9）**

1. 自验：Step 4 pytest PASS + Step 5 lint 0 新缺陷。
2. `/code-review`（effort=medium）：重点核：① 锚点策略正确（DV 块切分 / tail 保留 / head 剥 zone①）；② `_strip_trailing_static_section` 保守判据（末节无静态链接时不剥，防误伤 intro）；③ 无 DV 锚点返回不变（不破坏无 DV 的卡）；④ `(?<!!)` 负向后顾正则在 Python `re` 可用（与 lint._STATIC_LINK_RE 一致，已验）。
3. 🔴🟡 → 本 Task 内修复 → 重跑确认清零。
4. 🔵 minor → 入 backlog。

- [ ] **Step 7：commit（vault 仓）**

```bash
git -C vault add .scripts/compile.py .scripts/test_compile.py && git -C vault commit -m "feat(compile): F4 _regen_topic_body（Dataview 锚点 · 重写 zone①② / 保留 zone③）"
```

**验证门 T4：** 5 个 body 重建测试 PASS（替换①②保③ / canonical header / 缺①补① / 无 DV 不动 / intro 保留）+ 既有全绿 + lint 0 新缺陷。
**风险：** 锚点策略是本模块唯一难点 —— TDD 5 fixture 覆盖（标准 / 缺① / 无 DV / intro 多段 / header 归一）；`_strip_trailing_static_section` 保守判据防误伤 intro。

---

### Task 5：compile.py 成员反查 + 共享重生函数（TDD）

**Files:**
- Modify: `vault/.scripts/compile.py`（新增 `_find_topic_members` + `_replace_body_preserving_fm` + `_regen_topics_two_zones`）
- Test: `vault/.scripts/test_compile.py`（加成员反查 + 重生函数测试）

**Interfaces:**
- Consumes: T4 `_regen_topic_body`；`_iter_wiki_cards` / `_parse_card_text`（已存在）。
- Produces:
  - `_find_topic_members(vault_root, tag_of, exclude_slug) -> list[tuple[slug, summary]]`：按 `tag-of` 反查全库（含子 tag `tag-of/...`），排除 topic 自身，slug 字典序。
  - `_regen_topics_two_zones(vault_root) -> dict[slug, new_content_hash]`：扫全库 topic 卡，重生 zone①②、写回磁盘、返回改动卡的 `{slug: new_hash}`。**不动 manifest**（manifest 同步由调用方负责：commit_session 合并进内存 manifest；lint 自行 load+write）。

> **DRY 设计**：`_regen_topics_two_zones` 是两入口共享的核心（写卡 + 返回 hash）。manifest 同步语义在两入口不同（commit_session 已持内存 manifest；lint 从盘 load），故 core 不碰 manifest，调用方各写 3 行同步。

- [ ] **Step 1：写失败测试（RED）**

在 `vault/.scripts/test_compile.py` 的 F4 body 重建区段之后加成员反查 + 重生函数区段。先加成员反查 3 测试 + import：

```python
# ============================================================================
# Phase III · M2 · F4 — 成员反查 + 共享重生函数（_find_topic_members / _regen_topics_two_zones）
# ============================================================================
from compile import _find_topic_members, _regen_topics_two_zones


def test_find_topic_members_exact_and_subtag(tmp_path):
    """F4：成员 = tags 含 tag-of 或其子 tag（tag-of/...）；排除 topic 自身。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "exact", _fm("exact", tags="domain/x"), "# e\n")
    _write_card(v, "concepts", "sub", _fm("sub", tags="domain/x/sub"), "# s\n")
    _write_card(v, "concepts", "unrelated", _fm("unrelated", tags="domain/y"), "# u\n")
    members = _find_topic_members(str(v), "domain/x", exclude_slug="t1")
    slugs = [s for s, _ in members]
    assert "exact" in slugs and "sub" in slugs
    assert "unrelated" not in slugs
    assert "t1" not in slugs


def test_find_topic_members_sorted_by_slug(tmp_path):
    """F4：成员按 slug 字典序（确定性，与 Dataview SORT 一致）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "zeta", _fm("zeta", tags="domain/x"), "# z\n")
    _write_card(v, "concepts", "alpha", _fm("alpha", tags="domain/x"), "# a\n")
    members = _find_topic_members(str(v), "domain/x", exclude_slug="t1")
    assert [s for s, _ in members] == ["alpha", "zeta"]


def test_find_topic_members_carries_summary(tmp_path):
    """F4：成员 tuple 含 summary（供 zone① 派生定位句）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "m1",
                _fm("m1", tags="domain/x", summary="成员摘要文本"), "# m\n")
    members = _find_topic_members(str(v), "domain/x", exclude_slug="t1")
    assert members[0][1] == "成员摘要文本"
```

重生函数 4 测试（topic 卡 frontmatter 用内联字面量写，含 `type: topic` + `tag-of`，`_fm` helper 不生成这些专属字段）：

```python
def test_regen_topics_two_zones_writes_and_returns_hashes(tmp_path):
    """F4：扫 topic 卡，重生 zone①②，写回磁盘，返回 {slug: new_hash}。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "mem1",
                _fm("mem1", tags="domain/x", summary="M1 摘要"), "# m1\n")
    topic_fm = ('id: t1\ntype: topic\ntitle: T1\nsummary: hub\naliases: []\n'
                'tags: [domain/x]\ntag-of: domain/x\nstatus: stable\n'
                'confidence: high\ncreated: 2026-07-13\nupdated: 2026-07-13\nhash: ""')
    topic_body = ('# T1\n\nintro.\n\n## 静态\n- [[stale]] — old\n\n'
                  '```dataview\nTABLE title FROM #domain/x\nWHERE file.name != "t1"\n```\n\n'
                  '## 核心导读\n![[mem1]]\n')
    _write_card(v, "topics", "t1", topic_fm, topic_body)
    old_text = (v / "wiki" / "topics" / "t1.md").read_text(encoding="utf-8")
    changed = _regen_topics_two_zones(str(v))
    assert "t1" in changed
    new_text = (v / "wiki" / "topics" / "t1.md").read_text(encoding="utf-8")
    assert new_text != old_text
    assert "- [[mem1]] — M1 摘要" in new_text
    assert "[[stale]]" not in new_text
    assert "![[mem1]]" in new_text
    assert changed["t1"] == _hl.sha256(new_text.encode("utf-8")).hexdigest()


def test_regen_topics_two_zones_idempotent(tmp_path):
    """F4：二次重生无改动（已 canonical）→ 返回空 dict。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "mem1", _fm("mem1", tags="domain/x", summary="M1"), "# m\n")
    topic_fm = ('id: t1\ntype: topic\ntitle: T1\nsummary: hub\naliases: []\n'
                'tags: [domain/x]\ntag-of: domain/x\nstatus: stable\n'
                'confidence: high\ncreated: 2026-07-13\nupdated: 2026-07-13\nhash: ""')
    topic_body = ('# T1\n\nintro.\n\n## 成员卡（静态列表 · Agent 可读，编译期双写 · 全量）\n\n'
                  '- [[mem1]] — M1\n\n'
                  '```dataview\nTABLE title, status, confidence\nFROM #domain/x\n'
                  'WHERE file.name != "t1"\nSORT file.name ASC\n```\n\n'
                  '## 核心导读\n![[mem1]]\n')
    _write_card(v, "topics", "t1", topic_fm, topic_body)
    _regen_topics_two_zones(str(v))
    changed2 = _regen_topics_two_zones(str(v))
    assert changed2 == {}


def test_regen_topics_two_zones_skips_no_tagof(tmp_path):
    """F4：topic 无 tag-of → 跳过（不重生、不报错）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    topic_fm = ('id: t1\ntype: topic\ntitle: T1\nsummary: hub\naliases: []\n'
                'tags: [domain/x]\nstatus: stable\nconfidence: high\n'
                'created: 2026-07-13\nupdated: 2026-07-13\nhash: ""')
    _write_card(v, "topics", "t1", topic_fm,
                '# T1\n\n```dataview\nTABLE title FROM #domain/x\n```\n')
    assert _regen_topics_two_zones(str(v)) == {}


def test_regen_topics_two_zones_skips_non_topic_and_no_dir(tmp_path):
    """F4：非 topic 卡不扫；wiki/topics/ 不存在 → 空（不崩）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "c1", _fm("c1", tags="domain/x"), "# c\n")
    assert _regen_topics_two_zones(str(v)) == {}   # 无 topic 卡
    import shutil
    shutil.rmtree(v / "wiki" / "topics")
    assert _regen_topics_two_zones(str(v)) == {}   # 目录不存在
```

- [ ] **Step 2：跑测试，确认失败**

```bash
cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -k "find_topic_members or regen_topics_two_zones" -v
```
预期：FAIL（`_find_topic_members` / `_regen_topics_two_zones` 未实现 → ImportError）。

- [ ] **Step 3：实现成员反查 + 重生函数（GREEN）**

在 `vault/.scripts/compile.py` 的 F4 topic 区段（T4 加的 `_regen_topic_body` 之后）追加：

```python
def _find_topic_members(vault_root, tag_of, exclude_slug):
    """按 tag-of 反查全库成员卡（spec §F4 / SCHEMA §6.4）。
    成员 = 任一 tag 等于 tag-of 或以其为前缀（tag-of/...子 tag，对齐 Dataview FROM #tag 语义）。
    排除 topic 自身（exclude_slug）。返回 list[(slug, summary)]，按 slug 字典序。
    summary 取成员卡 frontmatter（缺 → ""）。"""
    if not tag_of:
        return []
    prefix = tag_of + "/"
    members = []
    for slug, _tdir, fm in _iter_wiki_cards(vault_root):
        if slug == exclude_slug:
            continue
        tags = fm.get("tags", [])
        if isinstance(tags, str):
            tags = [tags]
        hit = False
        for t in tags:
            t = str(t)
            if t == tag_of or t.startswith(prefix):
                hit = True
                break
        if hit:
            summary = fm.get("summary", "")
            summary = summary if isinstance(summary, str) else str(summary)
            members.append((slug, summary))
    members.sort(key=lambda m: m[0])
    return members


def _replace_body_preserving_fm(text, new_body):
    """重组卡文本：保留 frontmatter（首对 --- 之间，含围栏）原样，替换其后的 body。
    无 frontmatter → 返回 new_body（防御，topic 卡恒有 fm）。"""
    lines = text.split("\n")
    close_idx = None
    seen_open = False
    for i, ln in enumerate(lines):
        if ln.strip() == "---":
            if not seen_open:
                seen_open = True
            else:
                close_idx = i
                break
    if close_idx is None:
        return new_body
    fm_block = "\n".join(lines[:close_idx + 1])
    return fm_block + "\n" + new_body


def _regen_topics_two_zones(vault_root):
    """扫全库 topic 卡（wiki/topics/），重生 zone①②，写回改动的卡（spec §F4）。
    返回 {slug: new_content_hash}（仅改动的卡）。**不动 manifest**——manifest 同步由调用方负责
    （commit_session 合并进内存 manifest；lint --refresh-topics 自行 load+write）。
    topic 无 tag-of / 无 Dataview 锚点 → 跳过。幂等（二次调用对已 canonical 卡无改动）。"""
    root = Path(vault_root)
    changed = {}
    topics_dir = root / "wiki" / "topics"
    if not topics_dir.exists():
        return changed
    for card in sorted(topics_dir.glob("*.md")):
        slug = card.stem
        text = card.read_text(encoding="utf-8-sig")
        fm, old_body = _parse_card_text(text)
        if fm.get("type") != "topic":
            continue
        tag_of = fm.get("tag-of", "")
        if not tag_of or not isinstance(tag_of, str):
            continue
        members = _find_topic_members(root, tag_of, exclude_slug=slug)
        new_body = _regen_topic_body(slug, tag_of, members, old_body)
        if new_body == old_body:
            continue
        new_text = _replace_body_preserving_fm(text, new_body)
        card.write_text(new_text, encoding="utf-8")
        changed[slug] = hashlib.sha256(new_text.encode("utf-8")).hexdigest()
    return changed
```

- [ ] **Step 4：跑测试通过（GREEN）**

```bash
cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -v
```
预期：PASS（成员反查 3 + 重生函数 4 = 7 个新测试 + T3/T4 zone 测试 + 既有全绿）。

- [ ] **Step 5：lint 全库**

```bash
cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py
```
预期：0 新缺陷（纯函数 + tmp_path fixture，不碰真实 vault）。

- [ ] **Step 6：验证闭环（按手册 §1.9）**

1. 自验：Step 4 pytest PASS + Step 5 lint 0 新缺陷。
2. `/code-review`（effort=medium）：重点核：① 成员反查含子 tag（`t == tag_of or t.startswith(tag_of+"/")`）；② 排除自身；③ `_regen_topics_two_zones` 不动 manifest（DRY 分离）；④ frontmatter 原样保留（`_replace_body_preserving_fm` 只替换 body）；⑤ 幂等性（`new_body == old_body` 跳过）；⑥ 无 tag-of / 非 topic / 无目录跳过。
3. 🔴🟡 → 本 Task 内修复 → 重跑确认清零。
4. 🔵 minor → 入 backlog。

- [ ] **Step 7：commit（vault 仓）**

```bash
git -C vault add .scripts/compile.py .scripts/test_compile.py && git -C vault commit -m "feat(compile): F4 成员反查 + 共享重生函数 _regen_topics_two_zones（含子 tag / 派生 summary / 不动 manifest）"
```

**验证门 T5：** 7 个新测试 PASS（成员反查含子 tag / 排除自身 / sort / 带 summary + 重生写盘 / 幂等 / 跳过无 tag-of / 跳过非 topic+无目录）+ 既有全绿 + lint 0 新缺陷。
**风险：** 子 tag 匹配（`startswith(tag_of+"/")`）须与 Dataview `FROM #tag` 语义对齐 —— Dataview 含子 tag，本实现亦含（测试 `domain/x/sub` 命中）。

---

### Task 6：compile.py commit_session 集成 compile 期入口（TDD）

**Files:**
- Modify: `vault/.scripts/compile.py`（`commit_session` 的 `if committed:` 块，在 `_append_session_log` 之后、`_write_manifest` 之前，插 topic 重生 + manifest content_hash 同步）
- Test: `vault/.scripts/test_compile.py`（加 commit_session 集成测试）

**Interfaces:**
- Consumes: T5 `_regen_topics_two_zones`；`commit_session` 现有 `if committed:` 块（manifest.update / regen INDEX / append log / write manifest）。
- Produces: `commit_session` 在每次有 committed 卡时，自动重生全库 topic 卡前两区，改动卡的 `content_hash` 同步进 manifest（`updated`/`last_session` 不改）。

> **集成点**：在 `if committed:` 块内，`_append_session_log(...)` 之后、`_write_manifest(root, manifest)` 之前插入。此时 journal'd 卡已 `os.replace` 落盘到 wiki/（topic 成员反查读到最新），manifest 尚未最终写（可合并 topic hash 进内存 manifest，单次原子写）。

- [ ] **Step 1：写失败测试（RED，集成测试）**

在 `vault/.scripts/test_compile.py` 的 F4 重生函数区段之后加 commit_session 集成区段：

```python
# ============================================================================
# Phase III · M2 · F4 — commit_session 集成 compile 期入口（--commit 后自动重生 topic）
# ============================================================================

def test_commit_regens_topic_after_member_committed(tmp_path):
    """F4：commit 一张成员卡 → topic 卡 zone① 自动重生（含新成员 + 派生 summary）。
    topic 卡 content_hash 同步进 manifest；updated 不 bump。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "old-mem",
                _fm("old-mem", tags="domain/x", summary="老成员摘要"), "# old\n")
    topic_fm = ('id: t1\ntype: topic\ntitle: T1\nsummary: hub\naliases: []\n'
                'tags: [domain/x]\ntag-of: domain/x\nstatus: stable\n'
                'confidence: high\ncreated: 2026-07-13\nupdated: 2026-07-13\nhash: ""')
    topic_body = ('# T1\n\nintro.\n\n## 静态\n- [[old-mem]] — stale text\n\n'
                  '```dataview\nTABLE title FROM #domain/x\nWHERE file.name != "t1"\n```\n\n'
                  '## 核心导读\n![[old-mem]]\n')
    _write_card(v, "topics", "t1", topic_fm, topic_body)
    _write_manifest(v, {
        "old-mem": {"type": "concept", "origin": "manual", "raw_hashes": {},
                    "content_hash": _hl.sha256((v/"wiki"/"concepts"/"old-mem.md").read_bytes()).hexdigest(),
                    "adapter_version": "", "last_session": "", "updated": "2026-07-13"},
        "t1": {"type": "topic", "origin": "manual", "raw_hashes": {},
               "content_hash": _hl.sha256((v/"wiki"/"topics"/"t1.md").read_bytes()).hexdigest(),
               "adapter_version": "", "last_session": "", "updated": "2026-07-13"},
    })
    new_fm = ('id: member-a\ntype: concept\ntitle: Member A\nsummary: 新成员摘要\n'
              'aliases: []\ntags: [domain/x]\nstatus: stable\n'
              'created: 2026-07-13\nupdated: 2026-07-13\nhash: ""')
    _write_staging_full(v, "member-a", new_fm, body="# Member A\n")
    _write_journal(v, sid="cm1", card="member-a",
                   new_content_hash=_staging_hash(v, "member-a"), action="created")
    commit_session("cm1", str(v))
    topic_after = (v / "wiki" / "topics" / "t1.md").read_text(encoding="utf-8")
    assert "- [[old-mem]] — 老成员摘要" in topic_after
    assert "- [[member-a]] — 新成员摘要" in topic_after
    assert "stale text" not in topic_after
    assert "![[old-mem]]" in topic_after
    m = load_manifest(vault_root=str(v))
    new_t1_hash = _hl.sha256((v/"wiki"/"topics"/"t1.md").read_bytes()).hexdigest()
    assert m["t1"]["content_hash"] == new_t1_hash
    assert m["t1"]["updated"] == "2026-07-13"      # 不 bump


def test_commit_no_topics_noop(tmp_path):
    """F4：vault 无 topic 卡时 commit → 不崩、正常提交。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_staging_card(v, "foo")
    _write_journal(v, sid="cn1", card="foo", new_content_hash=_staging_hash(v, "foo"))
    result = commit_session("cn1", str(v))
    assert "foo" in result["committed"]


def test_commit_topic_member_change_reflected(tmp_path):
    """F4：commit 新增一张 domain/x 成员卡 → topic 静态列表随之含新成员。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    topic_fm = ('id: t1\ntype: topic\ntitle: T1\nsummary: hub\naliases: []\n'
                'tags: [domain/x]\ntag-of: domain/x\nstatus: stable\n'
                'confidence: high\ncreated: 2026-07-13\nupdated: 2026-07-13\nhash: ""')
    topic_body = ('# T1\n\nintro.\n\n## 静态\n（暂无）\n\n'
                  '```dataview\nTABLE title FROM #domain/x\nWHERE file.name != "t1"\n```\n\n'
                  '## 核心导读\n![[switcher]]\n')
    _write_card(v, "topics", "t1", topic_fm, topic_body)
    _write_manifest(v, {
        "t1": {"type": "topic", "origin": "manual", "raw_hashes": {},
               "content_hash": _hl.sha256((v/"wiki"/"topics"/"t1.md").read_bytes()).hexdigest(),
               "adapter_version": "", "last_session": "", "updated": "2026-07-13"},
    })
    new_fm = ('id: switcher\ntype: concept\ntitle: Switcher\nsummary: 切换者\n'
              'aliases: []\ntags: [domain/x]\nstatus: stable\n'
              'created: 2026-07-13\nupdated: 2026-07-13\nhash: ""')
    _write_staging_full(v, "switcher", new_fm, body="# S\n")
    _write_journal(v, sid="cs1", card="switcher",
                   new_content_hash=_staging_hash(v, "switcher"), action="created")
    commit_session("cs1", str(v))
    topic_after = (v / "wiki" / "topics" / "t1.md").read_text(encoding="utf-8")
    assert "- [[switcher]] — 切换者" in topic_after
```

- [ ] **Step 2：跑测试，确认失败**

```bash
cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -k "commit_regens_topic or commit_no_topics or commit_topic_member_change" -v
```
预期：FAIL（commit_session 未集成 topic 重生 → topic 卡 zone① 不变、断言找不到新成员）。

- [ ] **Step 3：集成进 commit_session（GREEN）**

在 `vault/.scripts/compile.py` 的 `commit_session` 内，找到 `if committed:` 块（T5d 区段）。定位 `_append_session_log(...)` 之后、`_write_manifest(root, manifest)` 之前的两行：

```python
        _append_session_log(root / "wiki" / "log.md", sid, log_raw_to_sha,
                            committed, total_tokens, log_models)

        _write_manifest(root, manifest)                       # manifest/hash 正本最后写
```

改为（在两者之间插 F4 topic 重生 + manifest content_hash 同步）：

```python
        _append_session_log(root / "wiki" / "log.md", sid, log_raw_to_sha,
                            committed, total_tokens, log_models)

        # F4 topic 前两区机械重生（compile 期入口 · spec §F4）：扫全库 topic 卡，
        # 重生 zone①静态列表 + zone②Dataview（成员按 tag-of 反查，定位句派生 summary），
        # 写回 wiki/topics/。改动的 topic 卡 content_hash 同步进 manifest（updated / last_session
        # 不改——机械重组非语义编辑）。此时 journal'd 卡已落盘，成员反查读到最新。
        topic_changes = _regen_topics_two_zones(str(root))
        for tslug, new_hash in topic_changes.items():
            if tslug in manifest:
                manifest[tslug]["content_hash"] = new_hash

        _write_manifest(root, manifest)                       # manifest/hash 正本最后写
```

- [ ] **Step 4：跑测试通过（GREEN）**

```bash
cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -v
```
预期：PASS（3 个新集成测试 + T3/T4/T5 + 既有全绿）。

- [ ] **Step 5：lint 全库**

```bash
cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py
```
预期：0 新缺陷（compile.py 改动不触 lint rule）。

- [ ] **Step 6：验证闭环（按手册 §1.9）**

1. 自验：Step 4 pytest PASS + Step 5 lint 0 新缺陷。
2. `/code-review`（**effort=high**，触 commit_session 核心路径）：重点核：① topic 重生在 `_append_session_log` 之后、`_write_manifest` 之前（journal'd 卡已落盘 → 成员反查读最新）；② manifest content_hash 同步仅对 `tslug in manifest`（未注册 topic 卡跳过，lint manifest_missing_entry 另报）；③ `updated`/`last_session` 不改（机械重组）；④ 无 topic 卡时 `_regen_topics_two_zones` 返回空、不影响既有 commit 流程；⑤ 既有 happy path / suspect / bump 测试无回归。
3. 🔴🟡 → 本 Task 内修复 → 重跑确认清零。
4. 🔵 minor → 入 backlog。

- [ ] **Step 7：commit（vault 仓）**

```bash
git -C vault add .scripts/compile.py .scripts/test_compile.py && git -C vault commit -m "feat(compile): F4 commit_session 集成 compile 期 topic 重生（--commit 后自动刷前两区 + manifest 同步）"
```

**验证门 T6：** 3 个集成测试 PASS（commit 成员→topic 重生 + 无 topic 不崩 + 成员 tag 变更反映）+ 既有 commit_session 测试无回归 + lint 0 新缺陷。
**风险：** 集成 commit_session 核心路径 —— effort=high code-review；topic 重生位置（log 后 / manifest 前）保证成员反查读最新 + manifest 单次原子写。

---

### Task 7：lint.py --refresh-topics 手动入口（TDD）

**Files:**
- Modify: `vault/.scripts/lint.py`（`main` 的 `--refresh-topics` 分支：从「配套延期退出 1」改为调 compile 共享函数 + 同步 manifest；import 行加 `_regen_topics_two_zones`/`_write_manifest`；docstring / `_LINT_USAGE` 更新）
- Test: `vault/.scripts/test_lint.py`（加 --refresh-topics 测试）

**Interfaces:**
- Consumes: T5/T6 `_regen_topics_two_zones`（compile 共享函数）；`load_manifest` / `_write_manifest`（compile）。
- Produces: `lint.py --refresh-topics [vault]` 手动重生全库 topic 卡前两区 + 同步 manifest content_hash，退出码 0。

> **lint 写入语义**：lint.py 默认「报告为主、不改卡 / manifest」。`--refresh-topics` 是**显式写动作 flag**（同 `--fix` 设计意图），spec §F4 明确定义为手动重生入口。本 Task 同时更新 docstring 标注此例外。

- [ ] **Step 1：写失败测试（RED）**

在 `vault/.scripts/test_lint.py` 末尾加 F4 --refresh-topics 区段：

```python
# ============================================================================
# Phase III · M2 · F4 — lint --refresh-topics 手动入口（调 compile 共享函数）
# ============================================================================
import hashlib as _hl2


def _topic_card_fm(slug="t1", tag_of="domain/x"):
    """topic 卡完整 frontmatter（含 summary / tag-of）。"""
    return (f"id: {slug}\ntype: topic\ntitle: {slug.upper()}\nsummary: hub\n"
            f"aliases: []\ntags: [{tag_of}]\ntag-of: {tag_of}\nstatus: stable\n"
            f"confidence: high\ncreated: 2026-07-13\nupdated: 2026-07-13\nhash: \"\"")


def test_refresh_topics_regens_zone1(tmp_path, monkeypatch):
    """F4：--refresh-topics 重生 topic 卡 zone①（成员派生 summary）；rc=0。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "mem1",
                _fm("mem1", tags="domain/x", summary="M1 摘要"), "# m1\n")
    topic_body = ('# T1\n\nintro.\n\n## 静态\n- [[stale]] — old\n\n'
                  '```dataview\nTABLE title FROM #domain/x\nWHERE file.name != "t1"\n```\n\n'
                  '## 核心导读\n![[mem1]]\n')
    _write_card(v, "topics", "t1", _topic_card_fm(), topic_body)
    monkeypatch.chdir(tmp_path / "vault")
    rc = lint.main(["--refresh-topics"])
    assert rc == 0
    after = (v / "wiki" / "topics" / "t1.md").read_text(encoding="utf-8")
    assert "- [[mem1]] — M1 摘要" in after
    assert "[[stale]]" not in after
    assert "![[mem1]]" in after          # zone③ 保留


def test_refresh_topics_syncs_manifest(tmp_path, monkeypatch):
    """F4：--refresh-topics 改动 topic 卡 → manifest content_hash 同步到新磁盘字节。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "mem1", _fm("mem1", tags="domain/x", summary="M1"), "# m\n")
    topic_body = ('# T1\n\n## 静态\n- [[stale]] — old\n\n'
                  '```dataview\nTABLE title FROM #domain/x\nWHERE file.name != "t1"\n```\n\n'
                  '## 核心导读\n![[mem1]]\n')
    _write_card(v, "topics", "t1", _topic_card_fm(), topic_body)
    _write_manifest(v, {
        "t1": {"type": "topic", "origin": "manual", "raw_hashes": {},
               "content_hash": "oldhash", "adapter_version": "",
               "last_session": "", "updated": "2026-07-13"},
    })
    monkeypatch.chdir(tmp_path / "vault")
    lint.main(["--refresh-topics"])
    import json as _json
    m = _json.loads((v / ".compile-manifest.json").read_text(encoding="utf-8"))
    new_disk_hash = _hl2.sha256((v/"wiki"/"topics"/"t1.md").read_bytes()).hexdigest()
    assert m["t1"]["content_hash"] == new_disk_hash
    assert m["t1"]["content_hash"] != "oldhash"


def test_refresh_topics_no_topics_rc0(tmp_path, monkeypatch):
    """F4：无 topic 卡 → rc=0，不崩。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "c1", _fm("c1"), "# c\n")
    monkeypatch.chdir(tmp_path / "vault")
    assert lint.main(["--refresh-topics"]) == 0


def test_refresh_topics_idempotent_manifest_unchanged(tmp_path, monkeypatch):
    """F4：二次 --refresh-topics（已 canonical）→ manifest 内容不变。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "mem1", _fm("mem1", tags="domain/x", summary="M1"), "# m\n")
    topic_body = ('# T1\n\n## 静态\n- [[mem1]] — M1\n\n'
                  '```dataview\nTABLE title FROM #domain/x\nWHERE file.name != "t1"\n```\n\n'
                  '## 核心导读\n![[mem1]]\n')
    _write_card(v, "topics", "t1", _topic_card_fm(), topic_body)
    monkeypatch.chdir(tmp_path / "vault")
    lint.main(["--refresh-topics"])
    m_after1 = (v / ".compile-manifest.json").read_bytes()
    lint.main(["--refresh-topics"])
    assert (v / ".compile-manifest.json").read_bytes() == m_after1
```

- [ ] **Step 2：跑测试，确认失败**

```bash
cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_lint.py -k "refresh_topics" -v
```
预期：FAIL（`--refresh-topics` 当前返回 1 + 「配套延期」，不重生 → topic 卡不变、断言找不到新成员；rc != 0）。

- [ ] **Step 3：实现 --refresh-topics（GREEN）**

(1) 更新 import 行。找到 `lint.py` 顶部：

```python
from compile import build_link_index, load_manifest, parse_card, _iter_wiki_cards
```

改为（加 `_regen_topics_two_zones` / `_write_manifest`）：

```python
from compile import (build_link_index, load_manifest, parse_card, _iter_wiki_cards,
                     _regen_topics_two_zones, _write_manifest)
```

(2) 替换 `main` 的 `--refresh-topics` 分支。找到（lint.py main 内）：

```python
    # --refresh-topics 配套延期：友好提示 + 退出码 1
    if has_refresh:
        print("--refresh-topics 配套延期，首交付未实现。")
        print(_LINT_USAGE)
        return 1
```

改为（F4 手动入口 · 调 compile 共享函数 + 同步 manifest）：

```python
    # --refresh-topics（F4 手动入口 · 显式写动作）：调 compile._regen_topics_two_zones
    # 重生全库 topic 卡前两区 + 同步 manifest content_hash。
    if has_refresh:
        vault_root = positionals[-1] if positionals else str(Path.cwd())
        changed = _regen_topics_two_zones(vault_root)
        if changed:
            manifest = load_manifest(vault_root)
            for slug, new_hash in changed.items():
                if slug in manifest:
                    manifest[slug]["content_hash"] = new_hash
            _write_manifest(vault_root, manifest)
        names = ", ".join(sorted(changed)) if changed else "无"
        print(f"--refresh-topics: 重生 {len(changed)} 张 topic 卡的前两区（{names}）。")
        return 0
```

> 注：原 `main` 在 `has_refresh` 分支 return 1 之后才推断 `vault_root`（走默认 run_lint 路径）。本分支须**自行推断 vault_root**（在分支内），因 has_refresh 提前 return。`_parse_lint_argv` 已正确拆出 positionals。

(3) 更新 `_LINT_USAGE`。找到：

```python
_LINT_USAGE = """\
用法: lint.py [--fix] [vault_path]
  (默认) [vault]          跑结构层 lint，输出 findings + 汇总（报告为主，不阻断）
  --fix [vault]           破坏性自动修配套延期，首交付仅报告
  --refresh-topics        topic 枢纽重生成（配套延期，首交付未实现）
vault_path 缺省 = 当前目录。退出码：0=报告完成（不阻断）；1=未知 flag/配套延期。"""
```

改为（`--refresh-topics` 标已实现 + 写动作说明）：

```python
_LINT_USAGE = """\
用法: lint.py [--fix] [--refresh-topics] [vault_path]
  (默认) [vault]          跑结构层 lint，输出 findings + 汇总（报告为主，不阻断）
  --fix [vault]           破坏性自动修配套延期，首交付仅报告
  --refresh-topics [vault]  重生全库 topic 卡前两区（zone①静态列表 + ②Dataview，F4）
                           显式写动作：改 wiki/topics/*.md + 同步 manifest content_hash；
                           zone③导读嵌入不触碰。两入口之一（另一为 compile.py --commit 自动）。
vault_path 缺省 = 当前目录。退出码：0=完成；1=未知 flag。"""
```

(4) 更新 `main` docstring。找到：

```python
def main(argv) -> int:
    """CLI 路由：默认 run_lint 报告；--fix 首交付仅报告不修（配套延期）。

    argv = list[str]（不含脚本名，sys.argv[1:]）。
    退出码恒 0（lint 以报告为主，不阻断编译，§7/I1）；--refresh-topics 配套延期退出码 1。
    vault_root 推断：最后一个非 flag 位置参数；缺省 = cwd。"""
```

改为：

```python
def main(argv) -> int:
    """CLI 路由：默认 run_lint 报告；--fix 首交付仅报告不修（配套延期）；
    --refresh-topics（F4）重生全库 topic 卡前两区（显式写动作）。

    argv = list[str]（不含脚本名，sys.argv[1:]）。
    退出码：0=报告 / refresh 完成（不阻断）；1=未知 flag。
    vault_root 推断：最后一个非 flag 位置参数；缺省 = cwd。"""
```

(5) 更新模块顶部 docstring（找到第 8-11 行 `**实现进度**` 段）。原文含「配套延期：`--fix`…/`--refresh-topics`（topic 枢纽重生成，首交付未实现）」。改为（`--refresh-topics` 标已实现 · F4）：

```python
**实现进度**：`run_lint`（13 类结构 Finding）已实现（T5e + M1 summary/topic_structure）；CLI `main`
已实现（T5f，默认跑 run_lint 报告 + 汇总）。`--refresh-topics`（F4）已实现：重生全库 topic 卡前两区
（显式写动作，调 compile._regen_topics_two_zones）。配套延期：`--fix`（破坏性自动修，首交付仅报告）。
语义层（术语归一 / tag 合并 / 语义近重复 / stale 复查）由 the agent 周期性跑（AGENTS §6），不在本脚本。
```

- [ ] **Step 4：跑测试通过（GREEN）**

```bash
cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_lint.py -v
```
预期：PASS（4 个新 refresh-topics 测试 + 既有 lint 测试全绿）。

- [ ] **Step 5：lint 全库**

```bash
cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py
```
预期：0 新缺陷。

- [ ] **Step 6：验证闭环（按手册 §1.9）**

1. 自验：Step 4 pytest PASS + Step 5 lint 0 新缺陷。
2. `/code-review`（effort=medium）：重点核：① `--refresh-topics` 分支自行推断 vault_root（因提前 return，不复用下方默认路径推断）；② manifest 同步仅 `slug in manifest`；③ 幂等（二次不改盘 / manifest 不变）；④ import 行加 `_regen_topics_two_zones`/`_write_manifest`（与既有 `_iter_wiki_cards` 同为 compile 私有函数 import，一致）；⑤ docstring / usage 更新一致（无残留「配套延期」指 --refresh-topics）。
3. 🔴🟡 → 本 Task 内修复 → 重跑确认清零。
4. 🔵 minor → 入 backlog。

- [ ] **Step 7：commit（vault 仓）**

```bash
git -C vault add .scripts/lint.py .scripts/test_lint.py && git -C vault commit -m "feat(lint): F4 --refresh-topics 手动入口（调 compile 共享函数 + 同步 manifest · 两入口 DRY）"
```

**验证门 T7：** 4 个 refresh-topics 测试 PASS（重生 zone① / 同步 manifest / 无 topic rc0 / 幂等）+ 既有 lint 全绿 + lint 0 新缺陷。
**风险：** `main` 提前 return 须在分支内推断 vault_root —— Step 3 已处理（code-review 核）。

---

### Task 8：domain-ai-rag.md 跟进 + 模块回归

**Files:**
- Modify: `vault/wiki/topics/domain-ai-rag.md`（regen 后跟进：走 `--refresh-topics` 触发；不手改 wiki/）
- 无代码改动（验收 + 全量回归）

**Interfaces:**
- Consumes: T6/T7 重生入口（任一均可触发真实 vault 的 topic 重生）。
- Produces: domain-ai-rag.md 前两区重生（zone① 成员派生 summary + canonical header / zone② canonical Dataview）；zone③ 原样；manifest content_hash 同步。

> **现状（已读 domain-ai-rag.md）**：zone① header = `## 静态成员卡（编译期双写，Agent 可读）`（非 canonical，重生后归一为 `## 成员卡（静态列表 · Agent 可读，编译期双写 · 全量）`）；zone① 7 条成员，定位句是手写的「concept：…」前缀格式（重生后改为派生 summary，前缀消失）；zone② 已是 canonical Dataview（重生后保持）；zone③ = `## 核心导读（…）` + 2 张嵌入（重生后原样保留）。

- [ ] **Step 1：触发真实 vault topic 重生（lint 手动入口）**

```bash
cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py --refresh-topics
```
预期输出：`--refresh-topics: 重生 1 张 topic 卡的前两区（domain-ai-rag）。`（domain-ai-rag 是唯一 topic 卡）。

> 注：用 `--refresh-topics`（lint 手动入口）触发，而非 `--commit`（compile 期自动，需 session journal）。两入口复用同一函数（DRY，T5/T6/T7 已验），此处选手动入口避免造空 commit。

- [ ] **Step 2：验证重生结果（domain-ai-rag.md 前两区 + zone③ 保留）**

```bash
cd /e/AIProject/my-llm-wiki/vault
grep -n "成员卡（静态列表 · Agent 可读" wiki/topics/domain-ai-rag.md   # 预期命中（canonical header）
grep -c "^- \[\[" wiki/topics/domain-ai-rag.md                        # 预期 7（全量成员静态列表）
grep -n "TABLE title, status, confidence" wiki/topics/domain-ai-rag.md # 预期命中
grep -n 'WHERE file.name != "domain-ai-rag"' wiki/topics/domain-ai-rag.md  # 预期命中
grep -c "^!\[\[" wiki/topics/domain-ai-rag.md                          # 预期 2（zone③ 嵌入保留）
grep -n "核心导读" wiki/topics/domain-ai-rag.md                        # 预期命中
```

人工核（可选，Obsidian 阅读视图）：打开 domain-ai-rag.md，Dataview 渲染成 TABLE（7 行排除自身）；核心导读区 2 张嵌入不变；静态列表每条 `[[slug]] — <summary>`。

- [ ] **Step 3：验证 lint 0 新缺陷 + manifest 自洽**

```bash
cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py
```
预期：0 新缺陷（仅 `confidence_collapse` 统计警告）；domain-ai-rag 过 `topic_structure`（三区齐全，重生未破坏）。

```bash
cd /e/AIProject/my-llm-wiki/vault && python -c "
import json, hashlib
m = json.loads(open('.compile-manifest.json', encoding='utf-8').read())
disk = hashlib.sha256(open('wiki/topics/domain-ai-rag.md','rb').read()).hexdigest()
print('manifest content_hash ==', m['domain-ai-rag']['content_hash'][:12])
print('disk bytes hash       ==', disk[:12])
assert m['domain-ai-rag']['content_hash'] == disk, 'manifest hash 漂移（regen 未同步）'
print('OK: manifest 自洽')
"
```
预期：`OK: manifest 自洽`（regen 已同步 content_hash）。

- [ ] **Step 4：pytest 全绿 + 计数**

```bash
cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/ -v
```
预期：全绿。计数 = M3 后基线（73）+ M2 新增（T3 zone 4 + T4 body 5 + T5 成员/重生 7 + T6 commit 集成 3 + T7 refresh-topics 4 = +23）。

- [ ] **Step 5：契约一致性核对**

```bash
cd /e/AIProject/my-llm-wiki
grep -n "前两区机械重生" vault/wiki/SCHEMA.md vault/AGENTS.md
grep -n "_regen_topics_two_zones" vault/.scripts/compile.py vault/.scripts/lint.py
grep -n "refresh-topics.*配套延期\|配套延期.*refresh-topics" vault/.scripts/lint.py || echo "OK: lint 无残留 --refresh-topics 配套延期文案"
wc -l vault/AGENTS.md                                                 # 预期 <200（R2）
```

- [ ] **Step 6：验证闭环（按手册 §1.9）**

1. 自验：Step 2 grep 全命中 + Step 3 lint 0 新缺陷 + manifest 自洽 + Step 4 pytest 全绿。
2. `/code-review`（effort=low，本 Task 无代码 diff，仅真实卡 regen + 回归）：核对 commit 结果（domain-ai-rag zone① header 归一 + 成员派生 summary + zone③ 保留）+ manifest 自洽 + lint 0 新缺陷。
3. 🔴🟡 → 修复 → 重跑确认清零。
4. 🔵 minor → 入 backlog。

- [ ] **Step 7：commit（vault 仓 · regen 改动由 lint 触发，直接 commit 卡 + manifest）**

```bash
git -C vault add wiki/topics/domain-ai-rag.md .compile-manifest.json && git -C vault commit -m "feat(vault): F4 domain-ai-rag 前两区机械重生跟进（zone① 派生 summary + canonical header · zone③ 保留）"
```

> 注：本 Task 的卡改动由 `lint.py --refresh-topics`（显式写动作）触发，非 `compile.py --commit`。lint --refresh-topics 已同步 manifest content_hash（T7 实现），故此处 `git -C vault add` 卡 + manifest 直接 commit（无 session journal，因无 agent 语义编辑——纯机械重生）。

- [ ] **Step 8：踩坑入册（若有）**

若实施中遇新踩坑，追加入 `docs/LEARNINGS.md` Phase III 段（按 L<n> 编号）。若无，跳过。

**验证门 T8（M2 模块退出门）：**
- [ ] domain-ai-rag.md 前两区重生（zone① canonical header + 7 成员派生 summary + zone② canonical Dataview）；zone③ 原样保留（2 嵌入）。
- [ ] `lint` 全库：0 新缺陷（13 rule 不变；domain-ai-rag 过 `topic_structure`）。
- [ ] `pytest` 全绿（M3 后基线 + M2 新增 23）。
- [ ] manifest 自洽（domain-ai-rag content_hash == 磁盘字节）。
- [ ] AGENTS.md <200 行（R2）；SCHEMA §6.4 / AGENTS §2.6 含重生约定。
- [ ] 两入口 DRY（compile `commit_session` + lint `--refresh-topics` 复用 `_regen_topics_two_zones`）。
- [ ] spec 版本仍 v1.5（本模块不升 spec）。

**风险：** 无新增。M2 全程机械生前两区（zone③ 不碰）、复用 M1+M3 基础设施、TDD 全覆盖（zone 构造 / body 重建 / 成员反查 / 两入口集成）。

---

## 自审清单（落盘后填）

- [ ] **spec 覆盖**：F4 两入口归并 = T6（compile 期 `commit_session` 集成）+ T7（lint `--refresh-topics` 手动）；共享重生函数（DRY）= T5（`_regen_topics_two_zones`，两入口均调）；前两区机械生 = T3（zone 构造）+ T4（body 重建 `_regen_topic_body`，以 Dataview 块为锚点）；不碰③导读 = T4（tail 原样保留）+ T5/T6/T7 测试（`![[keep-a]]` / `![[mem1]]` / `![[old-mem]]` 断言保留）；定位句派生 summary = T3（`_build_topic_static_list` 用 `member.summary`）+ T5（`_find_topic_members` 带 summary）；依赖 M1 三区 = T1 SCHEMA §6.4 + T4 锚点策略 + 测试 fixture。**无 spec 遗漏项**。
- [ ] **占位扫描**：无 TBD / TODO / 空 code 块。每 Task 的 TDD 测试代码 + 实现代码 verbatim 给出（含 `_build_topic_static_list` / `_build_topic_dataview` / `_strip_trailing_static_section` / `_regen_topic_body` / `_find_topic_members` / `_replace_body_preserving_fm` / `_regen_topics_two_zones` 全函数 + commit_session 集成 diff + lint `--refresh-topics` 分支 + docstring/usage 更新）。domain-ai-rag 跟进给精确 grep 验证（T8）。
- [ ] **类型一致**：`_build_topic_static_list(members)` / `_build_topic_dataview(topic_slug, tag_of)` / `_strip_trailing_static_section(head)` / `_regen_topic_body(topic_slug, tag_of, members, old_body)` / `_find_topic_members(vault_root, tag_of, exclude_slug)` / `_regen_topics_two_zones(vault_root)` 签名贯穿 T3–T7 一致；`commit_session` 返回 `CommitResult`（committed/skipped/suspect）不变；lint `main(argv) -> int` 返回 0/1；em dash U+2014 在 zone① 每行 / SCHEMA / 测试一致（L9 预警）；`_DATAVIEW_BLOCK_RE` / `_STATIC_LINK_RE` 在 T4 定义一次、T5 复用。
- [ ] **契约纪律**：T1 SCHEMA §6.4 → T2 AGENTS §2.6 → T3–T7 代码 → T8 卡跟进。**先 spec 后 SCHEMA/AGENTS 后代码** 守住。本模块无 spec 改动（F4 决策已在 spec §F4 锁定）。
- [ ] **双仓 commit**：产品 repo（本 plan / 若 T8 Step 8 补 LEARNINGS）用 `git add`；vault（T1/T2 SCHEMA+AGENTS / T3–T7 compile.py+lint.py+test / T8 卡+manifest）用 `git -C vault`；T8 卡改动由 `lint --refresh-topics` 触发（显式写动作，已同步 manifest），直接 `git -C vault add` 卡 + manifest。
- [ ] **R2 行数**：T2 后 AGENTS.md 约 152 行（<200，余量充足）。
- [ ] **lint rule 序**：M2 **不加 lint rule**（13 rule 不变，M1 后基线；F4 是 compile 期重组 + lint 手动入口，非新检查）。
- [ ] **两入口 DRY**：`_regen_topics_two_zones` 是共享 core（T5），compile `commit_session`（T6）与 lint `--refresh-topics`（T7）均调之；manifest 同步在两入口各 3 行（语义不同：commit 合并内存 manifest / lint load+write），core 不碰 manifest。
- [ ] **不碰 zone ③**：T4 `_regen_topic_body` 以 Dataview 块为锚点，tail（DV 块之后含 zone③）原样保留；T5/T6/T7 测试均断言嵌入保留；T8 domain-ai-rag 验 zone③ 2 嵌入不变。

---

*计划结束。下一步：用户复审本文档（重点核 T4 Dataview 锚点策略 + T6 commit_session 集成位置 + T7 lint 写入语义）→ 确认后由用户对实施时机发话（本次止于 M2 计划，不动任何实施动作）。M2 交付后，按推荐序 M2→M4→M5 推进后续模块 plan。*
