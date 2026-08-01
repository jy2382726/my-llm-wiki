# BL-34/36 实施计划：图链正则放宽 + origin/av 四入口统一 + 派生卡 sources 锚定

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 修复 BL-34（raw 图链正则不支持 stem 含空格/`)`）+ BL-36（origin/av 四入口分两派统一 + 派生卡 sources 锚定约束 + lint `raw_unanchored` 防 orphan raw 再现），为 BL-37 知识编译深度建模铺路。

**Architecture:** 三段递进——① BL-34 单行正则放宽（ingest_front）；② BL-36①③ 抽 `_derive_sources_fields` helper，commit/sync/recover/rederive 四入口统一 origin/av 派生（规约态零行为变化，非规约态消除两派）；③ BL-36② 协议层加「派生卡 sources 必记」约束 + lint `raw_unanchored`（raw 视角查孤立 raw）。①③改 engine 不触 pv；②改 AGENTS/SCHEMA 触 pv，两 vault force migrate 回填。

**Tech Stack:** Python stdlib（compile/lint 零第三方 import）；pytest；engine 在 `.claude/skills/llm-wiki/engine/`；协议在 `.claude/skills/llm-wiki/protocol/`；测试在 `tests/`。

## Global Constraints

- **语言**：所有面向人类的文本（commit message、文档、lint msg、代码注释）用中文；代码/标识符/技术名词用英文（项目铁律，CLAUDE.md）。
- **零依赖红线**：compile.py / lint.py 顶层零第三方 import（ingest_front 局部 curl_cffi 例外，本批不涉及）。
- **Skill 文档自闭环**：改 AGENTS/SCHEMA 禁引项目 docs（specs/plans/LEARNINGS/BL-# 编号），内容内联（CLAUDE.md 铁律 + memory `skill-vault-self-contained-no-docs-refs`）。
- **hash 归一**：`compute_file_hash` 已是「归一化行尾后字节」（CRLF→LF），本批复用不改。
- **pytest 基线**：213 passed + 5 skipped（本批前）；每 task 跑全量自验无回归。
- **触 pv 回填**：改 AGENTS/SCHEMA → `compute_protocol_version` 变 → 两 vault（`vault/` + `vault-test/`，独立 git repo）跑 `compile.py --migrate-protocol-version <vault> --force` 刷全卡 pv。
- **git**：产品 repo 在主目录 commit；vault 用 `git -C <vault>`（禁 `cd vault`，LEARNINGS L10）；commit message 结尾 `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`。
- **review 节奏**：pytest 每 task 必跑；代码 review 按模块（BL-34 / BL-36-engine / BL-36-协议）批次末整体做，不每 task（memory `module-level-review-not-task`）。

## File Structure

| 文件 | 职责 | 本批改动 |
|---|---|---|
| `engine/ingest_front.py` | BL-34 图链规整正则 | `_RAW_IMG_RE` 改 |
| `engine/compile.py` | origin/av/raw_hashes 派生 + 四入口 | 加 `_derive_sources_fields` helper；commit/sync/recover/rederive 四处改用 |
| `engine/lint.py` | 结构 lint | 加 `_check_raw_unanchored` rule + run_lint 调度 + docstring rule 数 |
| `protocol/AGENTS.md` | 编译器协议 | §1② 加 sources 锚定约束 + §8 rule 列表 |
| `protocol/SCHEMA.md` | 数据契约 | §8.2 收口开放问题 + §8.5 加 raw_unanchored rule 段 |
| `tests/test_ingest_front.py` | ingest_front 测 | +1 stem 含空格/`)` 测 |
| `tests/test_compile.py` | compile 测 | +helper 三分支测 + commit origin 非规约态测 + rederive no-op origin 断言 |
| `tests/test_lint.py` | lint 测 | +3 raw_unanchored 测 |
| `docs/backlog/future-work-and-tech-debt.md` | 待办登记册 | BL-34/36 ✅ + 维护日志 |
| `CLAUDE.md` | 项目宪法 | 现状同步（批次里程碑段） |
| `vault/` + `vault-test/` | 两 vault 实例 | force migrate pv 回填 |

---

## Task 1: BL-34 图链正则放宽（`_RAW_IMG_RE` 放行 stem 含空格/`)`）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/ingest_front.py:76`
- Test: `tests/test_ingest_front.py`（加测）

**Interfaces:** 无新接口；改常量正则。

