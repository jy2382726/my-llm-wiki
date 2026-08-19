# BL-53 实施计划（log 账本口径：tokens 估算声明 + raw_bytes 确定性统计字段）

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 修正 log.md 账本口径——`tokens` 字段语义从「实际用量」降级为如实表述「the agent 数量级估算」（编译器即 the agent、无程序化用量接口），并新增 `raw_bytes` 确定性统计字段（engine 按 session raw 清单 stat 求和），使跨批次成本对比有可靠数据轴。消除「粗估值被账本当精确值记载」的口径缺口（历史批次自首轮起 tokens 均为粗估整数）。

**Architecture:** 四 task 线性（产品 repo → vault 侧 → 收口）：T1 协议表述五处（触 pv 一次）→ T2 engine `_append_session_log` 落 raw_bytes（TDD +1 测）→ T3 两 vault pv force migrate → T4 登记册收口 + CLAUDE.md + final review。设计决策（2026-08-19 用户对齐，源自 2026-08-18 AI_模型微调 34 篇入库复盘）：

- **tokens 保留不删、只改语义表述**——历史数据 append-only 保持可比；
- **raw_bytes 与 log 行 `raw:` 清单严格同源**（`log_raw_to_sha`，含 skipped 卡的 raw、多卡共享 raw 去重只计一次）——与 tokens 的 session 级口径对齐（C1），不另立清单；
- **log.md 本体不加口径注释**——>1000 行轮转重置 header 会丢注释，口径钉 SCHEMA §12 文档层；
- **历史 session 行不回填 raw_bytes**（append-only 原则），自本字段引入后的 session 起记录；
- **不为验证造数据写 vault**——单测覆盖写入逻辑，真实链路随下个入库批次自然验证。

**Tech Stack:** Python stdlib（compile 零第三方依赖红线不变）；pytest（`tests/`，conftest 已把 engine 目录加 sys.path）。

## Global Constraints

- **cwd 铁律**：engine/pytest 调用 cwd = 产品 repo 根，vault 由位置参数给；绝不 `cd vault`。
- **pytest 基线**：**281 passed + 5 skipped**（2026-08-19 实测）；本批 +1 测（T2），终态 **282 passed + 5 skipped**（T2 结束全绿才 commit）。
- **lint rule 数保持 23**（本批不加 rule；自验 grep 注意 `tier1_eval_suggested` 含数字，正则须含 `0-9` 否则漏数成 22）。
- **Skill 自闭环铁律**：`protocol/`（AGENTS/SCHEMA）新增文字**不得出现「Path A」等项目术语**（AGENTS/SCHEMA 无此概念、属项目 docs 语境）——以「编译器即 the agent」内联表述；只引协议内章节（本文 §5 / SCHEMA §12）。
- **触 pv 检查点**：T1 改 AGENTS/SCHEMA 字节后 pv 变（T1 内验证）；T3 对两 vault force migrate。**盲刷安全论证**：本变更零编卡规则影响（不改卡内容/字段/判据/type 模板，纯账本与表述层），与 BL-26/48/49 措辞级先例同型，force migrate 不掩盖「该重编」信号。
- **vault git 惯例**：每库 migrate 后立即 `git -C <vault> commit`。
- commit message 末尾**务必**加 `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`（下方模板省略，执行时补上）。
- **review 节奏（用户惯例）**：模块级一次性——T1-T2（产品 repo）一轮、T3（vault 侧）一轮、T4 final whole-branch review（subagent 对抗）；pytest 自验每 task 必需。

## 总览

| Task | 模块 | 内容 | review |
|---|---|---|---|
| T1 | 产品 repo | AGENTS §1③/§5 + SCHEMA §12（tokens 行 + raw_bytes 新行 + model 行）/§16 五处表述（触 pv） | T1-T2 一轮 |
| T2 | 产品 repo | engine `_append_session_log` raw_bytes（TDD +1 测） | 同上 |
| T3 | vault 侧 | 两 vault pv force migrate + lint 复验 + git commit | T3 一轮 |
| T4 | 收口 | 登记册 BL-53 ✅ + CLAUDE.md pytest 行 + final review + 收口 commit | final |

---

### Task 1: 协议表述五处（触 pv）

**Files:**
- Modify: `.claude/skills/llm-wiki/protocol/AGENTS.md`（§1③ tokens bullet / §5 bullet）
- Modify: `.claude/skills/llm-wiki/protocol/SCHEMA.md`（§12 tokens 行 + 新增 raw_bytes 行 + §12 model 行 / §16 C1-b 行）

**Interfaces:** 无代码。行号以语义锚点实读为准（2026-08-19 锚：AGENTS L65/L161、SCHEMA L702-703/L797）。

