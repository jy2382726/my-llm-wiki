# BL-38 纯派生 topic 卡 origin 误派生根治 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让纯派生 topic 卡的 manifest `origin` 永远为 `manual`——engine helper 加 `card_type` 参数对 topic 短路（四入口统一），协议侧钉 journal `raw` 字段语义。

**Architecture:** 单点改动 `_derive_sources_fields`（compile.py:667）函数体首行加 `if card_type == "topic": return ("manual", {}, "")`，四调用入口（commit/sync/recover/rederive）各传 `card_type`；AGENTS §1③ 给 journal `raw` 字段补语义注（触 protocol_version，两 vault force migrate 回填）。

**Tech Stack:** Python stdlib（compile.py 零第三方 import）/ pytest / Markdown 协议文档（AGENTS.md）。

## Global Constraints

- compile.py **零第三方 import**（stdlib only）；本批只加 topic 短路，**不改** `_derive_sources_fields` 既有 sources/fallback/manual 三分支逻辑。
- **Skill 文档自闭环铁律**：AGENTS 改动**禁引** `BL-#` / spec 路径 / LEARNINGS（grep 验证零命中）；引 SCHEMA §x 可（同属 Skill 协议族，自闭环内）。
- `protocol_version` = sha256(AGENTS.md + SCHEMA.md 字节，CRLF→LF 归一)；AGENTS 字节变 → **触 pv** → 两 vault `--migrate-protocol-version --force` 回填。
- `card_type` 默认 `None` **向后兼容**：既有调用 / 测试不传则行为不变。
- topic 必纯派生（SCHEMA §6.4），是**唯一**可凭 type 硬规则的纯派生 type；concept 不能一刀切（spec §7 已知边界，**不 engine 兜底**）。
- **不加 lint rule**（engine 硬兜底已够）。
- 测试基线：**pytest 227 passed + 5 skipped**（本批目标 +4 → 231）。

---

### Task 1: `_derive_sources_fields` 加 `card_type` 参数 + topic 短路（单测）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py:667-688`（`_derive_sources_fields` 签名 + 函数体首行）
- Test: `tests/test_compile.py`（新增 `test_derive_sources_fields_topic_always_manual`，置于既有 `test_derive_sources_fields_three_branches`（L1908）之后）

**Interfaces:**
- Produces: `_derive_sources_fields(root, sources, fallback_raw=None, card_type=None)` —— 新增关键字参数 `card_type`（默认 `None`，向后兼容）；`card_type == "topic"` 时短路返回 `("manual", {}, "")`，不看 sources / fallback_raw。

- [ ] **Step 1: 写失败测试**

在 `tests/test_compile.py` 的 `test_derive_sources_fields_three_branches`（L1940 结束）之后追加：

```python
def test_derive_sources_fields_topic_always_manual(tmp_path):
    """BL-38：card_type=="topic" → 永远 manual（topic 必纯派生，SCHEMA §6.4 枢纽页机械
    regen 无 raw 锚定），无论 sources / fallback_raw 传什么——短路在 sources 判断之前。"""
    import compile
    root = _setup_minimal_vault(tmp_path)
    _, a_rel = _write_raw(root, "web", "a", "raw A\n")
    # topic + 有 sources + 有 fallback → 仍 manual（短路优先于 sources 分支）
    origin, raw_hashes, av = compile._derive_sources_fields(
        str(root), [a_rel], fallback_raw=a_rel, card_type="topic")
    assert origin == "manual" and raw_hashes == {} and av == ""
    # topic + 无 sources + 有 fallback → manual（BL-38 现场：修复前此处误派生为 raw path）
    origin, raw_hashes, av = compile._derive_sources_fields(
        str(root), [], fallback_raw=a_rel, card_type="topic")
    assert origin == "manual" and raw_hashes == {} and av == ""
    # topic + 无 sources + 无 fallback → manual
    origin, raw_hashes, av = compile._derive_sources_fields(
        str(root), [], card_type="topic")
    assert origin == "manual" and raw_hashes == {} and av == ""
```

- [ ] **Step 2: 跑测试确认失败**

Run: `python -m pytest tests/test_compile.py::test_derive_sources_fields_topic_always_manual -v`
Expected: FAIL（`card_type` 关键字参数不存在 → `TypeError`，或 origin 实际为 `a_rel` 非 `manual`）。

- [ ] **Step 3: 最小实现**

修改 `.claude/skills/llm-wiki/engine/compile.py` 的 `_derive_sources_fields`（L667）。**只动两处**：签名加 `card_type=None`，函数体首行加短路；既有 docstring 加一条 topic bullet，三分支逻辑不动。

