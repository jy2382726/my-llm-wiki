# raw↔wiki 引用关系设计（图谱漂浮治理 + 可追溯 + source 建卡判断）

> 版本 v1 · 2026-07-27 · 基础 commit `c04d7f2`
> 真相源：[`protocol/AGENTS.md`](../../../.claude/skills/llm-wiki/protocol/AGENTS.md) §1/§2 + [`protocol/SCHEMA.md`](../../../.claude/skills/llm-wiki/protocol/SCHEMA.md) §2/§2.5/§5 + vault-test 实例 + BL-24 扩展（`2026-07-27-bl24-25-26-tech-debt-design.md`）
> 前置：BL-24 扩展（B2 目录式 raw 带图 `raw/<type>/<id>/{index.md,images/}`，2026-07-27 完成）+ BL-25（engine UTF-8）+ BL-26（hash 归一）
> 范围：三个互相关联的问题一次性设计——① Obsidian 图谱里 raw 的 `index.md` 漂浮 ② wiki→raw 在 Obsidian 不可点追溯 ③ source 卡建卡判断无明文规则。三者本质同一：**raw 与 wiki 的关系该怎么设计**。

---

## 0. 背景与动机

用户在 Obsidian 打开 vault-test 时发现图谱（graph view）里出现大量叫 `index` 的节点独立漂浮、无入边。排查中逐层深挖，发现这只是一条线下三个层次问题的最浅层：

| 层 | 现象 | 严重度 |
|---|---|---|
| ① 图谱视觉 | raw 的 `index.md` 节点漂浮 + 多个同名 `index` 重叠 | 低（视觉噪声） |
| ② 可点追溯 | wiki source 卡**无法点跳到 raw 原文** | **中（功能性缺口，伤 compile-time RAG 核心价值）** |
| ③ 建卡判断 | 哪些 raw 该建 source 卡**无明文规则**，agent 即兴 | 中（一致性 + 可审计） |

### 0.1 三问题如何串成一条线

用户最初问"图谱漂浮怎么解决"→ 追问"切断 wiki→raw 引用合理吗"→ 再追问"建 source 卡的判断逻辑是什么"。这三问是同一件事的三个切面：**raw（原料）与 wiki（知识）之间该有什么关系**。

- 治漂浮不能靠"切断引用"——wiki→raw 追溯是 compile-time RAG 的可信度根基（"这条知识来自哪份原文"）。
- 治追溯不能靠"raw 进图谱当节点"——raw 是原料不是知识节点，进图谱违反语义。
- 建卡判断不能靠"每 raw 必建 source"——碎片/辅助 raw 强制建 = 垃圾卡。

三者合一的正解：**职责分离**——机器契约归 frontmatter、人类追溯归正文 link、图谱噪声归 filter；建卡判断明文进协议。

---

## 1. 现状分析（实例证据）

数据基于 vault-test（7 个 raw md / 6 张 source 卡 / 17 张 wiki 卡）。

### 1.1 图谱漂浮根因

- raw 的 B2 目录式带图卡都叫 `index.md`（辽宁奥瑞金 + code秘密花园 3 篇 = 4 个同名 `index` 节点）。
- wiki source 卡用 frontmatter `sources: [raw/.../index.md]` 引用 raw——**纯文本路径**，不是 Obsidian `[[wiki link]]`，graph 不建边 → raw 节点无入边漂浮。
- `.obsidian/graph.json` 现状：`search: ""`（无 filter）、`showOrphans: true`（漂浮节点全显示）。
- 这是**设计如此**（sources 是机器契约字段，非图谱边），不是 bug。

### 1.2 wiki→raw 不可点追溯缺口（核心问题）

读辽宁奥瑞金 source 卡（`wiki/sources/aorijing-food-integration-assessment-2024.md`），引用 raw 仅两处：

```yaml
sources: [raw/doc/辽宁奥瑞金食品工业有限公司-两化融合评估报告/index.md]   # 纯文本，Obsidian 不渲染
```
```markdown
（原报告以图表呈现，详见 raw）   # 正文 L53，文字提示，无可点链接
```

**Obsidian 里两处都点不动**——用户看 source 卡想看原文图表细节，只能手动去文件树翻 `raw/doc/.../index.md`。这比图谱漂浮更伤：compile-time RAG 卖点就是可溯源，但溯源链在 Obsidian 里断了。

