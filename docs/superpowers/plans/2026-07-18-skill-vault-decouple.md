# Skill / vault 解耦重构 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 KB 管理能力（engine + 协议 + 模板）从 `vault/.scripts/` 抽进产品 repo 内单一 Skill（`.claude/skills/llm-wiki/`），vault 退化为纯内容；新增 `protocol_version` 跟踪让协议变更可被 lint 识别。

**Architecture:** engine 作为 Skill 内 bundled 脚本（`engine/compile.py`、`engine/lint.py`），用 `Path(__file__)` 自定位 `protocol/`，目标 vault 由位置参数给；测试迁 `tests/`、经 `conftest.py` 把 engine 入 `sys.path`；manifest 加 per-card `protocol_version` 字段、lint 加 `protocol_stale` 规则；vault 删业务 md/py、瞬态归根、`config` 改 committed。详见 [spec v1.1](../specs/2026-07-18-skill-vault-decouple-design.md)。

**Tech Stack:** Python 3（stdlib 优先、runtime 零依赖）、pytest（dev）、Claude Code Agent Skill（`SKILL.md` + `refs/`）。

## Global Constraints

- **语言**：中文叙述；代码 / 标识符 / 专有名词（slug、`protocol_version`、`compile.py` 等）保留英文。
- **runtime 零依赖**：engine 只用 stdlib（`pathlib/hashlib/json/re/os/datetime/itertools/fnmatch/sys`）；`pytest` 仅 dev 期。
- **cwd 契约（LEARNINGS L10）**：所有命令 cwd = 产品 repo 根（`E:\AIProject\my-llm-wiki`），**绝不 `cd` 进 vault**；vault 由位置参数给。
- **不改领域行为**：既有 hash 契约 / lint 16 rule 语义 / 归档恢复改名崩溃恢复逻辑**原样搬迁**；唯一新增是 `protocol_version` 跟踪 + `protocol_stale` 规则 + config DEFAULTS。
- **平台**：Windows；禁 symlink（v1.6 §9）。
- **content_hash 口径**：落盘字节（`Path.read_bytes()`），不用 `.encode()`（LEARNINGS L11/L13）。
- **双仓**：`vault/` 与 `vault-test/` 是独立 git repo（产品 repo 忽略之）；产品 repo 的 `.claude/skills/llm-wiki/` 随产品 repo 提交。

---

## File Structure

**新建（产品 repo）：**
- `.claude/skills/llm-wiki/SKILL.md` — 5 动词入口 + cwd 契约 + 指针（Task 7）
- `.claude/skills/llm-wiki/refs/{bootstrap,ingest,lint,curate,query}.md` — 各动词工作流（Task 7）
- `.claude/skills/llm-wiki/engine/compile.py` — 从 `vault/.scripts/compile.py` 搬 + 改路径 + 加 protocol_version/bootstrap/migrate（Task 1/2/5/6）
- `.claude/skills/llm-wiki/engine/lint.py` — 从 `vault/.scripts/lint.py` 搬 + 改路径 + 加 protocol_stale（Task 1/3）
- `.claude/skills/llm-wiki/protocol/{AGENTS.md,SCHEMA.md}` — 从 vault 搬（Task 1）
- `.claude/skills/llm-wiki/protocol/adapters/{web,paper,code,chat,video}.md` — 从 vault 搬（Task 1）
- `.claude/skills/llm-wiki/templates/config.example` — 从 vault 搬（Task 1）
- `tests/conftest.py` — 把 engine 目录入 `sys.path`（Task 1）
- `tests/test_compile.py`、`tests/test_lint.py` — 从 vault 搬 + 改路径（Task 1）

**删除（vault 内业务 md/py，Task 8/9）：** `vault/.scripts/`（整体）、`vault/CLAUDE.md`、`vault/AGENTS.md`、`vault/wiki/SCHEMA.md`；vault-test 同构。

**修改：** 根 `CLAUDE.md`、`vault/.gitignore`、`vault-test/.gitignore`、`docs/guides/phase-iii-e2e-test-manual.md`、`docs/guides/phase-iii-test/setup_seed.py`、`docs/LEARNINGS.md`、spec v1.6（标注受影响）。

---

## Task 1: 搬 engine + 协议进 Skill，改路径解析，迁测试

**Files:**
- Create: `.claude/skills/llm-wiki/{engine,protocol,protocol/adapters,templates,refs}/`（目录）
- Move: `vault/.scripts/{compile,lint}.py` → `.claude/skills/llm-wiki/engine/`
- Move: `vault/{AGENTS.md,wiki/SCHEMA.md}` → `.claude/skills/llm-wiki/protocol/`
- Move: `vault/.scripts/adapters/*.md` → `.claude/skills/llm-wiki/protocol/adapters/`
- Move: `vault/.scripts/config.example` → `.claude/skills/llm-wiki/templates/config.example`
- Move: `vault/.scripts/{test_compile,test_lint}.py` → `tests/`
- Create: `tests/conftest.py`
- Modify: `.claude/skills/llm-wiki/engine/compile.py`、`engine/lint.py`（路径常量 + 路径引用）、`tests/test_compile.py`、`tests/test_lint.py`（fixture 路径）

**Interfaces:**
- Produces: `PROTOCOL_DIR`、`TEMPLATES_DIR` 常量（compile.py 模块级，供 lint import 复用）；engine 仍以 `from compile import ...` / `from lint import ...` 被 tests 直 import（conftest 把 engine 入 sys.path）。

- [ ] **Step 1: 建 Skill 目录骨架**

```bash
mkdir -p .claude/skills/llm-wiki/engine \
         .claude/skills/llm-wiki/protocol/adapters \
         .claude/skills/llm-wiki/templates \
         .claude/skills/llm-wiki/refs
```

- [ ] **Step 2: 搬文件（git mv 保历史）**

```bash
git -C vault mv .scripts/compile.py ../.claude/skills/llm-wiki/engine/compile.py 2>/dev/null || \
  mv vault/.scripts/compile.py .claude/skills/llm-wiki/engine/compile.py
```
> vault 是独立 git repo，`git -C vault mv` 会把文件移出 vault repo（vault 侧记录删除）。产品 repo 侧用普通 `mv` 落入（产品 repo 再 `git add`）。**逐文件同理搬迁：** `lint.py`→engine/；`AGENTS.md`→protocol/；`wiki/SCHEMA.md`→protocol/SCHEMA.md；`.scripts/adapters/*.md`→protocol/adapters/；`.scripts/config.example`→templates/config.example；`.scripts/test_compile.py`、`.scripts/test_lint.py`→tests/。

实际执行（vault 独立 repo，用 mv + 双侧 git 各自记录）：
```bash
mv vault/.scripts/compile.py        .claude/skills/llm-wiki/engine/compile.py
mv vault/.scripts/lint.py           .claude/skills/llm-wiki/engine/lint.py
mv vault/AGENTS.md                  .claude/skills/llm-wiki/protocol/AGENTS.md
mv vault/wiki/SCHEMA.md             .claude/skills/llm-wiki/protocol/SCHEMA.md
mv vault/.scripts/adapters/*.md     .claude/skills/llm-wiki/protocol/adapters/
mv vault/.scripts/config.example    .claude/skills/llm-wiki/templates/config.example
mv vault/.scripts/test_compile.py   tests/test_compile.py
mv vault/.scripts/test_lint.py      tests/test_lint.py
```

- [ ] **Step 3: 写 `tests/conftest.py`**

