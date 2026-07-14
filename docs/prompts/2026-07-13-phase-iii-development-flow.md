# Phase III 开发流程手册

> **用途**：推进 my-llm-wiki Phase III（5 模块 M1–M5，~51 commit）开发。本手册是**主控文档**——你按「Part 1 流程框架」滚动推进，每到一个模块就复制「Part 2 对应提示词」发起会话。
> **关联**：[Phase III backlog（模块编排 + F1–F9 规格）](../superpowers/specs/2026-07-13-phase-iii-backlog.md) · [M1 plan（已交付）](../plans/2026-07-13-phase-iii-m1-content-presentation.md) · [design spec v1.4](../superpowers/specs/2026-07-12-llm-wiki-design.md) · [Phase II kickoff（前阶段范式）](phase-ii-kickoff.md)。
> **维护**：每完成一个模块，回本手册勾选进度、记录踩坑到 [`../LEARNINGS.md`](../LEARNINGS.md)。

---

## Part 1 · 流程执行框架

### 1.1 这份手册怎么用

Phase III 是 **5 个独立模块**（M1–M5），不是一个 monolithic 大任务。推进方式 = **滚动式**：做完一个模块，再写下一个模块的 plan，再实施。**不要一次把 5 份 plan 全写完再统一开发**（理由见 1.3）。

每个模块的标准动作：
1. 翻到 Part 2 该模块的提示词，复制全文，发起新会话（或本会话续做）。
2. 该提示词会驱动 Claude 先 **writing-plans**（M2–M5）或直接 **subagent-driven 实施**（M1）。
3. plan 写完 → 你审 → 审过用「通用实施提示词」实施 → 验收门过 → 回本手册取下一模块。

### 1.2 推进策略：滚动式（实施 → 写下一份 plan → 实施）

```
M1（已有 plan → 实施 → 验收）
  → M3（写 plan → 审 → 实施 → 验收）
  → M2（写 plan → 审 → 实施 → 验收）
  → M4（写 plan [含 F7 step 0] → 审 → 实施 → 验收）
  → M5（写 plan [含 F8 step 0，可能剔除] → 审 → 实施 → 验收）
  → Phase III 收口（Part 3）
```

### 1.3 为何不一次写完所有 plan

1. **M3–M5 的 plan 依赖「上一模块实施后」的代码现状**。M1 改了 `lint.py`（11→13 rule、`_REQUIRED_FIELDS` 加 `summary`、`_fm` 改签名）、`compile.py`（`regen_index` 3-tuple→4-tuple、行号漂移）、`SCHEMA`/`AGENTS`（章节号、字段表）。现在写 M3–M5 plan = 基于 M1 前的旧快照，M1 一落地就大面积返工。
2. **实施经验反哺 plan 质量**。M1 跑一遍暴露 plan 的隐藏问题（fixture 设计、retro-fit 流程、commit 边界），M3–M5 写得更准。
3. **M2/M4 依赖 M1 落地**（M2 topic 重生依赖 M1 三区结构；M4 lint 改动依赖 M1 后的 rule 基线）。M1 不落地，这些 plan 部分假设悬空。
4. **骨架模块的 step 0 设计决策**（F7 回滚点 / F8 可修范围 / F9 序列化器）推迟到实施前做，信息更充分，现在拍板易拍错。

### 1.4 模块顺序与依赖

