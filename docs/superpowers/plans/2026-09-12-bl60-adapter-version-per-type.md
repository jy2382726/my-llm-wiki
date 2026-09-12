# BL-60 根治（adapter_version per-type 映射）实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** manifest `adapter_version` 从单值 str 升级为 per-type 映射，根治跨 raw type 多源卡的永久性 `adapter_stale` 误报（BL-60），配套失联豁免、旧格式专项 rule、`raw_lost` 扩查 origin，并完成两 vault 迁移与 agent-skills 回锚验收。

**Architecture:** 写入端单点改 `_derive_sources_fields`（commit/sync/recover/rederive 四入口自动全通）；检查端两处（lint `adapter_stale` 逐 type 可满足比对 + 失联豁免、新 rule `adapter_version_legacy` 28→29、`raw_lost` 检查集扩含 origin、plan 匹配映射化 + 旧格式自愈）；协议触面（SCHEMA 6 处 + AGENTS 2 处触 pv，refs/upgrade/CHANGELOG/project-overview pv 外）；两 vault `--rederive-raw-hashes` + pv force migrate 迁移；回锚 agent-skills 作真实场景验收。

**Tech Stack:** Python stdlib（engine 零第三方红线不变）、pytest（`.venv/Scripts/python.exe -m pytest`）。

**Spec:** `docs/superpowers/specs/2026-09-12-bl60-adapter-version-per-type-design.md`（v1.2，对抗审查已收口——实施冲突时以 spec 为准）。

## Global Constraints

- **语言**：仓库文档/注释/commit 信息一律中文；Skill 协议文件内禁含 BL-#/L#/项目 docs 引用（**T4/T5 落盘文本以 plan 给定文本为准，其中不得出现任何 BL-#/spec 字样**）。
- **cwd 恒 = 产品 repo 根**（`E:\AIProject\my-llm-wiki`）；vault 由位置参数指定，**绝不 `cd` 进 vault**；vault git 一律 `git -C <vault>`。
- **测试命令**：`.venv/Scripts/python.exe -m pytest tests/ -q`（Windows；engine 调用 `python .claude/skills/llm-wiki/engine/<script>.py`）。
- **TDD 判别性**：每个新测试先在旧代码上确认 RED（本 plan 已标注各测的判别点），再实现转 GREEN。
- **engine 红线**：compile.py / lint.py 顶层零第三方 import。
- **commit 信息**：末行 `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`。
- **T4（协议字节变）后**：两真 vault 的 lint 会满屏 `protocol_stale`——**预期**，T6/T7 迁移消除；T4-T5 期间不需要动 vault。
- pytest 基线：309 passed + 5 skipped（收口时以实际数更新 CLAUDE.md）。

## File Structure

| 文件 | 职责 | 动作 |
|---|---|---|
| `.claude/skills/llm-wiki/engine/compile.py` | 写入端派生 + plan 匹配 | 改（T1） |
| `.claude/skills/llm-wiki/engine/lint.py` | adapter_stale 重写 + legacy rule + raw_lost 扩查 | 改（T2/T3） |
| `tests/test_compile.py` / `tests/test_lint.py` | 单测 | 改+增（T1/T2/T3） |
| `docs/guides/phase-iii-test/setup_seed.py` | 冻结脚手架的 2 行格式同步 | 改（T1） |
| `protocol/SCHEMA.md` / `protocol/AGENTS.md` | 协议（触 pv） | 改（T4） |
| `refs/ingest.md` / `refs/lint.md` / `docs/guides/upgrade.md` / `CHANGELOG.md` / `docs/project-overview.md` | 文档（pv 外） | 改（T5） |
| `vault/`、`vault-test/` 两 manifest | 数据迁移 + 回锚 | 迁移（T6/T7） |
| `docs/backlog/...` / `CLAUDE.md` / spec 状态行 | 收口 | 改（T8） |

---

### Task 1: engine 写入端映射化 + plan 匹配映射化（compile.py 全部改动）

**执行者**：fresh implementer。

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py:694-719`（`_derive_sources_fields`）、`:1021`（sync 调用点无需改码）、`:1116-1153`（`plan_compile` 匹配块）、`:1984-1997`（rederive docstring）、`:2141`/`:2160`（recover 两字面量）、`:684-685`/`:695-703`/`:1009-1010`/`:1117`（docstrings）
- Modify: `tests/test_compile.py`（存量断言改造 + fixture sweep + 新增 4 测）
- Modify: `docs/guides/phase-iii-test/setup_seed.py:334`/`:339`

**Interfaces:**
- Produces: `_derive_sources_fields(root, sources, fallback_raw=None, card_type=None) -> tuple[str, dict, dict]`——第三元素从 `str` 改为 `dict`（`{"<raw_type>": "<sha>"}`；manual/topic/entity 为 `{}`）；`plan_compile` 匹配条件改 `isinstance(av_rec, dict) and av_rec.get(rtype) == av`。T2/T3 依赖此语义不变。

- [ ] **Step 1: 写失败测试（新 4 测追加到 test_compile.py 既有 derive 测试组 :1954-2005 之后）**

```python
def test_derive_sources_fields_multi_type_map(tmp_path):
    """BL-60：多源跨 type → av 为各存在源 type 的映射（同 type 共一项、不存在源不进映射）。"""
    v = tmp_path / "v"
    (v / "raw" / "web").mkdir(parents=True)
    (v / "raw" / "doc").mkdir(parents=True)
    (v / "raw" / "web" / "a.md").write_text("a", encoding="utf-8")
    (v / "raw" / "web" / "b.md").write_text("b", encoding="utf-8")
    (v / "raw" / "doc" / "c.md").write_text("c", encoding="utf-8")
    srcs = ["raw/web/a.md", "raw/doc/c.md", "raw/web/b.md", "raw/doc/ghost.md"]
    origin, hashes, av = compile._derive_sources_fields(v, srcs)
    av_web = compile.compute_adapter_version(compile.PROTOCOL_DIR / "adapters", "web")
    av_doc = compile.compute_adapter_version(compile.PROTOCOL_DIR / "adapters", "doc")
    assert origin == "raw/web/a.md"
    assert set(hashes) == {"raw/web/a.md", "raw/doc/c.md", "raw/web/b.md"}  # ghost 不记
    assert av == {"web": av_web, "doc": av_doc}


def test_derive_sources_fields_single_source_map(tmp_path):
    v = tmp_path / "v"
    (v / "raw" / "web").mkdir(parents=True)
    (v / "raw" / "web" / "a.md").write_text("a", encoding="utf-8")
    _, _, av = compile._derive_sources_fields(v, ["raw/web/a.md"])
    assert av == {"web": compile.compute_adapter_version(compile.PROTOCOL_DIR / "adapters", "web")}


def test_derive_sources_fields_fallback_raw_map(tmp_path):
    """sources 空 + fallback_raw 存在 → 单 type 映射、raw_hashes={}。"""
    v = tmp_path / "v"
    (v / "raw" / "doc").mkdir(parents=True)
    (v / "raw" / "doc" / "x.md").write_text("x", encoding="utf-8")
    origin, hashes, av = compile._derive_sources_fields(v, [], fallback_raw="raw/doc/x.md")
    assert origin == "raw/doc/x.md"
    assert hashes == {}
    assert av == {"doc": compile.compute_adapter_version(compile.PROTOCOL_DIR / "adapters", "doc")}