- [ ] **Step 1: 写失败测试**

追加到 `tests/test_ingest_front.py`（置于 `test_place_raw_images_normalizes_legacy_bare_images` 之后）：

```python
def test_place_raw_images_stem_with_space_and_paren(tmp_path):
    """BL-34：stem 含空格 + ) 时 <stem>.images/<file> 图链须规整成裸 images/<file>。
    旧正则 [^)\\s]* 在空格/) 截断 → 匹配失败 → 图链不规整、raw 图断。"""
    import ingest_front
    v = tmp_path / "vault"
    stem = "Agent Skill开发与Harness驾驭工程实战课件(4)"
    raw_id = "agent-skill-harness"
    img_dir = v / ".ingest-in" / f"{stem}.images"
    img_dir.mkdir(parents=True)
    (img_dir / "a.jpg").write_bytes(b"JPGDATA")
    raw_dir = v / "raw" / "doc" / raw_id
    raw_dir.mkdir(parents=True)
    (raw_dir / "index.md").write_text(
        f"# t\n![]({stem}.images/a.jpg)", encoding="utf-8")
    n = ingest_front.place_raw_images(v, stem, "doc", raw_id)
    assert n == 1
    assert (raw_dir / "images" / "a.jpg").read_bytes() == b"JPGDATA"
    md_out = (raw_dir / "index.md").read_text(encoding="utf-8")
    assert "![](images/a.jpg)" in md_out
    assert f"{stem}.images/" not in md_out   # stem 前缀已剥
```

- [ ] **Step 2: 运行测试验证失败**

Run: `python -m pytest tests/test_ingest_front.py::test_place_raw_images_stem_with_space_and_paren -v`
Expected: FAIL（图链未规整，`![](images/a.jpg)` 不在输出，仍含 `<stem>.images/`）

- [ ] **Step 3: 改正则**

`engine/ingest_front.py:76`，prefix 段 `[^)\s]*` → `.*?`：

```python
# 前：
_RAW_IMG_RE = re.compile(r'!\[([^\]]*)\]\([^)\s]*images/([^)\s]+)(?:\s+"[^"]*")?\)')
# 后：
_RAW_IMG_RE = re.compile(r'!\[([^\]]*)\]\(.*?images/([^)\s]+)(?:\s+"[^"]*")?\)')
```

同步更新上方 L74-75 注释里的「`[^)\s]*`」措辞（若注释提到该字符类，改为「`.*?` 非贪婪到 images/，放行 stem 含空格/`)`」）。

- [ ] **Step 4: 运行测试验证通过**

Run: `python -m pytest tests/test_ingest_front.py::test_place_raw_images_stem_with_space_and_paren -v`
Expected: PASS

- [ ] **Step 5: 全量自验**

Run: `python -m pytest tests/test_ingest_front.py -v`
Expected: 全绿（含既有 place_raw_images 测无回归）

- [ ] **Step 6: 提交**

```bash
git add .claude/skills/llm-wiki/engine/ingest_front.py tests/test_ingest_front.py
git commit -m "fix(ingest-front): BL-34 _RAW_IMG_RE 放行 stem 含空格/)（图链规整）

[^)\s]* → .*? 非贪婪到 images/，stem 如 Agent Skill...(4) 不再截断。
+ stem 含空格/) 测。辽宁奥瑞金 stem 无特殊字符未触发，本次 Agent Skill 课件实测触发。

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 2: 抽 `_derive_sources_fields` helper（origin/av/raw_hashes 四入口统一基座）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py`（`_derive_raw_hashes` 之后，约 L665）
- Test: `tests/test_compile.py`

**Interfaces:**
- Produces: `_derive_sources_fields(root, sources, fallback_raw=None) -> tuple[str, dict, str]`，返回 `(origin, raw_hashes, adapter_version)`。供 Task 3 四入口调用。

- [ ] **Step 1: 写失败测试**

追加到 `tests/test_compile.py`（置于 `test_derive_sources_fields` 新增区域，紧邻 `_derive_raw_hashes` 相关测）：

