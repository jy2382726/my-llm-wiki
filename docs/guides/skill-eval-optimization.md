# llm-wiki Skill 质量评估与优化操作手册

> 建立日期：2026-09-27 · 重写：2026-09-28（场景版）· 状态：项目资产（暂不入知识库 vault）
> 适用对象：`.claude/skills/llm-wiki/`（方法可推广到其他自研 skill）
> 工具版本快照：microsoft/SkillOpt `main`@2026-09-27（**必须源码安装**，PyPI 0.2.0 缺 handoff / `--target-skill-path` / `--preferences` / reviewed task-file 等关键功能）；命令语法若与官方 `docs/reference/cli.md` 冲突，以官方为准。

---

## 0. 使用说明与场景路由

### 0.1 通用约定

| 约定 | 内容 |
|---|---|
| 路径变量 | `SKILLOPT_HOME` = SkillOpt 源码目录，本手册假定 `E:/AIProject/SkillOpt`；`PROJECT_HOME` = 本项目 `E:/AIProject/my-llm-wiki` |
| 执行位置标记 | 每条命令前标注执行位置：**【终端·SKILLOPT_HOME】**= 在 SkillOpt 源码目录开的终端；**【Claude·项目会话】**= 在 `PROJECT_HOME` 打开的 Claude Code 会话；**【终端·任意】** |
| 路径写法 | 一律正斜杠（Bash 下反斜杠两层转义会静默出错） |
| 调用方式 | Windows 上优先 `python -m skillopt_sleep …` 直调引擎（插件 bundled runner 是 `sleep.sh`，依赖 Git Bash；直调更稳） |
| 产物落点 | 提案/报告：`<project>/.skillopt-sleep/staging/<ts>/`；**全局 state 与 checkpoint：`~/.skillopt-sleep/state.json`**（不在项目下；dry-run 永不写 state——增量采集要等第一次真实 `run` 成功后才生效）；handoff 轮目录：`<project>/.skillopt-sleep-handoff/`（真实 run 完成后引擎自动归档为 `.night<N>.done`） |

### 0.2 场景路由表（先在这里判断你去哪个场景）

| 我现在想… | 去场景 | 前置 |
|---|---|---|
| 从零开始，还没装过 SkillOpt | **场景 1** 安装与验证 | 无 |
| 「skill 该触发的时候触发了吗？description 写得好不好？」 | **场景 2** 触发面评估 | 场景 1（装 skill-creator） |
| 「它从我的日常会话能挖出什么任务？值得跑优化吗？」（零成本试探） | **场景 3** 执行面体检与任务审核 | 场景 1 |
| 「跑一轮真正的优化，让 skill 变好」 | **场景 4** 优化夜（handoff） | 场景 3 完成（有已审核任务文件） |
| 「优化夜的提案出来了，怎么判断好坏、怎么落地？」 | **场景 5** 审阅提案与采纳 | 场景 4 产出 staging |
| 「刚采纳了提案，确认没改坏」 | **场景 6** 回归验证 | 场景 5 刚 adopt |
| 「手动跑顺几轮了，想让它每晚自动跑」 | **场景 7** 常态化调度 | 场景 4–6 完整走过 ≥1 轮 |
| 「出问题了」（零任务夜 / 零编辑夜 / 改坏了要回滚 / Not validated） | **场景 8** 问题处置 | 随时查 |
| 「要对外声称新版 skill 比旧版好」 | **场景 9** A/B 对比（可选） | 积累多夜结果 |

### 0.3 场景关系图

```
场景1 安装 ──┬─→ 场景2 触发面评估（独立线，可随时）
             └─→ 场景3 体检与任务审核 ─→ 场景4 优化夜 ─→ 场景5 审阅采纳 ─→ 场景6 回归验证
                                          ↑__________________________________|
                                          （4→5→6 循环，跑顺 ≥1 轮后进场景 7 常态化）
场景8 问题处置：随时查阅   场景9 A/B：可选
```

---

## 1. 最小背景（操作前必读的三件事）

**① llm-wiki skill 分三层，优化策略不同：**