- [ ] **Step 1: 改前记录 pv**

```bash
python -c "import sys; sys.path.insert(0, r'.claude/skills/llm-wiki/engine'); from compile import compute_protocol_version; print(compute_protocol_version())"
```

记录输出（改前基准）。

- [ ] **Step 2: AGENTS §1③ tokens bullet**

原文：

```markdown
  - `tokens` / `model` 由 the agent 填本次编译实际用量与模型名（`--commit` 从 journal 取值落 log，本文 §5）。
```

替换为：

```markdown
  - `tokens` / `model` 由 the agent 填入（`--commit` 从 journal 取值落 log，本文 §5）；`tokens` 为**数量级估算**（the agent 即编译器，会话内无程序化用量接口可读，填报非精确值）——跨批次确定性成本对比用 `raw_bytes`（engine 按 session raw 清单统计，SCHEMA §12）。
```

- [ ] **Step 3: AGENTS §5 bullet**

原文：

```markdown
- journal 字段 `tokens` / `model` 由 the agent 填入；`compile.py --commit` 从 journal 取值，按 SCHEMA §12 格式追加 `log.md`（`{date, sid, raw_path, sha256, card_ids[], tokens, model}`）。
```

替换为：

```markdown
- journal 字段 `tokens` / `model` 由 the agent 填入（`tokens` 为数量级估算，口径见 SCHEMA §12）；`compile.py --commit` 从 journal 取值，按 SCHEMA §12 格式追加 `log.md`（`{date, sid, raw_path, sha256, card_ids[], tokens, raw_bytes, model}`——`raw_bytes` 由 engine 按 session raw 清单确定性统计，不经 journal、不由 the agent 填报）。
```

- [ ] **Step 4: SCHEMA §12 三行（tokens 行改 + raw_bytes 新行插 + model 行微调）**

tokens 行原文：

```markdown
| `tokens` | LLM token 用量（由 session journal 承载，`compile.py --commit` 从 journal 取值落 log，自身不调 LLM） |
```

替换为（tokens 行改写 + 紧随其后插入 raw_bytes 新行）：

```markdown
| `tokens` | LLM token 用量的 **the agent 估算值**（编译器即 the agent，无程序化用量接口，填报为数量级估算非精确值；由 session journal 承载，`compile.py --commit` 从 journal 取值落 log，自身不调 LLM）。跨批次确定性对比用 `raw_bytes` |
| `raw_bytes` | 本 session 处理的 raw 字节总量（`compile.py --commit` 对 log 行 `raw:` 清单内各 raw 文件 stat 求和——清单为去重后文件路径；确定性统计、不依赖 the agent 填报）。历史 session 行无此字段**不回填**（append-only 原则），自本字段引入后的 session 起记录 |
```

model 行原文（「同上」原指 tokens 行的 journal 承载，被 raw_bytes 新行隔断后字面歧义——**对抗审查 Important #1**，同步展开）：

```markdown
| `model` | 编译模型名（同上，来自 journal） |
```

替换为：

```markdown
| `model` | 编译模型名（由 session journal 承载，`compile.py --commit` 取值落 log） |
```

- [ ] **Step 5: SCHEMA §16 C1-b 行**

字段集 `{date, sid, raw_path, sha256, card_ids[], tokens, model}` 改为 `{date, sid, raw_path, sha256, card_ids[], tokens, raw_bytes, model}`（行内其余逐字不动）。

- [ ] **Step 6: 验证 + 两 commit**

pv 复跑（预期变）；`.venv/Scripts/python.exe -m pytest tests/ -q` → **281 passed + 5 skipped** 全绿（协议文字不影响测试——唯一读真协议文件的 test_lint.py:603 只断言 §2.5 raw type 表，T1 不触及）；自闭环 grep（AGENTS.md + SCHEMA.md 新增行无 `Path A`、`docs/`、`spec`、`BL-`、`LEARNINGS`）。

```bash
git add .claude/skills/llm-wiki/protocol/AGENTS.md
git commit -m "feat(protocol): AGENTS 两处——tokens 降级为估算表述 + §5 字段集加 raw_bytes（BL-53）"
git add .claude/skills/llm-wiki/protocol/SCHEMA.md
git commit -m "feat(protocol): SCHEMA §12/§16——tokens 估算口径 + raw_bytes 字段 + model 行展开（BL-53）"
```

---

### Task 2: engine `_append_session_log` raw_bytes（TDD）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/compile.py`（`_append_session_log` L1489 + 唯一调用点 L1446）
- Test: `tests/test_compile.py`