```python
def test_derive_sources_fields_three_branches(tmp_path):
    """BL-36①③：_derive_sources_fields 三分支——
    sources 非空：origin=sources[0]、raw_hashes 各源、av=主源 raw_type；
    sources 空 + fallback_raw 存在：origin=fallback_raw、raw_hashes={}、av=raw_type；
    sources 空 + 无 fallback：manual / {} / ''。"""
    import compile
    root = _setup_minimal_vault(tmp_path)
    _, a_rel = _write_raw(root, "web", "a", "raw A\n")
    _, b_rel = _write_raw(root, "web", "b", "raw B\n")
    ha = compute_file_hash(root / a_rel)
    av_web = compute_adapter_version(PROTOCOL_DIR / "adapters", "web")
    # 分支1：sources 非空（多源）
    origin, raw_hashes, av = compile._derive_sources_fields(
        str(root), [a_rel, b_rel])
    assert origin == a_rel
    assert raw_hashes == {a_rel: ha, b_rel: compute_file_hash(root / b_rel)}
    assert av == av_web
    # 分支2：sources 空 + fallback_raw 存在
    origin, raw_hashes, av = compile._derive_sources_fields(
        str(root), [], fallback_raw=a_rel)
    assert origin == a_rel
    assert raw_hashes == {}
    assert av == av_web
    # 分支3：sources 空 + fallback_raw 不存在
    origin, raw_hashes, av = compile._derive_sources_fields(
        str(root), [], fallback_raw="raw/web/missing.md")
    assert origin == "manual"
    assert raw_hashes == {}
    assert av == ""
    # 分支4：sources 空 + 无 fallback
    origin, raw_hashes, av = compile._derive_sources_fields(str(root), [])
    assert origin == "manual" and raw_hashes == {} and av == ""
```

- [ ] **Step 2: 运行测试验证失败**

Run: `python -m pytest tests/test_compile.py::test_derive_sources_fields_three_branches -v`
Expected: FAIL（`AttributeError: module 'compile' has no attribute '_derive_sources_fields'`）

- [ ] **Step 3: 实现 helper**

在 `engine/compile.py` `_derive_raw_hashes`（L664）之后插入：

```python
def _derive_sources_fields(root, sources, fallback_raw=None):
    """origin / raw_hashes / adapter_version 派生（commit/sync/recover/rederive 四入口统一）。
    - sources 非空：origin=sources[0]、raw_hashes=_derive_raw_hashes(sources)、av=主源 raw_type；
    - sources 空 + fallback_raw（commit/recover 传 journal raw）文件存在：origin=fallback_raw、raw_hashes={}、av=raw_type；
    - 否则：manual / {} / ''。
    recover 调后须将 av 覆盖为 ''（manifest 临时态，下次 commit 重建）。
    origin/av 统一消除「journal raw vs sources[0]」两派；raw_hashes 仍由 _derive_raw_hashes 管。"""
    if sources:
        primary = sources[0].replace("\\", "/")
        raw_hashes = _derive_raw_hashes(root, sources)
    elif fallback_raw and (Path(root) / fallback_raw).exists():
        primary = fallback_raw.replace("\\", "/")
        raw_hashes = {}
    else:
        return ("manual", {}, "")
    raw_type = ""
    parts = Path(primary).as_posix().replace("\\", "/").split("/")
    if len(parts) > 1 and parts[0] == "raw":
        raw_type = parts[1]
    av = compute_adapter_version(PROTOCOL_DIR / "adapters", raw_type) if raw_type else ""
    return (primary, raw_hashes, av)
```

- [ ] **Step 4: 运行测试验证通过**

Run: `python -m pytest tests/test_compile.py::test_derive_sources_fields_three_branches -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add .claude/skills/llm-wiki/engine/compile.py tests/test_compile.py
git commit -m "feat(compile): BL-36①③ 抽 _derive_sources_fields helper（origin/av 四入口统一基座）

四分支：sources 非空 / 空+fallback / 空+无fallback / 空。下一步四入口改用它。

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 3: 四入口（commit/sync/recover/rederive）改用 helper

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py`：
  - `commit_session` L1147-1162（manifest 字段裁决块）
  - `sync_manifest` L770-805（注册块 origin/av 双分支）
  - `recover` L1644-1678（FORWARD/DEGRADE 两处注册块）
  - `rederive_raw_hashes` L1506-1542（new_origin/new_raw_hashes/new_av 三段）
- Test: `tests/test_compile.py`（加非规约态测 + 增强 no-op 测）

**Interfaces:**
- Consumes: `_derive_sources_fields(root, sources, fallback_raw=None)`（Task 2）
- Produces: 四入口 origin/av 派生口径统一（规约态零变化）。

- [ ] **Step 1: 加非规约态失败测试 + 增强 no-op 测**

