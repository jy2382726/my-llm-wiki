# BL-3 入库前端 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 ingest 第 1 步「接 raw」之前加一个入库前端：异构输入（pdf/word/excel/ppt/markdown/图片/URL/文件夹）自动归一化成标准 `raw/<type>/<id>.md`，后端四段编译不改。

**Architecture:** 分层后端——PDF/图片走 MinerU 在线免费 API（stdlib urllib，零依赖，受 `INGEST_PDF_BACKEND` env 控制）；Office/文本走 markitdown 本地 CLI（subprocess，UTF-8 编码契约）；URL 走 web-reader MCP（agent）。前端止步于 raw；type 识别 + 去 chrome 是 agent 编排（语义）。封闭 6 类 raw type（doc 兜底）+ `raw_type_unknown` lint 护栏 + 白名单镜像契约测试。

**Tech Stack:** Python ≥3.10 stdlib only（零第三方 import）；markitdown CLI（subprocess）；MinerU 在线（stdlib urllib）；pytest（mock subprocess/urllib，L1）+ integration marker（L2 真跑）。

## Global Constraints

- **Python ≥3.10**（对齐 markitdown 下限）；ingest_front.py 启动检测 `sys.version_info`。
- **engine 脚本零第三方 import**：`ingest_front.py` 仅用 stdlib；markitdown 经 subprocess CLI 调用（不 import）；MinerU 经 `urllib.request`。
- **cwd = 产品 repo 根**，绝不 cd 进 vault；vault 由位置参数给（LEARNINGS L10）。
- **raw type 封闭 6 类**：`web`/`paper`/`code`/`chat`/`doc`/`video`；SCHEMA.md 是单一源，`compile._BOOTSTRAP_RAW_TYPES` + `lint._RAW_TYPES` 是镜像，契约测试兜底。
- **subprocess UTF-8 编码契约**（修 Windows 首崩）：`encoding="utf-8", errors="replace"` + env `PYTHONUTF8=1`/`PYTHONIOENCODING=utf-8`（CPython #105312）。
- **中文叙述，标识符/代码英文**；commit message 中文 conventional commits + 末尾 `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`。
- **TDD**：每 task 先写 RED 测试 → 验失败 → 最小实现 → 验 GREEN → commit。
- **关联 spec**：[`docs/superpowers/specs/2026-07-18-bl3-ingest-front-design.md`](../specs/2026-07-18-bl3-ingest-front-design.md)（v3，真相源）。

---

## File Structure

| 文件 | 责任 | 动作 |
|---|---|---|
| `.claude/skills/llm-wiki/protocol/SCHEMA.md` | 卡片/raw 契约真相源 | 新增 raw type 章节 |
| `.claude/skills/llm-wiki/engine/compile.py` | 编译 engine | 抽 `_BOOTSTRAP_RAW_TYPES` 常量（取代 :1363-1364 硬编码） |
| `.claude/skills/llm-wiki/engine/lint.py` | lint engine | 加 `_RAW_TYPES` 常量 + `raw_type_unknown` rule |
| `.claude/skills/llm-wiki/protocol/adapters/doc.md` | doc raw type 契约桩 | 新建 |
| `.claude/skills/llm-wiki/protocol/adapters/web.md` | web raw type 契约桩 | 充实清洗规则 |
| `.claude/skills/llm-wiki/engine/ingest_front.py` | 入库前端（归一化管道） | 新建 |
| `.claude/skills/llm-wiki/refs/ingest.md` | ingest 动词 ref | 第 1 步指向 ingest_front |
| `.claude/skills/llm-wiki/SKILL.md` | 5 动词分发表 | ingest 行注 ingest_front |
| `.claude/skills/llm-wiki/protocol/AGENTS.md` | 编译器协议 | raw type 体系对齐（如需） |
| `tests/test_ingest_front.py` | ingest_front 单测（L1 mock） | 新建 |
| `tests/test_lint.py` | lint 单测 | 扩展（raw_type_unknown + 镜像契约） |
| `tests/test_compile.py` | compile 单测 | 扩展（镜像契约，或并入 test_lint） |
| `tests/fixtures/` | L2 PDF 样本 | 新建（文字/扫描/表格 3 份） |

---

## Task 1: raw type 单一源体系（SCHEMA 章节 + 镜像常量 + 契约测试）

**Files:**
- Modify: `.claude/skills/llm-wiki/protocol/SCHEMA.md`（§2 后插入 raw type 章节）
- Modify: `.claude/skills/llm-wiki/engine/compile.py:1363-1364`（抽常量）
- Modify: `.claude/skills/llm-wiki/engine/lint.py`（加 `_RAW_TYPES`）
- Test: `tests/test_lint.py`（加镜像契约测试）

**Interfaces:**
- Produces: `compile._BOOTSTRAP_RAW_TYPES`（tuple，6 元素）、`lint._RAW_TYPES`（tuple，6 元素）、SCHEMA.md 新章节「raw type 标准集」。后续 task 引用这些。

- [ ] **Step 1: 在 SCHEMA.md §2 后插入 raw type 章节**

在 `.claude/skills/llm-wiki/protocol/SCHEMA.md` §2（8 种 card type）末尾的 `> type 集合**闭合**...` 之后、`---` 分隔线之前，插入：

```markdown

---

## 2.5 raw type 标准集（raw 路径首段，BL-3）

**raw type**（raw 路径首段 `raw/<type>/`）与 card type（§2，编卡产物）是**两层**——raw type 定来源形态，card type 定知识形态（LEARNINGS L3）。固定 **6 类封闭集**，`doc` 兼任本地办公文档主类 + 通用兜底：

| raw type | 覆盖 | adapter 桩 |
|---|---|---|
| `web` | 网页/博客/在线文章 | `adapters/web.md` |
| `paper` | 学术论文/研究报告 | `adapters/paper.md` |
| `code` | 代码仓库/技术文档/README | `adapters/code.md` |
| `chat` | 对话/讨论/QA | `adapters/chat.md` |
| `doc` | Word/Excel/PPT/PDF 报告/本地笔记 + **通用兜底** | `adapters/doc.md`（BL-3 新建） |
| `video` | 视频/音频转录（占位，非目标） | `adapters/video.md` |

**单一源 + 镜像**：本表是 raw type 集合的真相源；`compile._BOOTSTRAP_RAW_TYPES`（bootstrap 建 raw 目录）与 `lint._RAW_TYPES`（`raw_type_unknown` 白名单）是镜像。`tests/test_lint.py` 契约测试断言三者一致。

**raw type ≠ card type**：`doc` 等仅定 raw 路径首段；编卡 card type（§2 八种）由 agent 按内容性质自主选——document 类 raw 常编 `source` 或 `concept`。`adapter_version` 按 raw type 算（`compile.py` commit_session，L3 口径）。
```

（同时检查 `.claude/skills/llm-wiki/protocol/AGENTS.md`：grep `raw.*type\|paper.*chat\|web.*code` 类，若 AGENTS 已有 raw type 列举段（如数据流图/分类说明），同步为 6 类封闭集 + doc 兜底；无则略。）

