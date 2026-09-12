# AGENTS.md — 编译器协议真相源

> **权威性**：本文档是 my-llm-wiki 知识库的**编译器协议真相源**——the agent 在 `vault/` 内执行编译 / lint 的工作流以此为准。被任一 agent（Claude Code / Codex / openclaw / VS Code Agent Mode 等）直接读取。
>
> **定位**：本文档是编译器执行协议的落盘真相源——agent 在 vault 内执行编译 / lint 的工作流约束钉到此文件。
>
> **指针引用**：卡片字段 / 模板 / 枚举 / slug 规则 / manifest 结构 / INDEX 与 log 格式见 [`SCHEMA.md`](SCHEMA.md)（与本文件同 `protocol/` 目录）；本文档**不复制**其内容，按章节引用。
>
> **语言**：中文叙述；代码 / 标识符 / 专有名词（slug、frontmatter 字段名 `type`/`confidence`/`hash`/`conflicts`、`.claude/skills/llm-wiki/engine/compile.py` 等）保留英文。

## 0. 去 Claude 化三原则（§9）

写 / 改本协议时遵循，确保协议跨 agent 可移植：

| 原则 | 不要写 | 要写 |
|------|--------|------|
| 主语中性 | "Claude Code 会…" | "**the agent** 会…" |
| 操作通用 | 依赖某 agent 专有工具 / skill | 通用文件读写 + `.claude/skills/llm-wiki/engine/*.py` |
| 能力分层 | 把 MCP 当必需 | 标为**可选增强**（不依赖） |

## 1. 编译工作流（四段，§4.3）

the agent 在 `vault/` 内接到"编译"指令后，按下列四段顺序执行：

### ① 读 SCHEMA.md + 接 raw + 出清单

- 读 [`SCHEMA.md`](SCHEMA.md) 全文（卡片契约 / 模板 / 字段以此为准）。
- 接 raw 输入：`raw/<type>/<id>.md`（异构来源先按 [`adapters/<type>.md`](adapters/) 契约转 Markdown）。
- 落 raw 时 agent 不写 tags 键——raw tags 由 commit / --sync-raw-tags 机械盖章（路径轴+语义轴投影，规范见 SCHEMA §3 双根 charter）。
- **编译前必先 plan（铁律）**：the agent 接到编译指令，第一步必运行 `--plan` 出清单，**不可跳过直接编卡**（直接进 ② 写卡是违规）。
- 运行 `python .claude/skills/llm-wiki/engine/compile.py --plan <vault>`（cwd = 产品 repo 根，`<vault>` 是位置参数）：
  - 算每 raw 的 `sha256 + adapter_version`（= `adapters/<type>.md` 内容 sha256），与 `.compile-manifest.json`（含 `protocol_version` 字段——记录本卡编译时的协议版本，与当前协议版本不一致触发 `protocol_stale` 重编译）比对，输出**待编译清单**（SCHEMA §8.3）；
  - alias 唯一性预检（SCHEMA §4.4）：冲突卡剔除出本次清单、其余照常；
  - 顺手 `--sync` 把新出现的 wiki 卡注册进 manifest（按 frontmatter `sources` 派生：有 sources → `origin=主源 raw`、`raw_hashes` 记各源；无 sources 的纯派生卡 → `origin=manual`、`raw_hashes={}`）。
- **plan 是 raw 同步检测的唯一自动入口**：lint **现报** `raw_hashes_stale`（raw `sha256` ≠ manifest 记录值，即 `raw_hashes` 失配；对 manifest 锚定的**已注册** raw 全覆盖）与 `adapter_stale`（manifest `adapter_version` 映射任一 type 项 ≠ 当前该 type `adapters/<type>.md` 指纹；adapter 文档改动后存量卡待重编，与本节 `--plan` 双比对同判据；旧单值 str 格式另由 `adapter_version_legacy` 提示迁移），但 lint 是**被动**工具——须 agent / 用户运行才报、不自动，其中 `raw_hashes_stale` / `raw_lost` 只遍历 manifest 已登记条目、对未注册的新 raw 静默（无对比对象）；`raw_unanchored` 则扫描 `raw/` 全目录、未编译的新 raw 也会当 orphan 报。故「lint 0 finding」**仍不代表** raw 无改动。`--plan` 在每次编译前算 raw sha256 vs manifest，是**自动**全面检测（铁律第一步、不依赖人记得、覆盖已注册全量）——这是上条「编译前必先 plan」的根本原因。
- 清单空 → raw 同步完整且无待编卡，无事可做，停止。

