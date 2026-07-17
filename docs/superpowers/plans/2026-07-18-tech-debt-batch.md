# 技术债批次（BL-1/2/11/13）实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 修复登记册 [`docs/backlog/future-work-and-tech-debt.md`](../../backlog/future-work-and-tech-debt.md) 的 4 条精选技术债——BL-1（`manifest_hash_stale` lint rule）、BL-2（AGENTS hash 口径钉到协议级）、BL-11（recover `raw_hashes` 推导）、BL-13（rename ③ 跳过将删旧卡）。

**Architecture:** 全部是 `vault/.scripts/` 内的确定性改动：`compile.py`（BL-11/13）+ `lint.py`（BL-1）+ `AGENTS.md`（BL-2，协议文本）。无新外部依赖、无 step-0 未知。BL-1/BL-2 同根因（CRLF hash 漂移兜底，LEARNINGS L11/L13），BL-11/13 是已知小瑕疵清理。

**Tech Stack:** Python stdlib（hashlib/json/pathlib/re/os）+ Markdown 协议文档（AGENTS.md/SCHEMA.md）。pytest（dev 依赖）。零 runtime 依赖。

---

## 设计决策（brainstorming 敲定 · 替代独立 spec）

> 用户 2026-07-18 批准。不另写独立 design spec（对齐 Phase III「minor 批量用 backlog/prompt、不写 spec」范式），设计决策固化在本节 + 完成后登记册状态改 ✅。

1. **BL-1 `manifest_hash_stale`**
   - 触发：卡在 `wiki/`（`cards` 含之）+ manifest 有 dict 条目 + `entry["content_hash"]` 存在 + `≠ sha256(卡.read_bytes())`。
   - 范围：**只活跃卡**（archived 卡在 `archive/`，`_iter_wiki_cards` 不扫，自然豁免，与 `_check_manifest_dangling` 一致）；**不区分 manual**（manual 卡 `content_hash` 也须与磁盘一致）。
   - **severity = warning**（对齐 `manifest_missing_entry` / `manifest_dangling_entry` 惯例；CRLF 良性漂移在 Windows 上可能频繁，warning 不噪音、不阻断）。
   - hash 口径：复用 `compile.compute_raw_hash`（即 `read_bytes`，L11/L13 编码规范——BL-1 存在的意义）。
   - 落点：`lint.py` 新增 `_check_manifest_hash_stale(cards, manifest, vault_root, findings)`，挂 `run_lint` 全库级段（`_check_manifest_dangling` 后）；SCHEMA §7 lint 清单 + lint.py 顶部 docstring 同步加一条、计数 15→16。

2. **BL-2 AGENTS hash 口径**
   - 协议层措辞（**非 Python 代码**，去 Claude 化）：`content_hash` 须基于卡**落盘字节**（磁盘实际字节，Windows CRLF / Unix LF 皆然），禁用内存字符串 `.encode()` 再 hash。
   - 落点：§3（写前乐观锁 baseline，离 hash 计算最近）末尾加一条口径声明 + 实现提示（`pathlib.Path.read_bytes()` / `compute_raw_hash`）；§1③ journal 字段说明加一句交叉引用指向 §3。
   - **模型 = sonnet**（L9：AGENTS 是 verbatim 敏感契约文档，haiku 字符级失误风险——斜杠/连字符/dash 易混）。

3. **BL-11 recover `raw_hashes` 推导**
   - 抽共享 helper `compile._derive_raw_hashes(root, raw) -> dict`：raw 存在 → `{规范路径: compute_raw_hash}`；否则 `{}`。`commit_session`（`compile.py:1010-1013`）与 recover 两处 created 注册块（`compile.py:1374`/`1392`）共用，保证 `raw_hashes` 口径一致。
   - **surgical 边界**：只动 `raw_hashes`。`origin`（commit 规范化 / recover 保 `entry.get("raw")`——现状语义各自保留）与 `adapter_version`（commit 算 / recover `""`——登记册明示「下次 commit 重建」）**不改**。
   - **模型 = haiku**（机械代码 TDD）。

4. **BL-13 rename ③ skip old**
   - `rename_card` ③ 全库替换循环（`compile.py:1259`）开头加 `if slug == old: continue`——旧卡 ④ 才删，③ 扫它会多一次写-删往返。
   - **无独立可观测行为**（功能不变，纯卫生修复）：TDD 锁 rename 端到端正确性防回归；skip 一行由 review 确认（L13/L14：TDD 钉可观测行为，纯卫生修复不强求 RED）。
   - **模型 = haiku**。