- [ ] **Step 2: compile.py 抽 `_BOOTSTRAP_RAW_TYPES` 常量**

在 `.claude/skills/llm-wiki/engine/compile.py` 顶部常量区（`_INDEX_TYPE_ORDER` 定义附近，约 line 585 前），加：

```python
# raw type 封闭集（SCHEMA §2.5 单一源；lint._RAW_TYPES 镜像；契约测试兜底）。
# video 占位非目标。doc = 本地办公文档 + 通用兜底（BL-3）。
_BOOTSTRAP_RAW_TYPES = ("web", "paper", "code", "chat", "doc", "video")
```

然后把 `bootstrap_vault` 的 line 1363-1364：

```python
    # raw 5 目录（video 占位，命名单数统一）
    for t in ("web", "paper", "code", "chat", "video"):
        (root / "raw" / t).mkdir(parents=True, exist_ok=True)
```

改为：

```python
    # raw 目录（SCHEMA §2.5；_BOOTSTRAP_RAW_TYPES 单一源）
    for t in _BOOTSTRAP_RAW_TYPES:
        (root / "raw" / t).mkdir(parents=True, exist_ok=True)
```

- [ ] **Step 3: lint.py 加 `_RAW_TYPES` 常量**

在 `.claude/skills/llm-wiki/engine/lint.py` 顶部（`_ORPHAN_EXEMPT_TYPES` 定义附近，约 line 58），加：

```python
# raw type 封闭集（SCHEMA §2.5 单一源；compile._BOOTSTRAP_RAW_TYPES 镜像；契约测试兜底）。
_RAW_TYPES = ("web", "paper", "code", "chat", "doc", "video")
```

- [ ] **Step 4: 写镜像契约测试（RED）**

在 `tests/test_lint.py` 末尾加（需 import compile）：

```python
def test_raw_type_single_source_mirror():
    """SCHEMA §2.5 raw type 集 == compile bootstrap == lint 白名单（防 BL-17 式漂移）。"""
    import re
    from pathlib import Path
    import compile as compile_mod  # engine 在 sys.path（conftest 处理，见现有 test_compile）
    import lint as lint_mod

    schema = Path(".claude/skills/llm-wiki/protocol/SCHEMA.md").read_text(encoding="utf-8")
    # 抓 §2.5 表格的 raw type 列：| `web` | ... 行
    m = re.search(r"## 2\.5 raw type 标准集.*?(?=\n## )", schema, re.S)
    assert m, "SCHEMA §2.5 raw type 章节缺失"
    table = m.group(0)
    schema_types = tuple(re.findall(r"\|\s*`([a-z]+)`\s*\|", table)[:6])
    assert schema_types == compile_mod._BOOTSTRAP_RAW_TYPES == lint_mod._RAW_TYPES
```

- [ ] **Step 5: 运行测试，先确认契约测试因 doc 未在 compile 而失败（RED）**

Run: `python -m pytest tests/test_lint.py::test_raw_type_single_source_mirror -v`
Expected: FAIL（`("web","paper","code","chat","video") != ("web","paper","code","chat","doc","video")`，或 SCHEMA 章节缺）。如果 doc.md 还没建不影响此测试（只查 SCHEMA 表 + 常量）。

- [ ] **Step 6: 运行测试验 GREEN**

Run: `python -m pytest tests/test_lint.py::test_raw_type_single_source_mirror -v`
Expected: PASS（三处一致，6 元素含 doc）。

- [ ] **Step 7: 回归现有 compile/lint 全绿**

Run: `python -m pytest tests/ -v`
Expected: 全绿（bootstrap 仍建 6 目录，现有测试不依赖具体目录数）。

- [ ] **Step 8: Commit**

```bash
git add .claude/skills/llm-wiki/protocol/SCHEMA.md .claude/skills/llm-wiki/engine/compile.py .claude/skills/llm-wiki/engine/lint.py tests/test_lint.py
git commit -m "feat: raw type 单一源体系——SCHEMA §2.5 + compile/lint 镜像 + 契约测试

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 2: lint `raw_type_unknown` rule

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/lint.py`（加 `check_raw_type_unknown` 函数 + 注册）
- Modify: `.claude/skills/llm-wiki/protocol/SCHEMA.md`（§8.5 或 lint 规则段加 rule 描述）
- Test: `tests/test_lint.py`

**Interfaces:**
- Consumes: `lint._RAW_TYPES`（Task 1）
- Produces: `check_raw_type_unknown(vault_root)` → list of finding dicts（severity=warning）

- [ ] **Step 1: 写失败测试**

在 `tests/test_lint.py` 加：

```python
def test_raw_type_unknown_warns_on_unknown_type(tmp_path):
    """raw 路径首段 ∉ 6 类 → warning。"""
    import lint
    v = tmp_path
    (v / "raw" / "report").mkdir(parents=True)
    (v / "raw" / "report" / "x.md").write_text("# x", encoding="utf-8")
    findings = lint.check_raw_type_unknown(v)
    assert len(findings) == 1
    assert findings[0]["severity"] == "warning"
    assert "report" in findings[0]["msg"]


def test_raw_type_unknown_passes_known_types(tmp_path):
    """raw/doc/ 等合法 type 不报。"""
    import lint
    v = tmp_path
    (v / "raw" / "doc").mkdir(parents=True)
    (v / "raw" / "doc" / "a.md").write_text("# a", encoding="utf-8")
    (v / "raw" / "web").mkdir(parents=True)
    (v / "raw" / "web" / "b.md").write_text("# b", encoding="utf-8")
    assert lint.check_raw_type_unknown(v) == []
```

- [ ] **Step 2: 运行验失败**

Run: `python -m pytest tests/test_lint.py::test_raw_type_unknown_warns_on_unknown_type tests/test_lint.py::test_raw_type_unknown_passes_known_types -v`
Expected: FAIL（`check_raw_type_unknown` 不存在）。

- [ ] **Step 3: 实现 `check_raw_type_unknown`**

在 `.claude/skills/llm-wiki/engine/lint.py`（其他 `check_*` 函数附近），加：

```python
def check_raw_type_unknown(vault_root) -> list:
    """raw_type_unknown：raw 路径首段 ∉ 6 类封闭集 → warning。severity=warning（BL-3）。
    扫 raw/**/*.md，取路径第二段（raw/<type>/...）判 ∈ _RAW_TYPES。SCHEMA §2.5。"""
    findings = []
    raw_root = Path(vault_root) / "raw"
    if not raw_root.exists():
        return findings
    for p in raw_root.rglob("*.md"):
        parts = p.relative_to(raw_root).parts
        if not parts:
            continue
        rtype = parts[0]
        if rtype not in _RAW_TYPES:
            findings.append({
                "slug": f"raw/{rtype}",
                "rule": "raw_type_unknown",
                "severity": "warning",
                "msg": f"raw type '{rtype}' ∉ 封闭 6 类 {_RAW_TYPES}（SCHEMA §2.5）"
            })
    return findings
```