签名 + docstring + 首行（L667 起）改为：

```python
def _derive_sources_fields(root, sources, fallback_raw=None, card_type=None):
    """origin / raw_hashes / adapter_version 派生（commit/sync/recover/rederive 四入口统一）。
    前置：`sources` 须为 `_normalize_sources` 归一化后的 list[str]（本 helper 不再归一，调用方负责）。
    - card_type=="topic" → 永远 manual（topic 必纯派生，SCHEMA §6.4 枢纽页机械 regen 无 raw 锚定）；
    - sources 非空：origin=sources[0]、raw_hashes=_derive_raw_hashes(sources)、av=主源 raw_type；
    - sources 空 + fallback_raw（commit/recover 传 journal raw）文件存在：origin=fallback_raw、raw_hashes={}、av=raw_type；
    - 否则：manual / {} / ''。
    recover 调后须将 av 覆盖为 ''（manifest 临时态，下次 commit 重建）。
    origin/av 统一消除「journal raw vs sources[0]」两派；raw_hashes 仍由 _derive_raw_hashes 管。"""
    if card_type == "topic":
        return ("manual", {}, "")
    if sources:
        primary = sources[0].replace("\\", "/")
```

> 注：`if sources:` 及之后的全部既有代码**原样保留不动**——只插入上面两段（签名末尾 `card_type=None` + docstring 一条 bullet + 首行短路）。

- [ ] **Step 4: 跑新测 + 向后兼容确认**

Run: `python -m pytest tests/test_compile.py::test_derive_sources_fields_topic_always_manual tests/test_compile.py::test_derive_sources_fields_three_branches -v`
Expected: 两个都 PASS（新测过；既有三分支测不传 `card_type` → 默认 `None` → 行为不变，向后兼容）。

- [ ] **Step 5: Commit**

```bash
git add .claude/skills/llm-wiki/engine/compile.py tests/test_compile.py
git commit -m "$(cat <<'EOF'
feat(engine): _derive_sources_fields 加 card_type 参数，topic 永远 manual (BL-38 T1)

函数体首行短路：card_type=="topic" → ("manual", {}, "")，不看 sources/fallback_raw。
card_type 默认 None 向后兼容（既有三分支逻辑 + 调用不动）。topic 必纯派生 (SCHEMA §6.4)，
是唯一可凭 type 硬规则的纯派生 type。

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 2: 四入口接线（传 `card_type`）+ 端到端回归测

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py` 四处调用点：
  - commit: L1162-1163（`commit_session` 内）
  - sync: L807（`sync`/注册块内）
  - recover: L1631-1632（`recover` 内）
  - rederive: L1521（`rederive_raw_hashes` 内）
- Test: `tests/test_compile.py`（新增 4 测，置于 `test_commit_origin_uses_sources_not_journal_raw`（L2030）之后）

**Interfaces:**
- Consumes: Task 1 的 `_derive_sources_fields(..., card_type=)`
- Produces: 四入口对 topic 一致产出 `origin="manual"`（commit/recover 由"可能误派生"修为"永远 manual"；sync/rederive 由"碰巧 manual"统一为"显式 manual"，行为不变）

**关键认知（测试设计依据）：** 只有 **commit + recover** 传 `fallback_raw`（行为变化点，可写红→绿测）；**sync + rederive 不传 `fallback_raw`**（topic 无 sources 本就走 manual 分支，接线纯防御、行为不变，靠 reviewer diff + 既有 `test_commit_then_rederive_is_noop` 覆盖）。

- [ ] **Step 1: 写失败测试（commit 回归 — BL-38 主现场）**

在 `tests/test_compile.py` 的 `test_commit_origin_uses_sources_not_journal_raw`（L2030）之后追加：

```python
def test_commit_topic_origin_manual_even_with_journal_raw(tmp_path):
    """BL-38 回归：topic 卡 journal 填 raw → commit 后 manifest origin=manual
    （修复前 fallback_raw 命中 → origin 误设 raw path，BL-37 验收现场）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    (v / "raw" / "web" / "a.md").write_text("raw A\n", encoding="utf-8")
    _write_staging_card(v, "t1", type="topic", title="T")          # topic 卡无 sources
    h = _staging_hash(v, "t1")
    _write_journal(v, sid="s1", card="t1", new_content_hash=h,
                   raw="raw/web/a.md", action="created")           # journal 填 raw（现场）
    commit_session("s1", str(v))
    m = load_manifest(vault_root=str(v))
    assert m["t1"]["origin"] == "manual"          # 非 raw/web/a.md
    assert m["t1"]["raw_hashes"] == {}
    assert m["t1"]["adapter_version"] == ""
```

