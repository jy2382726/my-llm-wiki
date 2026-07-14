# Phase III E2E 测试报告（REPORT.md）

> **执行记录**：逐场景判定 + 命令输出/diff 摘要 + 与预期对照。
> **模板来源**：[测试手册 §6.1](phase-iii-e2e-test-manual.md)。
> **环境**：cwd = 产品 repo 根；vault-test 操作用 `git -C vault-test`（不 `cd`，LEARNINGS L10）；命令用真实 `vault/.scripts/*.py` + 显式 `vault_path` 末位参数。
> **证据基准**：vault-test 独立 git 仓库的 `git diff`（vs seed commit）。

---

## S0 · 回归地基 + seed 干净

- **判定**：⏭ SKIP（本会话未单独执行）
- **备注**：seed 由 `setup_seed.py` 确定性重建；S1 全链（plan → commit → 增量）顺利通过，间接印证工具链与 seed 可用。126 unit 回归（`pytest vault/.scripts/`）+ seed lint 0 缺陷建议在独立会话补跑确认。

---

## S1 · agent 驱动 ingest（messy-webpage → chunking-strategies）

- **判定**：✅ PASS
- **前置**：脏输入 `fixtures/messy-webpage.md`（模拟剪藏网页，含导航/广告/分享/相关推荐/评论/页脚/cookie junk）。
- **命令输出（摘）**：
  - `compile.py --plan vault-test` → `to_compile (1): raw/web/chunking-strategies.md`；`skipped (3)`；`alias_conflicts (0)`；`journal_residue: False`
  - `compile.py --commit s1 vault-test` → `committed (3): chunking-strategies, retrieval-augmented-generation, build-rag-pipeline`；`skipped (0)`；`suspect (0)`
  - 再 `compile.py --plan vault-test` → `to_compile (0)`；`skipped (4)` 含 `raw/web/chunking-strategies.md`（**增量成立**）
- **git diff（6 类产物）**：
  1. **topic** `wiki/topics/domain-ai-rag.md`：zone① 自动纳新 `+- [[chunking-strategies]] — <定位句派生自主卡 summary>`，插在 `choose-rag-over-finetuning` 后（字母序）。
  2. **关联卡** ×2：`retrieval-augmented-generation.md`、`build-rag-pipeline.md` 各在 `## 相关` `+- [[chunking-strategies]]` 一行；**updated 不 bump**（仍 2026-07-13，`_has_substantive_change` 排除 `## 相关` 节）。
  3. **INDEX** `wiki/INDEX.md`：`## concept` 节按字母序 `+- chunking-strategies — 切片策略（Chunking） (stable) — <summary>`。
  4. **log** `wiki/log.md`：`session: s1` / `raw: raw/web/chunking-strategies.md` / `sha256: 5b114939…` / `card_ids: [chunking-strategies, retrieval-augmented-generation, build-rag-pipeline]` / `tokens: 940` / `model: glm-5.2`。
  5. **manifest** `.compile-manifest.json`：新增 `chunking-strategies` 条目（`type: concept` / `origin: raw/web/chunking-strategies.md` / `adapter_version: eb947945…` / `updated: 2026-07-14`）；两张关联卡 `content_hash` 更新但 `updated` 不变、`last_session: s1`；topic `domain-ai-rag` `content_hash` 更新但 `last_session/updated` 不改（机械重组非语义编辑）。
  6. **新卡** `wiki/concepts/chunking-strategies.md`：concept 全文（引言 + 三种主要策略 + 与 Contextual Retrieval 配合 + 取舍 + `## 相关` 三出链）。
- **与 `_evidence.txt` 对照**：6 类结构全对齐。差异均为预期——
  - **sid**：本报告 `s1`（runbook 步骤 4 / 附录 A 口径）vs evidence `20260714-s1`（命名选择，非功能差异）。
  - **各 sha256 值不同**：主卡/关联卡 `content_hash`、raw `sha256` 因 agent 清洗正文字节的正常方差而异（sha 记录真实落盘字节）。
  - **`adapter_version` `eb947945…` 逐字符一致**：印证 `adapters/web.md` 契约文件相同。
