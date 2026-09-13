# BL-61 commit 盖章语义轴 staging 叠加 — Implementation Plan

> **状态（2026-09-13 用户终裁）：缓办留档，勿直接执行。** 本 plan 经双 subagent 对抗审查修订至 v1.1 后，用户裁定 engine 根治**不修**（审查暴露的永久复杂度 + 净新增崩溃窄窗口，对照「一条幂等命令/批」的实际成本，价值/复杂度比不成立）；BL-61 以**文档收编消债**（refs/ingest.md 第 5 步，两触发形态 + 复验 lint 0 收尾）。本文件留作设计资产：未来入库频率显著上升、或该形态实际造成事故时，凭本 plan + 修订记录另立新条重启。

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 修掉「新 raw + 新 source 卡的 commit 只盖路径轴、语义轴要靠 commit 后 `--sync-raw-tags` 补救」的时序缺口——commit 内盖章的语义轴投影叠加本批 staging source 卡（F5 同判据预检 + 同 slug 替换语义），使任何入库批次 commit 后 lint 直接 0 finding。

**Architecture:** 三处小改一个新增——`stamp_raw_tags` 增 `source_overlay`/`exclude_slugs` 可选参（独立 `--sync-raw-tags` 路径零改动）；`_semantic_axes_for_raws` 增 `exclude_slugs` 过滤；`commit_session` 把 journal 去重前移到盖章之前（纯函数无副作用），盖章时传入新 helper `_commit_stamp_context` 产出的叠加层。「先盖章后算 sha」不变量原样保持（log 账本与 manifest 同读投影后字节）。

**Tech Stack:** Python stdlib（engine 零依赖铁律）；pytest（`.venv/Scripts/python.exe -m pytest`）。

## 背景（执行者需知）

- **现象**：BL-55 落地以来两次真实入库批次（Archify 2026-09-12、OpenSandbox 2026-09-13）2/2 在 commit 后报 lint `raw_semantic_missing`，需手动 `--sync-raw-tags` 补语义轴——登记于维护日志两次「处置实录」，未还账。
- **根因**：`commit_session` 在 **commit 开头**调 `stamp_raw_tags`（`compile.py:1562`，刻意「先盖章后算 sha」保 hash 含 tag）；语义轴投影 `_semantic_axes_for_raws`（`compile.py:781`）**只读 manifest 的 `type=source` 条目**——彼时新 source 卡还在 `.staging/`、manifest 条目要到 commit 最后才写 → 新 raw 语义轴投影恒空。
- **修法**：commit 语境给盖章传「本批将提交的 staging source 卡」叠加层。**关键设计点（防新漏洞）**：
  1. **预检同 F5 判据**（action 非 skipped / `new_content_hash` 非 null / staging 存在 / 重算 hash == journal / type==source）——suspect 卡不投影，否则卡未提交而 raw 已带其语义 tag → commit 后 `mirror_drift`；
  2. **替换语义非并集**：updated source 卡换 tags（尤其删 tag）时，该 slug 的 manifest 旧贡献必须被 staging 版**替换**（`exclude_slugs` 剔除基线 + overlay 加入新版），否则旧 tag 残留语义轴 → commit 后 `mirror_drift`；
  3. **独立 sync 路径零改动**：`--sync-raw-tags` 不传叠加层，行为不变（回归测试锁定）。

## Global Constraints

- engine（compile.py/lint.py）**零第三方 import**（项目铁律）。
- 测试跑法：`.venv/Scripts/python.exe -m pytest tests/ -q`（venv 有 dev 依赖）；engine CLI 用 `python`（本会话已验证可用）。
- cwd 恒 = 产品 repo 根（`E:\AIProject\my-llm-wiki`），vault 是位置参数；**不 cd 进 vault**。
- Bash 拼 Windows 路径一律正斜杠。
- SCHEMA.md 属 `protocol_version` 指纹（sha256(AGENTS+SCHEMA)）——Task 2 触碰 SCHEMA 后必须跑两 vault force migrate（Task 3），顺序不可倒。
- Skill 文档自闭环：refs/ingest.md 修改**不得引入项目 docs 引用**（BL 编号、spec 路径均算）；engine 注释例外。
- pytest 基线：改前 **323 passed + 5 skipped**；本批预期 **327 + 5**（+4 新测）。
- 每个功能步骤后跑全量 pytest；每 Task 一次 git commit（产品 repo）。