追加到 `tests/test_compile.py`：

```python
def test_commit_origin_uses_sources_not_journal_raw(tmp_path):
    """BL-36①：commit origin 取 sources[0]，非 journal raw（四入口统一）。
    非规约态 journal raw≠sources[0] → origin=sources[0]（与 sync/rederive 一致）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    (v / "raw" / "web" / "a.md").write_text("raw A\n", encoding="utf-8")   # sources[0]
    (v / "raw" / "web" / "b.md").write_text("raw B\n", encoding="utf-8")   # journal raw（非规约）
    _write_source_staging(v, "src1", sources=["raw/web/a.md"], title="T")
    h = _staging_hash(v, "src1")
    _write_journal(v, sid="s1", card="src1", new_content_hash=h,
                   raw="raw/web/b.md", action="created")   # journal raw=b ≠ sources[0]=a
    commit_session("s1", str(v))
    m = load_manifest(vault_root=str(v))
    assert m["src1"]["origin"] == "raw/web/a.md"   # sources[0]，非 journal raw b
    assert m["src1"]["raw_hashes"] == {"raw/web/a.md": compute_file_hash(v / "raw" / "web" / "a.md")}
```

并增强既有 `test_commit_then_rederive_is_noop`（约 L1951 后），在 raw_hashes 断言后补 origin 断言：

```python
    m = load_manifest(vault_root=str(v))
    assert m["src1"]["raw_hashes"] == {
        "raw/web/a.md": compute_file_hash(v / "raw" / "web" / "a.md"),
        "raw/web/b.md": compute_file_hash(v / "raw" / "web" / "b.md")}
    assert m["src1"]["origin"] == "raw/web/a.md"   # BL-36①：commit origin == sources[0]
    # commit 写的与 rederive 算的口径一致 → no-op
    assert compile.rederive_raw_hashes(str(v)) == {"rederived": []}
```

- [ ] **Step 2: 运行测试**

Run: `python -m pytest tests/test_compile.py::test_commit_origin_uses_sources_not_journal_raw tests/test_compile.py::test_commit_then_rederive_is_noop -v`
Expected: `test_commit_origin_uses_sources_not_journal_raw` FAIL（旧行为 origin=journal raw b）；`test_commit_then_rederive_is_noop` 此时仍 PASS（规约态）。

- [ ] **Step 3: 改 commit_session（L1147-1162）**

替换 manifest 字段裁决块：

```python
        # manifest 字段裁决：origin/av/raw_hashes 统一走 _derive_sources_fields（BL-36①③）。
        # sources 非空→origin=sources[0]；sources 空→fallback journal raw；再空→manual。
        # recover 临时态语义不适用 commit（commit 写完整字段）。
        origin, raw_hashes, adapter_version = _derive_sources_fields(
            root, _normalize_sources(fm.get("sources")), fallback_raw=raw)

        manifest_updates[slug] = {
            "type": card_type,
            "origin": origin,
            "raw_hashes": raw_hashes,
            "content_hash": final_hash,       # F5：bump 改写 staging 则用 final_hash
            "adapter_version": adapter_version,
            "protocol_version": compute_protocol_version(),
            "last_session": sid,
            "updated": updated_val,            # F5：实质变更 bump 到 today，否则原值
        }
```

（删掉原 L1153-1162 的 `raw_hashes, origin, adapter_version = {}, "manual", ""` + `if raw and (root / raw).exists():` 整块。）

- [ ] **Step 4: 改 sync_manifest（L770-805）**

替换注册块 origin/av 派生：

```python
        sources = _normalize_sources(fm.get("sources"))
        origin, raw_hashes, adapter_version = _derive_sources_fields(root, sources)
        manifest[slug] = {
            "type": fm.get("type", ""),
            "origin": origin,
            "raw_hashes": raw_hashes,
            "content_hash": compute_file_hash(card_path),
            "adapter_version": adapter_version,
            "protocol_version": compute_protocol_version(),
            "last_session": "",
            "updated": fm.get("updated", "") or "",
        }
        new_slugs.append(slug)
```

（删掉原 L783-805 的 `if sources: ... else: ...` 双分支。sync 无 fallback——新卡 sources 空即 manual。）

- [ ] **Step 5: 改 recover 两处注册块（L1644-1659 FORWARD / L1665-1678 DEGRADE）**

