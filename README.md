# my-llm-wiki

> **English brief:** my-llm-wiki is a *compile-time RAG* knowledge base: an LLM acts as a
> one-shot "compiler" that turns your source documents into a small, structured,
> bidirectionally-linked Markdown wiki (openable in Obsidian). At query time you — or any
> coding agent — just read the wiki; no retrieval, no re-indexing. The project is
> documented in Chinese; start with 快速上手 below.

**「编译时 RAG」知识库**：把检索成本前置到编译期。LLM 当「编译器」，把原始文档（md / PDF /
Word / 网页存档…）一次性编译成结构化、双向链接的 Markdown 知识卡片；查询时只读 wiki、不重新
检索。

## 它长什么样

- **双仓结构**：本 repo（产品 repo——engine 脚本 + 编译协议 + 测试）+ 你自己的 vault repo
  （纯内容：raw 源档 + wiki 卡片，独立 git，Obsidian 直接打开）。
- **卡片**：8 种类型（concept / entity / source / topic / comparison / howto / decision /
  query），frontmatter 机器契约 + 正文人类可读，双向链接成网。
- **5 个动词**管全部运维：bootstrap 建库、ingest 喂养、lint 体检、curate 运维、query 查阅。

## 快速上手

前置：**Python ≥3.9**（开发与测试基线 3.11）、**git**；[Obsidian](https://obsidian.md)
（可选但强烈推荐——本项目的 wiki 就是为它设计的）。

```bash
# 1) clone + 一键安装（.venv + 依赖 + .env 骨架 + 自检报告）
git clone <product-remote> my-llm-wiki
cd my-llm-wiki
python install.py

# 2) 建你自己的空知识库（确定性，不调 LLM；会自动 git init + 种 Obsidian 基础配置）
python .claude/skills/llm-wiki/engine/compile.py --bootstrap my-vault
printf '/my-vault/\n' >> .gitignore  # 双仓约定：vault 是独立 repo，对产品 repo 隐身（PowerShell 用户请手工编辑 .gitignore 加这行——PowerShell 的 >> 会写 UTF-16 乱码）

# 3) 吃第一份源：在本 repo 根启动 Claude Code，说
#    「用 llm-wiki skill ingest my-vault」
#    然后把一份文档（md / PDF / Word / 网页存档）交给它，走完四段编译

# 4) 体检（期望 0 finding）
python .claude/skills/llm-wiki/engine/lint.py my-vault
```

用 Obsidian 打开 `my-vault/` 浏览你的 wiki。两个一次性人工项：

1. **Dataview 插件**（topic 枢纽页的实时成员表需要）：Obsidian 设置 → 第三方插件 →
   社区市场搜 Dataview 安装（启用清单已为你预置）。
2. **tag 面板**：右上 `…` → 打开「显示嵌套标签」（raw 层假 tag 压制依赖嵌套展示形态）。

## 已有 vault 的用户（换机器 / 迁移）

双仓各自 clone（两步 clone），然后体检：

```bash
git clone <product-remote> my-llm-wiki && cd my-llm-wiki
git clone <vault-private-remote> my-vault
python install.py --check        # 只体检不安装
```

## 配置：MinerU token（PDF / 图片解析）

`python install.py` 已生成 `.claude/skills/llm-wiki/.env` 骨架。要吃 PDF 或扫描图片，去
[mineru.net](https://mineru.net) → 头像 → API 管理 → 创建 token（免费，每天 1000 页），填入
`.env` 的 `MINERU_API_KEY=<token>`。不填也能用库——只是 PDF/图片分支会跳过。

## 升级

见 [docs/guides/upgrade.md](docs/guides/upgrade.md)：`git pull` + 重跑 `install.py` + lint 看
`protocol_stale` 清单的决策表。

## 深入阅读

- [docs/project-overview.md](docs/project-overview.md) —— 项目总览（§8 起是人类使用手册）
- [CHANGELOG.md](CHANGELOG.md) —— 变更记录

## 已知边界

- Windows 为主开发环境；Linux 理论兼容、CI 验证在路上。
- vault 是你的私有内容，不进本 repo（clone 后本 repo 对它零感知）。
- 「编译器」是 Claude Code（读 `.claude/skills/llm-wiki/protocol/AGENTS.md` 的协议干活）；
  协议本身 agent 无关。

## 许可证

[MIT](LICENSE)。你 vault 里的内容归你。