## 文件结构

| 文件 | 职责 | 动作 |
|---|---|---|
| `.claude/skills/llm-wiki/engine/compile.py` | 新增 `_commit_stamp_context`；改 `_semantic_axes_for_raws` / `stamp_raw_tags` 签名与 `commit_session` 时序 | Modify |
| `tests/test_raw_tags.py` | BL-61 四新测（主路径 / suspect 护栏 / 替换语义删部分 tag / 替换语义删光 tag）+ fixture `_mk_new_raw_vault` | Modify |
| `.claude/skills/llm-wiki/protocol/SCHEMA.md` | §3 语义轴 bullet 补 commit 叠加句（触 pv） | Modify |
| `.claude/skills/llm-wiki/refs/ingest.md` | 第 4 步 commit 描述补半句（不触 pv） | Modify |
| `CHANGELOG.md` | `[Unreleased]` 加条目 | Modify |
| `docs/project-overview.md` | grep「语义轴/盖章」命中则同步一句 | Modify（条件） |
| `docs/backlog/future-work-and-tech-debt.md` | BL-61 登记（Task 1 Step 1）+ 收口（Task 5） | Modify |
| `CLAUDE.md` | pytest 基线行 323+5 → 326+5（事实变化，状态段纪律允许） | Modify（Task 5） |
| vault / vault-test | pv force migrate + lint 0 | 运维操作 |

---

### Task 1: 登记册登记 + engine 叠加投影（TDD 核心）

**Files:**
- Modify: `docs/backlog/future-work-and-tech-debt.md`（登记表加 BL-61 行）
- Modify: `tests/test_raw_tags.py`
- Modify: `.claude/skills/llm-wiki/engine/compile.py:781-802`（`_semantic_axes_for_raws`）、`:828-867`（`stamp_raw_tags`）、`:1540-1568`（`commit_session` 时序）、新增 helper（置于 `stamp_raw_tags` 之前）

**Interfaces:**
- Produces: `_commit_stamp_context(root: Path, by_card: dict) -> tuple[dict, set]`；`stamp_raw_tags(vault_root, source_overlay=None, exclude_slugs=None) -> dict`（返回值形状不变）；`_semantic_axes_for_raws(vault_root, exclude_slugs=frozenset()) -> dict`。后续 Task 依赖此签名。

- [ ] **Step 1: 登记册登记 BL-61（先登记后实施，BL-60 B-F7 先例）**

登记表（`## 2.` 表内 BL-60 行之后）加一行，状态 ⬜：

```markdown
| BL-61 | 🟠 | commit 盖章语义轴时序缺口——新 raw + 新 source 卡批次 commit 只盖路径轴（语义轴投影只读 manifest，彼时新卡仍在 staging），须 commit 后手动 `--sync-raw-tags` 补齐；BL-55 落地以来两次真实批次 2/2 命中（Archify/OpenSandbox 维护日志「处置实录」），系 BL-54/55 收口预期「commit 后自然携带全轴 tag」的未还账偏差 | 2026-09-13 OpenSandbox 入库批次实测（lint raw_semantic_missing → sync 补齐）+ 用户裁定当日根治 | 修法 = commit 语境语义轴投影叠加本批 staging source 卡（F5 同判据预检防 suspect 卡镜像漂移 + 同 slug staging 版**替换** manifest 版防换 tag 残留 + 独立 sync 路径零改动）；plan [2026-09-13-bl61-commit-stamp-semantic-overlay.md](../superpowers/plans/2026-09-13-bl61-commit-stamp-semantic-overlay.md)；验收 = 修复后新文档真实入库 commit 即 lint 0 | 低 | ⬜ |
```

```bash
git add docs/backlog/future-work-and-tech-debt.md docs/superpowers/plans/2026-09-13-bl61-commit-stamp-semantic-overlay.md
git commit -m "docs(backlog): BL-61 登记——commit 盖章语义轴 staging 叠加（plan 落盘入库）"
```