### ② 编译单卡（四动作：主卡 / 分层建模 / 网络融入 / 关联卡）

② 编卡按内容深度分四动作：**a. 写主卡**（type 单选，照现有决策树）+ **b. 分层建模**（评估从本 raw 提炼 `concept`）+ **c. 网络融入**（与既有卡语义整合）+ **d. 关联卡反链**（§2）。a 主卡 type 单选照旧（source/entity）；b/c 是在主卡基础上的**额外派生卡产出**（concept/topic），**非 type 替代**——不与下文 type 判断单选冲突。

- **第 0 步（检索前置）**：写完主卡 staging 后**必跑** `python .claude/skills/llm-wiki/engine/compile.py --find-related <slug> <vault>`（cwd = 产品 repo 根）出既有卡候选清单；下文 c 网络融入与 d 关联卡都**从清单出发**，不靠上下文记忆。
- **a. 主卡**：照 SCHEMA §6 对应 type 模板写一张（slug 字符集 / 唯一性见 SCHEMA §4）。
  - **type 判断**（raw→card type；SCHEMA §2.5「raw type ≠ card type」）：按内容性质选——独立完整文献（论文 / 报告 / 完整文章）→ `source` 卡（摘要 + 反链 raw）；碎片 / 辅助 raw → 融入相关 source 卡的 `sources` 或提炼 `concept` / `query`；纯概念 → `concept`；具体实体 → `entity`（何时建见 SCHEMA §15 触发判据；entity 卡永不记 `sources`，一律纯派生聚合）。
  - **source 卡建卡决策树**（三判据顺次判定）：① **独立性**——是独立完整原始文献（vs 碎片 / 附录 / 笔记 / 草稿）？否 → 不单独建（融入相关 source 的 `sources`，或提炼 `concept` / `query`）；是 → ② **摘要价值**——有值得结构化摘要的内容（结构 / 数据 / 结论，非空壳 / 模板 / 纯数据流）？否 → 不建；是 → ③ **唯一性**——已有 source 卡覆盖此 raw？是 → 按判定序处理：**先判独立成篇**（有独立标题 + 完整正文，无论长短，含同篇 part 2/续篇 → **平铺新建 source 卡，终判**，slug/tag 与系列前篇呼应如图谱自然聚合）；**非独立成篇 → 并入**既有卡 `sources`，仅限三形态：无独立标题的碎片/片段、主文档的附录/番外/引用材料、同一论题的增量短更（不构成完整文章的短补充）。否 → 建新 source 卡。raw type 默认倾向：`paper` / `doc` 常建；`web` 看完整度（完整文章建、推文 / 片段不建）；`code` 看是否「库 / 项目介绍」（纯代码更适 `entity`）；`chat` 通常不建（碎片提炼 `concept` / `query`）；`video` 看转录稿完整度。
  - `source` 卡的 `## 原文` 段由 compile 机械注入（据 frontmatter `sources`），**agent 不手写**。
  - **派生卡 sources 锚定**：派生卡（`query` / `howto` / `concept` 等）若内容派生自某 raw，frontmatter `sources` **必记**该 raw 路径（成编译卡 `origin=<raw_path>`、`raw_hashes` 记源，随源 raw 变更重编）；仅**纯派生卡**（`topic` 枢纽、无 raw 锚定的统领 `concept`、**`entity` 聚合卡——永不记 `sources`**）才 `origin=manual`、`raw_hashes={}`。漏记 sources（raw 存在但无卡锚定）会被 lint `raw_unanchored`（SCHEMA §8.5）提示。
