# BL-54/55 联合设计：raw 归档层 tag 体系（含前置前缀改名 BL-56）

> **vault 双 tag 命名空间 charter（`wiki/` + `raw/`）——BL-54 假 tag 压制 + BL-55 raw 分类导航**
> 版本：v1.1 ｜ v1.0：2026-08-21（设计定稿）/ v1.1：2026-08-23（对抗审查 14 项全吸收 + 两项设计拍板，见 §0.1）｜ 状态：**设计定稿待实施**
>
> **与主 spec 的关系**：本文是 [`2026-07-12-llm-wiki-design.md`](2026-07-12-llm-wiki-design.md) 的领域设计增量——新增 vault 双 tag 命名空间体系（主 spec §5.3 只规约了 wiki 卡 tag 命名规范）。SCHEMA §3 扩展、lint 23→27、commit 加统一盖章动作。凡与主 spec/SCHEMA 现文冲突处以本文为准。
>
> **来源**：[登记册](../../backlog/future-work-and-tech-debt.md) BL-54（raw 假 tag 污染 tag 面板）+ BL-55（raw 分类管理缺位）；2026-08-21 方案讨论定稿（用户逐项拍板：路线 1 / 改名先行 / 机械轴+语义投影 / 纯镜像）；2026-08-23 subagent 对抗审查（3C/6I/5M）+ 用户两项拍板（盖章时点统一 / 批 1 收敛路径）。

---

## 0. TL;DR

- **做什么**：① 前置批 BL-56——wiki 卡 tag 根前缀 `domain/` 全库改名 `wiki/`（sed + journal 记账 + 单 commit 收敛，engine 零新命令）；② 主体批 BL-54+55 合批——raw 文件 frontmatter 建立 tag 体系：**路径轴**（`raw/type|src|topic/…`，按落盘形态分档推导）+ **语义轴**（锚定 source 卡 tags 的**确定性投影**，`type=source` 判据）——两轴统一在 **commit / `--sync-raw-tags`** 两个时点由 engine 盖章（ingest 落盘零改动、agent 零新步骤）+ **CSS 白名单**压制 tag 面板假 tag（BL-54）+ lint 四新 rule 不变式保障 + 存量回填一条幂等命令。
- **为什么**：raw 是源证据层但同为人类用 Obsidian 浏览的对象——零 tag 即零分类导航（BL-55）；归档正文井号形态被 metadata cache 收进 tag 面板成假 tag（BL-54，`userIgnoreFilters` 实测无效）。两问题共享同一机制面（Obsidian 索引 × raw 层 × 保真/hash 约束），单向强耦合故联合设计；实施触面不同故分两批。
- **核心取舍**：① 语义轴不独立维护，是卡 tags 的投影（`wiki/X`→`raw/X`，剔除 `wiki/source/*`）——词表治理单点（wiki 侧）、agent 零新判断步骤、不变式可 lint；② 纯镜像 full-resync（不做手工附加白名单，YAGNI）；③ 盖章统一 commit/resync 时点（tag 与 manifest/INDEX/log 同为 commit 粒度产物，系统原子边界一致）；④ 假 tag 压制走 CSS 白名单（真 tag 必有前缀、假 tag 必裸形态的协议级确定性），不改正文（保真）。

### 0.1 v1.1 变更记录（对抗审查吸收，全部经独立复核确认）

