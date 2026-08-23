# BL-54/55 raw tag 体系实施 Plan（BL-56 之后执行）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** raw 文件 frontmatter 建立双轴 tag（路径轴按形态分档 + 语义轴 = source 卡投影纯镜像），统一盖章进 `--commit`/`--sync-raw-tags`，lint +4 rule 保障不变式，CSS 白名单压制假 tag，两 vault 存量回填。

**Architecture:** engine 单一盖章函数 `stamp_raw_tags`（commit 开头与独立 CLI 共用，先盖章后算 sha）；投影判据 manifest `type=source`；lint 从 compile import 同一推导/投影函数（单一真相源，BL-52 先例方向）；协议文本内联双根 charter。

**Tech Stack:** Python stdlib（engine 零第三方依赖铁律不变）；pytest（基线 282 passed + 5 skipped → **289**，本 plan 新增 7 测）；bash 路径正斜杠。

**Spec:** [2026-08-21-bl54-55-raw-tag-namespace-design.md](../specs/2026-08-21-bl54-55-raw-tag-namespace-design.md) v1.1（§5 机制 / §6 CSS / §7 lint / §8 回填 / §9 触点）。

**前置:** BL-56 批已收口（两 vault tags 已 `wiki/`、lint 双 0）——本 plan 全部以 `wiki/` 前缀为前提。

## Global Constraints

- engine 调用：`python .claude/skills/llm-wiki/engine/compile.py <flag>… <vault>`（cwd=repo 根）；pytest：`.venv/Scripts/python.exe -m pytest -q`。
- TDD 纪律：每 task 先 RED（跑测确认失败）再 GREEN；测试文件新建 `tests/test_raw_tags.py` + `tests/test_lint.py` 追加。
- Skill 文档自闭环：SCHEMA/AGENTS/refs 变更内容全部内联，`grep -rn "docs/\|spec §\|BL-5" .claude/skills/llm-wiki/` 不新增命中（engine 注释例外）。
- 协议文本变更触 pv → Task 9 统一 force migrate 两 vault。
- vault/vault-test 独立 git 仓库，Task 9 各自提交；产品 repo 每 task commit。
- lint rule 总数 23→27（refs/lint.md 与 CLAUDE.md「23 rule」表述同步为 27；pytest 基线行收口时更新）。
- **形态判据裁决（审查 I6）**：`raw/<type>/<X>/index.md`（深度 1）**一律按 id 目录式仅 type 轴**——「浅树两轴」与 id 目录式同形不可辨，判据作废（spec §5.2/§7 已随本 plan 勘误）；两 vault 现实数据无浅树实例。
- **Task 8 与 Task 9 相互独立**（审查 M11）：DOM 实证降级（snippet 不上）不阻塞 Task 9 回填——只是少一个 snippet 文件与 .gitignore 行。

---

### Task 1: 纯函数——sanitize + 路径轴形态分档（TDD）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py`（新代码块插在 `_derive_sources_fields` 之后、`load_manifest` 之前）
- Test: `tests/test_raw_tags.py`（新建）

**Interfaces（Produces，后续 task 依赖）:**
- `_sanitize_tag_segment(seg: str) -> str`（空段 raise ValueError）
- `_path_axes_for_raw(rel_posix: str) -> list[str]`（形态非法 raise ValueError）

- [ ] **Step 1: 写失败测试（新建 tests/test_raw_tags.py）**

```python
"""BL-54/55 raw tag 体系单测：sanitize/形态分档/投影/盖章幂等/commit 时序/lint 四 rule。"""
import sys, json
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".claude/skills/llm-wiki/engine"))
from compile import (_sanitize_tag_segment, _path_axes_for_raw)


def test_sanitize_basic_and_edges():
    assert _sanitize_tag_segment("AI_智能体") == "AI_智能体"
    assert _sanitize_tag_segment("a b") == "a_b"          # 半角空格→_
    assert _sanitize_tag_segment("a　b") == "a_b"          # 全角空格→_
    assert _sanitize_tag_segment("理论：RAG") == "理论_RAG"  # 全角冒号→_
    assert _sanitize_tag_segment("a(b)") == "ab"          # 非法字符删除
    with pytest.raises(ValueError):
        _sanitize_tag_segment("（）")                       # 全非法→空→fail loud


def test_path_axes_three_forms():
    assert _path_axes_for_raw("raw/web/来源甲/AI_专题/某文/index.md") == \
        ["raw/type/web", "raw/src/来源甲", "raw/topic/AI_专题"]       # 语义树（dirs≥2）
    assert _path_axes_for_raw("raw/web/来源甲/index.md") == \
        ["raw/type/web"]                                              # 深度1=id 形，仅 type
    assert _path_axes_for_raw("raw/doc/some-id/index.md") == ["raw/type/doc"]
    assert _path_axes_for_raw("raw/web/flat1.md") == ["raw/type/web"]  # 扁平
    assert _path_axes_for_raw("raw/web/my src/T/index.md") == \
        ["raw/type/web", "raw/src/my_src", "raw/topic/T"]              # sanitize 生效
    with pytest.raises(ValueError):
        _path_axes_for_raw("raw/foo.md")                              # 无 type 段
```

- [ ] **Step 2: RED 确认**

Run: `.venv/Scripts/python.exe -m pytest tests/test_raw_tags.py -q`
Expected: FAIL（ImportError: cannot import name '_sanitize_tag_segment'）

- [ ] **Step 3: 实现（compile.py `_derive_sources_fields` 后插入）**