| 序 | 模块 | F 项 | 成熟度 | ~commit | 关键依赖 / 风险 |
|:--:|---|---|:--:|:--:|---|
| 1 | **M1 内容展现** ✅ | F2→F1 | ✅完整→**已实施** | 13 | 奠基，无依赖；已有 plan；**已完成 2026-07-14（lint 11→13，pytest 55 passed，0 卡缺陷）** |
| 2 | **M3 commit/格式层** ✅ | F5+F9 | 🦴骨架→**已实施** | 10 | step 0 审过；**已完成 2026-07-14（commit_session 三件套 + 序列化器 + 9 卡 reformat，pytest 73）** |
| 3 | **M2 topic 自动化** ✅ | F4 | 🦴骨架→**已实施** | 6 | 依赖 M1 三区；**已完成 2026-07-14（两入口 DRY + pytest 96）** |
| 4 | **M4 库管理命令** ✅ | F3→F6→F7 | 🦴骨架→**已实施** | 16 | F7 方案三 journal 反演；**已完成 2026-07-14（lint 13→15 + archive/restore/rename/recover，pytest 121）** |
| 5 | **M5 lint 自动修** ❌剔除 | F8 | 🦴骨架→**剔除** | 0 | step 0 评估 2026-07-14：可修 rule（manifest_missing/topic_structure/raw_lost）已有 sync/refresh-topics/archive，--fix 增量价值小 |

> spec 关键路径是 `M1→（M2∥M3∥M4）→M5`。本手册**推荐串行 M1→M3→M2→M4→M5**：M3 规则已定最稳先做；M2 低风险；M4 高风险靠后；M5 可能剔除放最后。滚动串行还能避免多模块同时改 `compile.py`/`lint.py` 起 merge 冲突。

### 1.5 标准模块循环（每模块走一遍）

```
[已有 plan?]
  是（M1）→ 直接进「实施」
  否（M2–M5）→ 进「写 plan」
            ↓
写 plan（writing-plans + Self-Review）→ 落 docs/superpowers/plans/
            ↓
        你审 plan（对照 spec 查覆盖 / 扫占位 / 查类型一致）
            ↓ 审过
通用「实施 plan」提示词 → subagent-driven，每 Task 走 §1.9 验证闭环
            ↓                 （代码审查 + 分级修复 + 闭环才放行，防连锁漂移）
        模块验收门（1.8 清单，含 🔵 minor 清零）过
            ↓
回本手册取下一模块
```

### 1.6 贯穿铁律（红线，每个 prompt 都隐含包含）

- **语言中文**（根 `CLAUDE.md`）；代码 / 标识符 / 专有名词（RAG、slug、`summary`、`compile.py` 等）保留英文。
- **spec 是唯一真相源**（当前 v1.4；M1 Task 1 升 v1.5）。契约变更**不重开**已锁决策。
- **契约纪律（铁律）**：先 spec → 后 SCHEMA/AGENTS → 后 lint/compile 代码 → 后 wiki 卡跟进。
- **改 wiki 卡走 `compile.py --commit`**（AGENTS §3）：写 `.staging/` + session journal + `--commit`，**不手改 `wiki/`**。
- **双仓 commit**（cwd = 产品 repo 根）：产品 repo `git add …`；vault `git -C vault add …`。
- **TDD**：lint/compile task 走 RED→GREEN→commit；pytest 是 dev 依赖（`vault/.scripts/`，不建根 `tests/`）。
- **runtime 零依赖**（stdlib 优先）；加 `pyyaml` 是破红线，须用户显式批准 + 记 config/README。
- **AGENTS.md <200 行（R2）**；每加一段自检 `wc -l`。
- **越界守则**：每行改动可追溯到明确需求；"顺手做个 X" → 默认否决。

### 1.7 骨架模块的 step 0 前置（写 plan 时第一个 Task）

骨架级 F 项（F4–F9）的 plan **第一个 Task 必须是「设计决策」**（不是占位，是真实产出）：