并在 lint 的 rule 注册表 / 调度处（看现有 `check_*` 怎么被 `run_lint` 聚合——通常一个 list 或显式调用），把 `check_raw_type_unknown` 加入聚合。如果现有是显式调用链，在 `run_lint(vault_root)` 末尾加 `findings += check_raw_type_unknown(vault_root)`。

- [ ] **Step 4: 运行验通过**

Run: `python -m pytest tests/test_lint.py::test_raw_type_unknown_warns_on_unknown_type tests/test_lint.py::test_raw_type_unknown_passes_known_types -v`
Expected: PASS。

- [ ] **Step 5: SCHEMA.md 补 rule 描述**

在 `.claude/skills/llm-wiki/protocol/SCHEMA.md` §8.5（活跃集机制列表）末尾加一条 bullet：

```markdown
- lint raw 路径 type 检查（`raw_type_unknown`）：raw 路径首段 ∉ 6 类封闭集（§2.5）→ warning。兜底自动归一化（BL-3 ingest_front）误造第 7 个 type。warning。
```

- [ ] **Step 6: 回归全绿**

Run: `python -m pytest tests/ -v`
Expected: 全绿（lint 规则 17→18）。

- [ ] **Step 7: Commit**

```bash
git add .claude/skills/llm-wiki/engine/lint.py .claude/skills/llm-wiki/protocol/SCHEMA.md tests/test_lint.py
git commit -m "feat: lint raw_type_unknown rule——raw type 封闭护栏（BL-3）

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 3: `protocol/adapters/doc.md` 契约桩

**Files:**
- Create: `.claude/skills/llm-wiki/protocol/adapters/doc.md`

**Interfaces:**
- Produces: doc.md 契约桩（agent 识别 type=doc 时读它）；`compute_adapter_version("doc")` 将返回其 sha256（需文件存在）。

- [ ] **Step 1: 写 doc.md**

创建 `.claude/skills/llm-wiki/protocol/adapters/doc.md`：

````markdown
# adapter: doc

> **契约桩（BL-3）**。描述本地办公文档（Word/Excel/PPT/PDF 报告/本地笔记）+ 通用兜底 → `raw/doc/<id>.md` 的转换契约。ingest_front 归一化（Office→markitdown、PDF/图片→MinerU）产出中间 md；agent 按本契约去 chrome + 提元数据后落 raw。spec §1.1.1 / §1.2。
>
> `doc` 兼两职：本地办公文档主类 + agent 分不清 type 时的通用兜底（SCHEMA §2.5）。

## 输入

- Office（docx/xlsx/pptx）：ingest_front 经 markitdown CLI 转 md。
- PDF 报告 / 图片：ingest_front 经 MinerU 在线转 md（`INGEST_PDF_BACKEND=mineru`，默认）。
- markitdown 输出含 chrome（页眉页脚 / 目录 / 修订标记 / 批注），需 agent 清洗。

## 转换流程

```text
本地文件（.docx/.xlsx/.pptx/.pdf/图片）
   │  ① ingest_front 归一化（markitdown / MinerU）→ .ingest-in/<id>.md
   ▼
agent 按 doc.md 去 chrome + 提元数据
   │  ② Write raw/doc/<id>.md
   ▼
（编卡：card type 按内容性质定，常 source/concept；非锁死）
```

## raw frontmatter（落 `raw/doc/<id>.md`）

~~~markdown
---
title: "<原标题或文件名>"
source_type: doc
source_path: <原始文件名>
converted_via: <markitdown|mineru-online>
retrieved_on: <YYYY-MM-DD>
---
# <标题>
<清洗后正文>
~~~

## markitdown 输出 chrome 清洗要点（Office）

- **去**：页眉/页脚、自动生成的目录、修订标记（accept all changes 后再转）、批注、空标题。
- **docx 嵌套表格被拍平**（markitdown #1248）：agent 如发现表格断列，回看原文件或标 `quality_note`。
- **pptx 图内文字不抽**（#1125）：SmartArt/图表内文字丢失，如关键需回看原图。
- **xlsx**：取计算值（实施时验 markitdown 行为；非计算值则接受降级）。

## 编卡指引

- document 类 raw 常编 `source`（若作输入来源）或 `concept`（若讲方法/原理）；按内容定。
- 兜底落 doc 的（agent 分不清 type）：confidence 倾向 `medium`/`low`（分类未定）。

## TODO（首篇 doc ingest 后校准）

- [ ] markitdown 各 Office 格式实测质量基线
- [ ] doc 默认 tag 集
````

- [ ] **Step 2: 验 adapter_version 能算（doc.md 存在 → 非""）**

写一次性验证（不入库，仅确认）：在 `tests/test_compile.py` 加临时测或 REPL：

```python
python -c "import sys; sys.path.insert(0,'.claude/skills/llm-wiki/engine'); import compile; print(compile.compute_adapter_version('.claude/skills/llm-wiki/protocol/adapters','doc')[:12])"
```
Expected: 输出 12 位 sha256 hex（非空），证明 doc.md 被 adapter_version 机制识别。

- [ ] **Step 3: Commit**

```bash
git add .claude/skills/llm-wiki/protocol/adapters/doc.md
git commit -m "feat: adapters/doc.md 契约桩——本地办公文档 + 兜底（BL-3）

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 4: `ingest_front.py` 骨架（CLI + 扫描 + md 拷 + unsupported + _index.json + 清空）

**Files:**
- Create: `.claude/skills/llm-wiki/engine/ingest_front.py`
- Create: `tests/test_ingest_front.py`

**Interfaces:**
- Produces: `main(argv)` 入口、`scan(input_path)`、`clear_ingest_dir(vault)`、`_index.json` 结构（list of entry dict）。entry dict 字段：`{id, source_path, ext, converter, converter_version, converted_at, status, suggested_type, quality_note?}`。

- [ ] **Step 1: 写失败测试（骨架行为）**

创建 `tests/test_ingest_front.py`：