```python
"""conftest.py — 把 engine 目录加入 sys.path，使 tests/ 里 `from compile import` /
`from lint import` 可用（engine 现住 .claude/skills/llm-wiki/engine/，与 tests/ 不同目录）。"""
import sys
from pathlib import Path

_ENGINE = (Path(__file__).resolve().parent.parent
           / ".claude" / "skills" / "llm-wiki" / "engine")
if str(_ENGINE) not in sys.path:
    sys.path.insert(0, str(_ENGINE))
```

- [ ] **Step 4: compile.py 加路径常量**

在 `compile.py` 顶部 import 块之后（`import sys` 之后、`# ---- parse_card` 注释之前）插入：

```python
# ---- Skill 内路径常量（cwd 无关，相对 __file__）------------------------------
# engine 在 .claude/skills/llm-wiki/engine/；protocol/ 与 templates/ 是其兄弟目录。
_ENGINE_DIR = Path(__file__).resolve().parent
PROTOCOL_DIR = _ENGINE_DIR.parent / "protocol"     # AGENTS.md / SCHEMA.md / adapters/
TEMPLATES_DIR = _ENGINE_DIR.parent / "templates"   # config.example 等 bootstrap 种子
```

- [ ] **Step 5: compile.py 改 config 读取位置**

把 `_load_config`（原读 `.scripts/config`）改为读 `<vault>/config`（committed），fallback `templates/config.example`：

```python
def _load_config(vault_root) -> dict:
    """读 <vault>/config（committed，partial override），无则 templates/config.example。
    极简 `key: value` 解析（顶层、行首无缩进）；值纯数字 → int，否则 str。
    失败 / 无文件 → {}（调用方用默认值；DEFAULTS 合并在 Task 4）。"""
    root = Path(vault_root)
    cfg = root / "config"
    if not cfg.exists():
        cfg = TEMPLATES_DIR / "config.example"
    if not cfg.exists():
        return {}
    result = {}
    for line in cfg.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(\S.*)?$", line)
        if not m:
            continue
        key, val = m.group(1), (m.group(2) or "").strip()
        val = val.split(" #")[0].rstrip()
        if re.fullmatch(r"\d+", val):
            val = int(val)
        result[key] = val
    return result
```

- [ ] **Step 6: compile.py 改 session / staging 路径（vault 根）**

`.scripts/.session` → `.session`、`.scripts/.staging` → `.staging`。三处：

`_has_journal_residue`：
```python
def _has_journal_residue(vault_root) -> bool:
    """<vault>/.session/ 下存在任一非空（st_size>0）.jsonl → True。"""
    session_dir = Path(vault_root) / ".session"
    if not session_dir.exists():
        return False
    return any(jf.stat().st_size > 0 for jf in session_dir.glob("*.jsonl"))
```

`commit_session` 开头（`journal_path =` 行）与循环内（`staging_dir =` 行）：
```python
    journal_path = root / ".session" / f"{sid}.jsonl"
    ...
    staging_dir = root / ".staging"
```

`recover` 开头：
```python
    session_dir = root / ".session"
    staging_dir = root / ".staging"
```

- [ ] **Step 7: compile.py 改 adapter 调用为 PROTOCOL_DIR**

`plan_compile` 默认 `adapters_dir`（原 `root / ".scripts" / "adapters"`）：
```python
def plan_compile(vault_root, raw_dir=None, adapters_dir=None) -> dict:
    ...
    root = Path(vault_root)
    raw_root = Path(raw_dir) if raw_dir is not None else root / "raw"
    adapters = Path(adapters_dir) if adapters_dir is not None else PROTOCOL_DIR / "adapters"
    ...
```

`commit_session` 内 adapter 计算（原 `compute_adapter_version(root / ".scripts" / "adapters", raw_type)`）：
```python
            adapter_version = (compute_adapter_version(PROTOCOL_DIR / "adapters", raw_type)
                               if raw_type else "")
```

- [ ] **Step 8: lint.py 改 config 读取位置 + import**

`lint.py` 顶部 `from compile import (...)` 加 `PROTOCOL_DIR`、`TEMPLATES_DIR`（如 lint 需要；本任务 lint 只改 config 位置，复用 compile 的常量）：
```python
from compile import (build_link_index, load_manifest, parse_card, _iter_wiki_cards,
                     _regen_topics_two_zones, _write_manifest, compute_raw_hash,
                     PROTOCOL_DIR, TEMPLATES_DIR)
```

`_load_lint_config`（原读 `.scripts/config`）：
```python
def _load_lint_config(vault_root) -> dict:
    """读 <vault>/config（committed），无则 templates/config.example。
    解析 stale_days_default（顶层 int，默认 90）+ domain_overrides（嵌套块）。
    返回 {"stale_days_default": int, "domain_overrides": {pattern: int}}。"""
    root = Path(vault_root)
    cfg = root / "config"
    if not cfg.exists():
        cfg = TEMPLATES_DIR / "config.example"
    result = {"stale_days_default": _STALE_DAYS_DEFAULT, "domain_overrides": {}}
    if not cfg.exists():
        return result
    ...  # 解析逻辑不变（in_overrides / top_key_re / override_re 循环原样保留）
```
> 仅改 `cfg` 的定位两行（`scripts = ... / ".scripts"` 删，`cfg = scripts/"config"` → `cfg = root/"config"`，fallback `scripts/"config.example"` → `TEMPLATES_DIR/"config.example"`）。循环体不动。

- [ ] **Step 9: tests 改 fixture 路径**

`tests/test_compile.py` 的 `_staging_hash`：
```python
def _staging_hash(root, slug):
    """算 <vault>/.staging/<slug>.md 的真实 sha256（重算校验测试用）。"""
    return _hl.sha256((root / ".staging" / f"{slug}.md").read_bytes()).hexdigest()
```
> 全库 grep `tests/test_compile.py` 与 `tests/test_lint.py` 中残留的 `.scripts/`：凡测试构造 `.scripts/.session`、`.scripts/.staging`、`.scripts/config`、`.scripts/adapters` 的，改为 vault 根（`.session` / `.staging` / `config`）或显式传 `adapters_dir=<tmp>`。**audit 点：** 若某 `plan_compile`/`commit_session` 测试依赖默认 adapters 路径（原 vault/.scripts/adapters），现默认变 `PROTOCOL_DIR/adapters`（真协议）——测试若需合成 adapter，显式传 `adapters_dir=<tmp>` 参数（plan_compile 已支持）。

```bash
grep -n "\.scripts" tests/test_compile.py tests/test_lint.py
```
逐处改完应 0 命中。

- [ ] **Step 10: 跑测试，期望 130 passed**

Run: `python -m pytest tests/ -q`
Expected: `130 passed`（compile 102 + lint 28）。若挂，按 grep 结果补改路径。

- [ ] **Step 11: 提交**

```bash
git add .claude/skills/llm-wiki/ tests/
git commit -m "refactor: 搬 engine+协议进 .claude/skills/llm-wiki，改路径自定位，迁测试

engine 用 PROTOCOL_DIR(__file__)/TEMPLATES_DIR 自定位协议与模板；
config/session/staging 改 vault 根；adapter 调用改 PROTOCOL_DIR/adapters。
tests 经 conftest.py 入 sys.path；130 passed。vault/.scripts/ 尚未删（Task 8）。"
```

> **注意**：此刻 `vault/` 仍持有旧 `.scripts/`（已搬走的文件在 vault 侧成「缺失」，但 vault 是独立 repo、且 .scripts 里的 .py 已 mv 走）。**本任务不提交 vault repo**——Task 8 统一处理 vault 侧（删残留、gitignore、config 迁移）。产品 repo 本提交只管 `.claude/skills/` + `tests/`。

---