- **b. 分层建模**：写完主卡后评估是否从本 raw 提炼 `concept` 卡（在主卡基础上**额外产出**，非 type 替代）。**触发判据三信号合取**——① **多独立概念**：raw 内 ≥2 个可独立成立的概念 / 原理 / 方法（非同概念展开）；② **定义价值**：候选概念是领域通用概念，离开本 raw 仍有独立意义、可被引用；③ **预期复用**：与库内主题相关，或属会持续增长的主题域。**三信号都满足** → 提炼 concept；**任一不满足**（如单一主题数据型报告）→ 单 source 卡即可。**中粒度产出**：核心概念各立 concept 卡，细节留 source 摘要，过场示例不立卡。**产出约束**：① concept 卡派生自本 raw → frontmatter `sources` **必记**该 raw（复用上文「派生卡 sources 锚定」：`origin`/`raw_hashes` 记源）；② concept 卡随源 raw 变更重编 = agent 重新读 raw 重新提炼概念（语义工作，走 §1 正常流程），非 `compute_file_hash` 式机械重算；③ concept ↔ source **双向链**：source 的 `## 相关` 列 concept、concept 正文引 source 作证据出处用**专行格式**（观点写正文，出处集中一行 `证据出处：[[<source-slug>]]`，多源空格分隔；不内联嵌句）；④ **hash 交互**（SCHEMA §14）：source 卡 `## 相关` 追加 concept 反链 = 非实质变更 → **不 bump `updated`**，但 `commit_session` 重算 `content_hash` 落 manifest（manifest 自洽）；若同时改 source 正文 / 摘要（融入新证据）= 实质变更 → bump `updated`。
- **c. 网络融入**：评估本次主卡（及 b 产出的 concept）如何与既有卡**语义整合**（在主卡基础上**额外评估**，非 type 替代）。① **新主题检测**：若 §2 关联启发式对本次主卡返回 **0 候选**（库内无共享 tag / alias / 反链 / 标题术语的卡）→ 这是**新主题信号**，触发 agent 评估分层建模（接 b 三信号判据）+ topic 物化（接 §2.6），而非静默孤立；② **语义整合**（命中相关卡时，不止追加 `## 相关` 反链）：更新既有 concept 定义（新证据补充 / 修正，concept frontmatter `sources` 追加新 raw 路径——多源演化，否则新 raw 失锚被 `raw_unanchored` 兜底）、标 `conflicts`（主张冲突，主动评估非被动）、并入既有 topic（确认 tag 正确，成员列表靠 §2.6 F4 机械重生自动纳入）。
- **d. 关联卡**：按本文 §2 选卡启发式（`--find-related` 输出）选 5–15 张；反链追加**优先走** `compile.py --append-related <sid> <link-slug> <to-slug>... <vault>`（engine 机械命令：乐观锁 + staging + journal + hash 一条龙；conflicts 标注保持手编——语义判断）。**staging 占用自动并入**：目标卡已有 staging（本批半成品或历史残留——多实体共享提及卡时必经）时命令**直接改既有 staging 追加反链行 + journal updated**，汇总行报 `staging 并入 N`（result key `merged_staging`），agent 无需手工处置；`--commit` 取 last-wins。**五出口**（汇总行对应）：正常追加 / `staging 并入 N`（`merged_staging`）/ `幂等跳过 N`（`skipped_idempotent`——staging 或 wiki 基底正文已含该链即跳过：`[[slug]]`、`[[slug|alias]]`、转义管道 `[[slug\|alias]]`、锚点 `[[slug#h]]` 均算已含；围栏代码块内字面量不算——剥围栏后判定）/ `冲突 N`（`skipped_conflict`——乐观锁基底失配，或 manifest 无条目须先 `--sync`）/ `缺卡 N`（`missing`——wiki 卡缺失不复活）。仅两类更新（追加 `## 相关` 链接行 / 用 `conflicts` 标注直接冲突，SCHEMA §9 / §14）。
- 写卡目标：`<vault>/.staging/<slug>.md`（**不直接写 `wiki/`**，见 §3）。
- compile 时按本文 §4 给 `confidence` 赋值。