| # | 发现（严重度） | v1.1 处置 |
|---|---|---|
| C1（Critical） | 批 1 sed 改卡后 manifest content_hash 无收敛机制，lint 0 验收不可达 | §4 增收敛编排：journal-append updated × N + 单 commit（用户拍板路径 b）；替代「新批量刷 hash 命令」否决入 §12 |
| C2（Critical） | raw 落盘三形态（语义树 / id 目录式 / 扁平，refs/ingest.md 既有规范），v1.0 路径轴只定义语义树 | §5.2 增形态判定与分档推导；§7 raw_tag_missing 判据按形态分档 |
| C3（Critical） | 「ingest 时 engine 盖章」无 engine 落点（落 raw 是 agent Write；主管道止步 .ingest-in） | §5.2/§5.3 盖章时点统一挪到 commit / --sync-raw-tags（用户拍板）；§9 触点补 refs/ingest.md + refs/lint.md |
| I4 | F4b「仅 source 型卡有 sources」为假——concept 卡 36/36 亦有；53 raw 被双卡锚定是现状非未来 | §2 F4 改写；§5.3 投影判据钉死 manifest `type=source` |
| I5 | normalize-md 重跑无条件覆盖 dest——tags 丢失 + hash stale | §11 增行：下次 commit/resync 自动恢复；急需时手动 --sync-raw-tags |
| I6 | tests「23 文件 249 处」不实（把 pyc 二进制计入） | §4 勘误为 2 个 .py 文件 134 处 |
| I7 | 批 2 触 pv 后缺 force migrate 验收 | §10 批 2 验收补两 vault force migrate |
| I8 | commit 内 log raw sha 与投影时序耦合 | §5.3 钉死顺序：盖章先于一切 raw sha 计算 |
| I9 | topic 改名编排顺序坑（rename 不动 tag-of/标题） | §4 钉死顺序铁律 sed→rename→refresh-topics |
| M10–M13 | 归档豁免无落点（raw 无归档机制）/ 全角冒号 sanitize / vault-test 触面漏盘 / log.md 历史行 | §7 删豁免句、§5.2 sanitize 补 `：`→`_`、§4 补 vault-test 触面、§4 补「log.md 历史行不动」 |
| — | 有利确认 | lint raw 全量遍历有既有先例（`raw_unanchored` rglob 跳 images）；manifest 反查 250 卡毫秒级；`tag_near_dup` 不扩池与代码现状一致；type 轴冗余论证实测加固（source 卡 tags 必含 `wiki/source/*` 项） |
| —（plan 期源码验证，2026-08-23） | journal-append 对 `updated` **硬要求 staging 卡存在**（compile.py:1091）；rename 只重写 wiki 卡内双链（staging 不在其扫描面） | §4 编排落定为：**rename 先行 → cp 全卡入 staging → sed 仅 staging（唯一模式 `domain/`→`wiki/`）→ journal × N → 单 commit**；`updated` bump 由 commit F5 检测实质变更自动执行，无需手工 sed |

---

## 1. 问题

### 1.1 BL-54：假 tag 污染

vault 即 Obsidian 库，`raw/` 下源文件同被 metadata cache 索引，归档文本中的井号形态全进 tag 面板：飞书话题标签串（`#归因分析#系统思维…`）、Task 编号（`#1 跑测试`、表格 `\|#1\|`）、十六进制色值（`#2ECC40`）、星号包裹标题（`**## 核心真理**`）。wiki 卡本身干净（全库 grep 实证，命中全在 raw）。已试无效：`userIgnoreFilters` 排除 `raw/**`——Obsidian 排除列表只影响搜索/快速切换，tag 面板统计走全库缓存，重启不消失（已当日还原配置）。逐文件改 raw 违反保真原则且每批要防。

### 1.2 BL-55：raw 分类管理缺位

raw 零 tag，专题/来源维度浏览只能靠目录树；raw 若直接复用 wiki tag（如 `domain/ai/agent`）会与知识卡 tag 体系互相污染（双计数、面板混层）。

---

## 2. 事实基座（2026-08-21/23 实测 + 对抗审查重验）