### 1.3 source 建卡判断无明文

AGENTS.md §1 编译工作流里，主卡选什么 type（含是否建 source 卡）**由 agent 读 raw 后自行决定**。SCHEMA §2.5 L83 明示：

> raw type ≠ card type：编卡 card type（§2 八种）由 agent 按内容性质**自主选**——document 类 raw 常编 `source` 或 `concept`。

即当前完全靠 agent 隐含经验，无可机器/可审计规则。

**实例逆向**（7 raw → 6 source 卡）反推 agent 隐含在用的模式：

| raw | 是否建 source 卡 | 隐含判据 |
|---|---|---|
| lewis2020.md（paper） | ✅ lewis-rag-2020 | 独立完整文献 |
| 奥瑞金报告（doc） | ✅ aorijing-... | 独立完整文献 |
| code秘密花园 3 篇（web） | ✅ 各一张 | 每篇独立成文 |
| contextual.md（web） | ✅ anthropic 卡（主源） | 独立完整文献 |
| **finetune-note.md（web）** | ❌ **没单独建**，融入 anthropic 卡 sources | **碎片/辅助 → 融入主 source** |

隐含模式：**独立完整文献 → 一张 source 卡**；**碎片/辅助 raw → 不单独建，作为 `sources:` 多值融入相关 source 卡**。

### 1.4 顺带发现：SCHEMA 文档滞后

SCHEMA L179 `sources` 字段描述仍写扁平 `raw/<type>/<id>.md`，未跟 BL-24 扩展的 B2 目录式 `<id>/index.md` 更新。次要文档债，本 spec 落地时顺手同步。

---

## 2. 目标 / 非目标

**目标**：

- **G1（追溯）**：所有 source 卡在 Obsidian 阅读视图可**点跳到 raw 原文**（含图表），恢复 compile-time RAG 的可溯源性
- **G2（图谱）**：raw 节点不再漂浮污染图谱，wiki 双链网络（17 卡 14 张有 `[[slug]]`）保持干净聚焦
- **G3（建卡判断）**：source 卡建卡判断**明文化**进 AGENTS.md，agent 有据可依、可审计
- **G4（契约稳）**：不破坏 frontmatter `sources` 的机器契约（compile/lint 按 path 读）+ 不增 lint 强制规则

**非目标（YAGNI）**：

- **不**把 raw 移出 vault——raw 在 vault 内是自包含设计（BL-24 图显示需求依赖）
- **不**让 raw 进图谱当节点——raw 是原料不是知识节点，进图谱违反语义（否决方案：sources 改 `[[wiki link]]`）
- **不**强制每 raw 必建 source 卡——碎片/辅助 raw 强制建 = 垃圾卡；可追溯性靠正文 markdown link，不靠强制建卡
- **不**改 `place_raw_images` / B2 目录式布局——raw 落盘结构不动（BL-24 扩展已稳定）
- **不**做 concept/entity 卡的 raw 反链——追溯锚点统一在 source 卡（source 卡就是 raw 在 wiki 的"文档级代表"）

---

## 3. 设计方案

### 3.1 三层职责分离（核心）

把"raw 引用"的三种用途从混在 frontmatter 一个字段，拆成三层各司其职：

| 层 | 服务对象 | 形式 | 状态 | 切断后果 |
|---|---|---|---|---|
| **层 1 · 机器契约** | compile/lint/recover | frontmatter `sources: [path]` 纯字符串 | **不动** | 破坏 SCHEMA 契约、lint 失效 |
| **层 2 · 人类追溯** | Obsidian 阅读视图 | 正文 markdown link `[标题](path)` | **新增** | 丢可点追溯（=当前现状） |
| **层 3 · 图谱视觉** | Obsidian graph view | graph filter `-path:raw/` | **新增** | 图谱漂浮噪声（=当前现状） |

**层 2 示意**（source 卡正文末尾新增段）：

```markdown
## 原文

- 📄 [辽宁奥瑞金食品工业有限公司两化融合评估报告（2024）](raw/doc/辽宁奥瑞金食品工业有限公司-两化融合评估报告/index.md)
```

多源卡（如 anthropic）列多条：

```markdown
## 原文

- 📄 [Contextual Retrieval](raw/web/contextual.md)
- 📄 [Finetune Note](raw/web/finetune-note.md)
```

**层 3 示意**（`.obsidian/graph.json`）：

