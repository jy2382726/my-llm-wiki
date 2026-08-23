# BL-57 raw 文件名标题化 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 目录式 raw 文件名从恒为 `index.md` 改为文档标题（三级取值链 + sanitize），迁移双仓存量并让未来入库三入口自动标题化。

**Architecture:** 纯函数层（`sanitize_filename`/`derive_raw_title`，落 `ingest_front.py` 保持其零 compile 依赖）→ 判据解耦（`compile._path_axes_for_raw` 从文件名判据改目录深度）→ 工具层（`place_raw_images` 唯一 md 定位、`normalize_md` 目标侧标题化、lint 第 28 rule、`--rename-raw-titled` 迁移子命令含 manifest 同步）→ 编排层（BL-56 先例链：rename → cp staging → sed → journal-append ×N → 单次 commit → sync/lint/migrate 验证）。

**Tech Stack:** Python stdlib（engine 零第三方依赖铁律不变）；pytest（`.venv`）；bash 编排（Git Bash）。

**Spec:** `docs/superpowers/specs/2026-08-23-raw-filename-title-design.md`（v1.0，用户已复核通过）。

## Global Constraints

- **语言铁律**：全程中文；代码注释中文、密度对齐既有 engine 风格。
- **测试命令**：`.venv/Scripts/python.exe -m pytest -q`（cwd = repo 根）；engine 命令一律 `python .claude/skills/llm-wiki/engine/<x>.py …`（系统 python）。
- **bash 路径一律正斜杠**；禁反斜杠变量拼接（`\\$name` 静默字面量教训）。
- **产品 repo git add 显式路径**——repo 根有用户便签 `image.png`/`image0.png`/`tags`（untracked），**严禁提交**；禁 `git add -A`/`git add .` 于产品 repo。
- **vault/ 与 vault-test/ 是独立 git 仓**，各自提交；产品 repo 不含 vault 内容。
- **`--commit` 恒 rc=0**：提交后必须人工核对 committed/suspect/skipped 计数是否符合预期，不以退出码判成败。
- **Skill 协议文档自闭环**：SCHEMA.md / refs/ingest.md / refs/lint.md 的改动**禁引**项目 docs（spec/plan 路径、BL-# 编号、LEARNINGS L#）——内容直接内联。
- **卡联动替换用 python bytes 级 replace，不用 sed**（对抗审查 C1/C2/C3）：① raw 路径实测含半角 `&`（`…/理论：长文本_&_知识库_&_微调的区别/`），sed replacement 的 `&` 展开会毁路径；② 多源卡（实测 17 张）在逐对「cp+sed」循环里会被第二次 cp 用原卡覆盖丢替换；③ `grep -rl vault/wiki/` 必命中 log.md（实测 21 处历史路径，历史留痕不改）。python 一次读原卡 → 累积全部映射对 replace → 写 staging，bytes 往返保 CR（无 sed 剥 CR 代价）。
- **TDD 纪律**：每 task 先 RED（跑测试见失败）再 GREEN（跑测试见通过）再 commit。
- **预期数字全为实测口径**：主 vault rename 190/skipped 0、卡联动 ≈226（190 source + 36 concept，以 grep 实测为准）；vault-test rename 6、卡联动 ≈16；**migrate 预期 = 总条目 − 本批 committed 卡数**（commit 已给 committed 卡写新 pv，migrate 只刷剩余——vault ≈248−226、vault-test ≈27−16，以输出为准）；pytest 基线 289 passed + 5 skipped → 预期 +8 上下（295–298 区间，以实测为准）。**不符 = 停批排查，不是估算偏差。**
- 本批操作生产 `vault/` 严格限于本 plan 步骤原文；master 直行不建 worktree（用户授权惯例）。
- **模块依赖方向**：`ingest_front.py` 保持不 import compile（既有独立性约束）；本批新增 `compile.py` 头部 `from ingest_front import sanitize_filename, derive_raw_title`（compile→ingest_front 单向，与 lint→compile 同型先例，无循环）。

---

### Task 1: `sanitize_filename` 纯函数（ingest_front.py）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/ingest_front.py`（新增于 `_flat_fm_keys` 之后、`normalize_md` 之前，约 :133 区域）
- Test: `tests/test_raw_title.py`（新建）

**Interfaces:**
- Produces: `sanitize_filename(name: str) -> str`——空结果 raise `ValueError`；空格/全角空格→`_`、Windows 非法字符→`_`（替换）、全角冒号保留、结尾 `.`/空格剥、>80 截断（截后复剥）、保留设备名追加 `_`。T2/T5/T7 消费。

- [ ] **Step 1: 写失败测试**（新建 `tests/test_raw_title.py`）

```python
"""BL-57 raw 文件名标题化单测：sanitize / 三级取值链 / rename 迁移子命令。"""
import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".claude/skills/llm-wiki/engine"))
from ingest_front import sanitize_filename


def test_sanitize_filename():
    assert sanitize_filename("理论：什么是 RAG") == "理论：什么是_RAG"   # 空格→_，全角冒号保留
    assert sanitize_filename("Part 1: Intro") == "Part_1__Intro"        # 半角冒号（非法）→_ 替换
    assert sanitize_filename("a<b>c") == "a_b_c"                        # 非法字符替换保长度
    assert sanitize_filename("名字.") == "名字"                          # 结尾 . 剥
    assert sanitize_filename("x" * 100) == "x" * 80                     # 截断 80
    assert sanitize_filename("CON") == "CON_"                           # Windows 保留设备名
    assert sanitize_filename("con") == "con_"                           # 大小写不敏感
    with pytest.raises(ValueError):
        sanitize_filename("")                                           # 空 → fail loud
    with pytest.raises(ValueError):
        sanitize_filename("...")                                        # 全结尾点 → 剥后空
```

- [ ] **Step 2: RED 验证**

Run: `.venv/Scripts/python.exe -m pytest tests/test_raw_title.py -q`
Expected: FAIL（`ImportError: cannot import name 'sanitize_filename'`）

- [ ] **Step 3: 实现**（`ingest_front.py`，插在 `def normalize_md` 之前）