**Interfaces:**
- Produces: log.md session 条目在 `- tokens:` 与 `- model:` 之间新增 `- raw_bytes: <int>` 行；journal / `journal_append` **不动**（raw_bytes 是 commit 时账本层派生统计，不经 agent）。

- [ ] **Step 1: 写失败测试**（追加到 test_compile.py commit 区；断言锁 tokens→raw_bytes→model 三行序——对抗审查 Minor #2 吸收）

```python
def test_commit_log_raw_bytes(tmp_path):
    """BL-53：log 行记 raw_bytes（session raw 清单 stat 求和，确定性统计；锁 tokens→raw_bytes→model 行序）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    raw_rel = "raw/web/x.md"
    p = v / raw_rel; p.parent.mkdir(parents=True, exist_ok=True)
    payload = "hello 世界"                      # UTF-8 恰 12 字节（6 ASCII + 2 CJK×3）
    p.write_bytes(payload.encode("utf-8"))
    _write_staging_card(v, "foo")
    h_foo = _staging_hash(v, "foo")
    _write_journal(v, sid="s9", card="foo", new_content_hash=h_foo, raw=raw_rel)
    commit_session("s9", str(v))
    log = (v / "wiki" / "log.md").read_text(encoding="utf-8")
    # 三行序列断言：锁行序 + 锁值（_write_journal 默认 tokens=100 / model="m"）
    assert f"- tokens: 100\n- raw_bytes: {len(payload.encode('utf-8'))}\n- model: m" in log
```

另在既有 `test_commit_happy_path_atomic`（L471）的 log 断言处补一行：

```python
    assert "- raw_bytes: 0" in log   # BL-53：无 raw session → 0
```

- [ ] **Step 2: RED 确认**

Run: `.venv/Scripts/python.exe -m pytest tests/test_compile.py -k raw_bytes -v`
Expected: 新测试 FAIL（旧代码 log 无 `- raw_bytes:` 行）。

- [ ] **Step 3: 实现**

`_append_session_log`（L1489）签名加**必传**形参（不用默认值——唯一调用点恒显式传，对抗审查 Minor #5）：

```python
def _append_session_log(log_path, sid, raw_to_sha, card_ids, tokens, models, raw_bytes):
```

entry 构造在 `- tokens:` 行后插入：

```python
        f"- tokens: {tokens}\n"
        f"- raw_bytes: {raw_bytes}\n"
        f"- model: {model_line}\n"
```

调用点（L1446，`if committed:` 块内、`root` 在作用域）调 `_append_session_log` 前算：

```python
        log_raw_bytes = sum((root / r).stat().st_size for r in log_raw_to_sha
                            if (root / r).exists())
```

并传入调用（missing raw 跳过不计——与 `log_raw_to_sha` 对 missing 记 None 的既有防御同型）。

- [ ] **Step 4: GREEN + 全量**

Run: `.venv/Scripts/python.exe -m pytest tests/test_compile.py -k raw_bytes -v` → PASS；`.venv/Scripts/python.exe -m pytest tests/ -q` → **282 passed + 5 skipped**（281+1）。

- [ ] **Step 5: Commit**

```bash
git add .claude/skills/llm-wiki/engine/compile.py tests/test_compile.py
git commit -m "feat(engine): log session 条目记 raw_bytes（session raw 清单 stat 求和，确定性成本统计，BL-53）"
```

---

### Task 3: 两 vault pv force migrate

**Files:** 无产品 repo 改动（vault 内操作）。前置：T1 已触 pv。

- [ ] **Step 1: 回填前 lint**（确认 protocol_stale 出现）

```bash
python .claude/skills/llm-wiki/engine/lint.py vault
python .claude/skills/llm-wiki/engine/lint.py vault-test
```

Expected: 两库各报全卡 `protocol_stale`（2026-08-19 基数：vault **136** 卡 / vault-test **27** 卡，实数以此为准）。

- [ ] **Step 2: force migrate 两库**

```bash
python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version vault --force
python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version vault-test --force
```

- [ ] **Step 3: 复验**——两库 lint `protocol_stale` 清零（vault 应 0 finding；vault-test 若有余项须为既有预存 finding，非本批引入，如实入报告）。

- [ ] **Step 4: vault git commit（两库各自）**

```bash
git -C vault add -A && git -C vault commit -m "chore: protocol_version force migrate（BL-53 协议变更回填）"
git -C vault-test add -A && git -C vault-test commit -m "chore: protocol_version force migrate（BL-53 协议变更回填）"
```

---

### Task 4: 登记册收口 + CLAUDE.md + final review

**Files:**
- Modify: `docs/backlog/future-work-and-tech-debt.md`（BL-53 行 ⬜→✅ + 实施摘要 + 维护日志条目）
- Modify: `CLAUDE.md`（**仅 pytest 事实行** 281→282——状态段纪律：无阶段/事实级变化不加批次段落）

