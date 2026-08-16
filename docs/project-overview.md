# my-llm-wiki 项目详解

> **编译时 RAG / compile-time RAG 本地知识库**——用 LLM 当「编译器」，把原始文档一次性编译成结构化、双向链接的 Markdown 知识卡片；查询时只读 wiki、不重新检索（区别于运行时向量 RAG）。

本文是一份面向「想深入理解该项目架构并上手使用的技术读者」的完整介绍。先讲核心思想与整体架构，再用五个部分拆解最值得品味的设计亮点——文档分类与类型体系、双向追溯、版本控制与同步、raw 增删改查、质量护栏与自动化，最后给出人类使用手册与仓库上手速查。

## 项目速览

**GitHub**：<https://github.com/jy2382726/my-llm-wiki>（产品 repo：engine 脚本 + 编译协议 + AI 代理 Skill，全部开源。个人知识库 vault 是私有独立仓库、不随 repo 分发——你的知识只属于你。）

**这是什么**：my-llm-wiki 是一套「编译时 RAG」个人知识库方案。让 AI 代理（Claude Code / Codex / openclaw）当「编译器」，把 PDF、网页、Office 文档、飞书导出等原始资料**一次性编译**成结构化、双向链接的 Markdown 知识卡片；此后查询只读卡片网络——零检索、零延迟、结果确定。像翻一本已经替你编好的百科全书，而不是每次提问都让 AI 现场把原文重新检索一遍。

**几个数字**：8 种卡片类型 × 6 种来源类型；23 条结构层 lint 护栏；281 项引擎测试全绿；作者生产库现状——49 篇源文档编译成 92 张互链知识卡、10 个主题枢纽。

**适合谁**：① 用 AI 代理工作、资料越攒越多的人；② 受够了「明明存过却找不到」的个人知识库用户；③ 对「把检索前置到编译期」这一反主流范式好奇的工程师。不需要向量库、不需要数据库——一个文件夹 + git + Obsidian 就是全部基础设施。

> 📷 **截图占位｜图 1：Obsidian 知识图谱全景**（建议兼作公众号头图）
> - 拍什么：主 vault 在 Obsidian 图谱视图下的双链网络——92 张卡彼此连接的知识星系
> - 取景建议：graph filter `-path:raw/` 已隐去 raw 节点；按 card type 分组着色（concepts / entities / topics 各一色），让「概念-实体-枢纽」的聚簇结构一眼可辨
>
> ![图1：Obsidian 知识图谱全景](images/fig1-obsidian-graph.png)

## 目录

1. **项目定位与核心思想** — 编译时 RAG vs 运行时 RAG、设计哲学、适用边界
2. **整体架构** — 双仓结构、Skill/vault 解耦、分层与三真相源、技术栈
3. **设计亮点① 文档分类与类型体系** — 三轴分类、8 card type、6 raw type
4. **设计亮点② 双向追溯：知识卡 ↔ 源文档** — 三层引用、B2 布局、双链与图谱
5. **设计亮点③ 版本控制与文档同步** — manifest 三哈希、乐观锁、协议升级、raw 同步
6. **设计亮点④ raw 增删改查与库管理** — ingest / archive / rename / recover / sync
7. **设计亮点⑤ 质量护栏与自动化** — 编译期双写、lint 23 rule、跨 agent 可移植
8. **人类使用手册** — 5 动词、四条工作流、协议升级、常见排错
9. **仓库结构与上手速查** — 目录树、关键文件指针、三步上手

> 本文档描述 **Phase V（Skill/vault 解耦）之后的当前真相**。根 `README.md` 是 Phase V 之前的设置文档、部分内容已过时；当二者冲突时以本文档为准，当本文档与 `protocol/AGENTS.md` / `protocol/SCHEMA.md` 冲突时，以那两份协议文件为最终裁决。

---

## 第一部分　项目定位与核心思想

### 1.1 一句话定位

**my-llm-wiki 是一个「编译时 RAG / compile-time RAG」本地知识库**：用 LLM 当「编译器」，把原始文档一次性编译成结构化、双向链接的 Markdown 知识卡片；查询时只读 wiki、不重新检索。

这句话拆开有三层含义，分别对应本项目三个最根本的设计取舍：

- **「编译器」**——LLM 的角色被重新定义为一次性加工设备，而非查询期的实时推理引擎。
- **「一次性」**——检索与结构化被前置到编译期，编译成本付一次，后续查询反复复用。
- **「只读 wiki」**——查询期对原始文档零依赖，知识沉淀在卡片网络里，卡片即真相。

查询期做的事只剩一件：沿着 `INDEX.md` 与 `[[wikilinks]]` 读已经编好的卡片。这与主流的「运行时向量 RAG」是两种截然不同的范式，下面先讲清二者的本质分野。

### 1.2 编译时 RAG vs 运行时向量 RAG：检索发生在哪一刻

理解本项目的关键是搞清楚「检索与结构化」这两个动作**在时间轴上被安放到哪里**。运行时 RAG 把它们推迟到查询发生的瞬间，编译时 RAG 则把它们前置到查询发生之前。这是架构层面的根本分野，不是参数调优层面的差异。

| 维度 | 运行时向量 RAG（「解释器」） | 编译时 RAG（「编译器」） |
|------|------------------------------|---------------------------|
| 知识何时组织 | 查询时，每次重新检索 + 注入 | 编译时，一次性组织好 |
| 存储形态 | 向量库里的原始文本 chunk | 语义结构化、互链的 Markdown 卡片 |
| 查询期动作 | embed query → 向量检索 → 拼 prompt → 生成 | 读 `INDEX.md` → 沿 `[[wikilinks]]` 精读卡片 |
| 长循环 Agent 成本 | 每轮迭代重新 embed / 检索，成本随迭代线性增长 | 编译成本付一次，后续查询 token 大幅下降 |
| 结果确定性 | 不确定——同 query 不同召回收敛到不同 chunk | 确定——同一卡片网络、同一组显式链接 |
| 主要失败模式 | 架构性：重复的上下文重发现 | 编译质量与增量维护 |

可以借用编程语言 runtime 的类比来理解：运行时 RAG 像一个**解释器**，每次执行（查询）都要现场重新解析（检索）源码（原文）才能跑；编译时 RAG 像一个**编译器**，先把源码编译成可执行产物（结构化卡片），之后每次运行（查询）只跑产物、不再碰源码。查询从「检索 + 生成」退化为「读静态产物」，这正是「零检索、零延迟、确定性」的由来。

```
                  编译时 RAG 的时间轴
┌──────────────────────────┐    ┌──────────────────────────┐
│      编译期（付一次）      │    │        查询期（永久）      │
│  raw → [LLM 编译] → wiki  │ ─▶ │   读 INDEX → 沿 [[]] 精读  │
│   检索 + 结构化在这里发生  │    │    零检索 / 零延迟 / 确定性  │
└──────────────────────────┘    └──────────────────────────┘

                  运行时 RAG 的时间轴
┌──────────────────────────┐    ┌──────────────────────────┐
│    预处理（建向量索引）    │    │      每次查询（重复付）     │
│  raw → chunk → embedding  │ ─▶ │ embed → 检索 → 拼 prompt  │
│         → 向量库          │    │            → 生成          │
└──────────────────────────┘    │  检索 + 结构化每次重做一遍  │
                                 └──────────────────────────┘
```

注意一个常被混淆的点：编译时 RAG 并非「不用 LLM」，而是**把 LLM 用在了编译期而非查询期**。LLM 的语义理解能力一次消费在「把原文编译成结构化卡片」上，之后这些结构化产物就固化下来，查询时不再需要 LLM 现场推理。

### 1.3 设计哲学：四条地基命题

本项目的所有架构决策都可以回溯到下面四条哲学命题。理解了它们，后续章节看到的 type 分类、hash 契约、双仓结构等设计都不是孤立的约定，而是这些命题的逻辑推论。

#### 1.3.1 LLM 当编译器

LLM 不被用作查询期的「带知识的大脑」，而被用作编译期的「结构化加工设备」。这是对 LLM 能力栈的一次重新定位：让 LLM 干它最擅长的事（理解语义、抽取结构、识别矛盾、生成摘要），不让它干它最不擅长的事（稳定地记住大量事实）。知识被从 LLM 的「权重」里搬到磁盘上的 Markdown 文件里——可审计、可 diff、可纠正。

#### 1.3.2 一次编译，永久查询

编译成本被前置且只付一次。一篇 raw 文档从原始形态被编译成结构化卡片网络后，后续无论查询多少次，都不再重新读原文、重新检索、重新生成。这在经济上意味着编译成本被「摊销」到无限次查询上；在体验上意味着查询响应只受文件读取速度限制。

#### 1.3.3 查询零检索、零延迟

因为知识已经以卡片形态落盘并相互链接，查询期不需要任何检索基础设施（向量库、倒排索引、BM25）介入——读 `INDEX.md` 找入口、沿 `[[wikilinks]]` 精读相关卡即可。本项目把这种起步检索策略称为 **Tier 0（纯双链）**：在甜点区规模（约 100–400 篇源）内，靠 `INDEX.md` + LLM 上下文窗口 + 双链导航就够用，无需向量库。向量检索（Tier 1/2/3）被刻意推迟到「`INDEX.md` 大到 Agent 一次读不完」或「明知有卡却翻不到」时才引入，且永远作为只读派生层存在、不回写 wiki。

#### 1.3.4 输出确定性

同样的卡片网络、同样的显式链接，给出同样的查询路径。这与运行时向量 RAG 的根本差异在于：向量检索的召回受 embedding 模型、chunk 切分、相似度阈值等多个非确定性因素影响，同一 query 不同时刻可能召回不同片段；而编译时 RAG 的「检索」就是沿着人为/编译期已策展好的双链走，路径是显式、稳定、可审计的。卡片之间的 `[[wikilink]]` 是「人工/编译期策展的高精度关系」，而向量召回是「语义近似的高召回关系」——两者互补而非替代，本项目在甜点区内优先选精度。

### 1.4 解决的核心痛点

把上述哲学翻译成具体的痛点覆盖，本项目针对三类典型的「知识获取与组织」顽疾：

**痛点一：大模型的知识截止与事实幻觉。**
直接问 LLM，它的回答受训练数据截止限制，且存在事实幻觉（编造看似合理的细节）。编译时 RAG 把权威原文预先编译成结构化卡片，查询时读到的是「有出处的结构化知识」而非「LLM 凭权重生成的自由文本」。每张 `source` 卡都反向链接到 `raw/` 里的原始文献，每个主张都可追溯到具体出处。

**痛点二：运行时向量检索的不确定性、延迟与成本。**
传统 RAG 每次查询都要 embed → 向量检索 → 拼 prompt → 生成，既有检索延迟，也有反复调用 LLM 的成本，还有召回不确定带来的质量波动。长循环 Agent 尤其受害——每轮迭代重新 embed/检索，成本随迭代线性增长。编译时 RAG 把检索与结构化前置，查询期只剩读卡片，延迟与成本几乎归零，结果可复现。

**痛点三：个人知识的碎片化与难以追溯。**
个人知识通常散落在网页书签、PDF、聊天记录、代码注释里，时间一长就「知道存过但找不到」。本项目给每类来源设立标准化的 `raw/` 落点（6 种 raw type：`web` / `paper` / `code` / `chat` / `doc` / `video`），异构来源经归一化前端（`ingest_front.py`）转成统一 Markdown，再编译成互链卡片网络。原本碎裂的资料被织进一张可双向链接、可图谱可视化（Obsidian graph）的网络，「记得存过」变成「沿链找到」。

### 1.5 代价与适用边界

编译时 RAG 不是银弹。把检索前置到编译期是用一种代价换另一种代价，明确边界才知道何时不该用它。

#### 1.5.1 三项主要代价

| 代价 | 具体含义 | 本项目的应对 |
|------|----------|--------------|
| 编译成本前置 | 编译要调 LLM，每篇 raw 都要付一次加工成本 | sha256 增量编译（未变则跳过）+ 单次 `--commit` ≤10 篇的批量上限（engine 默认 10，vault config 可覆盖） |
| 内容更新需重编 | raw 一改，相关卡片要重新编译才反映新内容 | hash 契约（`content_hash` / `raw_hashes` / `protocol_version`）自动检测漂移；`--plan` 是 raw 同步检测的唯一自动入口，每次编译前算 raw sha256 vs manifest |
| 协议演进需回填 | 卡片契约（SCHEMA）或编译协议（AGENTS）升级后，旧卡按旧协议编译、需重编 | `protocol_version` 字段记录每卡编译时的协议指纹，升级后旧卡被标记为 `protocol_stale`，进入待重编清单 |

#### 1.5.2 适用边界：甜点区与不适合的场景

本项目的设计围绕一个规模假设：**约 100–400 篇源 / 几十万字以内**。这个阈值直接决定了「先纯双链、向量后加」的策略——在这个甜点区内，靠 `INDEX.md` + LLM 上下文窗口 + 双链导航就足够，无需向量库。本项目定位「个人知识库」，正落在甜点区中心。

由此可反推它**不适合**的场景：

- **高频变动数据**：股票行情、实时新闻、监控指标这类数据每时每刻在变，重新编译的成本会压垮「一次编译永久查询」的摊销模型。编译时 RAG 适合「相对稳定、值得结构化沉淀」的知识。
- **纯双链的天花板与超大规模语料**：甜点区并非全程跑在纯双链上。当 `INDEX.md` 大到 Agent 一次读不完（约 200–300 篇）时，纯双链 Tier 0 开始吃力，需引入 Tier 1（BM25 / FTS5 路由式检索，只索引 `INDEX.md` + `log.md`）辅助定位——该层只读 `wiki/`、平滑加入、`wiki/` 一字不改，仍属本范式的优雅扩展，并不离开甜点区。真正不适合的是**远超甜点区的超大规模语料**（数千篇、需全量语义向量 Tier 2/3）：彼时编译成本与「一次编译永久查询」的摊销模型被规模稀释，应转向运行时 RAG 或混合架构。
- **多用户协作**：本项目定位个人 KB，不做多用户 / 协作场景。
- **桌面 GUI 成品**：本项目以 agent（Claude Code / Codex / openclaw / VS Code Agent Mode）为操作主体，不提供独立 GUI；查看层用 Obsidian。

#### 1.5.3 检索层的可插拔预留

值得强调的是，「向量检索后加」不是一句口号，而是被刻意预留的架构接缝。检索层永远只读 `wiki/`、从不回写，双链导航与向量检索是两个并存的只读视图：

```
Tier 0  纯双链（现在）          Agent 读 INDEX.md → 沿 [[wikilinks]] 精读
Tier 1  路由式（BM25 / FTS5）    只索引 INDEX.md + log.md，作用 = 路由
Tier 2  全量语义向量            对 wiki/**/*.md 建向量，自然语言召回
Tier 3  混合重排                Tier 2 + RRF + 双链图扩展召回
```

升级时 `wiki/` 一字不改——稳定 slug + 结构化 frontmatter 是预留的接缝。这种「现在不做但留好口子」的克制，是本项目「Simplicity First」哲学的典型体现：接缝存在 ≠ 现在就插，可插拔是架构保证而非施工许可。

### 1.6 小结：编译时 RAG 的核心权衡

一句话概括本项目的定位与核心思想：

> **把检索与结构化从查询期前置到编译期，用一次性的 LLM 编译成本，换取查询期的零检索、零延迟、确定性与可追溯。**

这个权衡在个人知识库的甜点区（100–400 篇稳定知识）内是最优解：编译成本可承受、查询体验极致、知识网络可审计。越出甜点区（高频变动 / 超大规模 / 多用户协作）时，它的代价会逐步超过收益，那时应转向运行时 RAG 或其他范式。后续章节将展开这套范式是如何在三轴分类、八种卡片类型、四段编译流程、hash 契约与双仓结构中被具体落地的。

## 第二部分　整体架构

my-llm-wiki 的架构由一条主轴贯穿：**把检索与结构化前置到「编译期」**，让查询期只剩只读访问。围绕这条主轴，项目在仓库划分、能力归属、层次切分上都做了若干有意识的取舍。本部分先看仓库与解耦策略，再逐层下钻到数据流、真相源与技术栈。

### 2.1 双仓结构：产品 repo + vault repo

项目从一开始就拆成两个**互相独立**的 git 仓库，而非用 submodule 把二者耦合起来。

| 仓库 | 路径 | 内容定位 | 远端建议 |
|------|------|----------|----------|
| 产品 repo | 仓库根 `my-llm-wiki/` | docs/（设计文档）、根 CLAUDE.md（开发宪法）、README.md、`.claude/skills/llm-wiki/`（KB 管理能力）、`tests/`、`src/`（Path A 保持空） | 公开/私有均可 |
| vault repo | `vault/`（独立 git） | 纯内容：`raw/`（原始层）+ `wiki/`（编译层）+ `archive/`（归档层）+ `.compile-manifest.json`（清单）+ config + `.gitignore` + `.gitattributes` | **私有**（个人知识） |

两者的耦合关系由一行 gitignore 锁定：产品 repo 根 `.gitignore` 含 `/vault/`（锚定根，避免误伤同名子目录）。新机器落地需**两步 clone**：

```bash
git clone <product-remote> my-llm-wiki
cd my-llm-wiki
git clone <vault-private-remote> vault   # 落在被忽略的 /vault/
```

#### 为什么要拆成两个独立仓库

这是项目最早、也最关键的取舍之一。动机来自一个朴素观察：**知识库（raw + wiki）高频变动，产品能力低频迭代**。如果用 git submodule 把 vault 挂在产品 repo 下，每次往 vault 写一条笔记都要回产品 repo bump submodule 指针——对「记笔记」这个高频动作是纯负担，且极易出现双提交遗漏（vault 提交了、产品 repo 忘了 bump，远端状态错乱）。

独立 repo + gitignore 让两者各自 commit / push、**互不感知**：

- vault 作为纯内容，可以一天 commit 十几次笔记，完全不惊动产品 repo；
- 产品 repo 升级 engine / 协议，也不需要在每个 vault 里同步打 tag；
- 两者生命周期解耦，一个 vault 可以同时被多台机器、多个产品 repo 版本操作。

> **注意**：根 `README.md` 的部分描述（双仓表格里仍写 `vault/AGENTS.md`、`vault/.scripts/`、`vault/CLAUDE.md`）是 Phase V 解耦**之前**的旧文案，已过时。当前真相以本部分及下文 Skill/vault 解耦为准。

### 2.2 Skill / vault 解耦（Phase V）

项目经历过一次重要的架构演进：Phase V 之前，KB 管理能力（engine 脚本、协议文档、adapter 桩）散落在 vault 内部（`vault/.scripts/`、`vault/AGENTS.md`）；Phase V 之后，**所有治理能力上移到产品 repo，vault 彻底退化为纯内容**。

#### 切分后的归属

```
产品 repo .claude/skills/llm-wiki/        ── 单一 Skill，承载全部 KB 管理能力
├── SKILL.md                              # 5 动词分发表 + cwd 契约 + 指针
├── engine/                               # 胶水脚本（不调 LLM）
│   ├── compile.py                        # plan/commit/sync + archive/restore/rename/recover + 编排命令（journal-append/append-related/find-related）
│   ├── lint.py                           # 23 条结构层 rule 的机械复验
│   └── ingest_front.py                   # 归一化前端（异构格式 → raw/<type>/<id>.md；--normalize-md 批量 md 归一）
├── protocol/                             # 协议层（跨 agent 通用）
│   ├── AGENTS.md                         # 编译器执行协议（真相源 #1）
│   ├── SCHEMA.md                         # 卡片契约（真相源 #2，8 型完整模板内联于此）
│   └── adapters/                         # 6 种 raw type 各一个 adapter 桩（契约文件，非代码）
│       ├── web.md  paper.md  code.md  chat.md  doc.md  video.md
├── refs/                                 # 5 动词各一份操作手册（bootstrap/ingest/lint/curate/query）
└── templates/                            # 配置模板（config.example，bootstrap 种子）

vault/                                    ── 纯内容，无治理 md
├── raw/  wiki/  archive/
├── .compile-manifest.json                # 运行态清单（真相源 #3）
└── config  .gitignore  .gitattributes
```

Phase V 之后 vault 里**没有** `AGENTS.md`、**没有** `CLAUDE.md`、**没有** `.scripts/`——这三样全部移除。agent 进 vault 子目录操作时，靠的是已加载的 Skill（而非 vault 内的 CLAUDE.md）拿上下文。卡片模板不另存独立文件，而是内联在 `SCHEMA.md §6`（8 型各一份完整 frontmatter + 正文骨架）。

#### 为什么要这样切

三个动机叠加，且都直指可移植性：

1. **协议可移植**。编译器协议的真相源现在固定是 `.claude/skills/llm-wiki/protocol/AGENTS.md`，与具体 agent 无关。同一套协议可以被 Claude Code / Codex / openclaw / VS Code Agent Mode 复用——它们都只是「读 AGENTS.md 的执行体」。
2. **vault 可换**。vault 不再绑死某套工具脚本，任何一个 vault 都能被任意一个装载了该 Skill 的 agent 操作；同一套 Skill 也能操作多个不同的 vault（家庭库、工作库、团队库）。
3. **迁移不断链（铁律）**。Skill 的说明文档（AGENTS/SCHEMA/adapters/refs/templates/SKILL）**禁止引用项目 docs**（specs / plans / LEARNINGS 等内部记号）——内容必须内联自闭环。这样把 Skill 目录单独拷出来贴到另一个项目，所有指针仍然有效，不会出现「spec §x.x」指向一个不存在的文档。