5. **批次顺序**（同文件聚集，模块级 review 友好）：Task 1 BL-13 → Task 2 BL-11（`compile.py` 两条一起 review）→ Task 3 BL-1（`lint.py`）→ Task 4 BL-2（`AGENTS.md`）→ Task 5 收尾（全量 pytest + 登记 ✅）。

---

## Global Constraints

> 每个任务的隐性要求。违反任一条 = 踩 LEARNINGS 已记录的坑。

- **双仓 cwd（L10）**：每条 bash 开头显式 `cd` 绝对路径锚定（cwd 跨调用持久，不锚定会泄漏）。pytest：`cd /e/AIProject/my-llm-wiki/vault/.scripts && python -m pytest <test>::<case> -v`。git：`cd /e/AIProject/my-llm-wiki && git -C vault add ... && git -C vault commit`——**不 `cd vault`**，vault 操作一律 `git -C vault`。产品 repo（`docs/`）用无前缀 `git add/commit`。
- **hash 口径（L11/L13）**：凡算「磁盘态 content_hash」一律 `read_bytes`（落盘字节），不用 `encode`（内存字符串）。BL-1 复用 `compute_raw_hash` 即此口径。
- **模型分层（L9）**：BL-2（AGENTS verbatim 契约）implementer 用 **sonnet**；BL-1/11/13（机械代码 TDD）可用 **haiku**。dispatch 时显式指定。
- **测试落点（L8）**：测试落 `vault/.scripts/test_<mod>.py`，`from <mod> import ...` 同目录直 import，fixture 用 pytest `tmp_path`。不建根 `tests/`。
- **TDD（L13/L14）**：有可观测行为的改动（BL-1/BL-11）走 RED→GREEN 首跑验证（首跑 FAIL 是验证 brief 边界的机制，非假绿）；纯卫生修复（BL-13）锁端到端功能 + review。
- **round-trip / 对称（L15）**：BL-2 改 AGENTS 时， serialize↔parse / escape↔unescape 类改动须双向对称（本批次不涉及，但加文本时留意口径可逆）。
- **语言**：中文叙述；代码 / 标识符 / 专有名词（slug、`content_hash`、`read_bytes`、`compile.py` 等）英文。
- **commit trailer**：每次 commit message 结尾加 `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`。

---

## File Structure

| 文件 | 责任 | 本批次改动 |
|------|------|-----------|
| `vault/.scripts/compile.py` | 编译内核（plan/commit/sync/archive/restore/rename/recover） | BL-13：`rename_card` ③ 加 skip；BL-11：加 `_derive_raw_hashes` helper + `commit_session` / recover 两注册块复用 |
| `vault/.scripts/lint.py` | 结构层 lint（15→16 rule） | BL-1：import `compute_raw_hash` + `_check_manifest_hash_stale` + 挂 `run_lint` + docstring 计数 |
| `vault/.scripts/test_compile.py` | compile.py 单测 | BL-13/BL-11：加 rename 端到端 + recover raw_hashes 推导两测 |
| `vault/.scripts/test_lint.py` | lint.py 单测 | BL-1：加 `test_manifest_hash_stale` |
| `vault/AGENTS.md` | 编译器协议真相源（agent 无关） | BL-2：§3 加 hash 口径声明 + §1③ 交叉引用 |
| `vault/wiki/SCHEMA.md` | 卡片契约 / lint 规则真相源 | BL-1：§7 lint 清单加 `manifest_hash_stale` 一条 |
| `docs/backlog/future-work-and-tech-debt.md` | 跨阶段待办真相源 | Task 5：BL-1/2/11/13 状态 ⬜→✅ + 维护日志 |

---

## Task 1: BL-13 — rename ③ 跳过将删旧卡

**Files:**
- Modify: `vault/.scripts/compile.py:1259`（`rename_card` ③ 全库替换循环）
- Test: `vault/.scripts/test_compile.py`（新增 `test_rename_replaces_links_and_skips_old`）

**Interfaces:**
- Consumes: `rename_card(vault_root, old, new) -> {"renamed": [new]}`（已存在，`compile.py:1213`）；`_iter_wiki_cards`、`load_manifest`
- Produces: 无新接口（仅行为修复，③ 循环加一行 skip）