```python
import sys, os, json
from pathlib import Path

# engine 入 sys.path（与 test_compile/test_lint 同约定；若 conftest 已处理可省）
sys.path.insert(0, str(Path(".claude/skills/llm-wiki/engine").resolve()))


def test_clear_ingest_dir_wipes_and_creates(tmp_path):
    import ingest_front
    v = tmp_path
    d = v / ".ingest-in"
    d.mkdir()
    (d / "old.md").write_text("x", encoding="utf-8")
    ingest_front.clear_ingest_dir(v)
    assert d.exists() and list(d.iterdir()) == []  # 清空但目录还在


def test_scan_recursive_skips_git(tmp_path):
    import ingest_front
    src = tmp_path / "src"
    (src / "sub").mkdir(parents=True)
    (src / "a.md").write_text("# a", encoding="utf-8")
    (src / "sub" / "b.md").write_text("# b", encoding="utf-8")
    (src / ".git").mkdir()
    (src / ".git" / "c.md").write_text("# c", encoding="utf-8")
    files = list(ingest_front.scan(src))
    rels = sorted(str(f.relative_to(src)).replace("\\", "/") for f in files)
    assert rels == ["a.md", "sub/b.md"]


def test_md_copied_and_unknown_unsupported(tmp_path, monkeypatch):
    import ingest_front
    v = tmp_path / "vault"
    (v / "raw" / "doc").mkdir(parents=True)
    src = tmp_path / "in"
    src.mkdir()
    (src / "note.md").write_text("# note", encoding="utf-8")
    (src / "weird.xyz").write_text("?", encoding="utf-8")
    # 屏蔽 markitdown/mineru 检测（Task 5/6 才接，骨架阶段 stub 成 unsupported）
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 0
    idx = json.loads((v / ".ingest-in" / "_index.json").read_text(encoding="utf-8"))
    by_ext = {e["ext"]: e["status"] for e in idx}
    assert by_ext[".md"] == "ok"
    assert by_ext[".xyz"] == "unsupported"
    assert (v / ".ingest-in").exists()
```

- [ ] **Step 2: 运行验失败**

Run: `python -m pytest tests/test_ingest_front.py -v`
Expected: FAIL（`ingest_front` 模块不存在）。

- [ ] **Step 3: 写 ingest_front.py 骨架**

创建 `.claude/skills/llm-wiki/engine/ingest_front.py`：

```python
#!/usr/bin/env python3
"""ingest_front: 异构文档 → 标准 raw 归一化前端（BL-3）。

零第三方 import（stdlib only）。markitdown 走 subprocess，MinerU 走 stdlib urllib。
职责：递归扫描输入 → 按扩展名分流（md 拷 / Office+文本 markitdown / pdf+图片 MinerU /
未识别 unsupported）→ 产 .ingest-in/<id>.md + _index.json。止步于此；
type 识别 + 去 chrome + 落 raw/<type>/ 由 agent 编排（语义）。spec v3。
"""
import sys, os, json, shutil, datetime
from pathlib import Path

INGEST_DIR = ".ingest-in"  # vault 下瞬态暂存（gitignored）

_EXT_MARKITDOWN = {".docx", ".xlsx", ".pptx", ".html", ".htm", ".csv", ".json", ".txt"}
_EXT_MINERU = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tiff", ".webp"}
_EXT_MD = {".md", ".markdown"}


def clear_ingest_dir(vault_root) -> Path:
    """清空 <vault>/.ingest-in/（瞬态，每次 run 重建）。返回目录 Path。"""
    d = Path(vault_root) / INGEST_DIR
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    return d


def scan(input_path):
    """递归 yield 文件，跳过 .git 等非内容目录。"""
    skip_dirs = {".git", ".ingest-in", ".staging", ".session", "__pycache__", ".idea", ".vscode"}
    root = Path(input_path)
    if root.is_file():
        yield root
        return
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if any(part in skip_dirs for part in p.parts):
            continue
        yield p


def _entry(file: Path, status: str, converter: str = "") -> dict:
    return {
        "id": file.stem,
        "source_path": str(file).replace("\\", "/"),
        "ext": file.suffix.lower(),
        "converter": converter,
        "converter_version": "",
        "converted_at": datetime.date.today().isoformat(),
        "status": status,
        "suggested_type": "",
        "quality_note": "",
    }


def main(argv) -> int:
    if sys.version_info < (3, 10):
        sys.stderr.write("ingest_front 需 Python ≥3.10（对齐 markitdown）\n")
        return 1
    if len(argv) != 2:
        sys.stderr.write("用法: ingest_front.py <input-path> <vault>\n")
        return 1
    input_path, vault = argv
    if not Path(input_path).exists():
        sys.stderr.write(f"输入不存在: {input_path}\n")
        return 1

    ingest_dir = clear_ingest_dir(vault)
    entries = []
    for f in scan(input_path):
        ext = f.suffix.lower()
        if ext in _EXT_MD:
            (ingest_dir / f"{f.stem}.md").write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
            entries.append(_entry(f, "ok", "copy"))
        elif ext in _EXT_MARKITDOWN or ext in _EXT_MINERU:
            # Task 5/6 接入；骨架阶段标 unsupported 占位
            entries.append(_entry(f, "unsupported", converter="todo"))
        else:
            entries.append(_entry(f, "unsupported"))

    (ingest_dir / "_index.json").write_text(
        json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = sum(1 for e in entries if e["status"] == "ok")
    print(f"ingest_front: {ok}/{len(entries)} ok → {ingest_dir}/_index.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
```

- [ ] **Step 4: 运行验通过**

Run: `python -m pytest tests/test_ingest_front.py -v`
Expected: 3 PASS。

- [ ] **Step 5: Commit**

```bash
git add .claude/skills/llm-wiki/engine/ingest_front.py tests/test_ingest_front.py
git commit -m "feat: ingest_front.py 骨架——扫描/md拷/unsupported/暂存清单（BL-3）

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 5: markitdown 分支（Office/文本 + UTF-8 编码契约 + shutil.which）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/ingest_front.py`（接 `_EXT_MARKITDOWN` 分支）
- Test: `tests/test_ingest_front.py`

**Interfaces:**
- Produces: `convert_markitdown(file) -> (md_text|None, error)`、`check_markitdown() -> bool`。

- [ ] **Step 1: 写失败测试**

在 `tests/test_ingest_front.py` 加：

```python
def test_check_markitdown_missing(tmp_path, monkeypatch):
    import ingest_front
    monkeypatch.setattr(ingest_front.shutil, "which", lambda name: None)
    assert ingest_front.check_markitdown() is False


def test_convert_markitdown_uses_utf8_env(tmp_path, monkeypatch):
    """验 subprocess 带 UTF-8 编码契约 + env（修 Windows 首崩 CPython#105312）。"""
    import ingest_front
    captured = {}
    class FakeResult:
        stdout = "# 转出的中文 md"
        stderr = ""
        returncode = 0
    def fake_run(cmd, **kw):
        captured["kw"] = kw
        return FakeResult()
    monkeypatch.setattr(ingest_front.subprocess, "run", fake_run)
    md, err = ingest_front.convert_markitdown(tmp_path / "x.docx")
    assert md == "# 转出的中文 md"
    assert err is None
    assert captured["kw"]["encoding"] == "utf-8"
    assert captured["kw"]["errors"] == "replace"
    assert captured["kw"]["env"].get("PYTHONUTF8") == "1"
    assert captured["kw"]["env"].get("PYTHONIOENCODING") == "utf-8"
    assert captured["kw"]["cmd"][0] == "markitdown"


def test_convert_markitdown_failure_returns_error(tmp_path, monkeypatch):
    import ingest_front
    class FakeResult:
        stdout = ""
        stderr = "boom"
        returncode = 1
    monkeypatch.setattr(ingest_front.subprocess, "run", lambda *a, **k: FakeResult())
    md, err = ingest_front.convert_markitdown(tmp_path / "bad.docx")
    assert md is None and "boom" in err


def test_docx_dispatched_to_markitdown(tmp_path, monkeypatch):
    """main 集成：docx → markitdown 分支（mock）。"""
    import ingest_front
    monkeypatch.setattr(ingest_front, "check_markitdown", lambda: True)
    class FakeResult:
        stdout, stderr, returncode = "# doc md", "", 0
    monkeypatch.setattr(ingest_front.subprocess, "run", lambda *a, **k: FakeResult())
    v = tmp_path / "vault"; v.mkdir()
    src = tmp_path / "in"; src.mkdir()
    (src / "a.docx").write_bytes(b"PK fake docx")
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 0
    import json
    idx = json.loads((v / ".ingest-in" / "_index.json").read_text(encoding="utf-8"))
    assert idx[0]["ext"] == ".docx" and idx[0]["status"] == "ok" and idx[0]["converter"] == "markitdown-local"
```

