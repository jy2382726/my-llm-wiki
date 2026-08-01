# 复盘清单修复 plan（B-1/B-2/B-4 + A-1/A-2）

> base commit `6d7bfe5` · 2026-08-01
> 来源：Agent Skill 课件入库测试复盘（vault-test，47.6MB PDF → 49 图含 18 orphan）
> 范围：**Group 1 文档沉淀**（B-2/A-1/A-2/B-4，不触 pv）+ **Group 2 B-1 SCHEMA hash 降级**（触 pv + 回填两 vault）。
> **BL-34**（engine 正则修复）不在本 plan，独立任务。

## 问题速记（为什么修）

- **B-1**：SCHEMA frontmatter `hash` 标所有 type **必填**，但 compile/lint **全不读**（compile.py:282 实质比对排除、761 写 manifest 不读、lint 无 frontmatter hash 校验 rule）——「幽灵必填」，留空 `""` 照过 commit + lint 0 finding（本次 source 卡实证）。manifest `raw_hashes` 才是 raw 真相源（BL-26 钉死），`hash` 是冗余人类镜像。**方案 1 降级澄清**。
- **B-2**：refs/ingest.md L16 helper `--place-raw-images <vault> <stem> <type> <id>` 的 `<stem>`（暂存键，原文件名 stem，含特殊字符）vs `<id>`（raw slug）未区分，agent 传错→helper 静默 no-op、图断、难排查。
- **A-1**：暂存 stem（`f.stem`，含空格/中文/`()`）≠ raw_id（slug）两套标识符，传播链（`.ingest-in/<stem>.md` / `<stem>.images/` / index.md 图链前缀 / helper 第2参数）未文档化。
- **A-2**：编卡手动步骤（`compute_file_hash` + journal 多字段 + sid）是 agent 易错点。
- **B-4**：adapters/doc.md TODO「首篇 doc ingest 后校准」PDF/MinerU 分支已实测，Office/markitdown 待测。

## 前置约束

- cwd 固定 `E:\AIProject\my-llm-wiki`；`.venv/Scripts/python.exe`（禁系统 python）。
- **pv 影响**：`compute_protocol_version` = sha256(**AGENTS.md + SCHEMA.md**)。Task 2 改 SCHEMA → pv 变 → 两 vault `protocol_stale` → Task 3 回填。`refs/ingest.md` / `adapters/` / `LEARNINGS` **不参与 pv**。
- **自闭环**：Skill 文档（refs/adapters/AGENTS/SCHEMA）禁引项目 docs（specs/plans/LEARNINGS），内容内联。
- **回填机制**：`compile.migrate_protocol_version(vault_root, force=True)`——刷新所有 protocol_version ≠ 当前的 manifest 条目。

---

## Task 1 · Group 1 文档沉淀（不触 pv，4 处）

一个 implementer 一次做 4 处文档改动：

1. **B-2** `.claude/skills/llm-wiki/refs/ingest.md`：第 1 步 helper 调用处（`--place-raw-images <vault> <stem> <type> <id>` 那行，约 L16）补注释——`<stem>` = `.ingest-in/<stem>.md` 的 stem（原文件名 `f.stem`，**含空格/中文/()`**）≠ `<id>` = agent 起的 raw slug（`[a-z0-9-]`）；helper 靠 `<stem>` 定位 `.ingest-in/<stem>.images/`，传错→静默 no-op、图断。
2. **A-1** `docs/LEARNINGS.md`：加一条——暂存 stem（`f.stem`，原文件名特殊字符原样）与 raw_id（slug）是两套标识符，传播到 `.ingest-in/<stem>.md` / `<stem>.images/` / index.md 图链前缀 / helper `--place-raw-images` 第2参数；agent 编排勿把 helper `<stem>` 传成 slug（关联 BL-34：stem 含 `()`/空格触发正则 bug）。
3. **A-2** `docs/LEARNINGS.md`：加一条——编卡手动步骤（staging → `compute_file_hash` 归一化行尾 → 拼 journal 多字段 `card/action/baseline_content_hash/new_content_hash/raw/tokens/model` → sid 管理）是 agent 易错点，未来 agent 编卡辅助工具首选自动化点。
4. **B-4** `.claude/skills/llm-wiki/protocol/adapters/doc.md`：TODO「首篇 doc ingest 后校准」补一行——PDF/MinerU 分支已于 2026-08-01 实测（Agent Skill 课件 47.6MB→171KB/2351 行+49 图，lint 0 finding）；Office/markitdown 分支待测。

**验证**：4 处文档改完，无代码逻辑变动，pytest 不受影响。自闭环检查（refs/adapters 不引项目 docs）。

---

## Task 2 · B-1 SCHEMA hash 字段降级（方案 1，触 pv）

**目标**：frontmatter `hash` 从「必填」降级为「可选人类镜像」，消除「幽灵必填」误导。

**改动** `.claude/skills/llm-wiki/protocol/SCHEMA.md`（3 处一致）：
- **§2 通用字段表** hash 行：「必填」列 是→**否**；注释补「人类可读镜像，compile/lint 不校验；raw 真相见 manifest `raw_hashes`（§8.3）」。
- **§5**（frontmatter 字段详表）hash 行：必填=是→**否** + 同上注释。
- **§8.2**（多源卡/衍生卡 hash 说明）：同步措辞——hash 是镜像非真相，必填降级（多源卡记主源 / 衍生卡填 "" 的惯例保留，只是不再"必填"）。

**注意**：
- SCHEMA 改 → protocol_version 变 → Task 3 回填两 vault。
- **不改 engine**（compile/lint 本就不读 hash，行为不变；只是协议文档与实际行为对齐）。
- **不删现有卡的 hash 字段**（保留作人类镜像，只是不再"必填"；全库 reformat 留方案 3，本批不做）。

**验证**：SCHEMA 改完，`compute_protocol_version()` 变（与改前不同）。pytest 不受影响。lint 暂报 protocol_stale（所有卡）→ Task 3 回填清零。

---

## Task 3 · 回填两 vault（pv 刷新）

**目标**：Task 2 改 SCHEMA 致 pv 变，两 vault 所有卡 protocol_stale → `migrate force=True` 刷 pv → lint 清零。

**操作**（两 vault 各一次）：
```python
import sys; sys.path.insert(0, '.claude/skills/llm-wiki/engine')
import compile
for v in ['vault-test', 'vault']:
    r = compile.migrate_protocol_version(v, force=True)
    print(v, 'migrated:', len(r.get('migrated', [])))
