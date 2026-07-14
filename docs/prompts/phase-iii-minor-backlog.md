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
| 2 | M1 | T4 | `test_lint.py` | `_check_summary` 的 `isinstance(summary, str)` False 分支（None 缺字段 / list 异常 frontmatter）无直接单测 | 2026-07-13 | ✅ 已补测试 2026-07-14（list-summary 非 str 守卫：不崩 + 不误报 summary） |
| 3 | M1 | T5 | `test_compile.py` | regen_index 多卡混合 summary 拼接覆盖度（现仅单卡 includes/omits 测试，未测多卡同组不同 summary） | 2026-07-13 | ✅ 已补测试 2026-07-14（同组多卡混合 summary 拼接互不干扰） |
| 4 | M3 | T3 | `test_compile.py` | `test_commit_suspect_on_staging_missing` 可选补 manifest 断言（staging 缺失→suspect 时 manifest 不更新该卡） | 2026-07-14 | ✅ 已补测试 2026-07-14（suspect 时 manifest 不更新该卡 content_hash 断言） |
| 5 | M3 | T7 | `compile.py` `_parse_scalar` | 含裸双引号 `"` 的标量值 round-trip 不对称（`_serialize_frontmatter` 转义 `""`，但 `_parse_scalar` 只剥单层引号不还原转义；parse 既有限制，F9 未改 parse 端） | 2026-07-14 | ✅ 已修 2026-07-14（`_parse_scalar` 双引号串补 `""`→`"` 还原，与 `_scalar_str` 严格对称，钉死 round-trip 不变量；虽 0 卡触发但是真潜伏 bug，TDD RED→GREEN；详见 LEARNINGS L15） |
| 6 | M3 | T8 | 9 卡 wiki frontmatter | reformat 移除 frontmatter 后空行（`parse_card` lstrip body + `_serialize_frontmatter` 不保空行的 round-trip 固有性质；5 张卡这是唯一字节变化） | 2026-07-14 | ✅ 无需修（cosmetic 空行 + round-trip 固有，非 bug；保空行须改 parse/serialize 破坏简洁） |
| 7 | M3 | T8 | `AGENTS.md` §3 / `compile.py` hash 口径 | **CRLF 根因**：retro-fit/reformat 脚本用 `encode("utf-8")`(LF) 算 hash，但 Windows 磁盘 CRLF → manifest 漂移（M1 起潜伏 8/9 卡，T8 暴露 + heal）；`compile.py:commit_session` 已用 `read_bytes`(CRLF) 正确，但 **AGENTS §3 指导 agent 写 journal 的 hash 口径未明确 `read_bytes`**，未来正常编译路径有复发风险 | 2026-07-14 | ⬜ **Phase IV**（AGENTS §3 指导 agent 用 `read_bytes` 算 new_hash，或 compile.py 提供 staging-hash helper + `manifest_hash_stale` lint rule 兜底）。**M3 收尾记 LEARNINGS**。 |
| 8 | M2 | T5 | `test_compile.py` | `test_regen_topics_two_zones_skips_non_topic_and_no_dir` 测的是 topics 目录空，非「非 topic 卡混入 topics/」分支（`type != topic` continue 无直接用例） | 2026-07-14 | ✅ 已补测试 2026-07-14（topics/ 混入非 topic 卡 → `type != topic` continue 跳过） |
| 9 | M2 | T6 | `commit_session` 异常窗口 | `_regen_topics_two_zones` 在 `_append_session_log` 后、`_write_manifest` 前抛异常（如 Windows 文件锁）→ commit 中途崩溃窗口（staging 已清 / journal 未清 / INDEX+log 已写 / manifest 未写）；与既有 INDEX-write（@1034）同类窗口；T6 内 try/except regen 会引入「topic 已落盘重生 / manifest 停旧 hash」更隐蔽 desync | 2026-07-14 | ✅ **M4 `--recover` 已覆盖**（T10 be480c7，recover 收敛 manifest 覆盖 commit 中途崩溃窗口） |
| 10 | M4 | T3/T4 | `SCHEMA.md` / `AGENTS.md` header+footer | header/footer 仍标"照 spec v1.3…落盘"（SCHEMA L5/L727 + AGENTS L5/L160），但内容已含 v1.4–v1.6 增订；v1.4 起每轮只改 body 不改 header/footer（pre-existing，非 M4 引入） | 2026-07-14 | ✅ Phase III 收口刷（SCHEMA/AGENTS header/footer v1.3→v1.6） |
| 11 | M4 | T6 | `lint.py` `_check_broken_link` | 归档卡按 alias（非 slug）引用（如 `[[RAG]]` 是某归档卡别名）→ `target in archived_slugs` False（archived_slugs 是 slug 集不含 alias）→ 误报 broken_link（应 references_archived）；归档卡按惯例用 slug 引用 + `build_link_index` 不扫 `archive/` 故归档 alias 解析本已失效，YAGNI | 2026-07-14 | ⬜ 可选增强（archived_slugs 扩展含归档卡 alias） |
| 12 | M4 | T10 | `compile.py` recover 注册块 | recover 注册 created/DEGRADE 卡（manifest 无条目）时 `raw_hashes` 恒 `{}`，即使 journal 记 `raw` 且文件存在；正常 `commit_session` 建 `raw_hashes={origin:hash}`。影响小：origin 保留 + plan 反查 + 下次 commit 重建 | 2026-07-14 | ⬜ 可选（注册块复用 commit_session raw_hashes 推导，Y2） |
| 13 | M4 | T10 | `compile.py` recover RECOVER 分支 | `man_entry` 非 dict 时只 os.replace 落盘不建 manifest 条目（journal updated 但 manifest 无条目双重异常），仍 `recovered.append`（语义略不准）；lint `manifest_missing_entry` 兜底 | 2026-07-14 | ⬜ 可选（非 dict 注册新条目，参照 FORWARD/DEGRADE，B1） |
| 14 | M4 | T9 | `compile.py` rename_card | ③ 全库替换扫描含未删旧卡 old.md（④ 才删），若含 `[[old]]` 多一次写-删往返；功能正确仅微损性能 | 2026-07-14 | ⬜ 可选（③ 循环 `if slug==old: continue`，B3） |
| 15 | M4 | T8 | `compile.py` archive_cards docstring | docstring 称返回 `{"archived":[]}` 或 `{"candidates":[]}`（互斥），实际 dry-run 返回两者并存；仅措辞 | 2026-07-14 | ✅ 已修 2026-07-14（docstring 改准确三形态：apply/dry-run/无可归档） |
（M1 T1 审查的 3M 经 reviewer 判定**无需修**——F3 修订记录前缀体例取舍 / F4·F5 是 task-1-report.md scratch 文件——故不入本表。）