- [ ] **Step 2: 运行验失败**

Run: `python -m pytest tests/test_ingest_front.py -v`
Expected: FAIL（`check_markitdown`/`convert_markitdown` 不存在；docx 仍标 unsupported）。

- [ ] **Step 3: 实现 markitdown 分支**

在 `ingest_front.py` 加（在 `main` 前）：

```python
import subprocess


def check_markitdown() -> bool:
    """shutil.which 跨平台检测 markitdown（不用 POSIX which，Windows 无）。"""
    return shutil.which("markitdown") is not None


def convert_markitdown(file: Path):
    """subprocess 调 markitdown CLI → md 文本。返回 (md|None, error|None)。
    UTF-8 编码契约（中文 Windows 默认 GBK 解码会崩，CPython #105312）。"""
    try:
        result = subprocess.run(
            ["markitdown", str(file)],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"},
            timeout=300,
        )
    except subprocess.TimeoutExpired:
        return None, "markitdown 超时"
    except FileNotFoundError:
        return None, "markitdown 未安装"
    if result.returncode != 0:
        return None, result.stderr or f"markitdown rc={result.returncode}"
    return result.stdout, None
```

并改 `main` 的分流段——把 `elif ext in _EXT_MARKITDOWN or ext in _EXT_MINERU: unsupported` 拆开：

```python
        elif ext in _EXT_MARKITDOWN:
            if not check_markitdown():
                e = _entry(f, "failed", "markitdown-local")
                e["quality_note"] = "markitdown 未安装"
                entries.append(e)
                continue
            md, err = convert_markitdown(f)
            if md is None:
                e = _entry(f, "failed", "markitdown-local")
                e["quality_note"] = err
                entries.append(e)
                continue
            (ingest_dir / f"{f.stem}.md").write_text(md, encoding="utf-8")
            entries.append(_entry(f, "ok", "markitdown-local"))
        elif ext in _EXT_MINERU:
            # Task 6 接入；骨架标 unsupported 占位
            entries.append(_entry(f, "unsupported", converter="todo"))
```

- [ ] **Step 4: 运行验通过**

Run: `python -m pytest tests/test_ingest_front.py -v`
Expected: 全 PASS（含新 4 个 + 旧 3 个）。

- [ ] **Step 5: Commit**

```bash
git add .claude/skills/llm-wiki/engine/ingest_front.py tests/test_ingest_front.py
git commit -m "feat: ingest_front markitdown 分支——subprocess + UTF-8 编码契约 + which 检测

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 6: MinerU 在线分支 + `INGEST_PDF_BACKEND` 开关 + ping

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/ingest_front.py`
- Test: `tests/test_ingest_front.py`

**Interfaces:**
- Produces: `mineru_mode() -> bool`（读 env）、`check_mineru_reachable() -> bool`、`convert_mineru(file) -> (md|None, status, error)`。

> **⚠ Spike 前 Step 0**：MinerU 在线免费 API 的 endpoint / 请求格式 / 响应字段名 / 是否需 token / 同步 or 轮询，spec 标注「实施时核实」。**实现前先手动 spike**：
> ```bash
> # 读 https://mineru.net/apiManage/docs，curl 一次小 PDF，确认：
> # - POST endpoint URL（免费轻量 API）
> # - 是否需 header token（免登录 ≠ 无 token，可能要注册拿 token）
> # - 响应是同步返回 md 还是返回 task_id 需轮询
> # - md 在响应 JSON 的哪个字段
> ```
> 确认后把下方 `_MINERU_ENDPOINT` / 响应解析改成实测值。下方代码基于「同步 multipart POST → JSON {markdown: ...}」的合理假设，**须按 spike 结果调整**。

- [ ] **Step 1: 写失败测试**

在 `tests/test_ingest_front.py` 加：

```python
def test_mineru_mode_default_on(monkeypatch):
    import ingest_front
    monkeypatch.delenv("INGEST_PDF_BACKEND", raising=False)
    assert ingest_front.mineru_mode() is True


def test_mineru_mode_off_when_markitdown(monkeypatch):
    import ingest_front
    monkeypatch.setenv("INGEST_PDF_BACKEND", "markitdown")
    assert ingest_front.mineru_mode() is False


def test_convert_mineru_returns_md(tmp_path, monkeypatch):
    import ingest_front
    class FakeResp:
        status = 200
        def read(self): return b'{"markdown": "# pdf content\\xe4\\xb8\\xad"}'
        def __enter__(self): return self
        def __exit__(self, *a): pass
    monkeypatch.setattr(ingest_front.urllib.request, "urlopen", lambda req, timeout=300: FakeResp())
    md, status, err = ingest_front.convert_mineru(tmp_path / "x.pdf")
    assert md is not None and "pdf content" in md
    assert status == "ok"


def test_convert_mineru_rate_limited(tmp_path, monkeypatch):
    import ingest_front, urllib.error
    def raise_429(*a, **k):
        raise urllib.error.HTTPError("u", 429, "Too Many", {}, None)
    monkeypatch.setattr(ingest_front.urllib.request, "urlopen", raise_429)
    md, status, err = ingest_front.convert_mineru(tmp_path / "x.pdf")
    assert status == "rate_limited" and md is None


def test_pdf_uses_markitdown_when_switch_off(tmp_path, monkeypatch):
    """INGEST_PDF_BACKEND=markitdown 时 pdf 走本地 markitdown，不触 MinerU。"""
    import ingest_front
    monkeypatch.setenv("INGEST_PDF_BACKEND", "markitdown")
    monkeypatch.setattr(ingest_front, "check_markitdown", lambda: True)
    class FakeResult:
        stdout, stderr, returncode = "# md fallback", "", 0
    monkeypatch.setattr(ingest_front.subprocess, "run", lambda *a, **k: FakeResult())
    called = {"urlopen": False}
    monkeypatch.setattr(ingest_front.urllib.request, "urlopen",
                        lambda *a, **k: called.__setitem__("urlopen", True) or (_ for _ in ()).throw(AssertionError("不应触 MinerU")))
    v = tmp_path / "vault"; v.mkdir()
    src = tmp_path / "in"; src.mkdir()
    (src / "a.pdf").write_bytes(b"%PDF fake")
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 0 and called["urlopen"] is False
    import json
    idx = json.loads((v / ".ingest-in" / "_index.json").read_text(encoding="utf-8"))
    assert idx[0]["converter"] == "markitdown-local"
```

