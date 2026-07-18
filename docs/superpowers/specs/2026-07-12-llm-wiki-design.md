# my-llm-wiki 设计文档

> **⚠ 架构变更**：本文 §3#9 / §4.1 / §4.3 / §4.4 / §6（manifest 加 `protocol_version`）/ §7（lint 16→17）/ §9 / 附录 C7 已被 [Skill/vault 解耦重构 spec v1.1](2026-07-18-skill-vault-decouple-design.md) 取代——引擎与协议搬入 `.claude/skills/llm-wiki/`，vault 退化纯内容。领域设计章节不变。

> **编译时 RAG / 双链 Wiki 本地知识库 — 确定性设计文档**
> 版本：v1.6 ｜ 日期：2026-07-14 ｜ 状态：**确定性设计（已收束，待实施）**
> 取代关系：本文档是 `docs/design-draft.md`（v0.2 调研稿）收束后的**确定性契约**；调研表、概念溯源、选型推导留在 design-draft.md 作历史记录，本文档不重复。
>
> **v1.1 变更**：经 3 路独立 subagent 对抗审查收口——修 7 处 bug（§5.2 漏 confidence、§10 step 7 阈值矛盾等），并锁定执行层决策：执行模型与 adapter 形态（§4.3）、slug/alias 规则含 alias 冲突（§5.4）、topic 双写（§5.5）、hash 契约与矛盾标注（§6）、lint 两层与孤儿 type 豁免（§7）；细节约束入附录 C。
>
> **v1.2 变更**：二轮对抗复验收口——修 2 个执行模型阻塞（manifest 改 **card-slug 主键**覆盖全库含手写卡、新增 **session journal** 焊住 Agent↔compile.py 变更集交接）、stale 定义矛盾（改纯时间驱动）、alias 冲突前置 `--plan`、附录 C 的 C1/C2/C3/C5 收紧到可实施；新增 spec/implementation 边界声明（§10 末）。
>
> **v1.3 变更**：外部模型对抗审查 + 逐条核查后微补——吸收 6 条真值得修：`--commit` 重算磁盘 hash 校验（附录 C2）、lint 双向同步 + conflicts 死链（§7）、卡片改名机制（§5.4）、topic `--refresh-topics` 防漂移（§5.5）、slug 禁 Windows 保留字（§5.4）、log 轮转（附录 C1）；adapter 复现性加结构层约束（§4.3）。驳回 4 条（alias 全库扫 / domain_overrides / 写前重读 已处理；adapter 跨 agent 复现性非 P0、属 §10 边界）。

> **v1.4 变更**：Phase III backlog F1 敲定 + 实施期对齐收口——① topic 枢纽页展现细化（§5.5 补「三区结构」定性：①静态成员列表 ②Dataview `TABLE` ③核心导读 `![[slug]]` 嵌入），不重开 topic 定位决策、仅展现层增订，模板落 SCHEMA §6.4 / lint `topic_structure` 规则（Phase III F1 实施跟进）；② §5.2 显式化 type 单复数映射（防代码回归）；③ §10 step4→step5 显式化「阶段过渡 bootstrap」（手工产物须 `--sync` 接入 manifest）。
>
> **v1.5 变更**：frontmatter 加 `summary`（必填、纯文本、≤60 字、唯一源）+ INDEX 每条内联 summary（Phase III · M1 · F2）。

> **v1.6 变更**：Phase III · M4 · F3 归档机制定性（§7 加「反向操作：归档 / 恢复」——raw 失联的单源卡可归档至 `archive/`，manifest 标 `archived`，可恢复；归档卡移出活跃集）+ 附录 C2 `--recover` 语义精确化（"回滚 manifest 到上一致态" → "按磁盘实际状态 + journal 意图收敛 manifest 到与磁盘一致态"；窗口 B 旧卡被 os.replace 覆盖永久丢失使纯回滚不可达）。

本文档是 `my-llm-wiki` 项目的**确定性设计蓝本**：所有架构决策已锁定，开放问题已逐条收束（附录 A）。实施以此为准；凡越出 §2 实现边界者须用户显式批准。

---

## 0. TL;DR

- **是什么**：一个本地、个人使用的 **LLM-Wiki 结构知识库**——用 LLM 当"编译器"，把 `raw/` 原始文档**一次性编译**成结构化、双向链接的 Markdown 知识卡片；查询时**只读 wiki、不重新检索/推导**（编译时 RAG，区别于运行时向量 RAG）。
- **为谁**：两类用户共享同一份 `wiki/`——**人类**（Obsidian 查阅）与 **Agent**（Claude Code / Codex / openclaw）。
- **核心范式**：编译时 RAG · 三轴分类（type / aliases / tags）· 双仓结构（产品 repo + 独立 vault repo）· 纯双链检索起步（Tier 0）。
- **技术栈**：Path A——Claude Code 即编译器（读 `AGENTS.md`，无独立工具）+ Python 薄脚本（`.scripts/`）；`src/` 保持空。

---

## 1. 核心理念与范式

### 1.1 编译时 RAG（compile-time RAG）

把 LLM 视为"编译器"：`raw/` 里的原始文档（网页、论文、代码、对话…）在**查询发生之前**被 LLM 处理一次，产出结构化、互链的 Markdown 卡片存入 `wiki/`。此后查询只读 wiki，不再每次重读原文、重新检索。

| | 传统运行时 RAG（"解释器"） | 编译时 RAG（"编译器"） |
|---|---|---|
| 知识何时组织 | 查询时，每次重新检索+注入 | 编译时，一次性组织好 |
| 存储形态 | 向量库里的原始文本 chunk | 语义结构化、互链的 Markdown 卡片 |
| 长循环 Agent 成本 | 每轮迭代重新 embed/检索，成本随迭代线性增长 | 编译成本付一次，后续查询 token 大幅下降 |
| 主要失败模式 | 架构性——重复的上下文重发现 | 编译质量与增量维护 |

### 1.2 三条地基原则

1. **`raw/` 只吃 Markdown** —— 异构来源先经适配器转成 `raw/<type>/<id>.md`，编译器内核永不改。
2. **`wiki/` 是唯一真相源** —— 编译产物即知识；未来检索层只读、不回写。
3. **重功能皆可插拔** —— 视频 / 向量等现在不做，预留适配器 / 只读派生层接入点（见 §2 边界、§8 接缝）。