#### 5 动词与 cwd 硬约束

Skill 的对外接口是 SKILL.md 里的 **5 个动词**，每个动词映射到一组 engine 调用：

| 动词 | 用途 | 调 engine |
|------|------|-----------|
| `bootstrap <new-path>` | 新建空 vault | `compile.py --bootstrap` |
| `ingest <vault>` | 吃新源/改源（四段编译） | `ingest_front.py` → `compile.py --plan` → agent 编卡 → journal → `compile.py --commit <sid>` |
| `lint <vault>` | 体检（含 `protocol_stale` 待重编清单） | `lint.py <vault>` |
| `curate <vault>` | 归档/恢复/改名/崩溃恢复/手工卡入册 | `compile.py --archive/--restore/--rename/--recover/--sync` |
| `query <vault>` | 只读检索（沿 INDEX + 双链） | 只读 `wiki/INDEX.md`，不调 engine |

这 5 个动词都受一条**硬约束**统辖：所有 engine 调用的 cwd 必须 = 产品 repo 根，**绝不 cd 进 vault**；vault 由位置参数传入。原因是 engine 内部大量依赖 cwd 相对路径定位 Skill 资源，并通过 `git -C <vault>` 操作 vault；一旦 cd 进 vault，这些相对路径与 git 调用会同时失效。这条约束把「在哪发命令」从隐式约定提升为显式契约。

### 2.3 分层架构与数据流

从原始文档到可查询知识，系统按职责切成五层，每层职责单一、层间契约清晰。

#### 五层职责

| 层 | 物理位置 | 职责 | 谁写 |
|----|----------|------|------|
| 原始层 | `vault/raw/<type>/` | 只吃 Markdown，异构来源经归一化前端转入 | ingest_front + agent 编排 |
| 胶水层 | `.claude/skills/llm-wiki/engine/` | hash 计算、清单生成、原子提交、结构复验；不调 LLM | engine 脚本 |
| 协议层 | `.claude/skills/llm-wiki/protocol/` | AGENTS（怎么编）+ SCHEMA（编成什么样）+ adapters（raw 怎么来） | 人工维护 |
| 编译层 | `vault/wiki/<type>/` | 结构化、互链的卡片；唯一真相源 | agent 按 AGENTS/SCHEMA 生成 |
| 检索层 | `wiki/INDEX.md` + 双链 | 只读导航；零检索、零延迟 | compile 机械重组 INDEX |

#### 数据流图

```
  异构来源（pdf / office / 图片 / 网页 / md）
      │
      │  ingest_front.py 归一化前端
      │    ├─ PDF / 图片 ─────► MinerU 精准解析 API（curl_cffi）
      │    ├─ Office / 文本 ──► markitdown（subprocess）
      │    └─ md ─────────────► 拷贝
      ▼
  raw/<type>/<id>.md            原始层（只 Markdown；编译器内核永不改 raw）
      │                         布局：带图时 raw/<type>/<id>/{index.md, images/}（图链裸 images/<file>），
      │                               无图时扁平 raw/<type>/<id>.md
      │
      │  compile.py --plan ← 算 sha256 + adapter_version，对比 manifest 出待编译清单
      │                      （铁律：编译前必先 plan，不可跳过直接编卡）
      ▼
  ┌──────────────────────────────────────────────────────────────────┐
  │  编译器 agent（读 protocol/AGENTS.md + protocol/SCHEMA.md）        │
  │    ① 读 SCHEMA + 接 raw + --plan 出清单                            │
  │    ② 编卡（第 0 步 --find-related 出候选；a 主卡 / b 分层建模 /     │
  │       c 网络融入 / d 反链走 --append-related）→ 写 .staging/        │
  │    ③ 每卡调 --journal-append 记 journal（hash 由 engine 算）        │
  │    ④ compile.py --commit <sid>：                                   │
  │       提交校验（重算 content_hash == journal 且文件存在）            │
      │       → os.replace 落盘 wiki/ → 原子更新 manifest              │
  │         → 重组 INDEX + 追加 log + 清空 journal（manifest 最后写）   │
  └──────────────────────────────────────────────────────────────────┘
      │
      ▼
  wiki/<type>/*.md              编译层（唯一真相源，人类 + agent 共享）
      │
      │  compile 机械重组（读全库 frontmatter，不调 LLM，省 token）
      ▼
  wiki/INDEX.md + 双链（[[...]]）   检索层（Tier 0：只读，零检索零延迟）
      │
      ▼ （未来，只读派生，当前非目标）
  向量 / 全文索引
```

图中有几条值得点明的洞察：

- **编译器即 agent 本身**，不是独立工具。agent 读 `AGENTS.md` 执行编译逻辑，engine 脚本只是它的「下属工具」做确定性后处理（hash、原子提交、结构复验）。控制流方向是 agent → engine，不是反过来。
- **状态交接走 session journal，不走 git diff**。每写/改一张卡 append 一条到 `.session/<sid>.jsonl`，`--commit` 把 journal 当变更集。这避免了把人工编辑卷入提交流程——只有 journal 里记录的变更才会被提交。
- **INDEX 由 compile 机械重组**，读全库 frontmatter 拼装，不走 LLM。这是为省 token 刻意设计的：重组索引是高频操作（每次提交都触发），若每次都调 LLM 会迅速放大成本。

### 2.4 三大真相源与权威边界

系统有三个「真相源」，各自权威边界严格不重叠。理解这三者的分工，几乎等于理解了整个系统的契约面。

| 真相源 | 路径 | 权威域 | 谁读 | 谁写 |
|--------|------|--------|------|------|
| **AGENTS.md** | `protocol/AGENTS.md` | **怎么编**——编译器执行协议（编译四段、选卡启发式、confidence 标注、去 Claude 化原则） | 编译器 agent | 人工维护 |
| **SCHEMA.md** | `protocol/SCHEMA.md` | **编成什么样**——卡片契约（8 种 type、三轴分类、各型专属字段、frontmatter 字段序、slug 规则） | 编译器 agent + lint.py | 人工维护 |
| **.compile-manifest.json** | `vault/.compile-manifest.json` | **当前是什么**——运行态清单（全库卡的主键索引、各卡 hash 快照、归档标记） | compile.py + lint.py | engine 机械维护 |

三者的分工逻辑可以这样概括：AGENTS/SCHEMA 是**规范性**的（规定应该怎样），manifest 是**描述性**的（记录当前怎样）。当 AGENTS 或 SCHEMA 改了，存量卡会和新协议「对不上」，manifest 里记录的 `protocol_version` 就会过期——lint 把这些卡标为 `protocol_stale`，等下次 ingest 重编后刷新指纹、掉出待重编清单。这是一个**协议演进 → 清单检测 → 增量重编**的闭环，靠三个真相源协作完成。

#### manifest 的条目结构

manifest 以 card slug 为主键，覆盖**全库卡**（含手写卡）。每条字段（节选）：

| 字段 | 语义 |
|------|------|
| `type` / `origin` | 卡类型 / 来源（raw_path 或 manual） |
| `raw_hashes` | 卡依赖的 raw 到 sha256 的映射；manual 卡为 `{}` |
| `content_hash` | 卡文件 sha256（行尾归一 CRLF→LF）——卡内容指纹 + 写前乐观锁 |
| `adapter_version` | 对应 raw type 的 `adapters/<raw-type>.md` 内容 sha256，仅 `origin=raw` 时记 |
| `protocol_version` | `sha256(AGENTS.md + SCHEMA.md)`（行尾归一）——协议升级后旧卡落 stale |
| `last_session` / `updated` | 最后提交 session / 更新时间戳 |
| `archived` / `archived_at` | 归档标记（默认 false / null） |

这三个哈希字段（content_hash / raw_hashes / protocol_version）构成版本控制的支柱，分别检测「卡内容变了」「依赖的 raw 变了」「编译时的协议变了」三类漂移。

> **machine 真相 vs 人类镜像**：版本控制的真正锚点是 manifest 里这三个哈希字段，由 compile/lint 机械读写、机械校验。卡 frontmatter 里另有一个 `hash` 字段，但它是**人类可读镜像、compile/lint 不校验**（非必填）——raw 的真相应看 manifest 的 `raw_hashes`，而非 frontmatter `hash`。把「该校验的」与「给人看的」分开，是这套契约不漂移的关键。

### 2.5 技术栈与依赖边界

技术栈选型遵循一条主线：**确定性优先，依赖最小化**。能用 stdlib 解决的绝不引第三方，必须引的（PDF/Office 解析）隔离在单一前端脚本里。

#### 依赖分层

| 层 | 依赖 | 说明 |
|----|------|------|
| `compile.py` / `lint.py` | **基本零第三方 import** | 纯 Python stdlib（hashlib / json / pathlib / argparse 等）。frontmatter 解析手写极简 YAML，确需时才考虑 pyyaml |
| `ingest_front.py` | `curl_cffi`（仅 MinerU 路径） | 走 MinerU 精准解析 API（POST 申请 → GET 轮询 → CDN zip 下载）；本机 Windows OpenSSL 与 CDN 的 TLS 栈级不兼容，无纯 stdlib/requests 解 |
| `ingest_front.py` | `markitdown`（经 subprocess CLI） | Office / 文本类文档转 Markdown，**subprocess 调用而非 import**，隔离依赖 |
| OSS 上传（MinerU Step 2 PUT） | `urllib`（空 Content-Type 例外） | curl_cffi 的 PUT+data 会强制 octet-stream 破坏 OSS 空 CT 签名，此步退回 stdlib（CDN 是 Step 4 的 zip 下载端，非上传） |

这个分层的关键判断是：**compile/lint 是核心控制流，必须保持零依赖**——它们要在任何 Python 环境直接跑、随 Skill 拷贝即可迁移；而 ingest_front 是「前端」，依赖复杂度天然集中在此一处，且其产物（raw Markdown）一旦生成即与依赖解耦——下游 compile/lint 永远只读 Markdown。

#### 适配器即契约文件

6 种 raw type（web / paper / code / chat / doc / video）各对应一个 adapter 桩 `protocol/adapters/<type>.md`。这些 adapter **不是代码，是契约文件**——描述「输入 → `raw/<type>/<id>.md`」的转换约定（标题来源、摘要长度上限、tag 选取规则、frontmatter 必填项），由 agent 按契约执行，Python 只做确定性后处理（markdown 清洗 / frontmatter 注入）。

把 adapter 写成契约文件而非代码，是为了把**跨 agent 的 LLM 输出方差框在结构层**：不同 agent 编同一篇 raw，文本可能不同，但结构（frontmatter 字段、标题层级）必须一致。这种「结构确定、文本自由」的约束，是编译时 RAG 复现性的根基。

#### raw type vs card type：两层概念

容易混淆但本质不同：

- **raw type**（6 种，封闭集，定义「来源形态」）：web / paper / code / chat / doc（兼任本地办公文档主类 + 通用兜底）/ video。决定 raw 文件落在 `raw/` 的哪个子目录。
- **card type**（8 种，闭合集，定义「知识形态」）：concept / entity / source / topic / comparison / howto / decision / query。决定编译产物落在 `wiki/` 的哪个子目录，1:1 映射 `wiki/` 子目录。

两者是正交的：同一篇 raw 可以编译出多种 type 的卡（一篇论文 raw → 一张 source 卡 + 若干 concept 卡 + 一张 comparison 卡）。

#### 编译器即 agent，无独立编译工具

这是项目最反直觉的设计点之一。传统编译器是一个独立程序（gcc、tsc）；而这里的「编译器」就是 agent 本身——它读 `AGENTS.md` 执行编译逻辑。这意味着：

- 没有可执行的 `compile` 二进制；编译的「智能」部分（理解文档、抽取概念、建立链接）由 agent 完成，engine 脚本只做无智能的胶水（hash、提交、复验）。
- 协议升级 = 改 `AGENTS.md` / `SCHEMA.md` 文本，不需要重新发版任何二进制。
- 跨 agent 兼容性靠协议文本的通用表述保证（AGENTS §0 的「去 Claude 化三原则」：主语中性、操作通用、能力分层），任何能读 Markdown、能读写文件的 agent 都能当编译器。

> **去 Claude 化三原则**（节选自 AGENTS §0）：① 主语中性（写 "the agent" 不写 "Claude Code"）；② 操作通用（用通用文件读写 + engine 脚本，不依赖某 agent 专有工具）；③ 能力分层（MCP 等增强能力标可选，不作为基线依赖）。这三条是协议可移植的文本层保证。

#### INDEX 机械重组省 token

`wiki/INDEX.md` 是检索层的入口，由 `compile.py` 在每次 `--commit` 后**机械重组**：读全库 frontmatter，按 type 分组、内联每张卡的 `summary`，拼装成一份可被 agent 一次读完的全库目录。

这个动作**故意不走 LLM**——重组索引是高频操作（每次提交都触发），若调 LLM 会迅速放大成本。把索引拼装降级为「读 frontmatter + 拼字符串」的纯机械操作，是「编译成本付一次、查询零检索」理念的具体兑现：agent 查询时只需读 INDEX 沿双链导航，不重新检索、不重新推导。

### 2.6 架构小结

回看本部分的五条主线，它们其实都在服务同一个目标——**让知识在编译期一次成型、查询期零成本**：

1. **双仓独立**让知识库高频变动不绑死产品迭代节奏；
2. **Skill/vault 解耦**让协议可移植、vault 可换、Skill 可独立迁移；
3. **五层 + 三真相源**把规范性（AGENTS/SCHEMA）与描述性（manifest）切开，让协议演进可检测、可增量重编；
4. **依赖最小化**把核心控制流（compile/lint）钉死在 stdlib，复杂依赖隔离在前端；
5. **编译器即 agent**让「编译器」从二进制变成协议文本，跨 agent 通用、随文本升级。

这些取舍的共同代价是：把运行时 RAG 的「查询时再算」前置成了编译期的智能劳动。下一部分将进入编译流水线本身，看这套「编译」具体是怎么跑的。

## 第三部分　设计亮点①　文档分类与类型体系

> 「一张卡只有一个形状，却能贴无数个标签。」这是 my-llm-wiki 类型体系的核心洞察。本部分拆解它如何用三轴分类把「结构」「身份」「语境」三个维度解耦，以及为何这种解耦让知识库既保持机械可验、又容纳语义丰盈。

### 3.1 三轴分类：为什么三个维度不打架

很多知识库系统会被一个老问题折磨：分类标准到底用「文档类型」还是「主题标签」？选其一总觉得别扭——按目录分，一张卡被强行塞进一个抽屉，跨主题的卡无处安放；全用标签，又失去了模板约束，结构散乱。

my-llm-wiki 的解法不是「二选一」，而是承认这是**三个不同的维度**，并给每个维度独立机制。SCHEMA §1 用一张表把它定死：

| 机制 | 本质 | 取值 | 物理体现 | 解决的问题 |
|------|------|------|----------|-----------|
| **type** | 卡的**种类**（结构） | 单选、互斥 | 物理子目录 + 模板 | 结构分类 |
| **aliases** | 卡的**其他名字**（身份） | 列表 | 双链名字解析层 | 同概念多命名归一 |
| **tags** | 卡属**哪些语境** | 多值、嵌套命名空间 | 虚拟分类（Obsidian 派生 + topic 物化） | 主题 / 领域 / 状态多维归属 |

三者的关键差异在「维度」而非「粒度」：

- **type** 回答「这张卡**是什么形状**」——它是概念定义？原始文献摘要？还是决策记录？形状决定模板、专属字段、落盘子目录，一张卡只能有一个 type，互斥。
- **tags** 回答「这张卡**属于哪些语境**」——它可以同时是 AI 领域、RAG 子领域、检索相关、架构类。语境是多对多的，一张卡可贴任意多个 tag。
- **aliases** 不参与分类，只解决「同一张卡被叫了多个名字」的归一问题。

SCHEMA §1 用一句话点破了设计的取舍动机：

> 只用目录（单轴）→ 一张卡被迫挤进一个抽屉；只用 tags（单轴）→ 无模板约束。正交两轴 = 结构与语境解耦：一张卡只有一个 type（形状固定），可贴无数 tag（语境丰富）。

这就是「结构与语境解耦」——**type 锁死形状，tag 释放语境**。下一节看 type 如何锁死形状，再下下节看 tag 如何释放语境。

### 3.2 8 种 card type：结构层的闭合集

card type 是结构维度的全部。SCHEMA §2 把它锁定为 **8 种闭合集**——「闭合」意味着集合之外不存在其他值，新增 type 必须用户显式批准（这是项目的「越界守则」之一）。闭合集带来两个直接收益：引擎可机械校验 type 字段必须是这 8 个之一（compile 据此决定卡落盘到哪个子目录），读者扫一眼 frontmatter 就知道这张卡的骨架长什么样。

更重要的是 1:1 物理子目录映射。每种 type 对应 `wiki/` 下唯一一个子目录，**文件落盘位置由 type 唯一决定**：

```
wiki/
├── concepts/       ← concept
├── entities/       ← entity
├── sources/        ← source
├── topics/         ← topic
├── comparisons/    ← comparison
├── howtos/         ← howto
├── decisions/      ← decision
└── queries/        ← query
```

这意味着「看路径即知 type、看 type 即知路径」——双向可推。文件系统天然成了 type 的索引，无需任何额外查找表。

完整体系如下表（专属字段列是每型区别于其他型的唯一标识）：

| type | 含义 | 落盘目录 | 专属字段 |
|------|------|----------|----------|
| `concept` | 抽象概念 / 术语 / 原理 / 方法 | `wiki/concepts/` | — |
| `entity` | 具体实体（人 / 组织 / 产品 / 工具 / 基准 / 论文 / 项目） | `wiki/entities/` | `entity-type`（枚举：`person\|org\|product\|tool\|benchmark\|paper\|project\|other`） |
| `source` | 原始文献摘要卡（反向链到 raw） | `wiki/sources/` | `sources`（**必填**，指向 raw） |
| `topic` | 主题枢纽页（某 tag 的物理化身，Dataview 维护） | `wiki/topics/` | `tag-of`（物化的 tag） |
| `comparison` | 对比分析（X vs Y） | `wiki/comparisons/` | `compares`（被对比的 slug 列表） |
| `howto` | 操作指南 / 教程 / 最佳实践 | `wiki/howtos/` | — |
| `decision` | 决策记录 / 权衡（ADR 风格） | `wiki/decisions/` | `decision-status`（`proposed\|accepted\|rejected\|superseded`） |
| `query` | FAQ（从反复提问中沉淀） | `wiki/queries/` | `question`（FAQ 问题文本） |

阅读这张表的几个洞察：

**专属字段是 type 的「语义指纹」。** `concept` 和 `howto` 没有专属字段——它们靠正文骨架（concept 是定义+原理，howto 是步骤）和落盘位置区分；其余 6 型各有专属字段锚定身份。例如看到 `entity-type: paper` 就知道这是一张「论文实体卡」（区别于「论文摘要卡」source，二者分工见 SCHEMA §15）；看到 `decision-status: accepted` 就知道这是已拍板的决策。

**`source` 是连接 raw 与 wiki 的桥。** 它是唯一一个专属字段带「必填」约束的 type——`sources` 必须指向 `raw/` 下的原始文献。每篇入库文献至少产一张 source 卡，这是「raw → wiki」编译的默认出口（详见 adapters/web.md 的转换契约）。

**`topic` 是 tag 的物理化身。** 它的专属字段 `tag-of` 记录「本卡是哪个 tag 的枢纽页」，把一个虚拟的 tag 语境物化成一张可读、可编辑、可被双链的实体卡。这是 tag 维度（语境）反哺 type 维度（结构）的设计——下一节详述。

**通用字段层。** 除专属字段外，所有 type 共享一组通用必填字段（§5 模板锁定，共 10 个）：`id` `type` `title` `summary` `aliases` `tags` `status` `confidence` `created` `updated`（`hash` 为非必填的人类可读镜像，compile/lint 不校验，raw 真相见 manifest `raw_hashes`）。无论形状如何，每张卡的身份、摘要、生命周期、认知可靠度都用同一套字段记录——这让引擎可以写出对所有 type 通用的校验逻辑（如 orphan 检测、status 状态机），无需为每型单独实现。

### 3.3 6 种 raw type：来源形态的另一层

理解了 card type（8 种，知识形态层），还要理解 raw type（6 种，来源形态层）。这是初学者最容易混淆的两层，SCHEMA §2.5 开篇就强调：

> raw type 与 card type 是**两层**——raw type 定来源形态，card type 定知识形态。

raw type 是 `raw/` 路径的首段（`raw/<type>/...`），描述**原始素材是怎么来的**；card type 是编译产物的**知识形态**。二者是 N:M 关系，不存在固定映射：一份 `doc` 类 raw 可能编成 `source` 卡（文献摘要），也可能拆出几张 `concept` 卡（提炼通用概念）；一份 `code` 类 raw 可能产 `source` 卡，也可能产 `howto` 卡（操作指南）。编成什么 card type 由 agent 按内容性质自主判断。

