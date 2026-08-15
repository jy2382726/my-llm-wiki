# CLAUDE.md「当前状态」去流水账设计

> 日期：2026-08-15　状态：已批准（用户三问定案 + 设计呈现一次通过，授权免逐步确认）
> 触发：用户提出——CLAUDE.md 不应记流水账，只记当前里程碑；其余迁移或确认已有管理。

## 1. 背景与问题

CLAUDE.md「当前状态」段（L23–L63）累积了 Phase I–V 概述段 + 约 20 个批次收口段（Phase IV 技术债、Phase V 解耦、BL-3、MinerU 重构、BL-24/25/26、BL-24 扩展、BL-30、BL-32、自闭环解耦、BL-19…22、复盘修复、同步 P0-P1、B 根治、BL-34/36、BL-37、BL-38、别名冲突、BL-39…46、BL-47/48、BL-49），每段高密度长段，总计约 41 行、占全文约四分之一。成因是「每批收口往 CLAUDE.md 追加一段」的隐性惯例。

**重复确认（探索结论）**：这 20 段与三处已有管理高度重复，属第四重冗余——

| 已有管理处 | 覆盖 |
|---|---|
| [登记册](../../backlog/future-work-and-tech-debt.md) §2 登记表（每条 BL 的 ✅ 收口记录）+ §4 维护日志（每批次一条） | 与 CLAUDE.md 批次段几乎一一对应，且**更详细** |
| `docs/superpowers/plans/` 21 个 plan 文档 | 每批完整实施过程 |
| git log | 每批 commit |

抽查 Phase IV / BL-3 / BL-39…46 / BL-47/48 / BL-49 各段：登记册版本均更详细，CLAUDE.md 段落无独有信息。`docs/project-overview.md`（1809 行）为设计详解、无历史时间线，不构成又一处管理。

## 2. 用户三问定案

1. **历史处置**：直接删（不迁移、不建新历史文档）——历史已由登记册 §4 + plans + git log 三重管理。
2. **保留粒度**：阶段定位 + 事实清单（约 8–10 行）——顶部 1–2 行阶段定位，下方稳定事实条目。
3. **防复发**：CLAUDE.md「开发约定」加维护纪律条目 + memory 同款记录，双保险。

## 3. 变更内容（纯文档，4 处）

### ① 删除 L23–L63 全部批次段

含 Phase I–V 概述段与 20 个批次段。删除安全性保障：

- 实施时全量快扫一遍各段 vs 登记册，确认无独有信息（抽查已建立信心，不做逐段字级 diff）。
- 散落各段中「仍有效的事实」的归宿（均已覆盖，不丢）：
  - pytest 当前基线（266 passed + 5 skipped）→ 新事实清单；
  - lint 22 rule / engine 命令集 → L65 engine 清单（更新至最新，补 `--journal-append` / `--append-related` / `--find-related` / `--normalize-md`）；
  - Skill 文档自闭环原则 → 「开发约定」既有条目 + memory `skill-vault-self-contained-no-docs-refs`；
  - pytest 历史数字演进、pv 指纹演进、Phase I–III 细节 → git log / 维护日志 / 设计 spec 均可查，弃。

### ② 新写「当前状态」段（目标形态，≤12 行）

```markdown
## 当前状态（2026-08-15）

**阶段**：Phase I–V 全部完成，当前处于运维优化期——按登记册滚动批次收口（最近批次见登记册维护日志）。

- engine 已完整实施（产品 repo `.claude/skills/llm-wiki/engine/`）：`compile.py`（plan/commit/sync + archive/restore/rename/recover + journal-append/append-related/find-related）+ `lint.py`（**22 rule**）+ `ingest_front.py`（归一化前端 + normalize-md）+ `protocol/`（SCHEMA + AGENTS + adapters/）。
- 测试基线：pytest **266 passed + 5 skipped**（L2 integration）。
- `src/` 仍空（Path A，预留 Path B）；`tests/` 含 test_compile/lint/ingest_front* + fixtures + conftest + requirements-dev.txt。
- **动手前先读**：[设计 spec](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)（版本号由文档内管理）；任何实施前读 [LEARNINGS.md](docs/LEARNINGS.md)（踩坑预警）。
- 向前看的未完成事项真相源：[登记册](docs/backlog/future-work-and-tech-debt.md)。
```

（最终措辞实施时微调，形态与行数以此为准。）

### ③ 「开发约定」加维护纪律

新增一条：

> **CLAUDE.md 状态段纪律**：批次收口记录只进登记册（§2 状态列 + §4 维护日志），不进 CLAUDE.md；「当前状态」仅在阶段或事实变化时更新（如 pytest 基线变、engine 新命令落成、阶段切换），禁止追加批次段落。

### ④ memory 新记一条

同款纪律写入 memory（type: feedback），防跨会话复发。

## 4. 顺带微调（1 处）

「关键指针」段实施计划行「（Phase II `2026-07-12-implementation-plan.md` + Phase III 各模块 plan + Phase IV 技术债批次 `2026-07-18-tech-debt-batch.md`）」描述已过时（漏 8 月各批次），顺带泛化为不逐一列举的目录描述。仅此一句，指针段其余不动。

## 5. 明确不做（scope 外）

- 不动登记册（§4 维护日志继续作为批次历史正式管理处；§3「Phase IV 优先级建议」标题过时，不动）。
- 不动 project-overview.md / plans / LEARNINGS / Skill 文档。
- 不建新历史文档。
- 「开发约定」既有条目中的授权历史措辞（如 L85「2026-07-18 用户授权 BL-3 局部用」）不动——约定正文语境，surgical。

## 6. 验收标准

1. CLAUDE.md 总行数 168 → 约 115–125 行。
2. 「当前状态」段 ≤ 12 行（含阶段定位 + 事实清单）。
3. 「当前状态」段内零批次段落残留（`grep "BL-"` 该段无命中；「开发约定」既有提及不计）。
4. 登记册 / plans / git log 零改动（历史可查性不变）。
5. memory 新条目落盘且 MEMORY.md 索引更新。