在 L1642 附近把 `rec_raw_hashes` 单独计算改为**一次** helper 调用拿 origin+raw_hashes（av 弃用，两处注册块仍硬写 `""` 保 BL-11 临时态）：

```python
            rec_origin, rec_raw_hashes, _ = _derive_sources_fields(
                root, _normalize_sources(rec_fm.get("sources")), fallback_raw=entry.get("raw"))
```

（删掉原 `rec_raw_hashes = _derive_raw_hashes(...)` 单独行——helper 内部已调 `_derive_raw_hashes`，避免重复算。helper 在 L1642 的 `if actual_hash is not None:` 分支内调用一次，FORWARD/DEGRADE 两处注册块共用 `rec_origin` / `rec_raw_hashes`。）

注册块（两处）origin 字段用 `rec_origin`，`adapter_version` 仍 `""`（临时态，保 BL-11 设计）：

```python
                    manifest[slug] = {
                        "type": _dir_to_type(dir_name),
                        "origin": rec_origin,
                        "raw_hashes": rec_raw_hashes,
                        "content_hash": actual_hash,   # FORWARD 用 actual_hash / DEGRADE 用 actual_hash
                        "adapter_version": "",
                        "protocol_version": compute_protocol_version(),
                        "last_session": "",
                        "updated": "",
                    }
```

（`rec_raw_hashes` 已在 L1642 算，保留；新增 `rec_origin`。两处注册块 origin 从 `(entry.get("raw") or "manual")` 改为 `rec_origin`。）

- [ ] **Step 6: 改 rederive_raw_hashes（L1506-1542）**

替换三段重复派生：

```python
        sources = _normalize_sources(fm.get("sources"))
        new_origin, new_raw_hashes, new_adapter_version = _derive_sources_fields(root, sources)
        changed = False
```

（删掉原 L1520-1532 的 `if sources: new_* ... else: new_*` 整块。后续 L1533-1542 的 `changed` 比对三字段不变。）

- [ ] **Step 7: 全量 pytest 自验**

Run: `python -m pytest tests/test_compile.py -v`
Expected: 全绿——`test_commit_origin_uses_sources_not_journal_raw` 转 PASS；`test_sync_registers_source_card_raw_hashes` / `test_recover_derives_multi_source_raw_hashes` / `test_rederive_raw_hashes` / `test_commit_then_rederive_is_noop` 等规约态测仍 PASS（零行为变化）。

- [ ] **Step 8: 提交**

```bash
git add .claude/skills/llm-wiki/engine/compile.py tests/test_compile.py
git commit -m "refactor(compile): BL-36①③ 四入口 origin/av 统一用 _derive_sources_fields

commit/sync/recover/rederive 改用 helper：origin 一律 sources[0]（sources 空
fallback journal raw），消除「journal raw vs sources[0]」两派 + DRY。规约态零
行为变化；非规约态（journal raw≠sources[0]）origin 取 sources[0]（与 sync/rederive
一致）。recover av 仍留空（临时态，BL-11 设计）。+ 非规约态测 + no-op origin 断言。

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 4: lint `raw_unanchored` rule（raw 视角查孤立 raw）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/lint.py`：
  - 加 `_check_raw_unanchored`（`_check_raw_hashes_stale` L449 之后）
  - `run_lint` L583 之后调度
  - docstring L8 rule 数 19→20
- Test: `tests/test_lint.py`

**Interfaces:** 无新接口；新 lint rule。Finding 结构 `{rule, slug, msg, severity}`（slug=raw 相对路径）。

- [ ] **Step 1: 写失败测试**

追加到 `tests/test_lint.py`（紧邻 `test_lint_raw_lost_*` 区域之后）：

