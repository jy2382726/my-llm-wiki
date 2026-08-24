# 设计 spec：公开分发地基（BL-58 · 批 1）

- **日期**：2026-08-24
- **状态**：v1.0（brainstorm 全部拍板项已获批；待用户复核 spec）
- **前置实证**：2026-08-24 会话（安装部署现状梳理 + 主 vault `.obsidian/` 现状勘查 + git 历史敏感初查）
- **关联**：BL-59（批 2：CI + 发布管理，本 spec §8 登记）、BL-8（CI，被 BL-59 吸收）、BL-10（Path B 产品化，长期，与本批「Path A 下 skill 分发」互不替代）

## 0. 背景与问题

### 0.1 现状

- **安装 = 「clone 即安装」的隐式方案**：skill 以 project skill 形态住在产品 repo `.claude/skills/llm-wiki/`，无安装器、无自检、无版本可见性、无分发渠道。散件存在：`docs/project-overview.md` §8.1 人类手册（两步 clone / Obsidian+Dataview / `.env` 配 token）、`.env.example` 模板、`tests/requirements-dev.txt` dev 依赖清单。
- **README 已知过时**：仍写 `vault/AGENTS.md`、`vault/.scripts/`（Phase V 解耦前旧版，§8.1.1 已注明以此为准）——公开分发的门面文档不可用。
- **git 历史敏感初查已过**：`.env` 从未入仓（token 无泄漏）、`vault/`、`vault-test/` 从未入仓，`.gitignore` 完备。
- **Obsidian 配置缺口（本次勘查新发现三层）**：
  1. bootstrap 不种任何 `.obsidian/` 文件 → 新建 vault 首次开 Obsidian 全默认（无 CSS 压假 tag、图谱含 raw、无 Dataview 启用）；
  2. **既有分发 bug**：bootstrap 的 vault gitignore 模板（compile.py:1911）白名单只留 `graph.json` + `snippets/`，`appearance.json` 不入 vault git → 换机器 clone 后 CSS snippet 文件在但**启用状态丢失**，BL-54 假 tag 复现；
  3. tag 面板「显示嵌套标签」存于 `workspace.json`（Obsidian 频繁重写，程序写不可靠）→ 真人工项。

### 0.2 用户拍板记录（2026-08-24 brainstorm）

| 决策点 | 拍板 |
|---|---|
| 受众 | **公开分发**给其他人（陌生人零上下文上手） |
| 分发形态 | **GitHub 公开 repo，现有 repo 直接转 public**（历史初查无泄密；内部过程文档 plans/LEARNINGS/backlog 随之公开，已接受） |
| 文档语言 | **中文为主**（协议层 AGENTS/SCHEMA/refs 零翻译；README 顶部加英文简介段指路） |
| 覆盖面 | 四块全做：安装器+自检+README / 升级与版本对齐指南 / 版本发布管理 / CI |
| 批次切法 | **方案乙两批**：批 1「分发地基」（本 spec，末尾即转公开）+ 批 2「CI + 发布管理」（BL-59） |
| 安装器形态 | **repo 根 `install.py` 一条龙**（纯 stdlib、跨平台、pytest 可覆盖；否决 install.sh——Windows/macOS bash 兼容坑；否决纯 --doctor——上手门槛高） |
| 许可证 | **MIT** |
| Obsidian 配置 | **方案 A：bootstrap 顺带种 `.obsidian/`**（否决纯提示——自动化不彻底且不修既有 bug；否决独立子命令——YAGNI，存量场景未现） |

## 1. 目标 / 非目标

### 目标