- [ ] **Step 2: 写失败测试（四新测 + fixture，RED 判别性）**

`tests/test_raw_tags.py` 顶部 import 行（:7-8）追加 `journal_append`；文件末尾追加：

```python
# ---------------- BL-61：commit 语义轴 staging 叠加 ----------------

def _mk_new_raw_vault(tmp_path):
    """BL-61 fixture：空库 + 新扁平 raw + staging source 卡（语义轴投影源）+
    staging concept 卡（同锚 raw，验证 type=source 过滤）。返回 (root, raw_rel)。"""
    root = tmp_path / "vault"
    root.mkdir()
    (root / ".compile-manifest.json").write_text("{}", encoding="utf-8")
    rel = "raw/doc/new-r1.md"
    (root / "raw/doc").mkdir(parents=True)
    (root / rel).write_text("---\ntitle: 新文\n---\n\n# 新文\n\n正文\n", encoding="utf-8")
    (root / ".staging").mkdir()
    (root / ".staging/new-s1.md").write_text(
        "---\nid: new-s1\ntype: source\ntitle: 新文卡\naliases: []\n"
        "tags: [wiki/ai/agent, wiki/tooling]\nsources: [raw/doc/new-r1.md]\n"
        "status: stable\nconfidence: medium\ncreated: 2026-09-13\nupdated: 2026-09-13\n"
        "---\n\n# 新文卡\n\n摘要\n", encoding="utf-8")
    (root / ".staging/new-c1.md").write_text(
        "---\nid: new-c1\ntype: concept\ntitle: 新概念\naliases: []\n"
        "tags: [wiki/ai/foundations]\nsources: [raw/doc/new-r1.md]\n"
        "status: stable\nconfidence: medium\ncreated: 2026-09-13\nupdated: 2026-09-13\n"
        "---\n\n# 新概念\n\n正文\n", encoding="utf-8")
    journal_append(root, "s2", "new-s1", "created", raw=rel)
    journal_append(root, "s2", "new-c1", "created", raw=rel)
    return root, rel


def test_commit_stamps_new_raw_full_axes_in_one_shot(tmp_path):
    """BL-61 主路径：新 raw + 新 source 卡 commit → 语义轴一次盖齐（无需
    commit 后 --sync-raw-tags）；concept 卡 tags 不参与投影（type 过滤）；
    manifest hash = 盖章后字节；lint 四 raw-tag rule 一次全清。"""
    root, rel = _mk_new_raw_vault(tmp_path)
    r = commit_session("s2", root)
    assert r["committed"] == ["new-s1", "new-c1"] and not r["suspect"]
    text = (root / rel).read_text(encoding="utf-8")
    assert "tags: [raw/type/doc, raw/ai/agent, raw/tooling]" in text   # 全轴
    assert "raw/foundations" not in text                              # concept 不投影
    m = load_manifest(root)
    assert m["new-s1"]["raw_hashes"][rel] == compute_file_hash(root / rel)
    only = {"raw_tag_missing", "raw_semantic_missing", "mirror_drift", "raw_prefix_collision"}
    assert _rules(root, only) == set()


def test_commit_overlay_skips_suspect_card(tmp_path):
    """BL-61 护栏：staging source 卡 hash 失配（F5 suspect）→ 不投影——
    raw 只得路径轴，防「卡未提交而 raw 已带其语义 tag」的镜像漂移。"""
    root, rel = _mk_new_raw_vault(tmp_path)
    p = root / ".staging/new-s1.md"
    p.write_text(p.read_text(encoding="utf-8") + "\n被外部改动\n", encoding="utf-8")
    r = commit_session("s2", root)
    assert r["suspect"] == ["new-s1"] and r["committed"] == ["new-c1"]
    assert "tags: [raw/type/doc]" in (root / rel).read_text(encoding="utf-8")


def test_commit_overlay_replaces_updated_card_tags(tmp_path):
    """BL-61 替换语义：updated source 卡删 tag → raw 语义轴 = staging 版投影
    （manifest 旧贡献被替换，非并集），commit 后 mirror_drift == 0。"""
    root, tree = _mk_raw_vault(tmp_path)
    stamp_raw_tags(root)                                    # 起点全轴（含 raw/tooling/openclaw）
    old = (root / "wiki/sources/mou-wen.md").read_text(encoding="utf-8")
    (root / ".staging").mkdir(exist_ok=True)
    (root / ".staging/mou-wen.md").write_text(old.replace(   # 本批删 wiki/tooling/openclaw
        "tags: [wiki/ai/agent, wiki/tooling/openclaw, wiki/source/blog]",
        "tags: [wiki/ai/agent, wiki/source/blog]"), encoding="utf-8")
    journal_append(root, "s3", "mou-wen", "updated")
    r = commit_session("s3", root)
    assert r["committed"] == ["mou-wen"]
    text = tree.read_text(encoding="utf-8")
    assert "raw/tooling/openclaw" not in text               # 并集实现会残留 → 本断言挂
    assert "tags: [raw/type/web, raw/src/来源甲, raw/topic/AI_专题, raw/ai/agent]" in text
    assert _rules(root, {"mirror_drift"}) == set()


def test_commit_overlay_replaces_deleted_all_tags(tmp_path):
    """BL-61 替换语义边界（审查 v1.1 追加）：updated source 卡删光可投影 tag
    （mapped 空）→ 旧贡献同样被替换（语义轴清零回路径轴），而非残留。"""
    root, tree = _mk_raw_vault(tmp_path)
    stamp_raw_tags(root)
    old = (root / "wiki/sources/mou-wen.md").read_text(encoding="utf-8")
    (root / ".staging").mkdir(exist_ok=True)
    (root / ".staging/mou-wen.md").write_text(old.replace(   # 本批删光（仅剩 wiki/source/*）
        "tags: [wiki/ai/agent, wiki/tooling/openclaw, wiki/source/blog]",
        "tags: [wiki/source/blog]"), encoding="utf-8")
    journal_append(root, "s4", "mou-wen", "updated")
    r = commit_session("s4", root)
    assert r["committed"] == ["mou-wen"]
    text = tree.read_text(encoding="utf-8")
    assert "raw/ai/agent" not in text and "raw/tooling/openclaw" not in text
    assert "tags: [raw/type/web, raw/src/来源甲, raw/topic/AI_专题]" in text
```

