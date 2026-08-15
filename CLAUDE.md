# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 语言（铁律）

**本项目语言为中文。** 除以下情况可用英文外，一律使用中文：

- 代码、命令、标识符；
- 专有技术名词（如 RAG、Token、Embedding、AGENTS.md）；
- 为保持原义、避免歧义必须保留的英文描述（如本文件「工作规范」章节原文引入的提示词）。

## 项目概述

**my-llm-wiki** 是一个「编译时 RAG / compile-time RAG」知识库系统的开发项目：用 LLM 当"编译器"，把原始文档一次性编译成结构化、双向链接的 Markdown 知识卡片，查询时只读 wiki、不重新检索。

本仓库含两部分：
- **产品 repo**（`src/`）—— Path A 下 `src/` **保持空**（预留给 Path B 产品化）；engine（compile/lint/ingest_front）+ 协议（SCHEMA/AGENTS/adapters）+ 测试在 `.claude/skills/llm-wiki/` 与 `tests/`（Phase V 从 vault 搬入产品 repo，vault 退化为纯内容）。
- **知识库实例 vault**（`vault/`）—— 自包含、可被 Obsidian 直接打开的知识库；**独立 git 仓库**，本 repo 用 `/vault/` 忽略之。

## 当前状态

Phase I（T0–T4 · 手工可用）+ Phase II（T5–T7 · `compile.py`/`lint.py` 自动化 + Obsidian + M1–M7 终验）**已完成**（vault 分支 `phase-ii` 验收 PASS）。Phase III（5 模块 M1–M5）**已完成**——M1 内容展现 + M2 topic 自动化 + M3 commit/格式层 + M4 库管理命令（F3 归档/恢复 + F6 改名 + F7 崩溃恢复）全实施，M5 lint 自动修经 step 0 评估**剔除**（可修 rule 已有独立命令 sync/refresh-topics/archive）。

Phase IV 技术债批次（2026-07-18）**收口**：精选 4 条债——BL-1（`manifest_hash_stale` lint rule，warning，堵 CRLF hash 漂移）+ BL-2（AGENTS §3 钉 `content_hash` 落盘字节口径 + §1③ 交叉引用）+ BL-11（`_derive_raw_hashes` helper，commit/recover 共用）+ BL-13（rename ③ skip old）。pytest 130 passed、真 vault lint 0 stale。lint rule 15→16。详见 [登记册](docs/backlog/future-work-and-tech-debt.md) + [plan](docs/superpowers/plans/2026-07-18-tech-debt-batch.md)。

**Skill / vault 解耦（Phase V · 2026-07-18）已完成**：KB 管理能力（engine + 协议）从 `vault/.scripts/` 搬入产品 repo `.claude/skills/llm-wiki/`（单一 Skill，5 动词入口）；vault 退化为纯内容（raw/wiki/manifest/config），无治理 md（`AGENTS.md` / `CLAUDE.md` / `.scripts/` 全移除）。lint rule 16→17（加 `protocol_stale`）；pytest 142 passed。详见 [重构 spec](docs/superpowers/specs/2026-07-18-skill-vault-decouple-design.md)。

**BL-3 入库前端（2026-07-18）已完成**：在 ingest 第 1 步前加归一化前端 `engine/ingest_front.py`——异构文档（pdf/word/excel/ppt/md/图片/文件夹）自动归一化成标准 `raw/<type>/<id>.md`（URL 走 web-reader MCP，agent 编排）。分层后端：PDF/图片→MinerU 在线（stdlib urllib，受 `INGEST_PDF_BACKEND` 控制；**CDN 下载局部用 curl_cffi**，见「开发约定」）/ Office·文本→markitdown 本地（subprocess）/ md→拷。raw type 封闭 6 类（web/paper/code/chat/doc/video）单一源（SCHEMA §2.5）+ compile/lint 镜像 + lint `raw_type_unknown` 护栏（rule 17→18）+ 契约测试。pytest 142→168 passed + 5 skipped（L2 integration）；L2 mineru table/scan 真跑 PASS。详见 [BL-3 plan](docs/superpowers/plans/2026-07-18-bl3-ingest-front.md) + [spec](docs/superpowers/specs/2026-07-18-bl3-ingest-front-design.md)。