1. 新用户从 `git clone` 到「Obsidian 里看到自己的 wiki 卡片」一条龙可走通：`python install.py` 一条命令完成环境自检 + venv + 依赖 + `.env` 骨架，bootstrap 出的 vault 开箱即带正确 Obsidian 配置。
2. README 重写为分发门面：中文为主 + 英文简介段，快速上手路径覆盖「新用户建库」与「已有 vault 迁移」两类。
3. 升级与版本对齐有官方文档：skill 侧升级流程 + protocol_version 闭环讲解（机制真相：skill 版本与 vault 对齐靠 lint `protocol_stale` 既有闭环，不新增 vault 侧 skill 版本状态）。
4. 版本可见性最小机制：`CHANGELOG.md` 骨架 + `git describe`（install.py 自检报告显示）；tag/Release 流程留给批 2。
5. repo 转公开：敏感终查 → LICENSE(MIT) → GitHub 转公开 → 匿名 clone smoke 验收。
6. 修复既有分发 bug：bootstrap gitignore 模板补 `!.obsidian/appearance.json` 白名单。

### 非目标

- **CI / tag / Release 流程**：批 2（BL-59，吸收 BL-8）。
- **engine 改动仅限 bootstrap 一处**：种 `.obsidian/` 文件 + gitignore 模板补一行 + `templates/` 加 CSS 模板；其余 engine 零改动。
- **不触协议字节、不触 pv、不动两 vault 存量**（主 vault / vault-test 已手工配好 `.obsidian/`，不回填）。
- **Dataview 插件本体不 vendor**：用户从 Obsidian 社区市场装最新版（vendor 冻结版版本陈旧，弃）。
- **不做英文协议翻译**；不做私有内容（vault）分发；不做 Windows 以外平台的实测承诺（Linux 兼容性由批 2 CI 验证）。

## 2. install.py（repo 根新工具，纯 stdlib）

### 2.1 位置与调用

- repo 根 `install.py`（**不在** `.claude/skills/` 下——它是 repo 级工具非 Skill 运行时；不受「Skill 自闭环」铁律约束，输出可指向 README/docs——均随 repo 分发不断链）。
- `python install.py`：安装模式（默认，幂等，重复跑安全）。
- `python install.py --check`：只体检不安装（只读检查 + 报告 + 退出码）。

### 2.2 安装模式流程（六步）

1. **Python 版本检测**：`>= 3.9` 硬门槛（实测基线 3.11；README 如实标注「开发与测试基线 3.11，理论兼容 ≥3.9」）。不够 → 硬失败退出（退出码 1）。
2. **venv**：`.venv/` 已存在则复用，否则 `python -m venv .venv`（跨平台解释器定位用 `sys.executable` 派生，不自拼 `Scripts/` vs `bin/` 硬编码——先 `os.path.join(venv_dir, "Scripts", "python.exe")` 存在性探测、回落 `bin/python`）。
3. **依赖**：`.venv` 内 pip 装 `tests/requirements-dev.txt`（pytest + markitdown[all] + curl_cffi 等一步到位——公开用户不分「最小装/全装」两档，YAGNI）。国内网络打印镜像源提示（不自动配）。
4. **`.env` 骨架**：复制 `.claude/skills/llm-wiki/.env.example` → `.claude/skills/llm-wiki/.env`（已存在跳过），打印去 mineru.net 领 token 的保姆级指引。
5. **自检报告**（逐项 ✅/⚠️/❌ + 汇总）：
   - Python 版本（✅/❌）
   - `.venv` 存在性（✅/❌）
   - 依赖 import 检测：`curl_cffi`、`markitdown`（✅/❌；缺失影响面标注——curl_cffi 缺 → PDF/图片解析不可用，markitdown 缺 → Office/文本归一化不可用）。检测口径：对 `.venv` 解释器跑；`.venv` 不存在（`--check` 模式未安装过）→ 报 ❌ + 指引跑安装模式
   - `.env` 状态（✅ 已填 / ⚠️ 未填或占位值——PDF 分支跳过、库可用，非硬失败）
   - `git describe --tags --always`（版本可见性；无 tag 时显示 short hash，批 2 落 tag 后自然升级）
   - Obsidian + Dataview + tag 面板嵌套标签：⚠️ 人工提示项（保姆级步骤，程序不可检测/不可靠）