- [ ] **Step 3: 跑三新测确认 RED（判别性）**

```bash
.venv/Scripts/python.exe -m pytest tests/test_raw_tags.py -k "commit_stamps_new_raw or overlay_skips_suspect or overlay_replaces" -v
```

预期：`commit_stamps_new_raw` **FAIL**（现只盖路径轴，`tags: [raw/type/doc, raw/ai/agent, raw/tooling]` 不存在）；`overlay_skips_suspect` **PASS**（现状即路径轴——护栏基线）；`overlay_replaces_updated_card_tags` **FAIL**（现状 stamp 投影 manifest 旧版，tooling 残留）；`overlay_replaces_deleted_all_tags` **FAIL**（同因，raw/ai/agent 残留）。3 FAIL + 1 PASS = 判别性确认。

- [ ] **Step 4: 实现（最小改动四处）**

4a. `_semantic_axes_for_raws`（`compile.py:781`）签名与过滤——docstring 末追加一句「BL-61：`exclude_slugs` 剔除指定 slug 的 manifest 条目贡献（commit 叠加语境——同 slug staging 版替换 manifest 版）」；循环首行后加：

```python
def _semantic_axes_for_raws(vault_root, exclude_slugs=frozenset()) -> dict:
    ...
    for slug, entry in manifest.items():
        if slug in exclude_slugs:
            continue
        if not isinstance(entry, dict) or entry.get("type") != "source" or entry.get("archived"):
            continue
```

4b. 新增 helper（置于 `stamp_raw_tags` 定义之前，`:828` 上方；**替换语义判据经对抗审查 v1.1 修订**——exclude 集按「manifest 旧条目 type=source ∧ 本批将提交」判定，与 staging type 解耦，覆盖删光可投影 tag / type 翻转两个漏剔除形态；overlay 锚定集对齐 `_anchored_raws_of_entry` 口径）：