### ③ 每写 / 改一张卡 append session journal

- 每写 / 改一张卡（含 skipped），即调 `python .claude/skills/llm-wiki/engine/compile.py --journal-append <sid> <card> <action> [--raw <path>] [--tokens <n>] [--model <m>] <vault>` 向 `<vault>/.session/<sid>.jsonl` append 一行（**hash 由 engine 按归一口径计算**——created 基线 null、updated 基线 = manifest 现值；the agent 不手写 jsonl、不手算 hash）。字段语义：

  ```json
  {"card": "<slug>", "action": "created|updated|skipped:conflict",
   "baseline_content_hash": "<sha256>", "new_content_hash": "<sha256>|null",
   "raw": "<raw_path>", "tokens": <int>, "model": "<model-name>"}
  ```

  - `action` 标注本次操作（`created` / `updated` / `skipped:conflict` 等，非穷举）。
  - `raw` 仅派生自 raw 的卡填（source / 派生 concept）；**纯派生卡**（topic 枢纽、无 raw 锚定的统领 concept、entity 聚合卡）留空 `""`——engine 对 topic / entity 强制 `origin=manual`（SCHEMA §8.2），填了亦忽略。
  - `tokens` / `model` 由 the agent 填入（`--commit` 从 journal 取值落 log，本文 §5）；`tokens` 为**数量级估算**（the agent 即编译器，会话内无程序化用量接口可读，填报非精确值）——跨批次确定性成本对比用 `raw_bytes`（engine 按 session raw 清单统计，SCHEMA §12）。
  - `baseline_content_hash` / `new_content_hash` 计算口径见 §3（基于**归一化行尾后字节**（`read_bytes()` 后 `replace(b"\r\n", b"\n")`），非 `.encode()`；免疫 Windows CRLF↔LF 漂移，对齐 protocol_version 口径）。
- session journal 是变更集**唯一来源**（`--commit` 不读 git diff）。

### ④ 调 compile.py --commit

- 运行 `python .claude/skills/llm-wiki/engine/compile.py --commit <sid> <vault>`（cwd = 产品 repo 根）：
  - 读 session journal 作变更集；
  - **提交校验**：逐条重算磁盘卡 content_hash，须 == journal 的 `new_content_hash` **且**文件存在；不一致 → 标 suspect、跳过提交、报告，**不提交损坏卡**；
  - 校验通过后：staging 卡逐个 `os.replace` 到 `wiki/<type>/<slug>.md`、原子更新 manifest（write-temp + rename）、重组 `INDEX.md`（SCHEMA §11）、追加 `log.md`（SCHEMA §12）、清空 journal；manifest / hash 正本**最后写**。
- **batch 上限**：单次 `--commit` ≤ `compile_batch_limit`（默认 10，SCHEMA §13）；超限 `--plan` 退出码非零 + 提示分批（不自动切）。session 可跨多个 batch。

## 2. 选卡启发式

**候选卡**（任一命中即入候选集）：

- 与主卡**共享 ≥1 tag**（精确相等或前缀包含——`wiki/ai` 命中 `wiki/ai/*`，对齐 F4 成员反查含子 tag）；
- **alias 重叠**（大小写不敏感，与解析层一致）；
- 主卡已对其有**反链**，或它对主卡已有反链；
- **标题术语重叠**（去停用词后 token 交集 ≥1）。

**选取与更新规则**：

候选集来源：`--find-related` 输出（与本节四启发式一致，单一真相源）。

