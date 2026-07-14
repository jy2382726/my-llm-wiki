# Phase III · M4 库管理命令（F3 删 raw 归档 + F6 --rename + F7 --recover）实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: 用 `superpowers:subagent-driven-development`（推荐，每 Task 派新 subagent + 两段评审）或 `superpowers:executing-plans`（批量 + checkpoint）按 Task 逐个实施。步骤用 `- [ ]` 勾选跟踪。**Task 1（F7 step 0 设计决策）产出须先过我审，才排后续实现 Task。**

**来源 spec：** [`../specs/2026-07-13-phase-iii-backlog.md`](../specs/2026-07-13-phase-iii-backlog.md) §F3（完整规格）/ §F6（骨架）/ §F7（骨架·高风险）。F3 完整规格已定；F6/F7 骨架（核心决策 + 改动范围 + 风险已定），详细规格本 plan 细化。

**Goal:** 为 compile.py 补齐三个库管理命令——`--archive [--apply]` / `--restore <slug>`（F3 软删除/恢复，lint 加 `raw_lost` + `references_archived` 两 rule + `broken_link` 改查 manifest）、`--rename <old> <new>`（F6 slug 改名，迁移 manifest + 全库替换双链 + 旧 slug 入 aliases）、`--recover`（F7 崩溃恢复，session journal 反演收敛 manifest 到与磁盘一致态），全程守 runtime 零依赖。

**Architecture:** 三命令同属库管理命令族，**不走 staging/journal/commit**（§3 staging 仅供编译流程），直接操作文件系统 + manifest，原子性靠 `_write_manifest`（write-temp+os.rename）最后写保证。F3 `--archive` 多文件移动用逐个 `os.replace` + 失败回滚（commit_session 式原子策略）。F6 `--rename` 写新卡 → 改引用 → 删旧卡 → manifest 迁移 + `_write_manifest` 最后写。F7 `--recover` 按磁盘实际状态 + journal 意图逐卡收敛 manifest（四态判定：已落盘前进 / 未触及维持 / 未落盘回退 / 损坏报 suspect），全部基于磁盘真值裁决故幂等。lint `broken_link` 改为先查 manifest archived 集：target=archived slug → 报 `references_archived` 而非 `broken_link`。

**Tech Stack:** Python 3（runtime 零依赖，stdlib 优先：`hashlib`/`datetime`/`pathlib`/`re`/`json`/`os`）+ pytest（dev 依赖）。复用 compile.py 现有 `load_manifest`/`_write_manifest`/`_iter_wiki_cards`/`_TYPE_TO_DIR`/`regen_index`/`parse_card` 与 lint.py 现有 `run_lint`/`_check_broken_link` 架构。

---

## 全局约束

下列为项目级硬约束，每个 Task 隐含包含（引用时只标 §X / 文件，不复述）：

- **语言中文**（根 `CLAUDE.md` 铁律）；代码 / 标识符 / 专有名词（RAG、slug、`--archive`、`--recover`、`manifest`、frontmatter 字段名 `archived`/`archived_at` 等）保留英文。
- **spec 是唯一真相源（当前 v1.5）**：本模块**升 spec 至 v1.6**——F3 归档机制是**新设计决策**（spec 现无归档定性），须先落 spec；F7 附录 C2 `--recover` 语义须精确化（"回滚 manifest 到上一一致态" → "按磁盘实际状态 + journal 意图收敛 manifest 到与磁盘一致态"）。
- **契约纪律（铁律）**：契约变更「**先 spec 后 SCHEMA/AGENTS 后代码**」。T2 spec → T3 SCHEMA → T4 AGENTS → T5+ 代码。
- **双仓 commit 规约**（cwd = 产品 repo 根 `my-llm-wiki/`，每条 bash 命令显式锚定 cwd，LEARNINGS L10）：
  - 产品 repo（spec / plan / LEARNINGS）：`git add <path> && git commit -m "..."`
  - vault repo（SCHEMA / AGENTS / lint / compile / test / 卡）：`git -C vault add <path> && git -C vault commit -m "..."`
- **改 wiki 卡走 `compile.py --commit`**（AGENTS §3）：本模块**不手改 wiki 卡**——F3/F6/F7 是运维命令，直接操作文件系统（移文件 / 改双链 / 收敛 manifest），不走 staging/journal/commit。若需跟进现有 wiki 卡（无），另注。
- **runtime 零依赖**（stdlib 优先）：`--archive`/`--rename`/`--recover` 全用 stdlib（`os.replace`/`hashlib`/`json`/`pathlib`），**不加第三方库**。
- **AGENTS.md <200 行（R2）**：当前 151 行；T4 加 §3.5 库管理命令（~20 行）→ ~171 行，<200 自动维持。
- **TDD**：pytest 在 `vault/.scripts/`（`from compile import` / `from lint import`，同目录直 import）；lint/compile 代码 Task 走 RED→GREEN→commit；fixture 用 pytest 内建 `tmp_path`。
- **CRLF hash 口径**（LEARNINGS L11/L13）：所有算「磁盘态 content_hash」的函数用 `read_bytes()`（落盘字节），**不用** `encode("utf-8")`（内存字符串）。
- **越界守则**：每行改动可追溯到 spec F3/F6/F7 明确需求；「顺手做个 X」默认否决。

---

## 文件结构（落点清单）

| 路径 | 创建/修改 Task | 仓 | 责任 |
|------|-----------|:---:|------|
| `docs/superpowers/specs/2026-07-12-llm-wiki-design.md` | T2（改：§7 加归档定性 + 附录 C2 精确化 + v1.6 changelog） | 产品 | 上位契约（先改） |
| `vault/wiki/SCHEMA.md` | T3（改：§8.1 manifest 加 archived 字段 + §8.5 归档目录与活跃集 + §10.2 活跃集排除） | vault | 卡片契约 |
| `vault/AGENTS.md` | T4（改：加 §3.5 库管理命令） | vault | 编译协议 |
| `vault/.scripts/lint.py` | T6（改：`_check_broken_link` 加 archived 查 manifest + 新增 `_check_raw_lost`/`_check_references_archived` + `run_lint` 注册） | vault | 结构 lint（13→15 rule） |
| `vault/.scripts/test_lint.py` | T5（改：加 raw_lost/references_archived/broken_link-vs-archived 测试） | vault | lint TDD RED |
| `vault/.scripts/compile.py` | T8（`--archive`/`--restore`）/ T9（`--rename`）/ T10（`--recover`）+ T8 main 路由 + `_parse_argv` 扩展 | vault | 库管理命令实现 |
| `vault/.scripts/test_compile.py` | T7（`--archive`/`--restore` RED）/ T9（`--rename` RED）/ T10（`--recover` RED）+ 修正既有 `test_cli_recover_exit1`/`test_cli_rename_exit1` | vault | compile TDD |

**lint rule 枚举演进**：M1/M3 后 13 rule。M4 加 2 rule：`raw_lost`=14、`references_archived`=15。`broken_link` 修改（加 manifest 前置查询）但不加 rule 编号。

**manifest 字段演进**：`archived: bool`（默认 false，归档时写 true）+ `archived_at: <date>`（归档时写、restore 时清）。既有 9 卡条目不含此字段（默认 false = 活跃）。

**CLI 路由演进**：`--recover`/`--rename` 从占位 rc=1 → 实际实现；新增 `--archive [--apply]`/`--restore <slug>`。`_parse_argv` 扩展：`--rename` 吞两个位置参数（old/new）、`--restore` 吞一个（slug）。

---

## Task 序列（依赖序）

**F3 阶段（归档/恢复）**：T1 → T2 → T3 → T4 → T5 → T6 → T7 → T8
**F6 阶段（改名）**：T9
**F7 阶段（崩溃恢复）**：T10
**模块回归**：T11

依赖链内严格顺序：T1 设计过我审 → T2 spec（契约先）→ T3 SCHEMA → T4 AGENTS → T5 lint RED → T6 lint GREEN → T7 compile RED → T8 compile GREEN（--archive/--restore）→ T9 --rename → T10 --recover（基于 T1 设计）→ T11 回归。lint（T5/T6）先于 compile（T7/T8）：`--archive` 依赖 `raw_lost` 检测结果，lint 先落地。

---

### Task 1：F7 step 0 设计文档（方案三 session journal 反演 + 一致性证明）

**Files:** 无代码改动（本 Task = 设计文档 + 过审 gate；设计文本即下方产出）。

**Interfaces:**
- Consumes: spec 附录 C2（`--recover` 语义）+ §4.3（session journal 执行模型）+ 当前 `commit_session` 写顺序（compile.py:908-1053）+ backlog §F7（三方案 trade-off + 推荐倾向）。
- Produces: 方案三设计（四态判定 + 伪代码）+ 崩溃窗口一致性证明 + 幂等性证明 + baseline 缺失降级 + spec C2 精确化建议 + 与 F3 一致性 —— 后续 T2（spec）/ T10（实现）的契约依据。

- [ ] **Step 1：commit_session 写顺序 + 崩溃四窗口定义**

  `commit_session`（compile.py:908-1053）写顺序：
  ```
  读 journal → load_manifest(旧) → [循环: F5校验→bump→os.replace(staging→wiki)] → manifest.update(内存) → regen INDEX → append log → _write_manifest(新, write-temp+os.rename) → journal 清空(write_bytes b"")
  ```

  崩溃四窗口（recover 要处理的全部情况）：

  | 窗口 | 崩溃点 | staging | journal | manifest | wiki | 状态 |
  |------|--------|---------|---------|----------|------|------|
  | **A** | os.replace 前 | 残留 | 非空 | 旧（一致） | 旧（一致） | manifest=wiki=一致；staging 是未落盘的残留 |
  | **B** | 部分 os.replace 后、_write_manifest 前 | 部分残留 | 非空 | 旧 | 部分新 | **死穴**：旧 wiki 卡被 os.replace 覆盖**永久丢失**，manifest≠wiki |
  | **C** | _write_manifest 后、journal 清空前 | 无 | 非空 | 新（一致） | 新（一致） | manifest=wiki=一致；journal 未清 |
  | **D** | journal 清空后 | 无 | 空 | 新（一致） | 新（一致） | 全一致，无事 |

  **窗口 B 是死穴**：旧 wiki 卡被 `os.replace(staging→wiki)` 覆盖后不可逆（staging 已空、旧卡已丢）。纯"回滚 manifest 到上一一致态"不可达——旧卡已不在磁盘。故 recover 语义须从"回滚"改为"收敛到与磁盘一致态"。

- [ ] **Step 2：方案三设计 —— 四态判定 + 伪代码**

  **决策**：session journal 反演（守零依赖、精确到操作级、复用现有 journal）。不选 manifest 快照（快照本身可能损坏 + 额外存储）、不选 git ref（依赖 git，与 Path A 零依赖精神冲突）。

  **recover 语义**：按磁盘实际状态 + journal 意图，逐卡收敛 manifest 到与磁盘一致态。已落盘卡前进（manifest content_hash = 磁盘 hash）、未落盘卡回退（删 staging、manifest 保 baseline）。**一致态客观标准 = manifest[slug].content_hash == 磁盘卡字节 hash**（lint 双向同步本查此）。

  **四态判定**（对 journal 每条 entry，去重后 by_card 取最后一条）：

  对 entry(slug, baseline_content_hash, new_content_hash, action, raw)：

  ```
  type = manifest[slug].type if slug in manifest else (扫 _iter_wiki_cards 找 slug 的 dir)
  card_path = wiki/<type_dir>/<slug>.md
  actual_hash = sha256(card_path.read_bytes()) if card_path.exists() else None
  staging_path = .scripts/.staging/<slug>.md
  staging_exists = staging_path.exists()

  if new_content_hash is None:         # skipped:conflict → 未写 → 跳过（清 staging 若有）
      → [SKIP] 删 staging 若有，manifest 不动

  elif actual_hash is not None:        # 卡在磁盘
      if actual_hash == new_content_hash:
          → [FORWARD] 已落盘（窗口 B/C 已处理）→ manifest[slug].content_hash = new_content_hash
      elif baseline_content_hash and actual_hash == baseline_content_hash:
          → [MAINTAIN] 未触及（窗口 A，卡未被 os.replace）→ manifest 保 baseline，不动
      else:
          → [DEGRADE] baseline 缺失降级 → manifest[slug].content_hash = actual_hash（信磁盘）
  else:                                # 卡不在磁盘
      if action == "created":
          → [ROLLBACK] created 未落盘（本次创建未完成，无旧版可丢）→ 删 staging 若有，manifest 不建
      elif staging_exists:
          → [RECOVER] updated/source 旧版被外部删、staging 新版是唯一副本 → os.replace(staging→wiki) 落盘新版 + manifest=new（救数据，与 commit_session 同构；幂等：重跑 actual=new→FORWARD）
      else:
          → [SUSPECT] 非 created 卡不在磁盘 + staging 不在 → 真损坏（新旧版都没了）→ 报 suspect 人工
  ```

  **recover 函数伪代码**：
  ```python
  def recover(vault_root) -> dict:
      # 1. 收集所有非空 journal，by_card 去重（last wins，按文件名排序）
      # 2. load_manifest(旧)
      # 3. 逐卡四态判定（上述逻辑），收敛 manifest
      # 4. 清所有 staging 残留
      # 5. regen INDEX
      # 6. _write_manifest(收敛后 manifest)    # 最后写（原子）
      # 7. 清空所有 journal（write_bytes b""）
      # 返回 {"recovered": [...], "suspect": [...], "staging_cleaned": int}
  ```

- [ ] **Step 3：崩溃窗口一致性证明（逐窗口 A/B/C/D）**

  **证明目标**：recover 后 manifest[slug].content_hash == 磁盘卡字节 hash（对每张 journal 涉及的卡）。

  **窗口 A（os.replace 前）**：
  - 磁盘状态：卡在 wiki/ 且 = baseline（未被 os.replace 覆盖）；staging 残留。
  - journal entry：new_content_hash = staging 的 hash（未落盘）。
  - 四态判定：actual_hash = sha256(wiki 卡) = baseline_content_hash（卡未变）→ **MAINTAIN**。
  - recover 后：manifest 保 baseline = actual_hash = 磁盘 hash。✅ 一致。
  - staging 残留：删。journal：清空。

  **窗口 B（部分 os.replace 后、_write_manifest 前）—— 死穴**：
  - 磁盘状态：部分卡已被 os.replace 覆盖（wiki 卡 = new，staging 已空）；部分卡未触及（wiki 卡 = baseline，staging 残留）。manifest 仍旧。
  - 对**已覆盖卡**：actual_hash = sha256(wiki 卡) = new_content_hash（os.replace 把 staging 内容写入 wiki）→ **FORWARD** → manifest.content_hash = new_content_hash = 磁盘 hash。✅ 一致。
  - 对**未触及卡**：actual_hash = baseline → **MAINTAIN**。✅ 一致。
  - recover 后：manifest 收敛到与磁盘一致（已覆盖卡前进、未触及卡维持）。✅ 一致。
  - **关键**：旧卡永久丢失不可逆，但 recover 不需要旧卡——它读磁盘真值（新卡）裁决，manifest 前进到匹配磁盘。这正是"收敛"而非"回滚"的语义。

  **窗口 C（_write_manifest 后、journal 清空前）**：
  - 磁盘状态：所有卡已落盘（wiki = new），manifest 已更新（= new），staging 空。journal 未清。
  - 四态判定：actual_hash = new_content_hash → **FORWARD** → manifest.content_hash = new = 磁盘 hash。✅ 一致。
  - recover 后：manifest 已一致（recover 再写一遍 = 幂等）；journal 清空。

  **窗口 D（journal 清空后）**：
  - 磁盘状态：全一致。journal 空。
  - recover：无非空 journal → 检查 staging 残留（无）→ 无事可做。✅ 一致。

  **结论**：四窗口 recover 后 manifest content_hash == 磁盘 hash 均成立。窗口 B 的"旧卡丢失"不阻止一致性——recover 以磁盘为真值收敛 manifest，不依赖旧卡可恢复。

  **异常边界（updated 卡旧版被外部删）**：正常窗口下 updated 卡永在磁盘（窗口 A=baseline、B=new），不走"卡不在磁盘"分支。此分支只在异常触发——wiki 旧卡被外部删（Obsidian 手删 / 同步冲突）+ staging 新版在。created 卡此态 = ROLLBACK（删 staging，无旧版可丢，合理）；但 **updated 卡此态删 staging = 新旧版全丢（数据丢失）**。故 updated 卡此态走 **RECOVER**：`os.replace(staging→wiki)` 落盘新版 + `manifest.content_hash=new`（救数据，与 commit_session 的 os.replace 同构）。recover 后卡在磁盘=new、manifest=new → 一致 ✅。幂等：重跑 actual=new → FORWARD。非 created 卡不在磁盘 + staging 不在 = 真损坏（新旧版都没了）→ SUSPECT。