```python
# ---------------------------------------------------------------------------
# BL-54/55：raw tag 统一盖章（路径轴 + 语义轴；--commit 开头与 --sync-raw-tags 共用）。
# 路径轴按落盘形态分档：语义树 raw/<type>/<src>/<topic>/…/index.md 三轴；
# id 目录式 raw/<type>/<id>/index.md 与扁平 raw/<type>/<id>.md 仅 type 轴。
# ---------------------------------------------------------------------------

_TAG_SEG_ILLEGAL = re.compile(r"[^0-9A-Za-z_一-鿿-]")


def _sanitize_tag_segment(seg: str) -> str:
    """raw tag 路径段 sanitize：空格/全角空格/全角冒号 → `_`，其余非法字符删除
    （白名单 = ASCII 字母数字/_-/ + CJK 基本区——é/①/全角数字等被删，存量段实测零触发）；
    结果为空 → ValueError（fail loud，该文件不落盘、由 lint 兜底）。"""
    out = seg.replace(" ", "_").replace("　", "_").replace("：", "_")
    out = _TAG_SEG_ILLEGAL.sub("", out)
    if not out:
        raise ValueError(f"raw tag 路径段 sanitize 后为空: {seg!r}")
    return out


def _path_axes_for_raw(rel_posix: str) -> list:
    """raw 落盘形态判定 + 路径轴推导（spec §5.2 分档）。rel_posix 形如
    raw/web/来源甲/AI_专题/某文/index.md。返回固定序 [type, src, topic]（按形态截取）。"""
    parts = rel_posix.split("/")
    if len(parts) < 3:
        raise ValueError(f"raw 路径形态非法（须 raw/<type>/…）: {rel_posix}")
    axes = [f"raw/type/{_sanitize_tag_segment(parts[1])}"]
    if parts[-1] == "index.md":
        dirs = parts[2:-1]                 # type 与 index.md 之间的目录段
        if len(dirs) >= 2:                 # ≥2 段 = 语义树；1 段 = id 目录式（仅 type）
            axes.append(f"raw/src/{_sanitize_tag_segment(dirs[0])}")
            axes.append(f"raw/topic/{_sanitize_tag_segment(dirs[1])}")
    return axes                             # 文件名非 index.md = 扁平，仅 type
```

- [ ] **Step 4: GREEN**

Run: `.venv/Scripts/python.exe -m pytest tests/test_raw_tags.py -q` → 2 passed。

- [ ] **Step 5: Commit**

```bash
git add .claude/skills/llm-wiki/engine/compile.py tests/test_raw_tags.py
git commit -m "feat(bl55): raw tag 路径轴——sanitize + 落盘形态分档推导（TDD）"
```

---

### Task 2: 纯函数——语义轴投影（TDD）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py`（紧接 Task 1 代码块）
- Test: `tests/test_raw_tags.py`（追加；含 vault fixture helper）

**Interfaces:**
- Consumes: `load_manifest` / `parse_card` / `_TYPE_TO_DIR`（compile 既有）
- Produces: `_semantic_axes_for_raws(vault_root) -> dict[str, list[str]]`（raw rel posix → 排序后语义 tag；键集 = 被 source 型锚定的 raw）

- [ ] **Step 1: vault fixture helper + 失败测试（追加进 tests/test_raw_tags.py）**

```python
from compile import _semantic_axes_for_raws, load_manifest


def _mk_raw_vault(tmp_path):
    """最小 vault：语义树/id/扁平三形态 raw + source 卡（锚定语义树）+ concept 卡
    （同锚一个 raw，验证 type=source 过滤）+ manifest。返回 (root, tree_raw_path)。"""
    root = tmp_path / "vault"
    tree_rel = "raw/web/来源甲/AI_专题/某文/index.md"
    (root / tree_rel).parent.mkdir(parents=True)
    (root / tree_rel).write_text("---\ntitle: 某文\n---\n\n# 某文\n\n正文\n", encoding="utf-8")
    (root / "raw/doc/some-id/index.md").parent.mkdir(parents=True)
    (root / "raw/doc/some-id/index.md").write_text("---\ntitle: d\n---\n# d\n", encoding="utf-8")
    (root / "raw/web/flat1.md").write_text("---\ntitle: f\n---\n# f\n", encoding="utf-8")
    for d, slug, ctype, tags, srcs in [
        ("sources", "mou-wen", "source",
         "[wiki/ai/agent, wiki/tooling/openclaw, wiki/source/blog]", [tree_rel]),
        ("concepts", "agent-loop", "concept", "[wiki/ai/agent]", [tree_rel]),
    ]:
        (root / "wiki" / d).mkdir(parents=True)
        (root / "wiki" / d / f"{slug}.md").write_text(
            f"---\nid: {slug}\ntype: {ctype}\ntitle: t\naliases: []\ntags: {tags}\n"
            f"status: stable\nconfidence: high\ncreated: 2026-08-23\nupdated: 2026-08-23\n"
            f"sources: [{', '.join(srcs)}]\n---\n\n## 摘要\nx\n", encoding="utf-8")
    manifest = {
        "mou-wen": {"type": "source", "origin": tree_rel,
                    "raw_hashes": {tree_rel: "deadbeef"}, "content_hash": "x"},
        "agent-loop": {"type": "concept", "origin": tree_rel,
                       "raw_hashes": {tree_rel: "deadbeef"}, "content_hash": "x"},
    }
    (root / ".compile-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return root, root / tree_rel


```