raw type 同样是**固定 6 类封闭集**，`doc` 兼任本地办公文档主类与通用兜底：

| raw type | 覆盖 | adapter 桩 |
|---|---|---|
| `web` | 网页 / 博客 / 在线文章 | `adapters/web.md` |
| `paper` | 学术论文 / 研究报告 | `adapters/paper.md` |
| `code` | 代码仓库 / 技术文档 / README | `adapters/code.md` |
| `chat` | 对话 / 讨论 / QA | `adapters/chat.md` |
| `doc` | Word / Excel / PPT / PDF 报告 / 本地笔记 + **通用兜底** | `adapters/doc.md` |
| `video` | 视频 / 音频转录（占位，非目标） | `adapters/video.md` |

两层 type 的设计动机在于**关注点分离**：

- **raw type 关心「怎么归一化」**——每种来源形态对应一个 adapter 桩（如 `adapters/web.md` 定义了网页抓取的清洗规则、frontmatter 注入契约），ingest_front.py 据此把异构格式（PDF / Office / 图片 / 网页）统一转成 `raw/<type>/<id>.md`。adapter 的 sha256 记入 manifest 的 `adapter_version`，adapter 逻辑升级会触发重编。
- **card type 关心「怎么结构化」**——agent 按 AGENTS.md 的编译协议，把 raw 内容组织成 8 种形状之一的知识卡。

封闭集还有一道护栏：lint 的 `raw_type_unknown` 规则——raw 路径首段不在上表 6 类内即 warning。这道护栏专门兜住「归一化前端误造第 7 个 type」的情况，把封闭性从文档约定升级为机械校验。

adapters/web.md 给出了 adapter 桩的一个完整范例，它定义的不是「怎么抓网页」的执行细节（那留给 agent 自主选择工具），而是「抓完之后产出必须长成什么样」的**结构契约**：

```text
URL / HTML 剪存
   │  ① the agent 抓取 / 解析（按本契约）
   ▼
raw/web/<id>.md          # 中间产物：清洗后 markdown + 来源元数据 frontmatter
   │  ② 编译器（the agent 按 AGENTS.md）编成 wiki 卡
   ▼
wiki/sources/<id>.md     # 最终产物：source 型卡
```

注意契约里明确区分了两种「源」信息：frontmatter `sources: [raw/web/<id>.md]` 是**内部 raw 路径**（机器读：hash 比对 / manifest 追溯），正文 `## 原文链接` 下的 URL 是**外部原文链接**（人类读：溯源源网页）。二者职责不同、绝不混用。

### 3.4 tags：嵌套命名空间与「随用随长」

tags 是语境维度，也是三轴中最自由的一轴——但自由不等于放任。SCHEMA §3 给它立了四条规矩，第一条最关键：

> **只允许嵌套命名空间**（`domain/ai/rag`），**禁止裸 tag**（`rag`）——避免大小写 / 同义词爆炸。

为什么禁裸 tag？这是踩过坑后的工程克制。裸 tag 看似轻便，实际会迅速爆炸：

- **大小写爆炸**：`RAG` / `rag` / `Rag` 是三个不同的 tag，Obsidian 不会自动归并。
- **同义词爆炸**：`llm` / `large-language-model` / `大语言模型` 是同一概念，却散成三堆。
- **层级缺失**：`rag` 和 `retrieval` 谁包含谁？裸 tag 无法表达。

嵌套命名空间一次性解决这三个问题。`domain/ai/rag` 用 `/` 显式分层，大小写归 lint 巡检（`domain/AI` vs `domain/ai` 会被标为近重复），层级关系内嵌在路径里（`domain/ai/rag` 自然隶属于 `domain/ai`）。topic 卡的 `tag-of` 反查会自动包含子 tag——这正是 topic 能「聚合该 tag 下全部成员卡」的机制基础。

tags 的另一条隐形规矩是**不预设词表、随用随长**。SCHEMA §3 给出的种子示例（`domain/ai` `domain/knowledge-base` `domain/tooling` …）以及首轮 ingest 后产出的 domain 词表（`domain/ai/{embedding,llm,nlp,rag,reranking,retrieval,search}` 等）都明确标注「参考，非预设词表；随用随长」。新增 tag 无需审批，由 lint 定期报告复查合并 / 拆分。这是一种「先自由生长、再周期收敛」的策略，避免了预先分类法永远赶不上知识演化的窘境。

最后，SCHEMA §3 还钉死了 tags 与 aliases 的分工边界：**别名 = 卡的其他名字；tag = 卡的归属语境，不混用。** 一张 Karpathy 卡可以有 alias「卡帕西」（同一实体的别名），也可以有 tag `domain/people`（它属于「人物」这个语境），但 alias 不能当 tag 用、反之亦然。分工清晰，才不会互相侵蚀。

### 3.5 slug：跨平台可移植的文件名即 id

slug 是每张卡的唯一标识，也是文件名（文件名即 id 是天然的全局唯一约束）。SCHEMA §4.1 对它的字符集立了三道硬规矩：

- **字符集 `[a-z0-9-]`**（kebab-case、纯 ASCII）。中文概念用英文 slug，中文名走 `aliases` / `title`。
- **禁用 Windows 保留名**：`con` `prn` `aux` `nul` `com1`–`com9` `lpt1`–`lpt9` 等。
- **全局唯一**：slug 跨**所有** type 目录唯一；重名 = 文件冲突。

为什么对 slug 这么讲究？根因在「跨 agent / 跨平台可移植」。my-llm-wiki 的协议刻意去 Claude 化（AGENTS §0），目标是跨 Claude Code / Codex / openclaw / VS Code Agent Mode 通用，并且 vault 本身就是一个可被 Obsidian 直接打开的文件夹。这意味着 slug 必须在任何文件系统、任何 agent 工具链下都安全：

- **纯 ASCII + kebab-case** 规避了 Unicode 文件名在不同 OS、不同 git 配置下的编码漂移（Windows 默认 GBK、Linux UTF-8、跨平台 checkout 可能产生不同的字节序列）。
- **禁 Windows 保留名** 是因为 `con.md` 这类名字在 Windows 上根本无法作为文件创建——一旦有人用 Mac/Linux 建了这样的卡，Windows 用户 clone 后直接损坏。
- **全局唯一** 分两层落地：同一 type 子目录内，文件系统天然阻止同名文件（一个目录下不能有两个同名 `.md`）；跨 type 的全局唯一则由 manifest 以 slug 为唯一主键锚定（重复 slug 在 manifest 层暴露冲突）。这样「id 唯一性」这种本该由数据库保证的不变量，被下放到文件系统 + manifest 双层免费实现，无需额外索引。

slug 变更（卡片改名）也被严格管控。SCHEMA §4.2 禁止直接重命名文件——那会断掉所有 `[[old-slug]]` 双链、留下 manifest 死条目。改名必须走两条路径之一：手工（新建卡 → 旧卡 aliases 加 old-slug 兜底 → 删旧卡），或脚本 `compile.py --rename <old> <new>`（迁移 manifest 条目 + 全库替换双链 + 旧 slug 入 aliases）。后者的「旧 slug 入 aliases」是关键——改名后旧的 `[[old-slug]]` 链接仍能通过 alias 解析坍缩到新卡，不产生断链。

### 3.6 aliases：身份归一与坍缩解析序

aliases 解决「同一张卡被叫了多个名字」的问题。它的核心价值是一个**坍缩保证**：`[[RAG]]`、`[[ctrag]]`、`[[Compile-Time RAG]]` 这些不同的写法，都应该解析到同一张卡。

坍缩靠的是 SCHEMA §4.3 钉死的**两步解析序**：

> 先精确匹配 slug，再大小写不敏感匹配 aliases；slug 优先级 > alias。

也就是说，当引擎（或 Obsidian）看到 `[[RAG]]` 时，先去全库找有没有 slug 恰好等于 `RAG`（大小写敏感）的卡；找不到，再去 aliases 里大小写不敏感地找 `rag`。slug 永远赢——这保证了一张卡的正名不会被别名「夺舍」。

为了保住坍缩保证，SCHEMA §4.4 立了一条硬约束：**同一 alias（大小写不敏感）不得被两张卡声明。** 检测被前置到 `compile.py --plan`（编译前扫全库 alias 命名空间），冲突卡被剔除出本次编译清单、其余照常编译，journal / log 标记待人工归一。注意这里的处理策略很克制——**不阻断整批、不回滚已写卡**。alias 冲突是命名卫生问题，不该因为一张卡的命名冲突让整批编译白干。

aliases 不参与分类（§3.1 已强调），它只活在双链名字解析层。但它和 slug 配合，构成了一个轻量的「身份系统」：slug 是正名（稳定、唯一、不可变除非走改名流程），aliases 是别名（多个、可增删、大小写不敏感唯一）。这套系统让知识库能容纳「同一概念的不同叫法」而不产生重复卡——这是对抗知识库碎片化的第一道防线。

### 3.7 点睛：结构与语境解耦的设计回响

回头看整个类型体系，最值得品味的不是单个机制，而是它们组合后释放出的表达力：

```
                   ┌─────────────────────────────────────┐
   一张知识卡  ───▶│  type（结构）   tags（语境）  aliases │
                   │   唯一、互斥     多值、嵌套    多名归一 │
                   │   ↓               ↓             ↓   │
                   │   形状固定       语境丰富      身份坍缩 │
                   └─────────────────────────────────────┘
```

**type 锁死形状、tags 释放语境、aliases 归一身份**——三者各司其职、互不越界。一张 `concept` 卡（结构上是个概念定义）可以同时贴 `domain/ai/rag` `domain/architecture` `status/stable` 三个 tag（语境上属于 AI/RAG 子领域、架构类、已稳定），还可以有 `Compile-Time RAG` / `编译期RAG` / `ctrag` 三个别名（身份上回应不同叫法）。任何一个维度都不挤压另外两个。

这种解耦的回响贯穿整个系统：

- **lint 可以分维度校验**——结构层（type 合法、专属字段齐全、模板对齐）交给 Python 机械复验；语境层（tag 近重复、语义近重复、术语归一）留给 agent 周期性跑，因为后者超出机械能力。
- **INDEX.md 按 type 分组、topic 按 tag 聚合**——两种索引各取一个维度，给读者两套正交的入口。
- **改 type 要走重建、改 tag 只需 lint 重刷**——结构变更代价高（跨目录搬文件、改专属字段），语境变更代价低（改 frontmatter、topic 前两区机械重生）。代价差异本身就在引导用户：**用 tag 表达流动的语境，用 type 锚定稳定的结构。**

这正是「编译时 RAG」哲学在类型层的投影：把能机械确定的（结构）在编译期钉死，把需要语义判断的（语境）留给 agent 灵活表达，二者通过正交解耦各得其所。下一部分将看到，这种「结构机械、语义灵活」的分工如何贯穿到编译流水线本身。

## 第四部分　设计亮点②　双向追溯：知识卡 ↔ 源文档

编译时 RAG 把检索与结构化前置到编译期，查询时只读 wiki、零检索。但「只读 wiki」带来一个天然追问：**当一张知识卡给出了某个结论，读者凭什么相信它？又如何回到原始出处去核对？** 运行时向量 RAG 在每次查询时把检索到的原始片段直接喂给生成器，出处隐含在「这次检索召回了哪几段」里；而编译时 RAG 把原文消化成了结构化卡，原文似乎「消失」了。

my-llm-wiki 的回答是：原文没有消失，而是被一套**分层兜底的双向追溯网络**牢牢锚定。从任何一张知识卡出发，读者都能一键反查到源文档原文——机器契约、人类可点、图谱可视三层兜底，缺一层都不塌。本部分拆解这套网络的设计。

### 4.1 为什么「双向追溯」是编译时 RAG 的命门

先点明动机。编译时 RAG 的核心承诺是「确定性」——同一份 wiki 给出同一份答案。但确定性不等于可信：如果卡里的结论与原始文档脱钩，wiki 越结构化，错得就越隐蔽。所以追溯不是锦上添花，而是编译时 RAG 的**信任根基**：

- 对人类读者：看到结论能跳回原文核验，否则 wiki 只是一份不可审计的二手摘要。
- 对 agent 维护：raw 文档更新后，能精确定位到依赖它的所有卡触发重编，否则陈旧结论会悄悄堆积。
- 对版本控制：卡与 raw 用哈希绑定，协议升级后旧卡可被清单式标记待重编。

这三件事对应三套机制——raw↔wiki 三层引用、哈希锚定（见第三部分）、Obsidian 图谱可视——本部分聚焦前者和图谱呈现，讲清「从卡到原文」的完整链路是如何被设计成分层兜底、而非依赖单点的。

### 4.2 raw↔wiki 三层引用：同一件事的三种身份

raw 与 wiki 之间的引用关系，my-llm-wiki 没有塞进单一机制，而是按**读者不同**拆成三层，各司其职、互不污染：

| 层 | 形态 | 谁读 | 谁写 | 职责 |
|---|---|---|---|---|
| ① 机器契约 | source 卡 frontmatter `sources: [raw/<type>/<id>.md]` | compile / lint（按 path 读，不改） | agent 编卡时填 | 哈希锚定的路径真相源；raw_hashes 据此派生 |
| ② 人类可点 | source 卡正文 `## 原文` 段 markdown link | 人类（Obsidian 点跳 raw 原文） | compile `_inject_source_links` 机械注入 | 给人一个能点的「回原文」入口 |
| ③ 图谱隐身 | Obsidian graph filter `-path:raw/` | 人类（图谱视图） | 随库分发（`.obsidian/graph.json` 预设 `search` 字段） | 隐藏 raw 节点避免图谱漂浮，**不影响 link 可点性** |

这三层是「同一份引用关系」的三个投影。关键设计洞察在于：**三层的写入者被刻意分开，避免任何一层被绕过**。

层 ① 是机器契约层。source 卡 frontmatter 必填 `sources` 字段（SCHEMA §2 source 型专属字段，§5/§6.3 同此），值是 raw 路径列表。compile 据此派生 manifest 的 `raw_hashes`（读 raw 文件算 sha256 落 manifest），lint 据此比对 raw 是否漂移——**两层都只读不改这个字段**。它是 raw↔wiki 绑定的可机器判别真相源。

层 ② 是人类可点层。source 卡正文里有一段 `## 原文`，里面是 markdown link 形式的「📄 [原文标题](../../raw/web/xxx.md)」。这一段**由 compile 在 `--commit` 时根据 frontmatter `sources` 机械注入，agent 不手写**（AGENTS §1②a 明确）。为什么不让 agent 写？因为手写会和层 ① 漂移——agent 改了 `sources` 忘改正文链接，人就点到了错误的原文。机械注入保证两层永远同步。下面是一个 source 卡注入后的片段：

```markdown
---
id: karpathy-compile-time-rag-gist
type: source
sources: [raw/web/karpathy-ctrag.md]   # 层① 机器契约（agent 填）
...
---

# Karpathy "Compile-Time RAG" gist

<摘要正文>

## 原文
<!-- 本段由 compile --commit 机械注入，agent 不手写 -->
- 📄 [Karpathy "Compile-Time RAG" gist](../../raw/web/karpathy-ctrag.md)  <!-- 层② 人类可点 -->

## 相关
- [[compile-time-rag]]
```

层 ③ 是图谱隐身层。raw 文件本身在 Obsidian 里是节点，如果不加 filter，图谱里会冒出一堆 raw 节点漂浮在卡节点之间，把知识网络搞得不可读。解法是 Obsidian graph filter `-path:raw/` 隐藏 raw 路径下的节点。**重要细节**：filter 只隐藏节点在图谱里的可见性，**不影响层 ② 那条 markdown link 的可点性**——人在卡里点「📄 原文」依然能跳到 raw 文件。这是「可视层」与「导航层」的干净分离。

三层各管一段，失效各有兜底：机器契约层失配，lint 三条 raw rule 兜住（raw 删除报 `raw_lost`、raw 内容漂移报 `raw_hashes_stale`、raw 失锚即无卡引用报 `raw_unanchored`）；正文链接没注入，人还能从 frontmatter `sources` 看路径；图谱没配 filter，导航链接仍然可用。

> 📷 **截图占位｜图 2：一张 source 卡的真容（Obsidian 阅读视图）**
> - 拍什么：`wiki/sources/` 下任一 source 卡的完整阅读态——frontmatter（tags / aliases / sources 机器契约）+ 结构化摘要正文 + `## 原文` 可点回链 + `## 相关` 双链列表
> - 取景建议：选内容丰富的卡（如 Verbalized Sampling 论文解读卡）；用阅读视图展示渲染效果，鼠标悬停 `## 原文` 的 📄 链接弹出 raw 预览浮窗时截下，追溯感最直观
>
> ![图2：source 卡阅读视图](images/fig2-source-card.png)

### 4.3 B2 布局：原图保真留在 raw，wiki 卡纯文本

原始文档常带配图（截图、流程图、数据表截图）。这些图该怎么处理？my-llm-wiki 给了一个看似反直觉、实则精准的取舍——**图留在 raw，不进 wiki 卡**。

设计洞察是这样的：编译时 RAG 的检索对象是**纯文本**。agent 编卡时把图的内容语义化为文字写进卡正文，查询时只读这些文字。把图原图塞进 wiki 卡，对文本检索零价值，反而引入三重负担——卡文件膨胀、图链维护、Obsidian 渲染压力。但图对**人类核对原文**有价值：一张架构图、一份评估表截图，人看原文时需要原图保真。

于是有了 **B2 布局**——raw 根据是否带图走两种物理形态：

```
# 带图：目录式（B2）
raw/<type>/<id>/
  ├─ index.md          # 正文（图占位 ![](images/0N.png)）
  └─ images/           # 配图（按源文件名保真，不重编号、不转格式）

# 无图：扁平式
raw/<type>/<id>.md
```

B2 的精妙在三点：

1. **结构保证**：md 与 `images/` 同目录（与源一致），图用相对引用 `images/0N.png`，**零改写**。搬整目录不动一字，图链天然不错乱。
2. **命名保证**：逐个按**源文件名 + 源扩展名**拷（混 png/jpg 不统一、不转格式、不重编号），保留原始指纹。
3. **全量保真**：全部图都拷，哪怕正文未引用（源冗余、跳号、未引图都留）。理由是 frontmatter 记的图数 ≠ 正文实际引用数是常态，只拷引用到的图会丢信息。

而 wiki 卡那边是纯文本——agent 编卡时把图占位的语义提炼成文字写进卡正文，不带图链。结果是：

- raw 层：人查看原文时图文并茂，保真还原；
- wiki 层：agent 检索纯文本，零图干扰。

两层各取所需，互不妥协。compile 和 lint 对 raw 是扁平还是目录式**结构无关**——`compile.py` 用 `rglob("*.md")` 递归扫，`parts[0]` 取 type 首段，深层级目录完全兼容。所以 B2 是一个纯粹的**raw 侧布局决策**，不波及编译逻辑。

### 4.4 source 卡反链 raw 的完整链路

把上面三层串起来，看 source 卡反链 raw 的完整数据流。source 卡是 raw 进入知识库的「门牌」——每个独立完整文献（论文 / 报告 / 完整文章）编一张 source 卡，它的核心职责之一就是把读者导回原文：

```
frontmatter sources            compile --commit                 Obsidian 渲染
─────────────────              ───────────────                  ──────────────
sources:                       _inject_source_links             ## 原文段
[raw/web/x.md]        ─────▶   据 sources 机械注入     ─────▶   markdown link
   │                              markdown link                   人可点跳 raw
   │                                                                 │
   ▼                                                                 ▼
compile 派生 raw_hashes                                          raw/web/x.md
（写入 manifest，哈希锚定）                                      （原文，带图保真）
```

这条链路的设计要点是**单向数据流、无回路**：agent 只写 frontmatter `sources`，其余全部由 compile 机械派生（注入正文链接、算 raw_hashes 写 manifest）。agent 永远不需要手写 `## 原文` 段、不需要手算 raw 哈希。这把「人记性」从链路里彻底移除——agent 改了 `sources`，正文链接和 manifest 哈希会在下次 `--commit` 自动同步。

反向（raw → 卡）则由 manifest 的 `raw_hashes` 字段承担：每个 raw 路径映射到 sha256，raw 一改 sha256 就变，lint `raw_hashes_stale` 报「这个 raw 改了，依赖它的 source 卡待重编」。所以「从卡到原文」靠 markdown link，「从原文到卡」靠 manifest 哈希索引——双向都有机械保证。

### 4.5 concept ↔ source 双向链：证据与出处的闭环

source 卡不是终点。一份丰富的文献（如多源 Agent 课件）经编译后，往往不止一张 source 卡——还会按「分层建模」三信号判据提炼出若干 concept 卡（AGENTS §1②b）。concept 是从 raw 提炼出的领域通用概念，它脱离了单一文献、可被全库引用。这时 concept 与 source 之间需要一条**证据链**，且按 AGENTS §1②b 产出约束③是**显式双向**的：

- **source → concept**：source 卡的 `## 相关` 段列出从它提炼出的 concept 卡（`[[concept-slug]]`）。
- **concept → source**：concept 卡正文引用 source 卡作为证据出处（`[[source-slug]]`）；且 concept 卡派生自某 raw 时，frontmatter `sources` 必记该 raw 路径（AGENTS §1②b 产出约束①，`origin=<raw_path>`、`raw_hashes` 记源）。