## Task 2: protocol_version 计算 + manifest 字段

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py`
- Test: `tests/test_compile.py`

**Interfaces:**
- Produces: `compute_protocol_version() -> str`（无参，读 PROTOCOL_DIR 的 AGENTS.md+SCHEMA.md）；manifest 条目增 `protocol_version` 键（str）。

- [ ] **Step 1: 写失败测试（追加到 tests/test_compile.py）**

```python
def test_compute_protocol_version_deterministic():
    from compile import compute_protocol_version
    v1 = compute_protocol_version()
    v2 = compute_protocol_version()
    assert v1 == v2 and len(v1) == 64  # sha256 hex


def test_commit_writes_protocol_version(tmp_path, monkeypatch):
    import compile
    # 造 vault + journal + staging 卡
    root = tmp_path
    (root / ".session").mkdir()
    (root / ".staging").mkdir()
    (root / "wiki" / "concepts").mkdir(parents=True)
    (root / "raw" / "web").mkdir(parents=True)
    (root / "raw" / "web" / "a.md").write_text("src", encoding="utf-8")
    card = "---\nid: a\ntype: concept\ntitle: A\nsummary: sum\naliases: []\n" \
           "tags: [domain/x]\nstatus: draft\nconfidence: medium\n" \
           "created: 2026-07-18\nupdated: 2026-07-18\nhash: h\n---\n# A\nbody [[b]]\n"
    staging = root / ".staging" / "a.md"
    staging.write_text(card, encoding="utf-8")
    chash = compile.compute_raw_hash(staging)
    (root / ".session" / "s1.jsonl").write_text(
        json.dumps({"card": "a", "action": "created",
                    "baseline_content_hash": None, "new_content_hash": chash,
                    "raw": "raw/web/a.md", "tokens": 100, "model": "m"}) + "\n",
        encoding="utf-8")
    result = compile.commit_session("s1", str(root))
    assert "a" in result["committed"]
    man = compile.load_manifest(root)
    assert man["a"]["protocol_version"] == compile.compute_protocol_version()


def test_sync_writes_protocol_version(tmp_path):
    import compile
    root = tmp_path
    (root / "wiki" / "concepts").mkdir(parents=True)
    (root / "wiki" / "concepts" / "m.md").write_text(
        "---\nid: m\ntype: concept\ntitle: M\nsummary: s\naliases: []\n"
        "tags: [domain/x]\nstatus: draft\nconfidence: medium\n"
        "created: 2026-07-18\nupdated: 2026-07-18\nhash: h\n---\n# M\nbody\n",
        encoding="utf-8")
    new = compile.sync_manifest(str(root))
    assert "m" in new
    man = compile.load_manifest(root)
    assert man["m"]["protocol_version"] == compile.compute_protocol_version()
```

- [ ] **Step 2: 跑测试，期望失败（函数未定义 / 字段缺）**

Run: `python -m pytest tests/test_compile.py::test_compute_protocol_version_deterministic tests/test_compile.py::test_commit_writes_protocol_version tests/test_compile.py::test_sync_writes_protocol_version -v`
Expected: FAIL（`compute_protocol_version` 不存在 / manifest 无 `protocol_version`）。

- [ ] **Step 3: 实现 `compute_protocol_version`**

在 `compile.py` 的 `compute_adapter_version` 之后加：

```python
def compute_protocol_version() -> str:
    """当前协议指纹 = sha256(PROTOCOL_DIR/AGENTS.md 字节 + SCHEMA.md 字节)。
    AGENTS.md / SCHEMA.md 任一改动 → 指纹变（触发 lint protocol_stale）。
    两者须存在；缺失 → 抛 FileNotFoundError（协议文件不该缺）。"""
    ag = (PROTOCOL_DIR / "AGENTS.md").read_bytes()
    sc = (PROTOCOL_DIR / "SCHEMA.md").read_bytes()
    return hashlib.sha256(ag + sc).hexdigest()
```

- [ ] **Step 4: commit_session 写 protocol_version**

`commit_session` 内 `manifest_updates[slug] = {...}` 字典加一行 `"protocol_version": compute_protocol_version(),`：

```python
        manifest_updates[slug] = {
            "type": card_type,
            "origin": origin,
            "raw_hashes": raw_hashes,
            "content_hash": final_hash,
            "adapter_version": adapter_version,
            "protocol_version": compute_protocol_version(),
            "last_session": sid,
            "updated": updated_val,
        }
```

- [ ] **Step 5: sync_manifest 写 protocol_version**

`sync_manifest` 内 `manifest[slug] = {...}` 加 `"protocol_version": compute_protocol_version(),`：

```python
        manifest[slug] = {
            "type": fm.get("type", ""),
            "origin": "manual",
            "raw_hashes": {},
            "content_hash": hashlib.sha256(card_path.read_bytes()).hexdigest(),
            "adapter_version": "",
            "protocol_version": compute_protocol_version(),
            "last_session": "",
            "updated": fm.get("updated", "") or "",
        }
```

- [ ] **Step 6: recover 写 protocol_version**

`recover` 内两处注册 `manifest[slug] = {...}`（FORWARD created 注册 + DEGRADE 注册）各加 `"protocol_version": compute_protocol_version(),`（与既有 `"adapter_version": "",` 同级）。**对 FORWARD/MAINTAIN/DEGRADE 中已存在 dict 条目（`man_entry`）的，仅在条目缺 `protocol_version` 时补：** 在 recover 主体四态判定循环之前加一次性 backfill（幂等）：

```python
    # backfill protocol_version（迁移期或历史条目缺 → 补当前；幂等）
    _pv = compute_protocol_version()
    for _slug, _e in manifest.items():
        if isinstance(_e, dict) and "protocol_version" not in _e:
            _e["protocol_version"] = _pv
```
> 放在 `manifest = load_manifest(root)` 之后、四态循环之前。已落盘卡前进（FORWARD）会再被 `man_entry["content_hash"] = new_hash` 更新，protocol_version 已由 backfill 带上，正确。

- [ ] **Step 7: 跑测试，期望通过**

Run: `python -m pytest tests/test_compile.py -q`
Expected: `105 passed`（原 102 + 新 3）。

- [ ] **Step 8: 提交**

```bash
git add .claude/skills/llm-wiki/engine/compile.py tests/test_compile.py
git commit -m "feat: 加 protocol_version（AGENTS+SCHEMA 联合 sha256），commit/sync/recover 写入"
```

---

## Task 3: lint protocol_stale 规则（第 17 条）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/lint.py`
- Test: `tests/test_lint.py`

**Interfaces:**
- Consumes: `compute_protocol_version`（from compile，Task 2）。
- Produces: 新 lint 规则 `protocol_stale`（severity=warning），run_lint 注册。

- [ ] **Step 1: 写失败测试（追加到 tests/test_lint.py）**