| # | 事实 | 验证方式 |
|---|------|----------|
| F1 | 248 张 wiki 卡 frontmatter tags **零例外**全 `domain/` 前缀；SCHEMA §3 协议锁定「嵌套命名空间、禁裸 tag」；wiki 正文无 inline tag（假 tag 形态 grep wiki 侧零命中） | grep + 审查重验 |
| F2 | 假 tag（`#1`、`#2ECC40`、`#归因分析`、`#一`~`#十`）**全部裸形态、全部在 raw** | 同上（F1+F2 ⇒「真 tag 必有前缀、假 tag 必裸」是协议级确定性，非巧合） |
| F3 | raw 已是归一化产物（自带 frontmatter：title/source_url/archived_via…，190 篇零 tags 键），ingest 加 tags 键与既有归一化同类先例，不打开新保真争议面 | 抽读 + 审查全量核 |
| F4 | manifest `raw_hashes` 按**卡条目**从 frontmatter `sources` 派生（`_derive_raw_hashes`）。**勘误（v1.1）**：「仅 source 型卡有 sources」为假——concept 卡 36/36 亦有 sources（2–3 源/卡）；**raw↔source 卡 1:1 仅在 source 型口径成立**（190 source 卡 sources 长度全=1），**53 个 raw 今日即被 source+concept 双卡锚定**（manifest 交叉实测） | compile.py + manifest 交叉 |
| F5 | Obsidian 无按目录关闭 tag 解析的原生开关（`userIgnoreFilters` 对面板无效）；CSS snippet 按 tag 名隐藏面板条目有社区先例（`.tag-pane-tag[data-tag=…]` 形态）但**当前版本 DOM 属性须本机实证** | 登记实测 + 社区检索 |
| F6（v1.1 增） | raw 落盘**三形态**并存（refs/ingest.md 既有规范）：语义树 `raw/<type>/<src>/<topic>/…/index.md`（主 vault 190 篇全此形，type 段 100% web、topic 段 11 值全干净无空格冒号）；id 目录式 `raw/<type>/<id>/index.md` 与扁平 `raw/<type>/<id>.md`（vault-test 实存：`raw/doc/agent-skill-harness-engineering/index.md`、`raw/paper/lewis2020.md`、`raw/web/contextual.md`） | refs/ingest.md + 两 vault find |
| F7（v1.1 增） | ingest 落 raw 主流路径是 **agent Write**（ingest_front 主管道止步 `.ingest-in/`，文件头注释明文「落 raw 由 agent 编排」）；engine 直写 raw 仅 `--normalize-md` 飞书流；`--place-raw-images` 仅带图 B2 形态被调且只落图 | ingest_front.py:9 + refs/ingest.md |

---

## 3. 总体方案与批次编排

```
批 1（BL-56）：前缀改名 domain/ → wiki/          ——sed + journal 收敛，纯机械迁移
批 2（BL-54+55 合批）：双根 charter + raw tag 机制 + CSS 白名单 + lint + 回填
```

- **为什么联合设计**：BL-54 的核心抉择「raw 是否继续被 Obsidian 当 md 索引」决定 BL-55 整个可行域；两问题共享保真/hash/每批可持续约束。分开设计极可能返工。
- **为什么分批实施**：触面不同（批 1 = wiki 侧内容 + 协议文本 + tests；批 2 = commit 机制 + raw + Obsidian 配置），各自可验收可回滚，符合批次纪律先例。
- **批间依赖**：批 2 的投影规则、CSS 白名单、回填均以 `wiki/` 为终态一次写成；回填必须在批 1 之后跑（否则语义轴投影出 `domain/` 还得二次重锚）。两批文件面不相交，但顺序不可颠倒。两批均触 pv、各自 force migrate（批 1 在 §4 步 5，批 2 在 §10 验收）。

---

## 4. 批 1（BL-56）：前缀改名 `domain/` → `wiki/`

**动机**：批 2 落地后 vault 语义上是两层——知识层 `wiki/` ↔ 源证层 `raw/`，根对称（tag 面板两根即两层）；且 `domain/` 对既有子命名空间 `domain/source/blog`（来源类型）、`domain/method`（内容性质）早已语义错位。改名协议合法：主 spec/SCHEMA 锁的是嵌套命名空间规范，根词 `domain` 只是首轮 ingest 存活的事实惯例（种子示例本就有 `status/*` 第二根，词表明示不预设）。

**触面（2026-08-21 盘点 / v1.1 勘误补全）**：