- [ ] **Step 2: 跑确认失败**

Run: `python -m pytest tests/test_compile.py::test_commit_topic_origin_manual_even_with_journal_raw -v`
Expected: FAIL（`m["t1"]["origin"]` 实际为 `"raw/web/a.md"`，断言 `== "manual"` 失败——commit 接线前 fallback_raw 命中）。

- [ ] **Step 3: 接线 commit + recover（行为修复点）**

修改 `.claude/skills/llm-wiki/engine/compile.py`：

**commit（L1162-1163）**——old:
```python
        origin, raw_hashes, adapter_version = _derive_sources_fields(
            root, _normalize_sources(fm.get("sources")), fallback_raw=raw)
```
new:
```python
        origin, raw_hashes, adapter_version = _derive_sources_fields(
            root, _normalize_sources(fm.get("sources")), fallback_raw=raw,
            card_type=card_type)
```

**recover（L1631-1632）**——old:
```python
            rec_origin, rec_raw_hashes, _ = _derive_sources_fields(
                root, _normalize_sources(rec_fm.get("sources")), fallback_raw=entry.get("raw"))
```
new:
```python
            rec_origin, rec_raw_hashes, _ = _derive_sources_fields(
                root, _normalize_sources(rec_fm.get("sources")), fallback_raw=entry.get("raw"),
                card_type=rec_fm.get("type", ""))
```

- [ ] **Step 4: 跑 commit 回归测确认通过**

Run: `python -m pytest tests/test_compile.py::test_commit_topic_origin_manual_even_with_journal_raw -v`
Expected: PASS。

- [ ] **Step 5: 写 recover 回归测（验证 recover 接线）**

追加（紧接 Step 1 测试之后）：

```python
def test_recover_topic_origin_manual(tmp_path):
    """BL-38：recover topic 卡（journal 填 raw）→ origin=manual（recover 与 commit 同病同治，
    修复前 recover fallback_raw 亦误派生）。构造套 test_recover_derives_multi_source_raw_hashes。"""
    root = _setup_minimal_vault(tmp_path)
    _, a_rel = _write_raw(root, "web", "a", "raw A\n")
    slug = "t1"
    _write_card(root, "topics", slug,
                f'id: {slug}\ntype: topic\ntitle: T\nhash: ""', "# T\n")
    card_hash = compute_file_hash(root / "wiki" / "topics" / f"{slug}.md")
    _write_manifest(root, {})
    _write_journal(root, sid="rec1", card=slug, new_content_hash=card_hash,
                   raw=a_rel, action="created")
    recover(str(root))
    m = load_manifest(root)
    assert m[slug]["origin"] == "manual"          # 非 a_rel
    assert m[slug]["raw_hashes"] == {}
    assert m[slug]["adapter_version"] == ""
```

Run: `python -m pytest tests/test_compile.py::test_recover_topic_origin_manual -v`
Expected: PASS（Step 3 已接 recover 线，topic 短路生效）。若 FAIL（`origin` 实际为 `a_rel`）说明 recover 接线点变量名/位置有误——核对 L1628 `rec_fm` 已解析、`card_type=rec_fm.get("type","")` 传参正确。

- [ ] **Step 6: 写 concept 防误伤测 + rederive 合约锁定测（均应通过）**

追加（紧接 Step 5 测试之后）：

```python
def test_commit_concept_fallback_still_works(tmp_path):
    """BL-38 防回归：concept 卡 sources 空 + journal raw → origin=raw path（fallback 兜底
    保留）。concept 无「必然纯派生」type 保证，可能合法漏 sources，fallback 仍必要——
    证明 topic 短路只命中 topic，未误伤 concept。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    (v / "raw" / "web" / "a.md").write_text("raw A\n", encoding="utf-8")
    _write_staging_card(v, "c1", type="concept", title="C")        # concept 无 sources
    h = _staging_hash(v, "c1")
    _write_journal(v, sid="s1", card="c1", new_content_hash=h,
                   raw="raw/web/a.md", action="created")
    commit_session("s1", str(v))
    m = load_manifest(vault_root=str(v))
    assert m["c1"]["origin"] == "raw/web/a.md"     # fallback 兜底仍工作（非 manual）


def test_rederive_topic_idempotent(tmp_path):
    """BL-38：topic 卡 origin=manual → rederive 无变化。注：rederive 入口不传 fallback_raw
    （topic 无 sources 本就 manual），接线前后均 pass；此测锁定 rederive(topic)→manual 合约
    + 覆盖 rederive 接线点（L1521）被调用。"""
    import compile
    root = _setup_minimal_vault(tmp_path)
    _, a_rel = _write_raw(root, "web", "a", "raw A\n")
    slug = "t1"
    _write_card(root, "topics", slug,
                f'id: {slug}\ntype: topic\ntitle: T\nhash: ""', "# T\n")
    card_hash = compute_file_hash(root / "wiki" / "topics" / f"{slug}.md")
    _write_manifest(root, {"t1": {"type": "topic", "origin": "manual",
                                  "raw_hashes": {}, "content_hash": card_hash,
                                  "adapter_version": "", "protocol_version": "x",
                                  "last_session": "", "updated": ""}})
    assert compile.rederive_raw_hashes(str(root)) == {"rederived": []}
```

