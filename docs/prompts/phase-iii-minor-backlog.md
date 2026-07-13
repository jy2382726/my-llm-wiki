# Phase III minor 积压清单

> **用途**：记录 SDD 流程中每个 Task 代码审查（`/code-review`）产出的 🔵 **minor** 级 finding。**不在当前 Task 修**，统一在模块收尾（[手册 §1.8](2026-07-13-phase-iii-development-flow.md)）/ Phase III 收尾（[手册 Part 3](2026-07-13-phase-iii-development-flow.md)）前批量修复。
> **规则来源**：[Phase III 开发流程手册 §1.9 Task 验证闭环质量门](2026-07-13-phase-iii-development-flow.md)。
> **维护**：每发现一条 🔵 minor 即追加一行（开发推进中由执行者/SDD 流程填写）；修复后把状态改为 ✅ 并记修复日期。

## 三级分类（与 §1.9 一致）

- 🔴 **critical blockers**：本 Task 内**必须修到清零**（逻辑错 / 接口不符 / 测试假绿 / 契约违反 / 数据损坏风险）。
- 🟡 **important improvements**：本 Task 内**必须修到清零**（边界遗漏 / 类型不一致 / 测试覆盖不足 / 偏离既定模式 / 错误处理缺失）。
- 🔵 **minor**（本文件记录对象）：次要（命名 / 注释 / 微优化 / 风格）——**不入当前 Task**，统一收尾修。

> 🔴🟡 永远不进本文件——它们必须在所属 Task 内清零，不得积压。

## 积压条目

| # | 模块 | Task | 位置 (file:line) | 描述 | 发现日 | 状态 |
|---|------|------|------------------|------|--------|------|
| 1 | M1 | T4 | `lint.py` docstring 检查清单 | `summary` 条目位置在 `missing_frontmatter` 之后（非 brief 字面「清单末尾」），report 自审表描述「清单末尾追加」与实际不符 | 2026-07-13 | ✅ 无需修（reviewer 认可现状更内聚；report 描述偏差属 scratch 文件） |
| 2 | M1 | T4 | `test_lint.py` | `_check_summary` 的 `isinstance(summary, str)` False 分支（None 缺字段 / list 异常 frontmatter）无直接单测 | 2026-07-13 | ⬜ 可选补强（brief 未要求；守卫已防 TypeError，M1 收尾 triage） |
| 3 | M1 | T5 | `test_compile.py` | regen_index 多卡混合 summary 拼接覆盖度（现仅单卡 includes/omits 测试，未测多卡同组不同 summary） | 2026-07-13 | ⬜ 可选补强（M1 收尾 triage） |
（M1 T1 审查的 3M 经 reviewer 判定**无需修**——F3 修订记录前缀体例取舍 / F4·F5 是 task-1-report.md scratch 文件——故不入本表。）

---

## 修复记录

- **M1 模块收尾**（日期）：修复 #_–#_。
- **M3 模块收尾**（日期）：…
- **M2 模块收尾**（日期）：…
- **M4 模块收尾**（日期）：…
- **M5 模块收尾**（日期）：…
- **Phase III 收尾**（日期）：清空全部残留 minor，本清单归零。

---

*本文件与 [开发流程手册](2026-07-13-phase-iii-development-flow.md) 配套；minor 清零是模块验收门（§1.8）与 Phase 收尾门（Part 3）的硬条件之一。*