为什么必须双向？因为「概念」与「证据」是知识的两面：读到概念想查证据，能跳到 source；读到文献想看它支撑了哪些概念，能从 source 反链看到。单向都不够——只有 concept→source，人看 source 时不知道它孕育了哪些 concept；只有 source→concept，人看 concept 时无从核验出处。

这里有一个精巧的 **hash 交互**（SCHEMA §14）：source 卡的 `## 相关` 段追加 concept 反链，属于「非实质变更」（只是加链接行），**不 bump `updated`**，但 `--commit` 会重算 `content_hash` 落 manifest 以保持自洽。换句话说，加反链不动「内容版本」但刷新「字节指纹」——版本控制层和哈希层各自取了正确语义，互不干扰。

concept 还支持**多源演化**：当新 raw 带来新证据补充既有 concept 时，concept 的 frontmatter `sources` 追加新 raw 路径，`raw_hashes` 随之多源化。这个 concept 就不再依赖单一文献，而成了多源共识的凝结点——追溯它能拿到一串原始出处，这正是知识库「沉淀」的体现。（注：纯派生 concept——无 raw 锚定的统领概念——则 `origin=manual`、`raw_hashes={}`，与 topic 同属纯派生卡，不在此证据链内。）

### 4.6 topic 枢纽：tag 物化为页面，聚合而非孤立

走到 concept 层，库里已有 source（文献门牌）、concept（通用概念）等多型卡。但读者常想从一个**主题**切入扫全貌——比如「domain/ai/rag 这个主题下都有什么」。这就是 topic 卡的定位：**某个 tag 的物理化身**。

topic 卡不是人手维护的清单（那样会随成员增减立刻过时），而是用**三区结构**把同一个主题呈现给三类读者（SCHEMA §6.4 / AGENTS §2.6）：

| 区 | 内容 | 读者 | 谁生成 | 刷新时机 |
|---|---|---|---|---|
| ① 静态成员列表 | 全量成员 `[[slug]] — <定位句>` | agent（可读链接） | compile 机械重生 | `--commit` 后自动 + `lint --refresh-topics` |
| ② Dataview 表 | `TABLE title, status, confidence` 实时表 | 人类（扫全貌） | compile 机械重生（query 块）+ Obsidian 插件渲染 | query 块随 commit/refresh 重生；表实时刷新 |
| ③ 核心导读嵌入 | `![[slug]]` 整篇嵌入 2–4 张 | 人类（精读） | agent 语义自选 | 永不机械触碰 |

三区的设计洞察是**「同一主题，三种服务」**，且写入者严格分工：

- **定位句从 summary 派生，不另写**。成员列表每条的「一句话定位」直接取自成员卡的 frontmatter `summary`（SCHEMA §5：topic 枢纽定位句的唯一源），agent 编 topic 时**不重写**。这把「定位句」变成单一真相源——成员卡改了 summary，下次机械重生 topic 时定位句自动更新。若允许 agent 在 topic 里手写定位，立刻双源漂移。
- **静态列表保证 agent 可读，Dataview 保证人类实时**。这是「编译期双写」的精髓：静态列表是纯文本 `[[slug]]` 链接，agent 检索能读、能跟链跳（Dataview 的 ` ```dataview ` 查询块 agent 只读到查询文本、读不到结果，故需静态列表给出真实成员名册）；Dataview 表在 Obsidian 里实时刷新（成员卡新增/改名/改 status 立刻反映），给人扫全貌。两者数据等价但服务不同对象，所以双写而非二选一。
- **核心导读是 agent 语义选卡，机械重生不碰**。agent 按「concept 定义卡必选 + 奠基 source + 相关 comparison/decision」的启发式自选 2–4 张整篇嵌入。zone ③ 是唯一需要 agent 判断的区，compile 重生时**原样保留**，只刷前两区。这把「机械可做的」和「必须语义判断的」划清边界。

topic 是纯派生卡——`origin=manual`、`raw_hashes={}`、无 raw 锚定（它是 tag 的物化，不依赖某篇文献）。它在追溯网络里扮演**枢纽**：从任何成员卡沿 tag 反查都能定位到 topic，从 topic 又能扫到全主题成员。它是知识网络的「主题索引页」，但索引内容由机器维护、永远新鲜。

> 📷 **截图占位｜图 3：topic 枢纽页的三区结构**
> - 拍什么：`wiki/topics/` 下任一主题枢纽卡（如 domain-ai-prompting）——zone① 静态成员列表（`[[slug]] — 定位句`）、zone② Dataview 实时表（title / status / confidence 列）、zone③ `![[...]]` 核心导读嵌入
> - 取景建议：Obsidian 阅读视图 + Dataview 插件已装（zone② 渲染为真表格而非代码块）；三区完整入镜，zone① 定位句与 zone② 表头清晰可读
>
> ![图3：topic 三区结构](images/fig3-topic-zones.png)

### 4.7 Obsidian 图谱：让追溯网络肉眼可视

前面所有机制——frontmatter 契约、markdown link、双向链、topic 聚合——都是底层数据。它们需要一个**可视前端**让人类直观感知这张网络。my-llm-wiki 选 Obsidian 作为展现层，不是偶然：

- **双链反链天然支持**。卡之间的 `[[slug]]` 双链，Obsidian 自动建立反链（backlinks）——任何一张卡「被谁引用」无需人维护、反链面板自动呈现。这让追溯网络在 UI 层变成「点一下就看」：对 concept↔source 这类**显式双向链**（§4.5，source 的 `## 相关` 与 concept 正文互引），反链面板是双重确认；对 entity→source 这类**单向链**（论文双建场景，SCHEMA §15，entity 用 `primary-source` 单向指向 source），反链面板自动补出 source 侧的「被谁引用」视图，source 卡不必手写反向链接。两种关系都在 UI 里得到完整呈现。
- **graph filter 隐 raw 显 wiki**。`-path:raw/`（随库分发于 `.obsidian/graph.json`）把 raw 节点从图谱隐去，只留 wiki 卡节点和它们的双链。图谱呈现的是**知识结构**（concept / entity / topic 怎么互联），而非原始文件堆。而隐去的 raw 仍可通过层 ② 的 markdown link 点达——可视与导航解耦。
- **Dataview 实时表**。topic 的 zone ② 用 Dataview 查询语言实时聚合，成员卡一变表就刷新，无需 compile。这是「静态机械重生保证 agent 可读」之外的「动态视图保证人类新鲜」补充。

三者叠加，Obsidian 图谱成了追溯网络的肉眼入口：看一张卡的反链知道「谁依赖它」，看 topic 知道「它属于哪个主题」，点 `## 原文` 知道「证据从哪来」。一条都不需要命令行或查 manifest。

### 4.8 点睛：三层兜底的反向追溯

把所有机制收束成一个点：**从任何知识卡都能一键反查到源文档原文**。这个承诺之所以不落空，是因为它由三层独立机制兜底，而非押注单点：

```
                     反向追溯三层兜底
        ┌──────────────────┼──────────────────┐
        ▼                  ▼                  ▼
   机器契约层           人类可点层           图谱可视层
 frontmatter        ## 原文段             Obsidian 反链
  sources            markdown link        + graph filter
   │                      │                      │
   ▼                      ▼                      ▼
 compile/lint          人点跳原文           人扫网络结构
 按 path 派生          （B2 带图保真）        （raw 隐、wiki 显）
 raw_hashes
```

- **机器契约层**保证「卡与 raw 的绑定」对程序可见——compile/lint 能算出哪个 raw 支撑了哪张卡，raw 一改触发重编。这是追溯的**可机器判别骨架**。
- **人类可点层**保证「卡到原文」对人可见——`## 原文` 段的 markdown link 让人一键跳到 raw 原文（B2 布局下连带配图保真）。这是追溯的**人类导航入口**。
- **图谱可视层**保证「卡在网络里的位置」对人可见——Obsidian 反链 + graph filter 让人肉眼看到一张卡被谁引用、属于哪个主题、原文在哪。这是追溯的**全局语境呈现**。

三层独立工作：机器契约失配 lint 三条 raw rule 兜住；正文链接没注入人仍能看 frontmatter path；图谱没配 filter 导航仍可用。任一层失效，另两层兜底。这种「分层兜底」而非「单点依赖」，正是「反向追溯」从口号变成可工程保证的根源——也是编译时 RAG 把原文消化成卡之后，仍能维持信任闭环的关键设计。

## 第五部分　设计亮点③　版本控制与文档同步

编译时 RAG 把检索与结构化前置到编译期，查询时零检索。但这带出一个新问题：**编译产物（wiki 卡）一旦生成，就和原始材料（raw）、协议（AGENTS/SCHEMA）、甚至磁盘上的自己产生了"谁还对得上谁"的同步关系**。运行时 RAG 不需要操心这个——每次查询都重新检索，没有"陈旧产物"的概念。编译时 RAG 必须显式回答：一张卡何时该重编？被谁改过？协议升级后哪些卡过期了？

my-llm-wiki 的答案是一套**基于内容指纹（sha256）的自洽版本控制体系**，它不依赖 git 状态、不依赖文件系统时间戳、不依赖人记得"我改过什么"，而是让 manifest 里的三个哈希构成一张完整的"卡↔raw↔协议"三角依赖图。本节拆解这套体系。

### 5.1 manifest 三哈希体系：三角依赖的指纹化

`.compile-manifest.json` 是 vault 的内容账本，以 card slug 为主键，覆盖全库卡（含手写卡）。每条记录里，有三个哈希字段分别锁定卡三角依赖的一个维度：

| 哈希字段 | 追踪对象 | 计算口径 | 失配后果 |
|---------|---------|---------|---------|
| `content_hash` | 卡**自身**文件字节 | 卡文件 sha256 | 写前乐观锁拦截 / lint `manifest_hash_stale` |
| `raw_hashes` | 卡**依赖**的 raw 文件 | `{raw_path: sha256}` 映射 | `--plan` 列入待重编 / lint `raw_hashes_stale`、`raw_lost` |
| `protocol_version` | 卡**编译时**的协议 | `sha256(AGENTS.md + SCHEMA.md)` | lint `protocol_stale` 列入待重编清单 |

此外还有 `adapter_version`（`adapters/<type>.md` 的 sha256，仅 `origin=raw` 时记），它是 raw 侧的补充维度——追踪"翻译规则"是否变。

需要区分的是：这三个哈希都住在 **manifest** 里，是 compile/lint 实际校验的机器真相源；卡片 frontmatter 里那个同名的 `hash` 字段只是人类可读镜像，compile/lint **不校验**它（raw 的真相见 manifest 的 `raw_hashes`）。版本控制的自洽性靠的是 manifest 这一组指纹，不是 frontmatter。

#### 为什么这样分层

关键是洞察到一张编译卡受三个独立漂移源影响，三者必须分开追踪，否则无法定位"是谁变了"：

```
        raw 文件字节 ──┐
                       │
   adapters/<type>.md ─┼──→  编译  ──→  wiki 卡文件字节
                       │      (agent 读)        │
   AGENTS.md+SCHEMA.md ┘                       │
   （协议 = 编译规则）                          ↓
                                          manifest 四哈希记账
```

- raw 变了（作者改了原文）→ `raw_hashes` 失配 → 重编这张卡。
- adapter 变了（同 raw type 的解析规则升级，例如 web adapter 加了新的清洗逻辑）→ `adapter_version` 失配 → 即使 raw 字节没动也要重编，因为编译规则变了、产物可能不同。
- 协议变了（SCHEMA 改了字段约定、AGENTS 改了编卡流程）→ `protocol_version` 失配 → 旧卡按旧规则编译、可能不符合新约定，列入待重编清单。
- 卡自身被人/Obsidian 手改了 → `content_hash` 失配 → 触发乐观锁保护。

如果把它们合并成一个"总哈希"，就无法区分到底是 raw 漂了还是协议升了，agent 不知道该重编还是该迁移。三哈希（+ adapter_version）的分层让每个漂移源对应一个明确的检测点和修复路径。

一个易被忽略的细节：**manual 卡（手写卡、纯派生 topic 卡）也登记进 manifest**，只是 `origin=manual`、`raw_hashes={}`。这让 manifest 成为全库的完整账本——而不是只管编译卡。"卡存在但 manifest 无条目"的 lint 规则（`manifest_missing_entry`）因此只对真正未登记/损坏的卡触发，不会误报手写卡。

### 5.2 行尾归一化哈希（CRLF→LF）：消除误报漂移的根基

三个哈希有一个共同的关键实现细节：**都基于"归一化行尾后的字节"计算**，而不是原始落盘字节。在 `compile.py` 的 `compute_file_hash` 里只有一行核心逻辑：

```python
def compute_file_hash(path) -> str:
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
```

`protocol_version` 同口径，对 `AGENTS.md` 和 `SCHEMA.md` **各自**先 `replace(b"\r\n", b"\n")` 再拼接求 sha256（因为是两文件拼接，不复用单文件的 `compute_file_hash`）。

#### 为什么这一步性命攸关

在一个 Windows + git + Obsidian 三方共存的开发环境里，行尾会被悄悄改写：

| 改写源 | 何时发生 | 后果（若用纯字节哈希） |
|--------|---------|---------------------|
| `compile.py` 落盘 | Windows `write_text` 把 `\n` 写成 `\r\n` | manifest 记 CRLF 字节哈希 |
| git `autocrlf` | checkout/commit 时 LF↔CRLF 转换 | 工作区字节变了，内容其实没变 |
| Obsidian 保存 | 编辑后可能改行尾 | 磁盘字节变了，内容其实没变 |

如果哈希基于纯落盘字节，那么"Obsidian 打开保存了一下"这种零语义改动的操作，就会让 `content_hash` 失配 → lint 报 `manifest_hash_stale`、`--plan` 误判为需要重编。系统会陷入"明明什么都没改却到处报漂移"的噪声地狱。

归一化行尾的洞察是：**行尾不是逻辑内容**。`abc\r\ndef` 与 `abc\ndef` 表达的是同一份内容。把它们映射到同一个 sha256，哈希才真正反映"内容是否变了"，而不是"字节序列是否变了"。这使得内容指纹跨平台（Windows CRLF / Linux LF）、跨工具（git autocrlf / Obsidian）稳定。

注意计算口径的铁律：必须用 `read_bytes()` 读字节再 replace，**不能**用内存字符串 `.encode()` 再哈希——因为编译过程中 Python 字符串是 LF，而落盘后 Windows 变 CRLF，两者 `.encode()` 结果不同，会导致 manifest 记的哈希 ≠ 磁盘字节哈希。

### 5.3 写前乐观锁 + commit 双重校验：防并发覆盖与手改

编译是"读 raw → agent 生成卡 → 写 staging → commit 落盘"的多步过程，期间卡文件可能被其他 agent 或 Obsidian 用户改过。直接覆盖会丢失这些改动。my-llm-wiki 用两道校验守住这一点。

#### 第一道：写前乐观锁（staging 阶段）

写卡到 `.staging/` 前，重读目标卡（即即将被覆盖的 wiki 卡，若已存在），算当前 `content_hash`，与 manifest 记录的 baseline `content_hash` 比对：

```
读 wiki 卡当前字节 → compute_file_hash → current_hash
manifest[slug].content_hash → baseline_hash
                                              │
              current_hash == baseline_hash？ │
              ├─ 是 → 无人改过，安全写 staging
              └─ 否 → 有人/Obsidian 改过
                       → 放弃该卡（不重试、不阻塞整批）
                       → journal 标 action: skipped:conflict
                         baseline_content_hash = current_hash
                         new_content_hash = null
                       → agent 向用户列冲突清单待裁定
```

这里有一个明确的设计取舍：**冲突时放弃而非重试**。原因是 agent 生成的卡内容是基于它读过的 raw 编译的，但 baseline 已变意味着磁盘上的卡被改过——自动重试可能覆盖掉人手工补充的关键信息。把裁定权交还给人，是更安全的策略。"不阻塞整批"则保证一张卡冲突不会拖垮整次编译。

#### 第二道：commit 阶段重算校验

`--commit` 在把 staging 文件 `os.replace` 到 `wiki/` 前，会逐条重算 staging 卡的 `content_hash`，必须等于 journal 记录的 `new_content_hash` **且文件存在**；否则标 `suspect`、跳过提交、不落盘损坏卡：

```
CommitResult = {"committed": [...], "skipped": [...], "suspect": [...]}
# suspect = staging 缺失 / 重算 hash != journal 的卡
```

这是对 staging 阶段的二次保险——即便乐观锁通过了，从 staging 写入到 commit 之间若文件被篡改/损坏，commit 仍能在落盘前拦截。两道校验合起来覆盖了"编译窗口内卡被改"的并发风险。

### 5.4 protocol_version 与协议升级迁移

协议（AGENTS.md + SCHEMA.md）是编译规则本身。规则一改，按旧规则编译的卡都可能不符合新约定。`protocol_version` 字段记录"这张卡是按哪个协议版本编译的"，让协议升级的影响范围可被机械检测。

#### 漂移检测与清除闭环

```
AGENTS.md 或 SCHEMA.md 字节变
        ↓
compute_protocol_version() 变（当前协议指纹）
        ↓
manifest 旧卡 protocol_version ≠ 当前 → lint protocol_stale 报「待重编清单」
        ↓
两条清除路径（视协议变更性质择一）：
  • 协议只改文档措辞、不影响卡内容 → migrate_protocol_version --force 批量刷指纹（快速路径）
  • 协议升级确需重编内容   → agent 走编译流程重编该卡，--commit 落盘时刷新 protocol_version
        ↓
protocol_version 对齐当前 → 掉出清单
```

注意：`protocol_stale` 是 **lint** 报出的（`--plan` 只比对 raw + adapter，不查 protocol_version）。`compute_protocol_version()` 对 AGENTS.md 和 SCHEMA.md **任一**改动都会让指纹变，因为两文件分别归一化行尾后拼接求 sha256。

#### migrate_protocol_version：批量对齐

手工逐张重编很慢。`migrate_protocol_version` 提供 manifest 层的批量刷新：

| 模式 | 行为 | 适用场景 |
|------|------|---------|
| `force=False`（默认） | 只补**缺失** `protocol_version` 的条目（字段为空） | 迁移期 backfill，幂等 |
| `force=True` | 刷新所有 `protocol_version ≠ 当前` 的条目 | 协议变更后确认对齐（不重编内容，仅刷指纹） |

`force=True` 的场景是：协议只改了文档措辞、不影响卡内容语义，但字节变了导致 `protocol_stale` 全库误报。这时用 force 把全库指纹一次性刷到当前，清掉误报——这是"协议升级但不需要重编内容"的快速路径。若协议升级确实影响卡内容，则走重编的正经路径（重编后 `--commit` 自然把 `protocol_version` 刷成当前）。

### 5.5 raw 同步：lint 被动三 rule vs --plan 主动检测

raw 文件被改/删/新增后，依赖它的 source 卡需要重编。系统用两种互补机制检测 raw 漂移。

#### lint 被动三 rule（互补，覆盖三种 raw 异常）

| rule | 检测方向 | 触发条件 | 语义 |
|------|---------|---------|------|
| `raw_hashes_stale` | 卡→raw 内容变 | raw 文件存在但 sha256 ≠ manifest 记录 | raw 已改，source 卡待重编 |
| `raw_lost` | 卡→raw 不存在 | 卡 `raw_hashes` 键指向的 raw 文件不存在 | 全源失联=可归档候选；部分失联=仅警告 |
| `raw_unanchored` | raw→无卡锚定 | raw 文件存在但无任何卡的 `raw_hashes`/`origin` 引用它 | orphan raw；防派生卡漏记 `sources` 致 raw 无主 |

三者从三个视角互补：`raw_lost` 是卡找 raw 找不到、`raw_hashes_stale` 是卡找 raw 找到了但内容对不上、`raw_unanchored` 是 raw 找不到任何卡认领。

但它们的覆盖面不同，需要分清：`raw_hashes_stale` 与 `raw_lost` **遍历 manifest 条目**，只覆盖已注册（有卡锚定）的 raw——一个尚未进 manifest 的全新 raw，对这两条 rule 是静默的（没有记录可比对）。`raw_unanchored` 则**扫描 `raw/` 全目录**，刚 ingest、尚未编译的新 raw 也会被它当 orphan 报出来（提示编译信号）。三者还有一个共同前提：**都是被动的，须有人运行 lint 才报**。

#### --plan：唯一自动入口

lint 是被动的——它只在被运行时报问题。`--plan` 才是同步检测的主动入口：

```
compile.py --plan
  ├─ 扫描 raw/ 全目录，逐 raw 算 sha256 + adapter_version
  ├─ 与 manifest 双比对（raw_hashes + adapter_version）
  ├─ 有卡引用且两者皆未变 → skipped
  └─ 否则（任一变了，或尚无卡引用） → to_compile（待编译清单）
```

`--plan` 既覆盖已注册 raw 的内容漂移，也把尚无卡锚定的新 raw 列入待编译——因为没有任何卡引用它时，双比对无匹配、自然进 `to_compile`。

关键约束（AGENTS §1① 铁律）：**编译前必先 plan**。agent 接到编译指令，第一步必须运行 `--plan` 出清单，不可跳过直接编卡。`--plan` 在每次编译前自动跑一遍，不依赖人记得"我改过哪个 raw"——这是它被设为铁律的根本原因。