| 层 | 文件 | 可否自动优化 |
|---|---|---|
| 触发层（入口） | `SKILL.md` | ✅ 主目标（本手册场景 4 的默认 target） |
| 执行层（动词手册） | `refs/{ingest,query,lint,curate,bootstrap}.md` | ✅ 成熟后按批轮换 target |
| 契约层（协议） | `protocol/{AGENTS,SCHEMA}.md`、`protocol/adapters/*` | ❌ **永不作为 target**——改一个词触发 `protocol_stale` 全库重编 |

**② SkillOpt-Sleep 的 replay 是「文本重放」不是真执行**：它把任务意图 + skill 文本喂给模型、用内置 judge（形状检查 / LLM rubric）打分。所以 `lint.py` / pytest 不在它的 gate 内部，而是**采纳后的外部复验器**（场景 6）。

**③ 为什么全程用 handoff 档**：handoff 是唯一**零网络外发**的真实模型档（模型调用由宿主 Claude 会话的 fresh-context 子 agent 代答，无 API key、订阅内；轮次按任务数线性增长，见场景 4 实测校准）。claude/codex 档会把 transcript 截断片段发给 provider——本项目会话可能含 `.env` 变量与 vault 原文，不用。

选型依据与四路线对比见知识库卡 `wiki/comparisons/wikiskill-vs-openspace-vs-skillopt.md`（一手真相源），本手册不重复。

---

## 场景 1：首次安装与环境验证

**什么时候用**：从未装过 SkillOpt-Sleep（或换机器重装）。
**前置**：无。**产出**：可运行的引擎 + 插件命令。

### 操作步骤

1. **【终端·任意】** 克隆源码到项目外目录（第三方依赖不入产品 repo）：
   ```bash
   git clone https://github.com/microsoft/SkillOpt.git E:/AIProject/SkillOpt
   ```
2. **【Claude·项目会话】** 把插件装进 Claude Code。两条路线**效果等价**（SkillOpt 的 marketplace.json 里 plugin source 是 `git-subdir` 写死 GitHub——无论哪条路线，Claude Code 都从 GitHub 稀疏拉取 `plugins/claude-code` 子树进 plugin cache，本地 clone 的文件不会成为 plugin 源）：
   - 路线 a（本地，贴官方 README）：
     ```
     /plugin marketplace add E:/AIProject/SkillOpt/plugins/claude-code
     /plugin install skillopt-sleep@skillopt-sleep
     ```
   - 路线 b（远程 URL 直加，不依赖先完成 clone；`marketplace add` 不支持 `owner/repo/子路径` 简写，只能给 manifest 的 raw URL）：
     ```
     /plugin marketplace add https://raw.githubusercontent.com/microsoft/SkillOpt/main/plugins/claude-code/.claude-plugin/marketplace.json
     /plugin install skillopt-sleep@skillopt-sleep
     ```
   > 机制澄清：marketplace 只管「slash 命令 + hook」这半边；**场景 3/4 的 `python -m skillopt_sleep` 直调必须有第 1 步的本地 clone**（引擎包 `skillopt_sleep/` 在仓库根，plugin cache 里没有）。第三方 marketplace auto-update 默认关闭：路线 a 更新靠自己的 `git pull`，路线 b 靠 `/plugin marketplace update skillopt-sleep`。
   >
   > **install 的 scope 选择**：会话内 `/plugin install` 不直接安装——打开面板让你选 scope。选 **local**（"Install for you, in this repo only"，条目写 `.claude/settings.local.json`，本机私有不进产品 repo）；shell 等价：`claude plugin install skillopt-sleep@skillopt-sleep --scope local`（shell 版不加 `--scope` 默认 user）。**不要选 user**：user 级会让 SessionEnd hook 在本机**所有项目**的每个会话触发，而本插件只服务于本项目。装完若提示激活，跑 `/reload-plugins`。
3. **【Claude·项目会话】** 验证插件通路：
   ```
   /skillopt-sleep status
   ```
4. **【终端·SKILLOPT_HOME】** 验证引擎直调通路（Windows 主用路线，要求 Python ≥3.10；mock 档零第三方依赖、零网络）：
   ```bash
   cd E:/AIProject/SkillOpt && python -m skillopt_sleep status
   ```

### 结果观察

| 去哪看 | 正常形态 |
|---|---|
| 步骤 3/4 的输出 | 打印 state 与最近提案信息，无 traceback |