- [ ] **Step 2: 运行验失败**

Run: `python -m pytest tests/test_ingest_front.py -v`
Expected: FAIL（`mineru_mode`/`convert_mineru` 不存在）。

- [ ] **Step 3: 实现 MinerU 分支**

在 `ingest_front.py` 顶部 import 加 `import urllib.request, urllib.error`。加函数：

```python
_MINERU_ENDPOINT = "https://mineru.net/api/..."  # ⚠ spike 确认后填实测 endpoint


def mineru_mode() -> bool:
    """INGEST_PDF_BACKEND=mineru（默认）→ True；=markitdown → False（关 MinerU，全本地）。"""
    return os.environ.get("INGEST_PDF_BACKEND", "mineru").lower() == "mineru"


def check_mineru_reachable(timeout: int = 5) -> bool:
    """ping MinerU 在线（mineru 模式才调）。具体 health URL 实施时确认。"""
    try:
        urllib.request.urlopen(_MINERU_ENDPOINT, timeout=timeout)
        return True
    except Exception:
        return False


def convert_mineru(file: Path):
    """MinerU 在线免费 API（stdlib urllib multipart POST）→ md。
    返回 (md|None, status, error|None)。status ∈ {ok, failed, rate_limited}。
    ⚠ 请求/响应格式按 spike 结果调整（同步 vs 轮询、字段名、token header）。"""
    try:
        with open(file, "rb") as fh:
            data = fh.read()
        # 构造 multipart（按 MinerU API 实测格式调整）
        boundary = "----ingestfront" + str(id(file))
        body = (f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="file"; filename="{file.name}"\r\n'
                f"Content-Type: application/octet-stream\r\n\r\n").encode() + data + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(
            _MINERU_ENDPOINT,
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=300) as resp:
            import json as _json
            payload = _json.loads(resp.read().decode("utf-8"))
            md = payload.get("markdown") or payload.get("content") or ""
            if not md.strip():
                return None, "low_text", "MinerU 返回空文本（疑似扫描失败）"
            return md, "ok", None
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return None, "rate_limited", "MinerU 限流（免费额度撞顶）"
        return None, "failed", f"MinerU HTTP {e.code}"
    except Exception as e:
        return None, "failed", f"MinerU 异常: {e}"
```

改 `main` 的 `_EXT_MINERU` 分支（替换 Task 5 留的占位）：

```python
        elif ext in _EXT_MINERU:
            if not mineru_mode():
                # 开关关：PDF/图片走本地 markitdown（图片 markitdown 弱，记 note）
                if not check_markitdown():
                    e = _entry(f, "failed", "markitdown-local"); e["quality_note"] = "markitdown 未安装"
                    entries.append(e); continue
                md, err = convert_markitdown(f)
                if md is None:
                    e = _entry(f, "failed", "markitdown-local"); e["quality_note"] = err
                    entries.append(e); continue
                (ingest_dir / f"{f.stem}.md").write_text(md, encoding="utf-8")
                e = _entry(f, "ok", "markitdown-local")
                if ext in {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tiff", ".webp"}:
                    e["quality_note"] = "图片走 markitdown 本地（INGEST_PDF_BACKEND=markitdown）；可改 agent 视觉"
                entries.append(e)
            else:
                md, status, err = convert_mineru(f)
                if md is None:
                    e = _entry(f, status, "mineru-online"); e["quality_note"] = err or ""
                    entries.append(e); continue
                (ingest_dir / f"{f.stem}.md").write_text(md, encoding="utf-8")
                entries.append(_entry(f, "ok", "mineru-online"))
```

并在 `main` 启动自检段（`clear_ingest_dir` 后、扫描前）加：

```python
    if not check_markitdown():
        sys.stderr.write("warning: markitdown 未装（Office/文本将 failed）。pip install 'markitdown[all]'\n")
    if mineru_mode() and not check_mineru_reachable():
        sys.stderr.write("warning: MinerU 在线不可达（PDF/图片将 failed）\n")
```

- [ ] **Step 4: 运行验通过**

Run: `python -m pytest tests/test_ingest_front.py -v`
Expected: 全 PASS。

- [ ] **Step 5: Commit**

```bash
git add .claude/skills/llm-wiki/engine/ingest_front.py tests/test_ingest_front.py
git commit -m "feat: ingest_front MinerU 在线分支 + INGEST_PDF_BACKEND 开关

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 7: 错误处理收口（converter_version + 单份失败不阻塞 + 验证）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/ingest_front.py`（`_entry` 填 converter_version；main 末尾汇总）
- Test: `tests/test_ingest_front.py`

**Interfaces:**
- Produces: `_markitdown_version()` / `_mineru_version()`（启动时取一次版本号填 converter_version）。

- [ ] **Step 1: 写失败测试**

```python
def test_single_failure_does_not_block_others(tmp_path, monkeypatch):
    import ingest_front, json
    monkeypatch.setattr(ingest_front, "check_markitdown", lambda: True)
    calls = {"n": 0}
    class Flaky:
        stdout, stderr, returncode = "", "", 0
    def flaky_run(cmd, **kw):
        calls["n"] += 1
        if calls["n"] == 1:  # 第一份失败
            fl = Flaky(); fl.returncode = 1; fl.stderr = "boom"; return fl
        fl = Flaky(); fl.stdout = "# ok"; return fl
    monkeypatch.setattr(ingest_front.subprocess, "run", flaky_run)
    v = tmp_path / "vault"; v.mkdir()
    src = tmp_path / "in"; src.mkdir()
    (src / "a.docx").write_bytes(b"x"); (src / "b.docx").write_bytes(b"x")
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 0  # 不阻塞
    idx = json.loads((v / ".ingest-in" / "_index.json").read_text(encoding="utf-8"))
    statuses = sorted(e["status"] for e in idx)
    assert statuses == ["failed", "ok"]


def test_converter_version_recorded(tmp_path, monkeypatch):
    import ingest_front, json
    monkeypatch.setattr(ingest_front, "check_markitdown", lambda: True)
    monkeypatch.setattr(ingest_front, "_markitdown_version", lambda: "0.0.1")
    class FR: stdout, stderr, returncode = "# x", "", 0
    monkeypatch.setattr(ingest_front.subprocess, "run", lambda *a, **k: FR())
    v = tmp_path / "vault"; v.mkdir(); src = tmp_path / "in"; src.mkdir()
    (src / "a.docx").write_bytes(b"x")
    ingest_front.main([str(src), str(v)])
    idx = json.loads((v / ".ingest-in" / "_index.json").read_text(encoding="utf-8"))
    assert idx[0]["converter_version"] == "0.0.1"
```

