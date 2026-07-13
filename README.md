# my-llm-wiki

> **编译时 RAG / compile-time RAG 本地知识库**——用 LLM 当"编译器"，把原始文档一次性编译成结构化、双向链接的 Markdown 知识卡片；查询时只读 wiki、不重新检索（区别于运行时向量 RAG）。
>
> 设计蓝本（确定性契约）：[`docs/superpowers/specs/2026-07-12-llm-wiki-design.md`](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)（spec v1.3）

## 双仓结构（spec §4.4）

本仓库含两个**互相独立**的 git 仓库：

| 仓库 | 内容 | 远端建议 |
|------|------|----------|
| **产品 repo**（根，本仓库） | `docs/` 设计文档、根 `CLAUDE.md`（开发宪法）、`README.md`；`src/` 在 Path A 下保持空（预留给 Path B 产品化） | 公开或私有均可 |
| **vault repo**（`vault/`） | `raw/` 原始层 + `wiki/` 编译层 + `.scripts/` 胶水脚本 + `.search/` 预留索引；`AGENTS.md`（编译器协议）/ `CLAUDE.md`（知识库规范） | **私有**（个人知识） |

两者独立 commit / push、互不感知（避免 submodule 双提交负担）。产品 repo 根 `.gitignore` 含 `/vault/`。

## 新机器：两步 clone

```bash
git clone <product-remote> my-llm-wiki
cd my-llm-wiki
git clone <vault-private-remote> vault   # 落在被忽略的 /vault/
```

## 从零初始化（双仓 git · spec §4.4）

cwd = 产品 repo 根时：

```bash
# ① 产品 repo（根）
git init
echo "/vault/" >> .gitignore

# ② vault 独立 repo
cd vault
git init
printf ".search/*\n!.search/UPGRADE.md\n.scripts/.session/\n.scripts/.staging/\n.scripts/.cache/\n" >> .gitignore
```

> `.search/` 整目录忽略运行期索引产物，但用否定规则 `!.search/UPGRADE.md` 保留升级说明文档（committed）。

## Obsidian 查看（spec §4.4 + §C8）

用 Obsidian 直接把 `my-llm-wiki/vault/` 当 vault 根打开。嵌套 `.git` + 外层 gitignore 是标准模式，无副作用。

### Dataview 插件依赖

**必装** [Dataview](https://github.com/blacksmithgu/obsidian-dataview) 插件——`topic` 型枢纽页（`wiki/topics/`）与 spec §5.5 第 ③ 层（tag 物化为页面）依赖 Dataview 实时刷新成员列表。

| 状态 | 行为 |
|------|------|
| 已装 Dataview | topic 页的 Dataview 查询块实时列出该 tag 全部卡（人类视图） |
| 未装 Dataview | `lint.py` 提示；topic 页的**静态成员卡列表**（编译期双写，spec §5.5）对 Agent 仍可用——Dataview 仅增强人类视图，非必需 |

## 编知识 vs 写代码：两份 CLAUDE.md（spec §3 决策 7）

- [`CLAUDE.md`](CLAUDE.md)（根）= **项目开发宪法**（构建 / 测试 / 开发规范）。
- [`vault/CLAUDE.md`](vault/CLAUDE.md) = **知识库管理规范**（顶部 `@AGENTS.md` 导入编译器协议 + 知识库规则）。

Claude Code 进 `vault/` 子目录会自动叠加 `vault/CLAUDE.md`；两类工作各一份，不混。

## 协议可移植（spec §9）

`vault/AGENTS.md` 是编译器协议真相源（agent 无关，`<200` 行）。`vault/CLAUDE.md` 用 `@AGENTS.md` 导入（Claude Code 支持），无重复、不漂移。跨 Claude Code / Codex CLI / openclaw / VS Code Agent Mode 通用——它们在 `vault/` 内均直接读 `AGENTS.md`。

## 进一步

- 设计契约（权威）：[`docs/superpowers/specs/2026-07-12-llm-wiki-design.md`](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)
- 调研稿（历史）：[`docs/design-draft.md`](docs/design-draft.md)
- 卡片契约：[`vault/wiki/SCHEMA.md`](vault/wiki/SCHEMA.md)
- 编译器协议：[`vault/AGENTS.md`](vault/AGENTS.md)