```python
def test_lint_raw_unanchored_warns_when_no_card(tmp_path):
    """BL-36②：raw 存在但无任何卡锚定（raw_hashes/origin 均未引用）→ raw_unanchored warning。"""
    v = _setup_lint_vault(tmp_path / "vault")
    (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "web" / "orphan.md").write_text("raw\n", encoding="utf-8")   # 无卡引用
    (v / "raw" / "web" / "anchored.md").write_text("raw\n", encoding="utf-8")  # 被 origin 锚定
    _write_card(v, "concepts", "c1", _fm("c1"), "# c\n")
    _write_manifest(v, {
        "c1": {"type": "concept", "origin": "raw/web/anchored.md",
               "raw_hashes": {"raw/web/anchored.md": "abc"}, "content_hash": "x",
               "adapter_version": "", "last_session": "", "updated": "2026-07-13"},
    })
    findings = run_lint(str(v))
    unanchored = [f for f in findings if f["rule"] == "raw_unanchored"]
    assert len(unanchored) == 1
    assert unanchored[0]["slug"] == "raw/web/orphan.md"
    assert unanchored[0]["severity"] == "warning"


def test_lint_raw_unanchored_quiet_when_all_anchored(tmp_path):
    """BL-36②：所有 raw 均被锚定（raw_hashes 或 origin）→ 不报。"""
    v = _setup_lint_vault(tmp_path / "vault")
    (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "web" / "a.md").write_text("raw\n", encoding="utf-8")   # origin 锚定
    (v / "raw" / "web" / "b.md").write_text("raw\n", encoding="utf-8")   # raw_hashes 锚定
    _write_card(v, "concepts", "c1", _fm("c1"), "# c\n")
    _write_manifest(v, {
        "c1": {"type": "concept", "origin": "raw/web/a.md",
               "raw_hashes": {"raw/web/b.md": "abc"}, "content_hash": "x",
               "adapter_version": "", "last_session": "", "updated": "2026-07-13"},
    })
    findings = run_lint(str(v))
    assert not any(f["rule"] == "raw_unanchored" for f in findings)


def test_lint_raw_unanchored_skips_images_dir(tmp_path):
    """BL-36②：B2 目录式 raw 的 images/ 下的图不当 raw 扫（rglob *.md 也只扫 md，
    但显式排除 images 段防误判 index.md 同目录图）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    raw_dir = v / "raw" / "doc" / "pkg"
    (raw_dir / "images").mkdir(parents=True, exist_ok=True)
    (raw_dir / "index.md").write_text("# raw\n", encoding="utf-8")
    _write_card(v, "sources", "src1", _fm("src1"), "# s\n")
    _write_manifest(v, {
        "src1": {"type": "source", "origin": "raw/doc/pkg/index.md",
                 "raw_hashes": {"raw/doc/pkg/index.md": "abc"}, "content_hash": "x",
                 "adapter_version": "", "last_session": "", "updated": "2026-07-13"},
    })
    findings = run_lint(str(v))
    assert not any(f["rule"] == "raw_unanchored" for f in findings)
```

- [ ] **Step 2: 运行测试验证失败**

Run: `python -m pytest tests/test_lint.py::test_lint_raw_unanchored_warns_when_no_card -v`
Expected: FAIL（rule 不存在，findings 无 raw_unanchored）

- [ ] **Step 3: 实现 rule + 接入 run_lint**

在 `engine/lint.py` `_check_raw_hashes_stale`（L449）之后插入：

```python
def _check_raw_unanchored(manifest, vault_root, findings):
    """raw_unanchored：raw 文件存在但无任何卡锚定（raw_hashes/origin 均未引用）→ warning。
    防 orphan raw 再现（派生卡漏 sources → raw 无主，BL-36②）。raw 视角，与 raw_lost
    （卡→raw 不存在）、raw_hashes_stale（卡→raw 内容变）互补。slug=raw 相对路径。
    边界：刚 ingest 未 compile 的 raw 也会报（提示编译信号，agent 可忽略）。"""
    root = Path(vault_root)
    anchored = set()
    for slug, entry in manifest.items():
        if not isinstance(entry, dict):
            continue
        anchored.update(entry.get("raw_hashes", {}).keys())
        origin = entry.get("origin")
        if origin and origin != "manual":
            anchored.add(origin)
    raw_dir = root / "raw"
    if not raw_dir.exists():
        return
    for p in raw_dir.rglob("*.md"):
        if "images" in p.parts:
            continue
        rel = p.relative_to(root).as_posix().replace("\\", "/")
        if rel not in anchored:
            findings.append({"rule": "raw_unanchored", "slug": rel,
                             "severity": "warning",
                             "msg": f"raw 无卡锚定（未进任何卡 sources/raw_hashes）：{rel}"})
```

`run_lint`（L583 `_check_raw_hashes_stale` 之后）加调度：

```python
    _check_raw_lost(manifest, root, findings)
    _check_raw_hashes_stale(manifest, root, findings)
    _check_raw_unanchored(manifest, root, findings)   # BL-36②：raw 视角查孤立 raw
```