```json
{ "search": "-path:raw/", ... }
```

**关键设计点**：层 3 graph filter 只隐图谱节点显示，**不影响层 2 link 的可点性**——filter 控制图谱视图，阅读视图的 markdown link 照常点跳。三者正交。

### 3.2 建卡判断逻辑（决策树 + raw type 倾向）

source 卡的语义核心：**一份原始文档在 wiki 层的"文档级代表"**——摘要 + 反链锚点。判断本质 = "这份 raw 是否需要在 wiki 层有文档级代表？"

**决策树**：

```
读入一份 raw ──┐
              ▼
Q1 独立性：是独立完整的原始文献吗（vs 碎片/附录/笔记/草稿）？
  │
  否 ──► 不单独建。有内容价值 → 融入相关 source 卡 sources；纯概念 → 提炼 concept/query
  是 ──▼
Q2 摘要价值：有值得结构化摘要的内容吗（结构/数据/结论，非空壳/模板/纯数据流）？
  │
  否 ──► 不建（不值得占卡）
  是 ──▼
Q3 唯一性：已有 source 卡覆盖这份 raw 吗？
  │
  是 ──► 并入既有卡 sources（避免重复）
  否 ──► 建新 source 卡（摘要 + sources 反链 raw）
```

**raw type 默认倾向**（不绑定，但影响默认判断）：

| raw type | 建 source 卡倾向 | 理由 |
|---|---|---|
| `paper` | 几乎总建 | 论文摘要+反链是标准做法 |
| `doc` | 常建 | 报告/评估类完整文献 |
| `web` | 看完整度 | 完整文章建（博客/教程），推文/片段不建 |
| `code` | 看是否"库/项目介绍" | 是→source；纯代码→更适 entity（库作产品实体） |
| `chat` | 通常不建 | 对话碎片，提炼 concept/query 更合适 |
| `video` | 看转录稿完整度 | 完整讲稿建，片段不建 |

**不是"所有 raw 都建 source 卡"**——碎片/辅助/纯概念性 raw 不建，只有"独立完整文献"建。

### 3.3 markdown link vs wiki link 抉择（层 2 为何用 markdown link）

| 形式 | 可点 | 图谱边 | 契约破坏 | 结论 |
|---|---|---|---|---|
| `[标题](path)` markdown link | ✅ | 技术上建（指向 vault 内 md），但被层 3 filter 隐 | 否 | **采用** |
| `[[path\|标题]]` wiki link | ✅ | 建边 + 要求 raw 作图谱节点 | 否（但语义打架） | 否决 |

否决 wiki link 理由：与层 3 filter 隐藏 raw **语义打架**（一边建边让 raw 进图谱、一边隐藏），且同名 `index` 歧义（要 full path）。markdown link + filter 组合更干净。

---

## 4. 落地改动点

### 4.1 层 2 注入：compile 机械注入（推荐）vs AGENTS 指导 + lint 校验

| 方式 | 实现 | 优 | 劣 |
|---|---|---|---|
| **A. compile 机械注入（推荐）** | `compile.py --commit` 处理 source 卡时，据 frontmatter `sources` 在正文末尾机械插入 `## 原文` 段 | 不依赖 agent 自觉；保证一致；新卡自动有 | 改 compile 逻辑（中等） |
| B. AGENTS 指导 + lint 校验 | AGENTS 写规则要求 agent 加；lint 加 rule 校验缺失（warning） | compile 不动；规则透明 | 依赖 agent 自觉；lint 新 rule |

**推荐 A**：source 卡的 `## 原文` 段是机械可派生的（完全由 sources 字段决定），不该依赖 agent 写作。compile 注入最稳。

**实现细节**（方式 A）：
- compile 在 source 卡 commit 时，读 frontmatter `sources` 列表，生成 `## 原文` 段（每条 source 一个 markdown link，link 文本用卡 `title` 或 raw 文件名）
- 若正文已有 `## 原文` 段（agent 手写过），跳过注入（幂等）
- 注入位置：正文末尾（`## 原文` 作为最后一节）
- hash 重算（content_hash 变，BL-26 归一口径自动处理）

### 4.2 AGENTS.md 协议更新

- §1② 编译单卡：补"主卡 type 判断"子规则——引用本 spec §3.2 决策树
- source 卡契约：补"`## 原文` 段由 compile 机械注入（据 sources），agent 不手写"
- 顺带：SCHEMA L179 `sources` 描述同步 B2 目录式（`raw/<type>/<id>/index.md`，BL-24 扩展）

