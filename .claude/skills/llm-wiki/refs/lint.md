# lint：体检

`python .claude/skills/llm-wiki/engine/lint.py <vault>`（cwd=repo 根）→ 29 rule 结构层报告（不阻断）。

含 `protocol_stale`（protocol_version ≠ 当前的卡 = 待重编清单）、orphan/broken_link/missing_frontmatter/stale/manifest 双向同步/raw_lost、`adapter_stale`（av 映射逐 type）、`adapter_version_legacy`（av 旧单值格式 → 跑 `--rederive-raw-hashes` 迁移）、raw 相关五 rule（raw_tag_missing/raw_semantic_missing/mirror_drift/raw_prefix_collision/raw_index_filename——末者为文件名未标题化残留）等。语义层（术语归一/tag 合并/语义近重复/stale 复查）由 agent 按 `protocol/AGENTS.md` §6 周期性跑。

刷 topic 前两区：`lint.py --refresh-topics <vault>`。