| 模块 | step 0 决策 | 产出 | 备注 |
|---|---|---|---|
| **M3** | F9 序列化器路径（手写 `_serialize_frontmatter` vs `pyyaml`，按 R1 判据先评手写）+ F5 实质变更 diff 算法（`##相关`/lint 修不 bump，其他节 bump） | 决策 + 算法 | 手写难点 = 对象数组（`conflicts`） |
| **M2** | 无（依赖 M1 三区，机械生前两区、不碰③导读） | — | 低风险 |
| **M4** | **F7 回滚点机制**：三方案（manifest 快照 / git ref / session journal 反演）trade-off + 一致性证明；推荐 session journal 反演（守零依赖、精确到操作级） | 回滚点设计文档（plan 内） | **模块最高风险**：误回滚 → manifest 损坏 → 全库 lint 爆雷；设计须与 F3 `--archive` 一致 |
| **M5** | **F8 可修范围评估**：逐 rule 评哪些可机械自动修；≥2 条才实施，否则**剔除**（类 C3） | 评估报告（plan 内） | 评估限 step 0 完成，不无限延期；可能让模块缩水/剔除 |

> step 0 产出须**先过你审**，再排后续实现 Task（尤其 M4-F7、M5-F8）。

### 1.8 模块验收通用清单（每模块退出门）

- [ ] 该模块 plan 的所有 Task 完成、commit 落地（双仓分明）。
- [ ] `cd vault && python -m pytest .scripts/ -v` 全绿（含本模块新增测试 + 既有无回归）。
- [ ] `cd vault && python .scripts/lint.py` 全库：**0 新缺陷**（仅预期统计警告如 `confidence_collapse`）。
- [ ] 触碰 wiki 卡的 Task：卡经 `--commit` 落盘（非手改）、manifest 自洽（`content_hash` 同步）。
- [ ] `wc -l vault/AGENTS.md` < 200（R2）。
- [ ] spec / SCHEMA / AGENTS 三层契约一致（无残留旧格式）。
- [ ] 踩坑记入 [`../LEARNINGS.md`](../LEARNINGS.md)。
- [ ] 本模块积累的 🔵 minor 已从 [`phase-iii-minor-backlog.md`](phase-iii-minor-backlog.md) 批量修复（或显式标注留 Phase 收尾）。
- [ ] 回本手册勾选该模块完成。

### 1.9 Task 验证闭环质量门（SDD 强制 · 防连锁漂移）

> **这是 SDD 流程的硬质量门，每个 Task 末尾必须走，不可跳。** 提示词（Part 2）已把本节纪律嵌入实施类提示词；写-plan 类提示词要求 plan 的 Task 结构含本节闭环步骤。

**为什么强制（连锁漂移机理）**：Phase III 各 Task 间有**强接口依赖**——lint rule 注册序、`_REQUIRED_FIELDS`、`regen_index` 签名、`_fm` helper、staging→commit 流程、manifest 字段。一个 Task 的 🔴/🟡 缺陷若不闭环就进下一 Task，会**污染下游接口**：下游 Task 基于错误上游产出继续建，越错越远，最终整模块返工（"连锁漂移"）。故每个 Task 必须**在本 Task 内**完成验证闭环，才允许放行下一 Task。

**每个 Task 末尾的强制闭环（SDD 每 Task，不可跳）**：

1. **实现 + 自验**：跑该 Task 的 pytest（GREEN）+ 相关 `lint.py`（若触 lint）。
2. **代码审查**：对当前 Task 的 diff 跑 `/code-review`（或 `superpowers:requesting-code-review`），输出按三级分类：
   - 🔴 **critical blockers**：阻断性（逻辑错 / 接口签名不符 / 测试假绿 / 契约违反 / 数据损坏风险）。
   - 🟡 **important improvements**：重要（边界遗漏 / 类型不一致 / 测试覆盖不足 / 偏离既定模式 / 错误处理缺失）。
   - 🔵 **minor**：次要（命名 / 注释 / 微优化 / 风格）。
3. **分级处理（硬纪律）**：
   - 🔴 critical + 🟡 important → **本 Task 内必须全部修复**；修复后**重跑 `/code-review`** 确认这两类**清零**，才允许 commit。**严禁带病进下一 Task。**
   - 🔵 minor → **不在本 Task 修**，追加一行到 [`phase-iii-minor-backlog.md`](phase-iii-minor-backlog.md)（模块 / Task / file:line / 描述），继续推进。