**MinerU 精准解析重构（2026-07-19）已完成**：`convert_mineru` 切精准解析 API（Bearer token，`/api/v4/file-urls/batch` 申请 + `/api/v4/extract-results/batch/{id}` 轮询 + `full_zip_url` zip 解压 `full.md`）；轻量 API 退役。**栈分工（R1 实测定稿）**：curl_cffi 3 步（POST / GET 轮询 / CDN zip）+ Step 2 PUT **urllib 空 CT 例外**（curl_cffi PUT+data 强制 octet-stream 破坏 OSS 空 CT 签名，详见 [LEARNINGS L23](docs/LEARNINGS.md)）；官方 `mineru-open-sdk` 出局（httpx 同 OpenSSL 栈撞墙 + `download()` 不可 hook）。`MINERU_API_KEY`（必需）/`MINERU_MODEL`（默认 vlm）env。pytest 168→173 passed + 5 skipped（旧标，后续小幅 +3 未记，实际基线 176——见下 BL-24/25/26 段同步修正）。详见 [重构 spec](docs/superpowers/specs/2026-07-19-mineru-precision-api-design.md)。

**BL-24/25/26 技术债批次（2026-07-27）已完成**：精选 3 条债收口——**BL-26**（CRLF 误报根治，高优：`compute_file_hash` 升级「归一化行尾后字节」（`read_bytes().replace(CRLF→LF)`，推广 `protocol_version` 先例）+ 7 处 content_hash/adapter_version 写入点统一走 helper + 协议文档口径升级（AGENTS §1③/§3 + SCHEMA §8.1/§8.5 + 飞书 SOP §5 + LEARNINGS L24 新 Phase VII 段，L11/L13 标 superseded）+ `.gitattributes * text=auto eol=lf`（产品+vault，不 renormalize）+ vault-test 历史 manifest rehash，lint 0 finding（manifest_hash_stale 10→0 / protocol_stale 15→0））/ **BL-25**（engine 三脚本 stdout 跨平台 UTF-8：`_ensure_utf8_stdio` 内联不判断平台，Linux no-op / Windows 修 GBK + 三类异常兜底）/ **BL-24**（MinerU 图落盘修法 a：`convert_mineru` 扩 4-tuple `(md,status,err,images)`（zip images/* 全提取含 orphan）+ main 落 `.ingest-in/<stem>.images/` + 改写 md 图链（`_rewrite_image_links`，spike 定稿正则）+ `_entry.images_count`；修法 b 延期——视觉能力栈，BL-20 同源）。三模块 review approved。pytest 176→**185 passed** + 5 skipped（**基线实测 176——旧标 173 陈旧，本批同步修正**；本批 +9：BL-26+3 / BL-25+3 / BL-24+3）；lint rule **18 不变**（本批改口径/加 helper，未加 rule）。review 产生延期项 **BL-27**（主 vault manifest rehash，本批 scope 锁 vault-test，**2026-07-27 后续完成** vault `64ca9e5`，lint stale 18 清零）/ **BL-28**（agent 编排文档化 `.images/` 一起搬 raw，**BL-24 扩展已消解**）/ **BL-29**（Phase III 测试脚手架「落盘字节」措辞 sweep，冻结脚手架下次解冻时同步）。详见 [登记册](docs/backlog/future-work-and-tech-debt.md) + [plan](docs/superpowers/plans/2026-07-27-bl24-25-26-tech-debt.md) + [spec](docs/superpowers/specs/2026-07-27-bl24-25-26-tech-debt-design.md)。

**BL-24 扩展：raw 图搬运层（2026-07-27，用户反馈触发）已完成**：BL-24 engine 层只落 `.ingest-in/` 图、缺 agent 搬运层致 raw 图断（用户反馈「raw 下图不显示」）；补 `place_raw_images(vault,stem,raw_type,raw_id)` helper（落 `raw/<type>/<id>/images/` + 独立 `_RAW_IMG_RE` 规整图链裸 `images/`）+ `--place-raw-images` CLI + `refs/ingest.md` B2 混合 agent 工作流文档。**关键决策**：raw 布局 B2 混合（有图→`raw/<type>/<id>/{index.md,images/}` 图链裸 images/ 零改写；无图→`raw/<type>/<id>.md` 扁平）——compile/lint 结构无关（已证实）。辽宁奥瑞金 raw flat→B2 实迁验证（11 图含 orphan + 引用同步 + 卡 hash 重算，lint 0/0/0）；helper byte-preserving（不污染行尾）。**BL-28 消解**（agent 编排文档化本扩展完成，backlog BL-28 ✅）。pytest 185→**190 passed** + 5 skipped。

**BL-30 可选测试增强（2026-07-27）已完成**：BL-24/25/26 final review 累积的 4 条 optional 测挂账落地——`_ensure_utf8_stdio` happy-path spy / `--place-raw-images` CLI smoke / byte-preserving CRLF 保持 / `place_raw_images` 端到端；④ 真跑「分布式推理与量化部署.pdf」（MinerU vlm，images_count=27 含 8 orphan 全搬）作真实出口证据。pytest 190→**195 passed** + 5 skipped。

**BL-32 raw↔wiki 引用关系（2026-07-27，用户发现 Obsidian 图谱 raw 漂浮触发）已完成**：三层职责分离——层1 frontmatter `sources` 机器契约（compile/lint 按 path 读，不动）/ 层2 source 卡正文 `## 原文` 段 markdown link（compile `_inject_source_links` 机械注入，Obsidian 可点跳 raw 原文）/ 层3 graph filter `-path:raw/`（隐 raw 节点；filter 不影响 link 可点性）+ source 建卡决策树明文进 AGENTS §1②（独立完整文献→source 卡；碎片→融入）。graph.json 随库分发（`.gitignore` 解除例外）。两库（vault-test+vault）回填。pytest 195→**200 passed** + 5 skipped。详见 [spec](docs/superpowers/specs/2026-07-27-raw-wiki-reference-design.md) + [plan](docs/superpowers/plans/2026-07-27-raw-wiki-reference.md)。

**Skill 文档自闭环解耦（2026-07-27，用户原则）已完成**：Skill/vault 说明文档（AGENTS/SCHEMA/adapters/refs/templates/SKILL）禁引用项目 docs（specs/plans/backlog/LEARNINGS）——内容内联，迁移不断链。删 ~56 处 `spec §x.x` / `附录 C` / `LEARNINGS` 出处标注 + SCHEMA/AGENTS 来源声明改自身权威（不再「spec 上位契约，以 spec 为准」）+ §16/§7 自检矩阵删「spec 来源」列。engine 脚本注释按用户「不改」保留。pytest 200 passed 保持。原则进「开发约定」+ 记 memory。

**BL-19/20/21/22 小修批次（2026-08-01，SDD 流程）已完成**：4 条独立小修一次性收口——**BL-19**（`protocol_stale` 端到端闭环测：改协议字节→pv 变→lint 全卡 stale→`migrate_protocol_version(force=True)` 刷→清零）/ **BL-20**（Pillow 合成图片型 `scan_type.pdf` 替代 ImageMagick 降级文字型 + 宽松 OCR 断言；**L2 真跑 PASSED** MinerU vlm OCR 14.73s fox/quick 命中，scan_type.pdf 2052→60800 bytes）/ **BL-21**（`ingest_front` rc=2 语义收窄：仅 `failed>0 and ok==0` 触发，全 unsupported 走 rc=0+warning；同步 `test_sniff_blocks_fake_pdf` 断言）/ **BL-22**（`convert_mineru` except 细分 curl_cffi `Timeout`/`ConnectionError`，排障可辨方向；PUT urllib 网络异常留兜底为已知边界）。整批**不改 AGENTS/SCHEMA**（protocol_version 不变，不回填 vault）。pytest 200→**205 passed** + 5 skipped 无回归；每 task review ✅ + final whole-branch review（opus）Ready to merge。详见 [登记册](docs/backlog/future-work-and-tech-debt.md) + [plan](docs/superpowers/plans/2026-08-01-bl19-20-21-22-minor-fixes.md)。final review Minor 2（convert_mineru import 死代码，既有结构）另登记 BL-33（**已修**：curl_cffi import 移进 try 内，except ModuleNotFoundError 真生效；+1 测，pytest→**206**）。

**复盘清单修复批次（2026-08-01，Agent Skill 课件入库测试触发）已完成**：subagent fresh-eyes 复盘 + SDD 执行 5 项——**B-1**（SCHEMA frontmatter `hash`「幽灵必填」根治：标必填但 compile/lint 全不读，方案 1 降级为可选人类镜像，§2/§5/§8.2 三处一致指向 manifest `raw_hashes`；**触 pv**→两 vault 回填 force=True，protocol_stale 清零）/ **B-2**（refs/ingest.md helper `<stem>` vs `<id>` 参数语义注释）/ **A-1/A-2**（LEARNINGS Phase VIII：暂存 stem≠raw_id / 编卡手动步骤自动化点）/ **B-4**（adapters/doc.md TODO 补 PDF/MinerU 实测）。final review（opus）Ready to merge。pytest **206 passed** + 5 skipped 无回归。详见 [登记册](docs/backlog/future-work-and-tech-debt.md) + [plan](docs/superpowers/plans/2026-08-01-retrospective-fixes.md)。同期测试发现 **BL-34**（place_raw_images 正则不支持 stem 含空格/()，独立登记未做）。

**同步机制 P0-P1（2026-08-01，用户发现改 raw 后 lint 0 finding 误导）已完成**：填补同步 gap——**P0** lint 加 `raw_hashes_stale` rule（18→19，manifest `raw_hashes` ≠ 当前 raw `compute_file_hash` → warning；双覆盖 raw 改 + 记录漂移；与 `raw_lost` 互补不重复）/ **P1** AGENTS §1① 强化「编译前必先 plan（铁律）」+ plan 是 raw 同步唯一**自动**入口（lint 现报被动 + 不扫未注册新 raw）。机制实测：lint vault-test 报 raw 改动（不再 0 finding 误导）；同步基于 sha256 不依赖 git。P2（manifest-only refresh 快速路径）/ P3（Obsidian 插件·cron 自动）⏸️ 延期（BL-35）。pytest **209 passed** + 5 skipped。详见 [登记册](docs/backlog/future-work-and-tech-debt.md) + [plan](docs/superpowers/plans/2026-08-01-sync-mechanism-p0-p1.md)。

**B 根治：raw_hashes 从 source 卡 `sources` 派生（2026-08-01，vault-test 实测 source 卡 raw_hashes 漏记触发）已完成**：根因——compile manifest `raw_hashes` 旧从单一 raw 派生（`_derive_raw_hashes` 单字符串签名），多源 source 卡次要源漏记 + `--sync` 注册的 source 卡 raw_hashes 永远 `{}`（SCHEMA §8.2 L543「多源卡记各源」实现违约）；后果是漏记 raw 改/删 lint 都不报（同步盲区）+ plan 永报 to_compile。根治——`_derive_raw_hashes` 改多源签名（遍历 frontmatter `sources`）+ `_normalize_sources` helper（`_inject_source_links` 复用 DRY）+ commit/sync/recover 三入口改传 sources + sync 区分 source/manual（origin 配套主源）+ 新 `rederive_raw_hashes`（`--rederive-raw-hashes` CLI，与 `--migrate-protocol-version` 对称的 manifest 修复入口，按 wiki 卡 sources 重算 raw_hashes/origin/adapter_version，不动 content_hash/pv）。**不触 pv**（协议文档不改，raw_hashes 派生是实现细节非协议）；plan_compile/archive 无需改（已多源感知）。两 vault 存量修复实测：vault-test 2 卡（code-secret-garden-rag-architecture + anthropic-contextual-retrieval）+ vault 2 卡（lewis-rag-2020 + anthropic）漏记清零 → vault-test plan to_compile 2→0 / lint 0。SDD 3 task + final whole-branch review (opus) Ready to merge；Minor 1/4（origin/av 副线四入口分两派 + 三处重复）登记 BL-36 另批。pytest 209→**213 passed** + 5 skipped。详见 [plan](docs/superpowers/plans/2026-08-01-raw-hashes-from-sources.md)。

**BL-34/36 收口：raw_hashes/origin/sources 派生体系收尾（2026-08-01，B 根治 final review Minor + orphan 补救触发）已完成**：三条一次性收口——**BL-36①③ engine 统一**：抽 `_derive_sources_fields` helper，commit/sync/recover/rederive 四入口统一从 source 卡 `sources` 多源派生 `origin`/`adapter_version`/`raw_hashes`（规约态 rederive 幂等、非规约态 commit `origin=sources[0]` 对齐主源；`3506f75`/`8001cf7`）/ **BL-36② 协议约束 + lint**：AGENTS §1② 加「派生卡 sources 锚定」bullet + SCHEMA §8.2 收口「多源衍生卡源追踪开放问题」（衍生卡分两类显式约束：派生自 raw 必记 sources / 纯派生才 manual）+ §8.5 加 raw 三 rule 组（`raw_lost`/`raw_hashes_stale`/`raw_unanchored`）+ lint `raw_unanchored`（rule 19→20，raw 视角查孤立 raw，防派生卡漏 sources；`3b25c15`）/ **BL-34**：`_RAW_IMG_RE` `[^)\s]*`→`.*?`（stem 含空格/`)` 图链规整；`b5177c3`+`78aede7`）。**触 pv**（AGENTS+SCHEMA 字节变）——两 vault force migrate 回填。pytest 213→**220 passed** + 5 skipped；lint rule 19→20。详见 [登记册](docs/backlog/future-work-and-tech-debt.md)。

**BL-37 知识编译深度建模与网络整合（2026-08-01，vault-test agent-skill 课件入库图谱孤立触发）已完成**：补协议「知识编译」维度——当前 AGENTS §1②「1 主卡+关联卡」+ §2 启发式只支撑文献入库（1 raw→1 source 卡+被动反链），内容丰富文档入库沦为孤立单 source 卡（agent-skill 课件含三代 Agent 范式/Function Calling/MCP/Harness 却只 1 张 source）。**引导式**（agent 自主判断 + lint warning 兜底，非强制——agent 判断密集，强制怕过度建模）：AGENTS §1② 扩展四动作（a 主卡 / b 分层建模三信号合取判据[多独立概念/定义价值/预期复用]+中粒度 / c 网络融入[新主题检测 0 候选触发 + 语义整合：更新 concept+sources 追加/标 conflicts/并入 topic] / d 关联卡；b/c 额外派生非 type 替代）+ §2 新主题检测/语义整合 + §3.5 互补；SCHEMA §6.0 concept/topic 触发判据 + §5/§5.1/§6.3/§8.5 `standalone` 字段（字符串 true/false，`parse_card` 不解析 bool）+ `isolated_source` rule。**engine 基本不动**（compile `_FM_FIELD_ORDER` 加 standalone 序列化镜像 + lint `isolated_source` rule [source 卡无出链无入链→warning，`standalone: true` 豁免，与 orphan §10.2 互补]，warning 不阻断）。**对抗审查（opus）Critical=0**（hash 校验体系经 compile.py 逐条核对自洽：concept 卡独立 content_hash / source 加反链走 §14 不 bump updated 但 content_hash 更新 / `_derive_sources_fields` type-agnostic / pv migrate 只刷 pv）+ 5 Important + 4 Minor 全吸收（含 plan 阶段读代码修正 standalone 字符串类型）。SDD 6 task 每 task review ✅。触 pv 两 vault force migrate 回填（protocol_stale 全清零；`isolated_source` 实测：vault-test 报 agent-skill 该分层 + aorijing 独立主题、vault 无孤立）。pytest 220→**227 passed** + 5 skipped；lint rule 20→21。详见 [登记册](docs/backlog/future-work-and-tech-debt.md) + [spec](docs/superpowers/specs/2026-08-01-bl37-knowledge-compilation-deep-modeling-design.md) + [plan](docs/superpowers/plans/2026-08-01-bl37-knowledge-compilation-deep-modeling.md)。

**BL-38 纯派生 topic 卡 origin 误派生根治（2026-08-01，BL-37 验收触发）已完成**：BL-37 分层建模验收发现纯派生 topic `domain-ai-agent` 被 commit 误设 `origin=raw path`——根因双面：① AGENTS §1③ 未钉 journal `raw` 字段对纯派生卡（无 raw 关联）应 null，agent 给 topic journal 填了 raw；② `_derive_sources_fields` fallback_raw 分支不区分纯派生 vs 漏记 sources（type-agnostic 看不见 type）。**a+c 双兜底组合**：engine `_derive_sources_fields` 加 `card_type` 参数，`card_type=="topic"` 永远短路返回 `("manual", {}, "")`（不看 sources/fallback_raw）+ commit/sync/recover/rederive **四入口统一**传 `card_type`（commit 从 staging 卡 frontmatter `type` 读（`parse_card(staging)`）、sync/recover/rederive 从 wiki 卡 frontmatter `type` 读，规约态+非规约态双覆盖）；AGENTS §1③ 钉 journal `raw` 字段语义（有 raw 关联填 path / 纯派生卡留空 null，从源头防填错）。**不加 lint rule**（engine 硬兜底从根上杜绝；concept 同类问题属「漏记 sources」由 §1②「派生卡 sources 锚定」+ raw_unanchored/isolated_source 覆盖，不另 engine 兜底——spec §7 已知边界）。4 端到端测（commit 回归 topic journal 填 raw 仍 origin=manual / recover 回归 / concept fallback 防误伤 / rederive 幂等）。SDD 4 task 每 task review ✅。触 pv 两 vault force migrate 回填（protocol_stale 全清零；topic origin 验证：vault `domain-ai-rag` + vault-test `domain-ai-rag`/`domain-ai-agent` 全 manual，纯防未来）。pytest 227→**232 passed** + 5 skipped；lint rule **21 不变**。详见 [登记册](docs/backlog/future-work-and-tech-debt.md) + [spec](docs/superpowers/specs/2026-08-01-bl38-topic-origin-manual-design.md) + [plan](docs/superpowers/plans/2026-08-01-bl38-topic-origin-manual.md)。

**别名冲突根治 + AGENTS §1① 同步（2026-08-09，project-overview 对抗审查 + `--plan` 触发）已完成**：三件收口——**M1 别名数据**：`--plan vault` 报 `code-secret-garden-flash-attention <-> flash-attention` 同声明 alias `Flash Attention`（SCHEMA §4.4）；foundations 入库临时脚本绕过 plan 直 commit 致冲突落盘。改 source 卡 aliases 删 `Flash Attention`（concept 保留规范名）+ staging/journal/commit 更新 manifest；plan 复核 0 冲突。**B1 lint 兜底（根治检测盲区）**：alias 冲突原仅 `--plan` 检测（commit_session 不查、lint 不报），落盘后 lint 看不见（同 raw_hashes「lint 0 ≠ 干净」一类盲区）；lint 加 `alias_conflict` rule（复用 `_collect_alias_owners`，warning 报而不拦，与 plan「不阻断整批」一致），SCHEMA §4.4 注「plan 前置门 + lint 日常兜底」。**M2 AGENTS §1① 同步（触 pv）**：L33「（origin=manual）」改为 sync 实从 sources 派生口径（BL-36② 遗留括号没 sweep）；L34「不扫未注册新 raw…lint 静默」收窄——`raw_hashes_stale`/`raw_lost` 才只遍历已登记条目，`raw_unanchored` 扫 `raw/` 全目录（lint.py:487）；两 vault force migrate 回填（protocol_stale 全清零；vault 0 finding；vault-test 余 7 条预存 `raw_hashes_stale` 测试数据漂移、非本批引入）。project-overview.md §7.3 lint 表 21→22 + 加 `alias_conflict` 行。SDD plan 驱动。pytest 232→**234 passed** + 5 skipped；lint rule 21→**22**。详见 [plan](docs/superpowers/plans/2026-08-09-alias-conflict-and-agents-sync.md)。

**BL-39…46 优化修复批次（2026-08-15，两轮飞书批量入库复盘触发，SDD 流程）已完成**：四模块收口——**engine 4 新命令 + 2 增强**（`compile --journal-append`：agent 只声明 card/action/raw/tokens/model，hash 由 engine 按归一口径算、不手写 jsonl / `compile --append-related`：反链追加机械命令（乐观锁+staging+journal 一条龙）/ `compile --find-related`：编卡检索统一入口（四信号：tag 精确+前缀 / alias 反查 / 反链互指 / 标题 token；执行期修 I1 单参 vault 缺省 cwd）/ `ingest_front --normalize-md`：飞书型 md 归一（行级删键 + diff 防御 + 全量拷图）；+ plan 输出 batch_limit 生效值 + `_derive_sources_fields` entity 短路[BL-38 同型]）/ **协议判据 6 处**（AGENTS 五处：平铺判定序 / 检索前置第 0 步 / 证据出处专行 / topic 占位形态 / journal 命令化 + SCHEMA 五节：entity 判据总表[tool/product/benchmark + person/org/project/other] + benchmark 枚举三处镜像 + entity sources 收口 + topic zone① 占位；pv 两变）/ **飞书 SOP 六处 + refs/ingest.md 三处**（新命令用法 + query 抽查验收 + batch_limit 提示）/ **两 vault 回填 + entity 存量**（pv force migrate protocol_stale 双清零：vault 63 卡 `3d1879f` / vault-test 27 卡 `9cc1c29`；主 vault entity 卡 **3 张首建**——easy-dataset[tool]/mmlu[benchmark]/ollama[tool]，BL-41 判据首应用 + 11 追加卡反链，vault `e74996d`；验收四项全过：lint 0 finding / manifest origin=manual×3 / plan alias_conflicts=0 / query 抽查通）。**新命令生产首跑**（T12 entity 回填全链）通过。pytest 234→**265 passed** + 5 skipped（+31，含 final review 吸收 I-1 双链 pipe 变体修 +1）；lint rule **22 不变**（本批不加 rule）。执行期新登记 BL-47（DeepSeek entity 17 卡超阈未建——plan 经验性预期与实测不符）/ BL-48（append-related skipped_staging 处置路径无文档）。详见 [登记册](docs/backlog/future-work-and-tech-debt.md) + [spec](docs/superpowers/specs/2026-08-15-bl39-46-batch-design.md) + [plan](docs/superpowers/plans/2026-08-15-bl39-46-batch.md)。

**BL-47/48 收口批次（2026-08-15，plan-only + SDD）已完成**：两条收口——**BL-48 全 orbit**：staging-occupied 处置文档**双落点**（AGENTS §1②d 原则句 + refs/ingest.md 第 3 步处置三步，编排层主落点在 refs）+ M-G 三处协议 sweep（AGENTS L46 sources 锚定 entity 例外 + L64 纯派生枚举加 entity + SCHEMA §2 含义列加「基准」）+ ⑤ `normalize_md` 落盘序（先拷图后写 md，中途 OSError 不落半成品 md）+ ⑫ SCHEMA §15「何时双建」去冗余；触 pv `f9a75c00→e234f9ea`，两 vault force migrate 回填（vault 66 条 `5a79bea` / vault-test 27 条 `53efc6f`，protocol_stale 双清零）。**BL-47**：主 vault DeepSeek entity 卡首建 `wiki/entities/deepseek.md`（`entity-type: org`——公司聚合点，模型系 V3/R1 进内容与 aliases；aliases [深度求索, DeepSeek-V3, DeepSeek-R1]，正文 17 卡库内表述综合）+ 17 卡反链 `--append-related` 同步（vault `cad6385`，21 files）；验收四项全过（lint 0 / origin=manual / alias_conflicts 0 / query 抽查通），新文档随行生产二跑、`skipped_staging` 未触发（单实体 append，如 plan 预期）。两轮模块 review Approved（0 Critical / 0 Important；Minor 滚存 5 条措辞/裁量级不阻断）。pytest 265→**266 passed + 5 skipped**；lint rule **22 不变**（本批不加 rule）。详见 [登记册](docs/backlog/future-work-and-tech-debt.md) + [plan](docs/superpowers/plans/2026-08-15-bl47-48-batch.md)。

**BL-49 修正 + 优化后首轮编译验证（2026-08-15，微批次）已完成**——AGENTS §1②d 措辞对齐 CLI stdout（触 pv `e234f9ea→cceff71b`，两 vault force migrate 回填 67+27 条，protocol_stale 双清零）+ DeepSeek 卡 summary 精化（F4 联动重生 2 topic zone①）。vault-test 优化后首轮编译实测：lint 7→**0 finding**、8 卡（含 plan av 双比对检出的 adapter_version 陈旧第 8 卡 lewis-rag-2020）全程新命令链——零手算 hash / 零手写 jsonl / 零记忆选卡；新登记 **BL-50**（`adapter_stale` lint rule 评估，av 盲区）。pytest **266 passed + 5 skipped 不变**、lint rule **22 不变**。详见 [登记册](docs/backlog/future-work-and-tech-debt.md)。

- engine 已完整实施（产品 repo `.claude/skills/llm-wiki/engine/`）：`compile.py`（plan/commit/sync + archive/restore/rename/recover）+ `lint.py`（**22 rule**）+ `ingest_front.py`（BL-3 归一化前端）+ `protocol/`（SCHEMA + AGENTS + adapters/）。
- `src/` 仍空（Path A，预留 Path B）；`tests/` 不再空——含 `test_compile.py` / `test_lint.py` / `test_ingest_front.py` / `test_ingest_front_integration.py`（L2）+ `fixtures/` + `conftest.py` + `requirements-dev.txt`。
- **动手前先读**：[设计 spec](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)（版本号由文档内管理）；做 Phase III 加读 [Phase III backlog](docs/superpowers/specs/2026-07-13-phase-iii-backlog.md) + [开发流程手册](docs/prompts/2026-07-13-phase-iii-development-flow.md)；任何实施前读 [LEARNINGS.md](docs/LEARNINGS.md)（踩坑预警）。

## 仓库结构（双仓）

```
my-llm-wiki/            # 产品 repo（本仓库）
├── CLAUDE.md           # 本文件 = 项目开发宪法
├── docs/                # 契约/计划/复盘/手册（详见「关键指针」）
├── src/                # Path A 下保持空（预留给 Path B 产品化）
├── tests/              # engine 单测 + L2 集成 + fixtures（test_compile/lint/ingest_front* + conftest + requirements-dev.txt）
└── vault/              # 独立 git repo（被 /vault/ 忽略）
```

- 产品 repo 根 `.gitignore` 必含 `/vault/`；vault 有自己的 `.git` 与 `.gitignore`（忽略 `.search/`）。
- 新机器需**两步 clone**（产品 repo + vault repo 分别 clone），见 [设计 spec §4.4](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)。

## 开发约定

- **技术栈已锁定（Path A）**：编译器即 Claude Code（读 `.claude/skills/llm-wiki/protocol/AGENTS.md`，无独立工具）；engine 薄脚本用 **Python**（stdlib 优先、**基本零依赖**——compile/lint 零第三方 import；`ingest_front.convert_mineru`/`check_mineru_reachable` 用 `curl_cffi`（精准解析 API 3 步：POST / GET 轮询 / CDN zip + **Step 2 PUT urllib 空 CT 例外**），因本机 Windows OpenSSL vs cdn-mineru CDN TLS 栈级不兼容 + 官方 SDK 用 httpx 同撞墙且不可 hook，无纯 stdlib/requests 解，2026-07-18 用户授权 BL-3 局部用、2026-07-19 扩精准解析全栈；详见 LEARNINGS L20/L23），落点 `.claude/skills/llm-wiki/engine/`（`compile.py` / `lint.py` / `ingest_front.py`）；markitdown 经 subprocess CLI 调（不 import）。`src/` 在 Path A 下**保持空**（预留给 Path B 产品化）。详见 [设计 spec §4.3](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)。
- **Skill / vault 解耦**：KB 管理能力（engine + 协议）在产品 repo `.claude/skills/llm-wiki/`（单一 Skill，5 动词入口）；vault 是纯内容（raw/wiki/manifest/config），无治理 md。进 vault 子目录操作时，agent 靠已加载的 Skill（非 vault 内 CLAUDE.md）拿上下文。详见 [重构 spec](docs/superpowers/specs/2026-07-18-skill-vault-decouple-design.md)。
- **Skill 文档自闭环**（铁律）：Skill/vault 说明文档（AGENTS/SCHEMA/adapters/refs/templates/SKILL）**禁含项目 docs 的任何引用**——链接（`spec §x.x`、plan 路径）**和**出处标注（`BL-#` 编号、`LEARNINGS L#`、`附录 C` 等）均算，内容直接内联，迁移不断链。**任何修改 Skill 的内容都要保持整个 Skill 自闭环**（持续约束，非一次性 sweep——改一处也要复核不引入新 docs 引用；2026-08-01 sweep 补了 `BL-#` 出处标注遗漏）。engine 脚本注释例外（按授权保留）。详见 memory `skill-vault-self-contained-no-docs-refs`。
- 协议可移植：编译器协议真相源是产品 repo `.claude/skills/llm-wiki/protocol/AGENTS.md`（Phase V 起 vault 无 AGENTS.md、纯内容；agent 无关，跨 Codex / openclaw），见 [设计 spec §9](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)。

## 工作规范（原文引入 · 未翻译）

> 以下编码行为准则引自 [andrej-karpathy-skills](https://github.com/multica-ai/andrej-karpathy-skills/blob/main/CLAUDE.md) 仓库，保持英文原文以避免翻译歧义。

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

### 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

### 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

### 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.

## 关键指针

- 设计蓝本（确定性契约）：[`docs/superpowers/specs/2026-07-12-llm-wiki-design.md`](docs/superpowers/specs/2026-07-12-llm-wiki-design.md)
- Phase III 功能积压（M1–M5 模块编排，已完成·M5 剔除）：[`docs/superpowers/specs/2026-07-13-phase-iii-backlog.md`](docs/superpowers/specs/2026-07-13-phase-iii-backlog.md)
- Phase IV 待办 + 遗留技术债登记册（向前看的未完成事项真相源）：[`docs/backlog/future-work-and-tech-debt.md`](docs/backlog/future-work-and-tech-debt.md)
- 实施计划：[`docs/superpowers/plans/`](docs/superpowers/plans/)（Phase II `2026-07-12-implementation-plan.md` + Phase III 各模块 plan + Phase IV 技术债批次 `2026-07-18-tech-debt-batch.md`）
- 开发流程手册：[`docs/prompts/`](docs/prompts/)（Phase II kickoff + Phase III 流程 + minor 积压）
- 踩坑预警（实施前必读）：[`docs/LEARNINGS.md`](docs/LEARNINGS.md)
- 源数据准备手册：[`docs/guides/source-preparation.md`](docs/guides/source-preparation.md)
- 调研稿（历史）：[`docs/design-draft.md`](docs/design-draft.md)
- 知识库管理规范（vault 语境）：[`vault/CLAUDE.md`](vault/CLAUDE.md)