- **偏差 / 备注**：
  - 🔴 **runbook 步骤 4 笔误**：原文「staging 落盘到 `wiki/sources/`」与 `_evidence.txt` 的 concept 卡（实际落 `wiki/concepts/`）冲突。根因：步骤 4 沿用 web adapter「web 来源默认产 source 卡」的默认措辞，但 S1 实际把网页内容提炼为 concept 卡（语义决定覆盖默认）。**已与用户确认以 evidence（concept）为准**。建议修正 runbook 步骤 4 预期为「`wiki/concepts/`」。

---

## S2 · INDEX summary 列（F2）+ topic 三区（F1）

- **判定**：✅ PASS（Obsidian 截图 ⏭ SKIP，用户已 Obsidian 查看不用截图）
- **步骤 1 · INDEX（F2）**：`wiki/INDEX.md` 共 11 条，每条格式 `- slug — title (status) — summary`，summary 列齐全；INDEX 用纯文本不用 `[[]]`（保孤儿规则有效，手册 §1.3）。
- **步骤 2 · topic 三区（F1）**：`wiki/topics/domain-ai-rag.md` 三区齐全——
  - ① **静态成员列表**（`## 成员卡（静态列表…全量）`）：9 条 `[[]] — <定位句>`，定位句派生自各成员卡 summary，全量命中 `domain/ai/rag`（11 卡 − topic 自身 − 非 rag 的 fine-tuning = 9）。
  - ② **Dataview TABLE**（`## 成员卡（Dataview 表…）`）：`TABLE title, status, confidence FROM #domain/ai/rag WHERE file.name != "domain-ai-rag" SORT file.name ASC`。
  - ③ **核心导读嵌入**（`## 核心导读（正文嵌入…）`）：`![[retrieval-augmented-generation]]` + `![[lewis-rag-2020]]`（2 张，自选）。
- **步骤 3 · lint**：`lint.py vault-test` → **0 finding**（topic 卡不报 `topic_structure`；seed 整体干净——顺带补上 S0 的 lint 部分）。
- **步骤 4 · Obsidian 截图**：⏭ SKIP（用户指示不用截图；结构证据＝文件内容 + lint 已充分）。
- **偏差 / 备注**：无。

---

## S3 · 缺陷注入：summary 双链 / topic 缺区

- **判定**：✅ PASS
- **子例 a（summary 双链）**：`fine-tuning.md` summary 注入 `[[retrieval-augmented-generation]]`（用**存在** slug，避免误触 broken_link）→ lint 报 **1 条** `[warning] summary | fine-tuning | summary 含双链 [[ ]]（破坏 INDEX 纯文本孤儿规则 §10.2）`。仅此 1 条、exit 0；reset 恢复。
- **子例 b（topic 缺区）**：`domain-ai-rag.md` 删 Dataview 围栏块 → lint 报 **1 条** `[warning] topic_structure | domain-ai-rag | topic 三区结构不完整：缺 Dataview 围栏块`。仅此 1 条、exit 0；reset 恢复。
- **教学**：lint 是结构兜底——summary 禁双链（进 INDEX 会破坏孤儿规则）；topic 三区缺一即报。**缺陷注入证明两条规则真在代码强制守门**（非纸面规则；LEARNINGS L4「文档规则须在代码实现」的正向印证）。
- **偏差 / 备注**：无。两子例各自 reset，vault-test 仍回干净 seed。

---

## S4 · F4 compile 期自动重生 topic（commit 新成员）

- **判定**：✅ PASS
- **步骤**：造新 `domain/ai/rag` 成员卡 `hybrid-retrieval`（manual concept，无 raw，聚焦 F4 不走 raw 清洗）→ staging + journal（`action: created`）→ `compile.py --commit s4 vault-test`。
- **commit**：`committed (1): hybrid-retrieval`；`suspect (0)`。
- **topic diff**：zone① 静态列表 `+- [[hybrid-retrieval]] — <定位句派生自主卡 summary>`，按字母序插 `choose-rag-over-finetuning` 后、`is-rag-the-future` 前；**`updated` 不 bump**（仍 2026-07-13，diff 无 frontmatter 行变化）；zone② Dataview / zone③ 嵌入**不动**。
- **manifest diff**：topic `content_hash` 同步（zone① 变 → a6167e0e→54e76401）；topic `updated` / `last_session` **不改**（机械重组非语义编辑）；新增 `hybrid-retrieval` 条目（`origin: manual`、`last_session: s4`、`updated: 2026-07-14`）。
- **教学**：commit 内部跑 `_regen_topics_two_zones`——成员按 `tag-of` 反查全库（含子 tag），定位句派生成员卡 `summary`；机械重组非语义编辑，故 `updated` 不 bump、`last_session` 不改，仅 `content_hash` 同步。
- **偏差 / 备注**：无。reset 恢复。