4. **闭环判据**（四项全满足才放行下一 Task）：
   - [ ] 该 Task pytest PASS + 相关 lint 0 新缺陷。
   - [ ] `/code-review` 的 🔴 critical + 🟡 important **清零**（🔵 minor 可残留，已入册）。
   - [ ] commit 落地（双仓分明）。
   - [ ] 审查结果随 Task 报告附上（critical/important 清零证据 + 本 Task 新增 minor 条目数）。
5. **放行**：闭环全满足 → 进下一 Task；任一未满足 → 留本 Task 修，**不进下一 Task**。

**🔵 minor 的统一修复时机**：
- **模块收尾**（§1.8 验收门）：修掉本模块积累的 minor。
- **Phase III 收尾**（Part 3）：清空整个 [`phase-iii-minor-backlog.md`](phase-iii-minor-backlog.md)。

> **审查工具**：`/code-review` 审当前 diff（建议 effort=medium 起；触碰核心逻辑如 `commit_session` / manifest 写入的 Task 用 high）——它输出分级 findings，正好对应本节三级。修完用 `/code-review` 复审确认 🔴🟡 清零；或用 `superpowers:verification-before-completion` 做完成前最终验证。`superpowers:receiving-code-review` 规范审查反馈的处理（逐条核、不盲从、不漏修）。

---

## Part 2 · 模块调用提示词

> **使用说明**：复制目标模块提示词的代码块全文，作为会话首条指令。每个提示词已自包含（依据 / skill / 纪律 / step 0 / 产出 / 验收 / 等审 gate），新会话的 Claude 无需本次对话上下文即可切入。
>
> **全局质量门（适用于所有提示词，见 §1.9）**：SDD 流程中每个 Task 完成后**必须**走验证闭环——代码审查（`/code-review`）→ 三级分类 → 🔴critical + 🟡important **本 Task 内修到清零**才放行下一 Task（防连锁漂移）→ 🔵minor 入 [`phase-iii-minor-backlog.md`](phase-iii-minor-backlog.md)。**写-plan 提示词产出的 plan，其每个 Task 末尾必须含该闭环步骤**；**实施类提示词**（M1 / 通用模板）按该闭环逐 Task 执行。

### M1 · 内容展现（直接实施 · 已有 plan）

**何时用**：Phase III 第一个模块，立即开工。M1 plan 已写好并自审。

```
现在执行 Phase III · M1（内容展现：INDEX summary + topic 三区）的实施。

【依据】
- plan（已自审，权威）：docs/superpowers/plans/2026-07-13-phase-iii-m1-content-presentation.md
- spec：docs/superpowers/specs/2026-07-13-phase-iii-backlog.md §F1 / §F2

【执行方式】
用 superpowers:subagent-driven-development，按 plan 的 12 个 Task（F2 阶段 T1–T7 → F1 阶段 T8–T12）逐个推进。每 Task 派新 subagent + 两段评审，Task 间停下来等我审再放行。

【要点】
- 契约纪律：先 spec(T1) → SCHEMA(T2/T8) → AGENTS(T3/T9) → 代码(T4/T5/T10) → 卡(T6/T11)。
- 改 wiki 卡走 compile.py --commit（T6 9 卡 retro-fit / T11 domain-ai-rag）；9 卡全 origin=manual，journal raw=null 无降级。
- 双仓 commit：design spec / plan 在产品 repo（git add）；SCHEMA/AGENTS/lint/compile/卡在 vault（git -C vault）。
- TDD：T4（summary）/ T5（regen summary）/ T10（topic_structure）走 RED→GREEN→commit。
- lint rule 序 11→12（summary）→13（topic_structure）；_REQUIRED_FIELDS 加 summary 后同步更新 test_lint.py 的 _fm helper。
- AGENTS.md <200 行（R2，T3/T9 自检）。

【Task 验证闭环质量门（每 Task 末尾强制 · 见手册 §1.9 · 防连锁漂移）】
每个 Task 实现完成后，必须走闭环，缺一不可：
1. 跑该 Task 的 pytest（GREEN）+ 相关 lint.py 验证。
2. 对当前 Task diff 跑 /code-review，按 🔴critical / 🟡important / 🔵minor 三级分类。
3. 🔴critical + 🟡important → 本 Task 内必须全部修复 → 修复后重跑 /code-review 确认这两类清零 → 才允许 commit + 进下一 Task（严禁带病进下一 Task：Phase III Task 间强接口依赖，一处未闭环会连锁污染下游）。
4. 🔵minor → 不在本 Task 修，追加一行到 docs/prompts/phase-iii-minor-backlog.md。
5. 闭环判据：pytest PASS + lint 0 新缺陷 + /code-review 的 🔴🟡 清零 + commit。
停下等我审时，附该 Task 的 /code-review 结果（🔴🟡 清零证据 + 本 Task 新增 🔵minor 条目）。

【第一个动作】读 plan 全文 → 用 subagent-driven 派 T1 implementer → T1 走完上述闭环 → 停下等我审（附 /code-review 结果）→ 进 T2。
【纪律】遇到 plan 与代码现状不符或协议歧义，先问，别擅自改规则。
```