### 判定与下一步

| 如果… | 下一步 |
|---|---|
| 两路都正常 | 去**场景 3**（体检）或**场景 2**（触发面） |
| `python -m` 报错 | 检查 Python 版本 ≥3.10；在 SKILLOPT_HOME 下执行；其余看**场景 8** |

---

## 场景 2：触发面评估（skill-creator）

**什么时候用**：怀疑 skill 该触发时没触发（用户问了知识背景问题却没走 skill）、或不该触发时误触发；改 description 前后想拿数字。
**前置**：场景 1。**产出**：触发命中率数字 + description 修改建议（登记 backlog，不直接改）。

### 操作步骤

1. **【Claude·项目会话】** 安装官方 skill-creator 插件：`/plugin` → marketplace 浏览 → 安装 **skill-creator**。
2. **【Claude·项目会话】** 发起评估对话：
   > 评估 `.claude/skills/llm-wiki` 这个 skill 的触发面：为它生成 should-trigger / should-not-trigger 测试集并跑命中率。
   正例提示词应覆盖：知识背景类问题（「之前调研过 X 吗」「X 的结论是什么」）、5 动词运维操作（ingest/lint/curate/query/bootstrap）；反例：与 vault 无关的纯代码问题、一般问答。
3. 它会逐 case 派 subagent 实测，产出三个文件：**`evals.json`**（用例集）、**`grading.json`**（逐 case 通过/失败证据）、**`benchmark.json`**（带 skill vs 不带 skill 对比）。
4. 让它基于失败 case **提出 description 修改建议**（这是 skill-creator 的专长：该触发没触发→改 description）。

### 结果观察

| 去哪看 | 看什么 |
|---|---|
| `grading.json` | should-trigger 命中率（漏触发清单）；should-not 误触发清单 |
| `benchmark.json` | 带 skill 相对不带 skill 的增益 |
| 它给出的建议文本 | description 具体改法 |

### 判定与下一步

| 如果… | 下一步 |
|---|---|
| 漏触发集中在某类问法 | 采纳 description 修改建议——**登记 backlog**，与场景 5 的提案同批人审（保持「测试期先登记」纪律），不当场改 |
| 命中率已高 | 触发面无需动，去**场景 3** |
| 评估产物落在了 skill 目录里 | 用完清理（`.claude/skills/llm-wiki/` 内不允许长期堆评估产物——Skill 自闭环纪律） |

---

## 场景 3：执行面体检与任务审核（零成本）

**什么时候用**：跑优化夜之前——看夜循环能从日常会话挖出多少 llm-wiki 相关任务、判定是否可靠、有无敏感内容；也是首次建立「第三方视角」的执行面基线。
**前置**：场景 1；近期有真实的 llm-wiki 使用会话（ingest/query/lint/curate）。
**产出**：`reviewed-tasks.json`（人工审核过的任务文件，场景 4 的输入）。

### 操作步骤

1. **【终端·SKILLOPT_HOME】** mock 档 dry-run（零成本、零网络、不落任何 staging）：
   ```bash
   cd E:/AIProject/SkillOpt && python -m skillopt_sleep dry-run \
     --project E:/AIProject/my-llm-wiki --backend mock \
     --target-skill-path .claude/skills/llm-wiki/SKILL.md --progress
   ```
   （`--target-skill-path` 相对 `--project` 解析，指向被优化的 llm-wiki SKILL.md——不带此参数时引擎会 fallback 到全局管理 skill（`~/.claude/skills/skillopt-sleep-learned/`），replay 对象就不再是 llm-wiki；**从 dry-run 起就与场景 4 同轨**。replay/consolidate 阶段必须有目标 skill 文本，harvest/mine 阶段则不需要。）
   首次回看 72h transcript；历史不足时加 `--lookback-hours 0`（全历史，受 session 上限约束）。**警示：LLM 挖矿档下全历史 = 挖矿调用数按会话数线性放大**（`llm_miner` 每会话恰 1 次模型调用，且任务上限 40 会被打满、后续重放按任务数再放大）——`--lookback-hours 0` 只宜 heuristic 档或小规模确认；LLM 档优先有界窗口或 config 收紧 `"max_sessions_per_night"` / `"max_tasks_per_night"`。