- [ ] **Step 1: 写端到端测试（锁 rename 功能，防回归）**

追加到 `vault/.scripts/test_compile.py` 末尾。此测试在 BL-13 修复前后**都应 pass**（功能不变）；它锁住「含 `[[old]]` 自引用 + 他卡引用」场景下 rename 的端到端正确性。BL-13 的 skip 无独立可观测断言，靠 review 确认（见设计决策 4）。

```python
def test_rename_replaces_links_and_skips_old(tmp_path):
    """BL-13：rename 端到端——old 卡含 [[old]] 自引用 + 他卡引用 [[old]]，改名后：
    new 卡 body 自引用替换为 [[new]]、aliases 含 old、他卡引用替换、old 卡删除、manifest 迁移。
    锁 rename 功能防回归（BL-13 skip 无独立可观测行为，此测验证整体正确性）。"""
    v = tmp_path / "vault"
    (v / "wiki" / "concepts").mkdir(parents=True)
    # old 卡：body 含 [[old]] 自引用
    old = v / "wiki" / "concepts" / "old.md"
    old.write_text("---\nid: old\ntype: concept\ntitle: Old\naliases: []\n"
                   "tags: [domain/x]\nstatus: stable\nconfidence: high\n"
                   "created: 2026-07-18\nupdated: 2026-07-18\nhash: \"\"\n---\n"
                   "# Old\n自引用 [[old]]\n", encoding="utf-8")
    # 他卡引用 [[old]]
    other = v / "wiki" / "concepts" / "other.md"
    other.write_text("---\nid: other\ntype: concept\ntitle: Other\naliases: []\n"
                     "tags: [domain/x]\nstatus: stable\nconfidence: high\n"
                     "created: 2026-07-18\nupdated: 2026-07-18\nhash: \"\"\n---\n"
                     "# Other\n引用 [[old]] 和 [[old|显示]]\n", encoding="utf-8")
    (v / "wiki" / "INDEX.md").write_text("# INDEX\n", encoding="utf-8")
    # manifest 注册 old
    (v / ".compile-manifest.json").write_text(
        json.dumps({"old": {"type": "concept", "content_hash":
            hashlib.sha256(old.read_bytes()).hexdigest()}}), encoding="utf-8")

    result = compile.rename_card(str(v), "old", "new")

    assert result == {"renamed": ["new"]}
    new = v / "wiki" / "concepts" / "new.md"
    assert new.exists() and not old.exists()              # 新建 + 旧删
    new_text = new.read_text(encoding="utf-8")
    assert "[[new]]" in new_text and "[[old]]" not in new_text   # 自引用替换
    assert "old" in compile.parse_card(str(new))[0]["aliases"]   # 旧 slug 入 aliases
    other_text = other.read_text(encoding="utf-8")
    assert "[[new]]" in other_text and "[[new|显示]]" in other_text  # 他卡引用替换（保留 display）
    assert "[[old]]" not in other_text
    man = compile.load_manifest(v)
    assert "new" in man and "old" not in man             # manifest 迁移
```

注：`test_compile.py` 顶部已 `import json` / `import hashlib as _hl`？核查——顶部有 `import hashlib as _hl`（`compile.py:27` 附近）。本测试用 `hashlib.sha256`，若顶部是 `as _hl` 则改用 `_hl.sha256`；执行时核对顶部 import 别名统一。

- [ ] **Step 2: 跑测试，预期 PASS（功能本就正确，此测是回归锁）**

```bash
cd /e/AIProject/my-llm-wiki/vault/.scripts && python -m pytest test_compile.py::test_rename_replaces_links_and_skips_old -v
```
Expected: PASS。若 FAIL，先修测试/fixture（非 BL-13 问题），勿动产品码。

- [ ] **Step 3: 实现 BL-13（③ 循环加 skip old）**

`compile.py:1259`，把：
```python
    # ③ 全库替换 [[old]]→[[new]]（含 [[old|display]]，保留 display）
    _WIKILINK_OLD_RE = re.compile(r"\[\[" + re.escape(old) + r"([#|][^\]]*)?\]\]")
    for slug, tdir, _fm in _iter_wiki_cards(root):
        card_path = root / "wiki" / tdir / f"{slug}.md"
```
改为：
```python
    # ③ 全库替换 [[old]]→[[new]]（含 [[old|display]]，保留 display）
    _WIKILINK_OLD_RE = re.compile(r"\[\[" + re.escape(old) + r"([#|][^\]]*)?\]\]")
    for slug, tdir, _fm in _iter_wiki_cards(root):
        if slug == old:
            continue  # BL-13：旧卡 ④ 才删，③ 跳过避免多一次写-删往返
        card_path = root / "wiki" / tdir / f"{slug}.md"
```

