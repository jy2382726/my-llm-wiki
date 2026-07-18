# bootstrap：新建空 vault

`python .claude/skills/llm-wiki/engine/compile.py --bootstrap <new-vault-path>`（cwd=repo 根）

产出：`raw/{web,paper,code,chat,video}/` + `wiki/{8 types}/` + 空 `INDEX.md`/`log.md` + 空 manifest + 从 templates seed 的 `config` + `.gitignore`（`.session/.staging/.cache/.search/`）+ `git init`。

随后把新 vault 加进产品 repo 根 `.gitignore`（独立 git repo，对齐 v1.6 §4.4），如 `echo /new-vault/ >> .gitignore`。