```python
def test_protocol_stale_flags_outdated(tmp_path, monkeypatch):
    """manifest 条目 protocol_version ≠ 当前 → protocol_stale finding。"""
    import lint, compile
    root = _setup_lint_vault(tmp_path)
    (root / "wiki" / "concepts" / "a.md").write_text(
        "---\nid: a\ntype: concept\ntitle: A\nsummary: s\naliases: []\n"
        "tags: [domain/x]\nstatus: stable\nconfidence: high\n"
        "created: 2026-07-18\nupdated: 2026-07-18\nhash: h\n---\n# A\nbody [[b]]\n",
        encoding="utf-8")
    (root / "wiki" / "concepts" / "b.md").write_text(
        "---\nid: b\ntype: concept\ntitle: B\nsummary: s\naliases: []\n"
        "tags: [domain/x]\nstatus: stable\nconfidence: high\n"
        "created: 2026-07-18\nupdated: 2026-07-18\nhash: h\n---\n# B\nbody\n",
        encoding="utf-8")
    current = compile.compute_protocol_version()
    man = {"a": {"type": "concept", "protocol_version": "olddeadbeef"},
           "b": {"type": "concept", "protocol_version": current}}
    compile._write_manifest(root, man)
    findings = lint.run_lint(root)
    stale = [f for f in findings if f["rule"] == "protocol_stale"]
    assert [f["slug"] for f in stale] == ["a"]
    assert all(f["severity"] == "warning" for f in stale)


def test_protocol_stale_clean_when_current(tmp_path):
    """所有条目 protocol_version = 当前 → 0 protocol_stale finding。"""
    import lint, compile
    root = _setup_lint_vault(tmp_path)
    (root / "wiki" / "concepts" / "a.md").write_text(
        "---\nid: a\ntype: concept\ntitle: A\nsummary: s\naliases: []\n"
        "tags: [domain/x]\nstatus: stable\nconfidence: high\n"
        "created: 2026-07-18\nupdated: 2026-07-18\nhash: h\n---\n# A\nbody\n",
        encoding="utf-8")
    current = compile.compute_protocol_version()
    compile._write_manifest(root, {"a": {"type": "concept", "protocol_version": current}})
    findings = lint.run_lint(root)
    assert not [f for f in findings if f["rule"] == "protocol_stale"]
```

- [ ] **Step 2: 跑测试，期望失败（规则未实现）**

Run: `python -m pytest tests/test_lint.py::test_protocol_stale_flags_outdated tests/test_lint.py::test_protocol_stale_clean_when_current -v`
Expected: FAIL（无 protocol_stale finding / 规则未注册）。

- [ ] **Step 3: 实现 `_check_protocol_stale`**

`lint.py` 顶部 `from compile import (...)` 加 `compute_protocol_version`：
```python
from compile import (build_link_index, load_manifest, parse_card, _iter_wiki_cards,
                     _regen_topics_two_zones, _write_manifest, compute_raw_hash,
                     PROTOCOL_DIR, TEMPLATES_DIR, compute_protocol_version)
```

在 `_check_tier1_index` 之后加：
```python
def _check_protocol_stale(cards, manifest, findings):
    """protocol_stale：卡在 wiki/ + manifest 有 dict 条目 + protocol_version ≠ 当前。
    severity=warning。落后卡 = 候选重编清单（§9.4）。条目无 protocol_version（异常 / 未迁移）
    亦报（msg 区分）。"""
    current = compute_protocol_version()
    for c in cards:
        entry = manifest.get(c["slug"])
        if not isinstance(entry, dict):
            continue
        pv = entry.get("protocol_version")
        if pv != current:
            msg = ("无 protocol_version（未迁移？跑 --migrate-protocol-version）"
                   if not pv else
                   "protocol_version 落后于当前协议（候选重编）")
            findings.append({"rule": "protocol_stale", "slug": c["slug"],
                             "severity": "warning", "msg": msg})
```

- [ ] **Step 4: 在 run_lint 全库级 rule 段注册**

`run_lint` 末尾「全库级 rule」段（`_check_tier1_index(root, findings)` 之后、`return findings` 之前）加：
```python
    _check_protocol_stale(cards, manifest, findings)
```

- [ ] **Step 5: 更新 lint.py docstring 规则清单与计数**

模块 docstring「检查清单（16 rule…）」改为「17 rule」并在末尾加：
```
    - protocol_stale（卡 protocol_version ≠ 当前协议指纹；候选重编清单；warning；§9.4）
```

- [ ] **Step 6: 跑全部 lint 测试，期望通过**

Run: `python -m pytest tests/test_lint.py -q`
Expected: `30 passed`（原 28 + 新 2）。

- [ ] **Step 7: 提交**

```bash
git add .claude/skills/llm-wiki/engine/lint.py tests/test_lint.py
git commit -m "feat: lint 加 protocol_stale（17th rule）——报落后于当前协议的卡"
```

---

## Task 4: config DEFAULTS + partial override

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py`
- Test: `tests/test_compile.py`

**Interfaces:**
- Produces: 模块级 `_CONFIG_DEFAULTS` dict；`_load_config` 返回 DEFAULTS ← vault/config 合并（残缺键回落默认）。

- [ ] **Step 1: 写失败测试（追加到 tests/test_compile.py）**

```python
def test_config_partial_override_uses_defaults(tmp_path):
    """vault/config 残缺 → 缺键回落 DEFAULTS。"""
    import compile
    root = tmp_path
    (root / "config").write_text("model: my-model\n", encoding="utf-8")  # 仅 model，无 batch_limit
    cfg = compile._load_config(str(root))
    assert cfg["model"] == "my-model"            # override
    assert cfg["compile_batch_limit"] == 10      # DEFAULT（残缺回落）
    assert cfg["stale_days_default"] == 90       # DEFAULT


def test_config_override_wins(tmp_path):
    """vault/config 显式值胜过 DEFAULTS。"""
    import compile
    root = tmp_path
    (root / "config").write_text("compile_batch_limit: 5\n", encoding="utf-8")
    cfg = compile._load_config(str(root))
    assert cfg["compile_batch_limit"] == 5
```

- [ ] **Step 2: 跑测试，期望失败**

Run: `python -m pytest tests/test_compile.py::test_config_partial_override_uses_defaults tests/test_compile.py::test_config_override_wins -v`
Expected: FAIL（`_CONFIG_DEFAULTS` 不存在 / `_load_config` 不合并）。

- [ ] **Step 3: 加 `_CONFIG_DEFAULTS` 并改 `_load_config` 合并**

在 `compile.py` 的 `PROTOCOL_DIR`/`TEMPLATES_DIR` 常量附近加：
```python
# config DEFAULTS（partial override 的基底；vault/config 覆盖之）。
# model / api_endpoint 无默认（agent / env 注入），不在此。
_CONFIG_DEFAULTS = {
    "compile_batch_limit": 10,
    "stale_days_default": 90,
    "domain_overrides": {},
}
```

改 `_load_config`（Task 1 已把读路径改到 `<vault>/config`）末尾返回前合并：
```python
def _load_config(vault_root) -> dict:
    """读 <vault>/config（committed，partial override），无则 templates/config.example，
    合并到 _CONFIG_DEFAULTS 之上（残缺键回落默认）。"""
    root = Path(vault_root)
    cfg = root / "config"
    if not cfg.exists():
        cfg = TEMPLATES_DIR / "config.example"
    merged = dict(_CONFIG_DEFAULTS)
    if not cfg.exists():
        return merged
    overrides = {}
    for line in cfg.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(\S.*)?$", line)
        if not m:
            continue
        key, val = m.group(1), (m.group(2) or "").strip()
        val = val.split(" #")[0].rstrip()
        if re.fullmatch(r"\d+", val):
            val = int(val)
        overrides[key] = val
    merged.update(overrides)
    return merged
```

> 注：`plan_compile` 内 `batch_limit = _load_config(root).get("compile_batch_limit", 10)` 的 `.get(..., 10)` 现冗余（DEFAULTS 已给）但无害，保留。

- [ ] **Step 4: 跑测试，期望通过**

Run: `python -m pytest tests/test_compile.py -q`
Expected: `107 passed`（Task 2 后 105 + 新 2）。

- [ ] **Step 5: 提交**

```bash
git add .claude/skills/llm-wiki/engine/compile.py tests/test_compile.py
git commit -m "feat: config DEFAULTS + partial override（残缺键回落默认，§3/#3）"
```

---

## Task 5: bootstrap 命令（新建空 vault）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py`
- Test: `tests/test_compile.py`

**Interfaces:**
- Produces: `bootstrap_vault(new_vault_path) -> dict`；CLI `--bootstrap <path>`。

- [ ] **Step 1: 写失败测试（追加到 tests/test_compile.py）**