- [ ] **Step 2: 运行验失败**

Run: `python -m pytest tests/test_ingest_front.py::test_single_failure_does_not_block_others tests/test_ingest_front.py::test_converter_version_recorded -v`
Expected: FAIL（converter_version 空 / 行为不符）。

- [ ] **Step 3: 实现 converter_version + 单份失败不阻塞已在 Task 5/6 的 continue 保证（每份独立 try）。加版本函数 + 填充**

在 `ingest_front.py` 加：

```python
_MD_VERSION_CACHE = None

def _markitdown_version() -> str:
    """启动时取一次 markitdown --version。失败 → 'unknown'。"""
    global _MD_VERSION_CACHE
    if _MD_VERSION_CACHE is not None:
        return _MD_VERSION_CACHE
    try:
        r = subprocess.run(["markitdown", "--version"], capture_output=True,
                           encoding="utf-8", errors="replace", timeout=10)
        _MD_VERSION_CACHE = (r.stdout or r.stderr).strip() or "unknown"
    except Exception:
        _MD_VERSION_CACHE = "unknown"
    return _MD_VERSION_CACHE
```

把 `main` 里所有 `_entry(f, ..., "markitdown-local")` / `"mineru-online"` 调用，在落 ok 条目时填 converter_version。最简：`_entry` 不变，在 ok 分支后 `e = _entry(...); e["converter_version"] = _markitdown_version(); entries.append(e)`。或改 `_entry` 接受 version。选后者——改 `_entry` 签名加 `version=""`，并在 markitdown ok 分支传 `_markitdown_version()`、MinerU ok 传 `"online-free"`（MinerU 无本地版本号，记 API 层）。

（单份失败不阻塞已由 Task 5/6 每分支 `continue` + try 保证；此 task 补 converter_version + 验证不阻塞。）

- [ ] **Step 4: 运行验通过**

Run: `python -m pytest tests/test_ingest_front.py -v`
Expected: 全 PASS。

- [ ] **Step 5: 全量回归**

Run: `python -m pytest tests/ -v`
Expected: 全绿（compile + lint + ingest_front）。

- [ ] **Step 6: Commit**

```bash
git add .claude/skills/llm-wiki/engine/ingest_front.py tests/test_ingest_front.py
git commit -m "feat: ingest_front converter_version + 单份失败不阻塞收口

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 8: 文档对齐（web.md 充实 + refs/ingest.md + SKILL.md + vault .gitignore）

**Files:**
- Modify: `.claude/skills/llm-wiki/protocol/adapters/web.md`（补 TODO T4-充实 清洗规则）
- Modify: `.claude/skills/llm-wiki/refs/ingest.md`（第 1 步指向 ingest_front）
- Modify: `.claude/skills/llm-wiki/SKILL.md`（ingest 行注）
- Modify: `vault .gitignore` 模板（`.claude/skills/llm-wiki/templates/` 或 bootstrap 内联，加 `.ingest-in/`）

> 这是文档 task；「测试」= 改了 `protocol/`（adapters/web.md）后跑 lint 验 `protocol_stale` 机制（验证文档变更被协议指纹捕获），并确认 vault .gitignore 含 .ingest-in/。

- [ ] **Step 1: 充实 adapters/web.md 清洗规则**

在 `.claude/skills/llm-wiki/protocol/adapters/web.md` 末尾的 `## TODO(T4-充实)` 段，把三行 TODO 替换为已定规则（BL-3 充实）：

```markdown
## 清洗规则（BL-3 充实，原 T4-充实）

**web-reader 输出含 chrome，agent 落 raw/web/ 前按此清洗**：

- **去**：站点导航 / 面包屑 / sidebar、"分享/收藏/订阅"按钮、评论区（除非是 chat 型讨论）、广告位、cookie 提示、页脚 copyright、"上一篇/下一篇"、og:* / twitter:* meta 残留、图片占位 `![alt](...)`（除非图是内容核心）。
- **留**：标题层级（h1-h3）、正文段落、代码块（**标语言**）、关键数字 / 结论、列表 / 表格、作者 / 发布日期（落 frontmatter）。
- **标题来源**：首个 `<h1>`；无则 `<title>`。
- **摘要**：≤200 字（中文计字符），纯文本不含 `[[ ]]`。
- **元数据**：URL（落正文 `## 原文链接`）+ author + published（落 frontmatter）。
- **JS 重渲染页**：web-reader 抓不全 → 回退手工剪藏（不引入 headless browser）。
```

- [ ] **Step 2: refs/ingest.md 第 1 步指向 ingest_front**

把 `.claude/skills/llm-wiki/refs/ingest.md` 第 1 步：

```markdown
1. 接 raw：异构来源先按 `protocol/adapters/<type>.md` 契约转成 `<vault>/raw/<type>/<id>.md`。
```

改为：

```markdown
1. 接 raw：
   - **文件/文件夹**：`python .claude/skills/llm-wiki/engine/ingest_front.py <input> <vault>` 归一化（Office/文本→markitdown、PDF/图片→MinerU 在线[可关]、md→拷）→ 产 `<vault>/.ingest-in/<id>.md` + `_index.json`；agent 读清单 → type 识别（6 选 1，SCHEMA §2.5，分不清落 doc）→ 按 `protocol/adapters/<type>.md` 去 chrome + 提元数据 → Write `<vault>/raw/<type>/<id>.md`。
   - **URL**：agent 调 `mcp__web-reader__webReader(url)` → 按 `adapters/web.md` 清洗 → Write `raw/web/<id>.md`。
   - 落 raw 后清理 `.ingest-in/` 对应暂存（agent 编排责任）。
```

- [ ] **Step 3: SKILL.md ingest 行注**

在 `.claude/skills/llm-wiki/SKILL.md` 5 动词分发表的 ingest 行「调 engine」列补：

把：
```
| `ingest <vault>` | 吃新/改源（四段编译） | `compile.py --plan`→agent 编卡→journal→`--commit <sid>` | refs/ingest.md |
```
「调 engine」列改为：
```
`ingest_front.py`（归一化 raw）→ `compile.py --plan`→agent 编卡→journal→`--commit <sid>`
```

- [ ] **Step 4: vault .gitignore 加 .ingest-in/**

找 vault .gitignore 的真相源。bootstrap 在 `compile.py` 的 `bootstrap_vault` 里内联写 `.gitignore`（约 line 1378-1379）。找到那段，在 `.staging/` `.session/` 旁加 `.ingest-in/`。例如原：

```python
    (root / ".gitignore").write_text(
        ".staging/\n.session/\n.cache/\n.search/\n...\n", encoding="utf-8")
```
加 `.ingest-in/`：
```python
        ".staging/\n.session/\n.ingest-in/\n.cache/\n.search/\n...\n"
