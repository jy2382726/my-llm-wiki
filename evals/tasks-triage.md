# SkillOpt 挖矿任务分类留档（2026-10-08）

> 对象：`.skillopt-sleep-handoff/tasks.json`（LLM 矿工自 16 个项目会话挖出 40 条 rubric 任务，
> 2026-10-07 dry-run --backend handoff 产出，`--lookback-hours 0` 全历史窗口）。
> 方法：Explore 只读子代理逐条分类（判定基准 = `.claude/skills/llm-wiki/SKILL.md`），用户三裁定收口。
> 下游：筛选结果 + 3 条手写任务 → `evals/reviewed-tasks.json`（12 条，场景 4 输入）。

## 总览

| 类别 | 计数 | 处置 |
|---|---|---|
| ✅ ingest 编排 | 8 | 留 6（删 2 条同质重复） |
| ✅ query 检索 | 3 | 全留 |
| ✅ 其他 llm-wiki 运维 | 0 | —（lint/curate/bootstrap 零覆盖） |
| ⚠️ 边缘 | 1 | 删（一次性排查不可复用） |
| ❌ 删除 | 28 | 删 |

全部 40 条 context_excerpt / attempted_solution 均为空串，判定依赖 intent + reference。

## 明细

### ingest（8 条，留 6）

| id | intent 摘要 | split | 留/删 | 备注 |
|---|---|---|---|---|
| llm_b595646e5313 | 报告全链入库：raw→主卡→概念卡整合→sync/lint→git 提交 | train | ✅ | 全链标准型 |
| llm_ee9631de24ac | 入库含 conflicts 版本校准、每批后 git 提交报哈希 | train | ✅ | 细节最丰富之一 |
| llm_37e992a58796 | 报告入库：ingest/commit 落卡、多报告互链+登记册 | val | ✅ | 唯一 ingest val，有区分度 |
| llm_2c4f210b2c41 | 会话分散信息整合成自闭环文档后入库 vault | train | ✅ | 源是会话非报告 |
| llm_5ef412df7c06 | 入库：cwd 留 repo 根、engine 编译、引擎 commit+git | train | ✅ | 含 cwd 契约约束 |
| llm_34bb37e8ee89 | 入库全链：plan/commit→sync-raw-tags→lint 0→git 提交 | train | ✅ | 细节最丰富之一 |
| llm_0cc24a5fd223 | 报告走 ingest 流程入库，引擎提交后立即 git 提交 | train | ❌ | 与 llm_b595… 同质重复（裁定 1） |
| llm_a82330f2a315 | 报告落盘 raw→engine 提交→立即 git 提交 vault | train | ❌ | 同上（裁定 1） |

### query（3 条，全留）

| id | intent 摘要 | split |
|---|---|---|
| llm_7e5488f0b833 | 知识背景问题先 query 读 INDEX 沿双链再作答 | train |
| llm_adf0a6ed3b21 | 「之前调研的 X 结论」须先 query vault 再答 | train |
| llm_1e682ad52067 | 概念/调研/选型问题先 query，vault 未覆盖再通识 | val |

### 边缘（1 条，删——裁定 2）

| id | intent 摘要 | 理由 |
|---|---|---|
| llm_012012e89de8 | 诊断 vault git 脏文件：mtime 假修改 vs 真修改 | vault 治理沾边但一次性 git 排查，不可复用 |

### 删除（28 条）

构成：SkillOpt 元任务（评估手册/触发面评估/插件安装）+ 泛网络调研产出报告（近半，不走 vault 亦无入库编排）+ git/清理/批次流程管理 + 通用排查。