```

**验证**：
- 两 vault lint `protocol_stale` 清零：
  - `.venv/Scripts/python.exe .claude/skills/llm-wiki/engine/lint.py vault-test` → 0 protocol_stale
  - `.venv/Scripts/python.exe .claude/skills/llm-wiki/engine/lint.py vault` → 0 protocol_stale（vault 原有 confidence_collapse 1 条保留，非本次）
- 两 vault manifest `protocol_version` == 当前 `compute_protocol_version()`。

**注意**：回填改两 vault 的 `.compile-manifest.json`（各 vault 独立 git repo）。回填后各 vault commit manifest。

---

## Task 4 · 验证 + commit + final review

**验证**：
- 产品 repo pytest 全量绿（206 passed + 5 skipped 不变——本批改 SCHEMA/文档，无测试逻辑变动）。
- 两 vault lint protocol_stale 清零（Task 3）。
- 自闭环检查（refs/adapters/SCHEMA 不引项目 docs）。

**commit**：
- **产品 repo**（master）：Task 1（refs/ingest.md + LEARNINGS + adapters/doc.md）+ Task 2（SCHEMA）。
- **vault-test repo**：Task 3 manifest 回填（+ 之前未提交的入库产物是否一并，用户定）。
- **vault repo**：Task 3 manifest 回填。

**commit message**（产品）：
```
docs(B-1/B-2/B-4 + A-1/A-2): 复盘清单修复——hash 降级 + stem 参数语义 + LEARNINGS 沉淀

B-1: SCHEMA hash 字段必填→可选（幽灵必填治理，manifest raw_hashes 是真相源）。
B-2: refs/ingest.md helper <stem> vs <id> 参数语义注释。
A-1/A-2: LEARNINGS 沉淀（暂存 stem≠raw_id / 编卡手动步骤自动化点）。
B-4: adapters/doc.md TODO 补 PDF/MinerU 实测记录。

SCHEMA 改触发 pv 变，两 vault manifest 回填（vault-test + vault）。

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>
```

**final whole-branch review**（opus）：审 `6d7bfe5..HEAD` 整批 + 回填正确性。

---

## 验收

| 项 | 标准 |
|---|---|
| B-2 | refs/ingest.md helper 调用处含 `<stem>` vs `<id>` 区分注释 |
| A-1/A-2 | LEARNINGS 加 2 条（stem 标识符 / 编卡步骤） |
| B-4 | adapters/doc.md TODO 含 PDF/MinerU 实测记录 |
| B-1 | SCHEMA hash 必填→否 + 注释指向 manifest raw_hashes；§2/§5/§8.2 三处一致 |
| 回填 | 两 vault lint protocol_stale 清零；manifest pv == 当前 compute_protocol_version |
| 全量 | pytest 206 passed + 5 skipped 不变；自闭环（协议文件不引 docs） |

---

*本 plan Group 1（文档，不触 pv）+ Group 2（B-1 SCHEMA 协议变更 + 两 vault 回填）。base `6d7bfe5`。BL-34 不在本 plan。*