| 触面 | 量级 | 处置 |
|---|---|---|
| engine | **零改动** | 唯一字面量是 config 键名 `domain_overrides`（保留键名，语义为「tag 通配→stale 天数」，与根词无关）；lint tag 规则通用、stale override 数据驱动（审查逐字面量核过） |
| vault wiki 卡 | 248 文件 | 全卡 cp 入 `.staging/` 后 sed（唯一模式 `domain/`→`wiki/`，覆盖 tags 行/tag-of/标题 domain 字面；**`domain-*` 是 rename 写入 aliases 的历史名禁碰**）；`updated` 由 commit F5 检测 tags 实质变更自动 bump（§14） |
| vault topic 卡 | 11 文件 | engine `rename` **先行**（id/文件名/双链/manifest + 旧 slug 入 aliases）→ 内容字段随全卡 staging sed（tags/`tag-of`/标题）→ zone① 由 commit 内 F4 自动重生（无需单独 refresh-topics）。**顺序铁律：rename → cp staging → sed**——rename 只重写 wiki 卡内双链，staging 副本必须在其后制作才携带已重写双链 |
| 双链 | 30 处 `[[domain-…]]`（29 文件） | sed 随卡改 |
| INDEX / config 值 | INDEX 重生；`"domain/ai/*": 60`→`"wiki/ai/*": 60` | config 键名不动 |
| vault-test（v1.1 补） | 27 卡（tags 亦全 `domain/`）+ 3 topic 卡（domain-ai-agent/rag/training） | 同套编排覆盖两 vault |
| 协议文本 | SCHEMA ~33 行 + AGENTS 1 行（L81）+ `templates/config.example` | 触 pv → 两 vault force migrate |
| tests | **2 个 .py 文件 134 处**（v1.1 勘误：v1.0 的「23 文件 249 处」误把 pyc 二进制计入） | fixtures + 断言 sweep → pytest 282 复核 |
| log.md | 11 处 `domain-ai-*` 历史行 | **历史行不动**（append-only 账本，旧 id 悬空无害——lint 无 log card_ids 校验） |

**content_hash 收敛编排（v1.1 增，解审查 C1；用户拍板路径 b）**：

sed 是流水线外字节修改，改后每卡磁盘 hash ≠ manifest `content_hash` → `manifest_hash_stale` 会报满（~275 条两 vault），且现存命令无批量收敛能力（`migrate` 只刷 pv / `rederive` 明确不动 content_hash / `recover` 无 journal 可放 / `sync` 只注册新卡 / `commit` 需 journal 条目驱动）。收敛走**协议原生路径**：

```
步 1  rename 两 vault 全部 topic 卡（11+3 张）——rename 必须最先：它只重写 wiki 卡内
      [[old]] 双链，后续 staging 副本才能携带已重写双链
步 2  全卡 cp wiki → .staging/<slug>.md（journal-append 对 updated 硬要求 staging 存在）
步 3  sed 仅作用于 staging 副本、仅一条模式 `s|domain/|wiki/|g`——`domain-*` 是 rename
      写入 aliases 的历史名禁碰；updated 不手工 sed（步 5 的 commit F5 检测 tags 实质
      变更自动 bump，SCHEMA §14）
步 4  bash 循环 --journal-append <sid> <card> updated（hash 由 engine 算 staging 现值
      ——BL-44「agent 只声明」模式；子进程循环分钟级）
步 5  单次 --commit <sid>：F5 staging hash 校验 → updated 自动 bump → os.replace 落盘
      → content_hash 收敛 → F4 自动重生 topic 两区（refresh-topics 无需单独跑）
      → INDEX/log 自然更新 → log.md 记本批账
      （本 commit 0 新 raw，不受 compile_batch_limit 约束——plan 期验证）
步 6  协议文本 sweep → pv bump → 两 vault force migrate（在步 5 之后，避免与 commit 写
      manifest 交错）→ tests sweep → pytest
```

**已声明代价**：`updated` 全量 bump 到改名当天 → lint stale 时钟（90 天 / `wiki/ai/*` 60 天）**一次性全部重置**，其后两三个月内无卡报 stale。按 §14 语义这是「正确」而非「不得不」（tags 确实实质变了）。**否决的替代**（新 `--refresh-hashes` 批量刷 hash 命令 + 跳过 updated）：绕开 journal 使 log 账本留暗门（BL-53 刚收完账本口径）+ 卡字节变而 updated 不动违反 §14 + 制造「lint 0 但协议语义已破」盲区（BL-26/50 反复收口的类）+ 为一次性用途新增 engine 面——四失一得，弃。

**验收**：两 vault lint 0 finding / plan to_compile 0 + alias_conflicts 0 / pytest 282 passed + 5 skipped / commit 与 migrate diff 核验（变更行 = tags/updated/manifest hash+pv 对）/ Obsidian 实看 tag 面板顶层组 `wiki/`。

---

## 5. 批 2：raw tag 体系

### 5.1 双根 charter（SCHEMA §3 新增）

vault 的 tag 命名空间分两根，语义隔离：

- **`wiki/`**——知识语境归属（wiki 卡专用，即批 1 改名后的卡 tag 体系）；
- **`raw/`**——归档分类（raw 文件专用）。