**规模天花板**：约 **100–400 篇源 / 几十万字以内，无需向量库**——靠 `INDEX.md` + LLM 上下文窗口 + 双链导航即可。本项目定位"个人知识库"，正落甜点区。这一阈值直接决定"先纯双链、向量后加"策略。

---

## 2. 实现边界（Scope & Non-Goals）

> 本节是**防越界围栏**。设计里有大量「预留 / 可插拔 / 现在不做」的接缝——没有明示边界，agent 极易把"接缝存在"读成"施工许可"。本节把"可插拔 ≠ 现在就插"钉成硬规则。

### 2.1 范围内（v1.0 真正施工的）

- 编译器 = Claude Code 读 `vault/AGENTS.md`（无独立工具）
- 双仓：产品 repo（根，`src/` 空）+ 独立 vault repo
- 三轴分类（type / aliases / tags）+ 8 种 type + per-type 字段契约
- 卡片 SCHEMA（frontmatter，含 `confidence`）
- 纯双链检索 Tier 0（`INDEX.md` + 双链）
- 4 个轻适配器：web / paper / code / chat → `raw/<type>/<id>.md`
- Python 薄脚本：`compile.py`（sha256 增量）/ `lint.py`
- Obsidian 查看（含 Dataview topic 枢纽页）
- 协议可移植：`vault/AGENTS.md` + `vault/CLAUDE.md` `@` 导入

### 2.2 明确非目标（不做，附重审触发条件）

| 项 | 状态 | 重审触发条件 |
|----|------|--------------|
| 视频 adapter | 仅接口契约 stub | 出现视频来源需求 |
| 向量 Tier 1（路由式 / BM25） | 不做 | `INDEX.md` 大到 Agent 一次读不完（约 200–300 篇） |
| 向量 Tier 2/3（全量语义 / 重排） | 不做 | "明知有卡却翻不到" + 需语义召回 |
| 桌面 GUI / Tauri App | 不做 | 需脱离 Claude Code 的可视化成品 |
| `src/` 正式产品代码（compiler/CLI） | 保持空 | 决定走 Path B 产品化 |
| 独立 LLM 编译工具（非 Claude Code） | 不做 | Path A 被证不足 |
| 代码图谱（Graphify 式） | 不做 | 知识库主体转为代码场景 |
| 多用户 / 协作 | 不做 | —（个人 KB 定位不变） |
| 自动化 ingest 管线 | 先手工 | 手工吃 3–5 篇验证分类顺手后（§10 step 4→5） |
| 预设 domain 词表 | 实施期 | 首轮 ingest 后按实际定 |

### 2.3 越界守则（给 agent 的硬规则）

1. 凡标「预留 / stub / 接口契约」者（视频 adapter、`.search/`、`src/` 产品代码）——**只维护契约、不实现**，除非 §2.2 触发条件命中**且**用户显式批准。
2. **「可插拔」是架构保证，不是施工许可**——接缝存在 ≠ 现在就插。
3. 新增 type / frontmatter 字段 / adapter / 检索层 前，先回本节核对落点；属「非目标」者须用户显式批准方可越界。
4. "顺手做个 X" 的冲动（自动管线、GUI、预设词表、额外字段…）→ **默认否决**，记待办待用户定。
5. 判据引根 `CLAUDE.md` 的 **Simplicity First / Surgical Changes**：每行改动须可追溯到明确需求。

---

## 3. 设计决策（锁定总表）

| # | 决策项 | 选定 | 理由 |
|---|--------|------|------|
| 1 | 编译器 | Claude Code 读 `AGENTS.md`（无独立工具） | 用户已在 Claude Code；零成本启动 |
| 2 | 人类查看器 | Obsidian（已有） | 图谱 + 反链 + Dataview 最成熟 |
| 3 | 原始来源优先级 | 网页 > 论文 > 代码 > 对话 > 视频 | 决定 `raw/` 子目录与适配器顺序；视频预留 |
| 4 | 检索策略 | 先纯双链（Tier 0） | <400 篇无需向量；预留 Tier 0→3 |
| 5 | LLM | 云 API | 编译器即 Claude Code 所用 API；sha256 增量 + 批量缓存控成本 |
| 6 | 仓库结构 | 双仓：产品 repo（根）+ 独立 vault repo | 代码低频、知识高频；避免 submodule 双提交（§4.4） |
| 7 | CLAUDE.md 责任 | 根 = 项目宪法；`vault/` = 知识库规范 | 开发 vs 编知识两类工作各一份；进子目录自动叠加 |
| 8 | 协议可移植性 | `vault/AGENTS.md` 真相源 + `vault/CLAUDE.md` `@` 导入 | 跨 Claude Code / Codex / openclaw（§9） |
| 9 | **技术栈** | **Path A：Claude Code 即编译器 + Python 薄脚本；`src/` 空** | 编译逻辑由 Claude Code 执行，只需薄胶水；Python stdlib 覆盖 sha256 / 路径 / frontmatter，Windows 原生；符合 Simplicity First |
| 10 | `confidence` 字段 | **保留**，与 `status` 正交（生命周期 vs 认知可靠度） | 非重叠而是正交：`status` 管时间衰退、`confidence` 管证据可靠度；支撑 lint"可信却变旧"规则（附录 A #2） |
| 11 | 类型专属字段 | 锁 §5.2 per-type 表 + `entity-type` 枚举 | 闭合 schema 定义（附录 A #3） |

> 调研与选型推导（含被否方案）见 `docs/design-draft.md`。
>
> **对抗审查增补锁定（v1.1→v1.2）**：执行模型 + session journal（§4.3）、adapter 形态（§4.3）、slug + alias 规则含 alias 冲突前置 `--plan`（§5.4）、topic 双写（§5.5）、hash 契约 card-slug 主键 + 矛盾标注（§6）、lint 两层 + 孤儿 type 豁免 + stale 纯时间驱动（§7）；细节约束 + spec/实施边界见附录 C。

---

## 4. 总体架构

### 4.1 目录结构