Run: `python -m pytest tests/test_compile.py::test_commit_concept_fallback_still_works tests/test_compile.py::test_rederive_topic_idempotent -v`
Expected: 都 PASS。

- [ ] **Step 7: 接线 sync + rederive（防御统一，行为不变）**

修改 `.claude/skills/llm-wiki/engine/compile.py`：

**sync（L807）**——old:
```python
        origin, raw_hashes, adapter_version = _derive_sources_fields(root, sources)
```
new:
```python
        origin, raw_hashes, adapter_version = _derive_sources_fields(
            root, sources, card_type=fm.get("type", ""))
```

**rederive（L1521）**——old:
```python
        new_origin, new_raw_hashes, new_adapter_version = _derive_sources_fields(root, sources)
```
new:
```python
        new_origin, new_raw_hashes, new_adapter_version = _derive_sources_fields(
            root, sources, card_type=fm.get("type", ""))
```

- [ ] **Step 8: 全量回归**

Run: `python -m pytest tests/ -v`
Expected: **231 passed + 5 skipped**（227 + 4 新测），无回归。

- [ ] **Step 9: Commit**

```bash
git add .claude/skills/llm-wiki/engine/compile.py tests/test_compile.py
git commit -m "$(cat <<'EOF'
feat(engine): 四入口传 card_type，topic origin 永远 manual (BL-38 T2)

commit/recover（传 fallback_raw）由"可能误派生"修为"永远 manual"；
sync/rederive（不传 fallback_raw）由"碰巧 manual"统一为"显式 manual"（行为不变）。
+4 端到端测：commit 回归 / recover 回归 / concept fallback 未误伤 / rederive 幂等。

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 3: AGENTS §1③ 钉 journal `raw` 字段语义（**触 protocol_version**）

**Files:**
- Modify: `.claude/skills/llm-wiki/protocol/AGENTS.md:62-63`（§1③ journal 字段 bullet 列表，`action` bullet 后插入 `raw` bullet）

**Interfaces:**
- Produces: 协议输入侧自闭环——agent 编排时知「纯派生卡 journal `raw` 留空」，与 §1②「纯派生卡 origin=manual」输出侧契约闭合。**触 pv**（AGENTS 字节变）。

**自闭环约束：** 改动**禁引** `BL-#` / spec / LEARNINGS；只引 SCHEMA §（同族协议，允许）。

- [ ] **Step 1: 编辑 AGENTS §1③**

old（AGENTS.md L62-63）:
```
  - `action` 标注本次操作（`created` / `updated` / `skipped:conflict` 等，非穷举）。
  - `tokens` / `model` 由 the agent 填本次编译实际用量与模型名（`--commit` 从 journal 取值落 log，本文 §5）。
```
new:
```
  - `action` 标注本次操作（`created` / `updated` / `skipped:conflict` 等，非穷举）。
  - `raw` 仅派生自 raw 的卡填（source / 派生 concept）；**纯派生卡**（topic 枢纽、无 raw 锚定的统领 concept）留空 `""`——engine 对 topic 强制 `origin=manual`（SCHEMA §8.1），填了亦忽略。
  - `tokens` / `model` 由 the agent 填本次编译实际用量与模型名（`--commit` 从 journal 取值落 log，本文 §5）。
```

- [ ] **Step 2: 自闭环验证**

Run: `grep -nE "BL-[0-9]|spec|LEARNINGS|plans/" .claude/skills/llm-wiki/protocol/AGENTS.md`
Expected: 零命中（或仅命中既有的、非本批引入的行——本批新增的 `raw` bullet 须无任何此类引用）。

- [ ] **Step 3: 确认 protocol_version 变化**