```python
def test_semantic_projection_filters_source_type_and_prefix(tmp_path):
    root, _ = _mk_raw_vault(tmp_path)
    sem = _semantic_axes_for_raws(root)
    # 仅 source 卡 tags 参与投影：剔除 wiki/source/blog；wiki/X→raw/X；
    # concept 卡 agent-loop 同锚该 raw 但 type≠source → 不参与（其 wiki/ai/agent 不重复引入）
    assert sem == {"raw/web/来源甲/AI_专题/某文/index.md": ["raw/ai/agent", "raw/tooling/openclaw"]}
```

- [ ] **Step 2: RED** → `.venv/Scripts/python.exe -m pytest tests/test_raw_tags.py -q` FAIL（ImportError `_semantic_axes_for_raws`）。

- [ ] **Step 3: 实现（紧接 Task 1 块）**

```python
def _fm_tags_list(fm) -> list:
    """frontmatter tags 字段 → list（str 单值容错）。"""
    tags = fm.get("tags", [])
    return [tags] if isinstance(tags, str) else list(tags or [])


def _anchored_raws_of_entry(entry) -> set:
    """manifest 条目锚定的 raw 集合（raw_hashes 键 + 非 manual origin）。"""
    raws = set(entry.get("raw_hashes", {}).keys())
    origin = entry.get("origin")
    if origin and origin != "manual":
        raws.add(origin)
    return raws


def _semantic_axes_for_raws(vault_root) -> dict:
    """语义轴投影（spec §5.3）：raw 语义 tag ≡ ∪(锚定该 raw 的 manifest type=source 卡
    frontmatter tags − wiki/source/* 项)，逐项 wiki/X→raw/X。
    判据钉死 type=source——concept 卡同样持有 raw_hashes，按「有 sources 即投影」会把
    概念 tags 全量灌进语义轴并随概念提取膨胀。返回 {raw rel posix: sorted(tags)}。"""
    root = Path(vault_root)
    manifest = load_manifest(root)
    out = {}
    for slug, entry in manifest.items():
        if not isinstance(entry, dict) or entry.get("type") != "source" or entry.get("archived"):
            continue
        card_p = root / "wiki" / _TYPE_TO_DIR["source"] / f"{slug}.md"
        if not card_p.exists():
            continue
        fm, _ = parse_card(str(card_p))
        mapped = {"raw/" + t[len("wiki/"):] for t in _fm_tags_list(fm)
                  if t.startswith("wiki/") and not t.startswith("wiki/source/")}
        if not mapped:
            continue
        for rel in _anchored_raws_of_entry(entry):
            out.setdefault(rel, set()).update(mapped)
    return {rel: sorted(tags) for rel, tags in out.items()}
```

- [ ] **Step 4: GREEN** → 全文件 passed。

- [ ] **Step 5: Commit** `git commit -m "feat(bl55): 语义轴投影——type=source 判据 + 前缀映射 + 并集（TDD）"`

---

### Task 3: 集成——stamp_raw_tags 统一盖章（TDD）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py`（紧接 Task 2 块）
- Test: `tests/test_raw_tags.py`（追加）

**Interfaces:**
- Produces: `stamp_raw_tags(vault_root) -> dict`，键 `stamped`（写盘文件数）/`touched_raws`/`hash_refreshed`；幂等（二跑 stamped=0）；自动 `_write_manifest`。

- [ ] **Step 1: 失败测试**

```python
from compile import stamp_raw_tags, compute_file_hash


def test_stamp_writes_axes_idempotent_and_refreshes_hash(tmp_path):
    root, tree = _mk_raw_vault(tmp_path)
    manifest_before = load_manifest(root)
    r1 = stamp_raw_tags(root)
    assert r1["stamped"] == 3                     # 三形态 raw 全盖章
    text = tree.read_text(encoding="utf-8")
    assert "tags: [raw/type/web, raw/src/来源甲, raw/topic/AI_专题, raw/ai/agent, raw/tooling/openclaw]" in text
    assert "tags: [raw/type/doc]" in (root / "raw/doc/some-id/index.md").read_text(encoding="utf-8")
    assert "tags: [raw/type/web]" in (root / "raw/web/flat1.md").read_text(encoding="utf-8")
    # 幂等：二跑零写盘、字节不动
    before_bytes = tree.read_bytes()
    r2 = stamp_raw_tags(root)
    assert r2["stamped"] == 0 and tree.read_bytes() == before_bytes
    # manifest hash 刷新：两条引用条目（source+concept）都更新为磁盘现值
    m = load_manifest(root)
    new_sha = compute_file_hash(tree)
    assert m["mou-wen"]["raw_hashes"]["raw/web/来源甲/AI_专题/某文/index.md"] == new_sha
    assert m["agent-loop"]["raw_hashes"]["raw/web/来源甲/AI_专题/某文/index.md"] == new_sha
    assert manifest_before["mou-wen"]["raw_hashes"]["raw/web/来源甲/AI_专题/某文/index.md"] == "deadbeef"
```

- [ ] **Step 2: RED** → FAIL（ImportError stamp_raw_tags）。

- [ ] **Step 3: 实现**