```python
_FILENAME_ILLEGAL = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WIN_RESERVED = {"con", "prn", "aux", "nul",
                 "com1", "com2", "com3", "com4", "com5", "com6", "com7", "com8", "com9",
                 "lpt1", "lpt2", "lpt3", "lpt4", "lpt5", "lpt6", "lpt7", "lpt8", "lpt9"}


def sanitize_filename(name: str) -> str:
    """raw 文件名 sanitize：空格/全角空格→`_`；Windows 非法字符→`_`（替换保长度，全角冒号
    合法保留——与 tag 段 sanitize 同族不同则，文件名只受文件系统约束）；去首尾空格与结尾
    `.`；>80 截断（截后复剥结尾 `.`/空格）；保留设备名追加 `_`；结果空 → ValueError
    （调用方降级下一取值级）。"""
    out = name.replace(" ", "_").replace("　", "_")
    out = _FILENAME_ILLEGAL.sub("_", out)
    out = out.strip().rstrip(". ")
    if len(out) > 80:
        out = out[:80].rstrip(". ")
    if not out:
        raise ValueError(f"文件名 sanitize 后为空: {name!r}")
    if out.lower() in _WIN_RESERVED:
        out += "_"
    return out
```

- [ ] **Step 4: GREEN 验证**

Run: `.venv/Scripts/python.exe -m pytest tests/test_raw_title.py -q`
Expected: 1 passed

- [ ] **Step 5: 全量回归 + commit**

Run: `.venv/Scripts/python.exe -m pytest -q` → Expected: 290 passed + 5 skipped（289+1）

```bash
git add .claude/skills/llm-wiki/engine/ingest_front.py tests/test_raw_title.py
git commit -m "feat(engine): BL-57 T1 sanitize_filename——raw 文件名 sanitize 纯函数（空格→_/非法字符替换/全角冒号保留/80 截断/保留设备名）"
```

---

### Task 2: `derive_raw_title` 三级取值链（ingest_front.py）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/ingest_front.py`（`sanitize_filename` 之后）
- Test: `tests/test_raw_title.py`（追加）

**Interfaces:**
- Consumes: `sanitize_filename`（T1）、既有 `_flat_fm_keys`（:114，返回 dict/None/{}）。
- Produces: `derive_raw_title(md_path) -> str`——fm `title` → 正文首个 h1 → 所在目录名，逐级 sanitize，全空返回 `""`。T7 消费。

- [ ] **Step 1: 追加失败测试**

```python
def test_derive_raw_title_chain(tmp_path):
    from ingest_front import derive_raw_title
    d = tmp_path / "raw/web/来源甲/AI_专题/目录甲"; d.mkdir(parents=True)
    f1 = d / "index.md"
    f1.write_text("---\ntitle: 标题甲\n---\n\n# 另一个\n", encoding="utf-8")
    assert derive_raw_title(f1) == "标题甲"                      # ① fm title 优先（h1 不覆盖）
    f2 = d / "b.md"
    f2.write_text("---\nsource_url: x\n---\n\n# 正文标题 B\n", encoding="utf-8")
    assert derive_raw_title(f2) == "正文标题_B"                  # ② h1（无 title 键；空格→_）
    f3 = d / "c.md"
    f3.write_text("无 fm 无 h1 的正文\n", encoding="utf-8")
    assert derive_raw_title(f3) == "目录甲"                      # ③ 目录名兜底
```

- [ ] **Step 2: RED**

Run: `.venv/Scripts/python.exe -m pytest tests/test_raw_title.py -q`
Expected: FAIL（`cannot import name 'derive_raw_title'`）

- [ ] **Step 3: 实现**（`sanitize_filename` 之后）

```python
def derive_raw_title(md_path) -> str:
    """三级取值链（存量迁移与未来入库同一条链）：fm `title` → 正文首个 h1 → 所在目录名。
    每级先 sanitize_filename，空/失败降级下一级；全空返回 ""（调用方兜底保留 index.md，
    由 lint raw_index_filename 点名）。fm 用 _flat_fm_keys（复杂形态 None → 安全降级 h1）。"""
    p = Path(md_path)
    text = p.read_bytes().decode("utf-8")
    lines = text.split("\n")
    cand = ""
    fm_keys = _flat_fm_keys(text)
    if fm_keys:
        cand = str(fm_keys.get("title", "")).strip()
    if not cand:                                   # h1：跳过 frontmatter 区后的首个 "# " 行
        start = 0
        while start < len(lines) and lines[start].strip() == "":
            start += 1
        body = lines
        if start < len(lines) and lines[start].strip() == "---":
            for i in range(start + 1, len(lines)):
                if lines[i].strip() == "---":
                    body = lines[i + 1:]
                    break
        for ln in body:
            if ln.strip().startswith("# "):
                cand = ln.strip()[2:].strip()
                break
    if not cand:
        cand = p.parent.name
    if not cand:
        return ""
    try:
        return sanitize_filename(cand)
    except ValueError:
        return ""
```

- [ ] **Step 4: GREEN**

Run: `.venv/Scripts/python.exe -m pytest tests/test_raw_title.py -q` → 2 passed

- [ ] **Step 5: 全量 + commit**

Run: `.venv/Scripts/python.exe -m pytest -q` → 291 passed + 5 skipped

```bash
git add .claude/skills/llm-wiki/engine/ingest_front.py tests/test_raw_title.py
git commit -m "feat(engine): BL-57 T2 derive_raw_title 三级取值链（fm title → h1 → 目录名，逐级 sanitize 降级）"
```

---

### Task 3: `_path_axes_for_raw` 判据解耦（compile.py）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py:715-727`（`_path_axes_for_raw` 整函数替换）
- Test: `tests/test_raw_tags.py`（改 `test_path_axes_three_forms`，追加断言）

**Interfaces:**
- Produces: 签名不变 `_path_axes_for_raw(rel_posix: str) -> list`；行为对现存全部文件结论等价（判据从「文件名==index.md」改纯目录深度），rename 后 tags 不变——T9/T10 的「sync-raw-tags stamped 0」验证依赖此性质。

- [ ] **Step 1: 追加失败测试**（`tests/test_raw_tags.py` 的 `test_path_axes_three_forms` 函数体末尾、`with pytest.raises` 之前插）

```python
    # BL-57：判据与文件名解耦——标题化文件名同形态同轴（rename 前后不变式）
    assert _path_axes_for_raw("raw/web/来源甲/AI_专题/某文/某文.md") == \
        ["raw/type/web", "raw/src/来源甲", "raw/topic/AI_专题"]
    assert _path_axes_for_raw("raw/doc/some-id/some-id.md") == ["raw/type/doc"]
```

- [ ] **Step 2: RED**

Run: `.venv/Scripts/python.exe -m pytest tests/test_raw_tags.py::test_path_axes_three_forms -q`
Expected: FAIL（新断言两行——旧判据下非 index.md 文件名被判扁平，仅得 `["raw/type/web"]`）

- [ ] **Step 3: 整函数替换**（compile.py :715-727）

