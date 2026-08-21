# BL-54/55 联合设计：raw 归档层 tag 体系（含前置前缀改名 BL-56）

> **vault 双 tag 命名空间 charter（`wiki/` + `raw/`）——BL-54 假 tag 压制 + BL-55 raw 分类导航**
> 版本：v1.0 ｜ 日期：2026-08-21 ｜ 状态：**设计定稿待实施**
>
> **与主 spec 的关系**：本文是 [`2026-07-12-llm-wiki-design.md`](2026-07-12-llm-wiki-design.md) 的领域设计增量——新增 vault 双 tag 命名空间体系（主 spec §5.3 只规约了 wiki 卡 tag 命名规范）。SCHEMA §3 扩展、lint 23→27、ingest/commit 各加一个机械盖章动作。凡与主 spec/SCHEMA 现文冲突处以本文为准。
>
> **来源**：[登记册](../../backlog/future-work-and-tech-debt.md) BL-54（raw 假 tag 污染 tag 面板）+ BL-55（raw 分类管理缺位），2026-08-21 方案讨论会话定稿（用户逐项拍板：路线 1 / 改名先行 / 机械轴+语义投影 / 纯镜像）。

---

## 0. TL;DR

- **做什么**：① 前置批 BL-56——wiki 卡 tag 根前缀 `domain/` 全库改名 `wiki/`（纯机械迁移，engine 零改动）；② 主体批 BL-54+55 合批——raw 文件 frontmatter 建立 tag 体系：**路径轴**（`raw/type|src|topic/…`，ingest 时 engine 从落盘路径机械推导）+ **语义轴**（锚定 source 卡 tags 的**确定性投影**，commit 时 engine 全量重同步，纯镜像）+ **CSS 白名单**压制 tag 面板假 tag（BL-54）+ lint 四新 rule 不变式保障 + 存量 190 篇一条幂等回填命令。
- **为什么**：raw 是源证据层但同为人类用 Obsidian 浏览的对象——零 tag 即零分类导航（BL-55）；归档正文井号形态被 metadata cache 收进 tag 面板成假 tag（BL-54，`userIgnoreFilters` 实测无效）。两问题共享同一机制面（Obsidian 索引 × raw 层 × 保真/hash 约束），单向强耦合故联合设计；实施触面不同故分两批。
- **核心取舍**：① 语义轴不独立维护，是卡 tags 的投影（`wiki/X`→`raw/X`，剔除 `wiki/source/*`）——词表治理单点（wiki 侧）、agent 零新判断步骤、不变式可 lint；② 纯镜像 full-resync（不做手工附加白名单，YAGNI）；③ 假 tag 压制走 CSS 白名单（真 tag 必有前缀、假 tag 必裸形态的协议级确定性），不改正文（保真）。

---

## 1. 问题

### 1.1 BL-54：假 tag 污染

vault 即 Obsidian 库，`raw/` 下源文件同被 metadata cache 索引，归档文本中的井号形态全进 tag 面板：飞书话题标签串（`#归因分析#系统思维…`）、Task 编号（`#1 跑测试`、表格 `\|#1\|`）、十六进制色值（`#2ECC40`）、星号包裹标题（`**## 核心真理**`）。wiki 卡本身干净（全库 grep 实证，命中全在 raw）。已试无效：`userIgnoreFilters` 排除 `raw/**`——Obsidian 排除列表只影响搜索/快速切换，tag 面板统计走全库缓存，重启不消失（已当日还原配置）。逐文件改 raw 违反保真原则且每批要防。

### 1.2 BL-55：raw 分类管理缺位

raw 零 tag，专题/来源维度浏览只能靠目录树；raw 若直接复用 wiki tag（如 `domain/ai/agent`）会与知识卡 tag 体系互相污染（双计数、面板混层）。

---

## 2. 事实基座（2026-08-21 实测）

| # | 事实 | 验证方式 |
|---|------|----------|
| F1 | 248 张 wiki 卡 frontmatter tags **零例外**全 `domain/` 前缀；SCHEMA §3 协议锁定「嵌套命名空间、禁裸 tag」；wiki 正文无 inline tag | `grep -rh "^tags:" vault/wiki \| grep -v "domain/"` 空集 + 登记册既有 grep 实证 |
| F2 | 假 tag（`#1`、`#2ECC40`、`#归因分析`、`#一`~`#十`）**全部裸形态** | 同上（F1+F2 ⇒「真 tag 必有前缀、假 tag 必裸」是协议级确定性，非巧合） |
| F3 | raw 已是归一化产物（自带 frontmatter：title/source_url/archived_via…），ingest 加 tags 键与既有归一化同类先例，不打开新保真争议面 | 读 `vault/raw/.../index.md` 样本 |
| F4 | manifest `raw_hashes` 按**卡条目**从 frontmatter `sources` 派生（`_derive_raw_hashes`）；仅 source 型卡有 `sources` 字段，raw↔source 卡实际 1:1 | 读 `compile.py` |
| F5 | Obsidian 无按目录关闭 tag 解析的原生开关（`userIgnoreFilters` 对面板无效）；CSS snippet 按 tag 名隐藏面板条目有社区先例（`.tag-pane-tag[data-tag=…]` 形态）但**当前版本 DOM 属性须本机实证** | 登记 BL-54 实测 + 社区检索（forum/GitHub 多源） |