```python
def _stamp_raw_tags_text(text: str, tags_line: str):
    """frontmatter 内 tags 行写入（行级、EOL 保留——对齐 _append_related_line 口径）：
    已有顶格 tags: 行 → 原位替换；无 → 插在首行 --- 后；无 frontmatter → None（跳过，
    lint raw_tag_missing 兜底）。tags 行未变 → None（幂等零写盘）。返回新文本或 None。"""
    eol = "\r\n" if "\r\n" in text else "\n"
    norm = text.replace("\r\n", "\n")
    lines = norm.split("\n")
    if not lines or lines[0].strip() != "---":
        return None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            break
        if lines[i].startswith("tags:"):
            if lines[i] == tags_line:
                return None
            lines[i] = tags_line
            out = "\n".join(lines)
            return out.replace("\n", "\r\n") if eol == "\r\n" else out
    lines.insert(1, tags_line)
    out = "\n".join(lines)
    return out.replace("\n", "\r\n") if eol == "\r\n" else out


def stamp_raw_tags(vault_root) -> dict:
    """BL-54/55 统一盖章（--commit 开头与 --sync-raw-tags 共用；spec §5.2/§5.3/§8）：
    全 raw（跳 images）幂等盖「路径轴 + 语义轴」进 frontmatter tags 键（固定序
    type→src→topic→语义字典序，语义轴来自 _semantic_axes_for_raws 投影，纯镜像——
    手改会在下次盖章被洗掉）；与磁盘现值不同才写；触碰 raw 同步刷新 manifest **全部**
    引用条目（含 concept 条目）raw_hashes；有触碰才 _write_manifest。
    sanitize/形态异常逐文件 stderr 警告 + 跳过（不阻断 commit），lint 兜底。"""
    root = Path(vault_root)
    semantic = _semantic_axes_for_raws(root)
    manifest = load_manifest(root)
    touched = []
    raw_dir = root / "raw"
    if raw_dir.exists():
        for p in sorted(raw_dir.rglob("*.md")):
            if "images" in p.parts:
                continue
            rel = p.relative_to(root).as_posix()
            try:
                axes = _path_axes_for_raw(rel) + semantic.get(rel, [])
            except ValueError as e:
                print(f"warning: raw tag 盖章跳过（{e}）", file=sys.stderr)
                continue
            # byte-preserving（审查 I3）：read_text/write_text 经 universal newlines 会把
            # CRLF 翻 LF、Windows 写回再翻 CRLF（LF raw 被整文件行尾翻转）；bytes 往返 +
            # _stamp_raw_tags_text 内 EOL 检测才真正生效（_inject_source_links 同型先例）。
            text = p.read_bytes().decode("utf-8")
            new_text = _stamp_raw_tags_text(text, "tags: [" + ", ".join(axes) + "]")
            if new_text is not None:
                p.write_bytes(new_text.encode("utf-8"))
                touched.append(rel)
    refreshed = 0
    if touched:
        for rel in touched:
            new_sha = compute_file_hash(root / rel)
            for entry in manifest.values():
                if isinstance(entry, dict) and rel in entry.get("raw_hashes", {}):
                    entry["raw_hashes"][rel] = new_sha
                    refreshed += 1
        _write_manifest(root, manifest)
    return {"stamped": len(touched), "touched_raws": touched, "hash_refreshed": refreshed}
```

- [ ] **Step 4: GREEN** → passed。

  **崩窗口径（审查 I4）**：若盖章写盘后、manifest 刷新前中断，重跑 `--sync-raw-tags` 因幂等跳过（touched 空）**不收敛**——恢复 = `--rederive-raw-hashes`（按卡 sources 重算 manifest raw_hashes，既有命令）；lint `raw_hashes_stale` 报满即该窗口的信号。spec §11 已同步此口径。

- [ ] **Step 5: Commit** `git commit -m "feat(bl54-55): stamp_raw_tags 统一盖章——双轴写入/幂等/manifest hash 刷新（TDD）"`

---

### Task 4: commit 集成——盖章先于一切 sha 计算

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py`（commit_session 内，`manifest = load_manifest(root)` 行前插一行）
- Test: `tests/test_raw_tags.py`（追加）

- [ ] **Step 1: 失败测试**

```python
from compile import commit_session


def test_commit_stamps_raw_before_hashing(tmp_path):
    root, tree = _mk_raw_vault(tmp_path)
    # journal 一条 updated（staging=wiki 现值副本）驱动 commit 走完整流程
    (root / ".staging").mkdir()
    import shutil
    shutil.copy(root / "wiki/sources/mou-wen.md", root / ".staging/mou-wen.md")
    from compile import journal_append
    journal_append(root, "s1", "mou-wen", "updated")
    r = commit_session("s1", root)
    assert r["committed"] == ["mou-wen"] and not r["suspect"]
    # 盖章在 commit 内发生（raw 获得全轴 tags）且 manifest hash = 投影后字节
    assert "raw/topic/AI_专题" in tree.read_text(encoding="utf-8")
    m = load_manifest(root)
    assert m["mou-wen"]["raw_hashes"]["raw/web/来源甲/AI_专题/某文/index.md"] == compute_file_hash(tree)
```

- [ ] **Step 2: RED** → FAIL（raw 无 tags 行断言不过——commit 尚不盖章）。

- [ ] **Step 3: 实现（commit_session 内，`raw_lines` 空检查之后、`committed, skipped, suspect = [], [], []` 之前插入）**

```python
    # BL-54/55：统一盖章先于一切 sha 计算（log_raw_to_sha / raw_hashes / content_hash
    # 同读投影后字节——log 账本与 manifest 对同一 raw 记同一 sha）；盖章自管 manifest
    # hash 刷新与落盘，本函数后续 load_manifest 读到已收敛态。
    stamp_raw_tags(root)
```

- [ ] **Step 4: GREEN + 全量回归**

`.venv/Scripts/python.exe -m pytest -q` → 全部 passed（既有 commit 测试不受影响——测试 vault raw 本就无 tags 或无 raw）。

- [ ] **Step 5: Commit** `git commit -m "feat(bl54-55): commit 内嵌统一盖章——先盖章后算 sha（时序钉死）"`

---

### Task 5: CLI `--sync-raw-tags`

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py`（main() 加分支 + `_USAGE` 加行）
- Test: `tests/test_raw_tags.py`（追加）