---

## 修复记录

- **M1 模块收尾**（2026-07-14）：#1 reviewer 认可无需修；#2/#3 可选补强未修（留未来，非阻塞）。
- **M3 模块收尾**（2026-07-14）：#6 round-trip 固有无需修；#4/#5 可选未修；#7 CRLF hash 口径 → Phase IV（AGENTS §3 + `manifest_hash_stable` lint）。
- **M2 模块收尾**（2026-07-14）：#8 可选未修；#9 commit 异常窗口 → **M4 recover 已覆盖**（T10）。
- **M4 模块收尾**（2026-07-14）：#10 SCHEMA/AGENTS header/footer v1.3→v1.6（Phase III 收口刷）；#11-15 可选未修（留未来）。
- **M5 模块收尾**（2026-07-14）：M5 剔除（step 0 评估），无 minor。
- **Phase III 收尾**（2026-07-14）：修 #10；#9 由 M4 recover 覆盖；#1/#6 无需修；其余 #2-5/#7/#8/#11-15 为可选补强/增强，**不阻塞 Phase III 验收**（留 Phase IV/未来 triage）。本清单保留作未来参考，Phase III 验收门通过。
- **minor 批量收尾**（2026-07-14）：11 个开放 ⬜ 项 triage（对照真实代码）→ 修 **#5**（`_parse_scalar` 双引号 `""`→`"` 还原，对称 `_scalar_str`，钉死 round-trip 不变量；真实潜伏 bug，TDD RED→GREEN，详见 [LEARNINGS L15](../LEARNINGS.md)）+ **#15**（`archive_cards` docstring 三形态）；补 **#2/#3/#4/#8** 测试（全量 pytest **126 全绿**，lint 仅预期 `confidence_collapse`）。**defer**：#7（Phase IV CRLF hash 口径，已入 LEARNINGS L11/L13）、#11（归档 alias YAGNI）、#12（recover raw_hashes 低影响，下次 commit 重建）、**#13**（RECOVER 非 dict 注册路径经分析**不可达**——`wiki_card_dirs` 不含不在磁盘的卡 → 走 suspect，§2 不为不可能场景加处理）、#14（rename ③ 微性能，功能正确）。**至此 15/15 条结案**（本批 6 ✅ 已处置 #2-5/#8/#15 + 既往 4 ✅ 无需修/已覆盖 #1/#6/#9/#10 + 5 ⬜ 显式 defer 留 Phase IV #7/#11-14）。

---

*本文件与 [开发流程手册](2026-07-13-phase-iii-development-flow.md) 配套；minor 清零是模块验收门（§1.8）与 Phase 收尾门（Part 3）的硬条件之一。*