```
my-llm-wiki/                              # ── 产品 repo（开发 llm-wiki 工具）
├── CLAUDE.md                             # 【项目开发宪法】构建/测试/开发规范
├── README.md                             # 项目说明（含双仓初始化指引）
├── .gitignore                            # 含 /vault/
├── docs/
│   ├── design-draft.md                   # 调研稿（历史记录）
│   └── superpowers/specs/
│       └── 2026-07-12-llm-wiki-design.md # 本文档（确定性契约）
├── src/                                  # 开发代码（Path A 下保持空，预留给 Path B）
├── tests/                                # 随技术栈而定（Path A 下暂空）
│
└── vault/                                # ── 独立 git repo（产品 repo 忽略之；Obsidian 打开此目录）
    ├── .gitignore                        #   忽略 .search/
    ├── CLAUDE.md                         # 【知识库管理规范】顶部 @AGENTS.md 导入
    ├── AGENTS.md                         # 【编译器协议·真相源】agent 无关，<200 行
    ├── raw/                              #   【原始层】只读，按来源优先级
    │   ├── web/  paper/  code/  chat/  video/   # video 仅占位（命名统一单数）
    ├── wiki/                             #   【编译层】唯一真相源
    │   ├── INDEX.md  log.md  SCHEMA.md
    │   ├── entities/ concepts/ topics/ comparisons/ howtos/ decisions/ sources/ queries/
    ├── .scripts/                         #   Python 薄脚本（compile/lint + adapters）
    │   ├── compile.py  lint.py  config.example
    │   └── adapters/{web,paper,code,chat,video}.md   # video 仅接口契约 stub
    └── .search/                          #   预留：向量/全文索引（gitignored）
        └── UPGRADE.md                    #   Tier 0→3 升级说明
```

> **路径约定**：本文档 §5–§10 中 `raw/` `wiki/` `.scripts/` `.search/` 均**相对 vault 根**（即 `vault/raw/...`）。frontmatter `sources:` 同理。
>
> **运行期文件（vault 根 / `.scripts/` 下，gitignored，非目录树常驻）**：`.compile-manifest.json`（增量编译 manifest，committed，见 §6）、`.scripts/.session/`（session journal，见 §4.3）、`.scripts/.staging/`（原子提交暂存，见附录 C2）、`.scripts/.cache/`（LLM 响应缓存，见 C7）。

### 4.2 数据流

```
raw/<type>/<id>.md  ──[adapter]──→  Markdown（统一入口）
        │
        ▼
   [编译器 Agent]  读 AGENTS.md + SCHEMA.md
        │  - sha256 增量：未变则跳过
        │  - 分析抽取 → 生成 1 主卡 + 更新 5–15 关联卡（标注矛盾）
        │  - 更新 INDEX.md + 追加 log.md
        ▼
   wiki/  （人类经 Obsidian；Agent 经 INDEX.md + 双链）
        │
        ▼ （未来，只读派生）
   .search/  向量/全文索引
```

### 4.3 技术栈（Path A）

- **编译器**：Claude Code 读 `vault/AGENTS.md` 执行编译逻辑——**不写独立编译工具**。
- **薄脚本**：Python（stdlib 优先，零依赖）。`compile.py`（hash 计算 + 待编译清单生成 + 提交）、`lint.py`（结构检查，见 §7）。frontmatter 先用 stdlib 手写极简 YAML 解析；确需时再加 `pyyaml`。
- **适配器形态（锁定，B5）**：`web/paper/code/chat` 四个适配器是 `.scripts/adapters/*.md` **契约文件**（描述输入 → `raw/<type>/<id>.md` 的转换），**由 Claude Code 按契约执行**（Claude Code 原生可读 PDF、抓网页、读代码）；Python 仅做确定性后处理（markdown 清洗 / frontmatter 注入）。video 仅接口契约 stub。**能力边界**：web 不自动抓 JS 渲染页——靠手工剪藏入库 + 后处理清洗（自动抓任意网页属非目标）。**复现性约束（v1.3）**：adapter `.md` 契约须钉死产出结构（标题来源、摘要长度上限、tag 选取规则、frontmatter 必填项），把跨 agent 的 LLM 输出方差框在结构层（精确文本复现仍属 §10 边界的实施细节）。
- **执行模型 / 控制流（锁定，B1；v1.2 加 session journal）**：Claude Code 是入口与编排者，`compile.py` 是其下属工具（而非反过来）：
  ① 用户在 `vault/` 内对 Claude Code 发"编译"；
  ② Claude Code 跑 `python .scripts/compile.py --plan` → 算每 raw 的 `sha256 + adapter_version`（**adapter_version = `adapters/<type>.md` 内容的 sha256**，无需手 bump）、与 manifest 比对输出待编译清单；**同时做 alias 唯一性预检**（§5.4：冲突卡剔除出清单、其余照常）；顺手 `compile.py --sync` 把新出现的 wiki 卡注册进 manifest（origin=manual）；
  ③ Claude Code 按 `AGENTS.md` 逐条 LLM 编译、写卡，**每写/改一张卡即 append 一条到 session journal** `.scripts/.session/<sid>.jsonl`：`{card, action, baseline_content_hash, new_content_hash, raw, tokens, model}`；
  ④ Claude Code 跑 `python .scripts/compile.py --commit <sid>` → 读取该 session journal 作为**变更集**，校验通过后原子更新 manifest + `INDEX.md` + 追加 `log.md`，最后清空 journal（hash/manifest 正本最后写）。
  - **状态交接契约（v1.2 修阻塞 #2）**：`--commit` 不参与编译，**靠 session journal 拿变更集**（不靠 git diff，免卷入人工编辑）；journal 为空则无事可提交；中断后 journal 残留 → 下次 `--plan` 检测到并提示 `--recover`（见附录 C2）。
- **代码落点**：全部在 `vault/.scripts/`。`src/` 在 Path A 下**保持空**（预留给 Path B）。
- **构建/测试/lint 命令**：Path A 下无构建系统；lint 即 `.scripts/lint.py`；测试随手工 ingest 验证（§10 step 4）。

### 4.4 双 repo 结构与初始化

双仓模式：产品代码仓库（根 `my-llm-wiki/`）与知识库仓库（`vault/`）是两个**互相独立**的 git 仓库。

**为什么独立**：知识库（raw + wiki）高频变动、产品代码低频迭代。git submodule 耦合会让每次 vault 提交都回产品 repo bump 指针——对笔记是纯负担。独立 repo + gitignore 让两者各自 commit / push、互不感知。

| 仓库 | 内容 | 远端建议 |
|------|------|----------|
| 产品 repo（根） | `src/` `tests/` `docs/` 根 `CLAUDE.md` `README.md` | 公开或私有均可 |
| vault repo（`vault/`） | `raw/` `wiki/` `.scripts/` `.search/` `vault/CLAUDE.md` `AGENTS.md` | **私有**（个人知识） |

