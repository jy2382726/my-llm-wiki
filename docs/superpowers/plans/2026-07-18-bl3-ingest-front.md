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
- **开发/测试用 `.venv` 虚拟环境**（不污染系统 Python）：`python -m venv .venv` → 激活 → `pip install -r tests/requirements-dev.txt`（pytest / markitdown[all] / reportlab / openpyxl / python-docx）。engine 脚本本身零第三方 import，`.venv` 只装外部工具 + 测试依赖。**ingest_front 跑前必须激活 `.venv`**（PATH 才含 markitdown CLI）。ImageMagick 是系统工具（非 pip），scan_type.pdf 生成用，单独装机。
- **fixtures dev 依赖白名单**：`tests/fixtures/` 仅允许 reportlab / openpyxl / python-docx / Pillow / ImageMagick（测试数据**生成**用，一次性）；**不进 engine**、不违 Path A 引擎零第三方 import。其余三方 import 视作越界。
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
| `tests/fixtures/` | L2 样本 + 合成脚本 | 新建（3 PDF + sample.xlsx + make_pdfs.py） |

---

## 开工前：开发环境准备（一次性，非 TDD）

BL-3 首次引入外部 pip 依赖（markitdown + fixtures 生成工具）。**不装系统 Python**，建独立虚拟环境：

```bash
python -m venv .venv
# 激活（Windows Git Bash）：source .venv/Scripts/activate
# 激活（Unix）：              source .venv/bin/activate
pip install -r tests/requirements-dev.txt
# 验证
markitdown --version
python -c "import pytest, reportlab, openpyxl, docx; print('dev deps ok')"
```

- `.venv/` 已被产品 repo `.gitignore` 忽略（不入仓）。
- ImageMagick 是系统工具（非 pip），`scan_type.pdf` 生成需要——本机无 `magick` 命令则按 Task 9 Step 2 备选（公开扫描 PDF 取）。
- **后续所有 `pytest` / `ingest_front` 命令均在激活 `.venv` 后跑**（PATH 才含 markitdown CLI）。

---

## Task 1: raw type 单一源体系（SCHEMA 章节 + 镜像常量 + 契约测试）

**Files:**
- Modify: `.claude/skills/llm-wiki/protocol/SCHEMA.md`（§2 后插入 raw type 章节 + §0 目录 + §2.5 护栏小节）
- Modify: `.claude/skills/llm-wiki/engine/compile.py`（抽 `_BOOTSTRAP_RAW_TYPES` 常量 + 同步 :1075 注释）
- Modify: `.claude/skills/llm-wiki/engine/lint.py`（加 `_RAW_TYPES`）
- Test: `tests/test_lint.py`（加镜像契约测试）
- Test: `tests/test_compile.py:1813-1815`（既有 bootstrap 测试硬编码 5 目录 → 改用常量）

**Interfaces:**
- Produces: `compile._BOOTSTRAP_RAW_TYPES`（tuple，6 元素）、`lint._RAW_TYPES`（tuple，6 元素）、SCHEMA.md 新章节「raw type 标准集」。后续 task 引用这些。

- [ ] **Step 1: 写镜像契约测试（RED 先行）**

在 `tests/test_lint.py` 末尾加（engine 在 sys.path 由 `tests/conftest.py` 统一处理，见现有 test_compile/test_lint）：

```python
def test_raw_type_single_source_mirror():
    """SCHEMA §2.5 raw type 集 == compile bootstrap == lint 白名单（防 BL-17 式漂移）。"""
    import re
    from pathlib import Path
    import compile as compile_mod
    import lint as lint_mod

    schema = Path(".claude/skills/llm-wiki/protocol/SCHEMA.md").read_text(encoding="utf-8")
    # 抓 §2.5 表格的 raw type 列：| `web` | ... 行
    m = re.search(r"## 2\.5 raw type 标准集.*?(?=\n## )", schema, re.S)
    assert m, "SCHEMA §2.5 raw type 章节缺失"
    table = m.group(0)
    # 锁表格行首列（^| + re.M），防正文 `source`/`concept` 等纯字母反引号词被误抓；
    # 先验正好 6 个，防有人加第 7 类时 [:6] 静默截断、漂移漏抓。
    schema_types = tuple(re.findall(r"^\|\s*`([a-z]+)`\s*\|", table, re.M))
    assert len(schema_types) == 6, f"SCHEMA §2.5 表格 raw type 行数 = {len(schema_types)}（应 6）"
    assert schema_types == compile_mod._BOOTSTRAP_RAW_TYPES == lint_mod._RAW_TYPES
```

- [ ] **Step 2: 运行验 RED（此时三处皆未改 → 真 FAIL）**

Run: `python -m pytest tests/test_lint.py::test_raw_type_single_source_mirror -v`
Expected: FAIL（`AttributeError: module 'compile' has no attribute '_BOOTSTRAP_RAW_TYPES'`，或 SCHEMA §2.5 章节缺失正则不中）。这是真 RED——三处实现尚未动（先写测试验失败，再改实现，符合 TDD）。

- [ ] **Step 3: SCHEMA.md §2 后插入 raw type 章节（§2.5）**

在 `.claude/skills/llm-wiki/protocol/SCHEMA.md` 中，**整体替换**原 §2（8 种 card type）末尾的 `> type 集合**闭合**...` 引文之后、`## 3. tags 命名规范` 之前的那条 `---` 分隔线，为下列完整段（含 §2.5 章节本体 + 前后分隔线）。替换后视觉效果：§2 引文 → `---` → §2.5 → `---` → §3，**只一条 `---` 夹在 §2.5 与 §3 之间，不出现连续两条 `---`**：

```markdown
> type 集合**闭合**：新增 type 须用户显式批准（spec §2.3 越界守则）。8 type 之外无其他值。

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

**护栏（lint `raw_type_unknown`，Task 2 实现）**：raw 路径首段 ∉ 上表 6 类 → lint warning。兜底自动归一化（BL-3 ingest_front）误造第 7 个 type 时兜住。

---
```

同时在 SCHEMA.md §0 目录（`2. [8 种 type...]` 行之后）插入一行：

```markdown
2.5. [raw type 标准集（BL-3）](#25-raw-type-标准集raw-路径首段bl-3)
```