- 从候选集选 **5–15** 张最相关；**硬上限 15**，超出记"更多关系见 `INDEX.md`"。
- 关联卡更新**仅限**两类（不得改正文 / 其他 frontmatter）：
  1. 追加 `## 相关` 下的 `[[slug]]` 链接行（不 bump `updated`，SCHEMA §14）；
  2. 用 `conflicts` 字段（SCHEMA §9）标注与本次新证据**直接冲突**的事实。

**新主题检测**：候选集为空（0 候选）→ 这是**新主题信号** → 触发 §1②b 分层建模评估（三信号判据）+ §2.6 topic 枢纽评估（新主题域 + 已有 ≥1 source/concept 卡 → 建 topic 物化），**非静默孤立**。

**语义整合**（命中候选时，不止追加 `## 相关` 反链）：

1. **更新既有 concept 定义**：新证据补充 / 修正既有 concept（如新 raw 带来新细节 → 更新既有 concept 正文）；
2. **多源演化**：concept 更新时 frontmatter `sources` 追加新 raw 路径（多源派生 `raw_hashes`，否则新 raw 失锚被 `raw_unanchored` 兜底）；
3. **标 `conflicts`**：主张冲突 → 写 `conflicts`（主动评估，非被动）；
4. **并入既有 topic**：确认 tag 正确，成员列表靠 §2.6 F4 机械重生自动纳入（不重建）。

## 2.5 编卡写 summary（SCHEMA §5）

每张卡 frontmatter 写 `summary`：一句话（≤60 字）、纯文本**不含 `[[ ]]`**、概括本卡核心。`summary` 是语义摘要**唯一源**——topic 枢纽页（§2.6）成员定位句从它派生，不另写。缺 `summary` 由 lint `missing_frontmatter` 报；含双链由 lint `summary` 报。

## 2.6 topic 卡编制约定（SCHEMA §6.4）

topic 卡是手工/派生卡（无 raw，`origin=manual`），不走 §1 raw→compile，但 agent 编制时须按 SCHEMA §6.4 **三区结构**：

1. **静态成员列表**：全量列出 `tag-of` 命中的卡（按 tag 反查），每条 `[[slug]] — <一句话定位>`（定位句**派生自成员卡 `summary`**，不另写）。
2. **Dataview 表**：`TABLE title, status, confidence FROM #<tag-of> WHERE file.name != "<本卡 slug>" SORT file.name ASC`。
3. **核心导读嵌入**：按主题重要性**自选若干张**（非全量，2–4 张），`![[slug]]` 整篇嵌入。

**导读选卡启发式**：① 该主题的 concept 定义卡（必选）；② 奠基/关键 source；③ 直接相关的 comparison / decision。嵌入只服务人类视图——Agent 检索读到 `![[slug]]` 字符串**不展开**，不影响检索链 token。结构完整性（缺区）由 `lint.py:topic_structure` 兜底（§6）。

**agent 编 topic 时的占位形态**：写**一句话简介 + zone ② Dataview 块（照 §6.4 模板抄，F4 重生锚点不可省略）+ zone ③ 导读**；zone ① 只写标准标题行 + 单行占位（如 `（成员列表由 commit F4 机械重生填充）`）——手写静态成员列表是**立刻失效的缓存**（staging 无读者，commit F4 立即整段重写）。zone ① 占位必须带 `## ` 标题头（裸文本占位会被当 intro 永久保留）。

**前两区机械重生（F4）**：zone ①②由 `compile.py` 机械重生（`--commit` 后自动 + `lint.py --refresh-topics` 手动）——成员按 `tag-of` 反查全库（含子 tag），定位句派生成员卡 `summary`，Dataview 用 `#<tag-of>` + `WHERE file.name != "<本卡 slug>"`。zone ③导读嵌入是 agent 语义选卡，**重生不触碰**——重生只改前两区，③原样保留。agent 编 topic 时按上方**占位形态**写（一句话简介 + zone ② 完整 Dataview + zone ③ 导读 + zone ① 标题行+占位行）；之后改了成员卡的 tag / summary，下次 `--commit` 或手动 `--refresh-topics` 自动刷前两区。