**gitignore**：

- 产品 repo 根 `.gitignore`：`/vault/`（锚定根，避免误伤同名子目录）
- `vault/.gitignore`：`.search/`、`.scripts/.session/`、`.scripts/.staging/`、`.scripts/.cache/`

**初始化**（§10 step 0 执行）：

```bash
# ① 产品 repo
cd my-llm-wiki && git init && echo "/vault/" >> .gitignore
# ② vault 独立 repo
cd vault && git init && printf ".search/\n.scripts/.session/\n.scripts/.staging/\n.scripts/.cache/\n" >> .gitignore
```

**新机器两步 clone**：

```bash
git clone <product-remote> my-llm-wiki
cd my-llm-wiki
git clone <vault-private-remote> vault   # 落在被忽略的 /vault/
```

> Obsidian 直接把 `my-llm-wiki/vault/` 当 vault 根打开；嵌套 `.git` + 外层 gitignore 是标准模式，无副作用。

---

## 5. 分类系统（三轴正交）

### 5.1 三轴模型：type / aliases / tags

三者不是"三种分类方式"，而是三个**不同维度**——结构 / 身份 / 语境，不在同一维度故不打架。

| 机制 | 本质 | 取值 | 物理体现 | 解决的问题 |
|------|------|------|----------|-----------|
| **type** | 卡的**种类**（结构） | 单选、互斥 | 物理子目录 + 模板 | 结构分类 |
| **aliases** | 卡的**其他名字**（身份） | 列表 | 双链名字解析层 | 同概念多命名归一 |
| **tags** | 卡属**哪些语境** | 多值、嵌套命名空间 | 虚拟分类（Obsidian 派生 + topic 物化） | 主题/领域/状态多维归属 |

**为什么必须 type + tags 两轴**：只用目录（单轴）→ 一张卡被迫挤进一个抽屉；只用 tags（单轴）→ 无模板约束。正交两轴 = 结构与语境解耦：一张卡只有一个 type（形状固定），可贴无数 tag（语境丰富）。**aliases 不参与分类**，只让 `[[RAG]]` / `[[ctrag]]` 坍缩到同一张卡。

### 5.2 type — 8 种卡片类型 + per-type 字段契约

通用字段（所有 type）：`id` `type` `title` `summary` `aliases` `tags` `status` `confidence` `created` `updated` `hash`。

> `summary` 是语义摘要唯一源——topic 枢纽页成员定位句从它派生；INDEX 每条内联 summary 服务 Agent 检索入口自包含。长度 ≤60 字符（中英文均按字符计），须概括本卡核心；lint **不查长度阈值**（靠约定，仅查双链 `[[ ]]`）。

| type | 含义 | 落盘目录 | 专属字段 |
|------|------|----------|----------|
| `concept` | 抽象概念/术语/原理/方法 | `concepts/` | — |
| `entity` | 具体实体（人/组织/产品/工具/论文/项目） | `entities/` | `entity-type`（枚举：`person\|org\|product\|tool\|paper\|project\|other`） |
| `source` | 原始文献摘要卡（反向链到 raw） | `sources/` | `sources`（**必填**，指向 raw） |
| `topic` | 主题枢纽页（某 tag 的物理化身，Dataview 维护） | `topics/` | `tag-of`（物化的 tag） |
| `comparison` | 对比分析（X vs Y） | `comparisons/` | `compares`（被对比的 slug 列表） |
| `howto` | 操作指南/教程/最佳实践 | `howtos/` | — |
| `decision` | 决策记录/权衡（ADR 风格） | `decisions/` | `decision-status`（`proposed\|accepted\|rejected\|superseded`，见附录 C4） |
| `query` | FAQ（从反复提问中沉淀） | `queries/` | `question`（FAQ 问题文本） |

> **type ↔ 目录映射（v1.4 显式化）**：上表 type 名为**单数**（`concept`），落盘目录为**复数**（`concepts/`）。实现须维护显式单复数映射表（`type → <复数目录>`）作唯一真相，勿用单数 type 直接当目录名——否则扫卡 / 落盘会 0 命中（实施期曾因此踩坑，见 [`docs/LEARNINGS.md`](../../LEARNINGS.md) L2）。

### 5.3 tags — 语境轴 + 命名规范

**命名规范（锁定）**：

1. 只允许嵌套命名空间（`domain/ai/rag`），**禁止裸 tag**（`rag`）——避免大小写/同义词爆炸。
2. tag 由 lint 巡检近重复（`domain/AI` vs `domain/ai`）。
3. aliases 与 tags 分工：别名 = 卡的其他名字；tag = 卡的归属语境。不混用。
4. 新增 tag 无需审批；lint 定期报告复查合并/拆分。

**种子示例（参考，非预设词表；随用随长）**：`domain/ai` `domain/knowledge-base` `domain/tooling` `status/draft` `status/stable` `status/stale`。预设 domain 词表属实施期决策（附录 A #1）。

### 5.4 aliases — 身份轴

双链解析层。例：`compile-time-rag` 卡 `aliases: [Compile-Time RAG, 编译期RAG, ctrag]` → 任何位置写 `[[ctrag]]` 都链到此卡。

**slug 与 alias 规则（锁定，B2）**：

- **slug 字符集**：`[a-z0-9-]`（kebab-case、纯 ASCII），且**禁用 Windows 保留名**（`con` `prn` `aux` `nul` `com1-9` `lpt1-9` 等）。中文概念用英文 slug，中文名走 `aliases` / `title`。理由：保证 §9 跨 agent / 跨平台（Windows 文件系统、Codex / openclaw）可移植。
- **slug 唯一性**：**全局唯一**（跨所有 type 目录），由"文件名 = id"天然强制；重名 = 文件冲突。
- **卡片改名（slug 变更，v1.3）**：禁止直接重命名文件（断所有 `[[old-slug]]` 双链 + 留 manifest 死条目）。约定：① 新建卡 → 旧卡 `aliases` 加 `old-slug` 兜底 → 删旧卡；或 ② `compile.py --rename <old> <new>`（迁移 manifest 条目 + 全库替换双链 + 旧 slug 入 aliases）。具体落 `compile.py`（§10 step 5）。
- **`[[wikilink]]` 解析**：先精确匹配 slug，再大小写不敏感匹配 aliases；slug 优先级 > alias。
- **alias 唯一性（硬约束）**：同一 alias（**大小写不敏感**，与解析层一致）不得被两张卡声明。检测**前置到 `compile.py --plan`**（编译前扫全库 alias 命名空间）：冲突卡**剔除出本次清单、其余照常编译**，journal/log 标记待人工归一——避免 `[[x]]` 歧义、保住"坍缩到同一张卡"的保证；不阻断整批、不回滚已写卡。