---

## 3. 总体方案与批次编排

```
批 1（BL-56，新登记）：前缀改名 domain/ → wiki/          ——纯机械迁移
批 2（BL-54+55 合批）：双根 charter + raw tag 机制 + CSS 白名单 + lint + 回填
```

- **为什么联合设计**：BL-54 的核心抉择「raw 是否继续被 Obsidian 当 md 索引」决定 BL-55 整个可行域；两问题共享保真/hash/每批可持续约束。分开设计极可能返工。
- **为什么分批实施**：触面不同（批 1 = wiki 侧内容 + 协议文本 + tests；批 2 = ingest/commit 机制 + raw + Obsidian 配置），各自可验收可回滚，符合批次纪律先例。
- **批间依赖**：批 2 的投影规则、CSS 白名单、回填均以 `wiki/` 为终态一次写成；回填必须在批 1 之后跑（否则语义轴投影出 `domain/` 还得二次重锚）。两批文件面不相交，但顺序不可颠倒。

---

## 4. 批 1（BL-56）：前缀改名 `domain/` → `wiki/`

**动机**：批 2 落地后 vault 语义上是两层——知识层 `wiki/` ↔ 源证层 `raw/`，根对称（tag 面板两根即两层）；且 `domain/` 对既有子命名空间 `domain/source/blog`（来源类型）、`domain/method`（内容性质）早已语义错位。改名协议合法：主 spec/SCHEMA 锁的是嵌套命名空间规范，根词 `domain` 只是首轮 ingest 存活的事实惯例（种子示例本就有 `status/*` 第二根，词表明示不预设）。

**触面（2026-08-21 盘点）**：

| 触面 | 量级 | 处置 |
|---|---|---|
| engine | **零改动** | 唯一字面量是 config 键名 `domain_overrides`（保留键名，语义为「tag 通配→stale 天数」，与根词无关）；lint tag 规则通用；stale override 数据驱动 |
| vault wiki 卡 | 248 文件 | tags 行 sed（`domain/`→`wiki/`） |
| vault topic 卡 | 11 文件 | id/文件名/`tag-of`/标题「主题：domain/…」——engine `rename` 机制（实施时对齐 CLI 形态）+ `refresh-topics` 重生 |
| 双链 | 30 处 `[[domain-…]]` | sed 随卡改 |
| INDEX / config 值 | INDEX 重生；`"domain/ai/*": 60`→`"wiki/ai/*": 60` | config 键名不动 |
| 协议文本 | SCHEMA ~33 行 + AGENTS 1 行 + `templates/config.example` | 触 pv → 两 vault force migrate（BL-48/49/53 先例同型） |
| tests | 23 文件 249 处 | fixtures + 断言 sweep → pytest 282 复核 |

**验收**：两 vault lint 0 finding / plan to_compile 0 + alias_conflicts 0 / pytest 282 passed + 5 skipped / force migrate diff 核验（变更行全部为 protocol_version 对）/ Obsidian 实看 tag 面板顶层组 `wiki/`。

---

## 5. 批 2：raw tag 体系

### 5.1 双根 charter（SCHEMA §3 新增）

vault 的 tag 命名空间分两根，语义隔离：

- **`wiki/`**——知识语境归属（wiki 卡专用，即批 1 改名后的卡 tag 体系）；
- **`raw/`**——归档分类（raw 文件专用）。

两根互相禁止越界（lint `raw_prefix_collision` 兜底，见 §7）。真 tag 只活在 frontmatter `tags:` 键，正文 inline tag 形态一律非协议。

### 5.2 机制 A：路径轴（ingest 时 engine 盖章）

ingest 落盘时，engine 从落盘路径机械推导三个轴写入 frontmatter `tags:`（**正文零改动**）：

```
raw/web/code秘密花园/AI_智能体/Agent_基础知识/理论：Agent_Loop/index.md
  → raw/type/web                 （raw 类型，对齐 SCHEMA §2.5 标准集）
  → raw/src/code秘密花园         （来源，路径段原样，CJK 合法）
  → raw/topic/AI_智能体          （专题，同上）
```