一个容易误导人的陷阱：**lint 报 0 finding 不代表 raw 无改动**。根本原因是 lint 是被动的——两次运行之间的 raw 改动，不跑 lint 就无人感知。`--plan` 被设为编译铁律正是为了消除这个被动性：只要进入编译流程，raw 漂移必然在第一步浮现。此外，对 `raw_hashes_stale` 而言，新加进 `raw/` 但尚未编译的 raw 是静默的（无 manifest 记录可比对）——虽然 `raw_unanchored` 会把它当 orphan 报出来提示，但更可靠、更全面的检测始终是 `--plan`。

### 5.6 增量编译跳过判定：raw 与 adapter 双比对

"增量编译"的核心问题是：给定一张已存在的卡，何时可以安全跳过、何时必须重编？my-llm-wiki 的判定是 **raw sha256 与 adapter_version 两者皆未变才跳过**（SCHEMA §8.3）：

```python
# compile.py plan_compile 核心比对逻辑（简化）
for raw_path in sorted(raw_root.rglob("*.md")):
    rel = str(raw_path.relative_to(root))           # raw 相对路径
    h = compute_file_hash(raw_path)                  # 当前 raw sha256
    av = compute_adapter_version(adapters, rtype)    # 当前 adapter sha256
    matched = False
    for slug in raw_to_slugs.get(rel, []):           # 引用该 raw 的卡
        entry = manifest[slug]
        if (entry["raw_hashes"].get(rel) == h
                and entry["adapter_version"] == av):
            matched = True                           # raw 没变 且 adapter 没变
            break
    (skipped if matched else to_compile).append(rel)
```

这里有一个容易忽视的第二维度：**`adapter_version`**。即使 raw 文件字节完全没动，只要对应 raw type 的 adapter（如 `adapters/web.md`、`adapters/paper.md`）改了解析/清洗逻辑，卡也必须重编——因为同一份 raw 在新 adapter 规则下编译出的内容可能不同。只比对 raw sha256 而漏掉 adapter_version，会让"adapter 升级"变成静默遗漏。

这个设计把"翻译规则变更"也纳入了重编触发条件，与 raw 内容变更同等对待。adapter 文件本身用 sha256 指纹追踪（`compute_adapter_version` 复用 `compute_file_hash`），和 raw 用同一套行尾归一化口径，保持一致性。

### 5.7 点睛：为什么用 manifest 三哈希而非依赖 git

这是整套设计最值得玩味的取舍。vault 本身是独立 git 仓库，已经有了完整的版本控制工具，为什么还要在 manifest 里另造一套内容哈希体系？

**因为 git 和这套哈希追踪的是两个不同层面的问题。**

git 管的是**提交历史**：谁在何时改了什么、能回退到哪个版本。它回答"这份内容的历史脉络"。

manifest 三哈希管的是**内容自洽性**：一张卡和它依赖的 raw、它编译时的协议，现在还对不对得上？它回答"这份产物现在是否还正确"。

两者的关键差异：

| 维度 | git | manifest 三哈希 |
|------|-----|----------------|
| 依赖模型 | 文件级历史线性链 | 卡↔raw↔协议三角依赖图 |
| 状态来源 | 工作区 + index + commit 三态 | manifest 单一真相源 |
| raw 变更感知 | 要 diff / 比对 commit | `--plan` 算 sha256 vs manifest，无需 commit |
| 跨平台稳定 | 受 `autocrlf` 影响需配置 | 行尾归一化，天然稳定 |
| 协议版本 | 无法表达"卡按哪个协议编译" | `protocol_version` 显式记账 |
| 并发保护 | 无（靠人协调） | 写前乐观锁 + commit 双校验 |

具体场景最能说明问题：

- **用户改了 raw 但还没 commit**。git 工作区有改动、index 空——用 git 检测要先 diff、还要人记得去 diff。`--plan` 直接算 raw 的 sha256 与 manifest 比对，不依赖 git 状态，未 commit 的改动照样检出。
- **Obsidian 用户手改了一张卡**。git 可能不知情（没 add），但 manifest 的 `content_hash` 失配，写前乐观锁立刻拦截，防覆盖。
- **协议升级了，哪些卡过期？** git 无法回答——git 只知道 AGENTS.md 文件变了，不知道哪张卡是按旧 AGENTS 编译的。`protocol_version` 把"编译时协议版本"烙进每张卡的 manifest 条目，升级后一查便知。
- **跨 Windows/Linux 协作**。git 的 `autocrlf` 配置因人而异，纯字节哈希会因行尾误报漂移；归一化行尾后的哈希跨平台稳定。

所以这不是"重复造轮子"，而是 git 管不了内容自洽性的那一层。git 仍然是 vault 的版本底座（记录历史、可回退、可协作），manifest 三哈希在其之上加了"内容依赖指纹"这一层——让"这张卡现在是否还对得上它的 raw 和协议"成为一个可以机械回答的问题，而不需要人去 diff 历史。这正是编译时 RAG 能做到"查询零检索、确定性"的前提保障：产物一旦编译完成，其正确性有指纹体系持续背书，而非靠人维护。

## 第六部分　设计亮点④　raw 文档的增删改查与库管理

编译时 RAG 把检索前置到编译期，意味着一个决定性的后果：**raw 文档的生命周期管理必须机械化、可追溯、可恢复**。运行时 RAG 的 raw 是一次性的——查询时切片、喂完即弃，下次查询重新检索；raw 改了、删了，下次自然拾取新状态，系统无需关心历史。编译时 RAG 则不同：raw 一经编译就被「钉」进 manifest（通过 `raw_hashes` 记录其 sha256），wiki 卡的内容由它派生，双链、topic 枢纽、INDEX 都围绕它织成网络。一旦 raw 与 wiki 脱钩——raw 被悄悄改了而卡没重编、raw 被删了而卡还挂着、卡被改名了而双链没跟上——整个知识图谱的可信度就坍塌。

因此 my-llm-wiki 把 raw 的增删改查从「文件操作」升级为「带契约的状态迁移」：每个动作都同时操作文件系统、manifest、INDEX、双链四个维度，靠 engine 脚本保证它们一致。本部分按 CRUD 的增/删/改/查主线，加上改名、崩溃恢复、手工卡入册三个运维向能力，拆解这一套机制。

### 6.1 增（Create）：归一化前端 + 四段编译落卡

#### 6.1.1 ingest_front 归一化前端：异构格式 → 统一 raw

现实中的原始文档是异构的：PDF 论文、Word 报告、Excel 表、PPT、网页、聊天记录、代码……它们的格式五花八门，但 wiki 卡只认一种输入——Markdown。`ingest_front.py` 就是这道「格式归一化」闸门：把任意格式转成标准落点，后续编译流程得以面对统一接口。

归一化按扩展名分流，三类后端各司其职：

| 输入类型 | 扩展名示例 | 后端 | 调用方式 | 落点 |
|---------|-----------|------|---------|------|
| 纯文本 Markdown | `.md` | 直接拷贝 | `read_text` → `write_text` | `.ingest-in/<stem>.md` |
| Office / 文本类 | `.docx` `.xlsx` `.pptx` `.txt` | markitdown 本地 | subprocess CLI（不 import） | 同上 |
| PDF / 图片 | `.pdf` `.png` `.jpg` | MinerU 精准解析 API | curl_cffi 三步（POST 申请 → GET 轮询 → CDN zip） | 同上 + `.images/` |

设计取舍有三层。

**为什么 markitdown 走 subprocess 而非 import？** 因为 markitdown 是重型依赖（拉一堆 Office 解析库），import 进 engine 会破坏「compile/lint 基本零第三方 import」的薄脚本定位。subprocess 隔离了依赖体积：没装 markitdown 时 Office 分支标 `failed`，但不影响 compile/lint 自身运行。

**为什么 PDF/图片走在线 MinerU 而非本地库？** 因为 PDF 版面解析（表格、公式、图文混排、扫描件 OCR）是深水区，本地开源方案质量不稳定，而 MinerU 在线服务提供精准解析 API。代价是需要 token（`MINERU_API_KEY`）和网络——缺 token 时整支 PDF/图片分支跳过并提示，Office/文本分支不受影响。这是一个「可选能力分层」：基础编译流程不依赖它，但启用它能获得高质量 PDF 解析。

**magic 护栏省配额**：扩展名与文件头（magic bytes）不符的伪 PDF/伪图片直接标 `unsupported` 跳过，不送 MinerU，避免浪费在线配额。（magic 判定只对 PDF/图片这类有独立文件头签名的二进制生效；Office 与文本共用 ZIP 容器头，无法靠 magic 区分，故护栏只覆盖 PDF/图片。）

归一化后产出的 `.ingest-in/_index.json` 是**瞬态 agent 决策清单**，每条含 `status`（转换状态）、`images_count`、`quality_note`。它不进 manifest——manifest 只记编卡产物，归一化中间态与卡注册严格分层。

#### 6.1.2 B2 混合布局：raw 留图保真

文档常带图，图是版面语义的一部分。raw 层对图采用「B2 混合布局」——按是否有图分两种物理形态：

```
# 有图（images_count > 0）：目录式
raw/<type>/<id>/
├── index.md          # 图链裸 images/<file>
└── images/
    ├── fig1.png
    └── table2.jpg

# 无图（images_count == 0）：扁平式
raw/<type>/<id>.md
```

关键细节：ingest_front 先把图落到 `.ingest-in/<stem>.images/`，agent 写完 `index.md` 后调 `--place-raw-images <vault> <stem> <raw_type> <raw_id>` 把图搬到 `raw/<type>/<id>/images/`，同时把图链规整成裸 `images/<file>`（同目录相对引用）。注意 `<stem>`（原文件名，含空格/中文/括号）与 `<id>`（agent 起的 slug，`[a-z0-9-]`）是两个不同的东西——helper 靠 `<stem>` 定位图源目录，传错会静默 no-op 导致图断。

MinerU 对 PDF 表格做「双轨」处理：原图存进 `images/`，内容转 HTML `<table>` 文本入 md。这类「orphan 图」（提取了但 md 未引用）是预期的，因为文本表格利于全文检索和 LLM 摘要。`--place-raw-images` 全量落盘含 orphan，保留作人类查阅证据。

#### 6.1.3 四段编译落卡

raw 落定后进入四段编译（AGENTS §1），这里只点与「增」相关的骨架：

```
① ingest_front 归一化 → .ingest-in/<stem>.md → agent 按 adapter 写 raw/<type>/<id>.md
② compile.py --plan   → 算 raw sha256 + adapter_version，比对 manifest，出待编译清单
③ agent 按 AGENTS §1② 编卡（第 0 步 --find-related；四动作，d 反链走 --append-related）→ 写 .staging/<slug>.md + 调 --journal-append 记 journal（hash 由 engine 算）
④ compile.py --commit <sid> → 提交校验 → os.replace 落盘 wiki/ + 原子更新 manifest + regen INDEX + 追加 log + 清 journal
```

这里有两道「闸门」值得点出其设计意图：

- **铁律：编译前必先 plan**。`--plan` 不只是出清单，它还是 **raw 同步检测的唯一自动入口**——每次编译前算 raw sha256 vs manifest，不依赖人记得、覆盖已注册全量。lint 也能报 raw 变更，但 lint 是被动工具（须人跑、且不扫未注册新 raw）。「lint 0 finding 不代表 raw 无改动」是这条铁律存在的根本原因。
- **staging + journal + commit 三段提交**。卡不直接写 `wiki/`，而是先落 `.staging/`、意图记 `.session/<sid>.jsonl`，由 `--commit` 校验后 `os.replace` 落盘。提交校验双重保险：写前乐观锁（§3，baseline hash 不匹配则 `skipped:conflict` 不重试）+ 提交时重算磁盘 content_hash == journal。这是把数据库的「预写日志 + 乐观并发控制」思想搬到了文件系统。

### 6.2 删（Delete）：软删除归档 + raw 失联检测

#### 6.2.1 archive：软删除而非硬删

raw 被删后，锚定它的单源卡（`raw_hashes` 全源失联）就失去了证据基础。`compile.py --archive` 处理这种情况，但用的是**软删除**——卡文件移到 `archive/<type>/`，manifest 标 `archived: true` + `archived_at: <date>`，而非物理删除。

为什么软删？三个理由：

1. **可恢复**。raw 可能被误删、或日后找回（重新 ingest）。硬删卡意味着知识提炼的语义工作（摘要、concept 提炼、关联）全部丢失；软删只需 `--restore` 即可回归。
2. **引用追溯**。归档卡移出活跃集（INDEX 自动排除、双链图不再计入），但 `lint` 的 `references_archived` 仍会报告谁还引用着归档卡——这给了人类裁定时间，而非一删了之让链接悬空。
3. **多源部分失联不归档**。多源卡（`sources` 指向多个 raw）只要还有任一源在，就只警告不归档——避免因一个辅助源丢失就埋掉一张承上启下的卡。

#### 6.2.2 原子归档：逐个 os.replace + 失败回滚

`--archive` 默认 dry-run（列候选不动文件），`--apply` 才执行。执行时的原子性靠「逐个移动 + 失败回滚 + manifest 最后写」三段保证：

```python
# 简化的 archive_cards 核心逻辑
moved = []
try:
    for slug in candidates:
        src = root / "wiki" / <type_dir> / f"{slug}.md"
        dst = root / "archive" / <type_dir> / f"{slug}.md"
        os.replace(src, dst)          # 原子移动（同卷）
        moved.append((slug, src, dst))
        manifest[slug]["archived"] = True
        manifest[slug]["archived_at"] = today
except OSError as e:
    for slug, src, dst in moved:       # 回滚已移的（含清 archived/archived_at）
        os.replace(dst, src)
        manifest[slug]["archived"] = False
        manifest[slug].pop("archived_at", None)
    raise                              # manifest 不写
# 全部成功 → regen INDEX + _write_manifest 最后写
```

`os.replace` 在同卷上是原子的（POSIX `rename` / Windows `MoveFileEx` 带 `MOVEFILE_REPLACE_EXISTING` 语义），所以单文件移动要么成功要么失败，不会半移。多文件场景靠 try/except 回滚：任一卡移动失败，已移的全部移回，manifest 不落盘。INDEX 重写和 manifest 写在最后——只有文件系统全部就位后才更新账本，保证 manifest 永远反映磁盘真值。

#### 6.2.3 三条 raw 相关 lint rule：互补的失联检测

删 raw 的检测不只靠 archive 命令，lint 提供三条互补 rule 覆盖不同视角：

| lint rule | 视角 | 触发条件 | 级别 |
|-----------|------|---------|------|
| `raw_lost` | 卡视角 | manifest 锚定的 raw 路径不存在（单源卡全源失联 → archive 候选） | warning |
| `raw_hashes_stale` | 卡视角 | raw 文件存在但 sha256 ≠ manifest 记录（内容已改，待重编） | warning |
| `raw_unanchored` | raw 视角 | raw 文件存在但无任何卡锚定（派生卡漏记 sources） | warning |

三者覆盖了 raw↔wiki 关系的全部病态：raw 没了（lost）、raw 变了（stale）、raw 没主了（unanchored）。注意 `raw_unanchored` 是从 raw 视角反向查，专门兜底「派生卡（concept/query/howto）内容派生自某 raw 却漏记 frontmatter `sources`」的情况——这是「改」动作的隐性盲区。

### 6.3 改（Update）：raw 变更触发语义重编

#### 6.3.1 raw_hashes_stale：检测信号

当 raw 文件内容改变（被编辑、被替换），其 sha256 不再等于 manifest 记录的 `raw_hashes` 值。lint 的 `raw_hashes_stale` 报告这个失配，`--plan` 也会在下次编译前把它列进待编译清单。检测基于 sha256 而非 git 状态——raw 不需要在 git 里、不需要 commit，只要文件在磁盘上算哈希就能比对。

#### 6.3.2 重编是语义工作，非机械重算

这是整个设计中最容易被误解的一点：**raw 变更触发的重编，是 agent 重新读 raw 重新提炼，不是 `compute_file_hash` 式的机械刷新。**

原因在于编译时 RAG 的本质：wiki 卡是 LLM 对 raw 的「编译产物」，包含摘要、concept 提炼、关联判断、confidence 赋值——这些都是语义判断，无法靠重新哈希得到。raw 改了一个字，摘要可能完全不需要变（typo 修正），也可能需要彻底重写（结论推翻）。只有 agent 能区分。

所以重编走完整的四段流程：plan 检测到 `raw_hashes_stale` → agent 读新 raw → 重新评估主卡摘要、concept 是否还要提炼、confidence 是否要重评（尤其 raw 内容变了，证据强度可能变化）→ 重写 staging + commit。manifest 的 `raw_hashes` 随之更新为新 sha256，卡退出 stale 清单。

这与 `protocol_stale`（协议升级触发重编）是同构问题：两者都是「上游指纹变了，下游产物需重新生成」，而重新生成都需要 agent 的语义能力。

### 6.4 查（Query）：只读 INDEX + 双链漫游

查询阶段是编译时 RAG 的回报时刻——所有编译期投入的结构化劳动，在这里兑现为「零检索、零延迟、确定性」的查询体验。

`query` 动词（SKILL 5 动词之一）只做一件事：**读 `wiki/INDEX.md`**。INDEX.md 由 compile 机械重组（读全库 frontmatter 的 slug/title/status/summary，不走 LLM），是全库的结构化目录——按 type 分组、纯文本罗列（不用 `[[]]`，避免每卡被计 1 入链使孤儿规则失效）。agent 从 INDEX 出发，沿 `[[slug]]` 双链在卡片间跳转，像在一张预先织好的语义网络里漫游。

三条查询路径，各服务不同场景：

```
INDEX.md（结构化目录）
   │
   ├── 按主题 → topic 卡枢纽（三区结构）
   │              ├── 静态成员列表（全量，agent 可读）
   │              ├── Dataview 表（人类扫全貌）
   │              └── 核心导读嵌入 ![[slug]]（人类精读，agent 不展开）
   │
   ├── 按关联 → [[slug]] 双链跳转（5-15 张关联卡）
   │
   └── 按图谱 → Obsidian graph filter -path:raw/（隐 raw 节点，纯 wiki 视图）
```

topic 卡的三区结构特别值得注意：静态成员列表保证 agent 可读（不依赖 Dataview 插件），Dataview 表保证人类视图实时刷新，核心导读嵌入服务人类精读——同一份数据，agent 与人类各取所需。zone ①② 由 compile 机械重生（`--commit` 后自动 + `--refresh-topics`），zone ③ 人类选卡不触碰。

### 6.5 改名（Rename）：全库双链同步迁移

slug 是卡片的唯一身份标识，也是所有 `[[slug]]` 双链的寻址依据。直接重命名卡文件（`mv old.md new.md`）是灾难性的：双链全部断裂、manifest 留死条目、aliases 关系丢失。`compile.py --rename <old> <new>` 是唯一安全的改名方式，它完成五步迁移：

```
rename_card 五步流程
─────────────────────────────────────────
① 查 old 存在 + new 不冲突（slug 碰撞则中止，不覆盖）
② 读旧卡 → old 加入新卡 aliases（身份兜底）→ 改 frontmatter id=new → 写新卡
③ 全库替换 [[old]]→[[new]]（含 [[old|display]] 保留 display）
   ※ 跳过旧卡自身（④ 才删，避免多一次写-删往返）
④ 删旧卡
⑤ manifest 迁移（del old key, add new key）+ regen INDEX + _write_manifest 最后写
```

两个设计点值得点出。

**旧 slug 入 aliases**。改名后旧 slug 成为新卡的别名，这样历史上写 `[[old]]` 的地方即便没被③扫到（如外部文档、人类记忆），Obsidian 也能靠 alias 解析到新卡。这是一道「向后兼容」的身份兜底。

**全库替换的 wikilink 正则**。替换不是简单的字符串替换，而是正则 `\[\[old([#|][^\]]*)?\]\]`，捕获 `[[old#anchor]]`、`[[old|显示名]]` 等变体并保留后缀。跳过旧卡自身在③阶段（④ 才删），避免「写新卡→替换时改到自己→删旧卡」的多一次写-删往返。

为什么改名不走 staging/journal/commit？因为改名是**运维向操作**，不是语义编译——它不改内容、不重算摘要、不消耗 LLM token，纯粹是元数据迁移。库管理命令族（archive/restore/rename/recover/sync）都直接操作文件系统 + manifest，原子性靠 `_write_manifest`（write-temp + rename）最后写保证，与编译流程的 staging/journal 体系严格分流。

### 6.6 崩溃恢复（Recover）：按磁盘真值收敛

四段编译流程在②③④之间有窗口期：staging 写了但 commit 没跑、journal 写了但卡没落盘。如果此时进程崩溃（断电、agent 中断、Obsidian 锁文件），就会留下「staging 残留 / 非空 journal / manifest 落后于磁盘」的不一致态。`compile.py --recover` 处理这种情况。

recover 的核心思想是**按磁盘实际状态 + journal 意图，逐卡收敛 manifest 到与磁盘一致态**。它读所有非空 journal（by_card 去重，后写覆盖前写 / last wins），对每张卡做六态判定：