```python
def test_bootstrap_creates_skeleton(tmp_path):
    import compile
    new_vault = tmp_path / "newvault"
    result = compile.bootstrap_vault(str(new_vault))
    assert result == {"bootstrapped": str(new_vault)}
    # raw 5 目录
    for t in ("web", "paper", "code", "chat", "video"):
        assert (new_vault / "raw" / t).is_dir()
    # wiki 8 目录 + 空 INDEX/log
    for d in ("concepts", "entities", "sources", "topics", "comparisons",
              "howtos", "decisions", "queries"):
        assert (new_vault / "wiki" / d).is_dir()
    assert (new_vault / "wiki" / "INDEX.md").exists()
    assert (new_vault / "wiki" / "log.md").exists()
    # manifest 空 + 当前 protocol_version 元数据（{} 无条目，protocol_stale 不报）
    assert compile.load_manifest(str(new_vault)) == {}
    # config 来自 templates seed
    assert (new_vault / "config").exists()
    # .gitignore 含瞬态
    gi = (new_vault / ".gitignore").read_text(encoding="utf-8")
    assert ".session/" in gi and ".staging/" in gi and ".cache/" in gi
    # git init
    assert (new_vault / ".git").is_dir()
```

- [ ] **Step 2: 跑测试，期望失败**

Run: `python -m pytest tests/test_compile.py::test_bootstrap_creates_skeleton -v`
Expected: FAIL（`bootstrap_vault` 未定义）。

- [ ] **Step 3: 实现 `bootstrap_vault`**

在 `compile.py` 的 `rename_card` 之后、`recover` 之前（或 F7 之后）加：

```python
def bootstrap_vault(new_vault_path) -> dict:
    """新建空 vault（§6 bootstrap 动词）：目录骨架 + 空 INDEX/log + 空 manifest +
    从 templates seed 的 config + .gitignore（瞬态）+ git init。
    不调 LLM；确定性。返回 {"bootstrapped": <path>}。"""
    root = Path(new_vault_path)
    if root.exists() and any(root.iterdir()):
        print(f"目标非空：{root}（bootstrap 仅建空 vault，中止）")
        return {"bootstrapped": ""}
    # raw 5 目录（video 占位，命名单数统一）
    for t in ("web", "paper", "code", "chat", "video"):
        (root / "raw" / t).mkdir(parents=True, exist_ok=True)
    # wiki 8 type 目录
    for _type, dn in _INDEX_TYPE_ORDER:
        (root / "wiki" / dn).mkdir(parents=True, exist_ok=True)
    # 空 INDEX.md / log.md
    (root / "wiki" / "INDEX.md").write_text("# INDEX\n", encoding="utf-8")
    (root / "wiki" / "log.md").write_text("# log\n", encoding="utf-8")
    # 空 manifest（无条目；protocol_stale 只扫 wiki 卡，空库不报）
    _write_manifest(root, {})
    # config 从 templates seed（若模板在）
    cfg_src = TEMPLATES_DIR / "config.example"
    if cfg_src.exists():
        (root / "config").write_text(cfg_src.read_text(encoding="utf-8"), encoding="utf-8")
    # .gitignore：瞬态（vault 根 dot-dirs）+ .search/
    (root / ".gitignore").write_text(
        ".session/\n.staging/\n.cache/\n.search/\n", encoding="utf-8")
    # git init（独立 repo，对齐 v1.6 §4.4）
    import subprocess
    try:
        subprocess.run(["git", "init", str(root)], check=True,
                       capture_output=True)
    except (FileNotFoundError, subprocess.CalledProcessError) as e:
        print(f"warning: git init 失败（{e}），目录骨架已建，请手工 git init。")
    print(f"bootstrap 完成：{root}（空 vault，含 raw/wiki 骨架 + config + .gitignore + git init）。")
    return {"bootstrapped": str(root)}
```

- [ ] **Step 4: CLI 加 `--bootstrap`**

`_parse_argv` 已把未知 `--xxx` 入 flags、位置参数入 positionals，无需改。`main` 在 `--archive` 分支之前加：
```python
    if "--bootstrap" in flags:
        if not positionals:
            print("--bootstrap 需要一个 <new-vault-path> 参数。")
            print(_USAGE)
            return 1
        result = bootstrap_vault(positionals[-1])
        return 0 if result["bootstrapped"] else 1
```

更新 `_USAGE` 字符串加一行：
```
  --bootstrap <new-vault-path>  新建空 vault（目录骨架 + 空 INDEX/log/manifest + config + .gitignore + git init）
```

- [ ] **Step 5: 跑测试，期望通过**

Run: `python -m pytest tests/test_compile.py -q`
Expected: `108 passed`（+ 新 1）。

- [ ] **Step 6: 提交**

```bash
git add .claude/skills/llm-wiki/engine/compile.py tests/test_compile.py
git commit -m "feat: compile.py --bootstrap——新建空 vault 脚手架（§6）"
```

---

## Task 6: manifest 迁移命令（backfill protocol_version）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py`
- Test: `tests/test_compile.py`

**Interfaces:**
- Produces: `migrate_protocol_version(vault_root) -> dict`；CLI `--migrate-protocol-version`。

- [ ] **Step 1: 写失败测试（追加到 tests/test_compile.py）**

```python
def test_migrate_protocol_version_backfills(tmp_path):
    """既有 manifest 条目无 protocol_version → 迁移补当前。"""
    import compile
    root = tmp_path
    (root / "wiki" / "concepts").mkdir(parents=True)
    (root / "wiki" / "concepts" / "a.md").write_text(
        "---\nid: a\ntype: concept\ntitle: A\nsummary: s\naliases: []\n"
        "tags: [domain/x]\nstatus: stable\nconfidence: high\n"
        "created: 2026-07-18\nupdated: 2026-07-18\nhash: h\n---\n# A\nbody\n",
        encoding="utf-8")
    compile._write_manifest(root, {"a": {"type": "concept", "content_hash": "x"}})  # 无 protocol_version
    result = compile.migrate_protocol_version(str(root))
    assert result == {"migrated": ["a"]}
    man = compile.load_manifest(root)
    assert man["a"]["protocol_version"] == compile.compute_protocol_version()
    # 幂等：再跑无变更
    assert compile.migrate_protocol_version(str(root)) == {"migrated": []}
```

- [ ] **Step 2: 跑测试，期望失败**

Run: `python -m pytest tests/test_compile.py::test_migrate_protocol_version_backfills -v`
Expected: FAIL（`migrate_protocol_version` 未定义）。

- [ ] **Step 3: 实现 `migrate_protocol_version`**

在 `compile.py` 的 `bootstrap_vault` 之后加：

```python
def migrate_protocol_version(vault_root) -> dict:
    """一次性迁移：给所有缺 protocol_version 的 manifest 条目补当前值（§9.4 迁移）。
    已有值的条目不动（幂等）。返回 {"migrated": [slug]}（实际补写的）。"""
    root = Path(vault_root)
    manifest = load_manifest(root)
    current = compute_protocol_version()
    migrated = []
    for slug, entry in manifest.items():
        if isinstance(entry, dict) and "protocol_version" not in entry:
            entry["protocol_version"] = current
            migrated.append(slug)
    if migrated:
        _write_manifest(root, manifest)
    print(f"迁移：{len(migrated)} 条目补 protocol_version（{', '.join(migrated) or '无'}）。")
    return {"migrated": migrated}
```

- [ ] **Step 4: CLI 加 `--migrate-protocol-version`**

`main` 在 `--bootstrap` 分支之后加：
```python
    if "--migrate-protocol-version" in flags:
        result = migrate_protocol_version(vault_root)
        return 0
```