---

### 通用「实施 plan」提示词模板（M2–M5 plan 审过后用）

**何时用**：M2/M3/M4/M5 的 plan 写完、你审过之后，启动实施。把 `<plan-path>` / `<module>` 替换为该模块实际值。

```
现在执行 Phase III · <模块名> 的实施。

【依据】
- plan（已审过，权威）：<plan-path>
- spec：docs/superpowers/specs/2026-07-13-phase-iii-backlog.md §对应 F 项

【执行方式】
用 superpowers:subagent-driven-development，按 plan 的 Task 逐个推进。每 Task 派新 subagent + 两段评审，Task 间停下来等我审再放行。骨架模块若 plan 的 Task 1 是 step 0 设计决策，先做 Task 1、产出决策过我审，再排后续实现 Task。

【红线】
- 契约纪律：先 spec → SCHEMA/AGENTS → 代码 → 卡。
- 改 wiki 卡走 compile.py --commit；双仓 commit（产品 repo git add / vault git -C vault）。
- TDD（pytest 在 vault/.scripts/）；runtime 零依赖（pyyaml 须我批准）；AGENTS.md <200 行。
- 实施前先读当前 vault/.scripts/compile.py、lint.py、SCHEMA.md、AGENTS.md 确认代码现状（plan 基于本模块启动时的快照，若与现状不符以现状为准并反馈）。

【Task 验证闭环质量门（每 Task 末尾强制 · 见手册 §1.9 · 防连锁漂移）】
每个 Task 实现完成后，必须走闭环，缺一不可：
1. 跑该 Task 的 pytest（GREEN）+ 相关 lint.py 验证。
2. 对当前 Task diff 跑 /code-review，按 🔴critical / 🟡important / 🔵minor 三级分类。
3. 🔴critical + 🟡important → 本 Task 内必须全部修复 → 重跑 /code-review 确认清零 → 才允许 commit + 进下一 Task（严禁带病进下一 Task：强接口依赖，一处未闭环连锁污染下游）。
4. 🔵minor → 不在本 Task 修，追加一行到 docs/prompts/phase-iii-minor-backlog.md。
5. 闭环判据：pytest PASS + lint 0 新缺陷 + /code-review 的 🔴🟡 清零 + commit。
停下等我审时，附该 Task 的 /code-review 结果（🔴🟡 清零证据 + 本 Task 新增 🔵minor 条目）。骨架模块 plan 的 Task 1 若是 step 0 设计决策，该 Task 同样走闭环（决策过我审 = 该 Task 🔴🟡 清零）。

【第一个动作】读 plan 全文 + 读当前代码现状 → 用 subagent-driven 派 Task 1 implementer → Task 1 走完上述闭环 → 停下等我审（附 /code-review 结果）。
【纪律】遇到协议歧义或 plan 失准，先问，别擅自补规则。
```