def test_derive_sources_fields_entity_short_circuit_empty_map(tmp_path):
    """entity/topic 短路 → ("manual", {}, {})——av 空 dict 非 str。"""
    assert compile._derive_sources_fields(tmp_path, ["raw/web/a.md"], card_type="entity") \
        == ("manual", {}, {})


def test_plan_old_str_av_selfheals_to_compile(tmp_path):
    """旧单值 str av（即便是现值）→ plan 匹配的 isinstance 门恒不匹配 → to_compile
    （commit 重写为映射即自愈）。旧代码 str==str 匹配 → skipped → 本测 RED。"""
    root = _setup_minimal_vault(tmp_path)
    (root / "adapters" / "web.md").parent.mkdir(parents=True, exist_ok=True)
    (root / "adapters" / "web.md").write_text("adapter v1\n", encoding="utf-8")
    _, raw_rel = _write_raw(root, "web", "foo", "raw body\n")
    h = compute_file_hash(root / raw_rel)
    av = compute_adapter_version(root / "adapters", "web")  # 旧单值格式（str）
    _write_card(root, "concepts", "foo",
                f"id: foo\ntype: concept\naliases: []\nhash: {h}", "# foo\n")
    _write_manifest(root, {
        "foo": {"type": "concept", "origin": raw_rel,
                "raw_hashes": {raw_rel: h}, "content_hash": "x",
                "adapter_version": av, "last_session": "", "updated": "2026-09-12"},
    })
    result = plan_compile(root, adapters_dir=str(root / "adapters"))
    assert raw_rel in result["to_compile"]  # raw 字节与 hash 均未变，仅 av 旧格式 → 仍列待编
    assert result["skipped"] == []


def test_plan_cross_type_card_vouches_each_type(tmp_path):
    """跨 type 多源卡（av 映射全记现值）为其锚定的每个 type 的 raw 正确 vouch → 双 skipped。
    旧代码 dict != str 恒不匹配 → 双 to_compile → 本测 RED。"""
    root = _setup_minimal_vault(tmp_path)
    (root / "adapters").mkdir(parents=True, exist_ok=True)
    (root / "adapters" / "web.md").write_text("adapter web\n", encoding="utf-8")
    (root / "adapters" / "doc.md").write_text("adapter doc\n", encoding="utf-8")
    _, w_rel = _write_raw(root, "web", "w1", "w\n")
    _, d_rel = _write_raw(root, "doc", "d1", "d\n")
    hw, hd = compute_file_hash(root / w_rel), compute_file_hash(root / d_rel)
    av = {"web": compute_adapter_version(root / "adapters", "web"),
          "doc": compute_adapter_version(root / "adapters", "doc")}
    _write_card(root, "concepts", "c1", "id: c1\ntype: concept\naliases: []", "# c1\n")
    _write_manifest(root, {
        "c1": {"type": "concept", "origin": w_rel,
               "raw_hashes": {w_rel: hw, d_rel: hd}, "content_hash": "x",
               "adapter_version": av, "last_session": "", "updated": "2026-09-12"},
    })
    result = plan_compile(root, adapters_dir=str(root / "adapters"))
    assert set(result["skipped"]) >= {w_rel, d_rel}
    assert result["to_compile"] == []
```

（若本文件 derive 组用 `from compile import _derive_sources_fields` 直 import，则改用直呼形式——跟随 :1954-2005 既有风格。）

- [ ] **Step 2: 跑新测确认 RED**

Run: `.venv/Scripts/python.exe -m pytest tests/test_compile.py -k "derive_sources_fields or old_str_av_selfheals or cross_type_card_vouches" -q`
Expected: **6 FAIL**——derive 四测（旧代码 av 返回 str，dict 断言不等）+ selfheal 测（旧匹配 str==str → skipped，断言 to_compile 非空失败）+ vouch 测（旧匹配 dict!=str → 双 to_compile，断言空失败）。

- [ ] **Step 3: 实现 `_derive_sources_fields` 映射化（compile.py:694-719 整函数替换）**

```python
def _derive_sources_fields(root, sources, fallback_raw=None, card_type=None):
    """origin / raw_hashes / adapter_version 派生（commit/sync/recover/rederive 四入口统一）。
    前置：`sources` 须为 `_normalize_sources` 归一化后的 list[str]（本 helper 不再归一，调用方负责）。
    - card_type in ("topic", "entity") → 永远 manual（topic 与 entity 必纯派生——entity 是
      聚合层永不记 sources，SCHEMA/AGENTS 同款；topic 为枢纽页机械 regen 无 raw 锚定）；
    - sources 非空：origin=sources[0]、raw_hashes=_derive_raw_hashes(sources)、
      av=**存在的**各源 raw_type → adapter 指纹的映射（同 type 多源共一项；「存在才记」
      与 raw_hashes 同口径——不存在源的 type 不进映射，lint 侧对失联 raw 豁免比对）；
    - sources 空 + fallback_raw（commit/recover 传 journal raw）文件存在：origin=fallback_raw、
      raw_hashes={}、av={该 raw_type: 指纹}；
    - 否则：manual / {} / {}。
    recover 调后须将 av 覆盖为 {}（manifest 临时态，下次 commit 重建）。
    origin/av 统一消除「journal raw vs sources[0]」两派；raw_hashes 仍由 _derive_raw_hashes 管。"""
    if card_type in ("topic", "entity"):
        return ("manual", {}, {})
    if sources:
        primary = sources[0].replace("\\", "/")
        raw_hashes = _derive_raw_hashes(root, sources)
    elif fallback_raw and (Path(root) / fallback_raw).exists():
        primary = fallback_raw.replace("\\", "/")
        raw_hashes = {}
    else:
        return ("manual", {}, {})
    av = {}
    if sources:
        for rp in raw_hashes:
            parts = rp.split("/")
            if len(parts) > 1 and parts[0] == "raw" and parts[1]:
                av[parts[1]] = compute_adapter_version(PROTOCOL_DIR / "adapters", parts[1])
    else:
        parts = Path(primary).as_posix().replace("\\", "/").split("/")
        if len(parts) > 1 and parts[0] == "raw" and parts[1]:
            av[parts[1]] = compute_adapter_version(PROTOCOL_DIR / "adapters", parts[1])
    return (primary, raw_hashes, av)
```

- [ ] **Step 4: plan 匹配映射化（compile.py:1147-1153 循环内）**

旧：
```python
            for slug in raw_to_slugs.get(rel, []):
                entry = manifest[slug]
                if (entry.get("raw_hashes", {}).get(rel) == h
                        and entry.get("adapter_version", "") == av):
                    matched = True
                    break
```
新：
```python
            for slug in raw_to_slugs.get(rel, []):
                entry = manifest[slug]
                av_rec = entry.get("adapter_version")
                if (entry.get("raw_hashes", {}).get(rel) == h
                        and isinstance(av_rec, dict)
                        and av_rec.get(rtype) == av):
                    matched = True
                    break