```python
def _commit_stamp_context(root, by_card):
    """BL-61 commit 盖章叠加语境：预检本 session 将提交的卡，产出盖章叠加层。
    返回 (source_overlay, exclude_slugs)——
    - source_overlay: {raw rel posix: sorted(tags)}，staging **source 卡** frontmatter
      tags 投影（判据同 _semantic_axes_for_raws：−wiki/source/*、wiki/X→raw/X）；
      锚定集对齐 _anchored_raws_of_entry 口径：fm sources 归一（反斜杠→/，与
      _derive_raw_hashes 落 manifest 键同则），sources 空时回落 journal raw
      （_derive_sources_fields fallback 同款）；mapped 空集 = 新版贡献清零
      （替换语义的正确形态，仍须进 overlay 键——否则旧贡献剔除后无清零信号）。
    - exclude_slugs: manifest 旧条目 type=source 且本批将提交的 slug 集——
      其旧贡献从基线投影剔除，语义 =「同 slug 以 staging 版替换 manifest 版」
      （含删光可投影 tag、type 翻转 source→concept 形态；防旧 tag 残留 mirror_drift）。
    预检 = F5 同判据前置（action 非 skipped:conflict / new_content_hash 非 null /
    staging 存在 / 重算 hash == journal / type ∈ _TYPE_TO_DIR），保证叠加判断
    ⊆ 实际将 commit 的卡——suspect / type 无效卡不参与。"""
    overlay, slugs = {}, set()
    staging_dir = root / ".staging"
    manifest = load_manifest(root)
    for slug, entry in by_card.items():
        if entry.get("action") == "skipped:conflict" or entry.get("new_content_hash") is None:
            continue
        staging_path = staging_dir / f"{slug}.md"
        if not staging_path.exists():
            continue
        if compute_file_hash(staging_path) != entry.get("new_content_hash"):
            continue
        fm, _ = parse_card(str(staging_path))
        if fm.get("type") not in _TYPE_TO_DIR:   # type 无效 → 循环内必 skipped，不参与
            continue
        old = manifest.get(slug)
        if isinstance(old, dict) and old.get("type") == "source":
            slugs.add(slug)                       # 旧 source 贡献一律被本批 staging 版替换
        if fm.get("type") != "source":
            continue                              # type 翻转：只剔除旧贡献，不加 overlay
        mapped = {"raw/" + t[len("wiki/"):] for t in _fm_tags_list(fm)
                  if t.startswith("wiki/") and not t.startswith("wiki/source/")}
        rels = [s.replace("\\", "/") for s in _normalize_sources(fm.get("sources"))]
        if not rels and entry.get("raw"):
            rels = [entry["raw"].replace("\\", "/")]
        for rel in rels:
            overlay.setdefault(rel, set()).update(mapped)
    return {rel: sorted(tags) for rel, tags in overlay.items()}, slugs
```

4c. `stamp_raw_tags`（`compile.py:828`）签名 + 语义轴合并——docstring 追加「BL-61：`source_overlay`/`exclude_slugs` 仅 commit 语境传（`--sync-raw-tags` 独立运行恒 manifest 单源投影）」；函数头改：

```python
def stamp_raw_tags(vault_root, source_overlay=None, exclude_slugs=None) -> dict:
    ...  # docstring 同步
    root = Path(vault_root)
    semantic = _semantic_axes_for_raws(root, exclude_slugs=exclude_slugs or frozenset())
    if source_overlay:
        for rel, tags in source_overlay.items():
            semantic[rel] = sorted(set(semantic.get(rel, [])) | set(tags))
    manifest = load_manifest(root)
    ...  # 其余不动
```

4d. `commit_session` 时序（`compile.py:1559-1568`）——journal 去重前移、盖章带叠加层（注释同步）：

```python
    # BL-54/55：统一盖章先于一切 sha 计算（log_raw_to_sha / raw_hashes / content_hash
    # 同读投影后字节——log 账本与 manifest 对同一 raw 记同一 sha）；盖章自管 manifest
    # hash 刷新与落盘，本函数后续 load_manifest 读到已收敛态。BL-61：commit 语境叠加
    # 本批 staging source 卡投影（新 raw 一次盖章即全轴；updated 卡换 tags 以 staging
    # 版替换 manifest 版）——预检同 F5 判据，suspect/skipped 卡不投影（防镜像漂移）。
    # journal 去重（纯函数无副作用）前移到盖章之前，供叠加层取 last-wins 条目。
    by_card = {}
    for ln in raw_lines:
        e = json.loads(ln)
        by_card[e["card"]] = e

    source_overlay, exclude_slugs = _commit_stamp_context(root, by_card)
    stamp_raw_tags(root, source_overlay=source_overlay, exclude_slugs=exclude_slugs)
```