---

## S5 · F4 手动 refresh-topics + 幂等

- **判定**：✅ PASS
- **步骤**：手改 `reranking.md` summary（`初检 top-K 后用 reranker 精排…` → `初检后用 reranker 二次精排 top-K…`，模拟 compile 间手改）→ `lint.py --refresh-topics vault-test`。
- **第一次 refresh**：`重生 1 张 topic 卡的前两区（domain-ai-rag）`；topic zone① `reranking` 定位句更新为新 summary；zone② Dataview / zone③ 嵌入**不动**。
- **第二次 refresh（幂等）**：`重生 0 张`；working-tree diff **空**（无新增变化）。
- **教学**：`--refresh-topics` 是 F4 手动入口（compile 间手改 tag/summary 时刷前两区）；与 commit 期入口（S4）复用同一 `_regen_topics_two_zones`（DRY）；全基于磁盘真值裁决 → 幂等，可安全反复跑。
- **偏差 / 备注**：无。reset 恢复。

---

## S6 · F5 updated bump（实质变更）

- **判定**：✅ PASS
- **步骤**：`build-rag-pipeline` staging 加新 `## 常见陷阱` 节（实质改，`updated` 保持 2026-07-13）+ journal `updated` → `compile.py --commit s6 vault-test`。
- **commit**：`committed (1): build-rag-pipeline`；`suspect (0)`。
- **卡 diff**：`+ ## 常见陷阱` 节；`updated: 2026-07-13 → 2026-07-14`（**today，bump**）。diff 干净（仅 updated 行 + 新节）。
- **manifest diff**：`content_hash` 变（新节）；`last_session: s6`；`updated: 2026-07-13 → 2026-07-14`（**bump**）。
- **教学**：`_has_substantive_change` 按 `##` 节分段比（排除 `## 相关`）+ frontmatter 逐字段比（排除 `hash/updated`）；新 `##` 节 = 实质 → bump `updated`（卡 frontmatter + manifest 同步 bump）。
- **偏差 / 备注**：无。reset 恢复。

---

## S7 · F5 不 bump（`## 相关` / 空白）

- **判定**：✅ PASS
- **子例 a（`## 相关` 追加）**：`fine-tuning` staging `## 相关` 追加 `- [[reranking]]`（正文/frontmatter 不变）→ commit → diff `+- [[reranking]]`；**`updated` 不变**（2026-07-13）。
- **子例 b（纯空白）**：`reranking` staging 尾部多一空行（`_normalize_text` 归一后相等）→ commit → diff `+`空行；**`updated` 不变**。
- **manifest**：两卡 `content_hash` 都变（字节确实变）+ `last_session: s7`，但 **`updated` 都不 bump**（仍 2026-07-13）。
- **教学**：`_has_substantive_change` 排除 `## 相关` 节 + `_normalize_text` 归一空白 → 两类非实质变更都不 bump `updated`；但 `content_hash` 照样更新——**区分「字节变化」（content_hash）与「语义实质变化」（updated）**，避免关联卡维护刷掉 `updated`。
- **偏差 / 备注**：无。reset 恢复。

---

## S8 · F5 suspect（hash 不匹配）

- **判定**：✅ PASS
- **步骤**：写 staging `suspect-test.md`（新 concept）+ journal `new_content_hash = "0"*64`（**故意错**，≠ staging 真实 hash）→ `compile.py --commit s8 vault-test`。
- **commit**：`committed (0)`；`suspect (1): suspect-test`。
- **验证**：`wiki/concepts/suspect-test.md` **不存在**（未落盘）；`git status` 无 wiki/manifest 的 `M`（仅 `.staging`/`.session` 残留未跟踪）。
- **教学**：`--commit` 重算 staging `read_bytes` hash，须 == journal `new_content_hash`（附录 C2 v1.3）；不一致 → `suspect`，**跳过提交、不落盘、不进 manifest/INDEX/log**，不损坏库。防 journal 记错 / 卡被中途篡改。
- **偏差 / 备注**：无。reset 恢复。