```python
def _path_axes_for_raw(rel_posix: str) -> list:
    """raw 落盘形态判定 + 路径轴推导。rel_posix 形如
    raw/web/来源甲/AI_专题/某文/标题.md。返回固定序 [type, src, topic]（按形态截取）。
    判据 = 纯目录深度（与文件名解耦）：目录段（raw/<type>/ 与文件之间）≥2 = 语义树
    三轴；1 = id 目录式、0 = 扁平（均仅 type）。"""
    parts = rel_posix.split("/")
    if len(parts) < 3:
        raise ValueError(f"raw 路径形态非法（须 raw/<type>/…）: {rel_posix}")
    axes = [f"raw/type/{_sanitize_tag_segment(parts[1])}"]
    dirs = parts[2:-1]                     # type 与文件之间的目录段（不看文件名）
    if len(dirs) >= 2:                     # ≥2 段 = 语义树；<2 段 = id 目录式/扁平（仅 type）
        axes.append(f"raw/src/{_sanitize_tag_segment(dirs[0])}")
        axes.append(f"raw/topic/{_sanitize_tag_segment(dirs[1])}")
    return axes
```

同时更新 :697-698 的分档注释块：

```python
# 路径轴按落盘形态分档（判据 = 目录深度，与文件名无关）：语义树 raw/<type>/<src>/<topic>/…/<标题>.md
# 三轴；id 目录式 raw/<type>/<id>/<标题>.md 与扁平 raw/<type>/<id>.md 仅 type 轴。
```

- [ ] **Step 4: GREEN + 既有等价断言回归**

Run: `.venv/Scripts/python.exe -m pytest tests/test_raw_tags.py -q`
Expected: 全 passed（旧 index.md 形态断言——语义树/深 1/扁平——在新判据下结论不变）

- [ ] **Step 5: 全量 + commit**

Run: `.venv/Scripts/python.exe -m pytest -q` → 291 passed + 5 skipped（本 task 不加测试函数，改既有）

```bash
git add .claude/skills/llm-wiki/engine/compile.py tests/test_raw_tags.py
git commit -m "feat(engine): BL-57 T3 路径轴分档判据与文件名解耦（文件名==index.md → 纯目录深度；现存文件结论等价）"
```

---

### Task 4: `place_raw_images` 唯一 md 定位（ingest_front.py）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/ingest_front.py:102-110`（`place_raw_images` 内 index.md 硬编码段）
- Test: `tests/test_ingest_front.py`（追加 1 测；既有 place_raw_images 相关全部测试（直调/CLI/端到端约 10 个，`:669/:700/:719/:741/:769/:786/:805/:845/:871/:918`）建的均为目录内唯一 index.md，在唯一 md 定位下行为不变，不改）

**Interfaces:**
- Produces: `place_raw_images` 对目录内**任意文件名的唯一 md** 规整图链；0 md / >1 md → `ValueError`（fail loud，替代原静默跳过）。

- [ ] **Step 1: 追加失败测试**（`tests/test_ingest_front.py` 文末，`test_place_raw_images_stem_with_space_and_paren` 之后）

```python
def test_place_raw_images_titled_md_and_fail_loud(tmp_path):
    """BL-57：helper 与文件名解耦——目录内唯一 md（任意名）规整图链；0/多 md fail loud。"""
    from ingest_front import place_raw_images
    v = tmp_path / "v1"
    (v / ".ingest-in/stem.images").mkdir(parents=True)
    (v / ".ingest-in/stem.images/a.jpg").write_bytes(b"x")
    raw_dir = v / "raw/doc/my-id"; raw_dir.mkdir(parents=True)
    (raw_dir / "我的标题.md").write_text("# t\n![](stem.images/a.jpg)", encoding="utf-8")
    assert place_raw_images(v, "stem", "doc", "my-id") == 1
    assert "![](images/a.jpg)" in (raw_dir / "我的标题.md").read_text(encoding="utf-8")
    # 0 md（有图却未写 md）→ fail loud
    v2 = tmp_path / "v2"
    (v2 / ".ingest-in/s2.images").mkdir(parents=True)
    (v2 / ".ingest-in/s2.images/b.jpg").write_bytes(b"x")
    (v2 / "raw/doc/x2").mkdir(parents=True)
    with pytest.raises(ValueError):
        place_raw_images(v2, "s2", "doc", "x2")
    # 多 md（目录须唯一）→ fail loud
    (v2 / "raw/doc/x2/m1.md").write_text("# a", encoding="utf-8")
    (v2 / "raw/doc/x2/m2.md").write_text("# b", encoding="utf-8")
    with pytest.raises(ValueError):
        place_raw_images(v2, "s2", "doc", "x2")
```

- [ ] **Step 2: RED**

Run: `.venv/Scripts/python.exe -m pytest tests/test_ingest_front.py::test_place_raw_images_titled_md_and_fail_loud -q`
Expected: FAIL（旧代码只找 index.md——非 index 名 md 图链未规整，第一断言挂）

- [ ] **Step 3: 实现**（:102-110 段替换——注释与代码一并）

```python
    # 定位目录内唯一 md（与文件名解耦——文件名已标题化，不再硬编码 index.md）规整图链
    # （任意前缀 → 裸 images/）。byte-preserving（read_bytes/write_bytes）：只改图链子串，
    # 不翻转行尾（BL-26 归一 + .gitattributes 兜底之外，helper 自身干净）。
    mds = [p for p in dst.parent.glob("*.md") if p.is_file()]
    if not mds:
        raise ValueError(f"raw 目录缺 md（agent 应先写 md 再调 helper）: {dst.parent}")
    if len(mds) > 1:
        raise ValueError(f"raw 目录多 md（须唯一）: {[p.name for p in mds]}")
    md_text = mds[0].read_bytes().decode("utf-8")
    md_text = _RAW_IMG_RE.sub(r'![\1](images/\2)', md_text)
    mds[0].write_bytes(md_text.encode("utf-8"))
    return len(files)
```

同时更新 `place_raw_images` docstring 内两处 `index.md` 措辞（:83-85「并把 `raw/<raw_type>/<raw_id>/index.md` 里的图链」→「并把 `raw/<raw_type>/<raw_id>/` 内唯一 md 里的图链」；:85「（index.md + 同目录 images/」→「（md + 同目录 images/」）与 :87 前提句（「有图则写 `raw/<raw_type>/<raw_id>/index.md`（B2 目录式）」→「有图则写 `raw/<raw_type>/<raw_id>/<标题>.md`（B2 目录式，文件名=标题）」）。

- [ ] **Step 4: GREEN + 既有 3 测回归**

Run: `.venv/Scripts/python.exe -m pytest tests/test_ingest_front.py -q`
Expected: 全 passed（+1 新测；既有 3 个 place 测试建的 index.md 即「唯一 md」）

- [ ] **Step 5: 全量 + commit**

Run: `.venv/Scripts/python.exe -m pytest -q` → 292 passed + 5 skipped