- [ ] **Step 4: 重跑测试 + 全量 compile 测试，确认无回归**

```bash
cd /e/AIProject/my-llm-wiki/vault/.scripts && python -m pytest test_compile.py -v
```
Expected: 全 PASS（含原有 + 新增）。

- [ ] **Step 5: Commit（vault repo）**

```bash
cd /e/AIProject/my-llm-wiki && git -C vault add .scripts/compile.py .scripts/test_compile.py && git -C vault commit -m "fix(B4/BL-13): rename ③ 跳过将删旧卡，消除写-删往返

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 2: BL-11 — recover raw_hashes 推导（抽 helper）

**Files:**
- Modify: `vault/.scripts/compile.py`（新增 `_derive_raw_hashes`；`commit_session` `:1010-1013`；recover 两注册块 `:1374`/`:1392`）
- Test: `vault/.scripts/test_compile.py`（新增 `test_recover_registers_raw_hashes`）

**Interfaces:**
- Consumes: `compute_raw_hash(path) -> str`（`compile.py:587`，`hashlib.sha256(Path(path).read_bytes()).hexdigest()`）；recover 的 journal entry（`by_card[slug]`，含 `"raw"` 字段，AGENTS §1③）
- Produces: `compile._derive_raw_hashes(root, raw) -> dict`（新 helper，`commit_session` 与 `recover` 共用）

- [ ] **Step 1: 写失败测试（RED——recover 注册块 raw_hashes 推导）**

追加到 `test_compile.py` 末尾：
```python
def test_recover_registers_raw_hashes(tmp_path):
    """BL-11：recover created 注册块须推导 raw_hashes（与 commit_session 同口径），
    不再恒 {}。raw 存在 → {规范路径: hash}；raw 缺 → {}。"""
    v = tmp_path / "vault"
    (v / "wiki" / "concepts").mkdir(parents=True)
    (v / ".scripts" / ".session").mkdir(parents=True)
    (v / "wiki" / "INDEX.md").write_text("# INDEX\n", encoding="utf-8")

    # raw 文件存在
    raw_rel = "raw/web/r1.md"
    raw_path = v / raw_rel.replace("/", os.sep)
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_text("# raw\n正文", encoding="utf-8")

    # created 卡：已落盘（FORWARD 分支：actual_hash == new_hash）
    slug = "newcard"
    card = v / "wiki" / "concepts" / f"{slug}.md"
    card.write_text("---\nid: newcard\ntype: concept\n---\n# new\n", encoding="utf-8")
    card_hash = compute_raw_hash(card)

    # journal：created + raw（用反斜杠写，验证 helper 规范化）
    (v / ".scripts" / ".session" / "s1.jsonl").write_text(
        json.dumps({"card": slug, "action": "created",
                    "baseline_content_hash": None, "new_content_hash": card_hash,
                    "raw": raw_rel.replace("/", "\\"), "tokens": 100, "model": "haiku"}) + "\n",
        encoding="utf-8")
    # manifest 无 newcard 条目（created，待注册）
    (v / ".compile-manifest.json").write_text("{}", encoding="utf-8")

    compile.recover(str(v))
    man = compile.load_manifest(v)
    # raw_hashes 推导：key 规范化（\\→/）
    assert man[slug]["raw_hashes"] == {raw_rel: compute_raw_hash(raw_path)}


def test_recover_raw_hashes_empty_when_raw_missing(tmp_path):
    """BL-11：raw 路径文件不存在 → raw_hashes == {}。"""
    v = tmp_path / "vault"
    (v / "wiki" / "concepts").mkdir(parents=True)
    (v / ".scripts" / ".session").mkdir(parents=True)
    (v / "wiki" / "INDEX.md").write_text("# INDEX\n", encoding="utf-8")
    slug = "newcard2"
    card = v / "wiki" / "concepts" / f"{slug}.md"
    card.write_text("---\nid: newcard2\ntype: concept\n---\n# n\n", encoding="utf-8")
    (v / ".scripts" / ".session" / "s2.jsonl").write_text(
        json.dumps({"card": slug, "action": "created", "baseline_content_hash": None,
                    "new_content_hash": compute_raw_hash(card),
                    "raw": "raw/web/gone.md", "tokens": 50, "model": "haiku"}) + "\n",
        encoding="utf-8")
    (v / ".compile-manifest.json").write_text("{}", encoding="utf-8")
    compile.recover(str(v))
    assert compile.load_manifest(v)[slug]["raw_hashes"] == {}