`run_lint` docstring（L533）「19 类」→「20 类」；模块 docstring L8「19 类结构 Finding」→「20 类结构 Finding」。

- [ ] **Step 4: 运行测试验证通过**

Run: `python -m pytest tests/test_lint.py -v`
Expected: 全绿（3 新测 PASS；既有 raw_lost 测无回归——raw_unanchored 是新维度，不与 raw_lost 冲突）

- [ ] **Step 5: 全量 pytest 自验**

Run: `python -m pytest tests/ -q`
Expected: 全绿（213 + Task1/2/3/4 新增 - 已删/调整 ≈ 预期 ~219）

- [ ] **Step 6: 提交**

```bash
git add .claude/skills/llm-wiki/engine/lint.py tests/test_lint.py
git commit -m "feat(lint): BL-36② 加 raw_unanchored rule（raw 视角查孤立 raw）

raw 存在但无任何卡锚定（raw_hashes/origin 均未引用）→ warning，防 orphan raw 再现
（派生卡漏 sources）。与 raw_lost/raw_hashes_stale 互补（raw 视角）。rule 19→20。
+3 测（无锚定报 / 全锚定静默 / 排除 images）。

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 5: 协议约束 + pv 回填 + 文档/backlog 收口（触 pv）

**Files:**
- Modify: `.claude/skills/llm-wiki/protocol/AGENTS.md`（§1② + §8 rule 列表）
- Modify: `.claude/skills/llm-wiki/protocol/SCHEMA.md`（§8.2 + §8.5）
- Modify: `docs/backlog/future-work-and-tech-debt.md`（BL-34/36 ✅ + 维护日志）
- Modify: `CLAUDE.md`（现状同步）
- Operate: `vault/` + `vault-test/`（force migrate）

**Interfaces:** 协议文本改动；触 pv。

- [ ] **Step 1: 核实当前协议文本**

Read `.claude/skills/llm-wiki/protocol/AGENTS.md` §1②（type 判断段，约 L40）+ §8（lint rule 列表）+ `.claude/skills/llm-wiki/protocol/SCHEMA.md` §8.2（约 L543-544）+ §8.5。
确认 B-1 复盘后 `hash` 字段措辞现状（SCHEMA §8.2「衍生卡 hash 填 ""」可能已改），据当前文本定收口措辞。

- [ ] **Step 2: 改 AGENTS §1② 加约束**

在 §1② 现有 type 判断段（「碎片 / 辅助 raw → 融入相关 source 卡的 `sources` 或提炼 `concept` / `query`」）之后追加 bullet：

```markdown
- **派生卡 sources 锚定**：派生卡（`query`/`howto`/`concept` 等）若内容派生自某 raw，frontmatter `sources` **必记**该 raw 路径（成编译卡 `origin=<raw_path>`、`raw_hashes` 记源，随源 raw 变更重编）；仅**纯派生卡**（`topic` 枢纽、无 raw 锚定的统领 `concept`）才 `origin=manual`、`raw_hashes={}`。漏记 sources 会被 lint `raw_unanchored`（§8.5）提示。
```

- [ ] **Step 3: 改 SCHEMA §8.2 收口 + §8.5 加 rule**

§8.2 把「多源衍生卡的源追踪属设计开放问题，不在本契约钉死」（L544 末）改为：

```markdown
派生自 raw 的卡（任意 type）`sources` 必记该 raw、`origin=<raw_path>`、`raw_hashes` 记源；仅纯派生卡（无 raw 锚定，如 `topic` 枢纽）才 `origin=manual`、`raw_hashes={}`。
```

§8.5（lint rule 段，与 raw_lost / raw_hashes_stale 并列）加：

```markdown
- raw_unanchored（raw 文件存在但无任何卡锚定：raw_hashes/origin 均未引用 → orphan raw；warning；BL-36②；与 raw_lost/raw_hashes_stale 互补——本 rule 是 raw 视角）
```

- [ ] **Step 4: 改 AGENTS §8 lint rule 列表**

AGENTS §8（lint rule 清单）加 `raw_unanchored` 一行（与 raw_lost / raw_hashes_stale 并列，措辞对齐 §8.5）。

- [ ] **Step 5: 验证 pv 变 + 跑全量 pytest**

Run: `python -m pytest tests/ -q`
Expected: 全绿（协议改动不影响 engine 测；protocol_stale 测若有快照断言 pv 值需确认——一般测 pv 变化逻辑不钉死具体值）

- [ ] **Step 6: 两 vault force migrate pv 回填**

```bash
python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version vault --force
python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version vault-test --force
```

Expected: 两 vault 全卡 protocol_version 刷到当前指纹（输出「迁移：N 条目强制刷新 protocol_version」）。

验证 lint（pv 变后不应有 protocol_stale，但可能有 raw_unanchored 命中——记录之）：

```bash
python .claude/skills/llm-wiki/engine/lint.py vault
python .claude/skills/llm-wiki/engine/lint.py vault-test
```

- [ ] **Step 7: backlog 收口**

`docs/backlog/future-work-and-tech-debt.md`：
- BL-34 行状态 ⬜→✅ + 末尾加「**✅ 已实施（2026-08-01，产品 `<commit>`）**：`_RAW_IMG_RE` `[^)\s]*`→`.*?` + stem 含空格/`)` 测。」
- BL-36 行状态 ⬜→✅ + 末尾加「**✅ 已实施（2026-08-01，产品 `<commit>` + 两 vault migrate）**：①③ 抽 `_derive_sources_fields` helper 四入口统一 + ② AGENTS §1②/SCHEMA §8.2 sources 锚定约束 + lint `raw_unanchored`（rule 19→20）。规约态零变化（rederive 幂等）。」
- 维护日志加一段（日期 + 三条收口概述 + pytest 计数 + commits）。

- [ ] **Step 8: CLAUDE.md 现状同步**

CLAUDE.md「当前状态」段加一条 BL-34/36 收口里程碑（日期 2026-08-01，三条概述，pytest 计数，触 pv 两 vault 回填）。

- [ ] **Step 9: 提交（产品 + 两 vault）**

产品 repo：
```bash
git add .claude/skills/llm-wiki/protocol/AGENTS.md .claude/skills/llm-wiki/protocol/SCHEMA.md docs/backlog/future-work-and-tech-debt.md CLAUDE.md
git commit -m "docs(protocol): BL-36② 派生卡 sources 锚定约束 + raw_unanchored lint rule