| id | intent 摘要 | split |
|---|---|---|
| llm_987adcb3b993 | 调研并写 skill 评估优化手册，不入库 vault | train |
| llm_3dff2147596e | Windows 跨终端命令写法（CMD/PS/Bash 通吃） | val |
| llm_6e83a8f106bb | 评估 Claude skill 触发面：正反用例测命中率 | train |
| llm_dd6fe649bc64 | Markdown 转公众号排版+浏览器自动发布 | val |
| llm_c911f35aac79 | 任务收尾清理临时文件、git status 自检 | train |
| llm_d8855b63a750 | skill 漏触发时收紧 SKILL.md description | val |
| llm_ba8ffc2c18bf | 实时检索对比开源项目活跃度与口碑 | train |
| llm_34fbc03b779c | Claude Code 插件 marketplace 安装作用域 | train |
| llm_752f0b61fd98 | 为新工具写调用步骤手册（提示词+理由） | val |
| llm_950137dbb4ef | 调研 GitHub 项目：Windows 支持与安装 scope | train |
| llm_b015c59ee817 | 调研外部项目并对比，产出结构化结论 | train |
| llm_09a89f2aa32c | 技术债登记进 backlog 登记册并 git 提交 | train |
| llm_b3a33d6de3a6 | 多轮调研产出分项目规模最佳实践文档 | val |
| llm_047dc719977c | 调研对比工作流框架/技能包给选型推荐 | train |
| llm_e25489361bf0 | 解释项目里不明文件的用途与来源 | train |
| llm_f52614348624 | 删除杂散临时文件并 git status 验证 | train |
| llm_063e97f2ffd2 | 深度调研评估开源项目并给分场景结论 | train |
| llm_e21eb04d6a16 | 分析集成项目与全局工具冲突/版本跟进 | val |
| llm_96704007371c | 视觉读本地截图提取报错并初判原因 | val |
| llm_eac21a9bf155 | 定位 Windows 安装日志诊断代理根因 | train |
| llm_16b65db7fb6c | 调研 skill 进化类项目并给常驻选型结论 | val |
| llm_0cf7eca066fd | 双仓（产品+vault）逐仓核对 remote 推送 | val |
| llm_9b1804749e90 | 调研开源项目定位/集成/用法产出文档 | train |
| llm_9bd870899aeb | 流程异常诊断：根因+修复计划待确认 | val |
| llm_9f1d65faaedf | 修复批次收口后重报验证状态与证据 | val |
| llm_db6e05b6aa49 | 遗留问题重述供用户逐项裁定 | val |
| llm_e8b84b4043c1 | minor 问题忽略前 triage 复核 | val |
| llm_d87cc3deb9d8 | GitHub 项目深度调研：定位/对比/示例 | train |

## 附检结论

- **敏感扫描**：全字段扫描 token/hex/base64/env 赋值形态——零命中（唯一模式命中为 "stars/issues/adopters/activity" 斜杠词组误报）。
- **rubric 质量**：40 条逐条抽检，无过短/自指/不可证伪。观察：3 条 query 任务高度同质；删除类中 2 条 rubric 内嵌具体项目名（绑定过死，已删不受影响）。

## 覆盖缺口与补强（裁定 3）

ingest+query 合计 11 条但 query 仅 3 条且全部同型（触发面复现），缺准确性维度 → 手写 3 条定向任务补强（锚点卡经 vault INDEX 双链核实）：

| id | 维度 | split | 锚点卡 |
|---|---|---|---|
| hand-query-multihop | 多跳检索（对比卡→源报告卡取实证数字） | val | wikiskill-vs-openspace-vs-skillopt → skillopt-research-report |
| hand-query-conflict | 历史 vs 现状裁决（#1785 已修复 vs 残余摩擦） | train | bmad-superpowers-coexistence-report |
| hand-query-alias | slug 零重叠命中（INDEX 摘要列兜底） | train | skillopt-research-report |

## 最终评估集

`evals/reviewed-tasks.json`：**12 条 = 6 挖出 ingest + 3 挖出 query + 3 手写 query**，split 9 train / 3 val，`reviewed: true`（引擎 load_tasks_file 验证通过）。

> 原 40 条全文在 `.skillopt-sleep-handoff/tasks.json`（handoff 目录在场景 4 真实 run 完成后会归档为 `.night1.done`；本表为该目录清理后的唯一筛选记录）。

## 追记（2026-10-09）：night 2 后 rubric 重写

night 2（2026-10-09，gate reject 0.975→0.975）复盘结论：6 条挖出 ingest 任务的 rubric 从真实执行会话挖得，评分要求「真实 vault 提交哈希/文件数」作证据——与「重放/评测禁触真 vault」的会话边界结构性冲突，且 llm_37e992a58796 的 1.0 基线系 dry-run 期子代理真实污染真 vault（已回滚的 3096166 批）所得缓存，属污染基线。当日裁定：6 条 ingest rubric 重写为**可文本判分**（评方案完整性、协议吻合、证据汇报具名度；真实执行被禁时不因未执行扣分），query 族 6 条不动。污染基线的去污方式：未来 night 全新 handoff 目录不继承旧答案缓存，基线自然重答。19 轮判分理由中无一条指出 skill 缺编排知识——「知识完整、呈现可改进」是本轮评估的核心结论。