- **sanitize**：路径段中的空格/全角空格→`_`，其余 Obsidian tag 非法字符删除；sanitize 后为空 → ingest **报错不落盘**（fail loud，对齐 normalize-md diff 校验先例）。规则钉进 SCHEMA。
- **幂等**：重跑按同一推导重derive，tags 键值序固定（type→src→topic 固定序 + 语义轴字典序），字节稳定（BL-26 归一口径精神）。
- type 轴说明：超出用户陈述的最小需求（专题/来源）一档，但使投影剔除 `wiki/source/*` 的「冗余」闭环成立（来源类型在 raw 侧有真身），且语义轴切片后可按 type 细分。

### 5.3 机制 B：语义轴 = 卡 tags 确定性投影（commit 时 engine 盖章，纯镜像）

**投影规则**：

> raw 语义 tag ≡ ∪(锚定该 raw 的 source 卡 frontmatter tags − `wiki/source/*` 前缀项)，逐项 `wiki/X` → `raw/X`。

例：source 卡 tags `[wiki/ai/agent, wiki/tooling/openclaw, wiki/source/blog]` → 其 raw 得 `[raw/ai/agent, raw/tooling/openclaw]`。多卡锚定同一 raw 取并集（含未来多 source 卡共享 raw 的情形）。

**执行时机与原子性**：commit 流程内——engine **全量**（非增量）重投影全库 → 算得新值与磁盘现值比对，**不同才写盘** → 写盘后算 raw hash → 写 manifest（同 commit 原子；F4 的 1:1 假设下不产生跨卡 stale，belt-and-braces：对本次重投影触碰的 raw，刷新 manifest 中引用该 raw 的全部条目 hash）。全量重投影在当前量级（250 卡/190 raw）毫秒级，无增量状态机复杂度。

**纯镜像纪律**：语义 tag 永远 = 投影现值，commit 全量重同步；手工/agent 不给 raw 加卡词表外的语义 tag（手改会被下次 resync 洗掉）。要改 raw 语义 → 改锚定卡的 tags。扩展点（手工附加白名单）明确留待真实需求出现（YAGNI）。

### 5.4 词表维护模型（回答「词表在哪里维护」）

**没有中央词表文件，也不需要有**——真相源 = 全部 wiki 卡 frontmatter tags 的集合（SCHEMA §3 既定哲学：不预设、随用随长、lint 巡检近重复）。可维护性落点：

| 治理动作 | 做法 | raw 侧 |
|---|---|---|
| 增长 | 编译新卡用新 tag（既有协议，零审批） | commit 投影自动跟上 |
| 改名/合并/拆分 | wiki 侧批量改卡 tags + 跑全量 resync 命令（§8 回填命令兼任） | 自动跟随，lint `mirror_drift` 归零即验证 |
| 日常巡检 | lint `tag_near_dup`（既有 rule，**不扩池**——纯镜像下 raw 无独立词表，投影不可能引入 wiki 池外的重复，扩池冗余） | — |

落地后 Obsidian tag 面板中 `wiki/` 组与 `raw/` 组即两套词表的实时全景视图。此治理闭环在 SCHEMA §3 补一句钉死。

---

## 6. 批 2：假 tag 压制（BL-54 本体）

### 6.1 CSS 白名单（主案）

- **实施首步 DOM 实证**：DevTools（Ctrl+Shift+I）检查 tag 面板条目实际 DOM 属性（社区先例指向 `.tag-pane-tag[data-tag=…]`，版本会变须本机实证）→ 据实写白名单 snippet：仅显示 `wiki/*` 与 `raw/*` 前缀条目，隐藏其余（F2：假 tag 全裸形态，全中枪）。
- **落点**：`vault/.obsidian/snippets/`——vault `.gitignore` 加 `!.obsidian/snippets/` 白名单例外（文件随库走）；Obsidian snippet 开关存 `appearance.json`（每机本地），bootstrap 文档写一次性启用步骤。
- **备选**（实证不配合时降级，不预设）：Tag Index 类插件做策展面板（代价：插件依赖）；或退守「前缀可辨识容忍」+ 仅靠 lint 兜底（假 tag 可见但一眼可辨）。

### 6.2 残留缺口（已声明，接受）

CSS 只治 tag 面板：编辑卡时 tag **自动补全**仍会建议假 tag；`tag:` 搜索仍命中 raw 正文。彻底清净须 raw 退出索引（已评估为路线 2，牺牲 md 渲染浏览，弃）。

---

## 7. 批 2：lint 四新 rule（23→27）