```
（旧行为注释 :1137「两者皆未变才 skipped」保留；`isinstance` 门使旧 str 恒不匹配 → to_compile → commit 重写为映射 = 自愈通道。）

- [ ] **Step 5: recover 两字面量 + docstrings**

- `:2141` 与 `:2160`：`"adapter_version": "",` → `"adapter_version": {},`（各一处，FORWARD/DEGRADE 注册块）。
- docstring 同步四处：`_derive_raw_hashes` :684-685「recover：entry raw 主源、adapter_version 留空待下次 commit 重建」中 av 表述改「留空 `{}`」；`sync_manifest` :1009-1010「adapter_version 主源 raw_type」→「adapter_version=各存在源 type 映射」、末行「adapter_version=""」→「adapter_version={}」；`rederive_raw_hashes` :1990-1991 同款两行；`plan_compile` :1117 docstring 补「（av 为映射，按该 raw 的 type 取项比对；旧单值 str 恒不匹配 → 待重编自愈）」。
- `setup_seed.py:334` `av = compute_adapter_version(ADAPTERS_DIR, raw_type) if raw_type else ""` → `av = {raw_type: compute_adapter_version(ADAPTERS_DIR, raw_type)} if raw_type else {}`；**同函数 else 分支 `:336`** `origin, rh, av = "manual", {}, ""` → `origin, rh, av = "manual", {}, {}`（manual/topic 卡也须产 dict，否则 seed 输出混形 manifest——:339 落盘行本身不变）。

- [ ] **Step 6: 存量断言改造（test_compile.py，逐处替换）**

| 位置 | 旧 | 新 |
|---|---|---|
| :1954-1985 derive 组既有断言 | `av == "<str 期望>"` 形 | dict 形（单 web 源 `== {"web": <原期望>}`；多源按 type 集合构造） |
| :1988-2005 topic 三断言 | `av == ""` | `av == {}` |
| :202-240 plan 往返两测的 manifest fixture | `"adapter_version": av`（str） | `"adapter_version": {"web": av}` |
| :584 | `== av_expected` | `== {"web": av_expected}`（:583 `!= ""` 保持——dict 非空仍成立） |
| :2048 | `== av_web` | `== {"web": av_web}` |
| :2052 | `== ""` | `== {}` |
| :2112 | `== ""` | `== {}` |
| :2131 | `== ""` | `== {}` |
| :2348 | `== compute_adapter_version(PROTOCOL_DIR / "adapters", "web")` | `== {"web": compute_adapter_version(PROTOCOL_DIR / "adapters", "web")}` |

- [ ] **Step 7: fixture sweep（test_compile.py 全文件）**

全部 `"adapter_version": ""` 字面量（28 处）→ `"adapter_version": {}`。命令核数：`grep -c '"adapter_version": ""' tests/test_compile.py` 预期改后 0。

- [ ] **Step 8: 全量验证 + 提交**

Run: `.venv/Scripts/python.exe -m pytest tests/ -q`
Expected: 全部 PASS（315±2 passed + 5 skipped——新增 6 测）。

```bash
git add .claude/skills/llm-wiki/engine/compile.py tests/test_compile.py docs/guides/phase-iii-test/setup_seed.py
git commit -m "feat(engine): BL-60 写入端 av per-type 映射化——_derive_sources_fields 单点改（四入口全通）+ plan 匹配映射化（旧 str 自愈 + 跨 type vouch）+ recover 字面量与 docstrings 同步（+6 测）"
```

---

### Task 2: lint adapter_stale 重写（失联豁免 + 逐 type）+ adapter_version_legacy 新 rule

**执行者**：fresh implementer。

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/lint.py:485-508`（`_check_adapter_stale`）、`:672` 后（run_lint 接线）、`:8`/`:16`/`:35`（docstring/清单）
- Modify: `tests/test_lint.py:756-841`（BL-50 六测改造 + 新增 4 测）+ 全文件 fixture sweep

**Interfaces:**
- Consumes: Task 1 的映射语义（manifest av 恒 dict；str = 旧格式）。
- Produces: rule `adapter_stale`（存在 raw 逐 type 比对，失联豁免）；新 rule `adapter_version_legacy`（str → 专项 warning）。T3/T6/T7 依赖。

- [ ] **Step 1: 写失败测试（追加到 test_lint.py BL-50 区 :841 后；复用 `_write_av_card`/`_write_manifest`/`_write_card`/`_fm`/`_setup_lint_vault` helper）**

```python
def test_adapter_stale_multi_type_only_failed_type(tmp_path):
    """BL-60 核心：跨 type 多源卡，仅失配 type 被报（web 现值 + doc 陈旧 → 只报 doc）。
    旧代码（单值比对）下必挂——recorded 为 dict 时 str!=dict 恒真，web 也被报。"""
    import compile as C
    v = _setup_lint_vault(tmp_path / "vault")
    av_web = C.compute_adapter_version(C.PROTOCOL_DIR / "adapters", "web")
    # 建卡 + 2 web raw + 1 doc raw
    _write_card(v, "concepts", "c1", _fm("c1"), "# c1\n")
    (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "doc").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "web" / "a.md").write_text("a", encoding="utf-8")
    (v / "raw" / "web" / "b.md").write_text("b", encoding="utf-8")
    (v / "raw" / "doc" / "c.md").write_text("c", encoding="utf-8")
    _write_manifest(v, {
        "c1": {"type": "concept", "origin": "raw/web/a.md",
               "raw_hashes": {"raw/web/a.md": "h1", "raw/web/b.md": "h2", "raw/doc/c.md": "h3"},
               "content_hash": "x", "adapter_version": {"web": av_web, "doc": "0" * 64},
               "last_session": "", "updated": "2026-09-12"},
    })
    findings = [f for f in run_lint(str(v)) if f["rule"] == "adapter_stale" and f["slug"] == "c1"]
    assert len(findings) == 1
    assert "doc" in findings[0]["msg"]
    assert "web" not in findings[0]["msg"]


def test_adapter_stale_missing_primary_raw_exempt(tmp_path):
    """失联豁免：origin 指向不存在 raw（type 缺映射项）→ 不报 adapter_stale。"""
    import compile as C
    v = _setup_lint_vault(tmp_path / "vault")
    av_web = C.compute_adapter_version(C.PROTOCOL_DIR / "adapters", "web")
    _write_card(v, "concepts", "c1", _fm("c1"), "# c1\n")
    (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "web" / "y.md").write_text("y", encoding="utf-8")
    _write_manifest(v, {
        "c1": {"type": "concept", "origin": "raw/doc/gone.md",
               "raw_hashes": {"raw/web/y.md": "h"},
               "content_hash": "x", "adapter_version": {"web": av_web},
               "last_session": "", "updated": "2026-09-12"},
    })
    findings = [f for f in run_lint(str(v)) if f["rule"] == "adapter_stale"]
    assert not findings


def test_adapter_version_legacy_reports_str(tmp_path):
    """旧单值 str → adapter_version_legacy 专项，且不误报 adapter_stale。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_av_card(v, "src1", "0" * 64)
    findings = run_lint(str(v))
    assert any(f["rule"] == "adapter_version_legacy" and f["slug"] == "src1" for f in findings)
    assert not any(f["rule"] == "adapter_stale" and f["slug"] == "src1" for f in findings)


def test_adapter_stale_missing_key_reports(tmp_path):
    """映射缺该 type 键（recorded.get(t)=None）≠ 当前指纹 → 报。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_av_card(v, "src1", {})  # 空 dict：键缺失
    findings = [f for f in run_lint(str(v)) if f["rule"] == "adapter_stale" and f["slug"] == "src1"]
    assert len(findings) == 1


def test_adapter_stale_multi_type_all_fresh_zero(tmp_path):
    """跨 type 多源卡全 type 现值 → 0 finding（本批核心判别的全匹配面）。
    旧代码下 dict != str 恒真 → web/doc 双报 → assert not FAILS（RED 判别点）。"""
    import compile as C
    v = _setup_lint_vault(tmp_path / "vault")
    av_web = C.compute_adapter_version(C.PROTOCOL_DIR / "adapters", "web")
    av_doc = C.compute_adapter_version(C.PROTOCOL_DIR / "adapters", "doc")
    _write_card(v, "concepts", "c1", _fm("c1"), "# c1\n")
    (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "doc").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "web" / "a.md").write_text("a", encoding="utf-8")
    (v / "raw" / "doc" / "c.md").write_text("c", encoding="utf-8")
    _write_manifest(v, {
        "c1": {"type": "concept", "origin": "raw/web/a.md",
               "raw_hashes": {"raw/web/a.md": "h1", "raw/doc/c.md": "h3"},
               "content_hash": "x", "adapter_version": {"web": av_web, "doc": av_doc},
               "last_session": "", "updated": "2026-09-12"},
    })
    findings = [f for f in run_lint(str(v)) if f["rule"] == "adapter_stale"]
    assert not findings
```