AGENTS §1② 加「派生自 raw 必记 sources」+ SCHEMA §8.2 开放问题收口 + §8.5/AGENTS §8
加 raw_unanchored rule（rule 19→20）。触 pv，两 vault force migrate 回填。
backlog BL-34/36 ✅ + 维护日志 + CLAUDE.md 现状同步。

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

两 vault（若 migrate 改了 manifest）：
```bash
git -C vault add .compile-manifest.json && git -C vault commit -m "chore(manifest): BL-36② protocol_version force migrate 回填

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
git -C vault-test add .compile-manifest.json && git -C vault-test commit -m "chore(manifest): BL-36② protocol_version force migrate 回填

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## 验收（全批）

- [ ] BL-34：`_RAW_IMG_RE` `.*?`；stem 含空格/`)` 测通过。
- [ ] BL-36①③：`_derive_sources_fields` helper；四入口统一；规约态 rederive 幂等；非规约态 commit origin=sources[0] 测通过。
- [ ] BL-36②：AGENTS §1② + SCHEMA §8.2 约束 + lint `raw_unanchored`（rule 20）。
- [ ] pytest 全绿（~219+），无回归。
- [ ] 两 vault force migrate（protocol_stale 清零）。
- [ ] backlog BL-34/36 ✅ + 维护日志 + CLAUDE.md 同步。
- [ ] 模块级 review（BL-34 / BL-36-engine / BL-36-协议）通过。

## 风险核实点（实施时确认）

1. **SCHEMA §8.2 当前文本**（B-1 复盘后 hash 字段措辞）——Step 1 核实，据实定收口措辞。
2. **F3 archive 对 manifest entry 的处理**——若 archive 删 manifest entry 导致归档卡 raw 被误报 raw_unanchored，`_check_raw_unanchored` 锚定集须纳入归档态 entry（现状遍历全 manifest entry，归档卡 entry 若仍在则其 raw_hashes 仍锚定 raw，不误报；若 archive 删 entry 则需调整——核实 archive_card 行为）。
3. **`test_commit_then_rederive_is_noop` 既有 origin 断言**——Step 1 增强前先读该测当前断言，确认插入点。
4. **recover 两处注册块 content_hash 字段**——FORWARD 用 `actual_hash`、DEGRADE 用 `actual_hash`（确认当前两处一致，改造时不改 content_hash 语义）。