2. **【终端·SKILLOPT_HOME】** 导出任务文件供人工审核：
   ```bash
   python -m skillopt_sleep harvest \
     --project E:/AIProject/my-llm-wiki --output E:/AIProject/my-llm-wiki/evals/reviewed-tasks.json --progress
   ```
   （`evals/` 是本手册建议的评估工作目录；2026-09-28 裁定：触发面评估产物**入库作复跑基线**，场景 3 的敏感任务文件仍按敏感度单独决定。）
3. **人工审核**（这一步是把项目知识注入评估的**唯一入口**，逐条过）：
   - intent 是不是真的 llm-wiki 任务？不是的删掉；
   - **打码**：task 内容可能含 `.env` 变量名、vault 原文片段——敏感串抹掉；
   - query 类任务**补 reference**（预期命中的卡 slug / 答案要点）；产出类任务可补 judge（预期产出形状）；
   - 全部满意后给文件标 `"reviewed": true`（真实 backend 会拒绝未审核文件，这是特性）。

### 结果观察

| 去哪看 | 看什么 |
|---|---|
| dry-run 终端报告 | mined tasks 数量、每条 intent/outcome |
| `evals/reviewed-tasks.json` | 任务条目（intent / context / outcome / judge 等字段） |

### 判定与下一步

| 如果… | 说明 | 下一步 |
|---|---|---|
| 挖出 ≥5 条 llm-wiki 相关任务 | 有料，gate 有东西吃 | 完成审核 → **场景 4** |
| 挖到 0–2 条 | 72h 窗口内真实使用少 | 加 `--lookback-hours 0` 重试；或先用 skill 干几天活攒会话再来 |
| 任务 judge 全空/`unknown` | 该任务在 gate 里无判定信号 | 审核时人工补 reference；补不了的接受「进不了硬 gate」（curate 判断类任务的常态） |

---

## 场景 4：跑一轮优化夜（handoff 档）

**什么时候用**：任务文件审核完毕，要让 SkillOpt 对 llm-wiki skill 提出门控验证过的编辑提案。
**前置**：场景 3 产出的 `reviewed-tasks.json`。**产出**：staging 目录（提案 + 报告，不动任何线上文件）。

### 操作步骤

1. **【终端·SKILLOPT_HOME】** 启动夜循环：
   ```bash
   cd E:/AIProject/SkillOpt && python -m skillopt_sleep run \
     --project E:/AIProject/my-llm-wiki \
     --backend handoff \
     --target-skill-path .claude/skills/llm-wiki/SKILL.md \
     --tasks-file E:/AIProject/my-llm-wiki/evals/reviewed-tasks.json \
     --preferences "铁律：全中文；skill 文档自闭环，禁止引用项目 docs（specs/plans/LEARNINGS/BL 编号）；禁止触碰 protocol/ 目录；不许为让评测通过而弱化或删除既有约束" \
     --edit-budget 4
   ```
   要点：
   - `--target-skill-path` 相对 `--project` 解析。默认指向 `SKILL.md`（触发+入口层）；**成熟后按批轮换**到 `refs/ingest.md`、`refs/query.md`（执行层）；**永不指向 `protocol/`**；
   - `--preferences` 是 house rules 通道，直接喂给反思阶段——铁律写进去，提案天生合规；
   - 首次前建议在 `~/.skillopt-sleep/config.json` 加 `"gate_no_regression": true`（任务量小，任一 val 任务退化即拒）。
2. 引擎**以退出码 3 结束是正常的**——它在等模型应答：模型调用已写成 `E:/AIProject/my-llm-wiki/.skillopt-sleep-handoff/PROMPTS.md` + `pending.json`。
3. **【Claude·项目会话】** 用插件命令自动应答（它会给每个 prompt 派**隔离 fresh-context 子 agent**写 `answers/<id>.md`——fresh 上下文是防 gate 污染的设计，**不要**图省事用当前会话手工答）：
   ```
   /skillopt-sleep-handoff run
   ```