- [ ] **Step 1: 登记册**——BL-53 行 ⬜→✅ + 实施摘要（commits / 测试数 / 关键决策：tokens 保留只改语义、raw_bytes 同源 raw 清单、盲刷安全论证）；维护日志加 2026-08-19 收口条目。

- [ ] **Step 2: CLAUDE.md**——当前状态段 pytest 事实行 `281 passed + 5 skipped` → `282 passed + 5 skipped`，其余不动。

- [ ] **Step 3: final whole-branch review**——subagent 对抗审查整分支（plan commit..HEAD），产出 Critical/Important/Minor + Ready 判定；Important+ 全修（fix 一次收口），Minor 修或登记。

- [ ] **Step 4: 收口 commit + 汇报**

```bash
git add docs/backlog/future-work-and-tech-debt.md CLAUDE.md
git commit -m "docs: BL-53 收口 ✅——log 账本口径修正（tokens 估算 + raw_bytes）+ CLAUDE.md pytest 282"
```

---

## Self-Review 记录（写 plan 时已核，2026-08-19 实读）

- **事实锚点**：`_append_session_log(log_path, sid, raw_to_sha, card_ids, tokens, models)` compile.py:1489、唯一真实调用点 :1446（:1472 为 docstring 提及，非调用）且在 `if committed:` 块（:1439）内；`log_raw_to_sha` :1348-1361——聚合循环在 skipped/suspect 判定**之前**（**含 skipped 卡 raw**）、missing 文件记 None、多卡共享同一 raw **首见保留只记一次**（last-wins 属 `by_card` 层 :1342，清单层不覆盖）；`_write_journal` 有 `raw=None` 形参（tests/test_compile.py:438）；`test_commit_happy_path_atomic` :471、log 断言 :486-488。
- **口径闭环**：raw_bytes 是 log 行 `raw:` 清单的派生统计（stat 求和），不另立清单；与 tokens「session 级含尝试开销」口径对齐（C1）；轮转（`_rotate_log_if_needed`）只在 append 前发生、与字段无交互；归档 `log-YYYY-MM.md` 历史行不回填（append-only）。
- **判别性**：新测试三行序列断言在旧代码下必挂（无 `- raw_bytes:` 行）——L30 教训应用。
- **自闭环**：新增协议文字避开「Path A」等项目术语，以「编译器即 the agent」内联表述；仅引协议内章节。AGENTS/SCHEMA 全文 grep 核过：「实际用量」仅 AGENTS:65 一处（T1 覆盖）；SCHEMA 其余 `tokens` 出现处（:705「token 成本可控」:656「省 token」）非字段声明，不动是正确的。
- **T1 后 281 不变的依据**：唯一读真协议文件的测试 test_lint.py:603 只断言 §2.5 raw type 表（T1 不触及）；若未来协议契约测试扩到 §12 表，此假设需重评。
- **pv 链**：T1 触 → T3 force migrate（vault 136 / vault-test 27）→ T4 收口记录新 pv。
- **pytest 链**：281 →（T2 +1）→ 282；T1 协议文字批跑全量确认 281 不变。
- **边界**：raw 在 commit 前被删（stat miss）→ 跳过不计；无 raw session（`raw: 无`）→ `raw_bytes: 0`（happy path 断言覆盖）；B2 目录式 raw（`raw/<type>/<id>/index.md` 带图）只计清单内文件字节、图不计——与「清单同源」口径自洽。

## 对抗审查记录（落盘前，2026-08-19）

subagent 对抗审查 plan 草案：9 项事实核验全 ✓（签名/行序/唯一调用点、log_raw_to_sha 口径、测试 helper 可运行性、四处协议原文逐字比对、migrate CLI、基线 281+5/23 rule/136 卡/27 卡、12 字节、自闭环、设计漏洞面）。**0 Critical / 1 Important / 4 Minor，全部吸收**：

- **I（吸收→T1 Step 4）**：SCHEMA §12 `model` 行「同上，来自 journal」被 raw_bytes 新行隔断 → model 行措辞同步展开。
- **M2（吸收→T2 Step 1）**：测试断言升级为 tokens→raw_bytes→model 三行序列，锁行序。
- **M3（吸收→T1 Step 4）**：raw_bytes 措辞精确到「log 行 `raw:` 清单内各 raw 文件 stat 求和」。
- **M4（吸收→Self-Review）**：last-wins 在 by_card 层、清单层首见保留的表述修正。
- **M5（吸收→T2 Step 3）**：`_append_session_log` 新形参必传、不用默认值。