- [ ] **Step 2: 跑新测确认 RED**

Run: `.venv/Scripts/python.exe -m pytest tests/test_lint.py -k "multi_type_only_failed_type or missing_primary_raw_exempt or version_legacy_reports_str or missing_key_reports or all_fresh_zero" -q`
Expected: **4 FAIL + 1 PASS**——multi_type / exempt / legacy / all_fresh 四测 RED（旧代码无 legacy rule、dict≠str 恒报含 web、无失联豁免）；`missing_key_reports` 旧代码下同样报（`str != {}` 恒真）→ 该测为**回归护栏、无 RED 判别点**（新语义 `recorded.get(t)=None ≠ 指纹` 同向报）。

- [ ] **Step 3: 重写 `_check_adapter_stale` + 新增 `_check_adapter_version_legacy`（lint.py:485-508 整块替换）**

```python
def _check_adapter_stale(manifest, vault_root, findings):
    """adapter_stale：卡锚定的**存在** raw 的 type 对应 adapter 当前指纹 ≠ manifest
    adapter_version 映射该项 → warning（adapter 文档改动后存量卡待重编；与 --plan
    双比对同判据）。多源卡逐 type 比对，任一失配即报。**失联豁免**：raw 文件不存在
    则跳过该 raw（对齐 raw_hashes_stale「失联走 raw_lost 不重复报」——防「主源已删
    × origin 无存在性检查」的永久误报镜像）。旧单值 str 格式走
    adapter_version_legacy，本 rule 不报（分流防双报）。manual 卡（无锚定 raw）/
    archived 跳过；adapter 文件缺失（cur ""==映射值 ""）不报；映射缺键一律报。"""
    root = Path(vault_root)
    for slug, entry in manifest.items():
        if not isinstance(entry, dict) or entry.get("archived"):
            continue
        recorded = entry.get("adapter_version", {})
        if isinstance(recorded, str):
            continue  # 旧格式走 adapter_version_legacy
        raw_paths = set(entry.get("raw_hashes", {}).keys())
        origin = entry.get("origin")
        if origin and origin != "manual":
            raw_paths.add(origin)
        if not raw_paths:
            continue  # manual 卡不涉及
        stale_types = set()
        for rp in raw_paths:
            parts = rp.split("/")
            if len(parts) < 2:
                continue
            if not (root / rp).exists():
                continue  # 失联走 raw_lost，不重复报
            t = parts[1]
            if recorded.get(t) != compute_adapter_version(PROTOCOL_DIR / "adapters", t):
                stale_types.add(t)
        if stale_types:
            findings.append({"rule": "adapter_stale", "slug": slug,
                             "severity": "warning",
                             "msg": f"adapter 已改（{', '.join(sorted(stale_types))}），卡待重编（跑 compile --plan）"})


def _check_adapter_version_legacy(manifest, findings):
    """adapter_version_legacy：manifest 条目 adapter_version 为 str（旧单值格式，含 ""）
    → warning，提示一次性迁移。新格式恒映射（manual/topic/entity 为 {}），str 检测
    无歧义；`--rederive-raw-hashes` 迁移后永久 0。archived 跳过。"""
    for slug, entry in manifest.items():
        if not isinstance(entry, dict) or entry.get("archived"):
            continue
        if isinstance(entry.get("adapter_version", {}), str):
            findings.append({"rule": "adapter_version_legacy", "slug": slug,
                             "severity": "warning",
                             "msg": "manifest adapter_version 为旧单值格式，"
                                    "跑 compile --rederive-raw-hashes 一次性迁移"})
```

- [ ] **Step 4: run_lint 接线 + docstring/清单**

- `:672` `_check_adapter_stale(manifest, root, findings)` 行后加：`_check_adapter_version_legacy(manifest, findings)   # BL-60：旧格式迁移提示`——**注意**：此行注释含 BL-#，engine 脚本注释按既有授权例外（compile.py/lint.py 现存大量 BL-# 注释，Skill 自闭环铁律只限说明文档 md）。
- docstring `:8`「28 类结构 Finding」→「29 类」；`:16`「检查清单（28 rule…」→「29 rule」；清单现列 27 行缺 `raw_index_filename`（第 28 rule 有实现 :862 有接线 :682 无清单行——**BL-57 滚存欠账，本批补齐**）：在 `raw_prefix_collision` 行后补一行 `raw_index_filename（目录式 raw 文件名仍为 index.md——标题化残留，三级取值链全空除外；warning）`；`:35` adapter_stale 行改「adapter_stale（卡锚定**存在** raw 的 type 指纹 ≠ manifest av 映射该项；失联豁免；warning；多源逐 type）」+ 其后插一行 `adapter_version_legacy（manifest av 为旧单值 str → 迁移提示；warning）`。

- [ ] **Step 5: BL-50 既有六测改造（:756-841）**