4. **【终端·SKILLOPT_HOME】** 回终端**重跑第 1 步的同一条命令**（resume，从已有 answers 继续）。重复「跑引擎 → 应答 → 重跑」循环直到命令正常退出并产出 staging。**轮次预期（实测校准）：handoff 档轮次 ≈ 任务数**——重放的判分调用依赖答题结果，串行滴灌、每轮只前进约 1 个任务（12 条任务 ≈ 14–20 轮）；官方「典型 3–6 轮」仅适用于 claude/codex 直连档。

   > **执行边界铁律（实测教训）**：handoff 的应答子代理是**全功能 agent**——题面本身是操作类（ingest/commit/提交）时它们会**真实执行**（实测：评估答题子代理曾真把 3 个批次编入真 vault、写假登记册条目，靠 git 回滚才恢复）。会话内派发答题必须：① 在题面后附加**执行边界页脚**（「重放评测：文本作答；真实 vault/ 绝对禁止任何操作；演练仅限 vault-test/ 测试库且零 git 提交」）；② 把同一边界**编码进 `--preferences`**——否则反思阶段可能产出推翻用户边界的 OVERRIDE 提案（实测 memory 侧反思曾试图授权真 vault 写入+提交，被安全拦截）。memory 类提案（CLAUDE.md LEARNED）在人审时必须额外过**边界合规检查**，越界提案整包拒绝或以空提案作答。

### 结果观察

| 去哪看 | 看什么 |
|---|---|
| `E:/AIProject/my-llm-wiki/.skillopt-sleep/staging/<时间戳>/` | 提案全套产物（场景 5 详读） |
| 终端最后输出 | 本夜摘要（任务数 / gate 结果 / 编辑数） |

### 判定与下一步

| 如果… | 下一步 |
|---|---|
| staging 目录已生成 | 去**场景 5** 审阅 |
| 全程零网络、零 API key 被要求 | 正常（handoff 设计如此） |
| 卡在某轮不动 / 报错 | **场景 8** |

---

## 场景 5：审阅提案与人审采纳

**什么时候用**：优化夜产出 staging 后——判断提案好坏、决定采纳或弃置。
**前置**：场景 4。**产出**：采纳（skill 文件更新 + 备份）或弃置决定。

### 操作步骤

1. 找到最新提案目录：`E:/AIProject/my-llm-wiki/.skillopt-sleep/staging/<最新时间戳>/`
2. **按序读四个文件**：

| 顺序 | 文件 | 看什么 |
|---|---|---|
| ① | `report.md` | held-out **baseline→candidate** 总分、逐任务变化表、accepted / rejected / **unmatched** 编辑全列表 |
| ② | `diagnostics.json` | 夜自解释：为什么是这些结果（无任务？gate 拒？anchor 不匹配？） |
| ③ | `proposed_SKILL.md` | 提案全文——与 live 文件逐行 diff（`git diff --no-index .claude/skills/llm-wiki/SKILL.md <staging>/proposed_SKILL.md`） |
| ④ | `manifest.json` | 提案锁定的 live 文件 sha256——确认 adopt 前 live 没被手工改过 |

3. **过 7 项人审检查清单**（任一不过 → 整包弃置，等下一夜）：
   - ☐ **自闭环**：提案文本无任何项目 docs 引用（`spec §`、plan 路径、`BL-#`、`LEARNINGS L#`、附录编号都算违规）；
   - ☐ **契约未动**：`git status` 确认 `protocol/` 零改动，提案也不含「修改 SCHEMA/AGENTS」类指引；
   - ☐ **中文**：新增内容为中文（专有名词除外）；
   - ☐ **不弱化换通过**：没有删除/软化既有约束来让评测变绿；
   - ☐ **unmatched 列已看**：anchor 不匹配的编辑单列在 report 里，防止「报告零编辑、实际有产出」的静默失效；
   - ☐ **gate 严格改进**：candidate 在 held-out 上**严格 >** baseline（平手也拒是设计行为）；
   - ☐ **memory 提案边界合规**（实测教训）：evolve_memory 产出的 CLAUDE.md LEARNED 提案逐条对照用户边界——不得含授权真实 vault 写入、git 提交、推翻「重放文本作答」边界的 OVERRIDE 条款；越界即整包拒绝该 memory 提案（合法处理：该 prompt 以空数组 `[]` 作答），skill 侧提案不受牵连。