- [ ] **Step 4：幂等性证明**

  **幂等性**：recover 中途崩溃后重跑 recover，结果与首次跑一致。

  **证明**：recover 全部基于"读磁盘真值"裁决（actual_hash = sha256(磁盘卡字节)），不依赖上次 recover 的中间状态。具体：
  - manifest 读取：recover 开头 `load_manifest` 读当前磁盘 manifest（上次 recover 若写到 _write_manifest 则已是收敛态；若未写到则仍是旧态——两种情况四态判定都读磁盘卡真值裁决，结果一致）。
  - 卡存在性：`card_path.exists()` 读文件系统真值。
  - "卡不在磁盘"判定基于 journal `action`（created vs updated），**不依赖 staging 是否已被 recover 删**——created 卡不在磁盘恒 ROLLBACK（删 staging 若有），updated 卡不在磁盘 + staging 在恒 RECOVER（落盘救数据）。故 recover 自删 staging 后重跑判定不变（created 仍 ROLLBACK、不误报 SUSPECT）——修正了"staging 删除把 ROLLBACK 变 SUSPECT"的幂等漏洞。
  - staging 清理：`staging_dir.glob("*.md")` 读文件系统真值，幂等（已删不复活）。
  - journal 清空：`write_bytes(b"")` 后 journal 为空；重跑时无非空 journal → 跳过。

  故 recover 中途崩溃（如写到 regen INDEX 后、_write_manifest 前）→ 重跑：manifest 仍是旧态（_write_manifest 未执行），但磁盘卡已是新态 → 四态判定仍 FORWARD 已落盘卡 → 收敛到一致。结果与首次跑一致。✅ 幂等。

  **created 未落盘卡的幂等（修正漏洞的关键场景）**：created 卡 X（staging 在、wiki 无、manifest 无）。首次 recover → ROLLBACK 删 X staging。若崩在"清 staging 后、清 journal 前"→ 重跑：X 仍"不在磁盘 + staging 不在"，但 `action=="created"` → 仍 ROLLBACK（**不报 SUSPECT**）。manifest 不建 X（一致）。结果与首次一致。✅ 幂等（修正前此处会误报 SUSPECT，因旧判定用 `staging_exists` 区分 ROLLBACK/SUSPECT，而 recover 自删 staging 改变了判定）。

- [ ] **Step 5：baseline 缺失降级**

  **场景**：journal entry 的 `baseline_content_hash` 为空 / None / 漏填。

  **降级语义**：无法判"actual_hash == baseline"（未触及判定失效）。降级为"只信磁盘 new_hash"——卡在磁盘一律 FORWARD（manifest.content_hash = actual_hash）。

  **一致性**：降级后 manifest.content_hash = actual_hash = 磁盘 hash。✅ 仍一致。
  **精度损失**：失去"是否本次触及"精度——一张未被本次 session 触及但恰好在 wiki/ 的卡（baseline 漏填）会被 FORWARD（manifest content_hash 重写为 actual_hash，值不变但多一次写）。无数据损坏，仅冗余写。

  **实现**：四态判定中 `elif baseline_content_hash and actual_hash == baseline_content_hash` 的 `baseline_content_hash` 真值检查即降级门——baseline 为空/None 时此分支不命中，落到 DEGRADE 分支（actual_hash is not None → manifest.content_hash = actual_hash）。

- [ ] **Step 6：spec C2 精确化建议**

  **当前 spec 附录 C2（line 474）**：
  > 崩溃恢复：`compile.py --recover` —— 检测 staging 残留 / 非空 session journal，清理未提交卡、**回滚 manifest 到上一一致态**；`lint.py` 亦报"卡存在但 manifest 无条目"。

  **建议修订为**：
  > 崩溃恢复：`compile.py --recover` —— 检测 staging 残留 / 非空 session journal，**按磁盘实际状态 + journal 意图收敛 manifest 到与磁盘一致态**（已落盘卡前进、未落盘卡回退），清理 staging 残留、清空 journal；`lint.py` 亦报"卡存在但 manifest 无条目"。

  **理由**：窗口 B 旧卡被 os.replace 覆盖**永久丢失**，使纯"回滚 manifest 到上一一致态"不可达（上一一致态的卡已不在磁盘）。"一致态"的客观标准 = manifest content_hash == 磁盘 hash（lint 双向同步本查此）。recover 以磁盘为真值收敛 manifest，不依赖旧卡可恢复。这是**契约精确化**（口号→可判别规则），非放松——recover 后 lint 仍 0 缺陷（manifest=磁盘一致）。

  **此修订在 T2（spec Task）落盘。**

- [ ] **Step 7：recover 与 F3 --archive 一致性**

  F3 `--archive`/`--restore` 与 F7 `--recover` 同属库管理命令族，设计须一致：

  | 维度 | F3 --archive/--restore | F7 --recover |
  |------|----------------------|--------------|
  | 原子写原语 | `_write_manifest`（write-temp+os.rename） | `_write_manifest`（复用） |
  | manifest 最后写 | 是（移文件 → regen INDEX → manifest 最后写） | 是（收敛 → regen INDEX → manifest 最后写） |
  | 不走 staging/journal | 是（直接移 wiki/↔archive/） | 是（读 journal 但不写 staging/journal，只清） |
  | INDEX regen | 是（移卡后 regen 排除/包含） | 是（收敛后 regen） |
  | 幂等 | --archive 对已归档卡不重复归档 | 全基于磁盘真值裁决 |

  两者共享 `_write_manifest` + "manifest 最后写" + regen INDEX 模式，设计一致。

- [ ] **Step 8：过审 gate（无代码 commit）**

  本 Task 无代码改动，产出 = 上述设计文本（已在本 plan 内）。**验证闭环**：设计过我审 = 🔴🟡 清零（🔵 minor 可在审阅时补）。审过后进 T2。

  **停下等我审**：附本 Task 设计摘要（四态判定 + 一致性证明要点 + spec C2 精确化建议），等我确认后才排 T2。

**验证门 T1：** 方案三设计完整（四态判定 + 伪代码）+ 四窗口一致性证明（A/B/C/D 逐窗口）+ 幂等性证明 + baseline 降级 + spec C2 精确化建议 + F3 一致性。无 TBD。我审过。无 commit。
**风险：** 无（纯设计文档）。

---

### Task 2：spec 归档定性 + 附录 C2 精确化（v1.5 → v1.6 · 契约先于 SCHEMA）

**Files:**
- Modify: `docs/superpowers/specs/2026-07-12-llm-wiki-design.md`（版本号 v1.5→v1.6 + v1.6 changelog + §7 加归档定性 + 附录 C2 精确化）

**Interfaces:**
- Consumes: T1 设计（spec C2 精确化建议 + 归档机制定性）。
- Produces: spec v1.6 归档定性 + C2 精确化条款 —— T3 SCHEMA / T4 AGENTS / T8 compile 的契约依据。

- [ ] **Step 1：版本号 v1.5 → v1.6 + changelog**

  找到 spec 第 4 行：
  ```
  > 版本：v1.5 ｜ 日期：2026-07-13 ｜ 状态：**确定性设计（已收束，待实施）**
  ```
  改为：
  ```
  > 版本：v1.6 ｜ 日期：2026-07-14 ｜ 状态：**确定性设计（已收束，待实施）**
  ```

  在 v1.5 changelog 段（第 15 行）**之后**、`本文档是` 段（第 17 行）**之前**插：
  ```
  > **v1.6 变更**：Phase III · M4 · F3 归档机制定性（§7 加「反向操作：归档/恢复」——raw 失联的单源卡可归档至 `archive/`，manifest 标 `archived`，可恢复；归档卡移出活跃集）+ 附录 C2 `--recover` 语义精确化（"回滚 manifest 到上一一致态" → "按磁盘实际状态 + journal 意图收敛 manifest 到与磁盘一致态"；窗口 B 旧卡被 os.replace 覆盖永久丢失使纯回滚不可达）。
  ```