（原 `:1562` 的裸 `stamp_raw_tags(root)` 与 `:1564-1568` 的去重块由上段整体替换。）

- [ ] **Step 5: 三新测 GREEN + 全量回归**

```bash
.venv/Scripts/python.exe -m pytest tests/test_raw_tags.py -k "commit_stamps_new_raw or overlay_skips_suspect or overlay_replaces" -v
# 预期 4 PASS
.venv/Scripts/python.exe -m pytest tests/ -q
# 预期 327 passed + 5 skipped（323 + 4 新测；既有 sync/commit/stamp 测全绿 = 独立路径零改动回归锁定）
```

- [ ] **Step 6: Commit**

```bash
git add .claude/skills/llm-wiki/engine/compile.py tests/test_raw_tags.py
git commit -m "feat(engine): BL-61 commit 盖章语义轴叠加 staging source 卡——F5 同判据预检 + 同 slug 替换语义，新 raw 一次盖章全轴（+4 测）"
```

---

### Task 2: 协议与文档同步（触 pv）

**Files:**
- Modify: `.claude/skills/llm-wiki/protocol/SCHEMA.md:115`（§3 语义轴 bullet）
- Modify: `.claude/skills/llm-wiki/refs/ingest.md:28`（第 4 步）
- Modify: `CHANGELOG.md`（`[Unreleased]`）
- Modify（条件）: `docs/project-overview.md`

**Interfaces:** 无代码接口；本 Task 产物 = SCHEMA 字节变更（→ pv 新值），Task 3 依赖。

- [ ] **Step 1: SCHEMA §3 语义轴 bullet 补叠加句**

原文（`:115`，语义轴 bullet 中）「…剔除 `wiki/source/*` 项，其余 `wiki/X` → `raw/X`，多卡并集。commit/盖章全量重同步：…」——「多卡并集。」后插入：

```markdown
（commit 语境下投影源 = manifest ∪ 本批 staging source 卡——F5 同判据预检，suspect/skipped 卡不投影；同 slug 以 staging 版**替换** manifest 版；新 raw 一次盖章即全轴，无需 commit 后补跑 `--sync-raw-tags`）
```

- [ ] **Step 2: refs/ingest.md 第 4 步补半句**

`refs/ingest.md:28` 行尾「提交卡写当前 protocol_version。」后追加：「新 raw 的双轴 tag 在 commit 内一次盖齐（语义轴投影含本批 staging source 卡，suspect 卡不投影）。」

- [ ] **Step 3: CHANGELOG + overview**

`CHANGELOG.md` `[Unreleased]` 的 **`### 变更` 段**加条目（该文件 `[Unreleased]` 下分「新增/变更」两段，本条系 commit 行为变更归「变更」段）：

```markdown
- commit 盖章语义轴叠加本批 staging source 卡：新入库 raw 一次盖章即双轴齐全，commit 后 lint 直接 0（此前需手动 `--sync-raw-tags` 补语义轴）
```

`docs/project-overview.md`：`grep -n "语义轴\|盖章" docs/project-overview.md` 命中描述 commit 盖章机制处，同步补「commit 语境投影含本批 staging source 卡（替换语义）」半句；无命中则跳过（记录于 Task 5 收口条目）。

- [ ] **Step 4: pytest 复跑 + Commit**

```bash
.venv/Scripts/python.exe -m pytest tests/ -q   # 预期不变 326+5（协议文字不触测试面）
git add .claude/skills/llm-wiki/protocol/SCHEMA.md .claude/skills/llm-wiki/refs/ingest.md CHANGELOG.md docs/project-overview.md
git commit -m "docs(protocol): BL-61 SCHEMA §3 commit 叠加语义 + refs/ingest/CHANGELOG/overview 同步（触 pv）"
```