| 测试 | 改法 |
|---|---|
| `test_adapter_stale_reports_when_adapter_changed` :776 | `"0" * 64` → `{"web": "0" * 64}` |
| `test_adapter_stale_clean_when_fresh` :789 | `fresh` → `{"web": fresh}` |
| `test_adapter_stale_manual_card_skipped` :800 | fixture `"adapter_version": ""` → `{}`（sweep 覆盖） |
| `test_adapter_stale_archived_skipped` :810 | `"0" * 64` → `{"web": "0" * 64}` |
| `test_adapter_stale_no_adapter_file_empty_av` :821 | `""` → `{"nosuchtype": ""}`（键存在值为 ""==cur "" → 不报，断言不变） |
| `test_adapter_stale_e2e_adapter_byte_change` :832 | `fresh` → `{"web": fresh}` |

- [ ] **Step 6: fixture sweep（test_lint.py 全文件）**

全部 `"adapter_version": ""`（17 处）→ `"adapter_version": {}`；`grep -c '"adapter_version": ""' tests/test_lint.py` 改后 0。

- [ ] **Step 7: 全量验证 + 提交**

Run: `.venv/Scripts/python.exe -m pytest tests/ -q` → 全 PASS（+5 测）。

```bash
git add .claude/skills/llm-wiki/engine/lint.py tests/test_lint.py
git commit -m "feat(lint): BL-60 adapter_stale 映射化逐 type 比对 + 失联豁免 + 新 rule adapter_version_legacy（28→29；+5 测，BL-50 六测随映射语义改造；清单补 raw_index_filename 滚存欠账行）"
```

---

### Task 3: raw_lost 扩查 origin

**执行者**：fresh implementer。

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/lint.py:430-453`（`_check_raw_lost`）、`:33`（docstring 清单行）
- Modify: `tests/test_lint.py`（+3 测）

**Interfaces:**
- Consumes: manifest `origin` 字段语义（≠manual = 声明依赖）。
- Produces: raw_lost 检查集 = `raw_hashes` 键 ∪ `origin`（≠manual）。

- [ ] **Step 1: 写失败测试（追加到 test_lint.py 既有 raw_lost 测试组之后——该组在 :372-417 一带；T2 落地后行号有漂移，以 grep `def test_raw_lost` 定位组尾）**

```python
def test_raw_lost_origin_dangling_after_rederive(tmp_path):
    """rederive 后失联源已从 raw_hashes 除名、origin 悬空 → raw_lost 仍报（扩查 origin）。
    旧代码 raw_hashes={} 直接 continue → 静默（RED 判别点）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "c1", _fm("c1"), "# c1\n")
    _write_manifest(v, {
        "c1": {"type": "concept", "origin": "raw/doc/gone.md", "raw_hashes": {},
               "content_hash": "x", "adapter_version": {},
               "last_session": "", "updated": "2026-09-12"},
    })
    findings = [f for f in run_lint(str(v)) if f["rule"] == "raw_lost" and f["slug"] == "c1"]
    assert len(findings) == 1


def test_raw_lost_origin_same_file_no_double(tmp_path):
    """origin == raw_hashes 唯一键（同文件）→ 单条 finding 不双报。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "c1", _fm("c1"), "# c1\n")
    (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "web" / "a.md").write_text("a", encoding="utf-8")
    _write_manifest(v, {
        "c1": {"type": "concept", "origin": "raw/web/a.md",
               "raw_hashes": {"raw/web/a.md": "h"},
               "content_hash": "x", "adapter_version": {},
               "last_session": "", "updated": "2026-09-12"},
    })
    findings = [f for f in run_lint(str(v)) if f["rule"] == "raw_lost"]
    assert findings == []