---

### M3 · commit/格式层（先写 plan · F5 + F9）

**何时用**：M1 实施完成、验收门过后。M3 规则已定（F5/F9 设计在 SCHEMA/AGENTS，纯实现），最稳，先于 M2/M4/M5。

```
现在为 Phase III · M3（commit/格式层：F5 commit 路径增强 + F9 YAML 风格统一）编写实施 plan。

【依据】
- spec（骨架，核心决策+改动范围+风险已定）：docs/superpowers/specs/2026-07-13-phase-iii-backlog.md §F5 / §F9
- 上游：F5 规则见 SCHEMA §14（updated bump）+ AGENTS §1④ + 附录 C2 v1.3（重算校验）+ SCHEMA §12（log 轮转）；F9 序列化器见 SCHEMA §5/§6 frontmatter 子集。
- M1 已实施——读当前 vault/.scripts/compile.py、lint.py、wiki/SCHEMA.md、AGENTS.md 确认代码现状（勿用 M1 前旧快照；尤其 regen_index 已含 summary、行号已漂移）。

【step 0（plan 的第一个 Task，产出决策过我审再排实现）】
- F9 序列化器路径：手写 _serialize_frontmatter（守零依赖，对象数组 conflicts 是难点）vs 加 pyyaml（破红线，须我批准）。按 R1 判据先评手写可行性，冲突对象数组才投降 pyyaml。
- F5 实质变更 diff 算法：按 ## 分节 hash 对比；frontmatter 逐字段比（排除 hash/updated）；##相关 节变化 / lint 自动修 不 bump，其他节 bump。
- manifest 同步：F9 全量 reformat 改所有卡字节 → content_hash 全变 → 走 commit_session 一次性提交 vs 独立批量重算工具，plan 内定。

【执行】用 superpowers:writing-plans，落 docs/superpowers/plans/2026-07-13-phase-iii-m3-commit-format.md。
【产出】bite-sized Task + 完整 TDD 代码，无占位；写完做 Self-Review（spec 覆盖/占位扫描/类型一致）。plan 的每个 Task 末尾必须含验证闭环步骤（按手册 §1.9：实现→pytest/lint→/code-review 三级分级→修 🔴🟡 至清零→🔵minor 入 docs/prompts/phase-iii-minor-backlog.md→commit），不得只写到 commit（否则 SDD 执行时跳过审查）。
【红线】契约先 spec 后 SCHEMA/AGENTS；TDD；改卡走 commit；runtime 零依赖；AGENTS <200 行。
【完成】plan + Self-Review 完成 → 停下等我审，审过再用「通用实施 plan」提示词实施。
```

---

### M2 · topic 自动化（先写 plan · F4）

**何时用**：M3 实施完成后（M2 依赖 M1 三区，低风险，可紧跟 M3）。

```
现在为 Phase III · M2（topic 自动化：F4 refresh + regen 归并）编写实施 plan。

【依据】
- spec（骨架）：docs/superpowers/specs/2026-07-13-phase-iii-backlog.md §F4
- 整合理由：Phase II 延期的 lint --refresh-topics + regen_topics 本质同一机制（topic 前两区机械重生），归并为一个功能、两入口。
- 依赖：M1 三区结构（SCHEMA §6.4）已落地——读当前 vault/.scripts/compile.py、lint.py 确认现状。

【核心决策（spec §F4 已定）】
- 两入口：① compile 期（--commit 后）自动生 topic 的 ①静态成员列表 ②Dataview（regen）；② lint.py --refresh-topics 手动触发。
- 只机械生前两区，不动 ③核心导读嵌入（agent 手编，机械重生不碰）。

【执行】用 superpowers:writing-plans，落 docs/superpowers/plans/2026-07-13-phase-iii-m2-topic-regen.md。
【产出】bite-sized Task + 完整 TDD 代码，无占位；Self-Review。plan 的每个 Task 末尾必须含验证闭环步骤（按手册 §1.9：实现→pytest/lint→/code-review 三级分级→修 🔴🟡 至清零→🔵minor 入 docs/prompts/phase-iii-minor-backlog.md→commit），不得只写到 commit。
【红线】契约先 spec 后 SCHEMA/AGENTS；TDD；runtime 零依赖；AGENTS <200 行；不碰③导读嵌入。
【完成】plan + Self-Review → 停下等我审，审过用「通用实施 plan」提示词实施。
```