6. **下一步指引**（按场景分支打印）：新用户 → bootstrap 建库 + 第一份源；已有 vault → 两步 clone 提示 + `.venv/Scripts/python.exe -m pytest -q`（或 bin/ 等价）验证环境。

### 2.3 退出码

- `0` = 就绪（含 ⚠️ 警告但不影响核心使用——如未配 token）。
- `1` = 硬失败（Python 版本不够 / venv 创建失败 / pip 安装失败）。

### 2.4 Windows 细节（沿既有铁律）

- 路径拼接一律正斜杠；shell 变量不跨调用持久；`_ensure_utf8_stdio()` 同款 UTF-8 输出兜底（对齐 BL-25 三脚本先例）。

## 3. bootstrap 种 `.obsidian/`（方案 A）

### 3.1 种什么（4 文件）

bootstrap 建库骨架时在 `<vault>/.obsidian/` 落：

| 文件 | 内容 | 来源 |
|---|---|---|
| `snippets/bl54-tag-whitelist.css` | BL-54 v3 CSS 白名单（压 raw 假 tag） | 新模板进产品 repo `.claude/skills/llm-wiki/templates/bl54-tag-whitelist.css`（从主 vault 现行版拷贝，内容即模板） |
| `appearance.json` | `{"enabledCssSnippets": ["bl54-tag-whitelist"]}` | 字面量（对齐主 vault 现状） |
| `graph.json` | `search: "-path:raw/"`（图谱隐 raw）+ 默认项 | 字面量（对齐主 vault 现状） |
| `community-plugins.json` | `["dataview"]` | 字面量；预置启用清单——用户从社区市场装完本体后无需再手动启用 |

幂等：目标文件已存在则跳过不覆盖（用户可能已改）。

### 3.2 gitignore 模板补丁（compile.py:1911）

```
.obsidian/*
!.obsidian/graph.json
!.obsidian/snippets/
!.obsidian/appearance.json      ← 新增（修既有 bug：换机器 clone 丢启用状态）
!.obsidian/community-plugins.json  ← 新增（Dataview 启用随 vault 走）
```

### 3.3 仍为人工项（install.py/README 保姆级指引）

- **Dataview 插件本体**：Obsidian 设置 → 第三方插件 → 社区市场搜 Dataview 安装（community-plugins.json 已预置启用项，装完即生效）。
- **tag 面板「显示嵌套标签」**：BL-54 收口声明的残留缺口（workspace.json 程序写不可靠），维持人工。

### 3.4 存量两 vault

不回填（已手工配好）。主 vault 侧唯一动作：gitignore 白名单手动补两行（让 appearance.json/community-plugins.json 入 vault git，修换机器丢失）——vault 侧一次 commit，属运维动作非 engine 批次内容。

## 4. 文档面

### 4.1 README 重写（repo 根，中文为主）

结构：

1. **英文简介段**（3–5 行：compile-time RAG 一句话 + LLM 当编译器 + 指向下方中文正文）。
2. **项目是什么**：核心理念（查询时零检索）+ 双仓结构 ASCII 图 + 8 type 卡片/5 动词速览。
3. **快速上手（新用户主路径）**：前置（Python ≥3.11 实测基线 / git / Obsidian 可选）→ clone → `python install.py` → bootstrap 建库 → 第一份源（最小 md 例子走完 ingest 四段）→ lint → Obsidian 打开看 wiki。
4. **已有 vault 用户路径**：两步 clone + `install.py --check`。
5. **配置**：MinerU token（`.env`）；**升级**：指向升级指南。
6. **深入阅读**：`docs/project-overview.md`（人类手册 §8 起）等。
7. **已知边界**：Windows 主开发、Linux 理论兼容未实测（批 2 CI 验）、Dataview/嵌套标签人工项、vault 为私有内容不入本 repo。

### 4.2 升级/版本对齐指南（`docs/guides/upgrade.md`）

内容骨架：