```bash
git add .claude/skills/llm-wiki/engine/ingest_front.py tests/test_ingest_front.py
git commit -m "feat(engine): BL-57 T4 place_raw_images 与文件名解耦（目录内唯一 md 定位；0/多 md fail loud）"
```

---

### Task 5: `normalize_md` 目标侧标题化（ingest_front.py）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/ingest_front.py:184`（写盘行）+ 返回 dict
- Test: `tests/test_ingest_front.py`（追加 1 测 + 改既有 4 处断言）

**Interfaces:**
- Consumes: `sanitize_filename`（T1）。
- Produces: `normalize_md` 返回 dict 新增 `"filename"` 键；目标侧写 `<标题>.md`（fm title → h1 → dest 目录名三级链，sanitize 后空降级，全空保留 `index.md`）。

- [ ] **Step 1: 追加失败测试 + 改既有断言**

追加（文件末）：

```python
def test_normalize_md_titled_output_filename(tmp_path):
    """BL-57：目标侧文件名 = 标题（fm title → h1 → 目录名三级链）。"""
    from ingest_front import normalize_md
    src = _mk_feishu_src(tmp_path)                          # fm title: T
    report = normalize_md(str(src), str(tmp_path / "d1"))
    assert (tmp_path / "d1" / "T.md").exists()
    assert not (tmp_path / "d1" / "index.md").exists()
    assert report["filename"] == "T.md"
    # 无 fm：h1 成标题
    src3 = tmp_path / "s3"; (src3 / "images").mkdir(parents=True)
    (src3 / "index.md").write_text("# 顶层标题\n\n正文\n", encoding="utf-8")
    (src3 / "images/01.png").write_bytes(b"x")
    r3 = normalize_md(str(src3), str(tmp_path / "d3"))
    assert (tmp_path / "d3" / "顶层标题.md").exists() and r3["filename"] == "顶层标题.md"
    # fm 有 strip 键但无 title 键：h1 仍成标题（删键使 fm 缩短，h1 检测须用删键后口径）
    src4 = tmp_path / "s4"; (src4 / "images").mkdir(parents=True)
    (src4 / "index.md").write_text("---\nhtml_blocks: <div>x</div>\n---\n\n# 删键后的标题\n", encoding="utf-8")
    r4 = normalize_md(str(src4), str(tmp_path / "d4"))
    assert r4["filename"] == "删键后的标题.md"
```

改既有（fixture fm 恒 `title: T` → 落盘名 `T.md`）：
- `test_normalize_md_strips_keys_and_copies_images`（:944）：`(dest / "index.md")` → `(dest / "T.md")`；report 全等断言加键 → `{"stripped": ["html_blocks", "images"], "images": 2, "missing_h1": False, "filename": "T.md"}`
- `test_normalize_md_missing_h1_reported`（:955）：`d2 = (tmp_path / "d2" / "index.md")` → `"T.md"`（fm title 仍在，与 h1 缺失正交）
- `test_normalize_md_crlf_byte_preserving`（:967）：`(dest / "index.md")` → `(dest / "T.md")`
- `test_normalize_md_copy_failure_leaves_no_half_md`（:993）：断言中若有 `index.md` 不存在检查 → 改 `T.md`（先 grep `grep -n 'index.md' tests/test_ingest_front.py` 核对全部残留处）

- [ ] **Step 2: RED**

Run: `.venv/Scripts/python.exe -m pytest tests/test_ingest_front.py -q`
Expected: 新测 FAIL（落盘仍 index.md）+ 既有 3-4 测 FAIL（断言已改指 T.md）

- [ ] **Step 3: 实现**（:184-190——原写盘行 + 其后的 close/body_first/missing_h1 计算段**整体替换**；h1 检测必须用**删键后**口径（删 strip 键使 fm 缩短，fm_end 已过期——对抗审查 I1），故先算 close/body_first 再推导标题）

```python
    # missing_h1（原逻辑前移）：用**替换后**的闭合索引（删键使 fm 缩短，原 fm_end 过期）
    close = start + 1 + len(new_fm) if fm_end is not None else None
    body_first = next((ln for ln in lines[close + 1:] if ln.strip() != "") if close is not None
                      else (ln for ln in lines if ln.strip() != ""), "")
    missing_h1 = not body_first.startswith("# ")
    # 目标侧文件名 = 标题（三级链 fm title → h1（= body_first 删键后口径）→ dest 目录名；
    # sanitize 后空降级下一级，全空保留 index.md 由 lint raw_index_filename 点名）
    title = ""
    fm_keys = _flat_fm_keys(text)
    if fm_keys:
        title = str(fm_keys.get("title", "")).strip()
    if not title and body_first.startswith("# "):
        title = body_first.strip()[2:].strip()
    out_name = "index.md"
    for cand in (title, dest.name):
        if not cand:
            continue
        try:
            out_name = sanitize_filename(cand) + ".md"
            break
        except ValueError:
            continue
    (dest / out_name).write_bytes(text.encode("utf-8"))
    return {"stripped": stripped, "images": img_count, "missing_h1": missing_h1,
            "filename": out_name}
```

（原 :185-190 的 close/body_first/missing_h1 计算与 return 行删除，由上段整体接管。）docstring（:136）「飞书型 md 归一化 src/{index.md,images/} → dest/」→「src/{index.md,images/} → dest/<标题>.md（源侧 index.md 是飞书导出格式，不改）」。

- [ ] **Step 4: GREEN**

Run: `.venv/Scripts/python.exe -m pytest tests/test_ingest_front.py -q` → 全 passed

- [ ] **Step 5: 全量 + commit**

Run: `.venv/Scripts/python.exe -m pytest -q` → 293 passed + 5 skipped

```bash
git add .claude/skills/llm-wiki/engine/ingest_front.py tests/test_ingest_front.py
git commit -m "feat(engine): BL-57 T5 normalize_md 目标侧标题化（源侧 index.md 飞书导出格式不动；报告加 filename 键）"
```

---