---

### M4 · 库管理命令（先写 plan · F3 + F6 + F7 · 模块最高风险）

**何时用**：M2 实施完成后。**F7 是 Phase III 最高风险项**，plan 的 step 0 回滚点设计是关键前置。

```
现在为 Phase III · M4（库管理命令：F3 删raw归档 + F6 --rename + F7 --recover）编写实施 plan。

【依据】
- spec：docs/superpowers/specs/2026-07-13-phase-iii-backlog.md §F3（完整规格）/ §F6（骨架）/ §F7（骨架·高风险）
- 上游：F6 规则见 SCHEMA §4.2；F7 语义见附录 C2；F3 与 F7 同属库管理命令族，设计须一致（F3 --archive 作 F7 模式参考）。
- 读当前 vault/.scripts/compile.py（main 路由、commit_session）、lint.py（rule 基线）、SCHEMA §8（manifest）确认现状。

【step 0（plan 第一个 Task，产出过我审再排实现——F7 必须先出回滚点设计）】
- F7 回滚点机制：三方案 trade-off（manifest 快照 / git ref / session journal 反演）+ 一致性证明。推荐 session journal 反演（守零依赖、精确到操作级、复用现有 journal）；git ref 与零依赖精神冲突。step 0 据此细化 + 一致性证明，过审后再排 F7 实现步骤。
- F3 原子性：--archive --apply 多文件移动无法单次 rename 原子化，须先备份待移文件、任一步失败回滚还原（具体策略 plan 内定）。

【核心决策（spec 已定）】
- F3：lint raw_lost 检测 + compile --archive [--apply] 执行（分离）；软删除（archive/，manifest 标 archived，可 --restore）；broken_link 规则改：target=archived slug → 报 references_archived 而非 broken_link。
- F6：compile --rename <old> <new>：迁移 manifest + 全库替换 [[old]]→[[new]] + 旧 slug 入 aliases。
- F7：compile --recover：检测 staging 残留/非空 journal，清理未提交卡，回滚 manifest 到上一致态。

【执行】用 superpowers:writing-plans，落 docs/superpowers/plans/2026-07-13-phase-iii-m4-lib-commands.md。
【产出】bite-sized Task + 完整 TDD 代码，无占位；Self-Review。F7 step 0 设计文档作为 plan 内首个 Task 产出。plan 的每个 Task 末尾必须含验证闭环步骤（按手册 §1.9：实现→pytest/lint→/code-review 三级分级→修 🔴🟡 至清零→🔵minor 入 docs/prompts/phase-iii-minor-backlog.md→commit），不得只写到 commit。
【红线】契约先 spec 后 SCHEMA/AGENTS；TDD；改卡走 commit；runtime 零依赖；AGENTS <200 行。F7 误回滚→manifest 损坏→全库 lint 爆雷，回滚点设计须严谨。
【完成】plan + Self-Review（重点核 F7 回滚点一致性证明）→ 停下等我审，审过用「通用实施 plan」提示词实施（F7 Task 1 设计决策须我再确认）。
```

---

### M5 · lint 自动修（先写 plan · F8 · 可能剔除）

**何时用**：M4 实施完成后。M5 是 Phase III 最后一个模块，依赖 M1/M3/M4 所有 lint 规则稳定。