两根互相禁止越界（lint `raw_prefix_collision` 兜底，见 §7）。真 tag 只活在 frontmatter `tags:` 键，正文 inline tag 形态一律非协议。

### 5.2 机制 A：路径轴（commit / resync 时 engine 统一盖章）

**盖章时点（v1.1 定稿，用户拍板）**：路径轴与语义轴（§5.3）**统一**在两个时点由同一个 engine 盖章函数执行——① `--commit` 流程开头（先盖章、后算账，见 §5.3 时序）；② `--sync-raw-tags` 独立命令（存量回填 / 词表治理 resync / 恢复，§8）。**ingest 落盘零改动**：agent 照旧 Write raw（不写 tags 键——refs/ingest.md 加一句说明防 agent 自作主张），批内流程 ingest→编卡→commit 一步不多（「零新 agent 步骤」为真）。tag 成为与 manifest/INDEX/log 同粒度的 commit 产物。

**形态判定与分档推导（v1.1 增，解审查 C2；对齐 refs/ingest.md 既有三形态规范 F6）**：

对 `raw/` 全量 rglob md（跳 images，`raw_unanchored` 先例）：

| 落盘形态 | 判定 | 产出路径轴 |
|---|---|---|
| 语义树 | 文件名 `index.md` 且父目录深度 ≥2：`raw/<type>/<src>/<topic>/…/index.md` | `raw/type/<type>` + `raw/src/<seg2>` + `raw/topic/<seg3>`（深度 ≥2 时 src/topic 恒同时存在） |
| id 目录式 | 文件名 `index.md` 且父目录深度 =1：`raw/<type>/<id>/index.md`（id 是 agent slug，非语义；**形态裁决**：深度 1 一律按 id 目录式——「浅树」与 id 式同形不可辨，该子判据作废） | `raw/type/<type>` |
| 扁平 | 文件名非 index.md：`raw/<type>/<id>.md` | `raw/type/<type>` |

```
例：raw/web/code秘密花园/AI_智能体/…/理论：Agent_Loop/index.md
      → [raw/type/web, raw/src/code秘密花园, raw/topic/AI_智能体]
    raw/doc/agent-skill-harness-engineering/index.md → [raw/type/doc]
    raw/paper/lewis2020.md                            → [raw/type/paper]
```

- **sanitize**：tag 段中空格/全角空格/全角冒号（`：`）→ `_`，其余 Obsidian tag 非法字符删除；sanitize 后为空 → **报错不落盘**（fail loud，对齐 normalize-md diff 校验先例）。规则钉进 SCHEMA。存量 topic/src 段实测全干净（F6），零触发。
- **幂等**：推导纯函数，重跑同值；tags 键值序固定（type→src→topic 固定序 + 语义轴字典序），字节稳定（BL-26 归一口径精神）。
- type 轴说明：超出用户陈述的最小需求（专题/来源）一档，但使投影剔除 `wiki/source/*` 的「冗余」闭环成立（source 卡 tags 实测必含 `wiki/source/*` 项——审查加固），且语义轴切片后可按 type 细分。id/扁平形态仅 type 轴是**分档降级**而非缺陷——其身份即 slug，src/topic 语义本不存在。

### 5.3 机制 B：语义轴 = 卡 tags 确定性投影（同盖章函数，纯镜像）

**投影规则（v1.1 修正判据）**：

> raw 语义 tag ≡ ∪(锚定该 raw 的 **manifest 条目 `type=source` 卡** frontmatter tags − `wiki/source/*` 前缀项)，逐项 `wiki/X` → `raw/X`。

**判据必须钉死 `type=source`**（审查 I4）：manifest 反查 raw 时，concept 卡条目同样持有 raw_hashes（F4 勘误：36/36 concept 卡有 sources，53 raw 今日即被双卡锚定）——若按「有 sources 字段/有 raw_hashes 引用」判，concept tags 会全量灌进语义轴，且随概念提取持续膨胀、与 mirror_drift 反复互洗。concept 卡 tags 描述的是**概念**的语境，raw 的文档级语义身份由其 source 卡定。多 source 卡共享 raw 现状 0 例，机制保留并集。

例：source 卡 tags `[wiki/ai/agent, wiki/tooling/openclaw, wiki/source/blog]` → 其 raw 得 `[raw/ai/agent, raw/tooling/openclaw]`。