更新 `_USAGE` 加一行：
```
  --migrate-protocol-version [vault]  一次性给缺 protocol_version 的 manifest 条目补当前值
```

- [ ] **Step 5: 跑测试，期望通过**

Run: `python -m pytest tests/test_compile.py -q`
Expected: `109 passed`（+ 新 1）。

- [ ] **Step 6: 提交**

```bash
git add .claude/skills/llm-wiki/engine/compile.py tests/test_compile.py
git commit -m "feat: compile.py --migrate-protocol-version——迁移期 backfill"
```

---

## Task 7: SKILL.md + refs/（5 动词入口 + cwd 契约）

**Files:**
- Create: `.claude/skills/llm-wiki/SKILL.md`
- Create: `.claude/skills/llm-wiki/refs/{bootstrap,ingest,lint,curate,query}.md`

**Interfaces:**
- Consumes: engine CLI（Task 1-6 已就位的 `--plan/--commit/--sync/--archive/--restore/--rename/--recover/--bootstrap/--migrate-protocol-version`、`lint.py`）+ `protocol/{AGENTS,SCHEMA}.md`。

- [ ] **Step 1: 写 `SKILL.md`（精简入口，<120 行）**

```markdown
---
name: llm-wiki
description: 运维 my-llm-wiki 知识库 vault——bootstrap/ingest/lint/curate/query。经 engine 脚本操作指定 vault；协议与卡片契约见 protocol/。
---

# llm-wiki Skill

运维 my-llm-wiki 知识库（vault）。5 个动词 × 显式 `<vault>` 路径。**cwd 始终 = 产品 repo 根，绝不 cd 进 vault**（LEARNINGS L10）。

## 何时用

操作一个 llm-wiki vault 时（编译、体检、归档/改名/恢复、检索、建库）。

## cwd 契约（硬约束）

- 所有 engine 调用 cwd = 产品 repo 根；**不 cd 进 vault**；vault 由位置参数给。
- 编辑卡用绝对 / repo 相对路径（Edit/Write 工具收绝对路径）。

## 5 动词分发表

| 动词 | 何时用 | 调 engine（cwd=repo 根） | 看 ref |
|------|--------|--------------------------|--------|
| `bootstrap <new-path>` | 新建空 vault | `python .claude/skills/llm-wiki/engine/compile.py --bootstrap <new-path>` | refs/bootstrap.md |
| `ingest <vault>` | 吃新/改源（四段编译） | `compile.py --plan`→agent 编卡→journal→`--commit <sid>` | refs/ingest.md |
| `lint <vault>` | 体检（含 protocol_stale 待重编清单） | `python .claude/skills/llm-wiki/engine/lint.py <vault>` | refs/lint.md |
| `curate <vault>` | 归档/恢复/改名/崩溃恢复/手工卡入册 | `compile.py --archive/--restore/--rename/--recover/--sync` | refs/curate.md |
| `query <vault>` | Tier 0 检索（只读 INDEX 沿双链） | （只读 wiki/INDEX.md） | refs/query.md |

## 指针（指向，不复制）

- 编译协议（四段、选卡、confidence）：`protocol/AGENTS.md`
- 卡片契约（8 type、字段、slug 规则）：`protocol/SCHEMA.md`
- engine 胶水：`engine/compile.py`、`engine/lint.py`

## 协议变更后

改了 `protocol/AGENTS.md` 或 `protocol/SCHEMA.md` → 对各 vault 跑 `lint`，看 `protocol_stale` 出的「待重编清单」→ 重编（ingest）→ 提交卡刷新 protocol_version、掉出清单。详见 refs/ingest.md 末「协议变更」。
```

- [ ] **Step 2: 写 `refs/bootstrap.md`**

```markdown
# bootstrap：新建空 vault

`python .claude/skills/llm-wiki/engine/compile.py --bootstrap <new-vault-path>`（cwd=repo 根）

产出：`raw/{web,paper,code,chat,video}/` + `wiki/{8 types}/` + 空 `INDEX.md`/`log.md` + 空 manifest + 从 templates seed 的 `config` + `.gitignore`（`.session/.staging/.cache/.search/`）+ `git init`。

随后把新 vault 加进产品 repo 根 `.gitignore`（独立 git repo，对齐 v1.6 §4.4），如 `echo /new-vault/ >> .gitignore`。
```

- [ ] **Step 3: 写 `refs/ingest.md`**

```markdown
# ingest：吃新/改源（四段编译）

目标 vault `<vault>`。cwd=repo 根。

1. 接 raw：异构来源先按 `protocol/adapters/<type>.md` 契约转成 `<vault>/raw/<type>/<id>.md`。
2. `python .claude/skills/llm-wiki/engine/compile.py --plan <vault>` → 算 sha256+adapter_version，输出待编译清单（未变跳过；alias 冲突前置；batch/journal 残留检测）。
3. **按 `protocol/AGENTS.md` 四段 ② 编卡**：写 1 主卡 + 更新 5-15 关联卡到 `<vault>/.staging/<slug>.md`；每写/改一张 append 一行到 `<vault>/.session/<sid>.jsonl`（字段见 AGENTS §1③）；confidence 按 AGENTS §4。
4. `python .claude/skills/llm-wiki/engine/compile.py --commit <sid> <vault>` → 原子落盘 + 更新 manifest/INDEX/log + 清空 journal。提交卡写当前 protocol_version。

## 协议变更后的重编

改了 `protocol/` 后，`lint <vault>` 的 `protocol_stale` 列出落后卡 → 对这些卡重跑 ingest（plan 会因 protocol 变 → adapter/内容判定而标 to_compile，或手动重写 staging + commit）→ 提交后其 protocol_version 刷新、掉出清单。
```

- [ ] **Step 4: 写 `refs/lint.md`**

```markdown
# lint：体检

`python .claude/skills/llm-wiki/engine/lint.py <vault>`（cwd=repo 根）→ 17 rule 结构层报告（不阻断）。

含 `protocol_stale`（protocol_version ≠ 当前的卡 = 待重编清单）、orphan/broken_link/missing_frontmatter/stale/manifest 双向同步/raw_lost 等。语义层（术语归一/tag 合并/语义近重复/stale 复查）由 agent 按 `protocol/AGENTS.md` §6 周期性跑。

刷 topic 前两区：`lint.py --refresh-topics <vault>`。
```

- [ ] **Step 5: 写 `refs/curate.md`**

```markdown
# curate：库运维族（cwd=repo 根）

- **手工卡入册**：`compile.py --sync <vault>`（新 wiki 卡注册进 manifest，origin=manual）。
- **归档**（raw 全源失联的单源卡）：`compile.py --archive <vault>`（dry-run）/ `--archive --apply <vault>`。
- **恢复**：`compile.py --restore <slug> <vault>`。
- **改名**：`compile.py --rename <old> <new> <vault>`（迁移 manifest + 全库替换双链 + 旧 slug 入 aliases）。
- **崩溃恢复**：`compile.py --recover <vault>`（收敛 manifest 到与磁盘一致态 + 清 staging/journal）。
- **协议迁移**：`compile.py --migrate-protocol-version <vault>`（给缺 protocol_version 的条目补当前）。

均不走 staging/journal（运维向，直接操作文件系统 + manifest）。
```

- [ ] **Step 6: 写 `refs/query.md`**

```markdown
# query：Tier 0 检索（只读）

读 `<vault>/wiki/INDEX.md`（每条内联 summary）→ 沿 `[[slug]]` 双链精读（甜点区规模内无需向量，spec §1.2）。

不改 vault。语义路由 / 向量 Tier 1+ 属未来（spec §8.2，触发条件未达）。
```

- [ ] **Step 7: 提交**