| 状态 | 判定条件 | recover 动作 |
|------|---------|-------------|
| **FORWARD** | 卡在磁盘 且 actual_hash == new_hash | 已落盘 → manifest content_hash = new_hash（前进） |
| **MAINTAIN** | 卡在磁盘 且 actual_hash == baseline | 未触及 → manifest 保 baseline，不动 |
| **DEGRADE** | 卡在磁盘 且 hash 均不匹配（baseline 缺失或不一致） | 信磁盘 → manifest 对齐 actual_hash |
| **ROLLBACK** | 卡不在磁盘 且 action=created | created 未落盘 → 删 staging、manifest 不建（无旧版可丢） |
| **RECOVER** | 卡不在磁盘 且 action≠created 且 staging 有新版 | staging 是唯一副本 → os.replace 救数据 |
| **SUSPECT** | 卡不在磁盘 且 action≠created 且 staging 也不在 | 真损坏 → 报 suspect，人工裁定 |

（另：`action=skipped:conflict` 即 `new_content_hash` 为 null 的条目，recover 直接删其 staging 残留、跳过——写前乐观锁已判定放弃，无须收敛。）

recover 最优雅的设计是**幂等**：全基于磁盘真值裁决，没有任何「记一次状态再判断」的逻辑。跑一次和跑十次结果相同——因为磁盘不会撒谎，journal 只是意图提示。这让 recover 可以安全地反复跑、跑超了也没事。

幂等性还有一个微妙体现：`action=created` 且卡不在磁盘时恒判 ROLLBACK（删 staging、manifest 不建），不会因为 staging 已删而误报 SUSPECT——因为判定基于「created 永远没有旧版可丢」这个语义事实，而非 staging 是否还在。

### 6.7 手工卡入册（sync）：接纳非编译产物

不是所有 wiki 卡都来自编译流程。人类可能直接用 Obsidian 手写一张卡（一个 topic 枢纽、一个 decision 记录）扔进 `wiki/<type>/`。这种卡没有 journal、没有 session，`--commit` 看不见它，但它物理上存在于 wiki 里。

`compile.py --sync` 把这类卡注册进 manifest——按 frontmatter `sources` 派生 `origin`/`raw_hashes`/`adapter_version`（与 commit/recover 同口径）：有 `sources` 的卡（如手写 source 卡）记 `origin=<主源 raw_path>`、`raw_hashes` 各源；无 `sources` 的纯派生卡记 `origin=manual`、`raw_hashes={}`。`--plan` 也会顺手做这件事——每次编译前 sync 新出现的 wiki 卡进 manifest（AGENTS §1①），故手写卡无需单独跑 `--sync`，下次 `--plan` 即自动登记；若只想同步不编译，可显式用 `--sync`。

注意 `origin=manual` 的语义分层：纯派生卡（topic 枢纽、无 raw 锚定的统领 concept）的 `origin` 也是 `manual`——因为它们不依赖任何 raw，是 agent 的语义综合产物，不是 raw 的编译产物。engine 在 `_derive_sources_fields` 里对 `card_type=="topic"` 与 `card_type=="entity"` 都强制短路返回 `origin=manual`，从源头杜绝纯派生 topic 卡与 entity 聚合卡被误派生 raw 锚定（entity 是跨文献聚合层，永不记 `sources`——SCHEMA §15）。

sync 之后，新登记的卡就进入 lint 的保护范围——broken_link、orphan 等 rule 会覆盖它。archive 只针对 `raw_hashes` 全源失联的卡，无 sources 的纯派生卡（`raw_hashes={}`）天然不会被 archive。

### 6.8 原子性保证：_write_manifest 的最后写原则

贯穿上述所有库管理命令的，是一条统一的原子性原则：**manifest 永远最后写，且靠 write-temp + os.replace 原子落盘。**

```python
def _write_manifest(vault_root, manifest: dict) -> None:
    """原子写 manifest（write-temp + os.replace，同卷安全；UTF-8，缩进 2）。"""
    path = Path(vault_root) / ".compile-manifest.json"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    os.replace(tmp, path)
```

`os.replace` 在同卷上原子（POSIX `rename` / Windows `MoveFileEx` 带 `MOVEFILE_REPLACE_EXISTING`）：要么完整的旧 manifest、要么完整的新 manifest，永远不会出现「写一半」的损坏中间态。配合「最后写」原则，整个命令的失败语义变得清晰：

- 文件系统操作（移动、改名、删旧）全部成功 → 才 regen INDEX → 才 `_write_manifest`
- 任何一步失败 → manifest 不写 → manifest 仍反映操作前的真值；文件系统层若已部分改动，因账本未更新，重跑命令即可收敛（archive 额外做了逐个 `os.replace` 失败回滚，把已移文件移回，是最严格的一类）

需要区分的是：库管理命令族并非都用同一套回滚机制。archive 是多文件移动、可逆，故有 try/except 逐个回滚；rename/recover/sync 是单链路操作（写新→改引用→删旧 / 救数据 / 增量注册），中途失败文件系统可能留半成品，但靠「manifest 最后写」保证账本不腐败，且命令可重跑收敛。它们共享的不是回滚机制，而是 `_write_manifest` 的最后写原则。这套设计与编译流程的 staging/journal/commit 三段提交形成对照：

| 机制 | 编译流程（--commit） | 库管理命令（--archive/--rename/...） |
|------|--------------------|------------------------------------|
| 预写日志 | session journal（.session/\<sid\>.jsonl） | 无（运维向，直接操作） |
| 暂存区 | .staging/ | 无 |
| 原子落盘 | os.replace(staging→wiki) + _write_manifest | 文件系统操作完成 → regen INDEX → _write_manifest 最后写 |
| 失败恢复 | --recover（按 journal 意图 + 磁盘真值收敛） | manifest 不写即账本安全；archive 另有逐个回滚；其余可重跑收敛 |
| manifest 写序 | 最后写 | 最后写 |

编译流程需要 journal 是因为它是**多步语义工作**（agent 编卡可能跨多个会话），需要可恢复的意图记录；库管理命令是**单步元数据迁移**，失败不写账本、可重跑即可。两者共享 `_write_manifest` 的最后写原则，殊途同归地保证「manifest 永远是磁盘真值的权威账本」。

这条原则是整个 raw 增删改查体系的基石。因为 manifest 是全库卡（含手写卡）的唯一索引，是 lint 的检测基准、是 plan 的比对对象、是 archive/rename/recover 的操作台账——一旦 manifest 与磁盘不一致，所有下游判断都失去可信度。把 manifest 的写放在最后、用原子 rename 落盘、失败则不写，是从源头杜绝「账本与实物脱钩」的最小代价方案。

## 第七部分　设计亮点⑤　质量护栏与自动化

编译时 RAG 把检索与结构化前置到编译期，查询零检索——这意味着 wiki 层的「质量」就是查询质量的全部。运行时 RAG 出错时可以靠重排序、重检索兜；编译时 RAG 没有「下次查询」这个安全网，任何断链、漂移、孤岛都会被原样读进 agent 的上下文。因此本项目把质量保证做成了「编译期就钉死」的护栏体系：**机械可判别的事绝不交给 LLM 自由心证，语义层判断则显式划归 agent 周期性兜底**。本节拆解这套体系的五块拼图——topic 编译期双写、23 条 lint rule、两层分工、双轴元数据、INDEX 机械重组，以及贯穿其中的「去 Claude 化」可移植设计。

### 7.1 编译期双写：topic 枢纽页为何要写两遍

topic 卡是某个 tag 的「物理化身」——`tag-of: domain/ai/rag` 这条 frontmatter 声明本卡是 `domain/ai/rag` 这个主题域的枢纽页。问题在于：枢纽页要列出全部成员卡，而成员是动态的（每次 ingest 都可能新增）。两种自然的实现各有死穴：

- **只写静态列表**：agent 每次手动维护成员清单，必然漏更新——静态列表一旦过期，agent 检索读到的是错的。
- **只写 Dataview 表**：`FROM #domain/ai/rag` 让 Obsidian 实时聚合，人类看着很爽，但 **agent 检索 wiki 时不展开 Dataview 块**——读到的是一段 ` ```dataview ` 代码围栏，拿不到任何成员 slug。

本项目的解是**两个视图都写，各服务一个消费者**（SCHEMA §6.4 / AGENTS §2.6）：

| 区 | 内容 | 消费者 | 更新方式 |
|----|------|--------|----------|
| zone ① 静态成员列表 | `[[slug]] — <一句话定位>`，全量 | **agent**（机器读得懂 `[[slug]]`） | compile 机械重生 |
| zone ② Dataview 表 | `TABLE title, status, confidence FROM #<tag-of>` | **人类**（Obsidian 实时刷新） | compile 机械重生 |
| zone ③ 核心导读嵌入 | `![[slug]]` 整篇嵌入，自选 2–4 张 | **人类精读** | agent 手编，重生不触碰 |

「编译期双写」的本质洞察是：**同一个事实（成员集合）按消费者能力投射成两种表征**。agent 不跑 Dataview 引擎，所以必须有静态列表；人类不想手算成员，所以必须有 Dataview。两者并存不是冗余，而是「一个真相，两个投影」。

zone ③ 是有意区分出来的语义层——选哪几张卡做核心导读是「这主题里哪篇最值得先读」的判断，机械重生做不了，所以 agent 编 topic 时写全三区，之后机械重生只动前两区、③原样保留。

### 7.2 topic 自动化：成员靠 tag-of 反查，定位句靠 summary 派生

双写若要 agent 手维护两份就会失配。本项目的自动化链路把 zone ①② 完全交给 engine（SCHEMA §6.4 F4）：

```
成员卡改 tag / summary
        │
        ▼
compile.py --commit  ──►  重生全库 topic 卡的前两区
（或 lint.py --refresh-topics 手动触发）
        │
        ├─ zone ① 成员 = 按 tag-of 反查全库（含子 tag）
        ├─ zone ① 定位句 = 成员卡 summary（直接取，不另写）
        └─ zone ② Dataview = #<tag-of> + WHERE file.name != "<本卡 slug>"
```

两个入口（`compile.py --commit` 后自动 + `lint.py --refresh-topics` 手动）复用同一重生函数（DRY）。两个关键设计决策值得点出：

- **定位句的唯一源是 `summary`**（AGENTS §2.5）。topic 成员列表每条 `[[slug]] — <定位>` 的「定位」不是另起炉灶写的，是从成员卡的 frontmatter `summary` 派生来的。这把「成员卡摘要」和「枢纽页导航」钉成同一份数据——改一处自动同步，不会有「摘要说 A，枢纽页说 B」的漂移。
- **重生不 bump `updated`**（SCHEMA §14）。机械重组是元数据维护，不是语义编辑，所以不刷新 `updated`，避免触发虚假的 stale 倒计时。

这套链路让 agent 编 topic 时**只管写 zone ③ 的导读选卡**，成员列表永不手编。结构完整性由 lint `topic_structure` rule（见 7.3）兜底——缺区会被报出来。

### 7.3 lint 23 rule：机械复验护栏体系

`lint.py` 是一个不调 LLM 的纯 Python 脚本，跑 23 条 rule 做结构层复验。它的定位很克制：**只查 Python 字符串能力范围内的事，查不动的留给 agent**。下面按职责把这 23 条分成六组：

| 分组 | rule | 严重度 | 查什么 |
|------|------|--------|--------|
| **链接图完整性** | `orphan` | warning | 卡 0 入链（`topic`/`source` 豁免，靠 tag 覆盖度/反链衡量） |
| | `broken_link` | error | `[[slug]]` 未命中现存卡或 alias |
| | `references_archived` | warning | `[[slug]]` 指向已归档卡（非断链，提示恢复或改引） |
| | `isolated_source` | warning | source 卡出链+入链双零、未声明 `standalone: "true"` |
| **manifest 双向一致性** | `manifest_hash_stale` | warning | manifest `content_hash` ≠ 磁盘卡字节（被改未 commit） |
| | `protocol_stale` | warning | 卡的 `protocol_version` ≠ 当前协议指纹（待重编清单） |
| | `manifest_missing_entry` | warning | 卡存在但 manifest 未登记（跑 `--sync`） |
| | `manifest_dangling_entry` | warning | manifest 有条目但卡文件缺失，或 type 不符 |
| **raw / adapter 四 rule（互补）** | `raw_lost` | warning | 卡 `raw_hashes` 指向的 raw 文件不存在（全源失联=可归档候选；部分失联=仅警告不归档） |
| | `raw_hashes_stale` | warning | raw 存在但 sha256 ≠ manifest 记录（raw 已改待重编） |
| | `raw_unanchored` | warning | raw 存在但无任何卡锚定（防派生卡漏记 `sources`） |
| | `adapter_stale` | warning | 卡锚定 raw 的 type 对应 `adapters/<type>.md` 当前指纹 ≠ manifest `adapter_version`（adapter 文档改动后存量卡待重编；与 `--plan` 双比对同判据） |
| **结构层护栏** | `raw_type_unknown` | warning | raw 路径首段 ∉ 6 类封闭集 |
| | `topic_structure` | warning | topic 三区结构缺区 |
| | `tag_near_dup` | warning | tag 大小写近重复（`domain/AI` vs `domain/ai`） |
| | `alias_conflict` | warning | 同一 alias（大小写不敏感）被 ≥2 卡声明（SCHEMA §4.4；plan 前置门 + lint 兜底） |
| **frontmatter 契约** | `missing_frontmatter` | error | 无 frontmatter 或缺必填字段 |
| | `summary` | warning | `summary` 含 `[[ ]]`（破坏 INDEX 纯文本孤儿规则） |
| | `stale` | warning | 自 `updated` 起超阈值天（按 tag 通配覆盖） |
| **元数据健康** | `confidence_collapse` | warning | `status=stable` 的卡中 >80% 为 high（见 7.5） |
| | `unresolved_conflicts` | info | 卡有未决 `conflicts` |
| | `conflicts_dead_link` | warning | `conflicts` 引用了已删卡 |
| | `tier1_eval_suggested` | info | `wiki/INDEX.md` 超 300 行（库规模到点），提示评估 Tier 1（运维向） |

整张表只有两条 `error`（`broken_link` / `missing_frontmatter`），其余是 `warning`（须处理但不阻断）或 `info`（提示）。几个设计点值得拆开看：

**raw 三 rule 的互补性 + adapter 漂移检测**。raw 与卡的关系有三个方向可能出错——卡指向不存在的 raw（`raw_lost`）、卡指向的 raw 内容变了（`raw_hashes_stale`）、raw 存在但没人指向它（`raw_unanchored`）。三条 rule 恰好覆盖三个失效方向，互不重复。第三条特别重要：派生卡（concept/query/howto）若忘了在 `sources` 里记 raw 路径，raw 就成无主孤儿，`raw_unanchored` 从 raw 侧反向兜住——否则 raw 静默漂移谁都不知道。`adapter_stale` 补上第四维：adapter 契约文件（`adapters/<type>.md`）改动后，存量卡的 `adapter_version` 潜伏陈旧——lint 与 `--plan` 双比对同判据，闭合「lint 0 finding ≠ raw/adapter 无漂移」的检测盲区。

**链接图只扫 `wiki/` 活跃集**。归档卡（`archive/`）既不计入入链、也不判 orphan，引用归档卡的活跃卡由独立的 `references_archived` 报告（而非 `broken_link`）——把「软删除」和「真断链」区分开，避免归档操作误触发一片断链告警。

**所有 hash 基于归一化行尾后字节**。`manifest_hash_stale` 与 `protocol_stale` 的比对口径是 `pathlib.Path.read_bytes().replace(b"\r\n", b"\n")`，免疫 Windows CRLF↔LF 漂移——这是为什么 compile/lint/manifest 三方能在 Windows 与 Linux 之间无缝协作（行尾非逻辑内容，归一后才能真正反映「内容是否变」）。

**一个易被忽视的边界**：lint 是被动工具——须有人跑才报。其中 `raw_lost` / `raw_hashes_stale` 只遍历 manifest **已登记**条目、对未注册的新 raw 静默（无对比对象）；但 `raw_unanchored` 扫描 `raw/` **全目录**、会把未编译的新 raw 当 orphan 报出（提示编译）。不过 raw **内容漂移**（同一文件被改）的全面检测仍只靠 `--plan` 主动算 sha256——「编译前必先 `--plan`」铁律不变，「lint 0 finding」也**不代表** raw 无改动。

> 📷 **截图占位｜图 6：lint 体检全绿（终端输出）**
> - 拍什么：`lint.py <vault>` 输出——`== lint 结果（共 0 条）==` / `汇总: 无 finding`
> - 取景建议：全绿是日常态、最有说服力；如想同时展示检测能力，可加拍一张对照图——人为改坏一张卡后 lint 报 `manifest_hash_stale`（可选第二张）
>
> ![图6：lint 0 finding 输出](images/fig6-lint-output.png)

### 7.4 两层分工：机器查结构，agent 查语义

把 23 条 rule 翻一遍会发现它们有个共同特征：**全是字符串/集合运算**——slug 在不在 manifest 里、hash 等不等、链接命中没命中、tag 大小写是否一致。这些事 Python 干得又快又确定。但有一类问题 Python 永远答不了：

| 语义层检查 | 为什么 Python 做不了 |
|------------|---------------------|
| **术语归一**：同概念异名是否应坍缩到同一卡 / 入 `aliases` | 需理解「这两个词指同一概念」 |
| **语义近重复**：两张卡讲的是否本质同一概念 | 字面不重复 ≠ 语义不重复 |
| **tag 合并/拆分建议**：一个 tag 过宽应拆、两个近义应合 | 需判断 tag 的语义边界 |
| **stale 复查**：`status=stale` 的卡内容是否仍旧 / 已被新卡覆盖 | 需读懂卡内容与新证据的关系 |

AGENTS §6 把这些显式划归「**agent 周期性跑的语义 lint**」，并刻意不写死触发周期与阈值（「随用随定」）。产出是报告/建议，破坏性自动修需显式开关——避免 agent 在没人盯时自作主张合并/拆分知识。

这个分工的洞察是：**不要用 LLM 去查 Python 能查的事，也不要用 Python 去查 LLM 才能查的事**。前者浪费 token 且不确定（每次判定可能不同），后者根本查不动。lint.py 把能确定的全部机械化，给 agent 卸载了 80% 的机械负担，让它专注于真正需要语义的 20%。

### 7.5 双轴元数据：status × confidence 正交，加防塌缩

每张卡有两枚看似都在描述「这卡可不可信」的元数据：`status` 和 `confidence`。本项目坚持它们**正交勿合并**（SCHEMA §7），因为它们回答的是两个不同的问题：

| 轴 | 回答的问题 | 驱动力 | 枚举 |
|----|------------|--------|------|
| `status` | 这卡**生命周期**走到哪了？ | 时间 | `draft` / `stable` / `stale` |
| `confidence` | 这卡的**证据**有多硬？ | 证据 | `high` / `medium` / `low` |

合并会丢信息。一张「定稿但内容存疑」的卡，合并后只能给一个值，丢失「定稿」或「存疑」之一；正交双轴下它是 `stable` + `low`，两个维度都清清楚楚。`decision` 卡更明显——它的 `decision-status`（`proposed`/`accepted`/`rejected`/`superseded`）与 `status`（生命周期）解耦，一张决策可 `accepted` 且 `stale`（决策被接受但内容已过期）。

**confidence 防塌缩**（SCHEMA §7.4）。confidence 由 agent 编译时按证据赋值（权威一手/学界定论→high、单一或二手→medium、存疑/推测/无引用→low），但 LLM 有「把一切都标 high」的讨好倾向——这在统计上会塌缩成一个无信息的常量。`lint.py` 的 `confidence_collapse` rule 做反向兜底：分母为 `status=stable` 的卡（排除 draft），若 >80% 为 high 就报警。这条 rule 守的不是单张卡，而是**整个库的元数据分辨率**——一旦 confidence 塌缩，这个字段对所有查询都失去过滤价值。

### 7.6 INDEX 机械重组：读 frontmatter 不走 LLM

`wiki/INDEX.md` 是全库的总目录，按 8 个 type 分组，每条目 = `slug + title + status + summary`。它的生成方式是本项目省 token 哲学的一个缩影：**由 `compile.py` 机械重组，读全库 frontmatter，不走 LLM**（SCHEMA §11）。

为什么要强调「不走 LLM」？因为 INDEX 是每次 `--commit` 后都要重组的高频产物，若交给 agent 读全库重写一遍，token 成本会随库增长线性爆炸。机械重组让 INDEX 的生成成本只跟卡数有关、跟模型无关——这是一次 O(N) 的文件扫描，不是一次 LLM 调用。

两个细节设计决定了它能长期运行：

- **纯文本罗列，不用 `[[ ]]`**。孤儿规则（§10.2）按静态 `[[wikilink]]` 数入链计数。若 INDEX 用 `[[slug]]`，每张卡都会被 INDEX 计 1 入链，孤儿规则直接失效。纯文本罗列绕开了这个污染。
- **人工批注守护区**。INDEX 是机械产物，但用户可能想往里加人工批注（如「本月重点阅读」）。`compile.py` 重生成前会抽取 `<!-- human-notes:start -->` … `<!-- human-notes:end -->` 标记对内容，重生成后再注回。标记对必须成对出现，不成对视为格式错误。这让「机械重组」与「人工批注」共存——机器不擦掉人写的东西，人也不破坏机器的重组。