```

注：顶部须 `import os`（`os.sep` / `os.path`）。核查 `test_compile.py` 是否已 import os；若无则顶部加 `import os`。`compute_raw_hash` 顶部已 import（`compile.py:13-23`）。

- [ ] **Step 2: 跑测试，预期 FAIL（RED）**

```bash
cd /e/AIProject/my-llm-wiki/vault/.scripts && python -m pytest test_compile.py::test_recover_registers_raw_hashes test_compile.py::test_recover_raw_hashes_empty_when_raw_missing -v
```
Expected: `test_recover_registers_raw_hashes` **FAIL**（现状 raw_hashes 恒 `{}`，断言 `{raw_rel: hash}` 不成立）；`test_recover_raw_hashes_empty_when_raw_missing` 可能 PASS（raw 缺本就 `{}`）。RED 确认主路径未实现。

- [ ] **Step 3: 加 helper `_derive_raw_hashes`**

在 `compute_raw_hash`（`compile.py:587-589`）后追加：
```python
def _derive_raw_hashes(root, raw):
    """raw_hashes 推导（BL-11）：raw 文件存在 → {规范路径: compute_raw_hash}；否则 {}。
    commit_session 与 recover 注册块共用，保证 raw_hashes 口径一致。
    origin / adapter_version 由调用方按各自语义处理（commit：文件不在=manual；
    recover：保留 raw 路径 / adapter_version 下次 commit 重建）——本 helper 只管 raw_hashes。"""
    if raw and (Path(root) / raw).exists():
        return {raw.replace("\\", "/"): compute_raw_hash(Path(root) / raw)}
    return {}
```

- [ ] **Step 4: `commit_session` 复用 helper（行为不变，仅 DRY）**

`compile.py:1010-1013`，把：
```python
        raw_hashes, origin, adapter_version = {}, "manual", ""
        if raw and (root / raw).exists():
            origin = raw.replace("\\", "/")
            raw_hashes = {origin: compute_raw_hash(root / raw)}
```
改为：
```python
        raw_hashes, origin, adapter_version = {}, "manual", ""
        if raw and (root / raw).exists():
            origin = raw.replace("\\", "/")
            raw_hashes = _derive_raw_hashes(root, raw)   # BL-11：与 recover 共用 helper
```
（`origin` / 后续 `adapter_version` 逻辑不动——surgical。）

- [ ] **Step 5: recover 两注册块复用 helper**

`compile.py:1374`（FORWARD-created）与 `:1392`（DEGRADE-created），两处的 `"raw_hashes": {},` 改为：
```python
                        "raw_hashes": _derive_raw_hashes(root, entry.get("raw")),  # BL-11
```
两处改动相同（`"raw_hashes": {},` → `"raw_hashes": _derive_raw_hashes(root, entry.get("raw")),`）。`origin`（`entry.get("raw") or "manual"`）与 `adapter_version`（`""`）**不动**。

- [ ] **Step 6: 跑测试，预期 PASS（GREEN）**

```bash
cd /e/AIProject/my-llm-wiki/vault/.scripts && python -m pytest test_compile.py::test_recover_registers_raw_hashes test_compile.py::test_recover_raw_hashes_empty_when_raw_missing -v
```
Expected: 2 PASS。

- [ ] **Step 7: 全量 compile 测试（确保 commit_session 未回归）**

```bash
cd /e/AIProject/my-llm-wiki/vault/.scripts && python -m pytest test_compile.py -v
```
Expected: 全 PASS（commit_session 现有测试 + Task 1 rename 测 + Task 2 两新测）。

- [ ] **Step 8: Commit（vault repo）**

```bash
cd /e/AIProject/my-llm-wiki && git -C vault add .scripts/compile.py .scripts/test_compile.py && git -C vault commit -m "fix(B3/BL-11): recover/commit 共用 _derive_raw_hashes，raw_hashes 口径一致

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 3: BL-1 — manifest_hash_stale lint rule