```bash
git add .claude/skills/llm-wiki/SKILL.md .claude/skills/llm-wiki/refs/
git commit -m "feat: SKILL.md + refs/——5 动词入口 + cwd 契约 + 指针"
```

---

## Task 8: vault 重对齐 + manifest 迁移（真知识库）

**Files:**
- Delete: `vault/.scripts/`（残留）、`vault/CLAUDE.md`、`vault/AGENTS.md`（Task 1 已 mv，此处清残留确认）、`vault/wiki/SCHEMA.md`（已 mv）
- Move: `vault/.scripts/config` → `vault/config`（若存在；gitignored 运行期文件）
- Modify: `vault/.gitignore`
- Run: `--migrate-protocol-version vault`

**Interfaces:** 无新接口；操作真 vault 实例。

> **双仓注意**：`vault/` 是独立 git repo。本任务的删除 / 移动在 vault repo 内提交（`git -C vault ...`），不进产品 repo。产品 repo 仅记 `.gitignore`（已忽略 `/vault/`）。

- [ ] **Step 1: 删 vault 内业务 md/py 残留**

```bash
# vault/.scripts/ 整体删（.py 已 mv 走；剩 adapters/ 已 mv、config/.session/.staging/.cache 处理如下）
ls vault/.scripts/ 2>/dev/null   # 看残留
```
残留可能有：`config`（运行期）、`.session/`、`.staging/`、`.cache/`、`__pycache__/`、`.pytest_cache/`、`requirements-dev.txt`。

```bash
# config 迁到 vault 根（committed）
[ -f vault/.scripts/config ] && mv vault/.scripts/config vault/config || \
  cp .claude/skills/llm-wiki/templates/config.example vault/config
# 瞬态直接删（gitignored，重建即可）
rm -rf vault/.scripts/.session vault/.scripts/.staging vault/.scripts/.cache \
       vault/.scripts/__pycache__ vault/.scripts/.pytest_cache
# requirements-dev.txt 迁产品 repo（dev 依赖属产品 repo）
[ -f vault/.scripts/requirements-dev.txt ] && mv vault/.scripts/requirements-dev.txt tests/requirements-dev.txt
# .scripts/ 整体删
rm -rf vault/.scripts
# 业务 md（Task 1 已 mv AGENTS.md / wiki/SCHEMA.md，此处删 vault/CLAUDE.md）
rm -f vault/CLAUDE.md
```

- [ ] **Step 2: 更新 `vault/.gitignore`**

改为（瞬态 vault 根 dot-dirs + .search/；**不再含 config**；删 `.scripts/...` 旧项）：
```
.session/
.staging/
.cache/
.search/
```

- [ ] **Step 3: 迁移 manifest protocol_version**

```bash
python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version vault
```
Expected: 打印「迁移：N 条目补 protocol_version」。N = vault 现有卡数。

- [ ] **Step 4: lint 验证，期望 0 缺陷**

```bash
python .claude/skills/llm-wiki/engine/lint.py vault
```
Expected: `protocol_stale` 0 条（迁移后全 = 当前）；其余 rule 与重构前一致（0 stale、0 断链……）。若 `protocol_stale` 有残留 → 重跑 Step 3 确认幂等已补。

- [ ] **Step 5: vault repo 提交**

```bash
git -C vault add -A
git -C vault status   # 确认：删 .scripts/、删 CLAUDE.md、加 config、改 .gitignore、manifest 改
git -C vault commit -m "refactor: vault 重对齐纯内容——删 .scripts/CLAUDE.md，config committed，manifest 迁 protocol_version"
```

- [ ] **Step 6: 产品 repo 提交（tests/requirements-dev.txt 若迁了）**

```bash
[ -f tests/requirements-dev.txt ] && git add tests/requirements-dev.txt
git commit -m "chore: 迁 requirements-dev.txt 到 tests/（随 engine 搬家）" 2>/dev/null || echo "无产品 repo 改动"
```

---

## Task 9: vault-test 重对齐 + seeding backfill

**Files:**
- Delete: `vault-test/.scripts/`（adapters/ + config.example 已被 Task 1 搬？——否，Task 1 只搬 vault/.scripts；vault-test/.scripts 独立处理）
- Modify: `docs/guides/phase-iii-test/setup_seed.py`
- Run: `--migrate-protocol-version vault-test`

**Interfaces:** 无新接口。

> vault-test 现状：`.scripts/` 只含 `adapters/`+`config.example`（无 .py）。重构后 vault-test 应为纯内容（与 vault 同构），删 `.scripts/`。

- [ ] **Step 1: 删 vault-test/.scripts**

```bash
rm -rf vault-test/.scripts
```
> vault-test 的 manifest（`.compile-manifest.json`）由 setup_seed.py 生成；下面让 seeding 写 protocol_version。

- [ ] **Step 2: 改 `setup_seed.py` backfill protocol_version**

读 `docs/guides/phase-iii-test/setup_seed.py`，在它写 manifest 的位置（生成 `.compile-manifest.json` 处），给每个条目加 `"protocol_version"`。最简：seeding 后调 engine 迁移：

在 setup_seed.py 末尾（seed 完成后）加：
```python
    # 重构后：迁移 protocol_version（engine 现住 .claude/skills/llm-wiki/engine/）
    import subprocess
    subprocess.run(
        ["python", ".claude/skills/llm-wiki/engine/compile.py",
         "--migrate-protocol-version", str(vault_test_root)],
        check=True)
```
> 若 setup_seed.py 直接构造 manifest dict，则改成给每条目加 `"protocol_version": <当前>`——但需 import engine 的 `compute_protocol_version`。优先用子进程调 `--migrate-protocol-version`（解耦、无需改 import）。

- [ ] **Step 3: 重建 vault-test + 迁移 + lint**

```bash
python docs/guides/phase-iii-test/setup_seed.py   # 重建（含 backfill）
python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version vault-test
python .claude/skills/llm-wiki/engine/lint.py vault-test
```
Expected: lint `protocol_stale` 0；其余缺陷与重构前可接受基线一致。

- [ ] **Step 4: vault-test repo + 产品 repo 提交**

```bash
git -C vault-test add -A
git -C vault-test commit -m "refactor: vault-test 重对齐纯内容（删 .scripts），manifest 迁 protocol_version"
git add docs/guides/phase-iii-test/setup_seed.py
git commit -m "chore: setup_seed.py 调 --migrate-protocol-version backfill"
```

---

## Task 10: 文档交叉引用更新

**Files:**
- Modify: `CLAUDE.md`（根）
- Modify: `.claude/skills/llm-wiki/protocol/AGENTS.md`
- Modify: `docs/superpowers/specs/2026-07-12-llm-wiki-design.md`（v1.6，标注受影响）
- Modify: `docs/guides/phase-iii-e2e-test-manual.md`
- Modify: `docs/LEARNINGS.md`

- [ ] **Step 1: 根 `CLAUDE.md`——删 vault 语境段、指向 Skill**

把根 `CLAUDE.md` 中「两个 CLAUDE.md、两个语境」段（描述 vault/CLAUDE.md 叠加）改为：vault 不再带治理文件，KB 管理经 `.claude/skills/llm-wiki/` Skill；当前状态段补「Skill/vault 解耦已完成，详见 [重构 spec](docs/superpowers/specs/2026-07-18-skill-vault-decouple-design.md)」。

具体：定位「## 开发约定」下「**两个 CLAUDE.md、两个语境**」bullet，替换为：
```markdown
- **Skill / vault 解耦**：KB 管理能力（engine + 协议）在产品 repo `.claude/skills/llm-wiki/`（单一 Skill，5 动词入口）；vault 是纯内容（raw/wiki/manifest/config），无治理 md。进 vault 子目录操作时，agent 靠已加载的 Skill（非 vault 内 CLAUDE.md）拿上下文。详见 [重构 spec](docs/superpowers/specs/2026-07-18-skill-vault-decouple-design.md)。
```