1. skill 侧：`git pull` → 重跑 `python install.py`（依赖刷新，幂等）。
2. vault 侧：`lint <vault>` → `protocol_stale` 清单非空时按决策树处理（重编 affected 卡 / 协议纯措辞变更走 `--migrate-protocol-version` force）。
3. **protocol_version 闭环讲解**：skill 版本与 vault 对齐的机制真相——协议字节指纹管「协议 vs 卡片」，skill 副本新旧由「git pull 后 lint」既有闭环兜底，不新增 vault 侧 skill 版本状态。
4. 版本可见性：`git describe` / `CHANGELOG.md`。

### 4.3 CHANGELOG.md（repo 根）

- Keep a Changelog 风格，中文；起步仅 `## [Unreleased]` 节（回填本批内容作首条）。
- 首个版本 tag 与 Release 流程留给批 2（BL-59）。

## 5. 转公开运维清单（批 1 收口步骤，逐项留痕）

1. **敏感终查**：全 git 历史 grep 密钥模式（`token|api[_-]?key|password|secret` 等）+ 绝对路径用户名扫描；初查已过（§0.1），终查结果记录进登记册维护日志。
2. **LICENSE 落地**：MIT 全文；版权行署名由用户定（GitHub ID 或真名，实施时问）。
3. **GitHub 转公开**：Settings → Danger Zone → Change visibility → Public（用户亲自操作，agent 不代办）。
4. **公开后 smoke**：匿名（无凭证）clone → `python install.py` 全流程真跑 → bootstrap 临时库 → lint 0 finding → 清理；结果记录进维护日志。

## 6. 测试与验收

### 6.1 测试（TDD）

- `tests/test_install.py`：`--check` 模式输出/退出码；幂等（`.venv` 已存在复用、`.env` 已存在跳过——tmp 目录 fixture）；Python 版本门槛分支（monkeypatch `sys.version_info`）。
- bootstrap seed 测试（`tests/test_compile*.py` 增补）：新 bootstrap vault 断言 4 文件存在且内容正确 + gitignore 含新白名单两行 + 幂等（文件已存在不覆盖）。
- 预期基线：pytest 297+5 → **约 302+5**（±，以实测为准）。

### 6.2 验收判据

1. 新机器模拟（匿名 clone 语义）：`python install.py` 一次跑通，自检报告全绿或仅 ⚠️（token 未配/人工项）。
2. bootstrap 出的 vault 用 Obsidian 打开：假 tag 不出现（CSS snippet 已启用）、图谱无 raw、装完 Dataview 后 topic 页表格生效。
3. README 快速上手路径逐步可走通（首份源 ingest 四段到 lint 0）。
4. 敏感终查 0 命中；LICENSE 在；repo 已公开且匿名 clone smoke 过。

## 7. 风险与已知边界

- **pip 安装失败在国内网络常见**：打印镜像提示缓解；硬失败退出码 1 + 排障提示（不自动配镜像——环境差异大，代配易错）。
- **Python ≥3.9 理论兼容未实测**：README/自检如实标注实测基线 3.11。
- **`community-plugins.json` 预置但本体不在场**：启用清单先于本体落地，装完本体即生效——与人工指引衔接，非 bug。
- **主 vault gitignore 手动补行**（§3.4）是 vault 侧独立 commit，若漏做换机器仍丢 Dataview 启用状态——进收口 checklist。
- **公开后内部过程文档可见**：plans/kickoff/LEARNINGS 等如实公开（已拍板接受）。

## 8. 登记

- **BL-58（本批）**：公开分发地基——LICENSE(MIT) + README 重写 + `install.py` + bootstrap 种 `.obsidian/` + gitignore 白名单补丁 + 升级指南 + CHANGELOG 骨架 + 敏感终查 + 转公开 + 匿名 smoke。
- **BL-59（批 2，新登记）**：CI（GitHub Actions 跑 pytest，吸收 BL-8）+ 发布管理（tag/Release 流程 + 首个版本 tag）+ Linux 兼容性实测。