（确认 `.claude/skills/llm-wiki/protocol/AGENTS.md`：现网 line 28 用泛指 `raw/<type>/<id>.md`（不列具体类型）——**保持泛指，不往 AGENTS 加 6 类列举**：raw type 集合真相源唯 SCHEMA §2.5，AGENTS 重复列举会造双源漂移（契约测试只覆盖 SCHEMA==compile==lint，不含 AGENTS）。若 grep 发现 AGENTS 已被加具体类型列表，删之改指针「raw type 标准集见 SCHEMA §2.5」。）

- [ ] **Step 4: compile.py 抽 `_BOOTSTRAP_RAW_TYPES` 常量**

在 `.claude/skills/llm-wiki/engine/compile.py` 顶部常量区（`_INDEX_TYPE_ORDER` 附近），加（注释显式区分 raw type 体系 vs card type 的 `_INDEX_TYPE_ORDER`，防读者混淆两层）：

```python
# raw type 封闭集（SCHEMA §2.5 单一源；lint._RAW_TYPES 镜像；契约测试兜底）。
# 注意：这是 raw 路径首段（来源形态），与下方 _INDEX_TYPE_ORDER（card type，编卡产物）是两层（L3）。
# video 占位非目标。doc = 本地办公文档 + 通用兜底（BL-3）。
_BOOTSTRAP_RAW_TYPES = ("web", "paper", "code", "chat", "doc", "video")
```

然后把 `bootstrap_vault`（约 line 1363-1364）的：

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

并同步 line 1075 附近的注释（adapter_version 口径，原硬列 5 类）——把列举改为「web/paper/code/chat/doc/video（SCHEMA §2.5）」，并追加「adapters/<type>.md 经 compute_adapter_version 独立指纹，**不进 compute_protocol_version**（那是 AGENTS+SCHEMA 内容指纹）」防读者混淆两个版本号。

- [ ] **Step 5: lint.py 加 `_RAW_TYPES` 常量**

在 `.claude/skills/llm-wiki/engine/lint.py` 顶部（`_ORPHAN_EXEMPT_TYPES` 定义附近，约 line 58），加：

```python
# raw type 封闭集（SCHEMA §2.5 单一源；compile._BOOTSTRAP_RAW_TYPES 镜像；契约测试兜底）。
# 注意：raw 路径首段（来源形态），与 card type 体系是两层（L3）。
_RAW_TYPES = ("web", "paper", "code", "chat", "doc", "video")
```

- [ ] **Step 6: 运行验 GREEN**

Run: `python -m pytest tests/test_lint.py::test_raw_type_single_source_mirror -v`
Expected: PASS（三处一致，6 元素含 doc）。

- [ ] **Step 7: 回归 + 修既有 bootstrap 测试硬编码**

现网 `tests/test_compile.py:1813-1815` 硬编码断言「raw 5 目录」（不拒绝多出的 `doc`，也不验证 `doc` 被建——盲点）：

```python
    # raw 5 目录
    for t in ("web", "paper", "code", "chat", "video"):
        assert (new_vault / "raw" / t).is_dir()
```

改为用常量（让 `doc` 也被断言覆盖）：

```python
    # raw 6 目录（SCHEMA §2.5；_BOOTSTRAP_RAW_TYPES 单一源）
    for t in compile._BOOTSTRAP_RAW_TYPES:
        assert (new_vault / "raw" / t).is_dir()
```

Run: `python -m pytest tests/ -v`
Expected: 全绿（bootstrap 建 6 目录含 doc；契约测试 + bootstrap 测试均覆盖）。

- [ ] **Step 8: Commit**

```bash
git add .claude/skills/llm-wiki/protocol/SCHEMA.md .claude/skills/llm-wiki/engine/compile.py .claude/skills/llm-wiki/engine/lint.py tests/test_lint.py tests/test_compile.py
git commit -m "feat: raw type 单一源体系——SCHEMA §2.5 + compile/lint 镜像 + 契约测试

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 2: lint `raw_type_unknown` rule

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/lint.py`（加 `_check_raw_type_unknown` 函数 + run_lint 注册）
- Test: `tests/test_lint.py`

> rule 描述落点：**SCHEMA §2.5 的「护栏」小节**（Task 1 Step 3 已含），**不挂 §8.5**（§8.5 是「归档目录与活跃集」语义，与 raw type 白名单无关——审查纠偏）。

**Interfaces:**
- Consumes: `lint._RAW_TYPES`（Task 1）
- Produces: `_check_raw_type_unknown(vault_root, findings)`——mutate `findings` 风格，与现网 18 条 `_check_*`（`_check_raw_lost` 等）同构；severity=warning。每个未知 rtype 只报一次（去重）。

- [ ] **Step 1: 写失败测试（含 run_lint 端到端，防漏注册假绿）**

在 `tests/test_lint.py` 加：

```python
def test_check_raw_type_unknown_warns_on_unknown_type(tmp_path):
    """raw 路径首段 ∉ 6 类 → warning。直调 _check 函数（mutate findings）。"""
    import lint
    v = tmp_path
    (v / "raw" / "report").mkdir(parents=True)
    (v / "raw" / "report" / "x.md").write_text("# x", encoding="utf-8")
    findings = []
    lint._check_raw_type_unknown(v, findings)
    assert len(findings) == 1
    assert findings[0]["severity"] == "warning"
    assert findings[0]["rule"] == "raw_type_unknown"
    assert findings[0]["slug"] == "report"
    assert "report" in findings[0]["msg"]


def test_check_raw_type_unknown_passes_known_types(tmp_path):
    """raw/doc/ 等合法 type 不报；同 rtype 多文件只报一次。"""
    import lint
    v = tmp_path
    (v / "raw" / "doc").mkdir(parents=True)
    (v / "raw" / "doc" / "a.md").write_text("# a", encoding="utf-8")
    (v / "raw" / "web").mkdir(parents=True)
    (v / "raw" / "web" / "b.md").write_text("# b", encoding="utf-8")
    findings = []
    lint._check_raw_type_unknown(v, findings)
    assert findings == []


def test_run_lint_aggregates_raw_type_unknown(tmp_path):
    """端到端：run_lint 整体扫描时聚合 raw_type_unknown（防漏注册假绿）。"""
    import lint
    v = tmp_path
    (v / "wiki" / "concepts").mkdir(parents=True)  # run_lint 需 wiki 骨架
    (v / "raw" / "report").mkdir(parents=True)
    (v / "raw" / "report" / "x.md").write_text("# x", encoding="utf-8")
    findings = lint.run_lint(v)
    rules = [f["rule"] for f in findings]
    assert "raw_type_unknown" in rules
```