- [ ] **Step 2: `protocol/AGENTS.md`——更新调用入口**

`AGENTS.md` 中所有 `python .scripts/compile.py ...` → `python .claude/skills/llm-wiki/engine/compile.py ... <vault>`（cwd=repo 根）；`.scripts/.session`→`.session`、`.scripts/.staging`→`.staging`、`.scripts/adapters`→指 protocol/adapters。manifest 结构描述加 `protocol_version` 字段。

```bash
grep -n "\.scripts" .claude/skills/llm-wiki/protocol/AGENTS.md
```
逐处改。

- [ ] **Step 3: spec v1.6 标注受影响**

`docs/superpowers/specs/2026-07-12-llm-wiki-design.md` 顶部加一行：
```markdown
> **⚠ 架构变更**：本文 §3#9 / §4.1 / §4.3 / §4.4 / §6（manifest 加 protocol_version）/ §7（lint 16→17）/ §9 / 附录 C7 已被 [Skill/vault 解耦重构 spec v1.1](2026-07-18-skill-vault-decouple-design.md) 取代——引擎与协议搬入 `.claude/skills/llm-wiki/`，vault 退化纯内容。领域设计章节不变。
```

- [ ] **Step 4: E2E 手册更新调用路径**

`docs/guides/phase-iii-e2e-test-manual.md` 中所有 `python vault/.scripts/compile.py … vault-test` → `python .claude/skills/llm-wiki/engine/compile.py … vault-test`；`lint.py` 同理；`.scripts/.session`→`.session`。

```bash
grep -n "vault/\.scripts" docs/guides/phase-iii-e2e-test-manual.md
```
逐处改。

- [ ] **Step 5: LEARNINGS 记搬迁踩坑**

`docs/LEARNINGS.md` 加一条（L17）：
```markdown
## L17 — Skill/vault 解耦搬迁（2026-07-18）
**坑**：engine 搬出 vault 后，路径解析必须分三类——① compile.py 自身靠 cwd（repo 根）；② protocol 靠 `Path(__file__)` 自定位（cwd 无关）；③ vault 内容靠位置参数。混用则 Windows 下 cwd 漂移即崩。**测试 fixture 里的 `.scripts/` 路径要同步改**（_staging_hash 等），否则 130 测试因路径找不到而误红。
```

- [ ] **Step 6: 全库 grep 验证无残留旧路径**

```bash
grep -rn "vault/\.scripts" docs/ .claude/ tests/ CLAUDE.md 2>/dev/null
grep -rn "\.scripts/" .claude/skills/llm-wiki/ 2>/dev/null
```
Expected: 0 命中（或仅 LEARNINGS L17 / spec 中作为「历史描述」的合理引用）。

- [ ] **Step 7: 提交**

```bash
git add CLAUDE.md .claude/skills/llm-wiki/protocol/AGENTS.md \
        docs/superpowers/specs/2026-07-12-llm-wiki-design.md \
        docs/guides/phase-iii-e2e-test-manual.md docs/LEARNINGS.md
git commit -m "docs: Skill/vault 解耦——CLAUDE.md/AGENTS/spec/E2E 手册/LEARNINGS 交叉引用更新"
```

---

## Task 11: 端到端验收

**Files:** 无（验收 only）。

- [ ] **Step 1: 全量 pytest**

```bash
python -m pytest tests/ -q
```
Expected: 全 passed（compile + lint 含新规则；~109+30 ≈ 109 compile 含 bootstrap/migrate/config/protocol_version + 30 lint）。

- [ ] **Step 2: 真 vault lint 0 缺陷**

```bash
python .claude/skills/llm-wiki/engine/lint.py vault
```
Expected: 与重构前基线一致（0 stale / 0 断链 / protocol_stale 0）。

- [ ] **Step 3: bootstrap 新测试 vault + 全动词流转**

```bash
python .claude/skills/llm-wiki/engine/compile.py --bootstrap /tmp/accept-vault
# 放一篇 raw，按 refs/ingest.md 四段：--plan → agent 编卡 → journal → --commit
python .claude/skills/llm-wiki/engine/compile.py --plan /tmp/accept-vault
# ... agent 编卡 + append journal ...
python .claude/skills/llm-wiki/engine/compile.py --commit acc1 /tmp/accept-vault
python .claude/skills/llm-wiki/engine/lint.py /tmp/accept-vault
```
Expected: commit 成功、manifest 条目含 protocol_version、lint 无 protocol_stale。

- [ ] **Step 4: 协议变更闭环验证**

```bash
# 改 protocol（加一行注释模拟变更）
echo "<!-- tweak -->" >> .claude/skills/llm-wiki/protocol/AGENTS.md
python .claude/skills/llm-wiki/engine/lint.py /tmp/accept-vault
```
Expected: `protocol_stale` 报 accept-vault 全部卡（protocol_version 现落后）。
```bash
# 重编一张（ingest）或 --migrate-protocol-version 接受新协议
python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version /tmp/accept-vault
python .claude/skills/llm-wiki/engine/lint.py /tmp/accept-vault
```
Expected: `protocol_stale` 清零。

- [ ] **Step 5: 清理 + 收尾提交**

```bash
rm -rf /tmp/accept-vault
# 还原 protocol 的测试性注释
git checkout .claude/skills/llm-wiki/protocol/AGENTS.md
```
> 若全流程无残留改动，本任务无新提交；任何验收期修复单独提交。

---

## Self-Review（plan 写完后自检）

**1. Spec coverage：**
- §2.1 范围内：engine+协议搬 Skill（T1）、vault 纯内容（T8/9）、5 动词入口（T7）、protocol_version（T2）、lint 16→17（T3）、130 pytest 迁 tests/（T1）✓
- #1 skill 落 `.claude/skills/`（T1 布局）✓ #2 cwd 契约 + `__file__`（T1 Step4-7 + T7 SKILL.md）✓ #3 config committed + partial override（T1 Step5 位置 + T4 DEFAULTS；committed 落 T8 Step1-2）✓ #4 protocol_version B（T2 计算+字段、T3 lint、T6 迁移）✓ #5 两层测试（T1 迁 unit、T8/9 保 vault-test E2E）✓ #6 bootstrap/瞬态/verb UX（T5 bootstrap、T1 Step6 瞬态、T7 verb 显式 vault）✓
- §7 delta 表逐行：compile/lint/test/adapters/config.example/AGENTS/SCHEMA/CLAUDE.md 删/瞬态/config committed/vault-test/文档（T1/T8/T9/T10）✓

**2. Placeholder scan：** 无 TBD/TODO；每步含具体命令或代码。setup_seed.py Step2 给了子进程方案 + 备选，非占位。

**3. Type consistency：** `compute_protocol_version()`、`PROTOCOL_DIR`、`TEMPLATES_DIR`、`_CONFIG_DEFAULTS`、`protocol_version`（manifest 键）、`protocol_stale`（rule 名）跨任务一致。`bootstrap_vault`/`migrate_protocol_version` 返回 dict 形态（`{"bootstrapped": ...}`/`{"migrated": [...]}`）定义处与测试断言一致。

**覆盖确认：** spec §9.4 提及的「lint informational 报 config 缺省键」未实施（spec §3 提及但 §8 lint 计 17 仅含 protocol_stale）——DEFAULTS 已满足「残缺不坏」的功能需求，该可见性规则记入 spec 附录 backlog，本计划不实施（与 spec v1.1 附录 backlog 一致）。