**Files:**
- Modify: `vault/.scripts/lint.py`（import `compute_raw_hash`；新增 `_check_manifest_hash_stale`；挂 `run_lint`；docstring `:16`/清单）
- Modify: `vault/wiki/SCHEMA.md`（§7 lint 清单加一条）
- Test: `vault/.scripts/test_lint.py`（新增 `test_manifest_hash_stale`）

**Interfaces:**
- Consumes: `compile.compute_raw_hash(path) -> str`（复用，保证 hash 口径单一真相源，L11）；`run_lint` 已有的 `cards`（含 `c["path"]`）、`manifest`
- Produces: `lint._check_manifest_hash_stale(cards, manifest, vault_root, findings)`；新 Finding `{"rule": "manifest_hash_stale", "slug", "msg", "severity": "warning"}`

- [ ] **Step 1: 写失败测试（RED）**

追加到 `test_lint.py` 末尾。顶部加 `from compile import compute_raw_hash`（`test_lint.py:11-12` 现 `import lint` / `from lint import run_lint`）。
```python
def test_manifest_hash_stale(tmp_path):
    """BL-1：卡存在 + manifest 有条目但 content_hash ≠ 磁盘字节 → 报 manifest_hash_stale
    （warning）。hash 相等不报；manual 卡（raw_hashes={}）也查。"""
    v = _setup_lint_vault(tmp_path / "vault")
    p_ok = _write_card(v, "concepts", "ok", _fm("ok"), "# ok\n")
    p_drift = _write_card(v, "concepts", "drift", _fm("drift"), "# drift\n")
    _write_manifest(v, {
        "ok": {"type": "concept", "content_hash": compute_raw_hash(p_ok), "raw_hashes": {}},
        "drift": {"type": "concept", "content_hash": "0" * 64, "raw_hashes": {}},  # manual 卡，hash 漂移
    })
    findings = run_lint(str(v))
    stale = {f["slug"] for f in findings if f["rule"] == "manifest_hash_stale"}
    assert stale == {"drift"}                       # drift 报、ok 不报
    assert all(f["severity"] == "warning"
               for f in findings if f["rule"] == "manifest_hash_stale")
```

- [ ] **Step 2: 跑测试，预期 FAIL（RED）**

```bash
cd /e/AIProject/my-llm-wiki/vault/.scripts && python -m pytest test_lint.py::test_manifest_hash_stale -v
```
Expected: FAIL（`manifest_hash_stale` rule 不存在，`stale` 集合为空，`== {"drift"}` 不成立）。

- [ ] **Step 3: lint.py import compute_raw_hash**

`lint.py:41-42`，把：
```python
from compile import (build_link_index, load_manifest, parse_card, _iter_wiki_cards,
                     _regen_topics_two_zones, _write_manifest)
```
改为：
```python
from compile import (build_link_index, load_manifest, parse_card, _iter_wiki_cards,
                     _regen_topics_two_zones, _write_manifest, compute_raw_hash)
```

- [ ] **Step 4: 加 `_check_manifest_hash_stale`**

在 `_check_manifest_dangling`（`lint.py:369-387`）后追加：
```python
def _check_manifest_hash_stale(cards, manifest, vault_root, findings):
    """manifest_hash_stale：卡在 wiki/ + manifest 有 dict 条目 + content_hash 存在
    且 ≠ 磁盘卡字节 hash（read_bytes，跨平台口径 L11/L13）。severity=warning（BL-1）。
    archived 卡不在 cards（_iter_wiki_cards 扫 wiki/），自然豁免（与 dangling 一致）；
    manual 卡（raw_hashes={}）也查——content_hash 须与磁盘一致。"""
    for c in cards:
        entry = manifest.get(c["slug"])
        if not isinstance(entry, dict):
            continue                          # missing/dangling 另有 rule 报
        man_hash = entry.get("content_hash")
        if not man_hash:
            continue                          # 无 content_hash（异常条目）不报，避免噪音
        if compute_raw_hash(c["path"]) != man_hash:
            findings.append({"rule": "manifest_hash_stale", "slug": c["slug"],
                             "severity": "warning",
                             "msg": "manifest content_hash ≠ 磁盘卡字节（被改未 commit / CRLF 漂移）"})
```

- [ ] **Step 5: 挂 run_lint 全库级段**