### Task 6: lint 第 28 rule `raw_index_filename`

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/lint.py`（新 check 函数于 `_check_raw_prefix_collision` 后 + 注册于 :681 后 + 文件头 docstring rule 计数 27→28）
- Modify: `.claude/skills/llm-wiki/refs/lint.md:3-5`（27→28 + 枚举；**自闭环：不带 BL 编号**）
- Test: `tests/test_raw_tags.py`（追加 1 测）

**Interfaces:**
- Consumes: 既有 `_iter_raw_md(vault_root)`（:778）、`run_lint`。
- Produces: finding dict `{"rule": "raw_index_filename", "slug": <rel>, "severity": "warning", "msg": …}`——凡文件名为 `index.md` 的 raw md 即报（含扁平怪形态；目录式标题化后消失）。

- [ ] **Step 1: 追加失败测试**（`tests/test_raw_tags.py` 末尾）

```python
def test_lint_raw_index_filename(tmp_path):
    root, _ = _mk_raw_vault(tmp_path)
    slugs = {f["slug"] for f in run_lint(str(root)) if f["rule"] == "raw_index_filename"}
    assert slugs == {"raw/web/来源甲/AI_专题/某文/index.md", "raw/doc/some-id/index.md"}
    import os
    os.replace(root / "raw/web/来源甲/AI_专题/某文/index.md",
               root / "raw/web/来源甲/AI_专题/某文/某文.md")
    os.replace(root / "raw/doc/some-id/index.md", root / "raw/doc/some-id/some-id.md")
    slugs2 = {f["slug"] for f in run_lint(str(root)) if f["rule"] == "raw_index_filename"}
    assert slugs2 == set()            # 标题化后消失；rename 不引其他 raw rule（T3 判据等价）
```

- [ ] **Step 2: RED**

Run: `.venv/Scripts/python.exe -m pytest tests/test_raw_tags.py::test_lint_raw_index_filename -q`
Expected: FAIL（rule 不存在 → slugs 为空集 ≠ 两元素）

- [ ] **Step 3: 实现**（lint.py，`_check_raw_prefix_collision` 函数之后）

```python
def _check_raw_index_filename(vault_root, findings):
    """raw_index_filename：raw 文件名仍为 index.md → 未走标题命名（目录式约定文件名=标题；
    三级取值全空的兜底文件由此点名，人工命名后消失）。扁平合法名是 <id>.md，故凡
    index.md 一律报。"""
    for p, rel in _iter_raw_md(vault_root):
        if p.name == "index.md":
            findings.append({"rule": "raw_index_filename", "slug": rel, "severity": "warning",
                             "msg": "文件名未标题化（取值链 title→h1→目录名；兜底文件待人工命名）"})
```

注册（:681 `_check_raw_prefix_collision(root, findings)` 行后）：

```python
    _check_raw_index_filename(root, findings)      # 文件名未标题化残留（防复发兜底层）
```

文件头 docstring **两处**（:8「`run_lint`（**27 类**结构 Finding）已实现」与 :16「检查清单（**27 rule**…）」）均 27→28。`refs/lint.md` :3 同改 28；:5 枚举句「raw 双轴四 rule（raw_tag_missing/raw_semantic_missing/mirror_drift/raw_prefix_collision）」→「raw 相关五 rule（raw_tag_missing/raw_semantic_missing/mirror_drift/raw_prefix_collision/raw_index_filename——末者为文件名未标题化残留）」。

- [ ] **Step 4: GREEN**

Run: `.venv/Scripts/python.exe -m pytest tests/test_raw_tags.py -q` → 全 passed

- [ ] **Step 5: 全量 + commit**

Run: `.venv/Scripts/python.exe -m pytest -q` → 294 passed + 5 skipped
（**注意**：此刻主 vault/vault-test 跑 lint 会报存量 index.md finding——预期，T9/T10 迁移后归零；本 task 不跑两 vault lint。）

```bash
git add .claude/skills/llm-wiki/engine/lint.py .claude/skills/llm-wiki/refs/lint.md tests/test_raw_tags.py
git commit -m "feat(engine): BL-57 T6 lint 第 28 rule raw_index_filename（index.md 残留点名）+ refs/lint.md 枚举同步"
```

---

### Task 7: `--rename-raw-titled` 迁移子命令（compile.py）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py`（头部 import + 新函数 `rename_raw_titled` + main() 分支 + `_USAGE` 行）
- Test: `tests/test_raw_title.py`（追加 3 测）

**Interfaces:**
- Consumes: `sanitize_filename`/`derive_raw_title`（T1/T2，经 `from ingest_front import sanitize_filename, derive_raw_title`）；`load_manifest`/`_write_manifest`。
- Produces: `rename_raw_titled(vault_root, dry_run=False) -> dict`，返回 `{"renamed": int, "skipped": [(rel, reason), ...]}`；stdout 逐行 `renamed: <old> -> <new>` / `skipped: <old> (<reason>)`（映射供 T9 卡联动 sed 复用）；manifest `raw_hashes` 键与 `origin` 旧→新同步（hash 值不变，含 concept 条目）。CLI：`python compile.py --rename-raw-titled <vault> [--dry-run]`。

- [ ] **Step 1: 追加失败测试**（`tests/test_raw_title.py` 末尾）

```python
def test_rename_raw_titled_dry_run_and_sync(tmp_path):
    from compile import rename_raw_titled, load_manifest
    from test_raw_tags import _mk_raw_vault               # 复用三形态 fixture（tests/ 无 __init__.py，
    root, _ = _mk_raw_vault(tmp_path)                     # pytest rootdir 模式下同目录裸名 import）
    r = rename_raw_titled(root, dry_run=True)
    assert r["renamed"] == 2 and not (root / "raw/doc/some-id/d.md").exists()   # dry-run 不落盘
    r2 = rename_raw_titled(root)
    assert r2["renamed"] == 2 and r2["skipped"] == []
    # fm title=某文 / d → 文件名 某文.md / d.md（title 优先于目录名）
    assert (root / "raw/web/来源甲/AI_专题/某文/某文.md").exists()
    assert (root / "raw/doc/some-id/d.md").exists()
    m = load_manifest(root)
    assert m["mou-wen"]["raw_hashes"] == {"raw/web/来源甲/AI_专题/某文/某文.md": "deadbeef"}
    assert m["agent-loop"]["origin"] == "raw/web/来源甲/AI_专题/某文/某文.md"     # concept 条目 origin 同步
    assert not (root / "raw/web/来源甲/AI_专题/某文/index.md").exists()


def test_rename_raw_titled_target_exists_skip(tmp_path):
    from compile import rename_raw_titled
    from test_raw_tags import _mk_raw_vault
    root, _ = _mk_raw_vault(tmp_path)
    (root / "raw/doc/some-id/d.md").write_text("占位", encoding="utf-8")        # 目标已占
    r = rename_raw_titled(root)
    assert r["renamed"] == 1
    assert r["skipped"] == [("raw/doc/some-id/index.md", "target-exists")]
    assert (root / "raw/doc/some-id/index.md").exists()                          # 保留待人工


def test_rename_raw_titled_no_title_keep(tmp_path, monkeypatch):
    from compile import rename_raw_titled
    import compile as C
    from test_raw_tags import _mk_raw_vault
    root, _ = _mk_raw_vault(tmp_path)
    monkeypatch.setattr(C, "derive_raw_title", lambda p: "")                     # 三级全空（安全网）
    r = rename_raw_titled(root)
    assert r["renamed"] == 0 and len(r["skipped"]) == 2
    assert (root / "raw/doc/some-id/index.md").exists()                          # 兜底保留 index.md
```