### 5.5 tags 三层物理实现

| 层 | 实现 | 维护成本 |
|----|------|----------|
| ① 逻辑层 | frontmatter `tags: [...]` | 手写一次 |
| ② Obsidian 自动派生 | 标签面板 / 图谱着色 / `tag:#x` 搜索 / Dataview | **零维护** |
| ③ tag 物化为页面 | `topics/<slug>.md` 枢纽页（Dataview 列出该 tag 全部卡） | 一次性建页 |

> **topic 枢纽页双写（锁定，B7）**：Agent（Codex / openclaw）**不渲染 Dataview**，只读静态 markdown。故 topic 页**编译期双写**：① 静态成员卡列表（Agent 可读，每次 compile 重生成）② Dataview 查询块（Obsidian 实时刷新）。Agent 走静态列表、人类走 Dataview。**防漂移（v1.3）**：compile 之间手动改 tag 的卡不进旧静态列表——`lint.py --refresh-topics` 提供轻量刷新（只扫全库 `tags:` frontmatter、重生成静态列表，**不调 LLM、不需 --commit 全流程**），改 tag 后跑一次即可；Agent 查 topic 时亦可现场扫 `tags:` 兜底。

> **topic 枢纽页结构（v1.3 → v1.4 增订，Phase III F1）**：topic 卡含三区——① 静态成员列表（Agent 可读链接，编译期双写，**全量**）② Dataview 动态表（人类扫全貌，`TABLE title, status, confidence`，`WHERE` 排除自身）③ 核心成员卡正文嵌入导读（`![[slug]]` 整篇嵌入，人类精读；agent 编制时按主题重要性**自选若干张、非全量**）。展现层细化，不改变 topic 的定位（tag 物化枢纽），不重开本节设计决策。具体模板见 SCHEMA §6.4（F1 实施时跟进）；结构完整性由 lint `topic_structure` 规则保障（F1 新增，rule 11→12）。

---

## 6. 卡片契约（SCHEMA）

```markdown
---
id: compile-time-rag                    # 稳定 slug，文件名即 id
type: concept                           # concept|entity|source|topic|comparison|howto|decision|query
title: 编译时 RAG
aliases: [Compile-Time RAG, 编译期RAG, ctrag]
tags: [domain/ai/rag, domain/architecture]
# sources: [raw/papers/<id>.md]         # 仅 source 类型必填、反向链到 raw（§5.2）；本卡为 concept，不带
status: stable                          # draft|stable|stale（生命周期）
confidence: high                        # high|medium|low（认知可靠度，与 status 正交）
created: 2026-07-12
updated: 2026-07-12
hash: <sha256-of-raw>                   # 增量编译用
---

# 编译时 RAG

<正文，用 [[llm-wiki]] [[karpathy]] 这类双链互链>

## 相关
- [[runtime-rag]]
```

**`status` 与 `confidence` 双轴（正交，勿合并）**：`status: draft|stable|stale` = 卡片**生命周期**（写到哪步 / 是否过时，时间驱动）；`confidence: high|medium|low` = 内容**认知可靠度**（来源权威性 + 论据支撑，证据驱动）。两者可组合——如 `stable`+`low` = 定稿但内容存疑。`confidence` 由编译器 compile 时赋值，source sha256 变化重编译时重评。

**hash 契约（锁定，B2；v1.2 改 card-slug 主键，修阻塞 #1）**：

- **manifest 结构**：committed `.compile-manifest.json`（vault 根）以 **card slug 为主键**（slug 全局唯一，见 §5.4），**覆盖全库卡**（含手写卡）：

  ```
  { "<slug>": { "type": ..., "origin": "<raw_path>" | "manual",
                "raw_hashes": {"<raw_path>": "<sha256>"},     # 本卡依赖的 raw（manual 卡为 {}）
                "content_hash": "<sha256-of-card-file>",      # 卡文件本身，乐观锁/并发检测
                "adapter_version": "<sha256-of-adapter-md>",  # origin=raw 时记，复现性追溯
                "last_session": "<sid>", "updated": "YYYY-MM-DD" } }
  ```

  设计要点：**手写卡也登记**（origin=manual、raw_hashes={}），故"卡存在但 manifest 无条目"的 lint 规则只对真·未登记/损坏卡触发，**不再误报手写/派生卡**。
- **哈希对象**：raw 侧 = `raw/<type>/<id>.md` 文件字节；卡侧 = 卡文件字节（content_hash）。多源卡 `raw_hashes` 记各源；frontmatter `hash` 字段记主源 hash（可读镜像）。
- **跳过判定**：`--plan` 比对当前 raw 的 `sha256 + adapter_version`（= `adapters/<type>.md` 内容 sha256）与 manifest；**两者皆未变才跳过**（adapter 逻辑升级 → 重编译）。
- **raw 改名/移动**：按 raw content hash 比对，命中则更新路径、不重编译。
- **状态交接**：见 §4.3 session journal（`--commit` 据此更新 manifest 的 content_hash / last_session / updated）。

**矛盾标注（锁定，B4）**：新 source 与既有卡冲突时，在持有较新/对立主张的卡的 frontmatter 写 `conflicts: [{card: <slug>, claim: "...", source: raw/..., note: "..."}]`；lint 暴露未决冲突；可被查询过滤。`conflicts` 为可选字段，无冲突省略。

**双链规则**：用 `[[slug]]`；每张卡 ≥2 出链；**孤儿卡（0 入链）= lint 缺陷**（type-aware，见 §7）。完整模板与各 type 专属字段落盘为 `wiki/SCHEMA.md`（§10 step 1）。

---

## 7. 工作流