**执行时序（v1.1 钉死，解审查 I8）**——commit 内顺序：

```
① 统一盖章（全 raw：路径轴按形态 + 语义轴按投影；与磁盘比对不同才写）
   → 触碰的 raw 立即刷新 manifest 中所有引用条目的 raw_hashes（含 concept 条目——现状 53 例双锚）
② 一切 sha 计算（log_raw_to_sha、本批卡 raw_hashes、content_hash）——全部读投影后字节，
   log 账本与 manifest 对同一 raw 记同一 sha（BL-53 口径不自相矛盾）
③ journal 处理 / 卡落盘 / INDEX / log / manifest 写（既有流程原样）
```

**纯镜像纪律**：语义 tag 永远 = 投影现值，commit/resync 全量重同步；手工/agent 不给 raw 加卡词表外的语义 tag（手改会被下次盖章洗掉）。要改 raw 语义 → 改锚定卡的 tags。扩展点（手工附加白名单）明确留待真实需求出现（YAGNI）。

**盖章与 normalize-md 重跑的交互（v1.1 增，解审查 I5）**：`--normalize-md` 重跑无条件覆盖 dest（`write_bytes`），已盖 tags 全被洗掉 + 字节变触发 `raw_hashes_stale`。处置：**下次任意 commit（全库幂等盖章）或 `--sync-raw-tags` 自动恢复两轴并刷新 hash**——恢复路径内建，无需人工对账；§11 已列。若重跑后立即需要 tags（不等 commit），手动跑一次 `--sync-raw-tags`。

### 5.4 词表维护模型（回答「词表在哪里维护」）

**没有中央词表文件，也不需要有**——真相源 = 全部 wiki 卡 frontmatter tags 的集合（SCHEMA §3 既定哲学：不预设、随用随长、lint 巡检近重复）。可维护性落点：

| 治理动作 | 做法 | raw 侧 |
|---|---|---|
| 增长 | 编译新卡用新 tag（既有协议，零审批） | 下次 commit 盖章自动跟上 |
| 改名/合并/拆分 | wiki 侧批量改卡 tags + 跑 `--sync-raw-tags` | 自动跟随，lint `mirror_drift` 归零即验证 |
| 日常巡检 | lint `tag_near_dup`（既有 rule，**不扩池**——纯镜像下 raw 无独立词表，投影不可能引入 wiki 池外的重复，扩池冗余且与代码现状一致） | — |

落地后 Obsidian tag 面板中 `wiki/` 组与 `raw/` 组即两套词表的实时全景视图。此治理闭环在 SCHEMA §3 补一句钉死。

---

## 6. 批 2：假 tag 压制（BL-54 本体）

### 6.1 CSS 白名单（主案）

- **实施首步 DOM 实证**：DevTools（Ctrl+Shift+I）检查 tag 面板条目实际 DOM 属性（社区先例指向 `.tag-pane-tag[data-tag=…]`，版本会变须本机实证）→ 据实写白名单 snippet：仅显示 `wiki/*` 与 `raw/*` 前缀条目，隐藏其余（F2：假 tag 全裸形态，全中枪）。
- **落点**：`vault/.obsidian/snippets/`——vault `.gitignore` 加 `!.obsidian/snippets/` 白名单例外（文件随库走；审查实测该一行在此 gitignore 模式下足够）；Obsidian snippet 开关存 `appearance.json`（每机本地），bootstrap 文档写一次性启用步骤。
- **备选**（实证不配合时降级，不预设）：Tag Index 类插件做策展面板（代价：插件依赖）；或退守「前缀可辨识容忍」+ 仅靠 lint 兜底（假 tag 可见但一眼可辨）。

### 6.2 残留缺口（已声明，接受）

CSS 只治 tag 面板：编辑卡时 tag **自动补全**仍会建议假 tag；`tag:` 搜索仍命中 raw 正文。彻底清净须 raw 退出索引（已评估为路线 2，牺牲 md 渲染浏览，弃）。

---

## 7. 批 2：lint 四新 rule（23→27）