---

### Task 3: 两 vault pv 迁移 + lint 验收（controller 亲跑）

- [ ] **Step 1: 迁移前基线**（预期两 vault `protocol_stale` 全量报出）

```bash
python .claude/skills/llm-wiki/engine/lint.py vault 2>&1 | tail -2
python .claude/skills/llm-wiki/engine/lint.py vault-test 2>&1 | tail -2
```

- [ ] **Step 2: force migrate + 终态**

```bash
python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version vault --force
python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version vault-test --force
python .claude/skills/llm-wiki/engine/lint.py vault
python .claude/skills/llm-wiki/engine/lint.py vault-test
# 预期双 0 finding；diff 核验变更行全部为 protocol_version 新旧对、无卡内容触碰
git -C vault add -A && git -C vault commit -m "chore(vault): BL-61 pv force migrate（SCHEMA 措辞级变更，盲刷安全——BL-53/56 同型先例）"
git -C vault-test add -A && git -C vault-test commit -m "chore(vault-test): BL-61 pv force migrate"
```

---

### Task 4: 真实批次验证（用户验收项——新文档入库直接验证）

**前置**：验收文档执行时向用户确认来源（用户提供 or 本会话产出一份新调研报告）。

- [ ] **Step 1: 完整 ingest 流程**（按 refs/ingest.md 四步，不得跳步）：ingest_front 归一化 → 落 raw → `--plan` → 编卡（source 主卡 + find-related + append-related + journal）→ `--commit`。
- [ ] **Step 2: 直接验收五项**（**全程不跑 `--sync-raw-tags` 作为补救**）：
  1. commit 输出正常（无 suspect）；
  2. **commit 后立即 `python .claude/skills/llm-wiki/engine/lint.py vault` → 0 finding**（重点：无 `raw_semantic_missing`）；
  3. 新 raw frontmatter `tags:` 双轴齐全（路径轴 + 语义轴 = source 卡 tags 投影）；
  4. `--plan` → 0 to_compile；
  5. `--sync-raw-tags` 复跑汇总行 `盖章 0`（证明 commit 已盖全——幂等佐证非补救）。
- [ ] **Step 3: vault git 提交 + 维护日志追加本批条目（注明 BL-61 真实链路验证 ✓）**。

---

### Task 5: 收口（controller 亲跑）

- [ ] **Step 1: 登记册 BL-61 行 → ✅**（commit 链 + 两 vault 迁移数字 + Task 4 五项验收实录 + 维护日志收口条目）。
- [ ] **Step 2: CLAUDE.md 事实行**：pytest 基线 `323 passed + 5 skipped` → `327 passed + 5 skipped`（事实变化；状态段纪律允许，不加批次段落）。
- [ ] **Step 3: 收口提交**

```bash
git add CLAUDE.md docs/backlog/future-work-and-tech-debt.md
git commit -m "docs: BL-61 收口——登记册 ✅ + CLAUDE.md pytest 基线 327+5；真实批次验证五项全过"
```

---

## 风险与边界（防「修一个漏三个」）

| 风险 | 处置 |
|---|---|
| suspect/skipped 卡被提前投影 → mirror_drift | `_commit_stamp_context` 预检 = F5 同判据；护栏测试 `overlay_skips_suspect` 锁定 |
| updated 卡删 tag → 旧 tag 残留（并集陷阱） | `exclude_slugs` 替换语义；判别性测试 `overlay_replaces_updated_card_tags` + `overlay_replaces_deleted_all_tags`（删部分/删光两形态）锁定（并集实现必挂） |
| 替换语义漏剔除形态：删光可投影 tag（mapped 空）/ type 翻转 source→concept | exclude 判据按「manifest 旧条目 type=source ∧ 本批将提交」判定，与 staging type/mapped 非空解耦（审查 v1.1 修订） |
| overlay 锚定集与 manifest 落盘键集口径差（反斜杠 sources / 空 sources 走 journal raw fallback） | overlay 键 `replace("\\", "/")` 归一 + sources 空时回落 journal raw（对齐 `_anchored_raws_of_entry`） |
| `--sync-raw-tags` 独立路径被改坏 | 默认参数零改动；既有 `test_cli_sync_raw_tags` / `test_stamp_writes_axes_idempotent` 回归锁定 |
| 「先盖章后算 sha」不变量破坏（log/manifest 同 raw 记不同 sha） | 盖章位置仍在一切 sha 计算之前（仅 journal 去重这一纯函数前移）；主路径测试断言 manifest hash == 盖章后字节 |
| pv 迁移误伤卡内容 | 盲刷安全先例（BL-53/56：措辞级协议变更零编卡规则影响）；Task 3 diff 核验 protocol_version 行 |
| **崩溃窗口（如实声明，审查 A-3 修订）** | updated 换 tag 批次崩溃在 stamp→落盘窗口：raw 已写**未来态** tags、`--recover` 走 MAINTAIN 丢弃该更新后 raw 残留未来态 → `mirror_drift` 点名、`--sync-raw-tags` 一键机械收敛（无数据丢失）。此系本修复相对现状的**净新增窄窗口**（修复前同窗口自洽），代价可接受：fail-visible + 机械可修 + 仅 updated 换 tag 批次可触发 |