- **Ingest（增量编译）**：新文件入 `raw/<type>/`（或经适配器转 Markdown）→ `compile.py --plan` 算 sha256 + adapter 版本 → **未变则跳过** → Claude Code 按 `AGENTS.md` 编译：生成 1 主卡 + 更新关联卡（选卡启发式 + 矛盾标注见 §6 / 附录 C2）→ `compile.py --commit` 原子更新 manifest + `INDEX.md` + 追加 `log.md`。
- **Lint（两层，锁定，B6）**：
  - **`lint.py`（Python，结构层）**：孤儿卡、断链、缺 frontmatter、tag 大小写近重复、hash/manifest **双向**同步（卡存在但 manifest 缺条目 ＋ 反向：manifest 有条目但卡缺失 / type / dir 不符）、`conflicts` 死链（引用了已删卡）、未决 `conflicts`（§6）、**stale**（自 `updated` 起 > 阈值天**一律报告**；`confidence=high` 子集另标"高危复查"——纯时间驱动，与 §6/附录 C3 一致）、confidence 防塌缩统计（C3）、INDEX 规模 Tier 1 预警（C6）。（alias 冲突检测在 `--plan` 前置，见 §5.4。）清单非穷举。以**报告**为主，破坏性自动修需显式开关。
  - **Agent 语义 lint（Claude Code 按 AGENTS.md，周期性）**：术语归一、tag 合并/拆分建议、语义近重复、stale 复查——语义判断超出 Python 字符串能力，必须由 Agent 跑。
  - **孤儿规则（type-aware，锁定）**：`topic` / `source` 两型**豁免**"0 入链 = 孤儿"（topic 靠 tag 覆盖度、source 靠被 concept/entity 反链衡量）；孤儿规则适用于 concept/entity/comparison/howto/decision/query。入链**只计静态 `[[wikilink]]`**——`INDEX.md` 用纯文本罗列（不用双链，免得每卡被计 1 入链使孤儿失效）；Dataview 块不计为静态入链。
- **Query**：Agent 读 `INDEX.md` → 沿 `[[wikilinks]]` 精读（甜点区规模内无需向量）。人类经 Obsidian 多路径查找：按 type（`INDEX.md`）/ 主题（标签面板、`topics/` 枢纽页）/ 关系（图谱 + 反链）/ 关键词（全文搜）/ 标签筛（`tag:#x`）/ 曾用名（aliases 命中）/ Agent 路由。
- **反向操作：归档 / 恢复（v1.6）**：删 raw 后，相关单源卡（`raw_hashes` 所有源失联）由 lint `raw_lost` 报告；人工确认后 `compile.py --archive`（默认 dry-run，`--apply` 执行）归档至 `vault/archive/<type>/<slug>.md`（与 `wiki/` 平级），manifest 标 `archived`/`archived_at`。归档卡移出活跃集（INDEX 排除；lint 链接图与 manifest 反向同步检查均跳过归档卡——归档卡在 `archive/` 不在 `wiki/`，manifest 仍保留 `archived=true` 条目作软删除标记，非 dangling），引用归档卡的活跃卡由 lint `references_archived` 报告。`compile.py --restore <slug>` 可恢复（移回 `wiki/` + 清 `archived`/`archived_at`）。多源卡（部分源失联）只警告、不归档；manual 卡（`raw_hashes={}`）不涉及。

---

## 8. 两个升级接缝（现在不做，预留可插拔）

> 以下均为 §2.2 非目标——**接缝存在 ≠ 现在就插**。

### 8.1 视频摄入（端口 + 适配器）

编译器内核**只读 Markdown**。任何异构来源先由前置适配器转成 `raw/<type>/<id>.md`，内核下游不变（hexagonal architecture）。现建 web / paper / code / chat 四个轻适配器；视频只留**接口契约** `.scripts/adapters/video.md`（输入 URL/文件、输出 `raw/video/<id>.md` = 字幕 + 时间戳 + 元数据、推荐 Whisper / funasr ASR）。日后接入时编译器 / lint / 索引 / Obsidian 一行不改。

### 8.2 向量检索（Tier 0→3 阶梯）

检索层永远**只读** `wiki/`、从不回写。双链导航与向量检索是两个并存的只读视图。

```
Tier 0  纯双链（现在）            Agent 读 INDEX.md → 沿 [[wikilinks]] 精读
Tier 1  路由式（BM25 / SQLite FTS5）  只索引 INDEX.md + log.md，作用 = 路由   ← 触发：INDEX 读不完（~200–300 篇）
Tier 2  全量语义向量              对 wiki/**/*.md 建向量，自然语言召回       ← 触发：明知有卡却翻不到
Tier 3  混合重排（QMD 式）         Tier 2 + RRF + 双链图扩展召回
```

双链 = 高精度（显式策展），向量 = 高召回（补语义盲区）。互补非替代。预留桩：`.search/`（gitignored）+ 稳定 slug + 结构化 frontmatter，**升级时 wiki 一字不改**。

---

## 9. 协议可移植性（AGENTS.md 模式）

**目标**：一套协议，跨 Claude Code / Codex / openclaw / Cursor / VS Code Agent Mode 通用。

```
vault/AGENTS.md     # 【唯一真相源】通用编译器协议，agent 无关，<200 行
vault/CLAUDE.md     # 顶部 @AGENTS.md 导入协议 + 知识库管理规范
```

- `vault/CLAUDE.md` 用 `@AGENTS.md` 导入（Claude Code 支持），无重复、不漂移；即便某 agent 不解析 `@`，正文也指示"去读 AGENTS.md"。
- 根 `CLAUDE.md` 是**另一回事**：产品代码的开发宪法，与 vault 协议无关；Claude Code 进 `vault/` 子目录自动叠加 `vault/CLAUDE.md`。
- 不用软链接（Windows 11 需开发者模式 / 管理员，且部分工具当异常文件）。

**协议正文三条去 Claude 化原则**：

| 原则 | 不要写 | 要写 |
|------|--------|------|
| 主语中性 | "Claude Code 会…" | "**The agent** 会…" |
| 操作通用 | 依赖 Claude 专有 skill | 通用文件读写 + `.scripts/*.py` |
| 能力分层 | 把 MCP 当必需 | 标为可选增强 |

**各 agent 加载情况**：

| Agent | 在 vault/ 内自动读 | 处理 |
|-------|--------|------|
| Claude Code | `vault/CLAUDE.md` | `@AGENTS.md` 导入 ✅ |
| Codex CLI | `vault/AGENTS.md` | 直接命中 ✅ |
| OpenCode / openclaw | `vault/AGENTS.md` | 直接命中 ✅ |
| Cursor | `cursor.rules` / `AGENTS.md`（新版） | 需要时加 `vault/cursor.rules` 指针 |
| VS Code Agent Mode | `vault/AGENTS.md` | 直接命中 ✅ |