- [ ] **Step 1: 失败测试**

```python
from compile import main


def test_cli_sync_raw_tags(tmp_path, capsys):
    root, _ = _mk_raw_vault(tmp_path)
    assert main(["--sync-raw-tags", str(root)]) == 0
    assert "盖章 3" in capsys.readouterr().out
    assert main(["--sync-raw-tags", str(root)]) == 0      # 幂等重跑
    assert "盖章 0" in capsys.readouterr().out
```

- [ ] **Step 2: RED** → FAIL（rc=1 走 _USAGE 分支）。

- [ ] **Step 3: 实现（main() 内 `--recover` 分支后插入；_USAGE 相应位置加行）**

```python
    if "--sync-raw-tags" in flags:
        result = stamp_raw_tags(vault_root)
        print(f"sync-raw-tags: 盖章 {result['stamped']} 篇 / manifest hash 刷新 "
              f"{result['hash_refreshed']} 条")
        return 0
```

_USAGE 加行（`--rederive-raw-hashes` 行后）：

```
  --sync-raw-tags [vault]    全 raw 统一盖章（路径轴+语义轴）+ manifest hash 刷新（幂等；存量回填/词表治理 resync/恢复三用）
```

- [ ] **Step 4: GREEN** → Commit `git commit -m "feat(bl55): --sync-raw-tags CLI（回填/治理/恢复三用）"`

---

### Task 6: lint 四新 rule（TDD）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/lint.py`（顶部 compile import 行追加两名 + 文末四 check + run_lint 注册）
- Test: `tests/test_raw_tags.py`（追加——复用 fixture 的四 rule 判别测；不触 test_lint.py，审查 M3）

**Interfaces:**
- Consumes: `_path_axes_for_raw` / `_semantic_axes_for_raws` / `_strip_fenced_blocks`（自 compile import——单一真相源，BL-52 方向先例）
- Produces: rule id `raw_tag_missing` / `raw_semantic_missing` / `mirror_drift` / `raw_prefix_collision`（均 warning）

- [ ] **Step 1: 失败测试（tests/test_raw_tags.py 追加）**

```python
from lint import run_lint


def _rules(root, only=None):
    fs = run_lint(str(root))
    return {f["rule"] for f in fs if only is None or f["rule"] in only}


def test_lint_four_raw_tag_rules(tmp_path):
    only = {"raw_tag_missing", "raw_semantic_missing", "mirror_drift", "raw_prefix_collision"}
    root, tree = _mk_raw_vault(tmp_path)
    # 初始（未盖章）：三 raw 缺路径轴 + 语义树 raw 缺语义轴
    assert _rules(root, only) == {"raw_tag_missing", "raw_semantic_missing"}
    stamp_raw_tags(root)                                     # 盖章后：四 rule 全清
    assert _rules(root, only) == set()
    # 手改语义轴（加一个投影外 tag）→ mirror_drift；语义轴全缺由 raw_semantic_missing 单报（drift 让位不双报）
    text = tree.read_text(encoding="utf-8").replace(
        "tags: [raw/type/web", "tags: [raw/evil/x, raw/type/web")
    tree.write_text(text, encoding="utf-8")
    assert _rules(root, only) == {"mirror_drift"}
    # 正文撞前缀 inline tag → raw_prefix_collision（fenced 内不算）
    (root / "raw/web/flat1.md").write_text(
        "---\ntags: [raw/type/web]\n---\n\n# f\n\n看 #raw/type/web 与 `#wiki/ai/x`\n"
        "\n```\n#raw/type/doc 字面量不计\n```\n", encoding="utf-8")
    stamp_raw_tags(root)                                     # 盖章幂等不洗正文
    assert "raw_prefix_collision" in _rules(root, only)
```

- [ ] **Step 2: RED** → FAIL（rule id 不存在，断言集合不等）。

- [ ] **Step 3: 实现（lint.py 文末追加 + run_lint 注册 + import 行补名）**

```python
def _fm_tags_set(fm) -> set:
    tags = fm.get("tags", [])
    return set([tags] if isinstance(tags, str) else (tags or []))


def _iter_raw_md(vault_root):
    """raw md 迭代（跳 images；raw_tag_missing 等共用；raw_unanchored 同型）。"""
    raw_dir = Path(vault_root) / "raw"
    if not raw_dir.exists():
        return
    for p in raw_dir.rglob("*.md"):
        if "images" in p.parts:
            continue
        yield p, p.relative_to(vault_root).as_posix()


def _check_raw_tag_missing(vault_root, findings):
    """raw_tag_missing：raw frontmatter 缺其形态应产出的路径轴（BL-55；spec §5.2 分档——
    语义树需三轴，id 目录式/扁平仅需 type）。新落盘未 commit 的 raw 窗口期会报
    （已知良性——SOP lint 验收在 commit 后）。"""
    for p, rel in _iter_raw_md(vault_root):
        try:
            expected = _path_axes_for_raw(rel)
        except ValueError:
            continue
        try:
            fm, _ = parse_card(str(p))
        except Exception:
            continue
        missing = [t for t in expected if t not in _fm_tags_set(fm)]
        if missing:
            findings.append({"rule": "raw_tag_missing", "slug": rel, "severity": "warning",
                             "msg": f"raw 缺路径轴 {', '.join(missing)}（compile --sync-raw-tags 盖章）"})