**已知既有盲区（非本批引入、不扩 scope，留观察）**：lint 的 `mirror_drift` / `raw_semantic_missing` 只迭代 `_semantic_axes_for_raws` 的**键集**——raw 一旦无任何 source 卡锚定（掉出投影键集），其 frontmatter 残留的语义 tag 对四 rule 静默。本批替换语义修复后正常流程不产生该状态（审查 A-2 附带发现）；若未来词表治理/归档操作制造该形态，由 `--sync-raw-tags` 收敛。

## Self-Review（已执行）

- **覆盖**：根因三处机制（预检/替换/独立路径）各有测试锁定；用户验收诉求落在 Task 4 五项；登记→实施→迁移→真实验证→收口顺序对齐项目惯例（BL-60 B-F7 / BL-53 T3 / BL-50 真机法）。
- **占位符**：无 TBD；Task 4 文档来源留待用户输入（验收输入项，非实现缺口）。
- **类型一致**：`_commit_stamp_context` 返回 `(dict[str, list[str]], set[str])` 与 `stamp_raw_tags(source_overlay=dict, exclude_slugs=set)` 消费端一致；`semantic[rel]` 合并后保持 sorted-list 形状（`stamp_raw_tags:846` 消费不变）。

## 修订记录

- v1.0（2026-09-13）：初稿。
- v1.1（2026-09-13）：双 subagent 对抗审查（A 引擎机制 / B 编排一致性，7 findings）经主会话逐条独立复核**全部成立、零误报、全吸收**——**Important 五条**：①4b 代码切片转录错误 `t[len("wiki")]` → `t[len("wiki/")]`（否则产出 `raw//x` 双斜杠 tag，A-1）；②exclude 判据原「mapped 非空才 add slug」在 updated 卡**删光可投影 tag** 边界失效（旧贡献未剔除、残留且该形态下四 raw-tag rule 因 raw 掉出投影键集而全静默）→ exclude 改按「manifest 旧条目 type=source ∧ 本批将提交」判定、与 staging type/mapped 解耦，顺带覆盖 type 翻转 source→concept 形态（A-2/A-5/B-1），并追加判别性测试 `overlay_replaces_deleted_all_tags`；③「崩溃窗口无新增」声明证伪——updated 换 tag 批次崩溃在 stamp→落盘窗口时 recover 走 MAINTAIN 后 raw 残留未来态 tags、需 `--sync-raw-tags` 收敛（净新增窄窗口）→ 风险表如实改写并声明接受（A-3）；④overlay 锚定集与 manifest 落盘键集口径差（反斜杠 sources / 空 sources 走 journal raw fallback）→ 键归一 + fallback 对齐 `_anchored_raws_of_entry`（A-4）；⑤plan 文件自身无任何 Task git add（登记册链接断链）→ Task 1 Step 1 补入库（B-2）。**Minor 一条**：CHANGELOG 条目落点补明 `### 变更` 段（B-3）。附带发现留观察：lint 四 raw-tag rule 只迭代投影键集的既有盲区（非本批引入，风险表尾注）。pytest 预期 326+5 → **327+5**（+4 新测）。