- [ ] **Step 2: 运行验失败**

Run: `python -m pytest tests/test_lint.py::test_check_raw_type_unknown_warns_on_unknown_type tests/test_lint.py::test_check_raw_type_unknown_passes_known_types tests/test_lint.py::test_run_lint_aggregates_raw_type_unknown -v`
Expected: FAIL（`_check_raw_type_unknown` 不存在；run_lint 未聚合）。

- [ ] **Step 3: 实现 `_check_raw_type_unknown`（mutate findings 风格，与 `_check_raw_lost` 同构）**

在 `.claude/skills/llm-wiki/engine/lint.py`（`_check_raw_lost` 等全库级 `_check_*` 附近），加：

```python
def _check_raw_type_unknown(vault_root, findings):
    """raw_type_unknown：raw 路径首段 ∉ 6 类封闭集 → warning。severity=warning（BL-3）。
    扫 raw/**/*.md，取首段（raw/<type>/...）判 ∈ _RAW_TYPES；同一 rtype 去重只报一次。
    SCHEMA §2.5。与 _check_raw_lost 同构（接 vault_root + mutate findings，不需 cards）。"""
    raw_root = Path(vault_root) / "raw"
    if not raw_root.exists():
        return
    seen = set()
    for p in raw_root.rglob("*.md"):
        parts = p.relative_to(raw_root).parts
        if not parts:
            continue
        rtype = parts[0]
        if rtype in _RAW_TYPES or rtype in seen:
            continue
        seen.add(rtype)
        findings.append({
            "slug": rtype,
            "rule": "raw_type_unknown",
            "severity": "warning",
            "msg": f"raw type '{rtype}' ∉ 封闭 6 类 {_RAW_TYPES}（SCHEMA §2.5）"
        })
```

并在 `run_lint`（lint.py:468-523）的全库级 rule 区，`_check_protocol_stale(...)` 之后（约 line 521）注册一行：

```python
    _check_protocol_stale(cards, manifest, findings)
    _check_raw_type_unknown(root, findings)   # BL-3：raw type 封闭护栏
```

- [ ] **Step 4: 运行验通过**

Run: `python -m pytest tests/test_lint.py::test_check_raw_type_unknown_warns_on_unknown_type tests/test_lint.py::test_check_raw_type_unknown_passes_known_types tests/test_lint.py::test_run_lint_aggregates_raw_type_unknown -v`
Expected: PASS（3 个测试，含端到端 run_lint 聚合）。

- [ ] **Step 5: SCHEMA rule 描述——已在 Task 1 §2.5 护栏小节落地，本 step 不改 §8.5**

> 确认：raw_type_unknown 的 rule 描述已在 Task 1 Step 3 的 §2.5「护栏」小节写明；§8.5（归档/活跃集）不动，保持语义纯净。

- [ ] **Step 6: 回归全绿**

Run: `python -m pytest tests/ -v`
Expected: 全绿（lint 规则 17→18）。

- [ ] **Step 7: Commit**

```bash
git add .claude/skills/llm-wiki/engine/lint.py tests/test_lint.py
git commit -m "feat: lint raw_type_unknown rule——raw type 封闭护栏（BL-3）

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 3: `protocol/adapters/doc.md` 契约桩

**Files:**
- Create: `.claude/skills/llm-wiki/protocol/adapters/doc.md`
- Test: `tests/test_compile.py`（加 `test_doc_adapter_version_nonblank`）

**Interfaces:**
- Produces: doc.md 契约桩（agent 识别 type=doc 时读它）；`compute_adapter_version("doc")` 将返回其 sha256（需文件存在）。

- [ ] **Step 1: 写 RED 测试（doc.md 不存在 → adapter_version 为空）**

在 `tests/test_compile.py` 加：

```python
def test_doc_adapter_version_nonblank():
    """doc.md 契约桩存在 → compute_adapter_version('doc') 返回非空 sha256。
    钉死 doc raw type 的 adapter 桩不被误删（本 task 建文件）。"""
    import compile
    av = compile.compute_adapter_version(".claude/skills/llm-wiki/protocol/adapters", "doc")
    assert av != "", "adapters/doc.md 缺失或为空（doc raw type 无 adapter 桩）"
```

- [ ] **Step 2: 运行验 RED**

Run: `python -m pytest tests/test_compile.py::test_doc_adapter_version_nonblank -v`
Expected: FAIL（doc.md 尚未建 → `compute_adapter_version` 返回 `""`）。

- [ ] **Step 3: 写 doc.md**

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

- [ ] **Step 4: 运行验 GREEN**

Run: `python -m pytest tests/test_compile.py::test_doc_adapter_version_nonblank -v`
Expected: PASS（doc.md 存在 → `compute_adapter_version("doc")` 返回非空 sha256）。

- [ ] **Step 5: Commit**

```bash
git add .claude/skills/llm-wiki/protocol/adapters/doc.md tests/test_compile.py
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
import json
from pathlib import Path

# engine sys.path 由 tests/conftest.py 统一处理（不在此重复 insert）。


def test_clear_ingest_dir_wipes_and_creates(tmp_path):
    import ingest_front
    v = tmp_path
    d = v / ".ingest-in"
    d.mkdir()
    (d / "old.md").write_text("x", encoding="utf-8")
    ingest_front.clear_ingest_dir(v)
    assert d.exists() and list(d.iterdir()) == []  # 清空但目录还在