## 3. staging 写卡 + 写前乐观锁

- **写卡目标**：`<vault>/.staging/<slug>.md`，**不直接写 `wiki/`**；由 `--commit` 校验后 `os.replace` 落盘。
- **写前乐观锁**：写卡前重读目标卡（若已存在），算当前 content_hash；若 ≠ manifest 记录的 baseline `content_hash` → 视为被人 / Obsidian 改过：
  - **放弃该卡**（不重试、不阻塞整批）；
  - journal 标 `action: skipped:conflict`，`baseline_content_hash` 记当前值、`new_content_hash: null`；
  - the agent 向用户列冲突清单待裁定。
- `--commit` 阶段再次重算磁盘 content_hash 校验（双重保险）。
- 崩溃残留（staging 文件 / 非空 journal）由 `compile.py --recover` 清理（§3.5）；`lint.py` 亦报"卡存在但 manifest 无条目"。
- **content_hash 计算口径**：写前乐观锁的 baseline、journal 的 `baseline_content_hash` / `new_content_hash`，凡算卡的 content_hash，须基于**归一化行尾后字节**（`read_bytes()` 后 `replace(b"\r\n", b"\n")`，对齐 `protocol_version` 口径），**不得**用内存字符串 `.encode()` 再 hash——否则 newline 转换会使 manifest 记录的 hash ≠ 磁盘字节，被 `lint.py` 的 `manifest_hash_stale`（SCHEMA §8.5）报为漂移。归一化行尾后字节免疫 Windows CRLF↔LF 漂移（compile.write_text 落盘 CRLF / git autocrlf / Obsidian 任一改 LF → 旧纯字节口径即误报 stale）；行尾非逻辑内容，归一后真正反映「内容是否变」。实现：Python `pathlib.Path.read_bytes().replace(b"\r\n", b"\n")`（`compile.py` 的 `compute_file_hash` 即此口径）。

## 3.5 库管理命令（归档 / 恢复 / 改名 / 崩溃恢复 · v1.6）

库管理命令是**运维向操作**（非编译流程），直接操作文件系统 + manifest，**不走 staging/journal/commit**（§3 staging 仅供编译流程）。原子性靠 `_write_manifest`（write-temp+rename）最后写保证。

- **删 raw → 归档（`compile.py --archive [--apply]`）**：lint `raw_lost` 报告 raw 失联的单源卡（`raw_hashes` 所有源失联）；`--archive` dry-run 列候选，`--apply` 移卡 `wiki/<type>/` → `archive/<type>/` + manifest 标 `archived`/`archived_at` + regen INDEX。多文件移动逐个 `os.replace`，任一失败回滚已移文件 + manifest 不写。归档卡移出活跃集（§8.5）。多源卡部分失联只警告、不归档；manual 卡不涉及。lint 另有 `raw_unanchored`（raw 视角：raw 存在但无卡锚定 → warning）与 `raw_hashes_stale`（raw 内容已改待重编 → warning），三条 raw 相关 rule 互补（SCHEMA §8.5）。
- **恢复（`compile.py --restore <slug>`）**：`archive/<type>/` → `wiki/<type>/` + 清 `archived`/`archived_at` + regen INDEX。raw 仍缺则保留 `raw_hashes`（lint 重报 `raw_lost` 提醒，不静默降级 manual）。
- **改名（`compile.py --rename <old> <new>`）**：迁移 manifest 条目（old→new key）+ 全库替换 `[[old]]`→`[[new]]` + 旧 slug 入新卡 `aliases` 兜底。写新卡 → 改引用 → 删旧卡 → manifest 迁移 + regen INDEX + `_write_manifest` 最后写。
- **崩溃恢复（`compile.py --recover`）**：检测 staging 残留 / 非空 session journal，按磁盘实际状态 + journal 意图收敛 manifest 到与磁盘一致态（已落盘卡前进、未落盘卡回退），清理 staging 残留、清空 journal。幂等（全基于磁盘真值裁决）。