- [ ] **Step 2: RED**

Run: `.venv/Scripts/python.exe -m pytest tests/test_raw_title.py -q`
Expected: 新 3 测 FAIL（`cannot import name 'rename_raw_titled'`）

- [ ] **Step 3: 实现**

compile.py 头部 import 区追加（与 lint→compile 同型的兄弟模块单向依赖，ingest_front 不反向 import compile）：

```python
from ingest_front import sanitize_filename, derive_raw_title   # BL-57：文件名标题化纯函数（ingest_front 保持独立）
```

新函数（`stamp_raw_tags` 之后）：

```python
def rename_raw_titled(vault_root, dry_run=False) -> dict:
    """BL-57 存量迁移：目录式 index.md → <标题>.md（derive_raw_title 三级链）。
    同步 manifest 全部条目的 raw_hashes 键与 origin（旧→新路径，hash 值不变——含
    concept 条目）；目标已存在 / 三级取值全空 → skipped 保留原状（lint 点名）。
    stdout 逐行 `renamed: <old> -> <new>`（映射供卡联动 sed 复用）；dry_run 只报告
    不落盘。返回 {"renamed": n, "skipped": [(rel, reason), ...]}。"""
    root = Path(vault_root)
    manifest = load_manifest(root)
    renamed, skipped = 0, []
    raw_dir = root / "raw"
    if raw_dir.exists():
        for p in sorted(raw_dir.rglob("index.md")):
            if "images" in p.parts:
                continue
            rel = p.relative_to(root).as_posix()
            title = derive_raw_title(p)
            if not title:
                skipped.append((rel, "no-title"))
                print(f"skipped: {rel} (no-title)")
                continue
            new_rel = p.parent.relative_to(root).as_posix() + "/" + title + ".md"
            if (root / new_rel).exists():
                skipped.append((rel, "target-exists"))
                print(f"skipped: {rel} (target-exists)")
                continue
            if not dry_run:
                os.replace(root / rel, root / new_rel)
                for entry in manifest.values():
                    if not isinstance(entry, dict):
                        continue
                    if rel in entry.get("raw_hashes", {}):
                        entry["raw_hashes"][new_rel] = entry["raw_hashes"].pop(rel)
                    if entry.get("origin") == rel:
                        entry["origin"] = new_rel
            renamed += 1
            print(f"renamed: {rel} -> {new_rel}")
    if not dry_run and renamed:
        _write_manifest(root, manifest)
    print(f"rename-raw-titled: renamed {renamed} / skipped {len(skipped)}"
          + ("（dry-run）" if dry_run else ""))
    return {"renamed": renamed, "skipped": skipped}
```

（头部若无 `import os` 则补。）main() flags 区（:2166 `--migrate-protocol-version` 分支旁）追加：

```python
    if "--rename-raw-titled" in flags:
        rename_raw_titled(vault_root, dry_run="--dry-run" in flags)
        return 0
```

（返回值对齐既有分支风格。）`_USAGE` 追加一行：

```text
  --rename-raw-titled [vault] [--dry-run]  存量迁移：目录式 index.md → <标题>.md + manifest 路径同步（dry-run 只报告）
```

- [ ] **Step 4: GREEN**

Run: `.venv/Scripts/python.exe -m pytest tests/test_raw_title.py -q` → 6 passed

- [ ] **Step 5: 全量 + CLI smoke + commit**

Run: `.venv/Scripts/python.exe -m pytest -q` → 297 passed + 5 skipped
Run: `python .claude/skills/llm-wiki/engine/compile.py --rename-raw-titled vault --dry-run | tail -3`
Expected: `rename-raw-titled: renamed 190 / skipped 0（dry-run）`（**190/0 不符 = 停批排查**；dry-run 零落盘，git -C vault status 应 clean）

```bash
git add .claude/skills/llm-wiki/engine/compile.py tests/test_raw_title.py
git commit -m "feat(engine): BL-57 T7 --rename-raw-titled 迁移子命令（三级链取名 + os.replace + manifest raw_hashes/origin 同步 + dry-run）"
```

---

### Task 8: 协议文档改动（SCHEMA ×2 + ingest.md ×3，触 pv）

**Files:**
- Modify: `.claude/skills/llm-wiki/protocol/SCHEMA.md:114`、`SCHEMA.md:190`
- Modify: `.claude/skills/llm-wiki/refs/ingest.md:16,21,24`
- Test: 无新测试（协议文字）；验证 = pv 变更 + 全量回归。

**Interfaces:**
- Produces: protocol_version 变更（SCHEMA 字节变）→ T9/T10 各自 `--migrate-protocol-version --force` 消化。**自闭环铁律：以下改动文本内已内联全部语义，禁引 spec/plan/BL 编号。**

- [ ] **Step 1: SCHEMA.md :114**（路径轴行替换）

old:
```markdown
- **路径轴**（按落盘形态分档）：语义树 `raw/<type>/<src>/<topic>/…/index.md` → `raw/type/<type>` + `raw/src/<src>` + `raw/topic/<topic>`；id 目录式 `raw/<type>/<id>/index.md` 与扁平 `raw/<type>/<id>.md` → 仅 `raw/type/<type>`。
```
new:
```markdown
- **路径轴**（按**目录深度**分档，与文件名无关）：语义树 `raw/<type>/<src>/<topic>/…/<标题>.md`（≥2 目录段）→ `raw/type/<type>` + `raw/src/<src>` + `raw/topic/<topic>`；id 目录式 `raw/<type>/<id>/<标题>.md`（1 目录段）与扁平 `raw/<type>/<id>.md`（0 目录段）→ 仅 `raw/type/<type>`。目录式文件名 = 文档标题（取值链 frontmatter `title` → 首个 h1 → 目录名；空格→`_`、Windows 非法字符→`_`、全角冒号保留、>80 截断；三级全空保留 `index.md`，lint `raw_index_filename` 点名）。
```

- [ ] **Step 2: SCHEMA.md :190**（sources 字段行，句中 B2 形态改）

old 片段：`指向 raw 路径——扁平 \`raw/<type>/<id>.md\` 或 B2 目录式 \`raw/<type>/<id>/index.md\`（带图）`
new 片段：`指向 raw 路径——扁平 \`raw/<type>/<id>.md\` 或 B2 目录式 \`raw/<type>/<id>/<标题>.md\`（带图，文件名=标题）`

- [ ] **Step 3: refs/ingest.md 三处**