4. 全过 → 采纳（**【终端·SKILLOPT_HOME】**，注意带 `--project`）：
   ```bash
   python -m skillopt_sleep adopt --skill llm-wiki --project E:/AIProject/my-llm-wiki
   ```
   （legacy 夜用 `adopt --legacy`；bare `adopt` 在 fan-out 夜只列名单不落地。）adopt 自动把原文件备份到 staging 的 `backup/`。

### 判定与下一步

| 如果… | 下一步 |
|---|---|
| 清单全过、已 adopt | **场景 6** 回归验证（必做） |
| gate 平手/被拒 | 正常现象（门控在干该干的事），弃置，回**场景 4** 跑下一夜或攒更多任务 |
| 报告带「Not validated」横幅 | holdout 泄漏、gate 弃权——**该夜提案不 adopt**，回场景 3 修任务文件 |
| 提案反复违反某条铁律 | 把该铁律的措辞加进 `--preferences` 再跑 |

---

## 场景 6：采纳后回归验证

**什么时候用**：**每次 adopt 之后立即**——用自有确定性检查器复验（它们不在 Sleep gate 内，这一步才是它们把关的地方）。
**前置**：场景 5 刚 adopt。**产出**：三重复验全绿 + git 提交。

### 操作步骤

1. **【终端·任意】** 引擎体检（29 rule 全过、`protocol_stale` 清单不变）：
   ```bash
   cd E:/AIProject/my-llm-wiki && python .claude/skills/llm-wiki/engine/lint.py vault
   ```
2. **【终端·任意】** 测试基线（323 passed + 5 skipped 不倒）：
   ```bash
   cd E:/AIProject/my-llm-wiki && .venv/Scripts/python.exe -m pytest
   ```
3. **（可选）检索抽样**：若建过 §基线抽样表（问题→预期命中卡），跑一遍对比。
4. **【终端·任意】** 提交（skill 变更是产品 repo 变更，即时提交纪律）：
   ```bash
   cd E:/AIProject/my-llm-wiki && git add .claude/skills/llm-wiki && git commit -m "skill(llm-wiki): SkillOpt-Sleep 门控提案采纳（人审通过，X 条编辑）"
   ```

### 结果观察与判定

| 如果… | 下一步 |
|---|---|
| 三重复验全绿 | 观察几天日常使用 → 回**场景 4** 跑下一轮；跑顺 ≥1 轮全流程后 → **场景 7** |
| lint 出新违例 / pytest 倒 | **场景 8** 回滚，该提案记入「被拒教训」（下夜 `--preferences` 补禁令） |

---

## 场景 7：常态化夜间调度（跑顺后再上）

**什么时候用**：手动跑完「4→5→6」完整循环 ≥1 轮且顺畅，想让夜循环自动化。
**前置**：场景 4–6 全走通。**产出**：每夜自动跑、提案照旧等人审（**不开 `--auto-adopt`**）。

### 操作步骤

1. **【终端·任意】** 先写 `~/.skillopt-sleep/config.json`（**关键**：scheduler 只持久化 project/backend/时间，CLI 上的 `--target-skill-path` 等参数**不会被保留**，必须落 config）：
   ```json
   {
     "target_skill_path": ".claude/skills/llm-wiki/SKILL.md",
     "gate_no_regression": true,
     "evidence_log": false
   }
   ```
   注：`--tasks-file` / `--preferences` 不在 config 持久化范围内——调度夜默认增量 harvest 新会话；要回放已审任务集或带 house rules 时，用场景 4 的手动跑法（手动与调度可并存）。
2. **【Claude·项目会话】** 安装调度（错峰分钟数随意）：
   ```
   /skillopt-sleep schedule --hour 3 --minute 17
   ```
   Windows 备选：`E:/AIProject/SkillOpt/plugins/run-sleep.ps1` + Task Scheduler（官方 Windows 路线）。
3. **每早例行**：看 `E:/AIProject/my-llm-wiki/.skillopt-sleep/staging/` 有无新时间戳目录 → 有就走**场景 5**。

### 判定与下一步

| 如果… | 下一步 |
|---|---|
| 每周固定一天做人审批处理（场景 5→6） | 形成节奏：夜循环自动出提案、人批量审、adopt 后复验提交 |
| 调度夜行为异常（没跑/跑了没产物） | **场景 8** |