def _check_raw_semantic_missing(vault_root, findings):
    """raw_semantic_missing：被 source 型卡锚定的 raw 缺语义投影（BL-55；spec §5.3）。
    判据 = _semantic_axes_for_raws 键集（type=source 反查）——未编译 raw 零噪声。"""
    root = Path(vault_root)
    for rel, expected in sorted(_semantic_axes_for_raws(vault_root).items()):
        if not expected or not (root / rel).exists():
            continue
        try:
            fm, _ = parse_card(str(root / rel))
        except Exception:
            continue
        if not (set(expected) & _fm_tags_set(fm)):
            findings.append({"rule": "raw_semantic_missing", "slug": rel, "severity": "warning",
                             "msg": f"已锚定 raw 缺语义轴 {', '.join(expected)}（commit/盖章恢复）"})


def _check_mirror_drift(vault_root, findings):
    """mirror_drift：raw 语义 tag ≠ 锚定 source 卡 tags 投影现值（BL-55 纯镜像不变式）。
    部分漂移/多出才报——抓手改 raw / 管线 bug / 卡 tags 演进后未盖章；语义轴**全缺**
    （got 空）让位 raw_semantic_missing，不双报（审查 C1 裁决）。"""
    root = Path(vault_root)
    for rel, expected in sorted(_semantic_axes_for_raws(vault_root).items()):
        if not (root / rel).exists():
            continue
        try:
            fm, _ = parse_card(str(root / rel))
            axes = _path_axes_for_raw(rel)
        except Exception:
            continue
        got = _fm_tags_set(fm) - set(axes)
        if got and got != set(expected):
            extra, lack = sorted(got - set(expected)), sorted(set(expected) - got)
            findings.append({"rule": "mirror_drift", "slug": rel, "severity": "warning",
                             "msg": f"语义轴漂移（多: {','.join(extra) or '—'} / 少: {','.join(lack) or '—'}）"
                                    "——--sync-raw-tags 重同步；语义诉求改锚定卡 tags"})


_RAW_INLINE_PREFIX_RE = re.compile(r"#((?:raw|wiki)/[0-9A-Za-z_一-鿿/-]+)")


def _check_raw_prefix_collision(vault_root, findings):
    """raw_prefix_collision：raw 正文出现 raw/ 或 wiki/ 前缀 inline tag（BL-54 CSS 白名单
    漏网兜底——真 tag 只活在 frontmatter）。fenced 块内字面量不计（_strip_fenced_blocks）。"""
    for p, rel in _iter_raw_md(vault_root):
        try:
            _, body = parse_card(str(p))
        except Exception:
            continue
        for m in _RAW_INLINE_PREFIX_RE.finditer(_strip_fenced_blocks(body)):
            findings.append({"rule": "raw_prefix_collision", "slug": rel, "severity": "warning",
                             "msg": f"raw 正文 inline tag 撞白名单前缀 #{m.group(1)}"})
```

run_lint 注册（`_check_raw_type_unknown(root, findings)` 行后追加四行）：

```python
    _check_raw_tag_missing(root, findings)        # BL-55：raw 路径轴分档缺失
    _check_raw_semantic_missing(root, findings)   # BL-55：anchored 语义轴缺失
    _check_mirror_drift(root, findings)           # BL-55：语义轴 ≢ 投影（纯镜像不变式）
    _check_raw_prefix_collision(root, findings)   # BL-54：白名单前缀撞车兜底
```

顶部 import：既有 `from compile import …` 行追加 `_path_axes_for_raw, _semantic_axes_for_raws`（`_strip_fenced_blocks` 已有则不重复）。

- [ ] **Step 4: GREEN + 全量** → `.venv/Scripts/python.exe -m pytest -q` 全 passed。

- [ ] **Step 5: refs/lint.md 更新（顺手修过时计数）**

首段「→ 17 rule 结构层报告」改「→ 27 rule 结构层报告」，并在 rule 举例句补「raw 双轴四 rule（raw_tag_missing/raw_semantic_missing/mirror_drift/raw_prefix_collision）」。

- [ ] **Step 6: Commit** `git commit -m "feat(lint): raw tag 四 rule（23→27）——形态分档缺失/语义缺失/纯镜像漂移/前缀撞车（TDD）"`

---

### Task 7: 协议文本——双根 charter + 行为句（触 pv）

**Files:**
- Modify: `.claude/skills/llm-wiki/protocol/SCHEMA.md`（§3 末尾追加 charter 块）
- Modify: `.claude/skills/llm-wiki/protocol/AGENTS.md`（§1① ingest 落 raw 处一句）
- Modify: `.claude/skills/llm-wiki/refs/ingest.md`（落 raw 编排处一句）

- [ ] **Step 1: SCHEMA §3 追加（**结构锚**：§3 末尾、`## 4.` 标题前——BL-56 批已改掉「domain 词表种子」段原文，勿按文字锚定位；自闭环——零 docs 引用）**