`lint.py:498`（`_check_manifest_dangling(cards, manifest, findings)` 后），加一行：
```python
    _check_manifest_dangling(cards, manifest, findings)
    _check_manifest_hash_stale(cards, manifest, root, findings)   # BL-1
    _check_raw_lost(manifest, root, findings)
```

- [ ] **Step 6: 更新 lint.py docstring（计数 + 清单）**

`lint.py:16`：`检查清单（15 rule，...）` → `检查清单（16 rule，...）`。
`lint.py:23`（`manifest_dangling_entry` 行）后插一行：
```
    - manifest_hash_stale（卡存在 + manifest 有条目但 content_hash ≠ 磁盘字节；CRLF 漂移兜底；warning，BL-1）
```

- [ ] **Step 7: 更新 SCHEMA.md §7 lint 清单**

读 `vault/wiki/SCHEMA.md` §7，在 manifest 相关 lint 规则处（与 `manifest_missing_entry` / `manifest_dangling_entry` 相邻）加一条：
```
- `manifest_hash_stale`：卡存在 + manifest 有 `content_hash` 但 ≠ 磁盘卡字节 hash（落盘字节口径，`compute_raw_hash`）。warning。兜底 CRLF 漂移 / 被改未重 commit。（BL-1）
```
（措辞对齐 §7 既有条目风格；执行时据 §7 现有格式微调。）

- [ ] **Step 8: 跑测试，预期 PASS（GREEN）**

```bash
cd /e/AIProject/my-llm-wiki/vault/.scripts && python -m pytest test_lint.py -v
```
Expected: 全 PASS（原有 + `test_manifest_hash_stale`）。

- [ ] **Step 9: 真 vault 跑 lint，确认 0 误报**

```bash
cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py | grep -c manifest_hash_stale || echo "0 条 manifest_hash_stale（预期：当前 9 卡 drift=0）"
```
Expected: 0 条（M3 T8 已 heal drift=0）。若 >0，说明 BL-1 抓到现存漂移（好事，但需核查是否 CRLF 假象——登记后再定）。

- [ ] **Step 10: Commit（vault repo）**

```bash
cd /e/AIProject/my-llm-wiki && git -C vault add .scripts/lint.py .scripts/test_lint.py wiki/SCHEMA.md && git -C vault commit -m "feat(B1/BL-1): manifest_hash_stale lint rule，堵 CRLF hash 漂移（warning）

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 4: BL-2 — AGENTS hash 口径钉到协议级（sonnet）

> **模型 = sonnet**（L9：verbatim 敏感契约文档）。dispatch implementer 时显式指定。

**Files:**
- Modify: `vault/AGENTS.md`（§3 末尾加口径声明；§1③ 加交叉引用）
- 无 TDD（文本改动）；用 grep + codepoint + diff 核对

**Interfaces:** 无（协议文本）。

- [ ] **Step 1: §3 末尾加 content_hash 计算口径声明**

读 `vault/AGENTS.md` §3（"staging 写卡 + 写前乐观锁"）。在 §3 的最后一条 bullet（`--commit` 阶段再次重算…双重保险）之后、§3.5 标题之前，追加一条 bullet：
```markdown
- **content_hash 计算口径**：写前乐观锁的 baseline、journal 的 `baseline_content_hash` / `new_content_hash`，凡算卡的 content_hash，须基于**落盘字节**（磁盘实际字节；Windows CRLF / Unix LF 皆然），**不得**用内存字符串 `.encode()` 再 hash——否则 newline 转换会使 manifest 记录的 hash ≠ 磁盘字节，被 `lint.py` 的 `manifest_hash_stale`（SCHEMA §7）报为漂移。实现：Python `pathlib.Path.read_bytes()`（`compile.py` 的 `compute_raw_hash` 即此口径）。
```

- [ ] **Step 2: §1③ journal 字段说明加交叉引用**

读 `vault/AGENTS.md` §1③ session journal 字段 bullet 列表（`tokens` / `model` 说明之后），追加一条：
```markdown
  - `baseline_content_hash` / `new_content_hash` 计算口径见 §3（基于落盘字节，非 `.encode()`）。