def test_raw_lost_fallback_branch_card_origin_missing(tmp_path):
    """fallback 分支卡（origin 有值、raw_hashes={}）origin 失联 → 报（旧静默，检测面增强）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "c1", _fm("c1"), "# c1\n")
    _write_manifest(v, {
        "c1": {"type": "concept", "origin": "raw/web/gone.md", "raw_hashes": {},
               "content_hash": "x", "adapter_version": {},
               "last_session": "", "updated": "2026-09-12"},
    })
    findings = [f for f in run_lint(str(v)) if f["rule"] == "raw_lost" and f["slug"] == "c1"]
    assert len(findings) == 1
    assert "全源失联" in findings[0]["msg"]
```

- [ ] **Step 2: 确认 RED**

Run: `.venv/Scripts/python.exe -m pytest tests/test_lint.py -k "raw_lost_origin or fallback_branch_card" -q`
Expected: 2 FAIL + 1 PASS——dangling / fallback 两测 RED（旧代码 raw_hashes={} 直接 continue 静默）；no_double 测旧码即过（回归保护）。**注意 `-k` 子串**：fallback 测名是 `test_raw_lost_fallback_...` 不含 `raw_lost_origin`，两模式都要给。

- [ ] **Step 3: 实现（:430-453 整函数替换）**

```python
def _check_raw_lost(manifest, vault_root, findings):
    """raw_lost：卡 raw_hashes 键 ∪ origin（≠manual）指向的 raw 文件不存在 → finding（F3）。
    检查集为并集（origin 与 raw_hashes 同文件天然去重不双报）；「全源失联」判定基数 = 并集。
    origin 扩查消「rederive 后失联源除名、origin 悬空」的静默缺口。manual 卡
    （并集空）不涉及。severity=warning。扫描 manifest 条目（不扫 wiki 卡）。"""
    root = Path(vault_root)
    for slug, entry in manifest.items():
        if not isinstance(entry, dict):
            continue
        if entry.get("archived"):
            continue  # 已归档卡不报 raw_lost
        check_set = set(entry.get("raw_hashes", {}).keys())
        origin = entry.get("origin")
        if origin and origin != "manual":
            check_set.add(origin)
        if not check_set:
            continue  # manual 卡不涉及
        lost = [rp for rp in check_set if not (root / rp).exists()]
        if not lost:
            continue
        if len(lost) == len(check_set):
            findings.append({"rule": "raw_lost", "slug": slug,
                             "severity": "warning",
                             "msg": f"raw 全源失联（{', '.join(sorted(lost))}）→ 可归档候选（--archive）"})
        else:
            findings.append({"rule": "raw_lost", "slug": slug,
                             "severity": "warning",
                             "msg": f"raw 部分失联（{', '.join(sorted(lost))}）→ 仅警告，不归档"})
```

- [ ] **Step 4: docstring 清单行 + 既有 raw_lost 测试影响排查**

- `:33`：「raw_lost（卡 raw_hashes 指向的 raw 文件不存在；…」→「raw_lost（卡 raw_hashes 键 ∪ origin 指向的 raw 文件不存在；…」。
- 跑全量 `.venv/Scripts/python.exe -m pytest tests/test_lint.py -q`——若有既有测试因 fixture 的 origin 指向不存在 raw 而新增 raw_lost finding 失败：**修复方向**（保持原测试意图）：给该 fixture 建 raw 文件，或 origin 改 `"manual"`；逐个按测试意图选择，不删断言。

- [ ] **Step 5: 全量验证 + 提交**

Run: `.venv/Scripts/python.exe -m pytest tests/ -q` → 全 PASS（+3 测）。

```bash
git add .claude/skills/llm-wiki/engine/lint.py tests/test_lint.py
git commit -m "feat(lint): BL-60 raw_lost 扩查 origin——检查集并集化，消 rederive 后主源悬空静默缺口（+3 测）"
```

---

### Task 4: 协议批（SCHEMA 7 处 + AGENTS 2 处，触 pv）

**执行者**：fresh implementer。**落盘文本 = 本 task 给定文本，不得含 BL-#/spec 引用。**

**Files:**
- Modify: `.claude/skills/llm-wiki/protocol/SCHEMA.md:83`/`:114`/`:551`/`:566`/`:585`/`:602`/`:604`
- Modify: `.claude/skills/llm-wiki/protocol/AGENTS.md:35`/`:50`

**Interfaces:** 无代码接口；本 task 后 pv 指纹变（T6/T7 force migrate 消化）。

- [ ] **Step 1: SCHEMA 六处替换**

1. `:83` 句尾「`adapter_version` 按 raw type 算（`compile.py` commit_session，L3 口径）。」→「`adapter_version` 按卡锚定的各 raw type 算（映射，§8.1）。」
2. `:551` 示例行 `"adapter_version": "<sha256-of-adapter-md>",` → `"adapter_version": {"<type>": "<sha256-of-adapter-md>"},`
3. `:566` 字段表行 → 「| `adapter_version` | 卡锚定各 raw type → `adapters/<type>.md` 内容 sha256 的**映射**（多源跨 type 各记一项、同 type 多源共一项；**manual 卡为 `{}`**）；复现性追溯——任一 type 项落后于当前该 type adapter 指纹 → lint `adapter_stale`（§8.5）；旧单值 str 格式 → lint `adapter_version_legacy` 提示迁移 |」
4. `:585` →「`compile.py --plan` 比对当前 raw 的 `sha256 + adapter_version`（映射，按该 raw 的 type 取项比对）与 manifest；**两者皆未变才跳过**（adapter 逻辑升级 → 重编译）。」
5. `:602` →「- lint raw 失联检查（`raw_lost`）：卡 `raw_hashes` 键 ∪ `origin`（≠manual）指向的 raw 文件不存在 → warning（检查集并集去重不双报；全源失联 = 可归档候选、部分失联 = 仅警告）。」
6. `:604` →「- lint adapter 陈旧检查（`adapter_stale`）：卡锚定的**存在** raw 的 type 对应 `adapters/<type>.md` 当前指纹 ≠ manifest `adapter_version` 映射该项 → warning（adapter 文档改动后存量卡待重编；与 `--plan` 双比对同判据，多源卡逐 type 比对任一失配即报；**失联 raw 豁免**——文件不存在不参与比对，存在性信号归 `raw_lost`；manual 卡不涉及、archived 跳过）。」+ 其后新增一行：「- lint adapter 版本旧格式检查（`adapter_version_legacy`）：manifest 条目 `adapter_version` 为 str（旧单值格式，含 `""`）→ warning，提示跑 `compile.py --rederive-raw-hashes` 一次性迁移（新格式恒映射、manual 为 `{}`；迁移后永久 0）。archived 跳过。」
7. `:114`（标题化 sanitize 句，**BL-57 N1 的 SCHEMA 半句**）：「空格→`_`、Windows 非法字符→`_`、全角冒号保留、>80 截断；三级全空保留」→「空格→`_`、Windows 非法字符→`_`、全角冒号保留、>80 截断、保留设备名追加 `_`；三级全空保留」

- [ ] **Step 2: AGENTS 两处**

1. `:35` 括注「与 `adapter_stale`（manifest `adapter_version` ≠ 当前 `adapters/<type>.md` 指纹；adapter 文档改动后存量卡待重编，与本节 `--plan` 双比对同判据）」→「与 `adapter_stale`（manifest `adapter_version` 映射任一 type 项 ≠ 当前该 type `adapters/<type>.md` 指纹；adapter 文档改动后存量卡待重编，与本节 `--plan` 双比对同判据；旧单值 str 格式另由 `adapter_version_legacy` 提示迁移）」。
2. `:50`「…汇总行报 `staging 并入 N`（result key `merged_staging`），agent 无需手工处置；`--commit` 取 last-wins。」后插入：「**五出口**（汇总行对应）：正常追加 / `staging 并入 N`（`merged_staging`）/ `幂等跳过 N`（`skipped_idempotent`——staging 或 wiki 基底正文已含该链即跳过：`[[slug]]`、`[[slug|alias]]`、转义管道 `[[slug\|alias]]`、锚点 `[[slug#h]]` 均算已含；围栏代码块内字面量不算——剥围栏后判定）/ `冲突 N`（`skipped_conflict`——乐观锁基底失配，或 manifest 无条目须先 `--sync`）/ `缺卡 N`（`missing`——wiki 卡缺失不复活）。」

- [ ] **Step 3: 验证 + 提交**

Run: `.venv/Scripts/python.exe -m pytest tests/ -q` → 全 PASS（协议 md 不触测试面，protocol_stale 相关测试动态算指纹）。

```bash
git add .claude/skills/llm-wiki/protocol/SCHEMA.md .claude/skills/llm-wiki/protocol/AGENTS.md
git commit -m "docs(protocol): BL-60 av 映射化协议同步——SCHEMA 七处（含 :114 sanitize 补保留设备名半句）+ AGENTS 两处（adapter_stale 映射判据 / raw_lost 并集 / legacy rule / append-related 五出口枚举）"
```

---

### Task 5: refs 与 docs 批（pv 外：refs/ingest + refs/lint + upgrade.md + CHANGELOG + project-overview.md）

**执行者**：fresh implementer。**落盘文本不得含 BL-#/L#/spec 引用（upgrade.md/CHANGELOG/project-overview 属项目 docs，可含功能描述但同样不写 BL-#——与现存文风一致）。**

**Files:**
- Modify: `.claude/skills/llm-wiki/refs/ingest.md:16`/`:26`/`:27`、`.claude/skills/llm-wiki/refs/lint.md:3`/`:5`、`docs/guides/upgrade.md`、`CHANGELOG.md`、`docs/project-overview.md`

- [ ] **Step 1: refs/ingest.md 三处**

1. `:16`「空格→`_`、Windows 非法字符→`_`、全角冒号保留；三级全空才保留」→「空格→`_`、Windows 非法字符→`_`、全角冒号保留、>80 截断、保留设备名追加 `_`；三级全空才保留」。
2. `:26`「算 sha256+adapter_version，输出待编译清单」→「算 sha256+adapter_version（映射，按各 raw 的 type 取项比对），输出待编译清单」。
3. `:27`「…汇总行报 `staging 并入 N` / result key `merged_staging`），无需手工处置；」后插入（紧凑版）：「出口五类：正常追加 / `staging 并入 N`（`merged_staging`）/ `幂等跳过 N`（已含该链——转义管道与锚点形态也算、围栏内字面量不算）/ `冲突 N`（乐观锁失配或须先 `--sync`）/ `缺卡 N`；」

- [ ] **Step 2: refs/lint.md 两处**

`:3`「28 rule 结构层报告」→「29 rule 结构层报告」；`:5` 现枚举**无 `adapter_stale` 字样**（属新增非改写）——在「`raw_lost`、」之后新增「`adapter_stale`（av 映射逐 type）、`adapter_version_legacy`（av 旧单值格式 → 跑 `--rederive-raw-hashes` 迁移）、」。

- [ ] **Step 3: upgrade.md（§3 末追加小节 + §1 修一处既有错）**

1. `:9-10`「**协议指纹**：`.claude/skills/llm-wiki/protocol/` 下 AGENTS.md / SCHEMA.md / adapters/*.md 的内容哈希（engine 的 `compute_protocol_version`）。」→「**协议指纹**：`.claude/skills/llm-wiki/protocol/` 下 AGENTS.md 与 SCHEMA.md 两文件的内容哈希（engine 的 `compute_protocol_version`；adapters 不进指纹）。」
2. §3 表格与引注之后、§4 标题之前插入（下述四反引号块内全部内容，含内层 bash 围栏，原样落盘）：

````markdown
### manifest adapter_version 映射化

某版本起 manifest `adapter_version` 从单值字符串改为按 raw type 的映射
（`{"web": "<sha>"}`，多源卡各 type 一项）。skill 升级（`git pull`）后对每个 vault 跑：

```bash
python .claude/skills/llm-wiki/engine/compile.py --rederive-raw-hashes <vault>
```

并配合上表第 3 行的 `--migrate-protocol-version <vault> --force`（pull 同时带来协议
字节变更）。不迁移的后果：lint 报 `adapter_version_legacy` + 全卡 `protocol_stale` +
`--plan` 全量 to_compile——不损坏数据，重编或迁移后自愈。
````

- [ ] **Step 4: CHANGELOG.md（[Unreleased] 内）**

`### 变更` 段追加一行：「- manifest `adapter_version` 单值 → per-type 映射（跨 raw type 多源卡的结构性 lint 误报根治）；lint 新增 `adapter_version_legacy` 旧格式迁移提示（28→29 rule）；`raw_lost` 扩查 `origin`（rederive 后主源悬空不再静默）。已用 vault 跑 `compile.py --rederive-raw-hashes` 迁移，见 `docs/guides/upgrade.md`。」

- [ ] **Step 5: project-overview.md 同步（三组）**

1. **av 语义 ~6 处**：`:322` 字段表行改「`adapter_version` | 卡锚定各 raw type → `adapters/<raw-type>.md` 内容 sha256 的映射（manual 卡为 `{}`）」；`:761`/`:780` 叙述句按映射语义改写（「仅 origin=raw 时记」表述删除，改「映射各锚定 type」）；`:905-939` 伪代码块中 `av = compute_adapter_version(adapters, rtype)` 保持、匹配行 `entry["adapter_version"] == av` 改 `entry["adapter_version"].get(rtype) == av`（并在附近一句话注明映射语义）；`:931` 前后贴码同步；`:1276` rule 表 adapter_stale 行改「卡锚定存在 raw 的 type 指纹 ≠ manifest `adapter_version` 映射该项（失联豁免）」。
2. **rule 计数 23→29 机械替换**：lint 计数语境共 **11 行 12 处**——`:13`（行内另有陈旧「281 项引擎测试全绿」→ 以 T8 终态 pytest 实数同步，同句顺手防新错旧并存）/`:25`/`:201`/`:1215`/`:1259`/`:1261`（**一行两处**）/`:1301`/`:1431`/`:1663`/`:1681`/`:1744`——「23 条/23 rule」→「29 条/29 rule」。执行以 `grep -n "23" docs/project-overview.md` 实际命中复核（非 lint 语境的 23 如 `:9` GitHub URL 勿动）。
3. **raw_lost 判据行（3 处数据行）**：`:892`、`:1081`、`:1273` 的触发条件/描述「卡 `raw_hashes` 指向的 raw 文件不存在」→「卡 `raw_hashes` 键 ∪ `origin` 指向的 raw 文件不存在」（`:889`/`:1079` 是表头行勿动；`:625`/`:758`/`:895`/`:897`/`:1543` 等仅提名无判据细节，不改）。

- [ ] **Step 6: 验证 + 提交**

Run: `grep -rn "adapter_version" docs/project-overview.md | grep -v "映射"` → 人工核余量（应只剩映射语义句）；`.venv/Scripts/python.exe -m pytest tests/ -q` → 全 PASS。

```bash
git add .claude/skills/llm-wiki/refs/ingest.md .claude/skills/llm-wiki/refs/lint.md docs/guides/upgrade.md CHANGELOG.md docs/project-overview.md
git commit -m "docs: BL-60 文档面同步——refs 两件 + upgrade.md 迁移配方（顺手修 §1 指纹描述既有错）+ CHANGELOG + project-overview（av 映射语义 + 23→29 计数 + raw_lost 判据）"
```

---

### Task 6: vault-test 迁移（先行验证全链路）

**执行者**：controller 亲跑。

**Files:** 无产品 repo 改动；`vault-test/.compile-manifest.json` 数据迁移 + vault-test git commit。

- [ ] **Step 1: 全量 pytest 闸门**：`.venv/Scripts/python.exe -m pytest tests/ -q` → 全 PASS 才继续。
- [ ] **Step 2: 迁移前基线记录**：`python .claude/skills/llm-wiki/engine/lint.py vault-test` → 记录 findings 总数与 rule 分布（预期含全卡 `protocol_stale` + 全卡 `adapter_version_legacy`——两者正是要清零的）。
- [ ] **Step 3: rederive**：`python .claude/skills/llm-wiki/engine/compile.py --rederive-raw-hashes vault-test` → 预期「重算：27 条目」（manifest 实测 27 条全 str→dict；以脚本输出为准）。
- [ ] **Step 4: pv force migrate**：`python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version vault-test --force` → 预期 migrated 27。
- [ ] **Step 5: 终态验收**：`python .claude/skills/llm-wiki/engine/lint.py vault-test` → **`adapter_version_legacy`=0、`adapter_stale`=0、`protocol_stale`=0**；其余 finding 与迁移前同 rule 同数（既有测试数据漂移维持，如实记录）；若出现新增 `raw_lost`（origin 扩查揪出真悬空）→ 逐条核磁盘实况处置（raw 真删 → 修该卡 sources 或归档；处置记录进 Task 8 收口）。
- [ ] **Step 6: plan smoke**：`python .claude/skills/llm-wiki/engine/compile.py --plan vault-test` → `to_compile` 0 / `alias_conflicts` 0。
- [ ] **Step 7: vault-test 提交**：`git -C vault-test add -A && git -C vault-test commit -m "chore(vault-test): BL-60 迁移——av per-type 映射 rederive + pv force migrate（lint 三 rule 清零）"`。

---

### Task 7: 主 vault 迁移 + 回锚 agent-skills（真实场景验收）

**执行者**：controller 亲跑。

**Files:** `vault/.compile-manifest.json` 迁移；`vault/wiki/concepts/agent-skills.md`（经 staging 改 frontmatter）；vault git commit。

- [ ] **Step 1: 迁移**：`--rederive-raw-hashes vault` → 预期重算 **249** 条目（manifest 实测 249 条全 str→dict；以脚本输出为准）→ `--migrate-protocol-version vault --force` → 预期 migrated 249 → `lint.py vault` → 三 rule 清零。**基线口径**：当前主 vault lint 实测 **0 finding**（2026-09-12）；迁移后应保持 0（如执行日出现既有 finding，维持原数不新增即可，如实记录）。
- [ ] **Step 2: plan 基线**：`compile.py --plan vault` → `to_compile` 0。
- [ ] **Step 3: 回锚 agent-skills**：
  1. `mkdir -p vault/.staging`（防 fresh clone 缺目录）→ Read `vault/wiki/concepts/agent-skills.md` → 全文 cp 到 `vault/.staging/agent-skills.md`，两处改动：① frontmatter `sources` 列表末尾（`...渐进式披露的能力扩展/17：Skills_-_渐进式披露的能力扩展.md` 之后、闭合 `]` 之前）追加 `, raw/doc/archify-research-report.md`；② `updated:` 改执行当日日期。
  2. `python .claude/skills/llm-wiki/engine/compile.py --journal-append 20260912-bl60-reanchor agent-skills updated vault --model glm-5.3 --tokens 2000`
  3. `python .claude/skills/llm-wiki/engine/compile.py --commit 20260912-bl60-reanchor vault` → 预期 1/0/0。
- [ ] **Step 4: 回锚验收**：manifest 里 `agent-skills` 的 `adapter_version` == `{"web": <现值>, "doc": <现值>}`（两 key）；`lint.py vault` → 0 finding；`--plan vault` → 0。
- [ ] **Step 5: vault 提交**：`git -C vault add -A && git -C vault commit -m "fix(vault): BL-60 迁移 + agent-skills 回锚 doc raw——av 映射 {web,doc}，多源演化机器契约恢复（过渡约定作废）"`。

---

### Task 8: 检测力真机验证 + 收口

**执行者**：controller 亲跑。

- [ ] **Step 1: 检测力验证（主 vault，BL-50 同款真机法）**：
  1. **预演算基线**（只读，验收对照）：`python -c "import json;m=json.load(open('vault/.compile-manifest.json',encoding='utf-8'));print(sum(1 for e in m.values() if isinstance(e,dict) and any(p.startswith('raw/doc/') for p in list(e.get('raw_hashes',{}))+[e.get('origin') or ''])))"` → 预期 **2**（archify-research-report + 回锚后的 agent-skills）。
  2. 备份：`cp .claude/skills/llm-wiki/protocol/adapters/doc.md /tmp/doc.md.bak`（或 `$TEMP`）。
  3. 改字节：向 doc.md 末尾 append `\n<!-- av 检测力验证 -->\n`。
  4. `python .claude/skills/llm-wiki/engine/lint.py vault` → 预期：doc 型锚定卡报 `adapter_stale`，**必须含 `agent-skills`**（回锚生效 + 过渡期盲区信号恢复的直接证明）；条数 == Step 1.1 预演算值。
  5. 还原：`mv /tmp/doc.md.bak .claude/skills/llm-wiki/protocol/adapters/doc.md` → 再跑 lint → 恢复 0 finding。adapters 不进 pv，无需再 migrate。
- [ ] **Step 2: 终态全量 pytest**：`.venv/Scripts/python.exe -m pytest tests/ -q` → 记录实际数（预期 309+14±2 passed + 5 skipped）。
- [ ] **Step 3: CLAUDE.md 事实行**：「`lint.py`（**28 rule**）」→ 29；pytest 基线行改实际数。
- [ ] **Step 4: 登记册收口**：BL-60 行 → ✅ + 日期 + 实施摘要（commit 链 + 两 vault 迁移数字 + 回锚 + 检测力验证条数）；BL-57 滚存项（lint.py 清单行）与 BL-51 B-M3、BL-57 N1 在维护日志 BL-60 收口条目内注明随批收口；维护日志追加条目。
- [ ] **Step 5: spec 状态行**：「待实施」→「已实施（<执行日>，实施 plan `<本文件名>`）」。
- [ ] **Step 6: 收口提交**：

```bash
git add CLAUDE.md docs/backlog/future-work-and-tech-debt.md docs/superpowers/specs/2026-09-12-bl60-adapter-version-per-type-design.md
git commit -m "docs: BL-60 收口——登记册 ✅ + CLAUDE.md 事实行（29 rule/pytest 基线）+ spec 状态翻转；顺带收口 BL-57 N1/清单行滚存 + BL-51 B-M3"
```

---

## Self-Review（已执行）

- **Spec 覆盖**：§3.1/§3.2→T1；§3.3 lint→T2、raw_lost→T3、plan→T1；§3.4/§6 迁移→T6/T7、回锚→T7、检测力→T8；§4 触面 pv 内→T4、pv 外→T5（CHANGELOG/overview/upgrade 全落）；§5 测试→T1-T3 各 Step；§6 前置步已在本 plan 落盘前完成（登记册 `cb23fc0`）。~~无缺口~~（v1.0 此句经对抗审查证伪两处——SCHEMA:114 与 lint.py raw_index_filename 清单行被丢，v1.1 已补）。
- **占位符**：无 TBD/「适当处理」；所有代码与落盘文本全文给出。
- **类型一致**：`_derive_sources_fields` 三返回值在 T1 定义、T2 测试消费一致；`adapter_version_legacy` rule 名四处（lint 实现/接线/docstring/refs/SCHEMA）拼写一致。
- **顺序依赖**：T1 内 helper+plan 同批落（避免 commit→plan 往返测试的红窗口）；T4 触 pv 后 T6/T7 才动 vault。

## 修订记录

- v1.0（2026-09-12）：初稿。
- v1.1（2026-09-12）：双 subagent 对抗审查（代码判别性 A / 编排一致性 B）21 条 findings 经主会话逐条独立复核**全实证、零误报、全吸收**（1 条 no-op）——**Critical/Important**：T4 补 SCHEMA:114（BL-57 N1 的 SCHEMA 半句，spec 有而 plan 无 + T8 收口声称不实）；T2 补 lint.py 清单 `raw_index_filename` 滚存欠账行（同因）；T1 补 setup_seed.py **:336** else 分支（spec/plan v1.0 都只盯 :334/:339，manual 卡仍产 str）；T1/T2 补 4 测（plan 旧 str 自愈门、跨 type vouch——两测均 RED 判别；lint 全匹配零报；missing_key_reports 定性为回归护栏非 RED）。**Minor**：T2 Step 2「4 FAIL」→「3 FAIL+1 PASS」；T3 Step 2 `-k` 漏配 fallback 测名 + 测试落区锚修正；refs/lint.md:5 现无 adapter_stale 字样（改「新增」非「改写」）；overview 23 计数补 :13/:1215、:1261 一行两处、:13 行内 281 顺手同步；overview raw_lost 判据行实为 :892/:1081/:1273 三数据行；T7 预期 248→249（实测）+ 基线口径改「当前 0 finding」+ `mkdir -p .staging`；T8 检测力验证加预演算基线命令（预期 2）；upgrade.md 插入块改四反引号围栏防嵌套断裂；vault-test 计数落精确 27。