```markdown
**双根 charter**：vault tag 命名空间分两根、语义隔离——`wiki/…` 知识语境归属（wiki 卡专用，即本节规范管辖）；`raw/…` 归档分类（raw 文件专用）。真 tag 只活在 frontmatter `tags:` 键，正文 inline tag 形态一律非协议。raw 的 tags 由 engine 机械生成（`--commit` 内与 `compile.py --sync-raw-tags <vault>` 统一盖章，幂等），agent 落 raw **不写 tags 键**：

- **路径轴**（按落盘形态分档）：语义树 `raw/<type>/<src>/<topic>/…/index.md` → `raw/type/<type>` + `raw/src/<src>` + `raw/topic/<topic>`；id 目录式 `raw/<type>/<id>/index.md` 与扁平 `raw/<type>/<id>.md` → 仅 `raw/type/<type>`。
- **语义轴**（纯镜像投影）：= 锚定该 raw 的 **source 型卡** frontmatter tags 投影——剔除 `wiki/source/*` 项，其余 `wiki/X` → `raw/X`，多卡并集。commit/盖章全量重同步：手改 raw 语义 tag 会被洗掉，语义诉求改锚定卡 tags。
- **sanitize**：tag 段空格/全角空格/全角冒号 → `_`，其余非法字符删除；结果为空该文件不落盘（报错，lint 兜底）。

**词表治理**：真相源 = wiki 卡 tags 集合（随用随长、近重复 lint 巡检）；tag 改名/合并/拆分在 wiki 侧完成后跑 `compile.py --sync-raw-tags <vault>` 全量重同步（lint `mirror_drift` 归零即验证）。
```

另：§2.5 raw type 标准集段尾补一句「`raw/type/<type>` tag 轴定义见 §3 双根 charter」（spec §9 触点对应，审查 M4）。

- [ ] **Step 2: AGENTS §1①（ingest 落 raw 行为处）补一句**：`落 raw 时 agent 不写 tags 键——raw tags 由 commit / --sync-raw-tags 机械盖章（路径轴+语义轴投影，规范见 SCHEMA §3 双根 charter）。`
- [ ] **Step 3: refs/ingest.md 落 raw 编排处（B2 布局段尾）补一句**：`raw 的 frontmatter tags 由 commit/`--sync-raw-tags` 机械生成（形态分档路径轴 + source 卡投影语义轴），落盘时不写 tags 键。`
- [ ] **Step 4: 自闭环 + 全量复核**

```bash
grep -rn "docs/\|spec §\|plans/\|BL-5" .claude/skills/llm-wiki/protocol/ .claude/skills/llm-wiki/refs/ | grep -v "engine/"
.venv/Scripts/python.exe -m pytest -q
```

预期：grep 零新增命中；pytest 全 passed。

- [ ] **Step 5: Commit** `git commit -m "feat(protocol): SCHEMA §3 双根 charter（wiki/+raw/）+ 投影/sanitize/词表治理 + AGENTS/refs 行为句（触 pv）"`

---

### Task 8: CSS 白名单 + .gitignore + bootstrap（BL-54 本体）

**Files:**
- Create: `vault/.obsidian/snippets/bl54-tag-whitelist.css`（vault-test 同）
- Modify: `vault/.gitignore`、`vault-test/.gitignore`（各加一行）
- Modify: `.claude/skills/llm-wiki/engine/compile.py`（bootstrap_vault 的 .gitignore 文本）
- Modify: `.claude/skills/llm-wiki/refs/bootstrap.md`（一次性启用步骤）

- [ ] **Step 1: DOM 实证（用户协作步——本 task 的门控）**

用户在 Obsidian：`Ctrl+Shift+I` 开 DevTools → 检查 tag 面板任一条目 → 记录其**元素类名与属性**（候选形态：`.tag-pane-tag[data-tag="…"]`；新版可能是 `.tree-item-self` + 其他属性）。把实际 DOM 片段贴回执行会话。

- [ ] **Step 2: 写 snippet（按实证 DOM 定选择器；若实证为 `.tag-pane-tag[data-tag]` 用下述候选原文）**

`vault/.obsidian/snippets/bl54-tag-whitelist.css`：

```css
/* BL-54：tag 面板白名单——仅显示 wiki/* 与 raw/* 前缀条目（真 tag），隐藏裸形态假 tag。
   选择器按本机 DOM 实证落定（候选基于 .tag-pane-tag[data-tag] 社区先例）。 */
.tag-pane-tag:not([data-tag^="wiki/"]):not([data-tag^="raw/"]) {
  display: none;
}
```

若实证无 `data-tag` 属性 → 降级决策（三选一，与用户确认）：改用实证可用的等价属性选择器 / Tag Index 类插件 / 退守前缀可辨识容忍（snippet 不上）。

- [ ] **Step 3: .gitignore 白名单（两 vault）**

各在 `!.obsidian/graph.json` 行后追加：

```
!.obsidian/snippets/
```

- [ ] **Step 4: bootstrap 对齐（compile.py bootstrap_vault 内 .gitignore 写入文本）**

`.gitignore` 写入文本改为：

```python
    (root / ".gitignore").write_text(
        ".session/\n.staging/\n.ingest-in/\n.cache/\n.search/\n"
        ".obsidian/*\n!.obsidian/graph.json\n!.obsidian/snippets/\n", encoding="utf-8")