### 4.3 回填现有 source 卡（vault + vault-test）

- 现有 6 张 source 卡（vault-test）+ 主 vault source 卡，机械注入 `## 原文` 段
- 一次脚本跑（类似 BL-27 rehash 脚本，调 compile 注入逻辑或直接生成段）
- hash 重算 + manifest 更新（lint 0 stale 验证）

### 4.4 graph filter 配置 + 分发

- vault / vault-test 的 `.obsidian/graph.json`：`search` 设 `"-path:raw/"`
- **分发问题**：`.obsidian/` 当前 gitignore，不随 vault 分发。两个选择：
  - (a) 本地配，每人自己设（简单，不分发）
  - (b) **解除 `graph.json` 的 ignore**（`!.obsidian/graph.json`），让它随 vault 分发——每个 clone 默认干净 graph。现状 graph.json 无机器特定状态（colorGroups 空、无固定位置），可安全跟踪；约定"graph.json 只跟 filter，视图态各自本地"

**推荐 (b)**：分发友好，符合 vault 自包含设计。代价：约定 graph.json 只跟 filter 字段（不跟缩放/拖拽等本地视图态）。

---

## 5. 风险与取舍

| 风险 | 评估 | 缓解 |
|---|---|---|
| compile 机械注入改逻辑引入 bug | 中 | TDD：先写"source 卡 commit 后含 `## 原文` 段 + link 正确"测试；幂等（已有段跳过） |
| 中文路径 markdown link 在 Obsidian 失效 | 低 | Obsidian 原生支持中文路径；落地后人工在 Obsidian 点验 |
| 回填改 6+ 卡 hash → manifest stale | 低 | BL-26 归一口径 + 回填脚本重算 hash，lint 自验 |
| graph.json 分发与本地视图态冲突 | 低 | 约定只跟 filter；视图态（scale/位置）冲突时本地覆盖 |
| 建卡判断明文化后 agent 仍偏离 | 低 | AGENTS 指导为主，不加强制 lint（YAGNI）；偏离由 review 兜底 |
| `## 原文` 段位置（末尾 vs 头部）影响阅读 | 低 | 末尾 `## 原文` 符合"正文→参考文献"惯例；开放给审核 |

---

## 6. 验收

- **G1 追溯**：Obsidian 打开任一 source 卡，点 `## 原文` 的 link → 跳到对应 raw 原文（含图表）。人工点验 6 张 source 卡。
- **G2 图谱**：Obsidian graph view 不再出现 raw 的 `index` 漂浮节点；wiki 双链网络完整（17 卡节点 + `[[slug]]` 边）。
- **G3 建卡判断**：AGENTS.md 含决策树（§3.2）；新 raw 编译时 agent 据此判断（review 抽查）。
- **G4 契约稳**：`pytest` 全绿（195+ passed）；lint 无新 rule；frontmatter `sources` 格式不变。
- **回填**：vault-test lint 0 stale（hash 重算后）；6 source 卡均有 `## 原文` 段。

---

## 7. 决议（2026-07-27 用户审核拍板）

1. **层 2 注入方式**：✅ **compile 机械注入**（不靠 agent 自觉；`## 原文` 段完全由 frontmatter `sources` 派生，机械可生）
2. **`## 原文` 段位置**：✅ **末尾**（"正文→参考文献"惯例）
3. **建卡判断明文**：✅ **写进 AGENTS.md**（决策树三判据：独立性→摘要价值→唯一性）
4. **graph.json 分发**：✅ **解除 ignore 随 vault 分发**（`!.obsidian/graph.json`，约定只跟 filter 字段，视图态各自本地）
5. **实施范围**：✅ **一次性全做**（用户原话：「不要总给日后留尾巴」——三层 + 建卡判断 + 两库回填一并落地，不分批）
6. **回填范围**：✅ **vault-test + 主 vault 都回填**（用户授权动生产）
7. **BL 登记**：✅ **新登记 BL-32**（raw↔wiki 引用关系）

---

*本 spec 是 raw↔wiki 引用关系的设计真相源；§7 已拍板，据此拆 plan 实施（[`docs/superpowers/plans/2026-07-27-raw-wiki-reference.md`](../plans/2026-07-27-raw-wiki-reference.md)）。*