- [ ] **Step 2：§7 工作流加归档定性**

  找到 §7 的「Query」段（约 line 348）：
  ```
  - **Query**：Agent 读 `INDEX.md` → 沿 `[[wikilinks]]` 精读（甜点区规模内无需向量）。人类经 Obsidian 多路径查找：按 type（`INDEX.md`）/ 主题（标签面板、`topics/` 枢纽页）/ 关系（图谱 + 反链）/ 关键词（全文搜）/ 标签筛（`tag:#x`）/ 曾用名（aliases 命中）/ Agent 路由。
  ```
  在其后加一段：
  ```
  - **反向操作：归档 / 恢复（v1.6）**：删 raw 后，相关单源卡（`raw_hashes` 所有源失联）由 lint `raw_lost` 报告；人工确认后 `compile.py --archive`（默认 dry-run，`--apply` 执行）归档至 `vault/archive/<type>/<slug>.md`（与 `wiki/` 平级），manifest 标 `archived`/`archived_at`。归档卡移出活跃集（INDEX / lint 链接图排除），引用归档卡的活跃卡由 lint `references_archived` 报告。`compile.py --restore <slug>` 可恢复（移回 `wiki/` + 清 `archived`）。多源卡（部分源失联）只警告、不归档；manual 卡（`raw_hashes={}`）不涉及。
  ```

- [ ] **Step 3：附录 C2 --recover 语义精确化**

  找到附录 C2 的崩溃恢复行（约 line 474）：
  ```
  - **崩溃恢复**：`compile.py --recover` —— 检测 staging 残留 / 非空 session journal，清理未提交卡、回滚 manifest 到上一一致态；`lint.py` 亦报"卡存在但 manifest 无条目"（仅对真·未登记卡触发，见 §6）。
  ```
  改为：
  ```
  - **崩溃恢复**：`compile.py --recover` —— 检测 staging 残留 / 非空 session journal，**按磁盘实际状态 + journal 意图收敛 manifest 到与磁盘一致态**（已落盘卡前进、未落盘卡回退），清理 staging 残留、清空 journal；`lint.py` 亦报"卡存在但 manifest 无条目"（仅对真·未登记卡触发，见 §6）。（v1.6 精确化：窗口 B 旧卡被 `os.replace` 覆盖永久丢失，纯"回滚到上一一致态"不可达；"一致态"客观标准 = manifest content_hash == 磁盘卡字节 hash。）
  ```

- [ ] **Step 4：验证（grep 命中 + 无残留旧文）**

  ```bash
  cd /e/AIProject/my-llm-wiki
  grep -n "v1.6" docs/superpowers/specs/2026-07-12-llm-wiki-design.md | head       # 预期命中版本号 + changelog
  grep -n "反向操作：归档" docs/superpowers/specs/2026-07-12-llm-wiki-design.md      # 预期 §7 命中
  grep -n "收敛 manifest 到与磁盘一致态" docs/superpowers/specs/2026-07-12-llm-wiki-design.md  # 预期 C2 命中
  grep -n "回滚 manifest 到上一一致态" docs/superpowers/specs/2026-07-12-llm-wiki-design.md || echo "OK: 旧 C2 语义已替换"
  ```

- [ ] **Step 5：验证闭环（按手册 §1.9）**

  1. 自验：Step 4 grep 四处命中 / 旧文已替换。
  2. `/code-review`（effort=low，纯文档）：扫 diff 查 verbatim 准确 + 新定性自洽。预期 🔴🟡 = 0。
  3. 🔴🟡 清零 → commit；🔵 minor 入 `docs/prompts/phase-iii-minor-backlog.md`。

- [ ] **Step 6：commit（产品仓）**

  ```bash
  git add docs/superpowers/specs/2026-07-12-llm-wiki-design.md && git commit -m "docs(spec): v1.6 — F3 归档定性（§7 反向操作）+ 附录 C2 --recover 语义精确化（收敛到磁盘一致态）"
  ```

**验证门 T2：** spec v1.6 版本号 + changelog + §7 归档定性 + C2 精确化全落盘；旧"回滚 manifest 到上一一致态"已替换。
**风险：** 无（纯文档，契约精确化非新决策——归档机制 backlog §F3 已完整规格，C2 精确化是 T1 设计的 spec 落地）。

---

### Task 3：SCHEMA.md 归档目录 + manifest archived 字段 + 活跃集（契约先于代码）

**Files:**
- Modify: `vault/wiki/SCHEMA.md`（§8.1 manifest 加 archived/archived_at + §8.5 归档目录与活跃集 + §10.2 活跃集排除归档卡）

**Interfaces:**
- Consumes: T2 spec v1.6（归档定性 + C2 精确化）。
- Produces: SCHEMA 归档条款 —— T4 AGENTS / T6 lint / T8 compile 的契约依据。

- [ ] **Step 1：§8.1 manifest 结构加 archived 字段**

  找到 §8.1 的 JSON 示例（约 line 483-491）：
  ```json
  { "<slug>": { "type": "<type>",
                "origin": "<raw_path>" | "manual",
                "raw_hashes": {"<raw_path>": "<sha256>"},
                "content_hash": "<sha256-of-card-file>",
                "adapter_version": "<sha256-of-adapter-md>",
                "last_session": "<sid>",
                "updated": "YYYY-MM-DD" } }
  ```
  改为（加 archived/archived_at）：
  ```json
  { "<slug>": { "type": "<type>",
                "origin": "<raw_path>" | "manual",
                "raw_hashes": {"<raw_path>": "<sha256>"},
                "content_hash": "<sha256-of-card-file>",
                "adapter_version": "<sha256-of-adapter-md>",
                "last_session": "<sid>",
                "updated": "YYYY-MM-DD",
                "archived": false,
                "archived_at": null } }
  ```

  在字段表（约 line 493-502）末尾（`updated` 行之后）加两行：
  ```
  | `archived` | 是否已归档（软删除）；`false`（默认，活跃）或 `true`（归档，移至 `archive/`） |
  | `archived_at` | 归档日期 `YYYY-MM-DD`；`null`（活跃）或归档时写、`--restore` 时清 |
  ```

- [ ] **Step 2：§8 新增 §8.5 归档目录与活跃集**

  在 §8.4（raw 改名/移动，约 line 517-519）之后、§9（矛盾标注，约 line 523）之前插：

  ```markdown
  ### 8.5 归档目录与活跃集（v1.6 · F3）

  **归档目录**：`vault/archive/<type>/<slug>.md`，与 `wiki/` 平级。归档卡原样保留（frontmatter 不改），由 `compile.py --archive` 从 `wiki/<type>/` 移入、`--restore` 移回。

  **活跃集定义**：`wiki/` 内 + manifest `archived != true` 的卡。以下机制以此界定：
  - `regen_index` 只扫 `wiki/`（`_iter_wiki_cards` 不扫 `archive/`）→ INDEX 自动排除归档卡，零额外适配。
  - lint 链接图（orphan 入链计数 / broken_link）只扫 `wiki/` 卡 → 归档卡不参与 orphan 判定、入链不计。
  - lint manifest 反向同步检查（`manifest_dangling_entry`）跳过 `archived=true` 条目：归档卡在 `archive/` 不在 `wiki/`，manifest 保留 `archived=true` 条目作软删除标记，非 dangling。
  - 引用归档卡的活跃卡（`[[archived-slug]]`）由 lint `references_archived` 报告（非 `broken_link`）：`broken_link` 先查 manifest，target 是 `archived=true` 的 slug → 报 `references_archived`。

  **manifest 字段**：`archived: bool`（默认 `false`，归档时 `--archive` 写 `true`）；`archived_at: <date>`（归档时写、`--restore` 时清为 `null`）。既有卡条目不含此字段（默认 `false` = 活跃）。
  ```

- [ ] **Step 3：§10.2 孤儿规则加活跃集排除注释**

  找到 §10.2「入链计数规则」（约 line 564-568）：
  ```
  **入链计数规则**：

  - **只计静态 `[[wikilink]]`**。
  - `INDEX.md` 用**纯文本罗列**（不用 `[[ ]]`），免得每卡被计 1 入链使孤儿失效（见 §11）。
  - Dataview 块**不计**为静态入链。
  ```
  改为（加活跃集排除）：
  ```
  **入链计数规则**：

  - **只计静态 `[[wikilink]]`**。
  - `INDEX.md` 用**纯文本罗列**（不用 `[[ ]]`），免得每卡被计 1 入链使孤儿失效（见 §11）。
  - Dataview 块**不计**为静态入链。
  - **归档卡不计入链 / 不判 orphan**（§8.5 活跃集：归档卡在 `archive/` 不被 `_iter_wiki_cards` 扫描；引用归档卡的活跃卡由 `references_archived` 报告而非计入入链）。
  ```

- [ ] **Step 4：验证（grep 命中）**

  ```bash
  cd /e/AIProject/my-llm-wiki
  grep -n "archived" vault/wiki/SCHEMA.md | head            # 预期 §8.1 + §8.5 命中
  grep -n "8.5 归档目录与活跃集" vault/wiki/SCHEMA.md        # 预期 §8.5 标题命中
  grep -n "归档卡不计入链" vault/wiki/SCHEMA.md              # 预期 §10.2 命中
  ```

- [ ] **Step 5：验证闭环（按手册 §1.9）**

  1. 自验：Step 4 grep 三处命中。
  2. `/code-review`（effort=low，纯文档）：扫 diff 查 verbatim 准确 + §8.5 与 §10.2 一致。预期 🔴🟡 = 0。
  3. 🔴🟡 清零 → commit；🔵 minor 入 backlog。

- [ ] **Step 6：commit（vault 仓）**

  ```bash
  git -C vault add wiki/SCHEMA.md && git -C vault commit -m "docs(schema): §8.1 manifest archived 字段 + §8.5 归档目录与活跃集 + §10.2 活跃集排除（F3 · spec v1.6）"
  ```

**验证门 T3：** SCHEMA §8.1 manifest 含 archived/archived_at + §8.5 归档目录与活跃集 + §10.2 活跃集排除归档卡。
**风险：** 无（纯文档，spec v1.6 的 SCHEMA 落地）。

---

### Task 4：AGENTS.md 加 §3.5 库管理命令（守 <200 行 R2）

**Files:**
- Modify: `vault/AGENTS.md`（加 §3.5 库管理命令 + §3 加 --recover 指针）

**Interfaces:**
- Consumes: T2 spec v1.6 + T3 SCHEMA §8.5。
- Produces: AGENTS §3.5 —— agent 执行库管理命令的协议依据。

- [ ] **Step 1：§3 末尾加 --recover 指针**

  找到 §3 末句（约 line 103，`- 崩溃残留...`）：
  ```
  - 崩溃残留（staging 文件 / 非空 journal）由 `compile.py --recover` 清理；`lint.py` 亦报"卡存在但 manifest 无条目"。
  ```
  改为（加 §3.5 指针）：
  ```
  - 崩溃残留（staging 文件 / 非空 journal）由 `compile.py --recover` 清理（§3.5）；`lint.py` 亦报"卡存在但 manifest 无条目"。
  ```

- [ ] **Step 2：§3 之后加 §3.5 库管理命令**

  在 §3（staging 写卡，约 line 103 之后）、§4（compile 时 confidence，约 line 107 之前）之间插：

  ```markdown
  ## 3.5 库管理命令（归档 / 恢复 / 改名 / 崩溃恢复 · v1.6）

  库管理命令是**运维向操作**（非编译流程），直接操作文件系统 + manifest，**不走 staging/journal/commit**（§3 staging 仅供编译流程）。原子性靠 `_write_manifest`（write-temp+rename）最后写保证。

  - **删 raw → 归档（`compile.py --archive [--apply]`）**：lint `raw_lost` 报告 raw 失联的单源卡（`raw_hashes` 所有源失联）；`--archive` dry-run 列候选 + 断链后果，`--apply` 移卡 `wiki/<type>/` → `archive/<type>/` + manifest 标 `archived`/`archived_at` + regen INDEX。多文件移动逐个 `os.replace`，任一失败回滚已移文件 + manifest 不写。归档卡移出活跃集（§8.5）。多源卡部分失联只警告、不归档；manual 卡不涉及。
  - **恢复（`compile.py --restore <slug>`）**：`archive/<type>/` → `wiki/<type>/` + 清 `archived` + regen INDEX。raw 仍缺则保留 `raw_hashes`（lint 重报 `raw_lost` 提醒，不静默降级 manual）。
  - **改名（`compile.py --rename <old> <new>`）**：迁移 manifest 条目（old→new key）+ 全库替换 `[[old]]`→`[[new]]` + 旧 slug 入新卡 `aliases` 兜底。写新卡 → 改引用 → 删旧卡 → manifest 迁移 + regen INDEX + `_write_manifest` 最后写。
  - **崩溃恢复（`compile.py --recover`）**：检测 staging 残留 / 非空 session journal，按磁盘实际状态 + journal 意图收敛 manifest 到与磁盘一致态（已落盘卡前进、未落盘卡回退），清理 staging 残留、清空 journal。幂等（全基于磁盘真值裁决）。
  ```

- [ ] **Step 3：验证（行数 <200 + grep 命中）**

  ```bash
  cd /e/AIProject/my-llm-wiki
  wc -l vault/AGENTS.md                                    # 预期 <200（~171）
  grep -n "3.5 库管理命令" vault/AGENTS.md                 # 预期命中
  grep -n "收敛 manifest 到与磁盘一致态" vault/AGENTS.md   # 预期命中
  ```

- [ ] **Step 4：验证闭环（按手册 §1.9）**

  1. 自验：Step 3 行数 <200 + grep 两处命中。
  2. `/code-review`（effort=low，纯文档）：扫 diff 查 §3.5 四命令描述自洽 + 与 §3 staging 分工清晰。预期 🔴🟡 = 0。
  3. 🔴🟡 清零 → commit；🔵 minor 入 backlog。

- [ ] **Step 5：commit（vault 仓）**

  ```bash
  git -C vault add AGENTS.md && git -C vault commit -m "docs(agents): §3.5 库管理命令（归档/恢复/改名/崩溃恢复 · F3/F6/F7 · 守 <200 行）"
  ```

**验证门 T4：** AGENTS §3.5 四命令落盘 + 行数 <200 + §3 加 --recover 指针。
**风险：** R2 行数——当前 151 行 + §3.5 约 20 行 = ~171 行，<200 宽裕。

---

### Task 5：test_lint.py 加 raw_lost / references_archived / broken_link-vs-archived 测试（RED）

**Files:**
- Modify: `vault/.scripts/test_lint.py`（加 6 个测试：raw_lost 全失联 / 部分失联 / 合规 + references_archived + 归档卡不触发 orphan + 活跃卡引用归档卡只报 references_archived 不报 broken_link）

**Interfaces:**
- Consumes: T3 SCHEMA §8.5（归档目录 + 活跃集 + manifest archived 字段）。
- Produces: 6 个 RED 测试 —— T6 lint 实现的目标。

- [ ] **Step 1：加 raw_lost + references_archived + broken_link-vs-archived 测试（RED）**

  在 `vault/.scripts/test_lint.py` 末尾加：

  ```python
  # ============================================================================
  # Phase III · M4 · F3 — raw_lost / references_archived / broken_link-vs-archived
  # ============================================================================

  def test_lint_raw_lost_all_sources_lost(tmp_path):
      """F3：单源卡 raw_hashes 所有源失联 → raw_lost（可归档候选）。"""
      v = _setup_lint_vault(tmp_path / "vault")
      _write_card(v, "concepts", "ghost1", _fm("ghost1"), "# ghost\n")
      _write_manifest(v, {
          "ghost1": {"type": "concept", "origin": "raw/web/gone.md",
                     "raw_hashes": {"raw/web/gone.md": "abc"}, "content_hash": "x",
                     "adapter_version": "", "last_session": "", "updated": "2026-07-13"},
      })
      # raw/web/gone.md 不存在 → 全源失联
      findings = run_lint(str(v))
      raw_lost = [f for f in findings if f["rule"] == "raw_lost"]
      assert len(raw_lost) >= 1
      assert raw_lost[0]["slug"] == "ghost1"


  def test_lint_raw_lost_partial_sources_warning(tmp_path):
      """F3：多源卡部分源失联 → raw_lost（警告，部分失联）。"""
      v = _setup_lint_vault(tmp_path / "vault")
      _write_card(v, "concepts", "multi", _fm("multi"), "# multi\n")
      (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
      (v / "raw" / "web" / "exists.md").write_text("raw\n", encoding="utf-8")
      _write_manifest(v, {
          "multi": {"type": "concept", "origin": "raw/web/exists.md",
                    "raw_hashes": {"raw/web/exists.md": "abc", "raw/web/gone.md": "def"},
                    "content_hash": "x", "adapter_version": "",
                    "last_session": "", "updated": "2026-07-13"},
      })
      findings = run_lint(str(v))
      raw_lost = [f for f in findings if f["rule"] == "raw_lost" and f["slug"] == "multi"]
      assert len(raw_lost) >= 1   # 部分失联也报


  def test_lint_raw_lost_all_present_no_finding(tmp_path):
      """F3：单源卡 raw_hashes 所有源存在 → 不报 raw_lost。"""
      v = _setup_lint_vault(tmp_path / "vault")
      _write_card(v, "concepts", "ok", _fm("ok"), "# ok\n")
      (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
      (v / "raw" / "web" / "ok.md").write_text("raw\n", encoding="utf-8")
      _write_manifest(v, {
          "ok": {"type": "concept", "origin": "raw/web/ok.md",
                 "raw_hashes": {"raw/web/ok.md": "abc"}, "content_hash": "x",
                 "adapter_version": "", "last_session": "", "updated": "2026-07-13"},
      })
      findings = run_lint(str(v))
      assert not any(f["rule"] == "raw_lost" and f["slug"] == "ok" for f in findings)


  def test_lint_references_archived(tmp_path):
      """F3：活跃卡 [[archived-slug]] 指向归档卡 → references_archived（非 broken_link）。"""
      v = _setup_lint_vault(tmp_path / "vault")
      _write_card(v, "concepts", "active1", _fm("active1"),
                  "# active\n引用 [[archived-card]]\n")
      _write_manifest(v, {
          "active1": {"type": "concept", "origin": "manual", "raw_hashes": {},
                      "content_hash": "x", "adapter_version": "",
                      "last_session": "", "updated": "2026-07-13"},
          "archived-card": {"type": "concept", "origin": "raw/web/gone.md",
                            "raw_hashes": {"raw/web/gone.md": "abc"}, "content_hash": "y",
                            "adapter_version": "", "last_session": "",
                            "updated": "2026-07-13", "archived": True, "archived_at": "2026-07-13"},
      })
      findings = run_lint(str(v))
      rules = {f["rule"] for f in findings if f["slug"] == "active1"}
      assert "references_archived" in rules
      assert "broken_link" not in rules   # 归档卡不报 broken_link


  def test_lint_archived_card_not_orphan(tmp_path):
      """F3：归档卡（在 archive/ 不在 wiki/）不被 _iter_wiki_cards 扫到 → 不触发 orphan/missing。"""
      v = _setup_lint_vault(tmp_path / "vault")
      # archive/ 有一张卡（不在 wiki/，故 _iter_wiki_cards 不扫到）
      (v / "archive" / "concepts").mkdir(parents=True, exist_ok=True)
      (v / "archive" / "concepts" / "archived1.md").write_text(
          f"---\n{_fm('archived1')}\n---\n# archived\n", encoding="utf-8")
      _write_manifest(v, {
          "archived1": {"type": "concept", "origin": "manual", "raw_hashes": {},
                        "content_hash": "x", "adapter_version": "",
                        "last_session": "", "updated": "2026-07-13",
                        "archived": True, "archived_at": "2026-07-13"},
      })
      findings = run_lint(str(v))
      # 归档卡不在 wiki/ → 不被扫到 → 不触发 orphan / manifest_missing / manifest_dangling
      assert not any(f["slug"] == "archived1" and f["rule"] == "orphan" for f in findings)
      assert not any(f["slug"] == "archived1" and f["rule"] == "manifest_dangling_entry" for f in findings)


  def test_lint_broken_link_not_archived(tmp_path):
      """F3：[[nonexistent]] 真·断链（非归档卡）→ 仍报 broken_link（不受 archived 影响）。"""
      v = _setup_lint_vault(tmp_path / "vault")
      _write_card(v, "concepts", "card1", _fm("card1"),
                  "# c\n链到 [[truly-nonexistent]]\n")
      _write_manifest(v, {
          "card1": {"type": "concept", "origin": "manual", "raw_hashes": {},
                    "content_hash": "x", "adapter_version": "",
                    "last_session": "", "updated": "2026-07-13"},
      })
      findings = run_lint(str(v))
      rules = {f["rule"] for f in findings if f["slug"] == "card1"}
      assert "broken_link" in rules
      assert "references_archived" not in rules
  ```

- [ ] **Step 2：跑测试，确认失败**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_lint.py -k "raw_lost or references_archived or archived_card_not_orphan or broken_link_not_archived" -v
  ```
  预期：FAIL（`raw_lost`/`references_archived` rule 未实现 → 无 finding → 断言失败；`broken_link` 对归档卡仍误报）。

- [ ] **Step 3：验证闭环（按手册 §1.9）**

  1. 自验：Step 2 测试 RED（预期失败）。
  2. `/code-review`（effort=low，仅测试代码）：扫 diff 查 fixture 自洽 + 断言意图清晰。预期 🔴🟡 = 0（测试代码，RED 是预期）。
  3. 🔴🟡 清零 → commit；🔵 minor 入 backlog。

  > **注**：本 Task 是 RED（测试先行），测试失败是预期。commit 时测试为 RED 状态（TDD 约定：RED commit → GREEN commit 分离）。

- [ ] **Step 4：commit（vault 仓）**

  ```bash
  git -C vault add .scripts/test_lint.py && git -C vault commit -m "test(lint): raw_lost/references_archived/broken_link-vs-archived 测试 RED（F3）"
  ```

**验证门 T5：** 6 个测试 RED（raw_lost 全失联/部分失联/合规 + references_archived + 归档卡不触发 orphan + 真·断链仍报 broken_link）。
**风险：** 无（RED 是 TDD 预期）。

---

### Task 6：lint.py 实现 raw_lost + references_archived + broken_link 改查 manifest（GREEN）

**Files:**
- Modify: `vault/.scripts/lint.py`（`_check_broken_link` 加 archived_slugs 参数 + 新增 `_check_raw_lost`/`_check_references_archived` + `run_lint` 注册 + import `_TYPE_TO_DIR`）

**Interfaces:**
- Consumes: T5 RED 测试 + T3 SCHEMA §8.5（活跃集 + manifest archived）。
- Produces: lint 15 rule（13 + raw_lost + references_archived）；`broken_link` 改为先查 manifest archived 集。

- [ ] **Step 1：import `_TYPE_TO_DIR`（raw_lost 查 raw 路径用）**

  找到 lint.py 的 import 区（约 line 39-40）：
  ```python
  from compile import (build_link_index, load_manifest, parse_card, _iter_wiki_cards,
                       _regen_topics_two_zones, _write_manifest)
  ```
  改为（加 `_TYPE_TO_DIR`，raw_lost 不直接用但 archive 路径推导备用）：
  ```python
  from compile import (build_link_index, load_manifest, parse_card, _iter_wiki_cards,
                       _regen_topics_two_zones, _write_manifest)
  ```

  > 注：`_TYPE_TO_DIR` 实际不需要在 lint 中直接 import（raw_lost 只查 `raw/<key>` 文件存在性，不查 type→dir）。import 行不变。

- [ ] **Step 2：`_check_broken_link` 加 archived_slugs 参数 + references_archived 分流**

  找到 `_check_broken_link`（约 line 274-293），替换为：
  ```python
  def _check_broken_link(c, slugs, alias_to_slug, archived_slugs, findings):
      """broken_link：[[x]] 经 slug 精确或 alias 大小写不敏感未命中。severity=error。
      冲突 alias（歧义）不报 broken_link（保守，brief §4）。
      F3：target 是 archived slug（manifest archived=true）→ 报 references_archived（非 broken_link）。
      扫描前先 _strip_fenced_blocks 移除围栏代码块（SCHEMA §10.2）。"""
      body = _strip_fenced_blocks(c["body"])
      seen = set()
      for raw in _extract_links(body):
          target = _link_target(raw)
          if not target or target in seen:
              continue
          if target in slugs:
              continue
          low = target.lower()
          if low in alias_to_slug:
              continue  # 解析命中（含歧义 None 哨兵，保守不报）
          seen.add(target)
          if target in archived_slugs:
              findings.append({"rule": "references_archived", "slug": c["slug"],
                               "severity": "warning",
                               "msg": f"引用归档卡 [[{target}]]（已移至 archive/）"})
          else:
              findings.append({"rule": "broken_link", "slug": c["slug"],
                               "severity": "error",
                               "msg": f"断链 [[{target}]] 未命中现存卡 / alias"})
  ```

- [ ] **Step 3：`_check_manifest_dangling` 跳过 archived + 新增 `_check_raw_lost`**

  先改既有 `_check_manifest_dangling`（约 line 361-377）——归档卡在 `archive/` 不在 `wiki/`，manifest 保留 `archived=true` 条目作软删除标记，不应报 dangling（T5 `test_lint_archived_card_not_orphan` 第 574 行断言归档卡不触发 `manifest_dangling_entry`）。在 `for slug, entry in manifest.items():` 循环开头加 archived 跳过：
  ```python
      for slug, entry in manifest.items():
          if isinstance(entry, dict) and entry.get("archived"):
              continue                    # F3：归档卡在 archive/ 不在 wiki/，非 dangling
          if slug not in cards_by_slug:
              ...
  ```
  docstring 末尾补一句：`F3：archived=true 条目跳过（归档卡在 archive/，非 dangling）。`

  然后在 `_check_manifest_dangling` 之后（约 line 377 之后）加 `_check_raw_lost`：

  ```python
  def _check_raw_lost(manifest, vault_root, findings):
      """raw_lost：卡 raw_hashes 键指向的 raw 文件不存在 → finding（F3）。
      全源失联 = 可归档候选（warning）；部分失联 = 警告（warning）；manual 卡（raw_hashes={}）不涉及。
      severity=warning。扫描 manifest 条目（不扫 wiki 卡），故无需 cards 参数。"""
      root = Path(vault_root)
      for slug, entry in manifest.items():
          if not isinstance(entry, dict):
              continue
          if entry.get("archived"):
              continue  # 已归档卡不报 raw_lost
          raw_hashes = entry.get("raw_hashes", {})
          if not raw_hashes:
              continue  # manual 卡不涉及
          lost = [rp for rp in raw_hashes.keys() if not (root / rp).exists()]
          if not lost:
              continue
          if len(lost) == len(raw_hashes):
              findings.append({"rule": "raw_lost", "slug": slug,
                               "severity": "warning",
                               "msg": f"raw 全源失联（{', '.join(lost)}）→ 可归档候选（--archive）"})
          else:
              findings.append({"rule": "raw_lost", "slug": slug,
                               "severity": "warning",
                               "msg": f"raw 部分失联（{', '.join(lost)}）→ 仅警告，不归档"})
  ```

  > 注：`references_archived` 的检测已合并到 `_check_broken_link`（target 是 archived slug → 报 references_archived 而非 broken_link）。不单独建 `_check_references_archived` 函数——`broken_link` 扫描时顺带分流，DRY。

- [ ] **Step 4：`run_lint` 注册 raw_lost + 传 archived_slugs 给 broken_link**

  找到 `run_lint`（约 line 413-461），在 manifest 加载后构建 archived_slugs，传给 `_check_broken_link`，并注册 `_check_raw_lost`。

  找到 `run_lint` 内逐卡 rule 循环中的 `_check_broken_link` 调用（约 line 449）：
  ```python
          _check_broken_link(c, slugs, alias_to_slug, findings)
  ```
  改为（加 archived_slugs）：
  ```python
          _check_broken_link(c, slugs, alias_to_slug, archived_slugs, findings)
  ```

  找到 `run_lint` 内全库级 rule 区（约 line 454-459），在 `_check_manifest_dangling` 之后加 `_check_raw_lost`：
  ```python
      _check_tag_near_dup(cards, findings)
      manifest = load_manifest(root)   # 缓存：manifest_missing 与 manifest_dangling 共用
      _check_manifest_missing(cards, manifest, findings)
      _check_manifest_dangling(cards, manifest, findings)
      _check_raw_lost(manifest, root, findings)
      _check_confidence_collapse(cards, findings)
      _check_tier1_index(root, findings)
  ```

  在 `manifest = load_manifest(root)` 之后、`_check_manifest_missing` 之前加 archived_slugs 构建：
  ```python
      _check_tag_near_dup(cards, findings)
      manifest = load_manifest(root)   # 缓存：manifest_missing 与 manifest_dangling 共用
      archived_slugs = {s for s, e in manifest.items()
                        if isinstance(e, dict) and e.get("archived")}
      _check_manifest_missing(cards, manifest, findings)
      _check_manifest_dangling(cards, manifest, findings)
      _check_raw_lost(manifest, root, findings)
      _check_confidence_collapse(cards, findings)
      _check_tier1_index(root, findings)
  ```

  并在逐卡循环之前（`for c in cards:` 之前）确保 `archived_slugs` 已构建。检查 `run_lint` 的执行顺序：`manifest = load_manifest(root)` 在全库级 rule 区（逐卡循环之后），而 `_check_broken_link` 在逐卡循环内。须把 `archived_slugs` 构建移到逐卡循环之前。

  找到 `run_lint` 的 `# 逐卡 rule` 注释（约 line 443），在其之前加 manifest 加载 + archived_slugs 构建：
  ```python
      # config（stale 阈值）
      config = _load_lint_config(root)

      # manifest + archived_slugs（broken_link 查归档卡用，F3）
      manifest = load_manifest(root)
      archived_slugs = {s for s, e in manifest.items()
                        if isinstance(e, dict) and e.get("archived")}

      # 逐卡 rule
      for c in cards:
  ```

  并在全库级 rule 区删去重复的 `manifest = load_manifest(root)`（已前移）。找到全库级区：
  ```python
      _check_tag_near_dup(cards, findings)
      manifest = load_manifest(root)   # 缓存：manifest_missing 与 manifest_dangling 共用
      archived_slugs = {s for s, e in manifest.items()
                        if isinstance(e, dict) and e.get("archived")}
      _check_manifest_missing(cards, manifest, findings)
  ```
  改为（manifest 已前移，删重复加载）：
  ```python
      _check_tag_near_dup(cards, findings)
      _check_manifest_missing(cards, manifest, findings)
  ```

- [ ] **Step 5：更新 lint.py docstring 检查清单（13→15 rule）**

  找到 lint.py docstring（约 line 16-31）的检查清单，在末尾（`topic_structure` 行之后）加：
  ```
      - raw_lost（卡 raw_hashes 指向的 raw 文件不存在；全源失联=可归档候选，部分失联=警告）
      - references_archived（活跃卡 [[slug]] 指向归档卡；broken_link 改查 manifest 分流）
  ```

- [ ] **Step 6：跑测试通过（GREEN）**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_lint.py -v
  ```
  预期：PASS（6 个新 F3 测试 + 全部既有测试绿）。

- [ ] **Step 7：lint 全库（真实 vault，0 新缺陷）**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py
  ```
  预期：0 新缺陷（真实 9 卡全 origin=manual → raw_hashes={} → raw_lost 不触发；无归档卡 → references_archived 不触发）。

- [ ] **Step 8：验证闭环（按手册 §1.9）**

  1. 自验：Step 6 pytest PASS + Step 7 lint 0 新缺陷。
  2. `/code-review`（effort=medium）：重点核：`broken_link` archived 分流正确（archived target → references_archived，非 archived → broken_link）；`raw_lost` 全源/部分失联判定（`len(lost) == len(raw_hashes)`）；归档卡跳过 raw_lost + manifest_dangling（archived=true 条目）；manifest 前移无重复加载；archived_slugs 构建在逐卡循环前。
  3. 🔴🟡 → 本 Task 内修复 → 重跑确认清零。
  4. 🔵 minor → 入 backlog。
  5. 闭环判据：pytest PASS + lint 0 新缺陷 + /code-review 🔴🟡 清零。

- [ ] **Step 9：commit（vault 仓）**

  ```bash
  git -C vault add .scripts/lint.py && git -C vault commit -m "feat(lint): raw_lost + references_archived 规则 + broken_link 改查 manifest archived（F3 · 13→15 rule）"
  ```

**验证门 T6：** 6 个 F3 测试 GREEN + 既有全绿 + lint 全库 0 新缺陷 + broken_link 正确分流归档卡。
**风险：** `run_lint` 内 manifest 加载前移须删重复——否则双重加载（不影响正确性但冗余，🟡 important）。

---

### Task 7：test_compile.py 加 --archive / --restore 测试（RED）

**Files:**
- Modify: `vault/.scripts/test_compile.py`（加 6 个测试：--archive dry-run / --apply 归档 / --restore 恢复 / 原子性回滚 / 多源卡不归档 / INDEX 排除归档卡）

**Interfaces:**
- Consumes: T6 lint raw_lost（`--archive` 扫 raw_lost 候选）+ T3 SCHEMA §8.5（archive/ 目录 + manifest archived）。
- Produces: 6 个 RED 测试 —— T8 compile 实现的目标。

- [ ] **Step 1：加 --archive / --restore 测试（RED）**

  在 `vault/.scripts/test_compile.py` 末尾加：

  ```python
  # ============================================================================
  # Phase III · M4 · F3 — compile.py --archive / --restore（TDD RED）
  # ============================================================================
  from compile import archive_cards, restore_card


  def _write_card_with_raw(root, type_dir, slug, raw_type, raw_name,
                           fm_extra="", body="# t\n"):
      """建卡 + 对应 raw + manifest 条目（origin=raw, raw_hashes={raw: hash}）。返回 raw_rel。"""
      _write_card(root, type_dir, slug,
                  f'id: {slug}\ntype: {type_dir[:-1]}\n{fm_extra}hash: ""', body)
      _, raw_rel = _write_raw(root, raw_type, raw_name, f"raw for {slug}\n")
      h = compute_raw_hash(root / raw_rel)
      _write_manifest(root, {
          slug: {"type": type_dir[:-1], "origin": raw_rel,
                 "raw_hashes": {raw_rel: h}, "content_hash": "x",
                 "adapter_version": "", "last_session": "", "updated": "2026-07-13"},
      })
      return raw_rel


  def test_archive_dry_run_lists_candidates(tmp_path):
      """F3：--archive（无 --apply）→ 列候选 + 不移文件 + manifest 不改。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      raw_rel = _write_card_with_raw(v, "concepts", "ghost", "web", "ghost-raw")
      (v / raw_rel).unlink()   # 删 raw → 全源失联
      result = archive_cards(str(v), apply=False)
      assert "ghost" in result["candidates"]
      assert result["archived"] == []
      # 文件未移
      assert (v / "wiki" / "concepts" / "ghost.md").exists()
      assert not (v / "archive" / "concepts" / "ghost.md").exists()
      # manifest 未改
      m = load_manifest(vault_root=str(v))
      assert m["ghost"].get("archived") is not True


  def test_archive_apply_moves_and_marks_manifest(tmp_path):
      """F3：--archive --apply → 移卡到 archive/ + manifest 标 archived + INDEX 排除。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      raw_rel = _write_card_with_raw(v, "concepts", "ghost", "web", "ghost-raw")
      (v / raw_rel).unlink()
      result = archive_cards(str(v), apply=True)
      assert "ghost" in result["archived"]
      # 文件已移
      assert not (v / "wiki" / "concepts" / "ghost.md").exists()
      assert (v / "archive" / "concepts" / "ghost.md").exists()
      # manifest 标 archived
      m = load_manifest(vault_root=str(v))
      assert m["ghost"]["archived"] is True
      assert m["ghost"]["archived_at"] is not None
      # INDEX 排除归档卡
      idx = (v / "wiki" / "INDEX.md").read_text(encoding="utf-8")
      assert "ghost" not in idx


  def test_restore_moves_back_and_clears_archived(tmp_path):
      """F3：--restore <slug> → 移回 wiki/ + 清 archived + INDEX 重新包含。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      raw_rel = _write_card_with_raw(v, "concepts", "ghost", "web", "ghost-raw")
      (v / raw_rel).unlink()
      archive_cards(str(v), apply=True)
      # restore
      result = restore_card(str(v), "ghost")
      assert "ghost" in result["restored"]
      assert (v / "wiki" / "concepts" / "ghost.md").exists()
      assert not (v / "archive" / "concepts" / "ghost.md").exists()
      m = load_manifest(vault_root=str(v))
      assert m["ghost"].get("archived") is not True
      assert m["ghost"].get("archived_at") is None
      idx = (v / "wiki" / "INDEX.md").read_text(encoding="utf-8")
      assert "ghost" in idx


  def test_archive_skips_multi_source_partial_loss(tmp_path):
      """F3：多源卡部分失联 → 不归档（仅 lint 警告）。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      _, raw1 = _write_raw(v, "web", "r1", "raw1\n")
      _, raw2 = _write_raw(v, "web", "r2", "raw2\n")
      _write_card(v, "concepts", "multi", 'id: multi\ntype: concept\nhash: ""', "# m\n")
      _write_manifest(v, {
          "multi": {"type": "concept", "origin": raw1,
                    "raw_hashes": {raw1: "a", raw2: "b"}, "content_hash": "x",
                    "adapter_version": "", "last_session": "", "updated": "2026-07-13"},
      })
      (v / raw2).unlink()   # 部分失联
      result = archive_cards(str(v), apply=True)
      assert "multi" not in result["archived"]
      assert (v / "wiki" / "concepts" / "multi.md").exists()   # 未移


  def test_archive_atomic_rollback_on_failure(tmp_path):
      """F3：--apply 移文件中途失败 → 已移的回滚 + manifest 不写。
      模拟：第一张卡移成功后第二张卡 src 不存在 → 回滚第一张。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      # 卡 a：有 raw 失联
      raw_a = _write_card_with_raw(v, "concepts", "a", "web", "ra")
      (v / raw_a).unlink()
      # 卡 b：manifest 有条目但 wiki 卡文件不存在（模拟损坏）→ os.replace 失败
      _, raw_b = _write_raw(v, "web", "rb", "rb\n")
      (v / raw_b).unlink()
      _write_manifest(v, {
          "a": {"type": "concept", "origin": raw_a, "raw_hashes": {raw_a: "a"},
                "content_hash": "x", "adapter_version": "",
                "last_session": "", "updated": "2026-07-13"},
          "b": {"type": "concept", "origin": raw_b, "raw_hashes": {raw_b: "b"},
                "content_hash": "x", "adapter_version": "",
                "last_session": "", "updated": "2026-07-13"},
      })
      # b 的 wiki 卡不存在 → os.replace 失败 → 回滚 a
      try:
        archive_cards(str(v), apply=True)
      except OSError:
        pass
      # a 回滚（仍在 wiki/）
      assert (v / "wiki" / "concepts" / "a.md").exists()
      # manifest 未改
      m = load_manifest(vault_root=str(v))
      assert m["a"].get("archived") is not True


  def test_archive_no_candidates_returns_empty(tmp_path):
      """F3：无可归档卡 → 返回空。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      _write_card(v, "concepts", "ok", 'id: ok\ntype: concept\nhash: ""', "# ok\n")
      _write_manifest(v, {
          "ok": {"type": "concept", "origin": "manual", "raw_hashes": {},
                 "content_hash": "x", "adapter_version": "",
                 "last_session": "", "updated": "2026-07-13"},
      })
      result = archive_cards(str(v), apply=True)
      assert result["archived"] == []
  ```

- [ ] **Step 2：跑测试，确认失败**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -k "archive or restore" -v
  ```
  预期：FAIL（`archive_cards`/`restore_card` 未实现 → ImportError）。

- [ ] **Step 3：验证闭环（按手册 §1.9）**

  1. 自验：Step 2 测试 RED（ImportError，预期）。
  2. `/code-review`（effort=low，仅测试代码）：扫 diff 查 fixture 自洽 + 原子性测试设计合理。预期 🔴🟡 = 0。
  3. 🔴🟡 清零 → commit；🔵 minor 入 backlog。

- [ ] **Step 4：commit（vault 仓）**

  ```bash
  git -C vault add .scripts/test_compile.py && git -C vault commit -m "test(compile): --archive/--restore 测试 RED（F3 · 含原子性回滚）"
  ```

**验证门 T7：** 6 个 --archive/--restore 测试 RED（dry-run / apply / restore / 多源不归档 / 原子回滚 / 无候选）。
**风险：** 无（RED 是 TDD 预期）。

---

### Task 8：compile.py 实现 --archive / --restore + main 路由 + _parse_argv 扩展（GREEN）

**Files:**
- Modify: `vault/.scripts/compile.py`（新增 `archive_cards`/`restore_card` + main 路由注册 + `_parse_argv` 扩展 + `_USAGE` 更新 + docstring 更新）
- Modify: `vault/.scripts/test_compile.py`（修正既有 `test_cli_recover_exit1`/`test_cli_rename_exit1`——本 Task 只修 _parse_argv 影响，--recover/--rename 实现分别在 T9/T10，此处先适配路由）

**Interfaces:**
- Consumes: T7 RED 测试 + T6 lint raw_lost（archive_cards 扫 raw_lost 候选）+ T3 SCHEMA §8.5。
- Produces: `archive_cards(vault_root, apply) -> dict` + `restore_card(vault_root, slug) -> dict` + main 路由 `--archive`/`--restore`。

- [ ] **Step 1：实现 `archive_cards` + `restore_card`（GREEN）**

  在 `vault/.scripts/compile.py` 的 `commit_session` 之后、`_rotate_log_if_needed` 之前（约 line 1054 之后）加 F3 库管理命令区段：

  ```python
  # ---- F3 库管理命令（归档/恢复 · SCHEMA §8.5 · 不走 staging/journal）------------
  # raw 失联的单源卡移 archive/ + manifest 标 archived；原子（逐个 os.replace +
  # 失败回滚 + manifest 最后写）。归档卡移出活跃集（INDEX 自动排除）。
  # ------------------------------------------------------------------------------

  def archive_cards(vault_root, apply=False) -> dict:
      """F3：扫 raw_hashes 全源失联的单源卡，归档至 archive/<type>/<slug>.md（SCHEMA §8.5）。
      apply=False → dry-run（列候选，不移文件；archive 后 lint references_archived 自然报引用影响）；apply=True → 移文件 + manifest 标
      archived/archived_at + regen INDEX + _write_manifest 最后写。
      多源卡部分失联不归档；manual 卡（raw_hashes={}）不涉及；已归档卡跳过。
      原子：逐个 os.replace(wiki→archive)，任一失败 → 已移的 os.replace 回 wiki + manifest 不写。
      返回 {"archived": [slug]} 或 {"candidates": [slug]}（dry-run）。"""
      root = Path(vault_root)
      manifest = load_manifest(root)
      candidates = []
      for slug, entry in manifest.items():
          if not isinstance(entry, dict) or entry.get("archived"):
              continue
          raw_hashes = entry.get("raw_hashes", {})
          if not raw_hashes:
              continue  # manual 卡不涉及
          lost = [rp for rp in raw_hashes.keys() if not (root / rp).exists()]
          if lost and len(lost) == len(raw_hashes):
              candidates.append(slug)
      if not candidates:
          print("无可归档卡（raw_hashes 全源失联的单源卡）。")
          return {"archived": []}
      if not apply:
          print(f"将归档 {len(candidates)} 卡（dry-run，--apply 执行）:")
          for slug in candidates:
              print(f"  - {slug}")
          return {"candidates": candidates}
      # apply：原子移动
      moved = []  # [(slug, src, dst)]
      try:
          for slug in candidates:
              entry = manifest[slug]
              dir_name = _TYPE_TO_DIR.get(entry.get("type", ""))
              if not dir_name:
                  continue
              src = root / "wiki" / dir_name / f"{slug}.md"
              dst = root / "archive" / dir_name / f"{slug}.md"
              dst.parent.mkdir(parents=True, exist_ok=True)
              os.replace(src, dst)   # 原子移动
              moved.append((slug, src, dst))
              entry["archived"] = True
              entry["archived_at"] = datetime.date.today().isoformat()
      except OSError as e:
          # 回滚：已移的移回 wiki/
          for slug, src, dst in moved:
              os.replace(dst, src)
              manifest[slug]["archived"] = False
              manifest[slug].pop("archived_at", None)
          print(f"归档失败（{e}），已回滚 {len(moved)} 卡。manifest 未改。")
          raise
      # 全部移动成功 → regen INDEX + manifest 最后写
      index_path = root / "wiki" / "INDEX.md"
      old_index = index_path.read_text(encoding="utf-8") if index_path.exists() else ""
      index_path.write_text(regen_index(str(root), old_index), encoding="utf-8")
      _write_manifest(root, manifest)
      print(f"归档 {len(moved)} 卡：{', '.join(s for s, _, _ in moved)}")
      return {"archived": [s for s, _, _ in moved]}


  def restore_card(vault_root, slug) -> dict:
      """F3：从 archive/<type>/<slug>.md 恢复到 wiki/<type>/<slug>.md（SCHEMA §8.5）。
      清 manifest archived/archived_at + regen INDEX + _write_manifest 最后写。
      raw 仍缺则保留 raw_hashes（lint 重报 raw_lost 提醒）。返回 {"restored": [slug]}。"""
      root = Path(vault_root)
      manifest = load_manifest(root)
      entry = manifest.get(slug)
      if not entry or not isinstance(entry, dict):
          print(f"{slug} 不在 manifest。")
          return {"restored": []}
      if not entry.get("archived"):
          print(f"{slug} 未归档（archived != true）。")
          return {"restored": []}
      dir_name = _TYPE_TO_DIR.get(entry.get("type", ""))
      if not dir_name:
          print(f"{slug} type 无效：{entry.get('type', '')}")
          return {"restored": []}
      src = root / "archive" / dir_name / f"{slug}.md"
      dst = root / "wiki" / dir_name / f"{slug}.md"
      if not src.exists():
          print(f"归档卡文件不存在：{src}")
          return {"restored": []}
      dst.parent.mkdir(parents=True, exist_ok=True)
      os.replace(src, dst)
      entry["archived"] = False
      entry["archived_at"] = None
      index_path = root / "wiki" / "INDEX.md"
      old_index = index_path.read_text(encoding="utf-8") if index_path.exists() else ""
      index_path.write_text(regen_index(str(root), old_index), encoding="utf-8")
      _write_manifest(root, manifest)
      print(f"恢复 {slug} → wiki/{dir_name}/。")
      return {"restored": [slug]}
  ```

- [ ] **Step 2：扩展 `_parse_argv` 支持 --archive/--restore/--rename**

  找到 `_parse_argv`（约 line 1164-1181），替换为：
  ```python
  def _parse_argv(args):
      """拆 argv 为 (flags, positionals, commit_sid, rename_old, rename_new, restore_slug)。
      --commit 吞下一个非 flag 参数作 sid；--rename 吞两个（old/new）；
      --restore 吞一个（slug）；其余 --xxx 入 flags；非 flag 入 positionals。"""
      flags, positionals, commit_sid = [], [], None
      rename_old = rename_new = None
      restore_slug = None
      i = 0
      while i < len(args):
          a = args[i]
          if a == "--commit":
              flags.append("--commit")
              if i + 1 < len(args) and not args[i + 1].startswith("--"):
                  commit_sid = args[i + 1]
                  i += 1
          elif a == "--rename":
              flags.append("--rename")
              if i + 1 < len(args) and not args[i + 1].startswith("--"):
                  rename_old = args[i + 1]
                  i += 1
              if i + 1 < len(args) and not args[i + 1].startswith("--"):
                  rename_new = args[i + 1]
                  i += 1
          elif a == "--restore":
              flags.append("--restore")
              if i + 1 < len(args) and not args[i + 1].startswith("--"):
                  restore_slug = args[i + 1]
                  i += 1
          elif a.startswith("--"):
              flags.append(a)
          else:
              positionals.append(a)
          i += 1
      return flags, positionals, commit_sid, rename_old, rename_new, restore_slug
  ```

- [ ] **Step 3：main 路由注册 --archive/--restore（--recover/--rename 占位保留给 T9/T10）**

  找到 `main`（约 line 1108-1150），替换 `--recover`/`--rename` 占位块 + 加 `--archive`/`--restore` 路由。

  找到（约 line 1114-1121）：
  ```python
      flags, positionals, commit_sid = _parse_argv(list(argv))
      vault_root = positionals[-1] if positionals else str(Path.cwd())

      # 配套延期 flag：识别但友好提示，不崩溃（不抛 NotImplementedError）
      if "--recover" in flags or "--rename" in flags:
          print("--recover / --rename 配套延期，首交付未实现。")
          print(_USAGE)
          return 1
  ```
  改为：
  ```python
      flags, positionals, commit_sid, rename_old, rename_new, restore_slug = _parse_argv(list(argv))
      vault_root = positionals[-1] if positionals else str(Path.cwd())

      if "--archive" in flags:
          result = archive_cards(vault_root, apply=("--apply" in flags))
          return 0

      if "--restore" in flags:
          if restore_slug is None:
              print("--restore 需要一个 <slug> 参数。")
              print(_USAGE)
              return 1
          result = restore_card(vault_root, restore_slug)
          return 0

      if "--recover" in flags:
          print("--recover 实现中（F7 · T10）。")
          print(_USAGE)
          return 1

      if "--rename" in flags:
          print("--rename 实现中（F6 · T9）。")
          print(_USAGE)
          return 1
  ```

  > 注：`--recover`/`--rename` 仍返回 rc=1 占位（T9/T10 实现时替换）。`--apply` 是 flag，入 flags 列表。

- [ ] **Step 4：更新 `_USAGE` + compile.py docstring**

  找到 `_USAGE`（约 line 1153-1161），替换为：
  ```python
  _USAGE = """\
  用法: compile.py [--plan | --commit <sid> | --sync | --archive [--apply] | --restore <slug>] [vault_path]
    --plan [vault]            算 raw sha256+adapter_version 与 manifest 双比对，输出待编译清单
    --commit <sid> [vault]    读 session journal 作变更集，原子提交
    --sync [vault]            新出现的 wiki 卡注册进 manifest（origin=manual）
    --archive [--apply] [vault]  归档 raw 失联的单源卡到 archive/（dry-run / --apply 执行）
    --restore <slug> [vault]  恢复归档卡到 wiki/
    --recover [vault]         崩溃恢复：收敛 manifest 到与磁盘一致态（F7 · 实现中）
    --rename <old> <new>      slug 改名（F6 · 实现中）
  vault_path 缺省 = 当前目录（假定在 vault 内执行）。
  退出码：0=成功/无事；1=用法错误/未知/未实现；2=batch 超限；3=journal 残留。"""
  ```

  找到 compile.py docstring 的 CLI 段（约 line 12-17），更新 `--recover`/`--rename` 描述 + 加 `--archive`/`--restore`：
  ```
  CLI（spec 附录 C7 / SCHEMA §8）：
      compile.py --plan [path]            # 算每 raw 的 sha256 + adapter_version，与 manifest 比对输出待编译清单；alias 唯一性预检
      compile.py --commit <sid>           # 读 session journal 作变更集；提交校验通过后原子更新 manifest/INDEX/log，清空 journal
      compile.py --sync                   # 新出现的 wiki 卡注册进 manifest（origin=manual，raw_hashes={}）
      compile.py --archive [--apply]      # 归档 raw 失联的单源卡到 archive/（F3 · dry-run / --apply 执行）
      compile.py --restore <slug>         # 恢复归档卡到 wiki/（F3）
      compile.py --recover [path]         # 崩溃恢复：收敛 manifest 到与磁盘一致态（F7 · 实现中）
      compile.py --rename <old> <new>     # slug 改名（F6 · 实现中）
  ```

- [ ] **Step 5：修正既有 `test_cli_recover_exit1`/`test_cli_rename_exit1`（适配 _parse_argv 新签名）**

  既有测试调用 `compile.main(["--recover"])` / `compile.main(["--rename", "old", "new"])`——_parse_argv 返回值从 3-tuple 改为 6-tuple，`main` 内部适配了。但 `test_cli_rename_exit1` 的 vault 无 "old" 卡，--rename 仍占位 rc=1。`test_cli_recover_exit1` 仍占位 rc=1。这两个测试**无需改**（仍 rc=1，原因从"配套延期"变为"实现中"）。确认：

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -k "cli_recover_exit1 or cli_rename_exit1" -v
  ```
  预期：PASS（仍 rc=1，占位消息变为"实现中"）。

- [ ] **Step 6：跑测试通过（GREEN）**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -v
  ```
  预期：PASS（6 个新 --archive/--restore 测试 + 全部既有测试绿）。

- [ ] **Step 7：lint 全库**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py
  ```
  预期：0 新缺陷（compile.py 改动不触 lint rule）。

- [ ] **Step 8：验证闭环（按手册 §1.9）**

  1. 自验：Step 6 pytest PASS + Step 7 lint 0 新缺陷。
  2. `/code-review`（effort=high，触文件系统操作 + manifest 写入）：重点核：`archive_cards` 原子回滚（try/except 回滚已移文件 + manifest 不写）；`restore_card` 清 archived_at=None（非 del，保 key）；`_parse_argv` 6-tuple 返回 + main 解包正确；`--apply` 作为 flag 入 flags；dry-run 不移文件；多源卡不归档（`len(lost) == len(raw_hashes)` 判定）；已归档卡跳过。
  3. 🔴🟡 → 本 Task 内修复 → 重跑确认清零。
  4. 🔵 minor → 入 backlog。
  5. 闭环判据：pytest PASS + lint 0 新缺陷 + /code-review 🔴🟡 清零。

- [ ] **Step 9：commit（vault 仓）**

  ```bash
  git -C vault add .scripts/compile.py && git -C vault commit -m "feat(compile): --archive/--restore 归档与恢复（F3 · 原子移动 + manifest 标 archived + INDEX 排除）+ main 路由 + _parse_argv 扩展"
  ```

**验证门 T8：** 6 个 --archive/--restore 测试 GREEN + 既有全绿 + lint 0 新缺陷 + 原子回滚验证通过。
**风险：** 原子回滚——`os.replace(dst, src)` 回滚须方向正确（archive→wiki）；manifest 回滚须清 archived/archived_at（防部分写入）。

---

### Task 9：compile.py --rename slug 改名（TDD · 全库双链替换 + manifest 迁移）

**Files:**
- Modify: `vault/.scripts/compile.py`（新增 `rename_card` + main 路由注册 --rename）
- Test: `vault/.scripts/test_compile.py`（加 4 个 --rename 测试 + 修正 `test_cli_rename_exit1`）

**Interfaces:**
- Consumes: T8 `_parse_argv`（已支持 --rename old/new）+ SCHEMA §4.2（改名机制）。
- Produces: `rename_card(vault_root, old, new) -> dict` + main 路由 `--rename`。

> **设计决策**：--rename 不走 staging/journal/commit（同 F3，是运维命令）。直接操作：写新卡（含旧 slug 入 aliases）→ 全库替换 `[[old]]`→`[[new]]` → 删旧卡 → manifest 迁移（del old key, add new key）+ regen INDEX + `_write_manifest` 最后写。idempotent（old 不存在则报错）。

- [ ] **Step 1：写失败测试（RED，4 个新测试）**

  在 `vault/.scripts/test_compile.py` 末尾加：

  ```python
  # ============================================================================
  # Phase III · M4 · F6 — compile.py --rename（TDD）
  # ============================================================================
  from compile import rename_card


  def test_rename_migrates_manifest_and_replaces_links(tmp_path):
      """F6：--rename old→new → manifest 迁移 + 全库 [[old]]→[[new]] + 旧 slug 入 aliases。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      _write_card(v, "concepts", "old-slug", _fm("old-slug", title="Old"),
                  "# Old\n正文 [[other]]\n")
      _write_card(v, "concepts", "referrer", _fm("referrer"),
                  "# R\n引用 [[old-slug]]\n")
      _write_manifest(v, {
          "old-slug": {"type": "concept", "origin": "manual", "raw_hashes": {},
                       "content_hash": _hl.sha256((v/"wiki"/"concepts"/"old-slug.md").read_bytes()).hexdigest(),
                       "adapter_version": "", "last_session": "", "updated": "2026-07-13"},
          "referrer": {"type": "concept", "origin": "manual", "raw_hashes": {},
                       "content_hash": "x", "adapter_version": "",
                       "last_session": "", "updated": "2026-07-13"},
      })
      result = rename_card(str(v), "old-slug", "new-slug")
      assert "new-slug" in result["renamed"]
      # 旧卡删除，新卡存在
      assert not (v / "wiki" / "concepts" / "old-slug.md").exists()
      assert (v / "wiki" / "concepts" / "new-slug.md").exists()
      # manifest 迁移
      m = load_manifest(vault_root=str(v))
      assert "old-slug" not in m
      assert "new-slug" in m
      # 旧 slug 入 aliases
      new_fm, _ = parse_card(str(v / "wiki" / "concepts" / "new-slug.md"))
      assert "old-slug" in new_fm.get("aliases", [])
      # 全库 [[old-slug]] → [[new-slug]]
      ref_text = (v / "wiki" / "concepts" / "referrer.md").read_text(encoding="utf-8")
      assert "[[new-slug]]" in ref_text
      assert "[[old-slug]]" not in ref_text


  def test_rename_updates_index(tmp_path):
      """F6：--rename 后 INDEX 含 new-slug、不含 old-slug。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      _write_card(v, "concepts", "old-slug", _fm("old-slug"), "# O\n")
      _write_manifest(v, {
          "old-slug": {"type": "concept", "origin": "manual", "raw_hashes": {},
                       "content_hash": "x", "adapter_version": "",
                       "last_session": "", "updated": "2026-07-13"},
      })
      rename_card(str(v), "old-slug", "new-slug")
      idx = (v / "wiki" / "INDEX.md").read_text(encoding="utf-8")
      assert "new-slug" in idx
      assert "old-slug" not in idx


  def test_rename_nonexistent_returns_error(tmp_path):
      """F6：--rename 不存在的 slug → 报错 rc=1（不崩）。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      _write_manifest(v, {})
      result = rename_card(str(v), "nonexistent", "new")
      assert result["renamed"] == []


  def test_rename_new_slug_collision_returns_error(tmp_path):
      """F6：--rename old→new 但 new 已存在 → 报错（不覆盖）。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      _write_card(v, "concepts", "old", _fm("old"), "# o\n")
      _write_card(v, "concepts", "new", _fm("new"), "# n\n")
      _write_manifest(v, {
          "old": {"type": "concept", "origin": "manual", "raw_hashes": {},
                  "content_hash": "x", "adapter_version": "",
                  "last_session": "", "updated": "2026-07-13"},
          "new": {"type": "concept", "origin": "manual", "raw_hashes": {},
                  "content_hash": "y", "adapter_version": "",
                  "last_session": "", "updated": "2026-07-13"},
      })
      result = rename_card(str(v), "old", "new")
      assert result["renamed"] == []
      # old 未删
      assert (v / "wiki" / "concepts" / "old.md").exists()
  ```

  并修正既有 `test_cli_rename_exit1`（--rename 占位已实现，但 vault 无 "old" 卡 → 报错 rc=1，测试名改为语义更准）：

  找到 `test_cli_rename_exit1`（约 line 581-585），改为：
  ```python
  def test_cli_rename_nonexistent_exit1(tmp_path, monkeypatch):
      """F6：--rename 不存在的 slug → rc=1（报错，不崩）。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      monkeypatch.chdir(v)
      assert compile.main(["--rename", "old", "new"]) == 1
  ```

- [ ] **Step 2：跑测试，确认失败**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -k "rename" -v
  ```
  预期：FAIL（`rename_card` 未实现 → ImportError）。

- [ ] **Step 3：实现 `rename_card`（GREEN）**

  在 `vault/.scripts/compile.py` 的 `restore_card` 之后（T8 加的区段之后）加：

  ```python
  def rename_card(vault_root, old, new) -> dict:
      """F6：slug 改名（SCHEMA §4.2）——迁移 manifest 条目 + 全库替换 [[old]]→[[new]] +
      旧 slug 入新卡 aliases。不走 staging/journal（运维命令）。
      流程：① 查 old 存在 + new 不冲突 → ② 读旧卡 + 加 old 到 aliases → 写新卡 →
      ③ 全库替换 [[old]]→[[new]]（所有 wiki 卡 body）→ ④ 删旧卡 → ⑤ manifest 迁移
      （del old, add new）+ regen INDEX + _write_manifest 最后写。
      返回 {"renamed": [new]} 或 {"renamed": []}（old 不存在 / new 已存在）。"""
      root = Path(vault_root)
      manifest = load_manifest(root)
      if old not in manifest:
          print(f"{old} 不在 manifest。")
          return {"renamed": []}
      if new in manifest:
          print(f"{new} 已存在（slug 碰撞），不覆盖。")
          return {"renamed": []}

      entry = manifest[old]
      dir_name = _TYPE_TO_DIR.get(entry.get("type", ""))
      if not dir_name:
          print(f"{old} type 无效：{entry.get('type', '')}")
          return {"renamed": []}

      old_path = root / "wiki" / dir_name / f"{old}.md"
      new_path = root / "wiki" / dir_name / f"{new}.md"
      if not old_path.exists():
          print(f"旧卡文件不存在：{old_path}")
          return {"renamed": []}

      # ① 读旧卡 + 加 old 到 aliases + 改 id
      fm, body = parse_card(str(old_path))
      aliases = fm.get("aliases", [])
      if isinstance(aliases, str):
          aliases = [aliases]
      if old not in aliases:
          aliases = list(aliases) + [old]
      fm["aliases"] = aliases
      fm["id"] = new
      # 用 _serialize_frontmatter 重写（canonical 风格）
      from compile import _serialize_frontmatter
      new_text = f"---\n{_serialize_frontmatter(fm)}\n---\n{body}"

      # ② 写新卡（temp+rename 原子）
      new_path.parent.mkdir(parents=True, exist_ok=True)
      new_path.write_text(new_text, encoding="utf-8")

      # ③ 全库替换 [[old]]→[[new]]（所有 wiki 卡 body，含新卡自身若有自链）
      _WIKILINK_OLD_RE = re.compile(r"\[\[" + re.escape(old) + r"\]\]")
      for slug, tdir, _fm in _iter_wiki_cards(root):
          card_path = root / "wiki" / tdir / f"{slug}.md"
          text = card_path.read_text(encoding="utf-8-sig")
          if _WIKILINK_OLD_RE.search(text):
              new_card_text = _WIKILINK_OLD_RE.sub(f"[[{new}]]", text)
              card_path.write_text(new_card_text, encoding="utf-8")

      # ④ 删旧卡
      old_path.unlink()

      # ⑤ manifest 迁移 + regen INDEX + _write_manifest 最后写
      new_hash = hashlib.sha256(new_path.read_bytes()).hexdigest()
      manifest[new] = dict(entry)
      manifest[new]["content_hash"] = new_hash
      del manifest[old]

      index_path = root / "wiki" / "INDEX.md"
      old_index = index_path.read_text(encoding="utf-8") if index_path.exists() else ""
      index_path.write_text(regen_index(str(root), old_index), encoding="utf-8")
      _write_manifest(root, manifest)
      print(f"改名 {old} → {new}（旧 slug 入 aliases，全库双链已替换）。")
      return {"renamed": [new]}
  ```

- [ ] **Step 4：main 路由注册 --rename**

  找到 `main` 内的 `--rename` 占位（T8 Step 3 设置的）：
  ```python
      if "--rename" in flags:
          print("--rename 实现中（F6 · T9）。")
          print(_USAGE)
          return 1
  ```
  改为：
  ```python
      if "--rename" in flags:
          if not rename_old or not rename_new:
              print("--rename 需要 <old> <new> 两个参数。")
              print(_USAGE)
              return 1
          result = rename_card(vault_root, rename_old, rename_new)
          return 0 if result["renamed"] else 1
  ```

- [ ] **Step 5：更新 `_USAGE` --rename 描述**

  找到 `_USAGE` 的 `--rename` 行（T8 Step 4 设置的）：
  ```
    --rename <old> <new>      slug 改名（F6 · 实现中）
  ```
  改为：
  ```
    --rename <old> <new> [vault]  slug 改名：迁移 manifest + 全库替换双链 + 旧 slug 入 aliases
  ```

- [ ] **Step 6：跑测试通过（GREEN）**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -k "rename" -v
  ```
  预期：PASS（4 个新 --rename 测试 + 修正后的 cli_rename_nonexistent_exit1）。

- [ ] **Step 7：全量 pytest + lint**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/ -v && python .scripts/lint.py
  ```
  预期：全绿 + 0 新缺陷。

- [ ] **Step 8：验证闭环（按手册 §1.9）**

  1. 自验：Step 6 pytest PASS + Step 7 lint 0 新缺陷。
  2. `/code-review`（effort=high，触全库双链替换 + manifest 迁移）：重点核：正则替换 `[[old]]`→`[[new]]` 不误伤（`![[old]]` 嵌入也应替换——`![[new]]` 仍有效；`[[old|display]]` 须检查——`re.escape(old)` 只匹配 `[[old]]` 精确，`[[old|display]]` 不会被匹配到，这是一个边界，须评估）；manifest del old + add new 顺序（先 add 后 del 防 new==old 边界）；新卡 aliases 含 old；新卡 id=new；_serialize_frontmatter round-trip。
  3. 🔴🟡 → 本 Task 内修复 → 重跑确认清零。
  4. 🔵 minor → 入 backlog。
  5. 闭环判据：pytest PASS + lint 0 新缺陷 + /code-review 🔴🟡 清零。

  > **`[[old|display]]` 边界评估**：Obsidian 双链 `[[old|display]]` 中 `|display` 是显示文本。`rename_card` 的正则 `r"\[\[" + re.escape(old) + r"\]\]"` 只匹配 `[[old]]`，不匹配 `[[old|display]]`。这意味着带 display 的双链不会被替换 → rename 后 `[[old|display]]` 的 target 仍是 old，但 old 卡已删 → 变断链。**这是 🟡 important**——须修复。修复：正则改为 `r"\[\[" + re.escape(old) + r"(\|[^\]]*)?\]\]"`，替换为 `[[new\1]]`（保留 display）。Step 3 的正则须更新。

- [ ] **Step 9：修正正则匹配 `[[old|display]]`（🟡 important 修复）**

  找到 `rename_card` 内的正则（Step 3）：
  ```python
      _WIKILINK_OLD_RE = re.compile(r"\[\[" + re.escape(old) + r"\]\]")
  ```
  改为（匹配 `[[old]]` 和 `[[old|display]]`，保留 display）：
  ```python
      _WIKILINK_OLD_RE = re.compile(r"\[\[" + re.escape(old) + r"(\|[^\]]*)?\]\]")
  ```
  并找到替换行：
  ```python
              new_card_text = _WIKILINK_OLD_RE.sub(f"[[{new}]]", text)
  ```
  改为（保留 display 部分）：
  ```python
              new_card_text = _WIKILINK_OLD_RE.sub(
                  lambda m: f"[[{new}{m.group(1) or ''}]]", text)
  ```

- [ ] **Step 10：重跑测试确认 🟡 清零**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -k "rename" -v
  ```
  预期：PASS。

- [ ] **Step 11：commit（vault 仓）**

  ```bash
  git -C vault add .scripts/compile.py .scripts/test_compile.py && git -C vault commit -m "feat(compile): --rename slug 改名（F6 · 全库双链替换 [[old]]/[[old|display]] + manifest 迁移 + 旧 slug 入 aliases）"
  ```

**验证门 T9：** 4 个 --rename 测试 GREEN + `[[old|display]]` 边界修复 + 既有全绿 + lint 0 新缺陷。
**风险：** 正则替换遗漏 `[[old|display]]` → 已在 Step 8/9 修复（🟡 important）。

---

### Task 10：compile.py --recover 崩溃恢复（TDD · 基于 Task 1 设计）

**Files:**
- Modify: `vault/.scripts/compile.py`（新增 `recover` + main 路由注册 --recover）
- Test: `vault/.scripts/test_compile.py`（加 6 个 --recover 测试 + 修正 `test_cli_recover_exit1`）

**Interfaces:**
- Consumes: T1 设计（四态判定 + 一致性证明 + 幂等性 + baseline 降级）+ `_has_journal_residue`/`load_manifest`/`_write_manifest`/`_iter_wiki_cards`/`regen_index`。
- Produces: `recover(vault_root) -> dict` + main 路由 `--recover`。

- [ ] **Step 1：写失败测试（RED，8 个新测试）**

  在 `vault/.scripts/test_compile.py` 末尾加：

  ```python
  # ============================================================================
  # Phase III · M4 · F7 — compile.py --recover 崩溃恢复（TDD · 方案三 journal 反演）
  # ============================================================================
  from compile import recover


  def test_recover_window_a_staging_residue_journal_nonempty(tmp_path):
      """F7 窗口 A：staging 残留 + journal 非空 + wiki 卡=baseline → MAINTAIN + 删 staging + 清 journal。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      # wiki 有一张卡（baseline hash）
      _write_card(v, "concepts", "foo",
                  'id: foo\ntype: concept\nupdated: 2026-07-13\nhash: ""', "# foo\n")
      foo_disk_hash = _hl.sha256((v/"wiki"/"concepts"/"foo.md").read_bytes()).hexdigest()
      _write_manifest(v, {
          "foo": {"type": "concept", "origin": "manual", "raw_hashes": {},
                  "content_hash": foo_disk_hash, "adapter_version": "",
                  "last_session": "", "updated": "2026-07-13"},
      })
      # staging 残留（未落盘）+ journal 非空
      _write_staging_card(v, "foo")
      staging_h = _staging_hash(v, "foo")
      _write_journal(v, sid="crash1", card="foo", new_content_hash=staging_h,
                     action="updated")
      result = recover(str(v))
      # wiki 卡未变（baseline）
      assert _hl.sha256((v/"wiki"/"concepts"/"foo.md").read_bytes()).hexdigest() == foo_disk_hash
      # staging 删除
      assert not (v / ".scripts" / ".staging" / "foo.md").exists()
      # journal 清空
      assert _journal_line_count(v, "crash1") == 0
      # manifest 保 baseline
      m = load_manifest(vault_root=str(v))
      assert m["foo"]["content_hash"] == foo_disk_hash


  def test_recover_window_b_partial_replace_manifest_converges(tmp_path):
      """F7 窗口 B：部分卡已 os.replace 到 wiki（new hash），manifest 仍旧 → FORWARD 已落盘卡。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      # wiki 卡 = new hash（已被 os.replace 覆盖）
      new_fm = 'id: foo\ntype: concept\ntitle: New\nupdated: 2026-07-13\nhash: ""'
      _write_card(v, "concepts", "foo", new_fm, "# foo new\n")
      new_disk_hash = _hl.sha256((v/"wiki"/"concepts"/"foo.md").read_bytes()).hexdigest()
      # manifest 仍记旧 hash（baseline）
      _write_manifest(v, {
          "foo": {"type": "concept", "origin": "manual", "raw_hashes": {},
                  "content_hash": "old_baseline_hash", "adapter_version": "",
                  "last_session": "", "updated": "2026-07-13"},
      })
      # journal 记 new_content_hash（= staging 的 hash，staging 已被 os.replace 走 → 不在）
      _write_journal(v, sid="crash2", card="foo", new_content_hash=new_disk_hash,
                     action="updated")
      result = recover(str(v))
      # manifest 收敛到磁盘 hash
      m = load_manifest(vault_root=str(v))
      assert m["foo"]["content_hash"] == new_disk_hash
      # journal 清空
      assert _journal_line_count(v, "crash2") == 0


  def test_recover_window_c_manifest_already_converged(tmp_path):
      """F7 窗口 C：manifest 已新（=磁盘）+ journal 未清 → 幂等（再写一遍 + 清 journal）。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      _write_card(v, "concepts", "foo",
                  'id: foo\ntype: concept\nupdated: 2026-07-13\nhash: ""', "# foo\n")
      disk_hash = _hl.sha256((v/"wiki"/"concepts"/"foo.md").read_bytes()).hexdigest()
      _write_manifest(v, {
          "foo": {"type": "concept", "origin": "manual", "raw_hashes": {},
                  "content_hash": disk_hash, "adapter_version": "",
                  "last_session": "", "updated": "2026-07-13"},
      })
      _write_journal(v, sid="crash3", card="foo", new_content_hash=disk_hash,
                     action="updated")
      result = recover(str(v))
      m = load_manifest(vault_root=str(v))
      assert m["foo"]["content_hash"] == disk_hash   # 幂等
      assert _journal_line_count(v, "crash3") == 0


  def test_recover_created_card_not_landed_rollback(tmp_path):
      """F7：created 卡未落盘（staging 在、wiki 无、manifest 无）→ ROLLBACK（删 staging）。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      _write_staging_card(v, "newcard")
      staging_h = _staging_hash(v, "newcard")
      _write_journal(v, sid="crash4", card="newcard", new_content_hash=staging_h,
                     action="created")
      # manifest 无 newcard 条目
      _write_manifest(v, {})
      result = recover(str(v))
      # staging 删除
      assert not (v / ".scripts" / ".staging" / "newcard.md").exists()
      # wiki 无 newcard
      assert not (v / "wiki" / "concepts" / "newcard.md").exists()
      # manifest 不建条目
      m = load_manifest(vault_root=str(v))
      assert "newcard" not in m
      assert _journal_line_count(v, "crash4") == 0


  def test_recover_idempotent(tmp_path):
      """F7 幂等：recover 后再 recover → 结果一致（无 suspect、无变化）。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      _write_card(v, "concepts", "foo",
                  'id: foo\ntype: concept\nupdated: 2026-07-13\nhash: ""', "# foo\n")
      disk_hash = _hl.sha256((v/"wiki"/"concepts"/"foo.md").read_bytes()).hexdigest()
      _write_manifest(v, {
          "foo": {"type": "concept", "origin": "manual", "raw_hashes": {},
                  "content_hash": "old", "adapter_version": "",
                  "last_session": "", "updated": "2026-07-13"},
      })
      _write_journal(v, sid="crash5", card="foo", new_content_hash=disk_hash,
                     action="updated")
      recover(str(v))
      # 二次 recover（journal 已清 → 无事）
      result2 = recover(str(v))
      assert result2["recovered"] == []
      assert result2["suspect"] == []
      m = load_manifest(vault_root=str(v))
      assert m["foo"]["content_hash"] == disk_hash   # 仍一致


  def test_recover_created_no_suspect_when_staging_cleaned(tmp_path):
      """F7 幂等修正：created 卡 staging 已被上次 recover 删 + journal 未清 → 重跑不报 SUSPECT。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      # 模拟首次 recover 删了 created staging 后崩在清 journal 前：staging 无、wiki 无、manifest 无、journal 还在
      _write_journal(v, sid="crash6", card="ghost", new_content_hash="abc",
                     action="created")
      _write_manifest(v, {})
      result = recover(str(v))
      assert result["suspect"] == []           # created 不在磁盘 = ROLLBACK，不误报 SUSPECT
      m = load_manifest(vault_root=str(v))
      assert "ghost" not in m                  # manifest 不建条目
      assert _journal_line_count(v, "crash6") == 0


  def test_recover_updated_rescue_from_staging(tmp_path):
      """F7 选项 A：updated 卡旧版被外部删 + staging 新版在 → RECOVER 落盘救数据 + manifest=new。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      _write_staging_card(v, "foo")            # staging 新版（updated 的 agent 重写产物）
      staging_h = _staging_hash(v, "foo")
      _write_manifest(v, {                      # wiki 无 foo.md（旧卡被外部删）+ manifest 记 baseline
          "foo": {"type": "concept", "origin": "manual", "raw_hashes": {},
                  "content_hash": "old_baseline", "adapter_version": "",
                  "last_session": "", "updated": "2026-07-13"},
      })
      _write_journal(v, sid="crash7", card="foo", new_content_hash=staging_h,
                     action="updated")
      result = recover(str(v))
      # 救数据：staging 落盘到 wiki
      assert (v / "wiki" / "concepts" / "foo.md").exists()
      assert _hl.sha256((v/"wiki"/"concepts"/"foo.md").read_bytes()).hexdigest() == staging_h
      m = load_manifest(vault_root=str(v))
      assert m["foo"]["content_hash"] == staging_h   # manifest 收敛到 new（=磁盘）
      assert not (v / ".scripts" / ".staging" / "foo.md").exists()
      assert _journal_line_count(v, "crash7") == 0


  def test_recover_no_residue_noop(tmp_path):
      """F7：无 journal 残留 + 无 staging → 无事（rc=0）。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      result = recover(str(v))
      assert result["recovered"] == []
      assert result["suspect"] == []


  def test_cli_recover_routes(tmp_path, monkeypatch):
      """F7：--recover 路由 → rc=0（无残留时）。"""
      v = tmp_path / "vault"; _setup_minimal_vault(v)
      monkeypatch.chdir(v)
      assert compile.main(["--recover"]) == 0
  ```

  并删除旧的 `test_cli_recover_exit1`（已被 `test_cli_recover_routes` 替代）。找到 `test_cli_recover_exit1`（约 line 574-578），删除整个函数。

- [ ] **Step 2：跑测试，确认失败**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -k "recover" -v
  ```
  预期：FAIL（`recover` 未实现 → ImportError）。

- [ ] **Step 3：实现 `recover`（GREEN · 基于 Task 1 设计）**

  在 `vault/.scripts/compile.py` 的 `rename_card` 之后（T9 加的区段之后）加 F7 崩溃恢复区段：

  ```python
  # ---- F7 崩溃恢复（--recover · 方案三 session journal 反演 · SCHEMA 附录 C2 v1.6）--------
  # 按磁盘实际状态 + journal 意图，逐卡收敛 manifest 到与磁盘一致态。
  # 四态判定：FORWARD（已落盘）/ MAINTAIN（未触及）/ ROLLBACK（未落盘）/ SUSPECT（损坏）。
  # 全基于磁盘真值裁决 → 幂等。manifest 最后写（_write_manifest）。
  # ---------------------------------------------------------------------------------------

  def recover(vault_root) -> dict:
      """F7：检测 staging 残留 / 非空 session journal，按磁盘实际状态 + journal 意图
      收敛 manifest 到与磁盘一致态（附录 C2 v1.6）。已落盘卡前进、未落盘卡回退。
      清理 staging 残留、清空 journal。幂等（全基于磁盘真值裁决）。
      返回 {"recovered": [slug], "suspect": [slug], "staging_cleaned": int}。"""
      root = Path(vault_root)
      session_dir = root / ".scripts" / ".session"
      staging_dir = root / ".scripts" / ".staging"

      # 1. 收集所有非空 journal，by_card 去重（last wins，按文件名排序）
      by_card = {}
      journal_files = []
      if session_dir.exists():
          for jf in sorted(session_dir.glob("*.jsonl")):
              lines = [ln for ln in jf.read_text(encoding="utf-8").splitlines() if ln.strip()]
              if lines:
                  journal_files.append(jf)
                  for ln in lines:
                      e = json.loads(ln)
                      by_card[e["card"]] = e

      # 无 journal 残留 → 检查 staging 残留
      if not journal_files:
          staging_cleaned = 0
          if staging_dir.exists():
              for sf in staging_dir.glob("*.md"):
                  sf.unlink()
                  staging_cleaned += 1
          if staging_cleaned:
              print(f"清理 {staging_cleaned} 个 staging 残留（无 journal）。")
          else:
              print("无崩溃残留（journal 空 + staging 空），无事可做。")
          return {"recovered": [], "suspect": [], "staging_cleaned": staging_cleaned}

      # 2. load_manifest + 构建 wiki slug→dir 映射（created 卡找 type 用）
      manifest = load_manifest(root)
      wiki_card_dirs = {}
      for slug, tdir, _fm in _iter_wiki_cards(root):
          wiki_card_dirs[slug] = tdir

      recovered = []
      suspect = []

      # 3. 逐卡四态判定
      for slug, entry in by_card.items():
          new_hash = entry.get("new_content_hash")
          baseline = entry.get("baseline_content_hash")
          action = entry.get("action", "")

          # skipped:conflict → 未写 → 跳过
          if new_hash is None:
              staging_path = staging_dir / f"{slug}.md"
              if staging_path.exists():
                  staging_path.unlink()
              continue

          # 确定 type → dir
          man_entry = manifest.get(slug)
          if isinstance(man_entry, dict):
              card_type = man_entry.get("type", "")
              dir_name = _TYPE_TO_DIR.get(card_type, "")
          else:
              dir_name = wiki_card_dirs.get(slug, "")

          # 确定磁盘状态
          card_path = root / "wiki" / dir_name / f"{slug}.md" if dir_name else None
          actual_hash = None
          if card_path and card_path.exists():
              actual_hash = hashlib.sha256(card_path.read_bytes()).hexdigest()

          staging_path = staging_dir / f"{slug}.md"
          staging_exists = staging_path.exists()

          if actual_hash is not None:
              # 卡在磁盘
              if actual_hash == new_hash:
                  # FORWARD：已落盘 → manifest content_hash = new_hash
                  if isinstance(man_entry, dict):
                      man_entry["content_hash"] = new_hash
                  else:
                      # created 卡已落盘但 manifest 无条目 → 注册
                      manifest[slug] = {
                          "type": _dir_to_type(dir_name),
                          "origin": entry.get("raw") or "manual",
                          "raw_hashes": {},
                          "content_hash": actual_hash,
                          "adapter_version": "",
                          "last_session": "",
                          "updated": "",
                      }
                  recovered.append(slug)
              elif baseline and actual_hash == baseline:
                  # MAINTAIN：未触及 → manifest 保 baseline，不动
                  pass
              else:
                  # DEGRADE：baseline 缺失 → 信磁盘（卡在磁盘，manifest 对齐 actual_hash）
                  if isinstance(man_entry, dict):
                      man_entry["content_hash"] = actual_hash
                  else:
                      # created 卡已落盘但 manifest 无条目 + hash 漂移 → 注册（信磁盘）
                      manifest[slug] = {
                          "type": _dir_to_type(dir_name),
                          "origin": entry.get("raw") or "manual",
                          "raw_hashes": {},
                          "content_hash": actual_hash,
                          "adapter_version": "",
                          "last_session": "",
                          "updated": "",
                      }
                  recovered.append(slug)
          else:
              # 卡不在磁盘（正常窗口下 updated 卡永在磁盘；此分支=异常：旧卡被外部删）
              if action == "created":
                  # ROLLBACK：created 未落盘（无旧版可丢）→ 删 staging 若有，manifest 不建
                  # 幂等：staging 已删也无妨（action=created 恒 ROLLBACK，不误报 SUSPECT）
                  if staging_exists:
                      staging_path.unlink()
              elif staging_exists:
                  # RECOVER：updated/source 旧版被外部删、staging 新版是唯一副本 → 救数据
                  # os.replace(staging→wiki) 落盘新版 + manifest=new（与 commit_session 同构）
                  if not dir_name:
                      suspect.append(slug)        # type 无效无法落盘 → SUSPECT
                  else:
                      dest = root / "wiki" / dir_name / f"{slug}.md"
                      dest.parent.mkdir(parents=True, exist_ok=True)
                      os.replace(staging_path, dest)
                      if isinstance(man_entry, dict):
                          man_entry["content_hash"] = new_hash
                      recovered.append(slug)
              else:
                  # SUSPECT：非 created 卡不在磁盘 + staging 不在 → 真损坏（新旧版都没了）
                  suspect.append(slug)

      # 4. 清所有 staging 残留（含 skipped:conflict 的 + 四态判定中未删的）
      staging_cleaned = 0
      if staging_dir.exists():
          for sf in staging_dir.glob("*.md"):
              sf.unlink()
              staging_cleaned += 1

      # 5. regen INDEX
      index_path = root / "wiki" / "INDEX.md"
      old_index = index_path.read_text(encoding="utf-8") if index_path.exists() else ""
      index_path.write_text(regen_index(str(root), old_index), encoding="utf-8")

      # 6. _write_manifest（收敛后 manifest · 最后写 · 原子）
      _write_manifest(root, manifest)

      # 7. 清空所有 journal
      for jf in journal_files:
          jf.write_bytes(b"")

      print(f"recover 完成：recovered {len(recovered)}，suspect {len(suspect)}，"
            f"staging cleaned {staging_cleaned}。")
      return {"recovered": recovered, "suspect": suspect,
              "staging_cleaned": staging_cleaned}


  def _dir_to_type(dir_name):
      """复数目录名 → 单数 type（_TYPE_TO_DIR 逆映射）。无匹配 → ""。"""
      for type_name, dn in _INDEX_TYPE_ORDER:
          if dn == dir_name:
              return type_name
      return ""
  ```

- [ ] **Step 4：main 路由注册 --recover**

  找到 `main` 内的 `--recover` 占位（T8 Step 3 设置的）：
  ```python
      if "--recover" in flags:
          print("--recover 实现中（F7 · T10）。")
          print(_USAGE)
          return 1
  ```
  改为：
  ```python
      if "--recover" in flags:
          result = recover(vault_root)
          return 0
  ```

- [ ] **Step 5：更新 `_USAGE` --recover 描述**

  找到 `_USAGE` 的 `--recover` 行（T8 Step 4 设置的）：
  ```
    --recover [vault]         崩溃恢复：收敛 manifest 到与磁盘一致态（F7 · 实现中）
  ```
  改为：
  ```
    --recover [vault]         崩溃恢复：收敛 manifest 到与磁盘一致态 + 清 staging/journal
  ```

- [ ] **Step 6：跑测试通过（GREEN）**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/test_compile.py -k "recover" -v
  ```
  预期：PASS（8 个新 --recover 测试 + test_cli_recover_routes）。

- [ ] **Step 7：全量 pytest + lint**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/ -v && python .scripts/lint.py
  ```
  预期：全绿 + 0 新缺陷。

- [ ] **Step 8：验证闭环（按手册 §1.9）**

  1. 自验：Step 6 pytest PASS + Step 7 lint 0 新缺陷。
  2. `/code-review`（**effort=high**，触 manifest 收敛——模块最高风险）：重点核四态判定逻辑：
     - FORWARD（actual==new → manifest=new）✅；
     - MAINTAIN（actual==baseline → 不动）✅；
     - ROLLBACK（卡不在 + staging 在 → 删 staging）✅；
     - SUSPECT（卡不在 + staging 不在 → 报 suspect）✅；
     - skipped:conflict（new_hash=None → 跳过 + 清 staging）✅；
     - DEGRADE（baseline 缺失 → 信磁盘）✅；
     - created 卡已落盘但 manifest 无条目 → 注册新条目（origin 从 journal raw 取）✅；
     - manifest 最后写（_write_manifest）✅；
     - journal 清空（write_bytes b""）✅；
     - 幂等（全基于磁盘真值）✅；
     - `_dir_to_type` 逆映射正确 ✅。
  3. 🔴🟡 → 本 Task 内修复 → 重跑确认清零。
  4. 🔵 minor → 入 backlog。
  5. 闭环判据：pytest PASS + lint 0 新缺陷 + /code-review 🔴🟡 清零。

- [ ] **Step 9：commit（vault 仓）**

  ```bash
  git -C vault add .scripts/compile.py .scripts/test_compile.py && git -C vault commit -m "feat(compile): --recover 崩溃恢复（F7 · 方案三 session journal 反演 · 四态判定收敛 manifest + 幂等）"
  ```

**验证门 T10：** 8 个 --recover 测试 GREEN（窗口 A/B/C + created 未落盘 + created 幂等修正 + updated 救数据 + 幂等 + 无残留 noop）+ 既有全绿 + lint 0 新缺陷 + 四态判定 /code-review 清零。
**风险：** F7 是模块最高风险——误收敛 manifest → 全库 lint 爆雷。四态判定须严密（Task 1 一致性证明 + T10 测试覆盖四窗口 + 幂等 + created 卡）。

---

### Task 11：M4 模块回归（F3 + F6 + F7 退出门）

**Files:** 无（验收 + 全量回归 + 测试计数 + 模块清单）。

- [ ] **Step 1：pytest 全绿 + 计数**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python -m pytest .scripts/ -v
  ```
  预期：全绿。计数 = M3 后基线 96 + F3 lint（+6）+ F3 compile（+6）+ F6 rename（+4 + 修正 1）+ F7 recover（+6 + 替换 1）= 96 + 6 + 6 + 4 + 6 = 118（±修正数）。

- [ ] **Step 2：lint 全库（15 rule）**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault && python .scripts/lint.py
  ```
  预期：0 新缺陷（真实 9 卡全 origin=manual → raw_lost 不触发；无归档卡 → references_archived 不触发；仅 `confidence_collapse` 统计警告）。

- [ ] **Step 3：契约一致性核对**

  ```bash
  cd /e/AIProject/my-llm-wiki
  grep -n "v1.6" docs/superpowers/specs/2026-07-12-llm-wiki-design.md | head       # spec v1.6
  grep -n "8.5 归档目录与活跃集" vault/wiki/SCHEMA.md                               # SCHEMA §8.5
  grep -n "3.5 库管理命令" vault/AGENTS.md                                         # AGENTS §3.5
  wc -l vault/AGENTS.md                                                            # <200（R2）
  grep -n "raw_lost\|references_archived" vault/.scripts/lint.py | head            # lint 15 rule
  grep -n "def archive_cards\|def restore_card\|def rename_card\|def recover" vault/.scripts/compile.py  # 四命令
  ```

- [ ] **Step 4：真实 vault 烟测（--recover 无残留 + --archive 无候选）**

  ```bash
  cd /e/AIProject/my-llm-wiki/vault
  python .scripts/compile.py --recover              # 预期：无崩溃残留，无事可做
  python .scripts/compile.py --archive              # 预期：无可归档卡（全 manual）
  ```

- [ ] **Step 5：踩坑入册（若有）**

  若实施中遇新踩坑，追加入 [`docs/LEARNINGS.md`](../../LEARNINGS.md) Phase III 段（按 L<n> 编号）。若无，跳过。

- [ ] **Step 6：验证闭环（按手册 §1.9）**

  本 Task 为回归门（无代码 diff），`/code-review` 跳过。闭环判据 = Step 1 pytest 全绿 + Step 2 lint 0 新缺陷 + Step 3 契约一致 + Step 4 烟测通过。无 commit（无代码改动）；若 Step 5 补 LEARNINGS，则 commit 产品 repo：

  ```bash
  # 若 Step 5 补了 LEARNINGS：
  git add docs/LEARNINGS.md && git commit -m "docs(learnings): Phase III M4 踩坑追加"
  ```

**验证门 T11（M4 模块退出门）：**
- [ ] `pytest` 全绿（M3 后 96 + F3 +12 + F6 +4 + F7 +6 ≈ 118）。
- [ ] `lint` 全库：0 新缺陷（15 rule：13 + raw_lost + references_archived）。
- [ ] `--archive [--apply]` / `--restore <slug>`：归档/恢复原子（移文件 + manifest 标 + INDEX 排除）。
- [ ] `--rename <old> <new>`：manifest 迁移 + 全库双链替换（含 `[[old|display]]`）+ 旧 slug 入 aliases。
- [ ] `--recover`：四态判定收敛 manifest（窗口 A/B/C/D 一致性 + 幂等）。
- [ ] AGENTS.md <200 行（§3.5 库管理命令 ~20 行 → ~171 行）。
- [ ] spec v1.6（归档定性 + C2 精确化）；SCHEMA §8.5（归档目录与活跃集）+ §8.1（archived 字段）。
- [ ] manifest 自洽（真实 9 卡无 archived 字段 = 默认 false = 活跃）。

**风险：** F7 --recover 是模块最高风险——T1 一致性证明（四窗口）+ T10 测试覆盖（窗口 A/B/C + created + 幂等）双重兜底。F3 原子回滚（try/except）+ F6 正则边界（`[[old|display]]`）已修复。

---

## 自审清单（落盘后填）

- [ ] **spec 覆盖**：
  - F3（删 raw 归档）：lint raw_lost/references_archived = T5/T6；compile --archive/--restore = T7/T8；spec 归档定性 = T2；SCHEMA archive/ + archived 字段 + 活跃集 = T3；AGENTS 删 raw 流程 = T4。**全覆盖**。
  - F6（--rename）：compile --rename = T9；SCHEMA §4.2 已有（不改）；AGENTS 改名流程 = T4。**全覆盖**。
  - F7（--recover）：step 0 设计 = T1；compile --recover = T10；spec C2 精确化 = T2。**全覆盖**。
  - **无 spec 遗漏项**。

- [ ] **占位扫描**：无 TBD / TODO / 空 code 块。每 Task 的 TDD 测试代码 + 实现代码 verbatim 给出（含 `archive_cards`/`restore_card`/`rename_card`/`recover` 全函数、四态判定伪代码、正则 `[[old|display]]` 修复）。既有测试修正（T5 RED / T8 _parse_argv 适配 / T9 `test_cli_rename_exit1` 改名 / T10 删 `test_cli_recover_exit1`）逐个给 old→new。

- [ ] **类型一致**：
  - `archive_cards(vault_root, apply=False) -> dict` 返回 `{"archived": [...]}` 或 `{"candidates": [...]}`；
  - `restore_card(vault_root, slug) -> dict` 返回 `{"restored": [...]}`；
  - `rename_card(vault_root, old, new) -> dict` 返回 `{"renamed": [...]}`；
  - `recover(vault_root) -> dict` 返回 `{"recovered": [...], "suspect": [...], "staging_cleaned": int}`；
  - `_parse_argv` 返回 6-tuple `(flags, positionals, commit_sid, rename_old, rename_new, restore_slug)`——main 内解包一致；
  - `_check_broken_link(c, slugs, alias_to_slug, archived_slugs, findings)` 签名——T6 实现 + run_lint 调用一致；
  - `_check_raw_lost(manifest, vault_root, findings)` 签名（无 cards 参数——raw_lost 扫 manifest 条目不扫 wiki 卡）——run_lint 调用一致；
  - `_dir_to_type(dir_name) -> str`——recover 内调用一致；
  - manifest `archived`/`archived_at` 字段——T3 SCHEMA / T8 archive_cards / T8 restore_card / T6 lint 一致。

- [ ] **F7 step 0 一致性证明重点核**：
  - 逐窗口证明 A/B/C/D：A（MAINTAIN，卡=baseline，删 staging）✅；B（FORWARD 已落盘卡，旧卡丢失不阻止收敛）✅；C（FORWARD，幂等）✅；D（noop）✅。
  - 幂等性：全基于磁盘真值（actual_hash = sha256(read_bytes)），不依赖上次 recover 状态 ✅。
  - baseline 缺失降级：`elif baseline and actual_hash == baseline` 的 `baseline` 真值检查 = 降级门 ✅。
  - spec C2 精确化：从"回滚 manifest 到上一一致态"→"收敛 manifest 到与磁盘一致态"（窗口 B 旧卡丢失使纯回滚不可达）✅。
  - 与 F3 一致性：共享 `_write_manifest` + manifest 最后写 + regen INDEX + 不走 staging/journal ✅。

- [ ] **契约纪律**：T2 spec → T3 SCHEMA → T4 AGENTS → T5/T6 lint → T7/T8 compile → T9 rename → T10 recover。**先 spec 后 SCHEMA/AGENTS 后代码** 守住。

- [ ] **双仓 commit**：产品 repo（T2 spec / T11 LEARNINGS）用 `git add`；vault（T3 SCHEMA / T4 AGENTS / T5–T10 lint/compile/test）用 `git -C vault`。

- [ ] **R2 行数**：AGENTS.md T4 加 §3.5（~20 行）→ ~171 行 < 200 ✅。

- [ ] **lint rule 序**：M3 后 13 → M4 加 `raw_lost`=14 + `references_archived`=15。`broken_link` 修改（加 archived 分流）不加编号。

- [ ] **CRLF hash 口径**（L11/L13）：`recover` 的 `actual_hash = hashlib.sha256(card_path.read_bytes()).hexdigest()` 用 `read_bytes()`（落盘字节），不用 `encode()` ✅。`rename_card` 的 `new_hash = hashlib.sha256(new_path.read_bytes()).hexdigest()` 同理 ✅。`archive_cards` 不算 hash（移文件不改字节）。

- [ ] **`[[old|display]]` 边界**（T9 🟡 修复）：正则 `r"\[\[" + re.escape(old) + r"(\|[^\]]*)?\]\]"` + lambda 替换保留 display ✅。

---

*计划结束。下一步：用户复审本文档（重点 T1 F7 step 0 一致性证明 + T6 broken_link 改查 manifest + T9 `[[old|display]]` 正则 + T10 四态判定）→ 确认后由用户对实施时机发话（本次止于 M4 计划，不动任何实施动作）。M4 交付后，按推荐序 M4→M5 推进最后一个模块 plan。*