```

- [ ] **Step 5: refs/bootstrap.md 补启用步骤 + .gitignore 枚举同步**（vault 初始化清单加一条）：`Obsidian 设置 → Appearance → CSS snippets → 启用 bl54-tag-whitelist（每机一次性；压制 raw 归档文本假 tag，SCHEMA §3 双根 charter 的面板配套）。`；并同步其 .gitignore 枚举行描述（补 `.obsidian/*` 忽略 + `!.obsidian/graph.json`/`!.obsidian/snippets/` 两例外——与 Step 4 bootstrap_vault 新文本一致，审查 M10）。
- [ ] **Step 6: 验证 + 提交**

用户启用 snippet → tag 面板实看：裸形态假 tag（#1/#2ECC40/#归因分析 类）不可见、`wiki/` 组完整（此批后 `raw/` 组尚空——回填在 Task 9）。产品 repo commit（engine bootstrap 文本 + refs）；两 vault 的 snippet/.gitignore 随 Task 9 一并 git 提交。

---

### Task 9: 两 vault 存量回填 + force migrate + 验收

- [ ] **Step 1: 回填主 vault**

```bash
python .claude/skills/llm-wiki/engine/compile.py --sync-raw-tags vault
```

预期：`盖章 190 篇 / manifest hash 刷新 253 条`（**253 = manifest raw_hashes 键引用总数实测** = 190 source 锚 + 63 concept 引用——审查 I2 勘误，v1.0 的「190+53」把「被双锚 raw 数」误当「concept 引用行数」）；lint 新四 rule 归零。

- [ ] **Step 2: 回填 vault-test**（同命令，`vault-test`）——预期盖章 9 篇（3 语义树+3 id+3 扁平）、hash 刷新 **17 条**（实测）。

- [ ] **Step 3: force migrate（Task 7 触发的 pv）+ diff 核验**

```bash
python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version vault --force
python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version vault-test --force
git -C vault diff | grep "^[+-]" | grep -v "protocol_version\|raw_hashes\|tags:\|\"raw/" | head
```

预期：vault diff 变更行 = raw frontmatter `tags:` 行 + manifest `raw_hashes` 块内 `"raw/…": "sha"` **键值行**（manifest 是 indent=2 JSON，键值行不含 `raw_hashes` 字面——grep 模式必须含 `"raw/`，审查 I1）+ `protocol_version` 行；过滤后仅剩 diff 头。vault-test 同核。

- [ ] **Step 4: 终验收**

```bash
python .claude/skills/llm-wiki/engine/lint.py vault        # 0 finding（含新四 rule）
python .claude/skills/llm-wiki/engine/lint.py vault-test   # 0 finding
python .claude/skills/llm-wiki/engine/compile.py --plan vault; ... --plan vault-test
.venv/Scripts/python.exe -m pytest -q                        # 全 passed（**289** = 282 + 7 新测，审查 M1 勘误）
```

用户 Obsidian 实看：tag 面板 `wiki/` + `raw/` 两顶层组、假 tag 不可见、`raw/src/code秘密花园` 计数与入库批次一致；query 抽查 1–2 问照旧（沿双链达答案卡）。

- [ ] **Step 5: 两 vault git 提交（含 Task 8 snippet/.gitignore）**

```bash
git -C vault add -A && git -C vault commit -m "feat(bl54-55): raw 双轴 tag 存量回填 + CSS 白名单 snippet + .gitignore 白名单"
git -C vault-test add -A && git -C vault-test commit -m "feat(bl54-55): 同步回填 + snippet"
```

---

### Task 10: 收口

- [ ] **Step 1: CLAUDE.md pytest 基线行更新**（282→实测数；lint「23 rule」→「27 rule」——状态段纪律允许：事实变化）。
- [ ] **Step 2: 登记册收口**：BL-54/55 状态 ⬜→✅（附产品/vault/vault-test commit 哈希、维护日志一条：盖章实录/回填计数/Obsidian 实看结果/残留缺口确认）。产品 repo commit。
- [ ] **Step 3: 真实链路验证声明**：下个入库批次的 raw 在其 commit 后自然携带首个全轴 tag（本批不为验证造数据写 vault）。

---

## Self-Review 结论

- **对抗审查吸收（2026-08-23，subagent 1C/6I/11M——其将本 plan 代码原样移植到真实模块实跑验证）**：C1 Task 6 初始断言矛盾 → `mirror_drift` 语义轴全缺时让位 `raw_semantic_missing`（got 空不报，不双报）；I1 Task 9 diff grep 补 `"raw/` 模式；I2 hash 刷新预期改实测 253/17；I3 盖章 IO 改 `read_bytes/write_bytes`（byte-preserving，EOL 检测随之生效）；I4 崩窗恢复口径 = `--rederive-raw-hashes`；I5 Task 7 锚改结构锚（BL-56 会改掉文字锚）；I6 深度 1 形态判据裁决入 Global Constraints + spec 勘误；M1 pytest 289 / M2 stderr / M3 Files 修正 / M4 §2.5 关联句 / M5 白名单注记 / M10 bootstrap.md 枚举同步 / M11 Task 8/9 独立性声明。审查另实验确认：Task 1-5 代码在真实模块上测试全 GREEN、commit 时序/幂等/manifest 双写安全、两 vault 真实数据形态与 sanitize 零触发吻合。
- spec 覆盖对照：§5.2 形态分档/盖章时点 → Task 1/3/4；§5.3 投影/时序/纯镜像 → Task 2/3/4；§5.4 词表治理 → Task 7 charter + Task 5 CLI；§6 CSS/备选/残留缺口 → Task 8；§7 四 rule 分档/豁免修正 → Task 6；§8 回填三用/diff 核验 → Task 5/9；§9 触点全表 → Task 6/7/8（含 refs/lint.md 顺手修 17→27、bootstrap .gitignore 对齐）；§10 验收 → Task 9/10；§11 错误处理逐行 → stamp 跳过+lint 兜底（Task 3/6）/normalize-md 重跑自愈（Task 4+5 恢复口）/窗口期良性（Task 6 rule docstring）。
- 类型一致性：`_path_axes_for_raw`/`_semantic_axes_for_raws`/`stamp_raw_tags`/`_fm_tags_set`/`_iter_raw_md` 各 task 引用签名一致；rule id 四处引用一致。
- 已知取舍：Task 4 不写 log 行 sha 的格式断言（依赖 log 行版式，脆断言无价值——时序正确性由代码位置+manifest 断言覆盖）。
