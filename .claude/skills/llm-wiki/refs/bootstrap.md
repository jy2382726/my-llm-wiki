# bootstrap：新建空 vault

`python .claude/skills/llm-wiki/engine/compile.py --bootstrap <new-vault-path>`（cwd=repo 根）

产出：`raw/{web,paper,code,chat,video}/` + `wiki/{8 types}/` + 空 `INDEX.md`/`log.md` + 空 manifest + 从 templates seed 的 `config` + `.gitignore`（`.session/.staging/.ingest-in/.cache/.search/` + `.obsidian/*` 忽略，例外 `!.obsidian/graph.json` 与 `!.obsidian/snippets/`）+ `git init`。

随后把新 vault 加进产品 repo 根 `.gitignore`（独立 git repo，对齐 v1.6 §4.4），如 `echo /new-vault/ >> .gitignore`。

一次性启用：Obsidian 设置 → Appearance → CSS snippets → 启用 bl54-tag-whitelist（每机一次性；压制 raw 归档文本假 tag，SCHEMA §3 双根 charter 的面板配套；需保持 tag 面板的「显示嵌套标签」（Show nested tags）开启（默认开）——CSS 判据依赖顶层=裸假 tag 的结构前提）。