---

## S9 · F5 log 轮转（>1000 行）

- **判定**：✅ PASS
- **步骤**：预填 `log.md` 到 **1001 行**（`# log` + 1000 `historical entry`）→ commit `log-rot-test` 卡（manual，非 `domain/ai/rag` 避免干扰 topic）。
- **commit**：`committed (1): log-rot-test`。
- **轮转验证**：`log-2026-07.md` 存在、**1001 行**（旧内容完整归档）；`log.md` 重置为 `# log` + session s9（**12 行**）。
- **教学**：log append-only，>1000 行轮转（SCHEMA §12）——`_append_session_log` 先 `_rotate_log_if_needed`：旧内容并入 `log-YYYY-MM.md`（当月，已存在则 append），`log.md` 重置 header + 新 session。Agent 查询走 INDEX 不读 log，token 可控。
- **偏差 / 备注**：无。reset 恢复。

---

## S10 · F9 序列化器 round-trip + canonical

- **判定**：✅ PASS
- **步骤**：纯函数测 `_serialize_frontmatter` + `_parse_card_text`（fm 含 `: ` 与 `[[x]]` 触发引号场景）。
- **输出（canonical）**：`title: "Lewis et al. 2020: RAG"`（含 `: `→引号）、`aliases: ["[[x]]"]`（`[` 前缀→引号）、`hash: ""`（空串→引号）、`tags: [domain/ai/rag]`（无引号）；字段序 `id/type/title/aliases/tags/hash`。
- **round-trip ok: True**（`serialize→parse == fm`，serialize↔parse 对称）。
- **教学**：`_serialize_frontmatter` 与 `parse_card` 对称（round-trip == fm，SCHEMA §5.1）；canonical 字段序/引号规则。`rename`（S15）内部用它重写改名卡。亦印证 LEARNINGS L15 记录的 serialize↔parse 转义对称 bug 已修。
- **偏差 / 备注**：无。纯函数测，不改 vault-test。

---

## S11 · F3 归档（删 raw → raw_lost → archive）

- **判定**：✅ PASS
- **步骤**：`rm raw/paper/lewis2020.md`（lewis-rag-2020 单源卡 raw 失联）→ `lint` → `--archive`（dry-run）→ `--archive --apply`。
- **lint**：`raw_lost | lewis-rag-2020`（全源失联，可归档候选）。
- **dry-run**：列候选 `lewis-rag-2020`，**不移文件**（git 仅 raw 删）。
- **apply**：移 `wiki/sources/lewis-rag-2020.md → archive/sources/`（**0 行变化，软删除**）；manifest `+archived: true` / `+archived_at: 2026-07-14`（条目保留）；INDEX `-1 行`（排除归档卡）。
- **教学**：lint 检测（raw_lost）/ compile 执行（archive）分工；归档=软删除（移目录 + 标 archived，不删文件/manifest 条目），可恢复（S12）。
- **偏差 / 备注**：apply 后暂不 reset（S12 前置=归档态，连续验证 restore）。

---

## S12 · F3 恢复（archive 的逆）

- **判定**：✅ PASS
- **步骤**：S11 归档态上 `compile.py --restore lewis-rag-2020 vault-test`。
- **验证**：`恢复 lewis-rag-2020 → wiki/sources/`；卡回 `wiki/sources/`（vs HEAD 无差异，回到 seed 原位）；INDEX 恢复（grep=1）；`archived` 清除。
- **git diff（vs seed）**：仅 manifest（`archived: False` / `archived_at: None` 字段保留）+ raw（仍缺，D）。
- **教学**：restore 是 archive 的逆；raw 仍缺 → `raw_hashes` 保留（lint 重报 `raw_lost` 提醒，不静默降级 manual）。
- **偏差 / 备注**：restore 把 `archived` 设 `False`、`archived_at` 设 `None`（保留字段）而非删除字段——vs seed（无此字段）manifest 多 2 字段。功能正确（`archived=False`=活跃），属实现细节。reset 恢复。

---