| rule | 判据 | severity | 边界 |
|---|---|---|---|
| `raw_tag_missing` | raw 缺**其形态应产出的**路径轴（语义树需三轴；id 式与扁平仅需 type 轴——v1.1 分档，解审查 C2） | warning | raw 无归档机制、豁免不适用（v1.1：删 v1.0「归档区豁免」句，未来引入 raw 归档再补）；新落盘未 commit 的 raw 会报（已知良性窗口——SOP lint 验收在 commit 后） |
| `raw_semantic_missing` | **被 manifest `type=source` 条目锚定的** raw 缺语义投影 | warning | 只查 source 型锚定（concept 锚定不触发语义轴义务）；未编译 raw 零噪声 |
| `mirror_drift` | raw 语义 tag ≠ 锚定 source 卡 tags 现值投影 | warning | 不变式巡检——抓手改 raw / 管线 bug / 卡 tags 演进后未盖章；语义轴全缺让位 `raw_semantic_missing`（不双报） |
| `raw_prefix_collision` | raw 正文出现 `raw/` 或 `wiki/` 前缀的 inline tag | warning | BL-54 CSS 白名单漏网兜底（真 tag 只活在 frontmatter） |

`mirror_drift` 处置路径：resync 恢复（先 diff 看漂移方向判断是谁动的；纯镜像下 raw 侧手改一律恢复投影，语义诉求走改卡侧）。lint raw 全量遍历有既有先例（`raw_unanchored` rglob 跳 images），非新成本。

---

## 8. 统一盖章命令与存量回填

`--sync-raw-tags`（幂等 engine 命令，与 commit 内盖章同一函数），**三用合一**：

1. **存量回填**（批 2 一次性）：全 raw 按形态盖路径轴（190+两 vault 全部，含未锚定）+ 按 §5.3 投影盖语义轴（仅 source 锚定）；
2. **词表治理 resync**：wiki 侧 tags 批量变更后全量重同步；
3. **恢复**：normalize-md 重跑 / 任何意外洗掉 tags 后恢复。

机械要点：与磁盘现值比对不同才写（幂等，重跑零 diff）；触碰的 raw 同步刷新 manifest 全部引用条目 hash（含 concept 条目）；BL-53 式 diff 核验（变更行全部为 frontmatter `tags:` 行 + manifest hash 行）。manifest raw→卡反查在 250 卡量级毫秒级（审查实测确认）。**必须在批 1 之后执行**（投影以 `wiki/` 为词表）。

---

## 9. 协议与 engine 触点汇总（v1.1 补全）

| 触点 | 变更 |
|---|---|
| SCHEMA | §3 双根 charter + 投影规则定义（含 `type=source` 判据）+ 形态分档推导 + sanitize 规则 + 词表治理句；§2.5 raw type 轴关联 |
| AGENTS | 实质零新 agent 步骤（盖章全在 commit/resync）；ingest/commit 行为描述微调（说明盖章存在，agent 落 raw 不写 tags 键） |
| refs/ingest.md（v1.1 补） | 落 raw 编排处加一句「tags 键由 commit/`--sync-raw-tags` 机械生成，agent 不手写」 |
| refs/lint.md（v1.1 补） | rule 数同步（其现文停留在过时的 17，顺手修到 27） |
| engine/compile.py | commit 开头统一盖章（§5.3 时序）+ `--sync-raw-tags` 命令 + 盖章触碰 raw 的 manifest hash 刷新 |
| engine/lint.py | 四新 rule |
| vault `.gitignore` | `!.obsidian/snippets/` 白名单例外 |
| `.obsidian/snippets/` | 白名单 CSS（实证后落） |

**自闭环铁律**：上述 SCHEMA/AGENTS/refs 变更内容全部内联，禁引本 spec/登记册/LEARNINGS（Skill 文档自闭环约束，engine 脚本注释例外）。

---

## 10. 测试与验收

**pytest（表驱动，预计 282→289，7 新测）**：形态判定与路径轴推导（三形态 + 浅树 + CJK/空格/全角冒号 sanitize 边界 + 空段 fail loud）；投影函数（`type=source` 过滤/剔除集/多卡并集/纯镜像重同步）；盖章幂等（重跑零 diff）；commit 时序（盖章先于 sha 计算、log 与 manifest 同 sha）；lint 四 rule 判别性用例（形态分档/source-only 噪声面/mirror_drift/前缀撞车）。