---

## 10. 实施路线图 + 实施期决策

**选型结论**：Path A——Claude Code 即编译器，`AGENTS.md` 协议驱动，Obsidian 查看，纯双链起步。

**实施步骤**（另行确认后执行；本次仅落设计文档）：

0. **建双仓**：产品 repo `git init`（`.gitignore` 加 `/vault/`）；`vault/` 内独立 `git init`（`.gitignore` 加 `.search/`）。
1. **定 schema**：写 `vault/wiki/SCHEMA.md`（8 类定义 + 完整 frontmatter 模板 + tags 词表 + 双链 / 孤儿规则）。
2. **写协议与规范**：`vault/AGENTS.md`（agent 无关四段工作流）+ `vault/CLAUDE.md`（`@AGENTS.md` 导入 + 知识库规范）；根 `CLAUDE.md`（项目宪法）。
3. **建骨架**：`vault/` 下建 `wiki/INDEX.md`、`log.md`、`raw/{web,paper,code,chat,video}/`、`wiki/<8 types>/`、`.scripts/{compile.py,lint.py,config.example,adapters/*.md}`、`.search/UPGRADE.md`；根建 `README.md`。
4. **手工吃 3–5 篇**：手动 ingest 几篇典型来源，验证分类顺手、双链自然。
   - **阶段过渡 bootstrap（v1.4 显式化，step4→step5 衔接）**：step4 的手工产物（wiki 卡）未经 manifest。进 step5 前，**必须** `compile.py --sync` 把手工卡注册进 manifest（`origin=manual, raw_hashes={}`），否则 step5 的 `--plan` 会把已编译 raw 全标 `to_compile`（重复编译）、`lint` 会对手工卡报 `manifest_missing_entry` 误报。实施计划 T5e「L4 manifest bootstrap」+「F3 端到端」验收落实此步；经验教训见 [`docs/LEARNINGS.md`](../../LEARNINGS.md) L1。
5. **写脚本**：`vault/.scripts/` Python 增量编译 + lint（stdlib 优先，零依赖）。
6. **挂 Obsidian**：打开 `vault/` 当查看器；装 Dataview 启用 topic 枢纽页。
7. **规模化后**：超 ~200–300 篇（INDEX 读不完）再考虑 Tier 1 检索层（§2.2 触发条件）。

**实施期决策（带触发条件，不算 TBD）**：

| 项 | 触发条件 | 处置 |
|----|----------|------|
| `domain/*` 词表 | 首轮 ingest 完成 | 按实际内容定种子集，遵循 §5.3 命名规范 |
| 成本护栏阈值 | 首次批量 ingest 实测 | 机制已锁（sha256 增量 + 批量缓存）；**硬上限已锁**：单次 compile ≤10 篇 raw（超限拒绝并提示分批）；告警阈值待实测校准 |

**spec / 实施边界（v1.2 声明）**：本 spec 锁定**架构决策 + 关键执行契约**（§3–§9 + 附录 C 的可机器判别约束）。以下属 **AGENTS.md / SCHEMA.md 实施细节**，spec 给约束框、不写死，避免追"无限确定性"：adapter 产物的跨 agent 精确可复现性（§4.3 已限定 Claude Code 执行 + Python 确定性后处理）、`conflicts` 双向写 / 自动清除的具体判据、Agent 语义 lint 的触发周期与阈值、tag 近重复的字符 vs 语义灰区判定。这些在 §10 step 1–2 落地时定，spec 不再扩。

---

## 附录 A：开放问题处置记录（§11 五项收口）

| # | 原 design-draft §11 开放项 | 处置 | 类别 |
|---|---------------------------|------|------|
| 1 | `domain/*` 起步词表 | 不预设词表，锁命名规范（嵌套命名空间）+ 种子示例；首轮 ingest 后定 | 实施期（§10） |
| 2 | `confidence` vs `status` | **保留 `confidence`**，与 `status` 正交（生命周期 vs 认知可靠度）；补语义与维护规则；`vault/CLAUDE.md` 同步补回 | 锁定（§3 #10） |
| 3 | 类型专属字段 | 锁 §5.2 per-type 表 + `entity-type` 枚举 | 锁定（§3 #11） |
| 4 | PandaWiki / Graphify 评估 | **移出**（研究性，非设计决策）；附录 B 调研稿保留一行"未深扒" | 锁定（移出） |
| 5 | 成本护栏阈值 | 锁机制（sha256 增量 + 批量缓存），阈值实测后定 | 实施期（§10） |

---

## 附录 B：调研与决策推导

本文档是收束后的**确定性契约**，不含调研推导。以下内容见 `docs/design-draft.md`（v0.2，历史记录）：

- §1 概念溯源（Karpathy gist / Wasowski Compile-Time RAG）
- §2 开源项目调研对比表（13 个项目）
- §2.2 三家分类方案参考
- §2.3 关键教训
- §2.4 / 附录 A 信息源清单
- PandaWiki / Graphify：未深扒，遇代码图谱场景再评估（§2.2 触发）

---

## 附录 C：待 AGENTS.md / SCHEMA.md 收口的设计约束

> 以下为对抗审查（首轮 B1–B12 + 二轮）发现、**已定性但细节留给 §10 step 1–2（SCHEMA.md / AGENTS.md）落地**的约束框。每条是 step 1–2 必须满足的可机器判别规则，不是 TBD。（B# = 首轮审查 finding 编号；C# = 本附录小节。）

### C1. 核心文件格式（B3）—— SCHEMA.md / AGENTS.md 落地

- `INDEX.md`：按 type 分组；每条目 = `slug + title + status`（+ 可选 confidence/tags）；**每条 INDEX 内联 `summary`：`- slug — title (status) — summary`，纯文本、不含 `[[]]`（避孤儿规则 SCHEMA §10.2），Agent 一行解析、检索入口自包含。**由 `compile.py` 机械重组**（读全库 frontmatter 的 slug/title/status/summary 字段，**不走 LLM**，省 token）；用**纯文本罗列**，不用 `[[ ]]`（见 §7 孤儿规则）。**人工批注守护**：重生成前 `compile.py` 从旧 INDEX 抽取 `<!-- human-notes:start -->…<!-- human-notes:end -->` 标记对内容，重生成后再注回（compile.py 负责，非 LLM）。
- `log.md`：append-only；每条 = `{date, sid, raw_path, sha256, card_ids[], tokens, model}`；**`tokens`/`model` 由 session journal 承载**（Claude Code 编译时写 journal，见 §4.3 step ③；`compile.py --commit` 从 journal 取值落 log，自身不调 LLM）；按 compile session 聚合。**轮转（v1.3）**：log.md 超 1000 行自动归档为 `log-YYYY-MM.md`（compile.py 负责）；Agent 查询走 INDEX.md 不读 log，token 成本可控。
- `SCHEMA.md`：本文档 §5 + §6 内容落盘 + 每型完整模板示例。