INDEX 与 topic 枢纽页的静态成员列表是同一思想的两处应用：**凡是机器能机械重生的，绝不付 LLM token**。

> 📷 **截图占位｜图 7：INDEX.md——全库一张目录**
> - 拍什么：`wiki/INDEX.md` 在编辑器 / Obsidian 中的形态——按 8 个 type 分组、每卡一行内联 summary
> - 取景建议：VS Code 打开带语法高亮，或 Obsidian 阅读视图；体现「agent 一次读完全库目录」的密度感
>
> ![图7：INDEX 全库目录](images/fig7-index.png)

### 7.7 去 Claude 化三原则：协议为何能跨 agent

本项目的编译器协议（AGENTS.md）被设计成可被「任意 agent」读取——不绑定 Claude Code，Codex / openclaw / VS Code Agent Mode 都能照着跑。AGENTS §0 把这固化成三条写作纪律：

| 原则 | 不要写 | 要写 |
|------|--------|------|
| 主语中性 | "Claude Code 会…" | "**the agent** 会…" |
| 操作通用 | 依赖某 agent 专有工具 / skill | 通用文件读写 + `engine/*.py` |
| 能力分层 | 把 MCP 当必需 | 标为**可选增强**（不依赖） |

这三条背后是一个清晰的分层判断：

- **「会做什么」是协议层**（主语中性）——读卡、写卡、跑 engine、append journal，这些动作与具体 agent 无关，任何能读写文件、能跑 Python 进程的 agent 都能执行。
- **「用什么做」是工具层**（操作通用）——协议只假设「通用文件读写 + engine 脚本」，不假设任何 agent 专有能力。engine 是薄脚本（compile/lint 基本零第三方 import），刻意保持低门槛。
- **「能更好做什么」是增强层**（能力分层）——MCP 工具、web-reader、视觉模型等被标为「可选增强」，协议的正常执行不依赖它们。

这套分层的回报是协议的**可移植性**：编译器协议真相源（`.claude/skills/llm-wiki/protocol/AGENTS.md`）和卡片契约真相源（`SCHEMA.md`）都按这三条写成，任何新接入的 agent 只要能读 md、能跑 Python，就能接手编译/lint 工作流。本项目从而避免了「知识库被绑死在某个 agent 上」的风险——知识是资产，agent 是工具，工具会换代，资产必须能在工具间迁移。

这条原则还顺带解释了为什么 slug 字符集要锁死纯 ASCII `[a-z0-9-]`、禁用 Windows 保留名（`con` `prn` `aux` `nul` `com1`–`com9` `lpt1`–`lpt9` 等）（SCHEMA §4.1）——跨 agent 意味着跨平台（Windows 文件系统、Linux 服务器、各种 CI），slug 必须在所有文件系统上都合法。质量护栏不只是 lint rule，连 slug 命名都是护栏的一部分。

## 第八部分　人类使用手册：如何用 llm-wiki Skill

前七部分讲的是「系统是什么、为什么这样设计」；这一部分讲「人怎么用它」。一套知识库系统最终要在日常中被打开、被喂养、被查阅，并且不可避免地要面对源文档失效、协议演进、跨平台字符编码这些现实摩擦。llm-wiki Skill 把全部库管理能力收敛为 **5 个动词**，并辅以若干铁律与工作流，让上述日常操作有迹可循。

本部分面向「想上手使用」的技术读者：你已读过前面的架构与契约章节，现在要把 vault 跑起来。

### 8.1 准备：环境与初始安装

#### 8.1.1 两步 clone（双仓本质的必然）

项目是双仓结构——产品 repo（KB 管理能力 + 协议）与 vault repo（纯内容）互相独立、各自 commit、互不感知。这决定了新机器上必须分两次 clone：

```bash
git clone <product-remote> my-llm-wiki      # ① 产品 repo（含 .claude/skills/llm-wiki/）
cd my-llm-wiki
git clone <vault-private-remote> vault       # ② vault repo（私有，落在被忽略的 /vault/）
```

产品 repo 根的 `.gitignore` 必含 `/vault/`，让外层 git 完全无视 vault 子目录，避免 submodule 的「双提交、双同步」负担。vault 内部又有自己的 `.gitignore`，忽略 `.session/`、`.staging/`、`.ingest-in/`、`.cache/`、`.search/` 等运行期产物。

> 注意：根 `README.md` 的部分描述是 Phase V 解耦之前的旧版本（仍写 `vault/AGENTS.md`、`vault/.scripts/`）。Phase V 之后 vault 已退化为纯内容，**编译器协议真相源是 `.claude/skills/llm-wiki/protocol/AGENTS.md`**，一切以此为准。

#### 8.1.2 Obsidian + Dataview（必装）

用 Obsidian 直接把 `my-llm-wiki/vault/` 当 vault 根打开。嵌套 `.git` + 外层 gitignore 是标准模式，无副作用。

**Dataview 插件必装**。topic 型枢纽页（`wiki/topics/`）依赖 Dataview 实时刷新成员表，这是给人类看的「全貌视图」。但即便不装 Dataview，topic 页的**静态成员卡列表**（compile 机械双写）对 agent 仍然可读——Dataview 仅增强人类视图，不进入机器契约。这一点体现了贯穿全项目的「机器契约优先、人类视图增强」分层思想。

#### 8.1.3 config：每个 vault 一份运行配置

每个 vault 根目录有一份 `config` 文件（committed partial override，从 `templates/config.example` 复制并填值；残缺键回落 engine 内置 DEFAULTS）。它定义该 vault 的编译期行为参数：

| 键 | 含义 | 默认 |
|----|------|------|
| `model` | 编译时所用 LLM 名（按 your agent 实际填，仅记录用） | — |
| `api_endpoint` | API 端点（从环境变量取，不硬编码） | `${LLM_API_ENDPOINT}` |
| `compile_batch_limit` | 单次 `--commit` 的 raw 上限，超限 exit 非零 + 提示分批（不自动切） | `10` |
| `stale_days_default` | 卡自 `updated` 起超过此天数 → status=stale（纯时间驱动） | `90` |
| `domain_overrides` | 按 tag 通配覆盖 stale 阈值（如 `domain/ai/*: 60`，AI 领域变化快缩短周期） | — |

注意 `compile_batch_limit` 是 **advisory（建议性）**：超限只让 `--plan` 退出码非零并提示分批，并不阻断提交。session 可跨多个 batch（每 batch 后落 checkpoint 支持续编）——batch 是 commit 粒度、session 是续编粒度，二者不同。

#### 8.1.4 MinerU token（PDF/图片解析所需）

如果要让 ingest 吃 PDF 或扫描图片，需要 MinerU 精准解析 token（mineru.net → 头像 → API 管理 → 创建，免费，每天 1000 页）。配法任选其一：

- **Skill .env（推荐）**：复制 `.claude/skills/llm-wiki/.env.example` 为 `.claude/skills/llm-wiki/.env`，填 `MINERU_API_KEY=<token>`。ingest_front 启动时自动读（shell env 优先——已 export 的同名变量不被覆盖）。这种方式可随 repo 迁移，是首选。
- **shell env**：`export MINERU_API_KEY=<token>`（需重启 Claude Code 才继承 session）。
- **缺 token**：PDF/图片分支整支跳过并提示，Office/文本/md 分支不受影响——知识库仍可用，只是吃不了 PDF。

模型可选 `vlm`（默认，视觉语言模型）/ `pipeline`（传统管道），由 `MINERU_MODEL` env 控制。

### 8.2 cwd 契约（铁律）

> **所有 engine 调用的 cwd = 产品 repo 根，绝不 cd 进 vault。vault 由位置参数传给脚本。**

这条铁律几乎占了 Skill 入口文档的头条位置，原因是它不直观、却最容易让新手栽跟头。engine 脚本内部大量依赖两类相对路径：

1. **cwd 相对路径**——脚本用 `.claude/skills/llm-wiki/engine/...`、`protocol/...` 这类路径定位协议文件与自身。一旦 cwd 滑进 vault，这些相对路径全部失配。
2. **`git -C <vault>` 调用**——engine 通过 `git -C <vault-path>` 操作 vault 的 git。vault 由位置参数给，脚本才能正确拼出 `-C` 的目标。若 agent 以为「我已经在 vault 里了，不用再传」而省略位置参数，engine 会把空参数解析为产品 repo 根，写到错误位置。

因此 5 个动词一律形如 `python .claude/skills/llm-wiki/engine/compile.py <subcommand> <vault>`，`<vault>` 永远是显式位置参数。编辑卡片内容时则用绝对 / repo 相对路径调用 Edit/Write 工具。

### 8.3 五动词速查表

llm-wiki Skill 的全部入口只有 5 个动词，每个动词对应一个 ref 文档：

| 动词 | 何时用 | 调 engine（cwd=repo 根） | 看 ref |
|------|--------|--------------------------|--------|
| `bootstrap <new-path>` | 新建空 vault | `compile.py --bootstrap <new-path>` | refs/bootstrap.md |
| `ingest <vault>` | 吃新源 / 改源（四段编译） | `ingest_front.py` 归一化 → `compile.py --plan` → agent 编卡 → journal → `compile.py --commit <sid>` | refs/ingest.md |
| `lint <vault>` | 体检（23 条结构层 rule，含 protocol_stale 待重编清单） | `lint.py <vault>` | refs/lint.md |
| `curate <vault>` | 归档 / 恢复 / 改名 / 崩溃恢复 / 手工卡入册 | `compile.py --archive / --restore / --rename / --recover / --sync` | refs/curate.md |
| `query <vault>` | Tier 0 检索（只读 INDEX 沿双链） | 只读 `wiki/INDEX.md`（无 engine 调用） | refs/query.md |

记忆法：**bootstrap 建库、ingest 喂养、lint 体检、curate 运维、query 查阅**。前四个改 vault，query 只读。运维族（curate）刻意不走 staging/journal/commit——它们是「直接操作文件系统 + manifest」的运维向命令，原子性靠 manifest 的 write-temp + rename 最后写保证。

### 8.4 工作流 A：从零建库

```
bootstrap <new-path>  ──►  得到空 vault 骨架
        │
        ▼
   ingest 第一份源  ──►  产出首张卡 + INDEX 雏形
        │
        ▼
     lint <vault>    ──►  确认结构无 finding，进入日常态
```

**第 1 步：bootstrap。** 在 cwd=repo 根下跑：

```bash
python .claude/skills/llm-wiki/engine/compile.py --bootstrap <new-vault-path>
```

产出空 vault 骨架（确定性，不调 LLM），目录树如下：

```
<new-vault>/
├── raw/{web,paper,code,chat,doc,video}/   # 6 类 raw type 子目录
├── wiki/
│   ├── {8 种 card type 子目录}/            # concept/entity/source/topic/comparison/howto/decision/query
│   ├── INDEX.md          # 空（"# INDEX"）
│   └── log.md            # 空（"# log"）
├── .compile-manifest.json   # 空 manifest
├── config                # 从 templates/config.example seed
├── .gitignore            # 忽略 .session/.staging/.ingest-in/.cache/.search/
└── .git/                 # bootstrap 末尾自动 git init（独立 repo）
```

> INDEX.md 与 log.md 落在 `wiki/` 下而非 vault 根——这与 query 动词读 `wiki/INDEX.md`、commit 向 `wiki/log.md` 追加是同一份契约，全项目一致。

随后把新 vault 加进产品 repo 根 `.gitignore`（如 `echo /new-vault/ >> .gitignore`），让它作为独立 git repo 存在，对齐双仓约定。

**第 2 步：ingest 第一份源。** 见工作流 B。

**第 3 步：lint 确认。** `lint.py <vault>` 跑一遍，初始空库应无结构层 finding。之后进入日常态。

### 8.5 工作流 B：日常入库新文档（ingest 四段）

这是最高频的工作流，对应编译四段（AGENTS §1）。完整数据流：

```
┌─────────────────────────────────────────────────────────────────────┐
│  原始输入（pdf / office / 图片 / md / URL / 文件夹）                   │
└──────────────────────────┬──────────────────────────────────────────┘
                           ▼
        ① ingest_front.py 归一化（确定性管道，不烧 token）
        ─ pdf/图片 → MinerU 精准解析（需 token）
        ─ office/文本 → markitdown subprocess
        ─ md → 拷
        产 .ingest-in/<stem>.md + .images/ + _index.json
                           ▼
        agent 读 _index.json → type 识别（6 选 1）→ 按 adapter 去 chrome
        → B2 布局写 raw/<type>/<id>/...  （--place-raw-images 落图）
                           ▼
        ② compile.py --plan → 算 sha256 + adapter_version
        → 输出待编译清单（未变跳过；alias 冲突前置）
                           ▼
        ③ agent 按 AGENTS 四段②编卡：1 主卡 + 更新关联卡
        → 写 .staging/<slug>.md
        → 每卡 append .session/<sid>.jsonl 一行 journal
                           ▼
        ④ compile.py --commit <sid> → 校验 content_hash==journal 且文件存在
        → os.replace 原子落盘 wiki/ + 更新 manifest + 重组 INDEX + 追加 log + 清空 journal
```

**第①段——接 raw（归一化前端）。** 异构格式先归一化成标准 `raw/<type>/<id>.md`：

- **文件/文件夹**：`python .claude/skills/llm-wiki/engine/ingest_front.py <input> <vault>` 自动归一化，产 `<vault>/.ingest-in/<stem>.md` + `.ingest-in/<stem>.images/`（有图时）+ `.ingest-in/_index.json`（每条含 `images_count`）。agent 读清单后做 type 识别（6 选 1，分不清落 `doc`），按 `protocol/adapters/<type>.md` 去 chrome + 提元数据，再按 **B2 混合布局**写 raw。
- **URL**：agent 调 `mcp__web-reader__webReader(url)` → 按 `adapters/web.md` 清洗 → 写 `raw/web/<id>.md`。

B2 布局的关键规则：`images_count > 0` 写 `raw/<type>/<id>/index.md`（目录式），并调 `ingest_front.py --place-raw-images <vault> <stem> <type> <id>` 把图落到 `raw/<type>/<id>/images/`；`images_count == 0` 写扁平 `raw/<type>/<id>.md`，不调 helper。

> 这里有个容易踩的细节：`<stem>` 与 `<id>` 不是一回事。`<stem>` = `.ingest-in/<stem>.md` 的 stem（原文件名，**含空格/中文/()** 等特殊字符原样）；`<id>` = agent 起的 raw slug（仅 `[a-z0-9-]`）。helper 靠 `<stem>` 定位 `.ingest-in/<stem>.images/` 图源目录，传错（如传成 slug）就找不到目录、静默 no-op、图断。

关于 **orphan 图**（MinerU 提取但 md 未引用的图）：这是预期行为。MinerU 对 PDF 表格做双轨——原图存 `images/`、内容转 HTML `<table>` 入 md，故 md 不回引表格原图（文本表格利于全文检索 + LLM 摘要）。`--place-raw-images` 全量落盘含 orphan，保留作人类查阅的证据。agent 不必把表格型 orphan 当漏引用排查；仅当 orphan 明显含独立信息（纯截图/流程图、md 无等价文本）才需关注。

**第②段——plan（铁律：编译前必先 plan）。**

```bash
python .claude/skills/llm-wiki/engine/compile.py --plan <vault>
```

算每份 raw 的 sha256 + adapter_version，输出待编译清单。未变的跳过（避免重复烧 token），alias 冲突前置检测，batch/journal/staging 残留也在此暴露。**「编译前必先 plan」是铁律**——跳过 plan 直接编卡会失去变更检测与冲突前置，是新手最易犯的流程错误。

> 📷 **截图占位｜图 4：compile --plan 待编译清单（终端输出）**
> - 拍什么：`compile.py --plan <vault>` 的终端输出——to_compile 待编译清单、skipped（已编译增量跳过）、`batch_limit` 生效值、`journal_residue` / `staging_residue` 残留检查
> - 取景建议：VS Code / Windows Terminal，中文输出正常（引擎已内置 UTF-8 处理）；用新批入库前的真实运行——to_compile 非空、skipped 列表长，增量编译的对比感最强
>
> ![图4：plan 待编译清单输出](images/fig4-plan-output.png)

**第③段——agent 编卡。** 按 `protocol/AGENTS.md` 四段②执行：主卡落 staging 后**必跑** `compile.py --find-related <slug> <vault>`（**第 0 步**）出既有卡候选清单，四个动作从清单出发——a 主卡 / b 分层建模（三信号合取判据，全满足才提炼 concept）/ c 网络融入（与既有卡语义整合）/ d 关联卡反链（**优先走 `--append-related`**：engine 机械命令一条龙——乐观锁 + staging + journal + hash，遇既有 staging 自动并入）。每张写/改的卡落到 `<vault>/.staging/<slug>.md` 后，调 `compile.py --journal-append <sid> <card> <action> [--raw] [--tokens] [--model] <vault>` 记 journal——agent 只声明 card/action/raw/tokens/model，**hash 由 engine 按归一口径计算**，不手写 jsonl、不手算 sha256。confidence 按 AGENTS §4。

**第④段——commit（原子提交）。**

```bash
python .claude/skills/llm-wiki/engine/compile.py --commit <sid> <vault>
```

提交前先校验：重算磁盘 content_hash == journal 记录且文件确实存在；通过后 `os.replace` 原子落盘到 `wiki/`、原子更新 manifest、重组 INDEX、追加 log、清空 journal。提交卡写当前 protocol_version——这决定了它何时会进入 protocol_stale 清单。

> 📷 **截图占位｜图 5：compile --commit 原子提交（终端输出）**
> - 拍什么：`compile.py --commit <sid> <vault>` 输出——committed 卡清单（新卡与既有卡反链更新混列）、`skipped (0)` / `suspect (0)` 双零
> - 取景建议：与图 4 同一期终端会话连拍，体现「plan → 编卡 → commit」完整闭环；多卡批量（十几行 committed 清单）信息量最足
>
> ![图5：commit 提交结果输出](images/fig5-commit-output.png)

### 8.6 工作流 C：源文档变更与删除

raw 是知识库的根，源文档会变（修订版）、也会消失（链接失效、文件删除）。llm-wiki 的同步机制是「被动报 + 主动 plan」双保险：

| 情况 | lint 报什么 | 含义 | 处置 |
|------|------------|------|------|
| raw 文件存在但 sha256 ≠ manifest 记录 | `raw_hashes_stale` | 源文档被改了 | 重跑 ingest（plan 会标 to_compile）或手工修卡后 commit |
| raw 文件失联 | `raw_lost` | 源文档被删/挪走 | 单源卡 → `curate --archive`；多源卡 → 修 sources 后重编 |
| raw 存在但无卡锚定 | `raw_unanchored` | 派生卡漏记 sources | 补 sources 字段，或确认该 raw 确为孤立源 |

**关键认知：lint 0 finding ≠ raw 无改动。** lint 是被动扫描——它只看**已注册进 manifest 的 raw**。如果你新塞了一份 raw 进 `raw/` 但还没编译成卡，lint 不扫它，自然不报。`--plan` 才是 raw 同步检测的唯一「自动」入口：每次编译前算 raw sha256 vs manifest，覆盖已注册全量，不依赖人记得。所以健康习惯是：**改了 raw 后，先 plan 再判断**，而不是只看 lint。

当 raw 全源失联、单源卡需要软删除时：

```bash
python .claude/skills/llm-wiki/engine/compile.py --archive <vault>            # dry-run 先看
python .claude/skills/llm-wiki/engine/compile.py --archive --apply <vault>    # 确认后执行
```

归档把卡移到 `archive/`、manifest 标 `archived: true`，是软删除（可恢复）。恢复用 `--restore <slug> <vault>`。改名用 `--rename <old> <new> <vault>`，它会迁移 manifest 条目 + 全库替换 `[[old]]`→`[[new]]` + 把旧 slug 进 aliases，保证既有双链不断。

### 8.7 工作流 D：日常查阅（query）

这是整个系统设计的 payoff 时刻——查询零检索、零延迟、确定性。Tier 0 检索流程极简：

```
读 <vault>/wiki/INDEX.md  ──►  每条内联 summary（agent 一次读完全库目录）
        │
        ▼  沿 [[slug]] 双链精读相关卡
     甜点区规模内无需向量
```

`INDEX.md` 由 compile 机械重组（读全库 frontmatter，不走 LLM），每条内联 summary，所以一次读 INDEX 就拿到全库的「目录 + 摘要」。agent 据此判断该沿哪些双链精读，在甜点区规模（个人/小团队知识库）内完全不需要向量检索。

人类查阅则用 Obsidian：
- **图谱视图**看全局拓扑（raw 节点被 `-path:raw/` filter 隐藏，但不影响 link 可点性）；
- **双链漫游**沿 `[[slug]]` 在卡间跳转；
- **topic 枢纽页**（`wiki/topics/`）作为主题入口——它有静态成员列表（agent 可读）+ Dataview 表（人类扫全貌）+ 核心导读嵌入（人类精读）三区结构。

query 动词不改 vault，零副作用，可随时跑。语义路由 / 向量 Tier 1+ 属未来工作（触发条件未达）。

### 8.8 协议升级后迁移