def test_unique_stem_on_name_collision(tmp_path):
    """同名异扩展输入（note.md + note.docx）暂存不互相覆盖：note→note-1→note-2（spec §5/§9 slug 冲突 -<n>）。"""
    import ingest_front
    d = tmp_path / ".ingest-in"; d.mkdir()
    assert ingest_front._unique_stem(d, "note") == "note"
    (d / "note.md").write_text("x", encoding="utf-8")
    assert ingest_front._unique_stem(d, "note") == "note-1"
    (d / "note-1.md").write_text("x", encoding="utf-8")
    assert ingest_front._unique_stem(d, "note") == "note-2"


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


def _unique_stem(ingest_dir: Path, stem: str) -> str:
    """暂存文件名冲突 → 加 -<n> 后缀保唯一（spec §5/§9 slug 冲突）。
    note.md 已在 → note-1；note-1 也在 → note-2。仅落盘分支调用（ok 类）；
    failed/unsupported 不落盘，id 用 file.stem。"""
    candidate, n = stem, 1
    while (ingest_dir / f"{candidate}.md").exists():
        candidate = f"{stem}-{n}"
        n += 1
    return candidate


def _entry(file: Path, status: str, converter: str = "", stem: str = None) -> dict:
    return {
        "id": stem if stem is not None else file.stem,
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
            stem = _unique_stem(ingest_dir, f.stem)
            (ingest_dir / f"{stem}.md").write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
            entries.append(_entry(f, "ok", "copy", stem=stem))
        elif ext in _EXT_MARKITDOWN or ext in _EXT_MINERU:
            # Task 5/6 接入；骨架阶段标 unsupported 占位（不落盘，id 用 file.stem）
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
Expected: 4 PASS（含 `_unique_stem` 冲突测试）。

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
    md, status, err = ingest_front.convert_markitdown(tmp_path / "x.docx")
    assert md == "# 转出的中文 md"
    assert status == "ok" and err is None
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
    md, status, err = ingest_front.convert_markitdown(tmp_path / "bad.docx")
    assert status == "failed" and md is None and "boom" in err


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


def test_single_failure_does_not_block_others(tmp_path, monkeypatch):
    """单份 markitdown 失败不阻塞其它份（Task 5 continue 行为）。
    从 Task 7 移入——它验的是本 task 的 markitdown continue，非 Task 7 的 converter_version。"""
    import json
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
    assert rc == 0  # 不阻塞（部分 failed 仍 rc=0；全 failed 才 rc=2，Task 7 加）
    idx = json.loads((v / ".ingest-in" / "_index.json").read_text(encoding="utf-8"))
    statuses = sorted(e["status"] for e in idx)
    assert statuses == ["failed", "ok"]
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
    """subprocess 调 markitdown CLI → md。返回 (md|None, status, error|None)。
    status ∈ {ok, failed}（与 convert_mineru 3-tuple 同构，main 统一 if status != "ok"）。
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
        return None, "failed", "markitdown 超时"
    except FileNotFoundError:
        return None, "failed", "markitdown 未安装"
    if result.returncode != 0:
        return None, "failed", result.stderr or f"markitdown rc={result.returncode}"
    return result.stdout, "ok", None
```

并改 `main` 的分流段——把 `elif ext in _EXT_MARKITDOWN or ext in _EXT_MINERU: unsupported` 拆开：

```python
        elif ext in _EXT_MARKITDOWN:
            if not check_markitdown():
                e = _entry(f, "failed", "markitdown-local")
                e["quality_note"] = "markitdown 未安装"
                entries.append(e)
                continue
            md, status, err = convert_markitdown(f)
            if status != "ok":
                e = _entry(f, status, "markitdown-local")
                e["quality_note"] = err or ""
                entries.append(e)
                continue
            stem = _unique_stem(ingest_dir, f.stem)
            (ingest_dir / f"{stem}.md").write_text(md, encoding="utf-8")
            entries.append(_entry(f, "ok", "markitdown-local", stem=stem))
        elif ext in _EXT_MINERU:
            # Task 6 接入；骨架标 unsupported 占位
            entries.append(_entry(f, "unsupported", converter="todo"))
```

- [ ] **Step 4: 运行验通过**

Run: `python -m pytest tests/test_ingest_front.py -v`
Expected: 全 PASS（新 5 个含 test_single_failure + Task 4 的 4 个 = 9 个）。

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
- Produces: `mineru_mode() -> bool`（读 env）、`check_mineru_reachable() -> bool`、`convert_mineru(file) -> (md|None, status, error)`、`_sniff_kind(path) -> str`（文件头 magic 校验，伪二进制拦截）。

> **⚠ Spike 前置 Gate（spike 未完成 → Task 6 不开始）**：MinerU 在线免费 API 的 endpoint / 请求格式 / 响应字段名 / 是否需 token / 同步 or 轮询，spec 标注「实施时核实」。**先手动 spike，产出 4 个确定值填入下方代码，再进 Step 1**——spike 是 Task 6 的硬前置（非可选准备）；未做 spike 则 `_MINERU_ENDPOINT` 仍含 `...`，`convert_mineru` 入口 guard 会直接返 `failed`（见 Step 3 #13），L1 mock 测试需 patch endpoint 绕过 guard、L2 真跑会 FAIL（fail-by-design）。
>
> 1. 注册/登录 mineru.net → 拿 API token（若需）
> 2. 读 https://mineru.net/apiManage/docs，curl 一次小 PDF：
>    ```bash
>    curl -X POST https://mineru.net/api/<实测路径> \
>      -H "Authorization: Bearer <token>" \
>      -F "file=@test.pdf" | jq .
>    ```
> 3. 确认 4 项：POST endpoint URL / 是否需 header token / 响应同步返 md 还是 task_id 需轮询 / md 在 JSON 哪个字段
> 4. 把下方 `_MINERU_ENDPOINT` 改实测值、`convert_mineru` 请求头 / 响应解析改实测格式
>
> **⚠ fail-by-design**：spike 完成前，Task 9 L2 的 `test_mineru_real_pdf_*` 会 FAIL（endpoint 无效），**这是预期的**——完成判据 #2（PDF 质量 L2）在 spike 闭环后才算过。L1 mock 测试不依赖 endpoint，照常 GREEN。下方代码基于「同步 multipart POST → JSON {markdown: ...}」的合理假设，**须按 spike 结果调整**。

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
    monkeypatch.setattr(ingest_front, "_MINERU_ENDPOINT", "https://mineru.net/api/v1/test")  # 绕 endpoint 占位 guard（#13）
    class FakeResp:
        status = 200
        def read(self): return b'{"markdown": "# pdf content\\xe4\\xb8\\xad"}'
        def __enter__(self): return self
        def __exit__(self, *a): pass
    monkeypatch.setattr(ingest_front.urllib.request, "urlopen", lambda req, timeout=300: FakeResp())
    md, status, err = ingest_front.convert_mineru(tmp_path / "x.pdf")
    assert md is not None and "pdf content" in md
    assert "中" in md  # 钉死中文 UTF-8 解码（\\xe4\\xb8\\xad = 中），防 decode 改 ascii 仍过
    assert status == "ok"


def test_convert_mineru_rate_limited(tmp_path, monkeypatch):
    import ingest_front, urllib.error
    monkeypatch.setattr(ingest_front, "_MINERU_ENDPOINT", "https://mineru.net/api/v1/test")  # 绕 endpoint 占位 guard（#13）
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


def test_sniff_blocks_fake_pdf(tmp_path, monkeypatch):
    """伪 PDF（.pdf 但文件头非 %PDF）→ unsupported，不送 MinerU（magic 护栏保护配额）。"""
    import json
    monkeypatch.setattr(ingest_front, "check_mineru_reachable", lambda timeout=5: True)
    v = tmp_path / "vault"; v.mkdir()
    src = tmp_path / "in"; src.mkdir()
    (src / "fake.pdf").write_text("我其实是纯文本", encoding="utf-8")  # 无 %PDF 头
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 0
    idx = json.loads((v / ".ingest-in" / "_index.json").read_text(encoding="utf-8"))
    assert idx[0]["status"] == "unsupported"
    assert "文件头" in idx[0]["quality_note"]
```

- [ ] **Step 2: 运行验失败**

Run: `python -m pytest tests/test_ingest_front.py -v`
Expected: FAIL（`mineru_mode`/`convert_mineru` 不存在）。

- [ ] **Step 3: 实现 MinerU 分支**

在 `ingest_front.py` 顶部 import 加 `import urllib.request, urllib.error`。加函数：

```python
_EXT_TO_KIND = {".pdf": "pdf", ".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg",
                ".gif": "gif", ".bmp": "bmp", ".webp": "webp", ".tiff": "tiff"}


def _sniff_kind(path: Path) -> str:
    """读文件头判二进制实际类型（pdf/图片）；文本/Office ZIP 返回 ''（无 magic 或共用 PK 头）。
    防扩展名误命名送 MinerU 浪费配额（magic 护栏）。"""
    try:
        with open(path, "rb") as f:
            head = f.read(12)
    except OSError:
        return ""
    if head.startswith(b"%PDF"):                                    return "pdf"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):                        return "png"
    if head.startswith(b"\xff\xd8\xff"):                            return "jpeg"
    if head.startswith(b"GIF8"):                                    return "gif"
    if head.startswith(b"BM"):                                      return "bmp"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":               return "webp"
    if head.startswith(b"II*\x00") or head.startswith(b"MM\x00*"):  return "tiff"
    return ""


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
    返回 (md|None, status, error|None)。status ∈ {ok, failed, rate_limited, low_text}。
    ⚠ 请求/响应格式按 spike 结果调整（同步 vs 轮询、字段名、token header）。"""
    if "..." in _MINERU_ENDPOINT:  # 占位未替换（spike 未做）→ 明显报错，防 silent 404（#13）
        return None, "failed", "MinerU endpoint 未填（spike 未做；见 Task 6 Step 0）"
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
            actual = _sniff_kind(f)
            if actual == "" or actual != _EXT_TO_KIND.get(ext):
                # 扩展名与文件头不符（伪 PDF/图片）→ unsupported，不送 MinerU 省配额（magic 护栏）
                e = _entry(f, "unsupported")
                e["quality_note"] = f"扩展名 {ext} 与文件头（{actual or '非二进制'}）不符，跳过 MinerU"
                entries.append(e); continue
            if not mineru_mode():
                # 开关关：PDF/图片走本地 markitdown（图片 markitdown 弱，记 note）
                if not check_markitdown():
                    e = _entry(f, "failed", "markitdown-local"); e["quality_note"] = "markitdown 未安装"
                    entries.append(e); continue
                md, status, err = convert_markitdown(f)
                if status != "ok":
                    e = _entry(f, status, "markitdown-local"); e["quality_note"] = err or ""
                    entries.append(e); continue
                stem = _unique_stem(ingest_dir, f.stem)
                (ingest_dir / f"{stem}.md").write_text(md, encoding="utf-8")
                e = _entry(f, "ok", "markitdown-local", stem=stem)
                if ext in {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tiff", ".webp"}:
                    e["quality_note"] = "图片走 markitdown 本地（INGEST_PDF_BACKEND=markitdown）；可改 agent 视觉"
                entries.append(e)
            elif not mineru_ping_ok:
                # 启动 ping 不可达 → 整支跳过（spec §5：仅中止 pdf/图片分支），不逐份重试网络
                e = _entry(f, "failed", "mineru-online"); e["quality_note"] = "MinerU 启动 ping 不可达（整支跳过）"
                entries.append(e); continue
            else:
                md, status, err = convert_mineru(f)
                if status != "ok":
                    e = _entry(f, status, "mineru-online"); e["quality_note"] = err or ""
                    entries.append(e); continue
                stem = _unique_stem(ingest_dir, f.stem)
                (ingest_dir / f"{stem}.md").write_text(md, encoding="utf-8")
                entries.append(_entry(f, "ok", "mineru-online", stem=stem))
```

并在 `main` 启动自检段（`clear_ingest_dir` 后、扫描前）加（算 `mineru_ping_ok` flag，供循环整支跳过用）：

```python
    if not check_markitdown():
        sys.stderr.write("warning: markitdown 未装（Office/文本将 failed）。pip install 'markitdown[all]'\n")
    mineru_ping_ok = mineru_mode() and check_mineru_reachable()
    if mineru_mode() and not mineru_ping_ok:
        sys.stderr.write("warning: MinerU 在线不可达（PDF/图片分支整支跳过，逐份标 failed）\n")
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
def test_converter_version_recorded(tmp_path, monkeypatch):
    import ingest_front, json
    monkeypatch.setattr(ingest_front, "check_markitdown", lambda: True)
    monkeypatch.setattr(ingest_front, "_markitdown_version", lambda: "0.0.1")
    class FR: stdout, stderr, returncode = "# x", "", 0
    monkeypatch.setattr(ingest_front.subprocess, "run", lambda *a, **k: FR())
    v = tmp_path / "vault"; v.mkdir(); src = tmp_path / "in"; src.mkdir()
    (src / "a.docx").write_bytes(b"x")
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 0  # 有 ok，正常
    idx = json.loads((v / ".ingest-in" / "_index.json").read_text(encoding="utf-8"))
    assert idx[0]["converter_version"] == "0.0.1"


def test_all_failed_returns_nonzero(tmp_path, monkeypatch):
    """全 failed（0 ok）→ rc=2，防 silent 全失败（#7）。
    部分 failed 仍 rc=0（test_single_failure 验，已移 Task 5）。"""
    import ingest_front
    monkeypatch.setattr(ingest_front, "check_markitdown", lambda: True)
    class FR: stdout, stderr, returncode = "", "boom", 1
    monkeypatch.setattr(ingest_front.subprocess, "run", lambda *a, **k: FR())
    v = tmp_path / "vault"; v.mkdir(); src = tmp_path / "in"; src.mkdir()
    (src / "a.docx").write_bytes(b"x")
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 2  # 全 failed → 非 0
```

- [ ] **Step 2: 运行验失败**

Run: `python -m pytest tests/test_ingest_front.py::test_converter_version_recorded tests/test_ingest_front.py::test_all_failed_returns_nonzero -v`
Expected: FAIL——两个都失败（真 RED）：`test_converter_version_recorded`（converter_version 空）+ `test_all_failed_returns_nonzero`（rc=0 非 2，main 末尾 rc=2 保护未加）。

- [ ] **Step 3: 实现 converter_version（`_entry` 加 `version` 参数 + 3 个 ok 调用点）；单份失败不阻塞已由 Task 5/6 continue 保证**

在 `ingest_front.py` 加版本函数（启动取一次 markitdown --version，缓存）：

```python
_MD_VERSION_CACHE = None

def _markitdown_version(force_refresh: bool = False) -> str:
    """启动时取一次 markitdown --version，缓存。失败 → 'unknown'。
    force_refresh=True 绕缓存重取（测试隔离用，防跨 test 复用旧 cache，#8）。"""
    global _MD_VERSION_CACHE
    if _MD_VERSION_CACHE is not None and not force_refresh:
        return _MD_VERSION_CACHE
    try:
        r = subprocess.run(["markitdown", "--version"], capture_output=True,
                           encoding="utf-8", errors="replace", timeout=10)
        _MD_VERSION_CACHE = (r.stdout or r.stderr).strip() or "unknown"
    except Exception:
        _MD_VERSION_CACHE = "unknown"
    return _MD_VERSION_CACHE
```

`_entry` 在 Task 4 加的 `stem` 参数基础上**再加 `version=""` 参数**，填 `converter_version` 字段（完整新签名）：

```python
def _entry(file: Path, status: str, converter: str = "", stem: str = None, version: str = "") -> dict:
    return {
        "id": stem if stem is not None else file.stem,
        "source_path": str(file).replace("\\", "/"),
        "ext": file.suffix.lower(),
        "converter": converter,
        "converter_version": version,
        "converted_at": datetime.date.today().isoformat(),
        "status": status,
        "suggested_type": "",
        "quality_note": "",
    }
```

3 个 ok 落盘调用点补 `version=` 实参（diff 形式，定位 Task 4/5/6 已写的 ok 行）：

```python
# Task 4 md 拷分支
entries.append(_entry(f, "ok", "copy", stem=stem, version="copy"))
# Task 5 markitdown ok 分支
entries.append(_entry(f, "ok", "markitdown-local", stem=stem, version=_markitdown_version()))
# Task 6 mineru ok 分支（开关真分支）
entries.append(_entry(f, "ok", "mineru-online", stem=stem, version="online-free"))
```

并在 `main` 末尾（写 `_index.json` + print 之后、原 `return 0` 前）加 silent 全失败保护（#7）：

```python
    if ok == 0 and entries:
        sys.stderr.write("error: 0 ok（全 failed/unsupported）——检查 markitdown/MinerU 环境\n")
        return 2  # silent 全失败保护；部分 failed 仍 rc=0（单份失败不阻塞）
    return 0
```

> MinerU 无本地版本号，`version="online-free"` 记 API 层；md 拷 `version="copy"`（无转换器）。failed/unsupported 条目 `version` 留空（默认）。单份失败不阻塞由 Task 5/6 每分支 `continue` 已保证，本 task 仅补 converter_version + rc=2 保护。

- [ ] **Step 4: 运行验通过**

Run: `python -m pytest tests/test_ingest_front.py -v`
Expected: 全 PASS。

- [ ] **Step 5: 全量回归**

Run: `python -m pytest tests/ -v`
Expected: 全绿（compile + lint + ingest_front）。

- [ ] **Step 6: Commit**

```bash
git add .claude/skills/llm-wiki/engine/ingest_front.py tests/test_ingest_front.py
git commit -m "feat: ingest_front converter_version + 全 failed rc=2 silent 保护收口

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 8: 文档对齐（web.md 充实 + refs/ingest.md + SKILL.md + vault .gitignore）

**Files:**
- Modify: `.claude/skills/llm-wiki/protocol/adapters/web.md`（补 TODO T4-充实 清洗规则）
- Modify: `.claude/skills/llm-wiki/refs/ingest.md`（第 1 步指向 ingest_front）
- Modify: `.claude/skills/llm-wiki/SKILL.md`（ingest 行注）
- Modify: `.claude/skills/llm-wiki/engine/compile.py`（bootstrap_vault 内联 .gitignore 加 `.ingest-in/`）
- Modify: `tests/test_compile.py`（.gitignore 断言补 `.ingest-in/` + `test_adapter_version_changes_with_content` 契约测）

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
   - **编排成本**：type 识别每份约 1 次 LLM 调用（N 份 ≈ N 次，是本方案主要 token 开销）；超 `compile_batch_limit`（默认 10）分批 commit。归一化（ingest_front）本身是确定性管道，不烧 LLM token。
   - **`.ingest-in/_index.json` 是瞬态 agent 决策清单，不进 manifest**（与 manifest 的 raw_hashes / adapter_version 严格分层；manifest 只记编卡产物，落盘字节口径；spec §9）。
   - 落 raw 后清理 `.ingest-in/` 对应暂存（agent 编排责任）。
```

- [ ] **Step 3: SKILL.md ingest 行注（整行 replacement）**

在 `.claude/skills/llm-wiki/SKILL.md` 5 动词分发表，把 ingest 整行：

```markdown
| `ingest <vault>` | 吃新/改源（四段编译） | `compile.py --plan`→agent 编卡→journal→`--commit <sid>` | refs/ingest.md |
```

替换为（「调 engine」列前置 ingest_front 归一化）：

```markdown
| `ingest <vault>` | 吃新/改源（四段编译） | `ingest_front.py`（归一化 raw）→ `compile.py --plan`→agent 编卡→journal→`--commit <sid>` | refs/ingest.md |
```

- [ ] **Step 4: vault .gitignore 加 .ingest-in/**

真相源：`bootstrap_vault` 在 `compile.py:1379-1380` 内联写新 vault 的 `.gitignore`（**实测文本**——`.session/` 在前，无 `...` 省略号）：

```python
    (root / ".gitignore").write_text(
        ".session/\n.staging/\n.cache/\n.search/\n", encoding="utf-8")
```

加 `.ingest-in/`（瞬态暂存目录）：

```python
    (root / ".gitignore").write_text(
        ".session/\n.staging/\n.ingest-in/\n.cache/\n.search/\n", encoding="utf-8")
```

> **运维提示**：`bootstrap_vault` 内联 `.gitignore` 只对**新建** vault 生效。**已有 vault**（如当前真用的 vault）须手工在其 `.gitignore` 加一行 `.ingest-in/`，否则跑 ingest_front 时暂存目录会被 git tracked。

并同步改 `tests/test_compile.py:1828` 的 .gitignore 断言（**测试盲点 #1**——改 bootstrap 加 `.ingest-in/` 后既有断言不验，需补防回归）：

```python
    # 原：assert ".session/" in gi and ".staging/" in gi and ".cache/" in gi
    assert ".session/" in gi and ".staging/" in gi and ".ingest-in/" in gi and ".cache/" in gi
```

- [ ] **Step 5: 验证 web.md 改动被 adapter_version 捕获**

> 审查纠偏：原方案跑 `compute_protocol_version()`，但该函数只读 AGENTS+SCHEMA、**不读 adapters/**——改 web.md 不影响它。应验 `compute_adapter_version("web")`（这才是被 web.md 内容影响的版本号）。

Run: `python -c "import sys; sys.path.insert(0,'.claude/skills/llm-wiki/engine'); import compile; print(compile.compute_adapter_version('.claude/skills/llm-wiki/protocol/adapters','web')[:12])"`
Expected: 输出 12 位 sha256（非空）。改 web.md 内容 → 重跑此命令 → hash 变。

并把「adapter 内容驱动版本号」钉为自动化契约测（**防人眼对比漏改 #4**）——在 `tests/test_compile.py` 加：

```python
def test_adapter_version_changes_with_content(tmp_path):
    """adapters/<type>.md 内容变 → compute_adapter_version 变（adapter 文件驱动契约，spec §4.3）。"""
    import compile
    ad = tmp_path / "adapters"; ad.mkdir()
    (ad / "web.md").write_text("# v1\n内容一", encoding="utf-8")
    v1 = compile.compute_adapter_version(str(ad), "web")
    (ad / "web.md").write_text("# v1\n内容二（改）", encoding="utf-8")
    v2 = compile.compute_adapter_version(str(ad), "web")
    assert v1 != "", "adapter_version 不应为空"
    assert v1 != v2, "web.md 内容变了，adapter_version 应变"
```

Run: `python -m pytest tests/test_compile.py::test_adapter_version_changes_with_content -v`
Expected: PASS。

- [ ] **Step 6: URL 路径手工验收（spec §10.4，不可自动化）**

> spec §6 把 URL 抓取清洗归为「agent 行为，不单测」，靠端到端手工验收。本 step 是 spec §10.4 验收条目的落点。

拿一个静态文章 URL（如某博客/文档页），手工跑：agent 调 `mcp__web-reader__webReader(url)` → 按 Task 8 Step 1 充实的 `adapters/web.md` 清洗规则去 chrome + 提元数据 → Write `<vault>/raw/web/<id>.md`。然后 `compile.py --plan <vault>` 扫到该 raw → 进 to_compile。确认：raw/web/ 落盘非空、无导航/广告等残 chrome。

- [ ] **Step 7: 全量回归**

Run: `python -m pytest tests/ -v`
Expected: 全绿。

- [ ] **Step 8: Commit**

```bash
git add .claude/skills/llm-wiki/protocol/adapters/web.md .claude/skills/llm-wiki/refs/ingest.md .claude/skills/llm-wiki/SKILL.md .claude/skills/llm-wiki/engine/compile.py tests/test_compile.py
git commit -m "docs: BL-3 文档对齐——web.md 清洗规则充实 + refs/SKILL 指向 ingest_front + .gitignore .ingest-in

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Task 9: L2 集成测试 + fixtures（真跑，CI 跳过）

**Files:**
- Create: `tests/fixtures/`（3 PDF + sample.xlsx + sample.docx + make_pdfs.py + README.md）
- Create: `tests/test_ingest_front_integration.py`（`@pytest.mark.integration`）

**Interfaces:**
- Produces: L2 integration 测试（`pytest -m integration` 跑，默认跳过）。

- [ ] **Step 1: 配 pytest integration marker**

在**现有** `tests/conftest.py`（已存在，含 sys.path 处理；不新建）末尾追加两个函数：

```python
def pytest_configure(config):
    config.addinivalue_line("markers", "integration: L2 真跑测试（需 markitdown 装机 + MinerU 网络），CI 跳过、本地必跑")

def pytest_collection_modifyitems(config, items):
    # 默认不选 integration，需 -m integration 显式跑
    skip_int = pytest.mark.skip(reason="integration 测试，需 -m integration 显式跑")
    for item in items:
        if "integration" in item.keywords and not config.getoption("-m"):
            item.add_marker(skip_int)
```

- [ ] **Step 2: 准备 fixtures（5 份样本：3 PDF + xlsx + docx，落死方案）**

在 `tests/fixtures/` 生成（**落死方案**，不再「实施时落实」）：

- `text_type.pdf`——纯文字单栏。用 reportlab 合成（脚本 `tests/fixtures/make_pdfs.py`，一次性运行产物；reportlab 是**测试数据生成**依赖，不进 engine、不违 Path A 引擎零依赖）：
  ```python
  # make_pdfs.py（合成 text + table；scan 需 ImageMagick，见下）
  from reportlab.lib.pagesizes import A4
  from reportlab.platypus import SimpleDocTemplate, Paragraph, Table
  # text_type.pdf：几个 Paragraph；table_type.pdf：加 Table（2-3 列）
  ```
- `table_type.pdf`——含表格的多栏。reportlab `Table` 画 2-3 列，验 MinerU 输出含 `|`（表格语法保留）。
- `scan_type.pdf`——扫描版（图片型，验 OCR）。reportlab 生成文字 PDF 后，用 ImageMagick 渲染图片再封装：
  ```bash
  magick convert -density 150 text_type.pdf -compress JPEG scan_type.pdf
  ```
  （需 ImageMagick 装机；无则从公开扫描 PDF 取，记来源到 README。）
- `sample.xlsx`——Office L2 用（Step 3 xlsx 测试）。用 openpyxl 合成含数字计算单元格的小表（验 markitdown 取计算值，spec §9）。
- `sample.docx`——Office L2 用（Step 3 docx 测试）。用 python-docx 合成含标题 + 段落 + 表格的小文档（验 markitdown 转 Office 结构）；无 python-docx 则从现成 .docx 取，记来源到 README。

并在 `tests/fixtures/README.md` 记：每份样本的来源/合成命令 + 许可（公开内容优先）+ **明文警告**（spec §6）：

> ⚠ **pytest 全绿 ≠ ingest_front 可用**。L1（mock）全绿只验分流逻辑；新机器须手跑 `pytest -m integration`（L2 真跑 markitdown + MinerU）验真实转换质量，否则 markitdown 未装 / MinerU endpoint 失效 / xlsx 取公式串等质量问题不可见。

- [ ] **Step 3: 写 L2 集成测试**

创建 `tests/test_ingest_front_integration.py`：

```python
import json, shutil
from pathlib import Path
import pytest

# engine sys.path 由 tests/conftest.py 统一处理（不在此重复 insert）。
FIX = Path("tests/fixtures")


@pytest.mark.integration
def test_fixtures_exist():
    """fixture 存在性 gate（#18/#20）：-m integration 跑时若 fixture 缺 → fail（非 skip）。
    防 L2 全 SKIP 被误读为「已覆盖」。区别于 markitdown 未装的环境 skip（各测试内）。"""
    _REQUIRED = ["text_type.pdf", "table_type.pdf", "scan_type.pdf", "sample.xlsx", "sample.docx"]
    _missing = [f for f in _REQUIRED if not (FIX / f).exists()]
    if _missing:
        pytest.fail(f"tests/fixtures 缺 {_missing}——先跑 tests/fixtures/make_pdfs.py（见 README）")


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
    md, status, err = ingest_front.convert_markitdown(docx)
    assert status == "ok" and md is not None and len(md.strip()) > 0, f"markitdown 转 docx 空: {status} {err}"


@pytest.mark.integration
def test_markitdown_real_xlsx(tmp_path):
    """L2: 真跑 markitdown 转 xlsx。需 markitdown 装机 + sample.xlsx fixture。
    spec §9：取计算值口径——若输出公式串（=SUM...）而非计算值，warn 记已知降级（非 fail）。"""
    import ingest_front
    if not ingest_front.check_markitdown():
        pytest.skip("markitdown 未装")
    xlsx = FIX / "sample.xlsx"
    if not xlsx.exists():
        pytest.skip("无 sample.xlsx fixture")
    md, status, err = ingest_front.convert_markitdown(xlsx)
    assert status == "ok" and md is not None and len(md.strip()) > 0, f"markitdown 转 xlsx 空: {status} {err}"
    if "=SUM" in md or "=A" in md:
        pytest.skip(f"xlsx markitdown 输出公式串（spec §9 已知降级，接受）：{md[:60]!r}")  # #11：降级在报告可见，非埋 stdout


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
Expected: 5 个测试跑（fixtures_exist + docx + xlsx + mineru table + mineru scan；fixture 缺则 `fixtures_exist` **fail**（非 skip），markitdown/网络未就绪则其余 skip 报告原因）。**这是 spec §10 验收的「L2 本地手跑通过」**。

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

*Plan 基于 spec v3（`docs/superpowers/specs/2026-07-18-bl3-ingest-front-design.md`）。**经 4 轮对抗审查**：v2 修 15 条（TDD 顺序纠正 / slug 冲突 `-{n}` / lint 签名同构 / MinerU spike 硬化 / fixtures 落死）；**v3 修 14 条测试断言硬化**（.gitignore 断言 / adapter_version 内容驱动契约测 / 正则锁首列防截断 / convert_markitdown+mineru 统一 3-tuple / endpoint 占位 guard / rc=2 silent 全失败保护 / fixture 存在性 gate fail-not-skip / `_markitdown_version` force_refresh 隔离 等，见 commit log）；**v3.1 MinerU 分支加 magic 文件头护栏**（`_sniff_kind`——伪 PDF/图片扩展名 ≠ 文件头 → unsupported 省 MinerU 配额；Office/文本类无 magic 不校验，按 YAGNI）。**唯一剩余执行期 spike**：MinerU 在线 API 协议（Task 6 **前置 Gate**——spike 未完成则 Task 6 不开始）；fixtures 来源 / xlsx 行为已在本 plan 内落死。*