## S13 · F3 多源部分失联（只警告不归档）

- **判定**：✅ PASS
- **步骤**：`rm raw/web/finetune-note.md`（多源卡 `anthropic-contextual-retrieval` 部分失联，`contextual.md` 仍在）→ `lint` → `--archive --apply`。
- **lint**：`raw_lost | anthropic-contextual-retrieval`（"raw **部分失联** → 仅警告，不归档"，对比 S11 全源失联"可归档候选"）。
- **archive --apply**：`无可归档卡`（部分失联不归档）。
- **git status**：仅 raw 删，无卡移动。
- **教学**：多源卡只有**所有源**失联才归档；部分失联只警告——避免误删仍有一源支撑的卡。
- **偏差 / 备注**：无。reset 恢复。

---

## S14 · F3 引用归档卡（references_archived）

- **判定**：✅ PASS
- **步骤**：走到 S11 apply 态（lewis-rag-2020 归档）→ `lint`。
- **lint**：**3 条 `references_archived`**——`retrieval-augmented-generation` / `lewis-rag-2020-paper` / `domain-ai-rag`（均双链归档的 `[[lewis-rag-2020]]`，"已移至 archive/"）。**非 `broken_link`**。
- **教学**：归档卡移出 `wiki/` → slug 不在活跃 slugs；`broken_link` 先查 manifest，target `archived=true` → 改报 `references_archived`（区分「引用归档卡」vs「真断链」）。
- **偏差 / 备注**：手册 S14 只点名 `lewis-rag-2020-paper`，实际 seed 有 3 张卡双链 `lewis-rag-2020`（含 topic 静态列表），全报——符合"所有引用归档卡的活跃卡都报"的预期。reset 恢复。

---

## S15 · F6 改名（manifest 迁移 + 三种双链 + aliases）

- **判定**：✅ PASS
- **setup**：`retrieval-augmented-generation` `## 相关` 注入三种双链 `[[build-rag-pipeline]]` / `[[build-rag-pipeline|搭管线]]` / `[[build-rag-pipeline#步骤]]`。
- **rename**：`build-rag-pipeline → construct-rag-pipeline`，exit 0。
- **验证**：
  - 旧卡删；新卡 `construct-rag-pipeline.md`，`aliases: [howto:rag-pipeline, build-rag-pipeline]`（**旧 slug 入 aliases 兜底**）。
  - referrer 三种双链全替换为 `construct-rag-pipeline`（保留 `|搭管线` / `#步骤`），**无 `build-` 残留**。
  - 全库替换：`retrieval-augmented-generation` + `anthropic-contextual-retrieval` + `domain-ai-rag` topic 静态列表。
  - manifest 迁移 old→new；INDEX 更新。
- **教学**：改名迁移 manifest + 全库替换双链（含 `[[old|display]]`/`[[old#heading]]`，M4 review Y1 补的）+ 旧 slug 入 `aliases` 兜底（旧双链仍可解析）；rename 内部用 **F9 序列化器**重写新卡（canonical）。
- **偏差 / 备注**：无。reset 恢复。

---

## S16 · F6 改名碰撞

- **判定**：✅ PASS
- **步骤**：`--rename retrieval-augmented-generation lewis-rag-2020 vault-test`（new `lewis-rag-2020` 已存在）。
- **验证**：`lewis-rag-2020 已存在（slug 碰撞），不覆盖`；**exit 1**；旧卡 `retrieval-augmented-generation` 未删；git status 空（无变化）。
- **教学**：防 slug 碰撞覆盖（SCHEMA §4.1 全局唯一）。
- **偏差 / 备注**：无。碰撞不改 vault-test（git 干净，无需 reset）。

---

## S17 · F7 recover 窗口 A（MAINTAIN）

- **判定**：✅ PASS
- **注入**：`build-rag-pipeline` wiki=baseline（actual `77406f6f…`）+ staging 残留（new `78f7e836…`）+ journal `crash.jsonl`（`updated`，`baseline`=actual，`new`=staging hash）。
- **recover**：`recovered 0，suspect 0，staging cleaned 1`（**MAINTAIN**：`actual==baseline` → 保 baseline，删 staging，清 journal）。
- **git diff（tracked）**：**空**（manifest/wiki/INDEX 全不变）。
- **教学**：recover 按磁盘真值 + journal 意图四态收敛。窗口 A = 卡未被触及（磁盘=baseline），回退 staging、保 baseline。
- **偏差 / 备注**：无。reset 恢复。