协议（AGENTS.md / SCHEMA.md）会演进。protocol_version = sha256(AGENTS.md + SCHEMA.md)（行尾归一），是卡编译时的协议指纹。协议一变，全库既有卡的 protocol_version 就过期，落入 `protocol_stale` 清单——这就是「待重编清单」。

迁移分两条路径，按「协议变更是否影响卡的编译内容判定」择一：

```
改 protocol/AGENTS.md 或 protocol/SCHEMA.md
        │
        ▼
lint <vault>  ──►  protocol_stale 列出所有落后卡
        │
        ├─►【内容相关路径】对清单中的卡重跑 ingest
        │       （plan 会因 protocol 变 → 标 to_compile；或手动重写 staging + commit）
        │       → commit 后该卡 protocol_version 刷新、掉出清单
        │
        └─►【纯戳对齐路径】只刷指纹、不重编内容
                python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version --force <vault>
                → 批量把所有落后条目的 protocol_version 刷成当前，清单清空
```

- **内容相关路径（重跑 ingest）**：协议改动触及选卡、字段、confidence 等影响卡片内容的规则时走这条——让 agent 按新协议重新评估并重写卡片，是内容正确的迁移。
- **纯戳对齐路径（`--migrate-protocol-version --force`）**：协议改动只是字节级指纹变化、不影响卡片内容判定时走这条——它只把落后条目的 `protocol_version` 戳刷成当前，不重编内容、不调 LLM，是项目协议升级后批量回填、清空清单的常用快捷操作。

`--migrate-protocol-version` 不带 `--force` 时是另一种语义：只给**完全缺失** protocol_version 字段的历史条目补当前值（幂等 backfill），不触碰已存在（即便过期）的条目。三种用法各司其职，注意区分。

### 8.9 常见排错

#### (1) cwd 进了 vault，engine 各种失配

**症状**：engine 找不到 `protocol/`、`compile.py` 报路径不存在、或 manifest 写到了错误位置。
**原因**：违反 cwd 契约（§8.2）。engine 的 cwd 相对路径与 `git -C <vault>` 都假设 cwd=产品 repo 根。
**处置**：检查当前 shell 是否 `cd` 进了 vault；所有 engine 调用都应从 repo 根发起，vault 由位置参数给。

#### (2) Windows 控制台 GBK 乱码

**症状**：在 Windows 下跑 engine 脚本，stdout 输出中文乱码或抛 `UnicodeEncodeError`（GBK 编码无法表示某些字符）。
**原因**：Windows 控制台默认用 GBK 代码页，Python 默认按平台编码写 stdout。
**处置**：engine（compile / lint / ingest_front）内部已有 `_ensure_utf8_stdio` 在 Windows 上自动把 stdout/stderr 切到 UTF-8（Linux 下 no-op）。若仍有问题，手动设环境变量：`export PYTHONIOENCODING=utf-8`（或 Windows 下 `set PYTHONIOENCODING=utf-8`）。

#### (3) batch limit 报错但不知道是否阻断

**症状**：`--plan` 退出码非零、提示「超 compile_batch_limit，建议分批」，担心提交失败。
**原因**：`compile_batch_limit` 是 advisory——超限只让 plan 退出码非零（便于脚本检测）并提示分批，**不阻断**提交流程，也不自动切批。
**处置**：按提示把大批次拆成多个 batch，每 batch 后落 checkpoint 支持 session 续编。也可临时调高 config 的 `compile_batch_limit`。

#### (4) Obsidian 浏览后 lint 报 hash stale

**症状**：只是在 Obsidian 里翻了翻卡片，lint 却报 `manifest_hash_stale` 或 `raw_hashes_stale`。
**原因**：分两种。若是单纯行尾差异（Obsidian 在某些设置下可能改 CRLF↔LF）——本项目所有哈希基于**归一化行尾后字节**（`read_bytes().replace(CRLF→LF)`），单纯行尾漂移不会触发 stale，这一类已免疫。若仍报 stale，多半是某个 Obsidian 插件**自动改了文件内容**（自动补 frontmatter 字段、格式化正文、改 quote 符号等），那是真实内容变更。
**处置**：检查 Obsidian 是否开了自动格式化 / lint 插件 / frontmatter 自动补全；关掉对 vault 目录的自动改写即可。确认无误改后，按标准流程重跑 ingest 或用对应 curate 命令收敛 manifest。

#### (5) lint 0 finding 但 plan 仍报 to_compile

**症状**：lint 全绿，但 `--plan` 仍说有待编译项。
**原因**：这是设计行为而非 bug。lint 只扫**已注册**进 manifest 的条目；新塞进 `raw/` 但尚未编译成卡的源，lint 看不见。plan 是 raw 同步检测的唯一自动入口，覆盖已注册全量 + 算 sha256 对比。
**处置**：信任 plan 的判断，按清单 ingest；不要把「lint 0 finding」当作「raw 无改动」的证据。

---

掌握这 5 个动词、1 条 cwd 铁律、4 条工作流与若干排错点，就具备了日常运维一个 llm-wiki vault 的全部操作面。背后的契约（SCHEMA 卡片字段、AGENTS 编译协议）决定了「编出来的卡长什么样」，而本部分决定了「你怎么把卡编出来、养下去、查得到」。

## 第九部分　仓库结构与上手速查

前面八个部分拆解了 my-llm-wiki 的设计理念、编译流水线、哈希体系与协议契约。本部分把视角拉回工程地面：仓库长什么样、关键文件各管什么、新机器上如何一步步跑起来。如果你只读一节就想开始动手，本部分就是入口。

### 双仓结构：产品与内容各管一摊

my-llm-wiki 刻意拆成两个**互相独立**的 git 仓库，而不是一个含 submodule 的单仓。这是理解整份目录树的起点。

| 仓库 | 路径 | 内容性质 | 远端建议 |
|------|------|----------|----------|
| 产品 repo | 仓库根 | KB 管理能力（engine + 协议 + adapters）+ 开发文档 + 测试；`src/` 在 Path A 保持空 | 公开或私有均可 |
| vault repo | `vault/`（被根 `.gitignore` 的 `/vault/` 忽略） | 纯内容：原始层 + 编译层 + 归档层 + 清单 + 运行配置 | **私有**（个人知识） |

两者独立 commit、独立 push、互不感知。为什么不用 git submodule？因为 submodule 会在每次内容改动时强制产品 repo 也跟着提交一次元数据变更——而本项目的 vault 改动频率远高于产品 repo（每入库一篇文档都要 commit），用 submodule 会让产品 repo 的历史被噪音淹没。两仓独立 + 一个 `.gitignore` 排除规则，是更干净的解耦。

### 产品 repo 目录树

```text
my-llm-wiki/                      # 产品 repo（本仓库）
├── CLAUDE.md                     # 项目开发宪法（语言铁律 / 项目概述 / 开发约定 / 工作规范）
├── README.md                     # ⚠ Phase V 前的设置文档，部分过时（详见下文「与 README 的关系」）
├── src/                          # Path A 下保持空（预留给 Path B 产品化）
├── tests/                        # engine 单测 + L2 集成
│   ├── test_compile.py           #   compile.py 全分支测
│   ├── test_lint.py              #   lint.py 23 rule 测
│   ├── test_ingest_front.py      #   ingest_front 归一化测（契约）
│   ├── test_ingest_front_integration.py  #   L2 真跑 MinerU/markitdown
│   ├── fixtures/                 #   测试 fixtures
│   ├── conftest.py               #   pytest 配置 + 共享 fixture
│   └── requirements-dev.txt      #   开发依赖
├── docs/                         # 契约 / 计划 / 复盘 / 手册（开发期文档，不随 Skill 迁移）
│   ├── superpowers/specs/        #   设计 spec（权威契约）
│   ├── superpowers/plans/        #   实施计划
│   ├── backlog/                  #   待办与技术债登记册
│   ├── prompts/                  #   开发流程手册
│   ├── guides/                   #   源数据准备等操作指南
│   ├── LEARNINGS.md              #   踩坑预警
│   └── design-draft.md           #   调研稿（历史）
└── .claude/skills/llm-wiki/      # ★ 单一 Skill：KB 管理能力全部在此
    ├── SKILL.md                  #   Skill 入口（5 动词分发表 + cwd 契约）
    ├── engine/                   #   薄脚本（Python，stdlib 优先）
    │   ├── compile.py            #     plan/commit/sync + archive/restore/rename/recover/bootstrap + 编排命令（journal-append/append-related/find-related）
    │   ├── lint.py               #     23 条 rule 的机械复验
    │   └── ingest_front.py       #     异构文档归一化前端（+ --normalize-md）
    ├── protocol/                 #   协议真相源（编译器读这里，agent 无关）
    │   ├── AGENTS.md             #     ★ 编译器协议（四段编译 + 选卡 + confidence）
    │   ├── SCHEMA.md             #     ★ 卡片契约（8 type / 三轴分类 / 字段 / slug 规则）
    │   └── adapters/             #     6 种 raw type 的解析桩（web/paper/code/chat/doc/video）
    ├── refs/                     #   动词操作手册（bootstrap/ingest/lint/curate/query）
    ├── templates/                #   配置模板（config.example）
    ├── .env.example              #   Skill 敏感配置模板（MinerU token 等，committed）
    └── .env                      #   实际敏感值（被 .gitignore 忽略，不入仓）
```

几个值得强调的取舍：

**`src/` 为何保持空。** 项目当前走 Path A——「编译器即 agent 本身」（Claude Code / Codex / openclaw 都行），engine 是薄脚本，不需要框架级产品代码。`src/` 预留给 Path B（未来可能的产品化路径），现在留空是有意的占位，不是疏漏。

**测试在 `tests/` 不在 Skill 内。** engine 是产品代码，其测试属于产品 repo 的质量门；Skill 打包的是可分发的运行时单元（engine + protocol + refs + templates），不含开发期测试。这样 Skill 作为一个整体可被复制到任意产品 repo 位置独立工作（也呼应下文的 Skill 自闭环铁律：不依赖外部 `docs/`）。

**`docs/` 不随 Skill 迁移。** Skill 的说明文档（AGENTS/SCHEMA/adapters/refs/SKILL）**禁引用项目 docs**——内容必须自闭环。这是 Phase V 之后定下的铁律：vault 内容与 KB 能力解耦后，Skill 必须能脱离 `docs/` 独立解释自己，否则迁移会断链。`docs/` 是开发期的内部文档（spec、计划、踩坑登记），读者是开发者，不是协议消费者。

### vault 目录树

```text
vault/                            # vault repo（独立 git，纯内容）
├── raw/                          # 原始层（按 raw type 分目录，封闭 6 类：SCHEMA §2.5）
│   ├── web/ paper/ code/ chat/ doc/ video/   # doc 兼任本地办公文档主类 + 通用兜底
│   └── 布局：<type>/<id>.md（扁平/无图）或 <type>/<id>/{index.md,images/}（B2/带图）
├── wiki/                         # 编译层（按 card type 分目录，8 类 1:1 映射）
│   ├── concepts/ entities/ sources/ topics/
│   ├── comparisons/ howtos/ decisions/ queries/
│   ├── INDEX.md                  #   ★ compile 机械重组（读全库 frontmatter，不走 LLM）
│   └── log.md                    #   提交日志（append-only）
├── archive/                      # 归档层（软删除卡落点；首次 --archive 时按需创建）
├── .compile-manifest.json        # ★ 全库清单（card slug 为主键，覆盖全库含手写卡）
├── config                        # 运行配置（committed partial override，残键回落 DEFAULTS）
├── .gitignore + .gitattributes   # 忽略运行期产物 + 行尾归一（* text=auto eol=lf）
├── .session/ .staging/ .ingest-in/   # 运行期临时区（被 .gitignore 忽略）
└── .obsidian/                    # Obsidian 工作区配置（图谱 filter 等，随库分发）
```

vault 里**没有治理 markdown**——没有 `vault/AGENTS.md`、没有 `vault/CLAUDE.md`、没有 `vault/.scripts/`。这是 Phase V 解耦的关键结果：vault 退化为纯内容，治理能力全部上提到产品 repo 的 Skill。agent 进 vault 子目录操作时，靠已加载的 Skill 拿上下文，不靠 vault 内的 CLAUDE.md。

`.compile-manifest.json` 是整个体系的运行时真相源。它以 card slug 为主键，每条记录覆盖一张卡的完整元数据：`type` / `origin`（raw_path 或 manual）/ `raw_hashes` / `content_hash` / `adapter_version` / `protocol_version` / `last_session` / `updated` / `archived` / `archived_at`。lint 的多条 rule、plan 的待编译清单、commit 的乐观锁，全部基于这个文件比对。

`config` 是 committed 的 partial override——它**故意允许残缺**，缺失的键自动回落到 engine 内置的 `DEFAULTS`。这样 vault 可以只提交本库关心的 override（如 `model`、`compile_batch_limit`、`stale_days_default`、`domain_overrides`），而把通用默认值交给 engine 维护，避免每个 vault 都复制一份完整配置。

### 关键文件指针：读什么、何时读

整套体系里，**有两个文件是权威契约，一切以它们为准**：

| 文件 | 角色 | 何时读 |
|------|------|--------|
| `.claude/skills/llm-wiki/protocol/AGENTS.md` | **编译器协议真相源**（四段编译、选卡启发式、confidence、去 Claude 化原则） | agent 编卡前必读；协议升级后看它影响哪些 lint rule |
| `.claude/skills/llm-wiki/protocol/SCHEMA.md` | **卡片契约真相源**（8 type、6 raw type、三轴分类、字段定义、slug 规则、manifest 字段口径） | 写卡、改 frontmatter、加字段前必读 |

这两个文件是「协议」本身，agent 无关——Claude Code、Codex、openclaw、VS Code Agent Mode 读的都是同一份。这就是为什么它们在产品 repo 而非 vault：协议是产品级的能力定义，不是某一份个人知识的内容。

围绕这两个核心，其余文件分工如下：

| 文件 | 职责 | 典型读者 / 时机 |
|------|------|----------------|
| `.claude/skills/llm-wiki/SKILL.md` | Skill 入口；5 动词分发表 + cwd 硬约束 | 第一次用 Skill 时读；查「这个动词调哪个 engine」 |
| `engine/compile.py` | plan / commit / sync / archive / restore / rename / recover / bootstrap + 编排命令族（`--journal-append` / `--append-related` / `--find-related`）+ manifest 维护命令（`--rederive-raw-hashes` / `--migrate-protocol-version` 等） | 看编译/库管理实现；改哈希派生逻辑 |
| `engine/lint.py` | 23 条 rule 的机械复验（结构层，不调 LLM） | 看体检实现；加新 rule |
| `engine/ingest_front.py` | 异构文档（pdf/office/图片/网页）归一化 + `--normalize-md` 飞书型批量 md 归一 | 看 raw 生成；接新格式 |
| `protocol/adapters/<type>.md` | 6 种 raw type 各自的解析桩（web/paper/code/chat/doc/video） | 入库特定类型源前；扩 raw type 时（封闭集，慎加） |
| `refs/<verb>.md` | 5 个动词的详细操作手册（bootstrap/ingest/lint/curate/query） | 执行某动词前查具体步骤 |
| `templates/config.example` | vault config 模板（键清单见 SCHEMA §13） | bootstrap 新库时被自动 seed 为 `<vault>/config` |
| `.claude/skills/llm-wiki/.env.example` | Skill 敏感配置模板（MinerU token 等） | 配置 ingest 的 PDF/图片后端时复制为 `.env` 填值 |
| `CLAUDE.md`（根） | 项目开发宪法（语言、概述、约定、工作规范） | 改产品 repo 本身时先读 |
| `docs/superpowers/specs/2026-07-12-llm-wiki-design.md` | 设计蓝本（确定性契约） | 深入理解设计动机 |
| `docs/LEARNINGS.md` | 踩坑预警 | 实施任何改动前必读 |

一个常被忽略但极重要的硬约束：**所有 engine 调用的 cwd 必须是产品 repo 根，绝不 cd 进 vault**。vault 由位置参数传给 engine。一旦 cd 进 vault，engine 内的 cwd 相对路径与 `git -C vault` 调用会全部失效。这条契约写在 SKILL.md 顶部，是踩过坑后的铁律。

### 上手三步速查

新机器上从零到能编译，只需三步。

#### 第一步：clone（两仓，缺一不可）

因为双仓独立，新机器需要分别 clone：

```bash
git clone <product-remote> my-llm-wiki
cd my-llm-wiki
git clone <vault-private-remote> vault   # 落在被忽略的 /vault/
```

产品 repo 根的 `.gitignore` 已含 `/vault/`，所以 vault 的 `.git` 不会被外层仓库追踪。嵌套 `.git` + 外层 gitignore 是标准模式，无副作用。

> 如果是从零创建（没有现成 vault 远端），跳到下面「从零新建空库（bootstrap）」。

#### 第二步：装 Obsidian + 确认运行配置

`vault/config` 是 committed 的 partial override，随 vault 一起 clone 下来；新机器上按需编辑（例如改 `model` 名）。敏感值（API endpoint、MinerU token 等）**不写进 config**，走环境变量 / Skill 的 `.env`（模板见 `.claude/skills/llm-wiki/.env.example`）。仅当从零 bootstrap 新库时才需要从模板拷贝 config——而 bootstrap 已自动 seed，无需手工 cp。

用 Obsidian 直接把 `my-llm-wiki/vault/` 当 vault 根打开。**必装 [Dataview](https://github.com/blacksmithgu/obsidian-dataview) 插件**——topic 型枢纽页（`wiki/topics/`）的成员表依赖 Dataview 实时刷新。未装时 lint 会提示，但 topic 页的**静态成员列表**（编译期双写）对 agent 仍可用——Dataview 仅增强人类视图、非阻断。

建议在 Obsidian 的 graph filter 里加 `-path:raw/`，隐藏 raw 节点，让图谱聚焦在编译后的知识网络（不影响 source 卡里指向 raw 的 link 可点性）。

#### 第三步：ingest（吃第一篇源、跑通编译）

通过 Skill 的 ingest 动词触发四段编译（详见第四部分「编译流水线」）：

```text
ingest_front.py（归一化 raw）  →  compile.py --plan（出待编译清单）
        →  agent 按 AGENTS.md 编卡写 .staging/
        →  每卡 append .session/<sid>.jsonl
        →  compile.py --commit <sid>（校验 + os.replace 落盘 + 原子更新 manifest）
```

**铁律：编译前必先 plan。** 不可跳过 plan 直接编卡。plan 是 raw 同步检测的唯一「自动」入口——每次编译前它会算 raw sha256 对比 manifest，覆盖已注册全量。注意：**lint 报 0 finding 不代表 raw 无改动**。未注册的新 raw（手工塞进 `raw/` 但还没入库的）lint 不扫，只有 plan 会扫到。这是同步机制里最容易踩的坑。

#### 从零新建空库（bootstrap）

如果没有现成 vault，用 Skill 的 bootstrap 动词：

```bash
python .claude/skills/llm-wiki/engine/compile.py --bootstrap <new-vault-path>
```

它会一次性生成：`raw/{6 type 子目录}` + `wiki/{8 type 子目录}` + 空 `INDEX.md`/`log.md` + 空 `.compile-manifest.json` + 从 `templates/config.example` seed 的 `config` + `.gitignore`（瞬态目录排除）+ **自动 `git init`**。它不创建 `archive/`（首次 `--archive` 时按需生成），也不创建 `.gitattributes`（若要行尾卫生可自加，内容 `* text=auto eol=lf`）。最后把新 vault 路径加进**产品 repo 根**的 `.gitignore`（如 `echo /<new-vault>/ >> .gitignore`），以维持双仓独立、互不追踪。

### 与 README.md 的关系：本详解是当前真相

读者可能注意到本仓库根有一份 `README.md`。**需要明确：README.md 是 Phase V（Skill/vault 解耦）之前的设置文档，部分内容已过时**。具体表现：

- README 仍写「vault repo 含 `.scripts/` 胶水脚本 + `AGENTS.md` + `CLAUDE.md`」——这是 Phase V 之前的布局；解耦后 vault 已无治理 md，`.scripts/` 已搬入产品 repo 的 `.claude/skills/llm-wiki/engine/`。
- README 仍指向 `vault/AGENTS.md` 作为「编译器协议真相源」、`vault/wiki/SCHEMA.md` 作为「卡片契约」——当前真相是 `.claude/skills/llm-wiki/protocol/AGENTS.md` 与 `protocol/SCHEMA.md`。
- README 仍提「两份 CLAUDE.md（根 + vault/CLAUDE.md）」——当前 vault 已无 CLAUDE.md。

本部分（以及整份详解文档）描述的是 **Phase V 之后的当前真相**。当你看到 README 与本详解冲突时，以本详解为准；当本详解与 `protocol/AGENTS.md` / `protocol/SCHEMA.md` 冲突时，以那两个协议文件为准——它们是权威契约，是一切实现的最终裁决。

这种「README 落后于现状」的状态本身也是一种取舍：README 是给首次访客的入口文档，频繁改它成本高；而协议文件是给 agent 与开发者的活契约，每次升级都同步。把真相下沉到协议层、让 README 周期性追平，比让 README 时刻保真是更经济的安排。

---

*本文档由并行撰写 + 对抗审查工作流产出（9 部分 × write→review），并经主审汇编与成品审核。描述以 `protocol/AGENTS.md` 与 `protocol/SCHEMA.md` 为权威契约。*