:16 关键句 old：`**\`images_count > 0\`**：Write \`<vault>/raw/<type>/<id>/index.md\`（B2 目录式，图链暂带 \`<stem>.images/\` 前缀原样拷过）`
new：`**\`images_count > 0\`**：Write \`<vault>/raw/<type>/<id>/<标题>.md\`（B2 目录式，**文件名=文档标题**——取值链 frontmatter \`title\` → 首个 h1 → 目录名，空格→\`_\`、Windows 非法字符→\`_\`、全角冒号保留；三级全空才保留 \`index.md\`（lint \`raw_index_filename\` 点名）；图链暂带 \`<stem>.images/\` 前缀原样拷过）`
（同句后半「并把 index.md 图链规整成裸」→「并把该 md 图链规整成裸」。）

:21（`--normalize-md <src_dir> <dest_dir>\`（行级删 chrome 键 + images 全量拷 + 缺 h1 报告**；**\`--strip-keys\` 默认…`——注意原句此处是**句中分号**）在「缺 h1 报告」与「；`--strip-keys`」之间插：`、目标侧文件名=标题（同取值链；源侧 \`index.md\` 系飞书导出格式不改）`

:24 old 片段：`（B2 目录式记 \`raw/<type>/<id>/index.md\`，扁平记 \`raw/<type>/<id>.md\``
new 片段：`（B2 目录式记 \`raw/<type>/<id>/<标题>.md\`，扁平记 \`raw/<type>/<id>.md\``

- [ ] **Step 4: 验证 + commit**

```bash
.venv/Scripts/python.exe -m pytest -q   # 297 passed + 5 skipped（协议文字不触测试面）
```

（pv 变更不单独打印验证——T9/T10 的 `--migrate-protocol-version` 输出即 pv 变化证据。另注：`compile.py:367` `_inject_source_links` 的 `stem != "index"` label 补丁**有意不动**——标题化后仅剩兜底场景，无行为影响，防执行者顺手清理。）

```bash
git add .claude/skills/llm-wiki/protocol/SCHEMA.md .claude/skills/llm-wiki/refs/ingest.md
git commit -m "docs(protocol): BL-57 T8 B2 目录式文件名=标题约定落协议（SCHEMA 路径轴/sources 两处 + ingest 三处；触 pv）"
```

---

### Task 9: 主 vault 存量迁移

**Files:**
- Operate: `vault/`（190 rename + source 卡联动 + manifest/INDEX/log + git）；无产品 repo 代码改动。

**Interfaces:**
- Consumes: T1-T8 全部就位（引擎/协议/测试绿）。
- Produces: vault raw 190 篇标题化、卡/manifest 对齐、lint 双 0、pv 248 回填。

- [ ] **Step 1: 预检**

```bash
python .claude/skills/llm-wiki/engine/compile.py --rename-raw-titled vault --dry-run | tee /tmp/bl57-vault-dry.txt | tail -2
```
Expected: `rename-raw-titled: renamed 190 / skipped 0（dry-run）`；`git -C vault status --short | wc -l` → 0（dry-run 零落盘）。

- [ ] **Step 2: 执行 rename（映射落盘）**

```bash
python .claude/skills/llm-wiki/engine/compile.py --rename-raw-titled vault | tee /tmp/bl57-vault-map.txt | tail -2
```
Expected: `renamed 190 / skipped 0`（不符=停批）。

- [ ] **Step 3: 卡联动（python bytes 级替换——**不用 sed**：路径实测含半角 `&` 会触发 sed replacement 展开；17 张多源卡在逐对 cp+sed 循环里会被原卡覆盖；grep 范围必命中 log.md 历史留痕——对抗审查 C1/C2/C3）**

```bash
mkdir -p vault/.staging && rm -f vault/.staging/*.md
python - <<'PY'
import shutil
from pathlib import Path
vault = Path("vault")
pairs = []
for ln in Path("/tmp/bl57-vault-map.txt").read_text(encoding="utf-8").splitlines():
    if ln.startswith("renamed: "):
        old, new = ln[len("renamed: "):].split(" -> ")
        pairs.append((old.encode("utf-8"), new.encode("utf-8")))
hits = 0
for card in (vault / "wiki").rglob("*.md"):
    if card.name in ("log.md", "INDEX.md"):
        continue                                  # 历史账本/自动索引不触碰
    data = card.read_bytes()
    if not any(old in data for old, _ in pairs):
        continue
    for old, new in pairs:                        # 原卡一次读入，累积全部映射对（多源卡天然正确）
        data = data.replace(old, new)
    staging = vault / ".staging" / card.name
    shutil.copyfile(card, staging)                # 基底先拷（保留 mtime 等无关紧要，内容随后覆写）
    staging.write_bytes(data)
    hits += 1
print(f"卡联动 staged: {hits}")
PY
```
Expected: `卡联动 staged: ≈226`（190 source + 36 concept——真实 vault concept 卡 frontmatter **实含** `sources:` 指向 raw，与 fixture 一致；以脚本输出实测为准）。抽查 2 张 staging：仅 `sources:` 行与 `## 原文` 链接行的路径串变化；含 `&` 路径的卡（理论：长文本_&_知识库_&_微调的区别 对应卡）替换正确、无 sed 式残串；CRLF 卡保持 CRLF（bytes 往返）。

- [ ] **Step 4: journal ×N + 单次 commit**

```bash
for f in vault/.staging/*.md; do
  python .claude/skills/llm-wiki/engine/compile.py --journal-append bl57-migrate "$(basename "$f" .md)" updated vault
done
python .claude/skills/llm-wiki/engine/compile.py --commit bl57-migrate vault
```
Expected: `committed` 数 = Step 3 staged 数、`suspect 0`、`skipped 0`（**--commit 恒 rc=0，人工核对计数**；单次 commit 无 batch 限制——batch limit 仅 plan_compile 有，commit_session 支持全量）。

- [ ] **Step 5: 收敛验证链（顺序：sync → migrate → lint——lint 的 protocol_stale 判 manifest pv ≠ 当前，须先 migrate 回填未 commit 卡，对抗审查 C4/C5）**

```bash
python .claude/skills/llm-wiki/engine/compile.py --sync-raw-tags vault      # stamped 0（幂等：内容未变+判据等价）
python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version vault --force
python .claude/skills/llm-wiki/engine/lint.py vault                         # 0 finding（含新 rule + protocol_stale）
.venv/Scripts/python.exe -m pytest -q                                       # 297 passed + 5 skipped
```
Expected: stamped **0**；migrate = **248 − Step 4 committed 数**（commit 已给 committed 卡写新 pv，migrate 只刷剩余——以输出实测为准）；lint **0**（任一不符=停批排查）。