---

## S18 · F7 recover 窗口 B（FORWARD）

- **判定**：✅ PASS
- **注入**：`build-rag-pipeline` wiki 改新版（actual `a0ca6cd3…`）+ manifest 仍 baseline（`77406f6f…`）+ journal（`new`=actual）。
- **recover**：`recovered 1，suspect 0，staging cleaned 0`（**FORWARD**：`actual==new` → manifest `content_hash` 收敛到 new）。
- **manifest content_hash**：`77406f6f → a0ca6cd3`（FORWARD 收敛）。
- **教学**：窗口 B = 卡已落盘新版（磁盘=new），旧版被覆盖永久丢 → recover「收敛到磁盘一致态」而非「回滚」（spec C2 v1.6，F7 设计死穴）。
- **偏差 / 备注**：无。reset 恢复。

---

## S19 · F7 recover ROLLBACK（created 未落盘）

- **判定**：✅ PASS
- **注入**：`staging/newcard.md` + journal（`created`）+ wiki 无 newcard + manifest 无 newcard。
- **recover**：`recovered 0，suspect 0，staging cleaned 0`（**ROLLBACK**：`created` 卡不在磁盘 → 删 staging，不建 manifest）。
- **验证**：`staging/newcard.md` 已删；wiki 无 newcard；git diff（tracked）空。
- **教学**：`created` 卡未落盘 = 无旧版可丢 → 回退（删 staging）。幂等：staging 已删也不误报 SUSPECT（按 journal `action` 判，非 staging 存在性）。
- **偏差 / 备注**：recover 输出 `staging cleaned 0`，但 staging 实际删了（ROLLBACK 在第 3 步删，第 4 步计数为 0）——实现细节，功能正确。reset 恢复。

---

## S20 · F7 recover 救数据（RECOVER）

- **判定**：✅ PASS
- **注入**：删 wiki `build-rag-pipeline` + staging 新版（`recover-test` 标记）+ journal（`updated`，baseline `77406f6f`，new `bd5d2f27`）。
- **recover**：`recovered 1，suspect 0，staging cleaned 0`（**RECOVER**：卡不在磁盘 + staging 在 → `os.replace` 落盘救数据 + manifest=new）。
- **验证**：`wiki/build-rag-pipeline.md` 恢复（`recover-test` 1 次）；manifest `content_hash = bd5d2f27`（new）。
- **教学**：`updated` 卡旧版被外部删 + staging 新版在 → 救数据（落盘 staging），与 `commit_session` 同构。防"新版只在 staging、丢了就没了"。
- **偏差 / 备注**：无。reset 恢复。

---

## S21 · F7 recover 幂等

- **判定**：✅ PASS
- **步骤**：干净 seed 连续两次 `--recover`。
- **验证**：两次均 `无崩溃残留（journal 空 + staging 空），无事可做`；git diff **空**（幂等无副作用）。
- **教学**：recover 全基于磁盘真值裁决 → 幂等，可安全反复跑。这是它能作为"崩溃后安全兜底"的保证。
- **偏差 / 备注**：无。vault-test 干净（无需 reset）。

---

## 覆盖矩阵核对