```
（具体行以实测为准；找到瞬态目录列表，加 `.ingest-in/`。）

- [ ] **Step 5: 验证 protocol 变更被捕获（改了 adapters/web.md + AGENTS 可能）**

Run: `python -c "import sys; sys.path.insert(0,'.claude/skills/llm-wiki/engine'); import compile; print(compile.compute_protocol_version()[:12])"`
确认能算（AGENTS+SCHEMA 指纹）。adapters/web.md 改不影响 protocol_version（那只是 AGENTS+SCHEMA），但影响 adapter_version（web 卡重编）——这是 by design。

- [ ] **Step 6: 全量回归**

Run: `python -m pytest tests/ -v`
Expected: 全绿。

- [ ] **Step 7: Commit**

```bash
git add .claude/skills/llm-wiki/protocol/adapters/web.md .claude/skills/llm-wiki/refs/ingest.md .claude/skills/llm-wiki/SKILL.md .claude/skills/llm-wiki/engine/compile.py
git commit -m "docs: BL-3 文档对齐——web.md 清洗规则充实 + refs/SKILL 指向 ingest_front + .gitignore .ingest-in

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 9: L2 集成测试 + fixtures（真跑，CI 跳过）

**Files:**
- Create: `tests/fixtures/pdf_text.md`（占位说明 + 真样本说明）、实际 PDF 样本
- Create: `tests/test_ingest_front_integration.py`（`@pytest.mark.integration`）

**Interfaces:**
- Produces: L2 integration 测试（`pytest -m integration` 跑，默认跳过）。

- [ ] **Step 1: 配 pytest integration marker**

在 `tests/conftest.py`（若无则建）加：

```python
import pytest
def pytest_configure(config):
    config.addinivalue_line("markers", "integration: L2 真跑测试（需 markitdown 装机 + MinerU 网络），CI 跳过、本地必跑")
def pytest_collection_modifyitems(config, items):
    # 默认不选 integration，需 -m integration 显式跑
    skip_int = pytest.mark.skip(reason="integration 测试，需 -m integration 显式跑")
    for item in items:
        if "integration" in item.keywords and not config.getoption("-m"):
            item.add_marker(skip_int)
```

（若 conftest 已存在，合并 `pytest_configure`。）

- [ ] **Step 2: 准备 fixtures（3 份 PDF 样本）**

在 `tests/fixtures/` 放 3 份 PDF（来源：合成或公开论文；**实施时落实**）：
- `text_type.pdf`——纯文字单栏（如一篇博客导出 PDF）
- `scan_type.pdf`——扫描版（图片型，验 OCR）
- `table_type.pdf`——含 markdown 表格的多栏（验表格保留）

并在 `tests/fixtures/README.md` 记样本来源 + 许可（公开内容优先）。

- [ ] **Step 3: 写 L2 集成测试**

创建 `tests/test_ingest_front_integration.py`：

```python
import sys, json, shutil
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(".claude/skills/llm-wiki/engine").resolve()))
FIX = Path("tests/fixtures")


@pytest.mark.integration
def test_markitdown_real_docx(tmp_path):
    """L2: 真跑 markitdown 转 docx。需 markitdown 装机。"""
    import ingest_front
    if not ingest_front.check_markitdown():
        pytest.skip("markitdown 未装")
    # 需一份真 docx fixture（或用 text.pdf 改名占位时 skip）
    docx = FIX / "sample.docx"
    if not docx.exists():
        pytest.skip("无 sample.docx fixture")
    md, err = ingest_front.convert_markitdown(docx)
    assert md is not None and len(md.strip()) > 0, f"markitdown 转 docx 空: {err}"


@pytest.mark.integration
def test_mineru_real_pdf_table(tmp_path):
    """L2: 真调 MinerU 在线转含表格 PDF。需网络 + INGEST_PDF_BACKEND=mineru。"""
    import ingest_front
    pdf = FIX / "table_type.pdf"
    if not pdf.exists():
        pytest.skip("无 table_type.pdf fixture")
    if not ingest_front.mineru_mode():
        pytest.skip("INGEST_PDF_BACKEND!=mineru")
    md, status, err = ingest_front.convert_mineru(pdf)
    assert status == "ok", f"MinerU 转 PDF 失败: {status} {err}"
    assert "|" in md, "MinerU 输出无表格语法（|）"
    assert len(md.strip()) > 50


@pytest.mark.integration
def test_mineru_real_pdf_scan(tmp_path):
    """L2: 扫描 PDF → MinerU OCR → 含正文（非空白）。"""
    import ingest_front
    pdf = FIX / "scan_type.pdf"
    if not pdf.exists():
        pytest.skip("无 scan_type.pdf fixture")
    if not ingest_front.mineru_mode():
        pytest.skip("INGEST_PDF_BACKEND!=mineru")
    md, status, err = ingest_front.convert_mineru(pdf)
    assert status in ("ok", "low_text"), f"MinerU 转 scan PDF: {status} {err}"
    assert len(md.strip()) > 20, "扫描 PDF OCR 输出过短"
```

- [ ] **Step 4: 跑 L1 确认 integration 默认跳过**

Run: `python -m pytest tests/ -v`
Expected: 全绿；integration 测试 SKIP（"需 -m integration"）。

- [ ] **Step 5: 跑 L2（本地，需 markitdown + 网络）**

Run: `python -m pytest tests/test_ingest_front_integration.py -m integration -v`
Expected: 3 个测试跑（若 fixture/环境就绪则 PASS；未就绪则 skip 并报告原因）。**这是 spec §10 验收的「L2 本地手跑通过」**。

- [ ] **Step 6: 更新 backlog BL-3 状态 + LEARNINGS（如有新踩坑）**

在 `docs/backlog/future-work-and-tech-debt.md` BL-3 行状态改 `✅` + 记 commit；若实施中发现新踩坑，追加 LEARNINGS。

- [ ] **Step 7: Commit**

```bash
git add tests/conftest.py tests/test_ingest_front_integration.py tests/fixtures/
git commit -m "test: BL-3 L2 集成测试 + fixtures（真跑 markitdown/MinerU，CI 跳过）

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## 完成判据（对照 spec §10 验收）

1. 文件夹路径端到端：md+docx+pdf+图片 → ingest_front 分流 → agent 落 raw → `--plan` 扫到 → commit 全绿
2. L2 PDF 质量（table_type 含表格语法、scan_type OCR 非空）
3. L2 Office（docx/xlsx 非空 md）
4. URL → web-reader → raw/web/ 全绿
5. Windows 中文不崩（L1 编码分支 + L2）
6. `INGEST_PDF_BACKEND=markitdown` PDF 走本地（L1 验分支）
7. lint `raw_type_unknown`：raw/report/ 报、raw/doc/ 不报
8. type 封闭（agent 全程 6 类）
9. 镜像契约（SCHEMA == compile == lint）
10. pytest 全绿 + L2 本地手跑通过

---

*Plan 基于 spec v3（`docs/superpowers/specs/2026-07-18-bl3-ingest-front-design.md`）。标「实施时确认/spike」的开放项（MinerU API 协议、xlsx 行为、fixtures 来源）在对应 task 内收口。*