lint 另有 `isolated_source`（source 卡无 `[[slug]]` 出链且无入链 → warning，提示 §1②b 分层建模 / §1②c 网络融入，或标 frontmatter `standalone: true` 声明独立主题；与 orphan（SCHEMA §10.2）互补——orphan 豁免 source、本 rule 专查 source 连接度）。

## 4. compile 时 confidence 赋值

the agent 在 ② 编译主卡时按证据判据赋 `confidence`（SCHEMA §7.2）：

| 证据 | `confidence` |
|------|--------------|
| 权威一手 / 学界定论 | `high` |
| 单一或二手来源 | `medium` |
| 存疑 / 推测 / 无引用 | `low` |

- source sha256 变化触发 recompile 时**重评** confidence。
- **非 recompile 触发**的降级：发现撤稿 / 反驳 → the agent（语义 lint 或人工）降级 + 记 `conflicts`（SCHEMA §9）。
- 防塌缩由 `lint.py` 负责（SCHEMA §7.4：`status=stable` 的卡中 >80% 为 high → 警告）。

## 5. journal → log 承载

- the agent 编译时**写 session journal**，**不直接写 `log.md`**。
- journal 字段 `tokens` / `model` 由 the agent 填入（`tokens` 为数量级估算，口径见 SCHEMA §12）；`compile.py --commit` 从 journal 取值，按 SCHEMA §12 格式追加 `log.md`（`{date, sid, raw_path, sha256, card_ids[], tokens, raw_bytes, model}`——`raw_bytes` 由 engine 按 session raw 清单确定性统计，不经 journal、不由 the agent 填报）。
- `log.md` 超 1000 行由 `compile.py` 自动轮转为 `log-YYYY-MM.md`（SCHEMA §12）。

## 6. 周期性语义 lint（§7 第二层）

`lint.py`（Python 结构层）兜底可机器判别的检查（孤儿 / 断链 / hash 双向同步 / stale 等，清单见 SCHEMA 各节）。以下**语义判断超出 Python 字符串能力，必须由 the agent 周期性跑**：

- **术语归一**：同概念异名是否应坍缩到同一卡 / 入 `aliases`。
- **tag 合并 / 拆分建议**：近重复 tag 或一个 tag 过宽应拆。
- **语义近重复**：两张卡讲的是否本质同一概念（非字面重复）。
- **stale 复查**：`status=stale` 的卡内容是否仍旧 / 已被新卡覆盖。

> **触发周期与阈值随用随定，不写死**（属 AGENTS.md 实施细节，G6）。语义 lint 产出**报告 / 建议**；破坏性自动修需显式开关。

## 7. 约束自检矩阵

| 约束 | AGENTS.md 落点 | 机器判别要素 |
|------|----------------|--------------|
| **C2-a** 选卡启发式 | §2 | 候选=共享 tag / alias / 反链 / 标题术语；选 5–15、硬上限 15 |
| **C2-b** staging 写卡 | §3 | 写 `<vault>/.staging/<slug>.md`，不直接写 `wiki/` |
| **C2-c** 写前乐观锁 | §3 | 写前比对 baseline content_hash，变化→`skipped:conflict`、不重试不阻塞 |
| **C2-d** 提交校验 | §1④ | `--commit` 重算 content_hash == journal、文件存在，不一致跳过 |
| **C3-a** confidence 赋值 | §4 | 证据→high/medium/low 判据表；recompile 重评 |
| **C3-b** 非 recompile 降级 | §4 | 撤稿 / 反驳→降级 + 记 `conflicts` |
| **C1** journal→log | §5 | `tokens`/`model` 写 journal，`--commit` 取值落 log |

---

*文档结束。本文件是编译器执行协议真相源；规则变更直接改本文件（并同步 engine 实现）。*
