# BL-57 SDD 开发启动提示词

> 用途：新开会话执行 BL-57（raw 文件名标题化）实施 plan 的 controller kickoff。复制下方「启动指令」整段到新会话即可。
> 来源：spec v1.0（`docs/superpowers/specs/2026-08-23-raw-filename-title-design.md`，用户已复核通过）+ plan（`docs/superpowers/plans/2026-08-23-bl57-raw-filename-title.md`，subagent 对抗审查 5C/4I/5M 全量吸收）。
> 生成日期：2026-08-23。

---

## 启动指令（复制此段到新会话）

```
我要你作为 controller，用 superpowers:subagent-driven-development（SDD）执行一个批次的实施计划。这是 my-llm-wiki 项目（「编译时 RAG」知识库；Python engine + Obsidian vault；产品 repo + vault/ + vault-test/ 三仓）。

## 真相源（按序读）
1. spec：docs/superpowers/specs/2026-08-23-raw-filename-title-design.md（v1.0）。spec 是 why——三级取值链、sanitize 同族不同则、三入口防复发、判据前置改造、迁移编排的设计依据都在这里。
2. plan：docs/superpowers/plans/2026-08-23-bl57-raw-filename-title.md（10 task，TDD 全程，全部代码块内嵌）。plan 是 how 的定稿。
3. 动手前读 docs/LEARNINGS.md（踩坑预警，尤其 cwd / hash 口径 / 批量循环路径正斜杠铁律）。

plan 已过 subagent 对抗审查（5C/4I/5M 全吸收，Self-Review 段有逐条记录）——其中全部预期数字（190/0、6、卡联动 ≈226 与 ≈16、migrate = 总数 − committed、pytest 289+5 → 297±）都是**实测口径**，执行中与预期不符 = 停批排查，不是「plan 估算偏差」。

## 执行流程（SDD 本地化）
- **不建 worktree**：本批主体含对两个独立 git 仓库 vault/ 与 vault-test/ 的直接操作（二者被产品 repo 忽略、无法隔离），BL-53/56 同型批先例即 master 直行。纪律 = 每 task 一个 commit、可回滚粒度。
- superpowers:subagent-driven-development 为主框架，review 策略按下方「模块级 review」本地化（非 SDD 默认每 task review）。
- **Task 1-8 派 fresh implementer subagent**（给 plan 路径 + task 号 + 场景一句话；plan 内代码/命令/预期输出已自含，implementer 照步骤执行不即兴、不得改写命令形态）→ implementer 自验（RED→GREEN / pytest 全量 / T7 含 dry-run smoke）→ commit → 你核对结果再放行下一 task。
- **Task 9-10（双仓迁移）由你 controller 亲自执行，不派 implementer**：迁移是编排密集型 + 每步有计数核对与「不符即停」判定 + 与用户检查点衔接，controller 直跑最稳。plan 步骤保姆级，逐 Step 执行、逐 Expected 核对。
- ledger：.superpowers/sdd/progress.md，每 task 一行 `BL-57 T<N>: complete (commit <hash>)`（上批行已在文件里，追加勿覆盖）。compaction 后信 ledger + git log，不信记忆。开跑前 cat 一次确认起点。

## 顺序铁律（跨 task 依赖，不得调换）
- T3（路径轴判据解耦）必须先于 T9/T10 的 rename——否则 190 篇被误判扁平、tag 三轴静默塌掉（spec §3.1 的关键坑）。
- T8（协议文档，触 pv）必须先于 T9/T10 的 `--migrate-protocol-version`。
- T9 Step 5 验证链顺序 **sync → migrate → lint** 不得调换（lint 的 protocol_stale 在 migrate 前必报——审查 C4）。

## 全局铁律（每个 task 隐含遵守）
- cwd 固定 E:\AIProject\my-llm-wiki；bash 拼路径一律正斜杠；shell 变量不跨 Bash 调用持久。
- pytest 一律 `.venv/Scripts/python.exe -m pytest -q`；engine 调用按 plan 用 `python`。
- **`--commit` 恒 rc=0**（suspect/skipped 不反映在退出码）：committed/suspect/skipped 计数必须人工比对 plan 预期，不符即停。
- **T9/T10 卡联动严禁改用 sed**——plan Step 3 的 python bytes 级替换脚本是审查 C1/C2/C3 的修正产物：raw 路径实测含半角 `&`（sed replacement 展开毁路径）、17 张多源卡（逐对 cp+sed 会覆盖丢替换）、log.md 必被 grep 误命中（历史留痕不改）。脚本原文执行，不得「简化」回 sed。
- **本批必须操作生产 vault/**（rename + 卡联动是迁移主体）——设计内行为；vault/vault-test 操作严格限于 plan 步骤原文。
- vault/ 与 vault-test/ 独立 git 仓库：按 plan 步骤各自 commit（不积压）；产品 repo 每 task commit。commit message 中文 + 结尾 `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`。
- **产品 repo git add 一律显式路径**——repo 根有我的便签文件 image.png / image0.png / tags（untracked），严禁入库。
- 中文铁律（除代码/标识符/专有名词）；Skill 文档自闭环（T8 协议改动禁引项目 docs / spec / plan / BL 编号，内容内联——SCHEMA/ingest.md/lint.md 改动后 grep `.claude/skills/llm-wiki/` 复核零项目 docs 引用）。
- T9 抽查必含「理论：长文本_&_知识库_&_微调的区别」对应卡（`&` 路径正确替换、无残串）。
- 真实链路验证声明：不为验证造数据写 vault；新约定落盘形态留待下个入库批次自然观察（与 BL-54/55 遗留 #3 合并确认）。

## review 策略（⚠️ 模块级，覆盖 SDD 默认每 task review，省 token）
- implementer 每 task 自验不省；但不每 task 派 task-reviewer。模块末派一次模块 reviewer：
  - T1-T5（sanitize/取值链/判据解耦/两工具改造）→ 模块 review 一次
  - T6-T8（lint 第 28 rule + 迁移子命令 + 协议文档）→ 模块 review 一次
- T9/T10 无独立 reviewer——其验收 = plan 验证链输出逐项核对（计数/lint/pytest/git）。
- 全部完成后 final whole-branch review 一次（最强模型）。
- reviewer finding 与 plan 冲突（plan-mandated finding）：不擅自修、不擅自驳——呈用户裁决。

## 用户协作检查点（执行到即停，找我；这是唯一中断源之一）
1. Task 10 Step 4：Obsidian 实看三项——① tag 面板点任一 `raw/…` tag 结果列表显示中文文档标题（不再一排 index）；② Ctrl+O 输文档标题片段能命中 raw 文件；③ 任选一张 wiki source 卡的 `## 原文` 链接可点开且图正常。三项全过 = 批次闭环；异常 = 停下等我贴截图/DOM。

## 持续执行
不中途问「是否继续」「要不要进下一 task」——我已授权全量执行。只在 BLOCKED 无法解 / 歧义阻碍推进 / plan 预期与实际不符 / 用户协作检查点 / 全部完成时停。每 task 间最多一句进度叙述。

## 完成标志
- 10 task ✅ + 两 vault lint 0 finding（28 rule，含 raw_index_filename）+ pytest 全绿（预期 297±，以实测数为准）。
- 主 vault：rename 190 / skipped 0、卡联动与 commit 计数闭环、migrate 完成；vault-test：rename 6 同法闭环。
- CLAUDE.md 状态行更新（27→28 rule、pytest 基线实测数）+ 登记册 BL-57 行 ⬜→✅ + 维护日志本批条目（含三仓 commits 哈希）。
- final whole-branch review 完成（findings 处理或呈报）。
- 双仓 git 提交完成、无积压；产品 repo 无便签文件混入。
```
