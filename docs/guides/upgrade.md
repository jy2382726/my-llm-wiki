# 升级与版本对齐指南

> 面向已在使用的读者：skill（产品 repo）升级后，如何让 vault 跟上、如何判断「要不要重编卡片」。

## 1. 版本怎么看

- **代码版本**：repo 根跑 `python install.py --check`（报告含 `git describe` 输出），或直接
  `git describe --tags --always`。tag 语义见根目录 `CHANGELOG.md`。
- **协议指纹**：`.claude/skills/llm-wiki/protocol/` 下 AGENTS.md 与 SCHEMA.md 两文件的内容哈希（engine 的 `compute_protocol_version`；adapters 不进指纹）。**它才是「skill 与 vault 是否对齐」的
  机制真相**——见 §4。

## 2. skill 侧升级（产品 repo）

```bash
git pull
python install.py     # 幂等：依赖刷新 + 自检（已存在一律复用，重复跑安全）
```

## 3. vault 侧对齐（protocol_version 闭环）

每张卡在 vault 的 `.compile-manifest.json` 里记了编卡时的协议指纹（`protocol_version`）。
skill 升级后对每个 vault 跑：

```bash
python .claude/skills/llm-wiki/engine/lint.py <vault>
```

看 `protocol_stale` 清单，按情形处理：

| 情形 | 判断 | 处理 |
|---|---|---|
| 清单为空 | 协议字节未变（或变更不影响编卡） | 无需动作 |
| 协议变更影响编卡规则（字段 / 结构 / tag 体系等） | 卡内容该重编 | 对受影响 raw 走 ingest 重编（`compile.py --plan` 会列出待编清单） |
| 协议变更仅措辞 / 文档化（不影响卡内容语义） | 盲重编浪费 | `python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version <vault> --force` 刷指纹 |

> 判断依据与重编流程详见 `.claude/skills/llm-wiki/refs/ingest.md` 末「协议变更」。

### manifest adapter_version 映射化

某版本起 manifest `adapter_version` 从单值字符串改为按 raw type 的映射
（`{"web": "<sha>"}`，多源卡各 type 一项）。skill 升级（`git pull`）后对每个 vault 跑：

```bash
python .claude/skills/llm-wiki/engine/compile.py --rederive-raw-hashes <vault>
```

并配合上表第 3 行的 `--migrate-protocol-version <vault> --force`（pull 同时带来协议
字节变更）。不迁移的后果：lint 报 `adapter_version_legacy` + 全卡 `protocol_stale` +
`--plan` 全量 to_compile——不损坏数据，重编或迁移后自愈。

## 4. 为什么不给 vault 记「skill 版本号」

skill 的「版本」最终只通过**协议指纹**作用于 vault：协议字节变 → lint 报 `protocol_stale` →
重编或刷指纹。同一协议指纹下可以有很多个 skill commit（纯 engine / 文档改动不影响协议字节），
再加一层「skill 版本号」状态既冗余又引入第二真相源。

## 5. 升级后例行检查

```bash
python .claude/skills/llm-wiki/engine/lint.py <vault>     # 结构基线（0 finding 为健康）
```

lint 新 rule 对存量 vault 是增量——若对新形态报 finding，按提示处理即可。