Run: `python -c "import sys; sys.path.insert(0, '.claude/skills/llm-wiki/engine'); from compile import compute_protocol_version; print(compute_protocol_version())"`
记录新 pv（与 Task 4 回填对照）。

- [ ] **Step 4: Commit**

```bash
git add .claude/skills/llm-wiki/protocol/AGENTS.md
git commit -m "$(cat <<'EOF'
docs(protocol): AGENTS §1③ 钉 journal raw 字段语义，纯派生卡留空 (BL-38 T3)

与 §1②「纯派生卡 origin=manual」输出侧契约闭合。触 protocol_version
（两 vault 下 task force migrate 回填）。

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 4: 两 vault pv 回填 + 文档 + 全量验收

**Files:**
- Modify: `vault/.compile-manifest.json` + `vault-test/.compile-manifest.json`（pv 字段；独立 git repo，各自 commit）
- Modify: `docs/backlog/future-work-and-tech-debt.md`（BL-38 ⬜→✅ + 完成摘要）
- Modify: `CLAUDE.md`（加 BL-38 段）

**Interfaces:**
- Consumes: Task 3 的新 protocol_version。

- [ ] **Step 1: 两 vault force migrate 回填**

Run（cwd = 产品 repo 根）:
```bash
python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version vault --force
python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version vault-test --force
```
Expected: 两 vault manifest 所有卡 `protocol_version` 刷为 Task 3 记录的新 pv。

- [ ] **Step 2: 两 vault lint 验证 protocol_stale 清零**

Run:
```bash
python .claude/skills/llm-wiki/engine/lint.py vault
python .claude/skills/llm-wiki/engine/lint.py vault-test
```
Expected: `protocol_stale` findings = 0（其余 finding 维持现状，不在本批 scope）。

- [ ] **Step 3: 两 vault manifest 验证 topic origin 全 manual（防回填误动）**

Run:
```bash
python -c "
import json
for v in ['vault','vault-test']:
    m=json.load(open(f'{v}/.compile-manifest.json',encoding='utf-8'))
    bad=[k for k,e in m.items() if e.get('type')=='topic' and e.get('origin')!='manual']
    print(v, 'topic origin dirty:', bad if bad else 'none')
"
```
Expected: 两 vault 都 `topic origin dirty: none`（回填只刷 pv，不动 origin）。

- [ ] **Step 4: 两 vault各自 commit（独立 git repo）**

```bash
cd vault && git add .compile-manifest.json && git commit -m "chore(manifest): BL-38 protocol_version 回填" && cd ..
cd vault-test && git add .compile-manifest.json && git commit -m "chore(manifest): BL-38 protocol_version 回填" && cd ..
```

- [ ] **Step 5: 产品 repo 全量 pytest 终验**

Run: `python -m pytest tests/`
Expected: **231 passed + 5 skipped**。

- [ ] **Step 6: 更新 backlog（BL-38 ⬜→✅）**

在 `docs/backlog/future-work-and-tech-debt.md` 的 BL-38 登记（L133-135 完成记录段）后追加完成标记 + 完成摘要（参考 BL-37 完成条目格式）：engine helper `card_type` 四入口统一 + AGENTS §1③ journal raw 语义 + 触 pv 两 vault 回填 + 4 测；不加 lint rule / concept 边界文档化。

- [ ] **Step 7: 更新 CLAUDE.md**

在「当前状态」BL-37 段之后追加 BL-38 完成段（参考 BL-37 段格式）：要点同 Step 6；注明 lint rule 21 不变、pytest 227→231、protocol_version 回填两 vault。

- [ ] **Step 8: Commit 文档**

```bash
git add docs/backlog/future-work-and-tech-debt.md CLAUDE.md
git commit -m "$(cat <<'EOF'
docs: BL-38 完成登记（topic origin 永远 manual）+ CLAUDE.md 同步

pytest 227→231 passed + 5 skipped；lint rule 21 不变。

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>
EOF
)"
```

---

## 验收清单

- [ ] `_derive_sources_fields(card_type="topic")` 永远返回 `("manual", {}, "")`（Task 1 单测）
- [ ] topic 卡 commit / recover 即使 journal 填 raw，manifest `origin=manual`（Task 2 回归测）
- [ ] concept 卡 fallback 兜底未误伤（Task 2 防误伤测）
- [ ] 四入口接线完整（Task 2 reviewer diff）
- [ ] AGENTS §1③ 自闭环（Task 3 grep 零命中）
- [ ] 两 vault pv 回填 + protocol_stale 清零 + topic origin 全 manual（Task 4）
- [ ] pytest 231 passed + 5 skipped（Task 4 终验）