```

- [ ] **Step 3: 验证——grep 关键字符 + diff 只改两处**

```bash
cd /e/AIProject/my-llm-wiki && git -C vault diff AGENTS.md
```
Expected: 只新增 2 段（§3 口径声明 + §1③ 交叉引用），无其他行改动。
```bash
cd /e/AIProject/my-llm-wiki && grep -n "read_bytes\|\.encode()" vault/AGENTS.md
```
Expected: 命中 `read_bytes`（§3 新增）；`encode()` 仅出现在「不得用」的反面描述里。codepoint 核对关键字符（`/` 斜杠、`-` 连字符、`—` em dash）无视觉相似替换（L9）。

- [ ] **Step 4: Commit（vault repo）**

```bash
cd /e/AIProject/my-llm-wiki && git -C vault add AGENTS.md && git -C vault commit -m "docs(B2/BL-2): AGENTS §3 钉 content_hash 落盘字节口径（read_bytes），§1③ 交叉引用

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 5: 收尾——全量验证 + 登记册 ✅

**Files:**
- Modify: `docs/backlog/future-work-and-tech-debt.md`（产品 repo）

- [ ] **Step 1: 全量 pytest（两测试文件）**

```bash
cd /e/AIProject/my-llm-wiki/vault/.scripts && python -m pytest test_compile.py test_lint.py -v
```
Expected: 全 PASS（原 126 + Task 1/2/3 新增 = N 全绿）。记录新增测试数。

- [ ] **Step 2: 真 vault 全量 lint**

```bash
cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py
```
Expected: `manifest_hash_stale` 0 条（9 卡 drift=0）；其他 rule 无新增误报。

- [ ] **Step 3: 更新登记册状态**

`docs/backlog/future-work-and-tech-debt.md` 登记表（§2 表）：
- BL-1 / BL-2 / BL-11 / BL-13 状态列 `⬜` → `✅`。
- 各条「来源」或新增「完成」标注：日期 2026-07-18 + commit 指向（vault commit hash，收尾时填）。
- §4 维护日志追加一条：
```markdown
- **2026-07-18 技术债批次收口**：BL-1（`manifest_hash_stale` lint rule，warning，堵 CRLF 漂移）+ BL-2（AGENTS §3 钉 `read_bytes` 口径）+ BL-11（`_derive_raw_hashes` helper，commit/recover 共用）+ BL-13（rename ③ skip old）全部实施，pytest 全绿、真 vault lint 0 误报。实现见计划 [`docs/superpowers/plans/2026-07-18-tech-debt-batch.md`](../superpowers/plans/2026-07-18-tech-debt-batch.md)；vault commits：`<hash1>`（BL-13）/`<hash2>`（BL-11）/`<hash3>`（BL-1）/`<hash4>`（BL-2）。
```

- [ ] **Step 4: Commit（产品 repo——docs）**

```bash
cd /e/AIProject/my-llm-wiki && git add docs/backlog/future-work-and-tech-debt.md docs/superpowers/plans/2026-07-18-tech-debt-batch.md && git commit -m "docs: 技术债批次（BL-1/2/11/13）收口 + 实施计划

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

- [ ] **Step 5: 模块级 review（用户偏好）**

按文件模块分 3 组 review（非 task 级，省 token——见 memory `module-level-review-not-task`）：
1. `compile.py`（BL-13 + BL-11 一起）
2. `lint.py` + SCHEMA §7（BL-1）
3. `AGENTS.md`（BL-2，sonnet 产出重点核 verbatim）

---

## Self-Review（plan 写完后自查）

**1. Spec 覆盖**：BL-1（Task 3）/ BL-2（Task 4）/ BL-11（Task 2）/ BL-13（Task 1）各一 task + Task 5 收尾。登记册 4 条全覆盖。✓
**2. 占位符扫描**：无 TBD/TODO；每个代码 step 含完整代码；commit 命令含 trailer。Task 4 Step 1/2 的 AGENTS 文本为完整新增段落（非占位）。Task 3 Step 7 SCHEMA 条目措辞标「据 §7 现有格式微调」——因未读 SCHEMA §7 全文，执行时对齐既有条目风格（非占位，是格式对齐指令）。✓
**3. 类型一致**：`_derive_raw_hashes(root, raw) -> dict`（Task 2 Step 3 定义）↔ commit_session / recover 调用（Step 4/5）签名一致；`_check_manifest_hash_stale(cards, manifest, vault_root, findings)`（Task 3 Step 4 定义）↔ run_lint 挂载（Step 5）签名一致；`compute_raw_hash(path)` 复用签名（`compile.py:587`）。✓
**4. 模型分层**：Task 4 标 sonnet，其余 haiku 可用。✓