| rule | 判据 | severity | 噪声控制 |
|---|---|---|---|
| `raw_tag_missing` | raw 文件缺任一路径轴 | warning | 含未编译积压（路径轴与编译无关）；归档区豁免（对齐 BL-50 `adapter_stale` 豁免先例） |
| `raw_semantic_missing` | **已被 source 卡锚定的** raw 缺语义投影 | warning | 只查 anchored（manifest 反查）；未编译 raw 零噪声 |
| `mirror_drift` | raw 语义 tag ≠ 锚定卡 tags 现值投影 | warning | 不变式巡检——抓手改 raw / 管线 bug / 卡 tags 演进后未 resync |
| `raw_prefix_collision` | raw 正文出现 `raw/` 或 `wiki/` 前缀的 inline tag | warning | BL-54 CSS 白名单漏网兜底（真 tag 只活在 frontmatter） |

`mirror_drift` 处置路径：resync 命令恢复（先 diff 看漂移方向判断是谁动的；纯镜像下 raw 侧手改一律恢复投影，语义诉求走改卡侧）。

---

## 8. 存量回填与全量 resync 命令

一条幂等 engine 命令（CLI 形态实施时定，如 `--sync-raw-tags`），**兼任**存量回填与词表治理的全量 resync：

1. manifest join 全机械——路径轴按落盘路径推导（全 190 篇，含未锚定）；语义轴按锚定卡 tags 投影（仅 anchored）；
2. 与磁盘现值比对，不同才写（幂等，重跑零 diff）；
3. 触碰的 raw 同步刷新 manifest 各引用条目 hash；
4. BL-53 式 diff 核验：变更行全部为 frontmatter `tags:` 行 + manifest hash 行。

**必须在批 1 之后执行**（投影以 `wiki/` 为词表）。

---

## 9. 协议与 engine 触点汇总

| 触点 | 变更 |
|---|---|
| SCHEMA | §3 双根 charter + 投影规则定义 + sanitize 规则 + 词表治理句；§2.5 raw type 轴关联 |
| AGENTS | 实质零新 agent 步骤（路径轴/语义轴全 engine 盖章）；仅 ingest/commit 行为描述微调（说明盖章存在，agent 不手写 raw tags） |
| engine/compile.py | ingest 盖路径轴；commit 全量重投影 + hash 时序；`--sync-raw-tags` 命令 |
| engine/lint.py | 四新 rule |
| vault `.gitignore` | `!.obsidian/snippets/` 白名单例外 |
| `.obsidian/snippets/` | 白名单 CSS（实证后落） |

**自闭环铁律**：上述 SCHEMA/AGENTS 变更内容全部内联，禁引本 spec/登记册/LEARNINGS（Skill 文档自闭环约束，engine 脚本注释例外）。

---

## 10. 测试与验收

**pytest（表驱动，预计 282→~290）**：路径→tag 推导（含 CJK/空格/非法字符 sanitize 边界 + 空段 fail loud）；投影函数（剔除集/多卡并集/纯镜像重同步）；回填幂等（重跑零 diff）；lint 四 rule 判别性用例（含归档豁免/anchored-only 噪声面）；commit 原子性（投影写盘与 hash 时序）。

**验收清单**：
- 批 1：§4 验收行。
- 批 2：两 vault 回填 + lint 0 finding（含四新 rule）/ plan 0 / pytest 全绿 / **Obsidian 实看**（tag 面板仅 `wiki/`+`raw/` 两组、假 tag 不可见、`raw/` 组计数与 manifest 一致）/ query 抽查照旧 / diff 核验（§8）。
- 真实链路验证：下个入库批次的 raw 自然携带首个全轴 tag（不为验证造数据）。

---

## 11. 错误处理与边界

| 情形 | 处置 |
|---|---|
| sanitize 后 tag 段为空（目录名全非法字符） | ingest 报错不落盘（fail loud） |
| 投影写盘中途失败 | commit abort（staging/journal 既有回滚面） |
| `mirror_drift` 报警 | resync 恢复 + diff 定责；语义诉求走改卡侧 |
| raw 被多卡锚定（未来形态） | 投影取并集；commit/resync 刷新全部引用条目 hash |
| Obsidian 升级改 DOM 致 snippet 失效 | 假 tag 重新可见（可见即察觉），实证流程重跑一次；lint 保障不受影响 |
| 未编译积压 raw | 仅路径轴；`raw_semantic_missing` 不查（anchored-only） |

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

---

## 13. 开放问题（实施期收口）

1. **DOM 实证结果**（§6.1 首步）——决定 CSS 白名单最终形态或触发备选降级。
2. BL-56 topic 改名的 engine `rename` 具体 CLI 编排（逐卡 11 次 vs 批量参数）——实施时读命令签名定。
3. 路径轴命名（`type`/`src`/`topic`）如需微调，实施期一次性定稿进 SCHEMA（bikeshed 级，不回炉设计）。