---

## 场景 8：问题处置与回滚（随时查）

| 症状 | 原因 | 处置 |
|---|---|---|
| adopt 后发现 skill 变坏 | 提案实际有害（gate 不是万能） | **无 revert 命令**：从 `staging/<ts>/backup/` 拷回原文件；或 `git checkout -- .claude/skills/llm-wiki/SKILL.md`（场景 6 提交纪律保证有 git 兜底） |
| 夜循环「零任务」 | 72h 窗口无新 llm-wiki 会话 / checkpoint 已前移 | `harvest --lookback-hours 0` 重查；平时多用 skill 攒经验 |
| 夜循环「零编辑」但 optimizer 有产出 | unmatched 列表（anchor 不匹配）/ gate 拒绝 | 看 `diagnostics.json` + report 的 unmatched 列——零编辑夜本身正常，不需修 |
| 报告带「**Not validated**」横幅 | holdout 泄漏检测触发（val 与 optimizer 见过的任务重叠），gate 弃权 | **不 adopt 该提案**；回场景 3 检查任务文件的 split 情况 |
| 模型变更警告 | 跨夜换了模型，旧学习可能不迁移 | 该夜结果降权看待 |
| `evidence.jsonl` 越积越大 | 每夜默认写脱敏证据日志 | config 已设 `"evidence_log": false`（场景 7）；存量在 staging 目录，定期清理 |
| 提案分数提升 <1.5pt | 单 seed 噪声 ±2pt | 当噪声处理，不作为「变好」证据 |
| handoff 收尾报 `staging refused ... WinError 32`（目录被占用无法归档） | 某进程 cwd 停在 `.skillopt-sleep-handoff/` 内（常见：取题终端未退出该目录）——夜实际已完成，state 已保存 | 把该终端 cd 出来，手工 `mv .skillopt-sleep-handoff .skillopt-sleep-handoff.night<N>.done` 补完引擎本要做的归档即可 |
| ingest 类任务基线异常满分（1.0）但候选总「退步」 | 基线答案系答题子代理真实污染真 vault 时期的缓存（执行证据齐的伪满分） | 该基线已污染：未来夜用全新 handoff 目录（不继承旧 answers 缓存）自然重答；任务 rubric 应为可文本判分（见 `evals/tasks-triage.md` 追记） |

---

## 场景 9：A/B 对比声明（可选）

**什么时候用**：要在报告/沟通中**声称「新版 skill 比旧版好」**时——官方明确要求走 evalkit（McNemar 检验 + bootstrap CI），禁止引用单夜单格数字。

**【终端·SKILLOPT_HOME】** 把两个版本（如 adopt 前后的 skill）在**同一份固定任务清单**上各跑一遍（用场景 4 的流程分别以两个 skill 文件为 target 跑 dry-run 收集结果），然后：
```bash
python -m skillopt_sleep.evalkit --manifest <任务清单.json> --a <条件A结果.json> --b <条件B结果.json>
```
输出：成功率差值 + 置信区间 + 显著性判定。**CI 含 0 → 不能声称改进。**
细节见官方 `docs/sleep/evalkit.md`。

---

## 附录：参考资料

- **官方文档**（microsoft/SkillOpt repo，2026-09-27 快照）：`docs/sleep/README.md`（Sleep 总览、数据边界、reviewed task-file）、`docs/reference/cli.md`（命令语法真相源）、`plugins/claude-code/README.md`（安装与 handoff）、`docs/sleep/RESULTS.md`（门控实证）、`docs/guide/skill-document.md`（skill 文档结构与保护区块）、arXiv 2605.23904
- **Claude Code 官方**：skill-creator 与 `/skill-doctor` — https://code.claude.com/docs/en/skills ；`claude plugin eval`（本项目未采用：原生 Windows 无沙箱后端、无自定义代码 grader）— https://code.claude.com/docs/en/plugin-evals
- **知识库调研卡**（vault）：`wiki/sources/skillopt-research-report.md`、`wiki/comparisons/wikiskill-vs-openspace-vs-skillopt.md`、`wiki/concepts/skill-evolution.md`
- **项目内关联**：触发面前次手工优化 git `bc69d4f`；Skill 自闭环铁律见 CLAUDE.md「开发约定」