**验收清单**：
- 批 1：§4 验收行。
- 批 2：两 vault `--sync-raw-tags` 回填 → lint 0 finding（含四新 rule）/ plan 0 / pytest 全绿 / **两 vault force migrate**（批 2 协议触点触 pv，v1.1 补——盲刷安全同 BL-53 论证：pv 行外不碰卡内容）/ Obsidian 实看（tag 面板仅 `wiki/`+`raw/` 两组、假 tag 不可见、`raw/` 组计数与回填清单一致）/ query 抽查照旧 / diff 核验（§8）。
- 真实链路验证：下个入库批次的 raw 在其 commit 后自然携带首个全轴 tag（不为验证造数据）。

---

## 11. 错误处理与边界

| 情形 | 处置 |
|---|---|
| sanitize 后 tag 段为空（目录名全非法字符） | 盖章报错不落盘（fail loud） |
| normalize-md 重跑覆盖 dest（v1.1 增） | 下次 commit / `--sync-raw-tags` 自动恢复两轴 + 刷新 hash；重跑后 lint 报 `raw_hashes_stale`+`raw_tag_missing` 是**正确信号**（指引跑 resync），非误报 |
| 盖章写盘中途失败 | commit abort（staging/journal 既有回滚面）；崩窗（raw 已写、manifest 未刷——幂等重跑不收敛）恢复 = `--rederive-raw-hashes`，lint `raw_hashes_stale` 报满即该窗口信号 |
| `mirror_drift` 报警 | resync 恢复 + diff 定责；语义诉求走改卡侧 |
| 新落盘 raw 未 commit 窗口期（v1.1 增） | 无 tag（外观：面板暂不收）——已知良性；lint 在窗口内跑会报 `raw_tag_missing`，SOP lint 验收在 commit 后 |
| Obsidian 升级改 DOM 致 snippet 失效 | 假 tag 重新可见（可见即察觉），实证流程重跑一次；lint 保障不受影响 |
| 未编译积压 raw | 仅路径轴（下次任意 commit 的全库盖章即补上）；`raw_semantic_missing` 不查 |

---

## 12. 非目标（明确排除）

| 项 | 排除理由 |
|---|---|
| raw 退出 Obsidian 索引（改扩展名/拆库） | 路线 2/3 已评估弃——牺牲 raw md 渲染浏览 / 动 vault 自包含契约 |
| tag 补全面与 `tag:` 搜索面的假 tag 清除 | CSS 只治面板；彻底清净须退出索引，与浏览目标冲突（§6.2 已声明接受） |
| raw 手工附加语义 tag（附加白名单） | 纯镜像纪律，YAGNI；扩展点明确，真需求出现再评 |
| 改 raw 正文（转义 `#` 等） | 保真原则 + 代码块内转义可见 + 逐 token 判定复杂，CSS 方案已覆盖面板面 |
| `domain_overrides` config 键名改名 | 语义为「tag 通配→天数」与根词无关，改名徒增 engine 变更面 |
| 存量 raw 语义轴由 agent 重判 | 投影全机械（manifest join），零 agent 介入 |
| ingest 时点盖章（v1.0 机制 A 原案） | 无 engine 落点（F7：落 raw 是 agent Write）且入口覆盖不全；统一 commit/resync 后「零新步骤」为真 |
| 新 `--refresh-hashes` 批量刷卡 hash 命令（v1.1 增） | 解批 1 收敛的替代路径，已否——log 账本暗门 + 违反 §14 + 「lint 0 ≠ 干净」盲区 + 新 engine 面（§4） |

---

## 13. 开放问题（实施期收口）

1. **DOM 实证结果**（§6.1 首步）——决定 CSS 白名单最终形态或触发备选降级。
2. 批 1 步 3–4 的脚本形态：248+27 次 `--journal-append` 子进程循环 vs 给 journal-append 加批量参数；单 commit 处理 0 新 raw 大 journal 的行为与 `compile_batch_limit` 交互——plan 期读 commit 代码验证后定。
3. rename 后 topic 卡 content_hash 由 rename/refresh-topics 机制刷新的确认（审查 I9 指出 rename 只改 id/aliases/双链/manifest——refresh-topics 重生是否重算 hash，plan 期验证）。
4. 路径轴命名（`type`/`src`/`topic`）如需微调，实施期一次性定稿进 SCHEMA（bikeshed 级，不回炉设计）。