- [ ] **Step 6: raw 字节零变化核验 + git 提交**

```bash
git -C vault add -A
git -C vault status --short | grep -c '^R'          # rename 计数（git rename 检测；≈190，或以 --find-renames diff 抽查）
git -C vault diff --cached -M --stat | tail -3      # raw 行应几乎无增删（100% rename）；变更集中在 wiki 卡/manifest/INDEX/log
git -C vault commit -m "BL-57 raw 文件名标题化：190 篇 index.md → <标题>.md + source 卡/manifest 联动 + lint 28 rule 归零"
```
（vault 是纯内容独立仓，`add -A` 前确认 `git -C vault status --short` 无意外 untracked。）

---

### Task 10: vault-test 迁移 + 状态行 + 登记册收口 + Obsidian 检查点

**Files:**
- Operate: `vault-test/`（6 rename + 卡联动）
- Modify: `CLAUDE.md:25-26`（27 rule→28、pytest 基线实测数）
- Modify: `docs/backlog/future-work-and-tech-debt.md`（BL-57 行 ⬜→✅ + 维护日志 + commits 哈希）

- [ ] **Step 1: vault-test 迁移**（T9 同法）

```bash
python .claude/skills/llm-wiki/engine/compile.py --rename-raw-titled vault-test --dry-run | tail -1   # renamed 6 / skipped 0（dry-run）
python .claude/skills/llm-wiki/engine/compile.py --rename-raw-titled vault-test | tee /tmp/bl57-vt-map.txt | tail -1
```
Expected: `renamed 6 / skipped 0`。卡联动同 T9 Step 3 的 python 脚本（`vault = Path("vault-test")`、映射文件换 `/tmp/bl57-vt-map.txt`；vault-test 含 raw 路径卡实测 ≈16——6 origin 路径中 1 raw 被多卡锚定，以脚本输出为准）→ journal ×N + 单次 commit（session id `bl57-migrate`）→ 验证链**同 T9 Step 5 顺序**：`--sync-raw-tags`（stamped 0）→ `--migrate-protocol-version vault-test --force`（= **27 − committed 数**，以输出为准）→ `lint.py vault-test`（0）→ git -C vault-test add -A + commit（message 同 T9 式，计数 6）。

- [ ] **Step 2: CLAUDE.md 状态行**（阶段事实变化：rule 数/pytest 基线）

`**27 rule**` → `**28 rule**`；`**289 passed + 5 skipped**` → 实测数（预期 297 上下）。pytest 终跑一遍取真数再改。

- [ ] **Step 3: 登记册收口 + 产品 commit**

BL-57 行 状态 ⬜→✅，详情追加收口段（机制实录 + 验证计数 + 三仓 commits 哈希）；维护日志追加本批条目（含 CSS 无关、真实链路验证与 BL-54/55 遗留 #3 合并观察：下个入库批次看新约定落盘形态）。

```bash
git add CLAUDE.md docs/backlog/future-work-and-tech-debt.md
git commit -m "docs: BL-57 收口——CLAUDE.md 状态行（28 rule/pytest 基线）+ 登记册 BL-57 行/维护日志"
```

- [ ] **Step 4: 用户协作检查点（Obsidian 实看）**

请用户在 Obsidian 验证并答复：① tag 面板点任一 `raw/…` tag → 结果列表显示中文文档标题（不再是一排 index）；② Ctrl+O 输入任一文档标题片段 → 能命中对应 raw 文件；③ 任选一张 wiki source 卡 → `## 原文` 链接可点开且图正常显示。三项全过 = 批次闭环；异常 = 停下带截图/DOM 排查（BL-54/55 CSS 迭代同流程）。

---

## Self-Review 记录

**落盘自查**（已核）：

1. **Spec coverage**：§2.1 链→T2/T5/T7；§2.2 sanitize→T1；§2.3 碰撞→T7 target-exists；§3.1 判据→T3；§3.2→T4；§3.3→T5；§3.4→T7+T9 Step3-4（BL-56 链复用，manifest 双字段同步入 T7）；§3.5→T6；§4 协议→T8（refs/lint.md 在 T6，不触 pv）；§5 迁移→T9/T10；§6 测试→各 task 内；§7 风险→判据前置 T3、路径长度/保留名→T1、CR→Global Constraints、log.md 历史行不动→T9 commit 仅增量（engine 自动）。
2. **Placeholder 扫描**：无 TBD/「适当处理」；两处标注「执行者按实况择一」（T7 fixture import 形态、T8 pv 打印命令形态）均为环境探测非设计留白，语义已钉死。
3. **类型/命名一致**：`sanitize_filename`/`derive_raw_title`（T1/T2 定义 = T5/T7 消费）；`rename_raw_titled(vault_root, dry_run=False)`（T7 定义 = T9/T10 调用）；finding dict 四键与 lint 既有形态一致。

**subagent 对抗审查（2026-08-23，5C/4I/5M 全吸收，承重发现经主会话独立复核确认）**：
- **C1** raw 路径实测含半角 `&`（`…/理论：长文本_&_知识库_&_微调的区别/`），sed replacement `&` 展开毁路径 → T9 Step 3 弃 sed 改 python bytes replace；
- **C2** 17 张多源卡逐对 cp+sed 会被原卡覆盖丢替换 → 同上（一次读入累积替换）；
- **C3** grep 必命中 log.md（21 处历史路径）→ 排除 log.md/INDEX.md + staging 清残留；
- **C4** lint protocol_stale 在 migrate 前必报（T8 已触 pv）→ Step 5 顺序 sync→migrate→lint；
- **C5** commit 给 committed 卡写当前 pv（compile.py:1574）→ migrate 预期改「248/27 − committed」口径；
- **I1** normalize_md 删键后 fm_end 过期、h1 检测须用删键后口径 → T5 实现重排（close/body_first 前移 + 补 src4 断言）；
- **I2** 真实 vault 36 张 concept 卡 frontmatter 实含 sources（非 fixture 特例）→ 卡联动预期 ≈226；
- **I3** lint.py 头部 docstring 两处 27（:8/:16）；**I4** place 既有测试实为 ~10 个非 3 个；**M1-M5**（refs/lint.md 五 rule 措辞 / T8 :21 句中分号插入点 / 删不存在的 --protocol-version 命令 / :367 index label 补丁声明有意不动 / main 分支 return 0）。
- 审查另证无问题项：190/0/6/289+5 实测全符、rename 三级链只读模拟全 vault 190/0/碰撞 0、commit_session 单次 226 卡无 batch 限制、T7 manifest 同步与 stamp/_derive 无打架、跨文件 fixture import 可行、`[[index` 双仓零命中、协议文档 old 文本精确匹配。