| 功能点 | 场景 | 验证什么 | 判定 |
|---|---|---|---|
| ingest 生命周期 | S1 | raw 诞生→plan→compile→commit 全链；增量 skip；INDEX/log/manifest 同步 | ✅ |
| F4 compile 期 topic 重生 | S1（顺带）| commit 新 domain/ai/rag 成员→topic zone① 自动纳新；不 bump updated | ✅ |
| F5 `## 相关` 不 bump | S1（顺带）| 关联卡仅追加 `## 相关` 链接行→updated 不变 | ✅ |
| F5 commit 重算校验 | S1（顺带）| staging `read_bytes` hash == journal `new_content_hash`，0 suspect | ✅ |
| **F2 INDEX summary 列** | S2 | INDEX 每条含 `— summary` 列，纯文本不用 `[[]]` | ✅ |
| **F1 topic 三区** | S2 | 静态列表 + Dataview TABLE + 嵌入导读齐全；lint 0 finding（topic_structure 不报）| ✅ |
| **F2/F1 缺陷检测** | S3 | summary 含双链→报 summary；topic 缺 Dataview→报 topic_structure（各 1 条）| ✅ |
| **F4 compile 期 topic 重生** | S4 | commit 新 `domain/ai/rag` 成员→topic zone① 自动纳新（派生 summary）；`updated` 不 bump；zone②③ 不动 | ✅ |
| **F4 手动 refresh-topics** | S5 | 手改成员 summary→`--refresh-topics` 刷 zone① 定位句；zone③ 不动；二次幂等（0 重生、无 diff）| ✅ |
| **F5 updated bump（实质）** | S6 | 正文加新 `##` 节→`_has_substantive_change` 触发 `updated=today`（卡 + manifest）| ✅ |
| **F5 不 bump（非实质）** | S7 | `## 相关` 追加 / 纯空白→`updated` 不变（`content_hash` 照更新，区分字节 vs 语义）| ✅ |
| **F5 suspect 提交校验** | S8 | journal `hash`≠staging 字节 `hash`→suspect 不落盘（`committed 0`，wiki/manifest 无变化）| ✅ |
| **F5 log 轮转** | S9 | log.md >1000 行→旧内容进 `log-2026-07.md`（1001 行）、log.md 重置 `# log`+session（12 行）| ✅ |
| **F9 frontmatter 序列化器** | S10 | serialize→parse round-trip==fm；canonical 引号（`: `/`[[x]]`/空串→引号）+ 字段序 | ✅ |
| **F3 归档** | S11 | 删 raw→raw_lost→archive dry-run→apply 移卡 `archive/` + manifest `archived` + INDEX 排除 | ✅ |
| **F3 恢复** | S12 | `--restore` 移卡回 `wiki/` + INDEX 恢复 + `archived` 清（False）；raw 仍缺→`raw_hashes` 保留 | ✅ |
| **F3 部分失联** | S13 | 多源卡掉一源→raw_lost 部分失联（警告）+ archive 无候选（不归档）| ✅ |
| **F3 引用归档** | S14 | 活跃卡引用归档卡→`references_archived`（非 `broken_link`）；3 卡报（rag/lewis-paper/topic）| ✅ |
| **F6 改名** | S15 | manifest 迁移 + 三种双链替换（保留 display/heading）+ 旧 slug 入 aliases + INDEX；rename 用 F9 序列化器 | ✅ |
| **F6 碰撞** | S16 | rename→已存在 slug→rc=1 不覆盖、旧卡未删、git 无变化 | ✅ |
| **F7 recover MAINTAIN** | S17 | wiki=baseline+staging 残留+journal→recover 保 baseline（`recovered 0`）、删 staging、git tracked 无变化 | ✅ |
| **F7 recover FORWARD** | S18 | wiki=new+manifest 仍 baseline+journal→recover manifest `content_hash` 收敛到 new（`recovered 1`）| ✅ |
| **F7 recover ROLLBACK** | S19 | created 卡+staging 残留+wiki 无→recover 删 staging、不建 manifest、git tracked 无变化 | ✅ |
| **F7 recover RECOVER** | S20 | wiki 卡删+staging 新版→recover `os.replace` 救数据、manifest=new、`recovered 1` | ✅ |
| **F7 recover 幂等** | S21 | 无残留→recover "无事可做"、二次同、git diff 空 | ✅ |

> ## ✅ 全部 21 场景完成（S1–S21 全 ✅，S0 ⏭ SKIP）
>
> **功能点覆盖**：F1（topic 三区）✅ · F2（summary 列）✅ · F4（compile 期 + 手动 refresh 两入口）✅ · F5（bump / 不 bump / suspect / log 轮转）✅ · F9（序列化器）✅ · F3（归档 / 恢复 / 部分失联 / 引用归档）✅ · F6（改名 / 碰撞）✅ · F7（MAINTAIN / FORWARD / ROLLBACK / RECOVER / 幂等）✅。
>
> Phase III（M1–M4）E2E 全功能点命中，无遗漏。M5（lint --fix）step 0 已剔除，不测。

---

*每场景执行后追加一节；末尾覆盖矩阵逐功能点 ✅。*
