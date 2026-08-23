# lint：体检

`python .claude/skills/llm-wiki/engine/lint.py <vault>`（cwd=repo 根）→ 27 rule 结构层报告（不阻断）。

含 `protocol_stale`（protocol_version ≠ 当前的卡 = 待重编清单）、orphan/broken_link/missing_frontmatter/stale/manifest 双向同步/raw_lost、raw 双轴四 rule（raw_tag_missing/raw_semantic_missing/mirror_drift/raw_prefix_collision）等。语义层（术语归一/tag 合并/语义近重复/stale 复查）由 agent 按 `protocol/AGENTS.md` §6 周期性跑。

刷 topic 前两区：`lint.py --refresh-topics <vault>`。