### C2. 关联卡选择与编译原子性（B4 / B8）—— AGENTS.md 落地

- **选卡启发式**：候选 = 共享 ≥1 tag / alias 重叠 / 已有反链 / 标题术语重叠；Agent 选 5–15 最相关；更新**仅限**：追加 `## 相关` 链接行 / 用矛盾标注（§6）修正直接冲突事实。硬上限 15（超出记"更多关系见 INDEX"）。
- **编译事务 / FS 原子性**：卡先写暂存 `.scripts/.staging/<slug>.md`，校验通过后逐个 `os.replace` 到目标位，最后写 manifest 正本（manifest 单文件走 write-temp + rename 原子替换）；`hash`/manifest **最后写**。**提交校验（v1.3）**：`--commit` 逐条重算磁盘卡 content_hash，须 == journal 的 `new_content_hash` 且文件存在；不一致（部分写入 / 中途被改 / 缺失）→ 该条标 suspect、跳过提交、报告，**不提交损坏卡**。
- **崩溃恢复**：`compile.py --recover` —— 检测 staging 残留 / 非空 session journal，**按磁盘实际状态 + journal 意图收敛 manifest 到与磁盘一致态**（已落盘卡前进、未落盘卡回退），清理 staging 残留、清空 journal；`lint.py` 亦报"卡存在但 manifest 无条目"（仅对真·未登记卡触发，见 §6）。（v1.6 精确化：窗口 B 旧卡被 `os.replace` 覆盖永久丢失，纯"回滚到上一致态"不可达；"一致态"客观标准 = manifest content_hash == 磁盘卡字节 hash。）
- **并发写（Obsidian ↔ Agent，乐观锁）**：Agent 写卡前比对 baseline `content_hash`（写前重读，变化则**放弃该卡**、journal 标 `skipped:conflict`、本次 commit 不含它、向用户列冲突清单待裁定；不重试、不阻塞整批）。

### C3. 状态机与判据（B9）—— AGENTS.md / SCHEMA.md 落地

- `status` 转换：`draft→stable`（人工或 Agent 复核后）；`stable→stale`（自 `updated` 起 > 阈值天，**纯时间驱动**）；`stale→stable`（review 后重置 `updated`）。
- **stale 阈值来源**：`config.example` 的 `stale_days_default`（默认 90）+ `domain_overrides` 映射（如 `{domain/ai/*: 30, domain/math/*: 365}`）；卡的 `tags` 命中某 override 用其值，否则 fallback `stale_days_default`。override 表初值首轮 ingest 后定（并入 §10 实施期决策）。
- `confidence` 判据表（证据 → 等级）：权威一手 / 学界定论 = high；单一或二手来源 = medium；存疑 / 推测 / 无引用 = low。**非 recompile 触发**：发现撤稿 / 反驳 → 人工或 Agent lint 降级 + 记 `conflicts`。
- **防塌缩**：lint 统计 confidence 分布（**分母 = status=stable 的卡**，排除 draft），若 >80% 为 high 则警告。

### C4. decision 类型状态（B10）—— SCHEMA.md 落地

- `decision` 型加独立字段 `decision-status: proposed|accepted|rejected|superseded`；`status` 仍为生命周期，二者解耦。

### C5. 论文 source vs entity（B11）—— SCHEMA.md 落地

- 一篇论文：若主要作为输入来源 → 一张 `source` 卡；若被多卡引用为实体 → 一张 `entity(entity-type:paper)`；可两张并存。
- **不重复原则（锁定）**：**摘要唯一放 `source` 卡**；`entity` 卡只放一行 `primary-source: [[<source-slug>]]` 反链 + 元数据（作者 / 年份 / venue），**不复制摘要**。链接方向：entity → source（单向，Obsidian 反链自动补另一向）。

### C6. Tier 触发可测量化（B12）—— lint.py 落地

- `lint.py` 测 `INDEX.md` 行数/字数，超阈值（默认 INDEX > 300 行）主动警告"建议评估 Tier 1"，替代主观"读不完"判据。

### C7. 运行细节（次要，C 类）—— SCHEMA.md / 脚本落地

- `updated` bump 规则：正文 / frontmatter 实质变更才 bump；纯 `## 相关` 追加 / lint 自动修不计。
- `config.example` 键：`model` / `api_endpoint`（env）/ `compile_batch_limit`（默认 10）/ `stale_days_default`（90）/ `domain_overrides`（{}，见 C3）。
- 缓存对象：LLM 编译响应缓存（按 raw sha256 + adapter_version 键），存 `.scripts/.cache/`（gitignore）。
- `.search/UPGRADE.md` 大纲：Tier 触发条件复述 + 各 Tier 升级步骤 + 索引产物布局。
- `compile.py` / `lint.py` CLI：`compile.py [--plan|--commit] [path]`、`lint.py [--fix]`；输出走 stdout + 写 log。
- **多 vault 假设**：Path A 假设单 vault；多 vault 时 `AGENTS.md` / 脚本需手工同步或未来抽到 `src/`（§2.2 触发）。
- **批量上限语义对账**：`compile_batch_limit`（默认 10）= 单次 `--commit` 的 raw 上限，超限 `--plan` 退出码非零 + 提示分批（**不自动切**）；session 可跨多个 batch（每 batch 后落 checkpoint 支持续编）。batch = commit 粒度、session = 续编粒度，二者不同。

### C8. 外部依赖前置（B7 关联）—— README 落地

- topic 型与 §5.5 第 ③ 层需 **Obsidian + Dataview 插件**；未装时 lint 提示（topic 页静态列表对 Agent 仍可用，Dataview 仅增强人类视图）。

---

*文档结束。下一步：用户复审本文档 → 确认后进入 §10 实施（双仓初始化起）。*
