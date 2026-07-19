# MinerU token .env 配置（Skill 级，可迁移）

> v1 · 2026-07-19 · 基础 commit `00bed43`
> 动机：token 开发期临时放 `.superpowers/sdd/.mineru-token`（SDD scratch）→ 正式 `.env`（Skill 级，可迁移）。

## 背景
MinerU 精准解析重构（BL-3 后续）期间，token（`MINERU_API_KEY`）临时放 `.superpowers/sdd/.mineru-token`（controller scratch，gitignored）跑 L2。这是开发期临时方案，**不是正式配置**——不随 Skill 迁移、用户不可改、依赖 SDD 目录。

正式需要 `.env` 式：随 Skill 走、用户可改、不入 git。用户决策：token 是 **Skill 级配置**（跨 vault 共享的 MinerU 凭证），放 Skill 目录 `.env`（不是单个 vault 的数据）。

## 设计

**1. ingest_front 加 .env 加载**（对齐 compile.py `_ENGINE_DIR`/`PROTOCOL_DIR` 模式）：
- `_SKILL_DIR = Path(__file__).resolve().parent.parent`（engine/ 父级 = skill 根 `.claude/skills/llm-wiki/`）。
- `_load_dotenv(dotenv_path=None)`：默认读 `_SKILL_DIR/.env`，解析 `KEY=VALUE`（去引号、跳注释 `#`/空行/无等号行），注入 `os.environ`，**shell env 优先（`k not in os.environ` 才注入）**，无文件不崩。`dotenv_path` 参数供测试注入。
- `main` 开头调 `_load_dotenv()`（不依赖 vault 参数，skill 目录固定）。
- `_read_mineru_token`/`_read_mineru_model` **不改**（读 `os.environ`，`_load_dotenv` 已注入）。

**2. `.env.example`**（committed 模板，skill 根 `.claude/skills/llm-wiki/.env.example`）：
```
# MinerU 精准解析配置（复制本文件为 .env 填值；.env 不入 git）
MINERU_API_KEY=<your-token>
MINERU_MODEL=vlm
```

**3. .gitignore**：产品 repo 根 `.gitignore` 加 `.env`（全局，防任何 .env 入 git）。

**4. 文档**：`refs/ingest.md` 第 1 步补 token 配置（skill `.env` 或 shell env var）。

**5. 测试**：`_load_dotenv` 单元（读 .env 注入 / shell env 优先不覆盖 / 注释空行跳过 / 无 .env 不崩）。

**6. 清理**：删 `.superpowers/sdd/.mineru-token`（旧 scratch）。

## 验收
1. `.claude/skills/llm-wiki/.env`（用户建，填 token）→ ingest_front main 自动读 → `_read_mineru_token` 拿到。
2. shell env 优先（`MINERU_API_KEY=shell ingest_front.py ...` 不被 .env 覆盖）。
3. `.env` 不入 git（产品 repo .gitignore）；`.env.example` committed 指引。
4. 无 .env 不崩（ingest_front 仍靠 shell env，向后兼容）。
5. `_load_dotenv` 4 单元测试 PASS；现有测试无回归。

## 非目标
- 不改 vault/config（compile/lint 的 YAML-like 配置，非敏感）。
- 不引入 python-dotenv（stdlib 解析够，保零依赖）。
- 不改 L2 测试 env 透传方式（shell env 优先，兼容）。