```
现在为 Phase III · M5（lint 自动修：F8 --fix）编写实施 plan。

【依据】
- spec（骨架·前置评估）：docs/superpowers/specs/2026-07-13-phase-iii-backlog.md §F8
- 依赖：M1/M3/M4 所有 lint 规则已稳定——读当前 vault/.scripts/lint.py 确认 rule 清单（M1 后 13 rule + M4 的 raw_lost/references_archived）。

【step 0（plan 第一个 Task，限本步完成、不无限延期）】
- --fix 可修范围评估：逐 rule 评估哪些可机械自动修。多数 finding 是语义/结构性（孤儿/断链/confidence_collapse），不宜机械修；--fix 可能只覆盖少数机械项（格式、frontmatter 顺序）。
- 决策标准：可机械自动修的 rule ≥2 条才实施 --fix，否则剔除（类 C3，标 Path A 不适用）。
- 评估产出作为 plan 首个 Task 结论：若剔除，本模块 plan 即为「评估报告 + 剔除决议」，不排实现 Task。

【执行】用 superpowers:writing-plans，落 docs/superpowers/plans/2026-07-13-phase-iii-m5-lint-fix.md。
【产出】step 0 评估报告（含每 rule 可修性判定 + 实施/剔除决议）；若实施则 bite-sized Task + 完整 TDD 代码，无占位；Self-Review。plan 的每个 Task 末尾必须含验证闭环步骤（按手册 §1.9：实现→pytest/lint→/code-review 三级分级→修 🔴🟡 至清零→🔵minor 入 docs/prompts/phase-iii-minor-backlog.md→commit），不得只写到 commit。
【红线】自动修错→引入新问题，仅对评估通过的 finding 自动修；走 staging→commit。契约先 spec 后 SCHEMA/AGENTS；TDD；runtime 零依赖。
【完成】plan + Self-Review → 停下等我审（step 0 实施/剔除决议须我确认），审过用「通用实施 plan」提示词实施（或按剔除决议收尾）。
```

---

## Part 3 · Phase III 阶段收口

### 3.1 全模块验收（5 模块全过后）

- [ ] M1 / M3 / M2 / M4 / M5 各自验收门（1.8 清单）全过。
- [ ] `cd vault && python -m pytest .scripts/ -v` 全绿（Phase II 基线 + Phase III 全部新增）。
- [ ] `cd vault && python .scripts/lint.py` 全库：0 新缺陷。
- [ ] lint rule 终态计数确认（11 + F2 summary + F1 topic_structure + F3 raw_lost + F3 references_archived + …，按实际）。
- [ ] `wc -l vault/AGENTS.md` < 200；SCHEMA 章节号连续无残留。
- [ ] spec 版本号终态（v1.5 起，按各模块契约变更累计）。
- [ ] [`phase-iii-minor-backlog.md`](phase-iii-minor-backlog.md) 全部 🔵 minor 修复清零（状态全 ✅，本清单归零）。

### 3.2 回溯与 backlog 维护

- [ ] 回 [`../superpowers/specs/2026-07-13-phase-iii-backlog.md`](../superpowers/specs/2026-07-13-phase-iii-backlog.md) §模块编排总览，标注每个 F 项状态（规格就绪 → 已实施）。
- [ ] F8 若剔除，在 backlog 标「Path A 不适用（类 C3）」并记理由。
- [ ] 全部踩坑汇总到 [`../LEARNINGS.md`](../LEARNINGS.md)（Phase III 复盘段）。
- [ ] 确认 Phase III 配套项（4 adapter 充实 → Phase IV）未越界偷做。

### 3.3 下一步（Phase III 后）

Phase III 收口后，下一阶段是 **Phase IV · adapter 专项**（4 个 adapter 充实，spec backlog 已注明转出）——届时单独 brainstorming + writing-plans，不在本手册范围。

---

*手册结束。用法：从 Part 2 「M1」提示词开始；每完成一个模块回 1.4 表格勾选、取下一个模块提示词。*
