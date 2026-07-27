# raw↔wiki 引用关系实施 plan（BL-32）

> 基础 commit `c04d7f2` · 2026-07-27
> spec：[`2026-07-27-raw-wiki-reference-design.md`](../specs/2026-07-27-raw-wiki-reference-design.md)（§7 已拍板）
> 范围：一次性全做（用户原话「不要总给日后留尾巴」）—— compile 注入 + 协议更新 + 两库回填 + graph.json 分发 + 验证 commit

## 前置约束

- cwd 固定 `E:\AIProject\my-llm-wiki`；动 vault 用 `git -C vault` / `git -C vault-test`（LEARNINGS L10，禁 `cd vault`）
- `.venv/Scripts/python.exe`（禁系统 python）；Windows python 路径用 `E:/` 风格
- 动主 vault（生产）已获用户授权（spec §7.6），但仍 lint 0 stale 验证 + 谨慎（只改 source 卡 + manifest + graph.json + .gitignore，不动 wiki 语义卡）

---

## Task 1 · compile 机械注入 `## 原文` 段（TDD）

**目标**：source 卡 commit 时，compile 据 frontmatter `sources` 在正文末尾机械注入 `## 原文` 段（markdown link 可点追溯）。

**测试**（`tests/test_compile.py` 新增）：
- `test_source_card_gets_raw_links_section`：source 卡 commit 后正文末尾含 `## 原文` + 每条 source 一个 `[文本](path)` markdown link
- `test_source_links_idempotent`：已有 `## 原文` 段（手写或二次 commit）不重复注入
- `test_non_source_card_no_injection`：concept / entity 卡不注入
- `test_source_links_multi_sources`：多源卡（anthropic 2 sources）列多条 link
- `test_source_links_byte_preserving`：注入用 read_bytes/write_bytes，不翻转行尾（对齐 BL-26 口径）

**改动**（`.claude/skills/llm-wiki/engine/compile.py`）：
- 加 `_inject_source_links(card_path, sources, title)` helper：
  - 读 md（read_bytes → decode utf-8，保行尾）
  - 若已有 `## 原文` 段 → 跳过（幂等）
  - 否则正文末尾追加 `## 原文\n\n` + 每条 source `- 📄 [文本](<path>)`
  - link 文本：单源用卡 `title`；多源用各 raw 的 stem（title 单一无法区分多源）
  - write_bytes 写回（byte-preserving）
- `commit_session` 写 source 卡落盘后调 helper（type==source 且 sources 非空）

**验证**：`pytest tests/test_compile.py` 新测试绿 + 全量 195→**200 passed** 无回归

---

## Task 2 · AGENTS + SCHEMA 协议更新

**改动**：
- `AGENTS.md` §1②：补「主卡 type 判断」子规则——引用 spec §3.2 决策树（独立完整文献→source 卡；碎片/辅助→融入相关 source 的 sources 或提炼 concept/query）
- `AGENTS.md` source 卡契约：补「`## 原文` 段由 compile 机械注入（据 frontmatter sources），agent 不手写」
- `SCHEMA.md` L179：`sources` 描述 `raw/<type>/<id>.md` → `raw/<type>/<id>/index.md`（同步 BL-24 扩展 B2 目录式；扁平 md 仍是 `raw/<type>/<id>.md`，两种形式都合法——描述补注）
- `SCHEMA.md` §6 source 卡模板：补 `## 原文` 段（compile 机械注入，非 agent 写）

**验证**：协议文档自洽（grep `## 原文` / `sources` 一致）；无代码改动

---

## Task 3 · 回填 vault-test + vault source 卡

**改动**：
- 写回填脚本 `.superpowers/sdd/inject_source_links.py`（gitignored scratch，仿 `rehash_main_vault.py`）：
  - 遍历 `wiki/sources/*.md`，解析 frontmatter sources，调 compile `_inject_source_links` helper
  - 重算 content_hash + 更新 `.compile-manifest.json`
- 跑 vault-test → `lint.py` 验证 0 stale
- 跑 vault（生产，谨慎）→ `lint.py` 验证 0 stale

**验证**：
- vault-test：6 source 卡均有 `## 原文` 段 + lint 0 finding（manifest_hash_stale / protocol_stale 全清）
- vault：N source 卡均有 `## 原文` 段 + lint 0 stale

---

## Task 4 · graph.json 配置 + .gitignore 分发

**改动**：
- `vault/.obsidian/graph.json` + `vault-test/.obsidian/graph.json`：`search` → `"-path:raw/"`
- 两库 `.gitignore`：加 `!.obsidian/graph.json`（解除 ignore 例外，graph.json 随库分发；约定只跟 filter 字段，视图态各自本地）
- 两库 `git add .obsidian/graph.json`（首次跟踪）

**验证**：两库 `git status` 显示 `.obsidian/graph.json` 待 commit；Obsidian 打开 graph view 无 raw 漂浮 + 点 source 卡 `## 原文` link 可跳 raw（人工点验）

---

## Task 5 · 全量验证 + commit

**验证**：
- 产品 repo：`pytest` 全绿（200+ passed）
- vault-test：`lint.py` 0 stale
- vault：`lint.py` 0 stale

**commit**（3 个独立 repo）：
- **产品 master**：`compile.py` + `AGENTS.md` + `SCHEMA.md` + `tests/test_compile.py` + spec + plan + backlog（BL-32 🚧→✅）
  - msg：`feat(BL-32): raw↔wiki 引用关系——source 卡 ## 原文 可点追溯 + 建卡决策树 + 图谱 filter`
- **vault-test**：回填的 source 卡 + manifest + `.obsidian/graph.json` + `.gitignore`
  - msg：`feat(BL-32): source 卡回填 ## 原文 段 + graph.json 隐 raw + 分发`
- **vault**（生产）：回填的 source 卡 + manifest + `.obsidian/graph.json` + `.gitignore`
  - msg：同 vault-test

---

## 验收总表

| 验收项 | 标准 |
|---|---|
| G1 可点追溯 | 两库所有 source 卡 `## 原文` link 在 Obsidian 可点跳 raw（含图表） |
| G2 图谱干净 | 两库 graph view 无 raw `index` 漂浮 |
| G3 建卡判断明文 | AGENTS.md 含决策树（spec §3.2） |
| G4 契约稳 | pytest 全绿；frontmatter sources 格式不变；无新 lint rule |
| 回填 | 两库 lint 0 stale；所有 source 卡有 `## 原文` 段 |

---

*本 plan 据 spec §7 决议执行；每 Task 完成后 pytest / lint 自验，Task 5 统一 commit。*
