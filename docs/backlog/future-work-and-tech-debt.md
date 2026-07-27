# 待开发功能点与遗留技术债登记册

> **用途**：跨阶段的「未完成事项」单一登记处——**待开发功能点（feature）+ 遗留技术债（tech debt）+ 工程缺口（process）**。Phase III 收口（2026-07-14）后建立，作为 Phase IV 及后续的待办真相源。
> **维护**：每完成一条 → 状态改 ✅ + 记日期 + 指向 commit / LEARNINGS 条目；新发现随时追加。**每条标 `来源`**（LEARNINGS L# / spec § / backlog # / handbook §），可追溯，不凭记忆。
> **与他文件关系**：与 [`docs/prompts/phase-iii-minor-backlog.md`](../prompts/phase-iii-minor-backlog.md)（Phase III 内 minor 的**历史**记录，已 15/15 结案）互补——**本文件向前看**；本文件登记的 #7/#11/#12/#13/#14 即从该清单 defer 转入。

---

## 1. 成熟度快照（2026-07-14 · Phase I–III 收口后）

**已闭环、可算「成体系」**：

- **编译闭环**：`raw/ → adapter → compile(plan/commit/sync) → wiki/ + manifest` + 库管理 `archive/restore/rename/recover`（manifest sha256 增量 + session journal 反演崩溃恢复），pytest **126 全绿**。
- **lint 结构层**：15 rule（孤儿 / 断链 / 缺字段 / summary / topic 三区 / manifest 双向 / raw_lost / 归档引用…）。
- **三层契约**：spec(v1.6) → SCHEMA → AGENTS（去 Claude 化、agent 无关、可移植）。
- **工程纪律**：SDD + TDD + 模块级 review + LEARNINGS（15 条踩坑沉淀）。

**「完整」的边界**：当前完整是框在 **9 卡规模 / Markdown 单一来源 / Path A（Claude Code 当编译器 + vault 内薄脚本）** 之内。下方登记的，就是框外的待办与债。

---

## 2. 登记表

> 类型：🟢功能（feature） / 🟠技术债（tech debt） / ⚪工程缺口（process） / 🔬验证（validation）。
> 优先级：高 / 中 / 低 / 微 / 长期。状态：⬜未开工 / 🔨进行中 / ✅已完成 / ❌评估剔除 / ⏸️暂缓（已评估，触发条件见条目）。

| ID | 类型 | 条目 | 来源 | 影响 / 理由 | 优先级 | 状态 |
|----|:--:|------|------|------------|:--:|:--:|
| BL-1 | 🟠 | `manifest_hash_stale` lint rule：卡存在 + manifest 有条目但 `content_hash` ≠ 磁盘 → 报 | LEARNINGS L11/L13 · backlog #7 | **堵 CRLF hash 漂移复发**（M1 起潜伏 8/9 卡的根因）；现 lint 只查 manifest 存在性、不查 hash 相等，是已知的潜伏债 | 高 | ✅ |
| BL-2 | 🟠 | AGENTS §3 / §1③ 指导 the agent 用 `read_bytes()`（落盘字节）算 journal 的 `new_content_hash` / `baseline_content_hash` | LEARNINGS L11/L13 · backlog #7 | 与 BL-1 配套：lint 兜底已落磁盘漂移，但正常编译路径（agent 手算 hash 写 journal）口径未钉到协议级，有复发风险 | 高 | ✅ |
| BL-3 | 🟢 | adapter 层充实（4 个）+ **URL/页面自动抓取清洗 → 标准 raw**（低人工） | handbook Part 3.3 · spec §4.3 · vault CLAUDE.md 地基① · 2026-07-14 用户诉求 | Phase IV 主体。现 `raw/ 只吃 Markdown`、清洗靠 agent（LLM，by design，编译时 RAG）；用户诉求=给 URL/贴文档直接出干净 raw，减少手工。`adapters/*.md` 是**契约桩**（非程序），确定性 HTML→md 清洗 + 自动抓取属 `web.md` TODO(T4-充实) **未做**。已实现的「agent 驱动 ingest」见 [E2E 手册 S1](../guides/phase-iii-e2e-test-manual.md)。**✅ 已实施（2026-07-18，产品 `a727437..9aa3771` + vault `a466a1d`）**：`engine/ingest_front.py` 归一化前端（md 拷 / Office·文本 markitdown / PDF·图片 MinerU 在线 / 未识别 unsupported）+ raw type 6 类封闭（SCHEMA §2.5 单一源 + compile/lint 镜像 + `raw_type_unknown` lint 护栏）+ `adapters/doc.md` 新建 + `web.md` 清洗规则充实 + refs/SKILL 文档对齐。spec §10 十条验收：8 ✅ + #2 scan OCR ⏳（本机无 IM，降级文字型 README 记，见 BL-15）+ #4 URL N/A（§10.4 手工验收）。详见 [plan](../superpowers/plans/2026-07-18-bl3-ingest-front.md)。 | 高 | ✅ |
| BL-4 | 🔬 | 规模实测：从 9 卡验证到 100–400 卡天花板 | vault CLAUDE.md 规模天花板 | 机械 regen / alias 冲突检测 / lint 性能 / INDEX 体量在百卡级是否仍顺——**未实测** | 中 | ⬜ |
| BL-5 | ⚪ | 语义 lint 的触发周期与阈值（术语归一 / tag 合并拆分 / 语义去重 / stale 复查） | AGENTS §6 | 现语义 lint 是 the agent 周期手动跑，周期与阈值「随用随定，不写死」——是流程不是系统；须 BL-4 实测后定 | 中 | ⬜ |
| BL-6 | 🟢 | 检索 / 派生层 `.search/`（只读） | vault CLAUDE.md 地基②/③ · design spec | 甜点区内「读 INDEX + 沿双链」够用；超规模或要语义检索时才需要。**可能像 M5 评估后剔除**（Path A 不适用） | 低 | ⬜ |
| BL-7 | ⚪ | LLM 成本护栏阈值（batch 上限 / 缓存 / 重算策略的硬阈值） | design spec · AGENTS §1④ | 现仅 `compile_batch_limit` 默认 10；其他成本护栏「实测后定」，未落 | 中 | ⬜ |
| BL-8 | ⚪ | CI（pytest / lint 自动跑） | 现状（手动跑） | 个人项目可能 YAGNI；多人 / 防回归时再上 | 低 | ⬜ |
| BL-9 | ⚪ | 周期性 lint 调度（cron / Obsidian 插件触发） | AGENTS §6 | 现靠人记着跑；规模上来后需自动化触发 | 低 | ⬜ |
| BL-10 | 🟢 | 产品化 Path B（`src/` 充实成独立工具，不依赖 Claude Code 当编译器） | CLAUDE.md（src/ Path A 空，预留 Path B） | 长期；取决于是否要分发给非 Claude Code 用户 | 长期 | ⬜ |
| BL-11 | 🟠 | recover 注册块（created/DEGRADE）`raw_hashes` 恒 `{}`，不复用 `commit_session` 的 `{origin:hash}` 推导 | backlog #12 | 影响小：origin 保留 + plan 反查 + 下次 commit 重建；三处注册块一致用 `{}` | 低 | ✅ |
| BL-12 | 🟠 | `_check_broken_link`：归档卡按 alias 引用 → 误报 broken_link（应 references_archived） | backlog #11 | ⏸️ **已评估暂不修（2026-07-18）**——YAGNI：`build_link_index` 不扫 `archive/`，归档 alias 解析本已失效；归档卡按惯例用 slug 引用，当前不触发。**触发修正条件**：实际库出现「归档卡被按 alias 引用且 lint 误报 broken_link」案例（届时 build_link_index 行为或归档引用惯例已变，需 alias 分流到 references_archived） | 低 | ⏸️ |
| BL-13 | 🟠 | `rename_card` ③ 全库替换扫描含未删旧卡 old.md（④ 才删），多一次写-删往返 | backlog #14 | 纯微性能，功能正确；③ 循环加 `if slug==old: continue` 即可 | 微 | ✅ |
| BL-14 | 🟠 | recover RECOVER 分支 `man_entry` 非 dict 时只 os.replace 不建 manifest 条目 | backlog #13 | ⏸️ **已评估暂不修（2026-07-18）**——经分析基本不可达（`wiki_card_dirs` 不含不在磁盘的卡 → 走 suspect 分支）；属 CLAUDE.md §2「不为不可能场景加处理」。**触发修正条件**：recover 出现「`man_entry` 非 dict 但卡在磁盘」的实际可达路径（如 `wiki_card_dirs` 逻辑变更后含此类卡），届时补建 manifest 条目 + defense-in-depth | 微 | ⏸️ |
| BL-15 | 🟠 | ~~`compute_raw_hash`~~ 命名误导 → rename `compute_file_hash`（lint 算**卡文件** hash 也复用，非 raw 专用） | Phase IV final review | ✅ 已 rename `compute_file_hash`（compile/lint/setup_seed/tests + SCHEMA/AGENTS 文档同步，2026-07-18）；函数通用化，docstring 注明旧名 | 低 | ✅ |
| BL-16 | 🟠 | recover 注册块 `origin` 不规范化（Windows 反斜杠）vs `raw_hashes` key 规范化不一致 | Phase IV final review（BL-11 相邻） | ✅ 已修（2026-07-18）：recover 两处注册块 `origin` 加 `.replace("\\","/")`，与 `commit_session` L1050 + `raw_hashes` key 口径对齐 | 低 | ✅ |
| BL-17 | 🟠 | compile `_load_config` 复用 lint block 解析（DRY）；根治 `domain_overrides` 被解析成 `""` 的 latent bug | Phase V final review M1+M4 | ✅ 已修（2026-07-18）：抽 `_parse_config_text` + `_config_path` 共享 helper，compile `_load_config` 与 lint `_load_lint_config` 共用（M4 DRY）；compile `domain_overrides` 解析归正（dict，非 `""`，M1 根治）。注：删 `_CONFIG_DEFAULTS["domain_overrides"]` 不可行（破坏 spec §7 镜像契约） | 低 | ✅ |
| BL-18 | 🟠 | CLI 测去 `monkeypatch.chdir(v)`，改显式传 vault_path | Phase V final review M5 · Phase II 既有 | ✅ 已修（2026-07-18）：14 处 `monkeypatch.chdir` 全删，路由测改 `main(["--xxx", str(v)])` 显式传 vault_path；无参/无 sid 用法测（`main([])`/`main(["--commit"])`）删 chdir 保留无参（rc=1 不依赖 cwd）。消除 cwd 契约反向误导 | 低 | ✅ |
| BL-19 | 🔬 | `protocol_stale` 端到端集成测：真改 `protocol/AGENTS.md` 一行 → lint 全卡 stale → `--force` migrate → 清零 | Phase V final review 建议 | 当前 `protocol_stale` 只有单测（合成 fixture），无端到端验证协议变更闭环。spec §10 step 5 验收手工跑过，自动化兜底缺 | 低 | ⬜ |
| BL-20 | 🟠 | BL-3 `scan_type.pdf` L2 真扫描 OCR 验证待补（本机无 ImageMagick，降级文字型） | BL-3 final review I1 · review C I1 | spec §10 #2 scan 路径未真验（table ✅）。本机无 IM 无法 `magick convert` 合成扫描 PDF；待 IM 环境补真扫描 PDF fixture + 重跑 `test_mineru_real_pdf_scan` 验 OCR（非文字 PDF 平凡通过）。`tests/fixtures/README.md` 已记降级 | 低 | ⬜ |
| BL-21 | ⚪ | BL-3 `rc=2` 触发条件收窄候选（仅全 failed，unsupported 走 warning） | BL-3 review B M-1 · final review M2 | 现 `ok==0 and entries` 含 unsupported → 单 unsupported 触发 rc=2（plan 合规但语义张力：unsupported 是「不可识别」非「失败」）。待真实使用反馈再决是否收窄为 `any(failed)` 触发、unsupported 走 rc=0+warning | 低 | ⬜ |
| BL-22 | ⚪ | BL-3 `convert_mineru` curl_cffi 失败/超时 except 细化 | BL-3 review C M3 · final review M1 | 现 curl_cffi.get 失败/超时/CDN 5xx 全落 `except Exception` 返 `failed + MinerU 异常: {e}`，运维不细分。可选加 `curl_cffi.requests.Timeout` 分支。属运维体验优化，功能正确 | 微 | ⬜ |
| BL-23 | 🟢 | MinerU 精准解析 API 重构（轻量 → 精准解析，Bearer token）+ curl_cffi 栈统一 | [spec](../superpowers/specs/2026-07-19-mineru-precision-api-design.md) · BL-3 后续 | **✅ 已实施（2026-07-19）**：`convert_mineru` 切精准解析 API（`/api/v4/file-urls/batch` 申请 + `/api/v4/extract-results/batch/{batch_id}` 轮询 + `full_zip_url` zip 解压 `full.md`），Bearer token；能力升 200MB/200页 + `vlm` 模型 + 不受 IP 限频；轻量 API 退役。**栈分工（R1 实测定稿）**：curl_cffi 3 步（POST / GET 轮询 / CDN zip）+ **Step 2 PUT urllib 空 CT 例外**（curl_cffi PUT+data 强制 octet-stream 破坏 OSS 空 CT 签名，`headers={"Content-Type":""}` 无法覆盖；diag_put.py 4 组合全 403，详见 [LEARNINGS L23](../LEARNINGS.md)）。官方 `mineru-open-sdk` 出局（下载 zip 用 httpx 同 OpenSSL 栈撞墙 + `download()` 硬编码不可 hook）。`MINERU_API_KEY`（必需，缺失分支跳过）/`MINERU_MODEL`（默认 vlm）env。pytest 168→173 passed + 5 skipped（L2 mineru table/scan 真跑 PASS）。详见 [spec](../superpowers/specs/2026-07-19-mineru-precision-api-design.md) + [LEARNINGS L20/L23](../LEARNINGS.md) | 高 | ✅ |
| BL-24 | 🟠 | MinerU 解析图片资源未落盘 + 图表内容未进摘要 | 2026-07-19 vault-test 真实 PDF 入库实测（辽宁奥瑞金两化融合评估报告） | MinerU 精准解析 zip 含 `full.md` + `images/<sha>.jpg`，现 `convert_mineru` 只取 `full.md`、丢弃 images/，致：① md 内 `![](images/xxx.jpg)` 全断链（图文件不在 vault）；② 图片承载的图表数据未摘要——图表密集型 PDF（评估/财报/数据报告）入库后图表知识丢失。本次实测：评估报告 9 张图全是关键数据图（评分对比/分布/6 类二级指标雷达），source 卡只摘要到 1 张 HTML 表（六指标），其余图内数据全缺。两段修法：（a）ingest_front 落 images/ 到 vault 相对路径（如 `raw/doc/<id>.assets/`）+ md 链接改写；（b）编卡阶段加「图表→结构化数据/摘要」环节（agent 读图 或 复用 MinerU vlm 图注）。与 BL-20（scan OCR）同源视觉能力栈。**✅ 修法 a 已实施（2026-07-27，产品 `312cc52`/`e8141a2`/`f3e2d7f`/`5acce2f`）**：`convert_mineru` 扩 4-tuple `(md,status,err,images)`（zip images/* 全提取含 orphan）+ main mineru ok 分支落 `.ingest-in/<stem>.images/` + 改写 md 图链（`_rewrite_image_links`，spike 定稿正则）+ `_entry` 加 `images_count`。真验：L2 真跑辽宁奥瑞金 PDF → 11 图落盘（含 orphan）+ 图链全改写 + images_count=11。**修法 b（图表→结构化摘要）延期**——视觉能力栈，BL-20 同源。 | 中 | ✅ |
| BL-25 | 🟠 | engine 脚本（compile/lint/ingest_front）stdout 中文在 Windows 控制台 GBK 乱码 | 2026-07-26 飞书教程批量入库实测 | 输出含中文路径/标题时显示乱码（如 raw 路径 `raw/web/code秘密花园/...`、卡标题），不影响逻辑（engine 内部 UTF-8、文件操作正常），但影响可读性 + 误判风险。建议 engine 脚本头部 `sys.stdout.reconfigure(encoding='utf-8')` 或 refs 文档提示用户设 `PYTHONUTF8=1` / `PYTHONIOENCODING=utf-8`。**✅ 已实施（2026-07-27，产品 `b5782e9`）**：三脚本各内联 `_ensure_utf8_stdio()` + main 开头调用；不判断平台（Linux no-op / Windows 修 GBK）+ 三类异常兜底（AttributeError/ValueError/OSError）。真验：lint 中文输出干净（"== lint 结果（共 0 条）=="，改前 "宿行/总计" 乱码）。 | 低 | ✅ |
| BL-26 | ⚪ | `manifest_hash_stale` 对**纯行尾漂移**（CRLF↔LF，内容零变化）误报——BL-1/BL-2「content_hash 基于落盘字节」在 Windows + autocrlf 下的**系统性缺陷**（不只 Obsidian，compile/commit 流程自身也触发） | 2026-07-26 实测 + 两轮实证（anthropic / domain-ai-rag） | **实证 1**（anthropic-contextual-retrieval）：lint 报 stale 但 `git diff` 无内容行变化；磁盘纯 LF×24 / CRLF=0，manifest 记 CRLF hash `3f7c18e3`，归一 CRLF 后匹配——内容一字未改，纯行尾差；对照 lewis-rag-2020 仍 CRLF 不报 stale。**实证 2**（domain-ai-rag，commit `f14186a` 后复发，**全程未碰 Obsidian**）：compile 重生 topic 卡 + git commit 流程**自己产生**——compile 写盘算 CRLF hash 进 manifest，落地/commit 后磁盘 LF（git 仓库也 LF），失配 stale。**根因**：BL-1/BL-2 manifest `content_hash` 基于 `read_bytes()` 落盘字节（含行尾），Windows + autocrlf 下 CRLF↔LF 互转不可控（Obsidian/编辑器/**compile 写盘/commit 本身**都触发）→ 内容不变但字节变 → BL-1 误报。**关键升级**：非 Obsidian 孤立事件，是 my-llm-wiki 流程在 Windows 的系统性缺陷，**每次 commit 都可能复发**（domain-ai-rag 这轮就犯），lint 持续噪声干扰辨真假问题、影响后续开发。对策：A `.gitattributes` 锁 LF（治本）/ B lint 归一比对（弱化 BL-1）/ C Obsidian 设置 / D 接受定期刷 hash。BL-1 姊妹级设计问题。**✅ 已实施（2026-07-27，产品 `e6c225a`/`a3abdd6`/`22512eb`/`4e3e7a5`/`20557f3`/`4c69c2b` / vault `b4f47b3`+`935ce84`）**：选对策 A+B 组合——`compute_file_hash` 升级「归一化行尾后字节」（`read_bytes().replace(CRLF→LF)`，推广 `protocol_version` 先例）+ 7 处写入点统一走 helper + 协议文档口径升级（AGENTS §1③/§3 + SCHEMA §8.1/§8.5 + 飞书 SOP §5 + LEARNINGS L24 新 Phase VII 段，L11/L13 标 superseded）+ `.gitattributes * text=auto eol=lf`（产品+vault，不 renormalize）+ vault-test 历史 manifest 一次性 rehash（content_hash + protocol_version）。真验：vault-test lint **0 finding**（manifest_hash_stale 10→0 / protocol_stale 15→0）。**主 vault（生产）manifest rehash 延期**——本批 scope 锁 vault-test，见 BL-27。 | 高 | ✅ |
| BL-27 | 🟠 | 主 vault（生产）manifest rehash——BL-26 归一化口径迁移到生产库 | BL-26 收尾 · BL-24/25/26 review 产生 | 本批 kickoff 硬约束锁 scope = vault-test（禁碰 `vault/` 生产）。BL-26 在 vault-test 实测验证 manifest_hash_stale 10→0 / protocol_stale 15→0；主 vault 历史卡若沿用旧「落盘字节」口径 hash，迁移到本机后行尾归一即可能触发 stale（同 domain-ai-rag 复发模式）。**迁移时决策**：跑 `lint --force --migrate` 刷 content_hash + protocol_version；**附注**：含 CRLF raws 的 vault 在下次 commit 自愈前，`compile --plan` 可能瞬时过报 raw_hashes（plan_compile 比对落盘字节，非 lint 覆盖）——迁移时一并评估是否刷 raw_hashes。 | 低 | ⬜ |
| BL-28 | ⚪ | BL-24 agent 编排文档化：MinerU 入库时 `.ingest-in/<stem>.md` + `.ingest-in/<stem>.images/` 一起搬 raw（对齐飞书 SOP B2） | BL-24 收尾 · BL-24/25/26 review 产生 · refs/SKILL.md | BL-24 修法 a 已让 ingest_front 自动落 `.images/`，但**绕过 ingest_front 的 agent 编排入库**（如飞书 SOP B2 主题批量）需 agent 自觉把 `.images/` 一起搬 raw——目前仅 [飞书 SOP](../guides/feishu-md-ingest-sop.md) 记了 B2 方案，[refs/SKILL.md](../../.claude/skills/llm-wiki/refs/SKILL.md) ingest 工作流未文档化此约定。下次刷 Skill 文档时补「.images/ 跟 .md 一起搬 raw」step。**✅ 2026-07-27 BL-24 扩展（Task 11/12）完成**：加 `place_raw_images` helper + `--place-raw-images` CLI + `refs/ingest.md` 文档化 B2 混合 agent 搬运步骤（images_count 分支：有图 `raw/<type>/<id>/{index.md,images/}` 调 helper 落图改链；无图 `raw/<type>/<id>.md`），辽宁奥瑞金 raw 实迁验证。 | 低 | ✅ |
| BL-29 | 🟠 | Phase III 测试脚手架「落盘字节」措辞 sweep（`phase-iii-test/setup_seed.py` L14/322 + `e2e-manual` L450 + `REPORT.md` L34/117/275） | BL-26 收尾 · BL-24/25/26 review 产生 | BL-26 口径升级为「归一化行尾后字节」，活跃源（compile/lint/ingest_front + 协议文档 + LEARNINGS）全 sweep 完。Phase III 测试脚手架是**冻结脚手架非 active 源**，BL-26 sweep 未扫。登记「下次解冻 Phase III 测试时同步口径措辞」——minor，不阻塞。 | 微 | ⬜ |

> **不入表（已决议）**：lint `--fix` 自动修——M5 step 0 评估**剔除**（可修 rule 已有 sync/refresh-topics/archive 独立命令，`--fix` 增量价值小）。除非未来重评，不再列为待开发。

---

## 3. Phase IV 优先级建议

> 沿用 Phase III 的「滚动 + step 0 评估」范式：不一次拍板全部，每模块启动前据当时代码现状细化，**可能剔除**（类 M5）。

**第一梯队（堵潜伏债 + 真功能，最先做）**
- **BL-1 + BL-2 一起做**：`manifest_hash_stale` lint + AGENTS hash 口径指导。这是 CRLF 漂移复发的根因兜底——LEARNINGS L11/L13 已把「算磁盘态 hash 用 `read_bytes`」立成编码规范，就差一条 lint rule + AGENTS 文本钉到协议级。低风险、高止血价值，适合做 Phase IV 的开胃菜。
- **BL-3 adapter 层**：Phase IV 主体，让 `raw/` 真吃异构来源。依赖 step 0 定 4 个 adapter 的输入契约。

**第二梯队（实测驱动）**
- **BL-4 规模实测**：BL-3 落地后顺手把卡量推上去验性能 / alias 冲突 / INDEX 体量。
- **BL-5 / BL-7 阈值**：术语 lint 触发周期、成本护栏——**须 BL-4 实测后才能定**，现在拍必拍错（呼应 handbook §1.3「不一次写完所有 plan」）。

**评估可能剔除（类 M5 step 0，启动时先判）**
- **BL-6 检索层**：甜点区内双链 + INDEX 够用，可能 Path A 不适用。
- **BL-8 CI**：个人项目可能 YAGNI。
- **BL-10 Path B 产品化**：取决于是否要分发，不分发则无限期搁置。

**低优 / 长期（随时可顺手清，不阻塞）**
- BL-9（调度）、BL-11/BL-12/BL-13/BL-14（minor 技术债，多数 YAGNI / 不可达）。

---

## 4. 维护日志

- **2026-07-14 建册**：Phase III 收口后，把向前看的待办 + 遗留债从各处（minor-backlog defer 项、LEARNINGS、handbook Part 3.3）汇总成单一登记处。初始 14 条（BL-1…BL-14），全部 ⬜ 未开工。
- **2026-07-14 锐化 BL-3**：规划 Phase III E2E 测试时（见 [`docs/guides/phase-iii-e2e-test-manual.md`](../guides/phase-iii-e2e-test-manual.md)），用户提出「给 URL/页面、自动清洗成标准 raw」诉求。核查后确认：adapter 契约桩在、自动清洗程序未做（`web.md` TODO T4-充实）；清洗目前由 agent（LLM）做（by design）。据此锐化 BL-3 描述（条目 + 影响），不改状态。
- **2026-07-18 技术债批次收口（BL-1/2/11/13 全 ✅）**：精选 4 条技术债批次实施完成。BL-1（`manifest_hash_stale` lint rule，warning，复用 `compute_raw_hash` 即 `read_bytes` 口径）+ BL-2（AGENTS §3 钉 `content_hash` 落盘字节口径 + §1③ 交叉引用）配套堵 CRLF hash 漂移复发（lint 兜底 + 协议口径双保险，LEARNINGS L11/L13 根因）；BL-11（抽 `_derive_raw_hashes` helper，`commit_session`/recover 共用，raw_hashes 口径一致）；BL-13（`rename_card` ③ 加 `if slug==old: continue` 消除写-删往返）。pytest 130 passed（compile 102 + lint 28），真 vault lint 0 stale（9 卡 drift=0，仅既有 confidence_collapse）。实施见计划 [`docs/superpowers/plans/2026-07-18-tech-debt-batch.md`](../superpowers/plans/2026-07-18-tech-debt-batch.md)；vault commits：BL-13 `b1b7bc4` / BL-11 `41bfe28` / BL-1 `8598296`+`1142ee4`（review 后去未用 `vault_root` 参数）/ BL-2 `40e0781`+`e8049cd`（review 后 SCHEMA 引用 §7→§8.5 修正，rule 实际落点）。**final whole-branch review：0C/0I/3M**（2 条 pre-existing 债 `compute_raw_hash` 命名 / recover `origin` 规范化 → 入册 BL-15/BL-16；BL-13 skip 无可观测行为为固有局限）；批次可合并 master。
- **2026-07-18 Phase V（Skill/vault 解耦）final whole-branch review 收口**：fresh-eyes opus reviewer 审 17 commits（`409c787..5ab6237`），**0 Critical / 3 Important（全文档）/ 7 Minor**。Important 全修：I1（SCHEMA §8.1 manifest 加 `protocol_version` 字段 + §8.5 加 `protocol_stale` rule 段）、I2（CLAUDE.md / LEARNINGS pytest 计数 140→142）、I3（AGENTS.md 3 处失效相对链接，SCHEMA 搬 `protocol/` 后未跟手改 → LEARNINGS L18 沉淀）。Minor：M2（spec `protocol_stale` severity 统一 warning）已修；M3（setup_seed.py 加 vault-test `.gitignore`）已修；M1（compile `_load_config` `domain_overrides` latent）+ M4（config 解析 DRY）合并入册 **BL-17**；M5（CLI 测 chdir）入册 **BL-18**；端到端集成测建议入册 **BL-19**；M6（spec 「130 pytest」基线 wording）不改（设计时刻基线准确，reviewer 认可可留）。Important 0 行代码改；pytest 142 保持全绿、真 vault lint 0 `protocol_stale`。
- **2026-07-18 技术债四条收口（BL-15/16/17/18 全 ✅）+ BL-12/14 标记暂不修（⏸️）**：Phase V final review 后修 4 条「值得修」技术债——BL-15（rename `compute_raw_hash`→`compute_file_hash`，去命名误导，含 SCHEMA/AGENTS 文档同步 + protocol 文件改动触发 re-migrate）、BL-16（recover 注册块 `origin` 规范化，对齐 `commit_session` + `raw_hashes` key 口径）、BL-17（抽 `_parse_config_text`/`_config_path` helper，compile+lint 共用，根治 `domain_overrides` 被 `_load_config` 解析成 `""` 的 latent bug）、BL-18（CLI 测 14 处 `monkeypatch.chdir` 全删，改显式 vault_path，消除 cwd 契约反向误导）。BL-12/BL-14 经评估**暂不修**（前者 YAGNI/当前不触发、后者基本不可达），标 ⏸️ + 追加触发修正条件，避免日后重复评估。TDD：BL-16/17 先写 RED 测试（origin 规范化 / domain_overrides block）→ 修 → GREEN。pytest 143 全绿（+ BL-17 新测试）。
- **2026-07-19 实测登记 BL-24（MinerU 图片处理缺失）**：vault-test 真实 PDF（辽宁奥瑞金两化融合评估报告）入库后发现——MinerU 精准解析 zip 的 `images/` 资源被 `convert_mineru` 丢弃，md 内图链全断 + 图表数据（评估得分对比、二级指标雷达图等 9 张关键数据图）未进摘要。登记为 BL-24（中优），两段修法：图片落盘 + 编卡阶段图表摘要。暂不动手，用户继续其他测试。
- **2026-07-26 飞书 AI 教程批量入库实测登记 BL-25/26 + 沉淀入库 SOP**：vault-test 实测 code秘密花园《AI 教程》· AI_知识库主题 4 篇（3 入库 + 1 空占位跳过），验证 **raw 信源隔离深层级结构**（`raw/web/<信源>/<主题>/<文档>/{index.md,images/}`）+ **B2 方案**（raw 留图保真、wiki 卡纯文本）全链路跑通——compile `rglob` 识别深层级、lint `raw_type_unknown` 不报子目录、topic 枢纽自动重生成员、批量 commit 可行。绕过 ingest_front（对已 md 带图批量文档不适用，agent 直接编排落 raw）。登记 2 条新债：BL-25（engine stdout 中文乱码）+ BL-26（`manifest_hash_stale` 对纯行尾漂移误报——经实证查证为 BL-1/BL-2「落盘字节含行尾 + Windows 行尾不稳定」的设计张力，非 Obsidian 单独触发；优先级低→中）。完整工作流沉淀见 [飞书 md 入库 SOP](../guides/feishu-md-ingest-sop.md)。
- **2026-07-26 BL-26 二次实证升级（优先级 中→高）**：commit `f14186a` 后 lint 复发 `manifest_hash_stale | domain-ai-rag`，**全程未碰 Obsidian**——证明是 compile 重生 topic 卡 + git commit 流程自身在 Windows + autocrlf 下产生行尾漂移（磁盘 LF vs manifest CRLF hash，git 仓库也 LF）。据此重写 BL-26：触发者从「疑 Obsidian」明确为「系统性缺陷（compile/commit 也触发）」，优先级 中→高，强调每次 commit 复发 + 对策 A（`.gitattributes` 锁 LF）强烈推荐优先。
- **2026-07-27 BL-24/25/26 收口（三债全 ✅，三模块 review approved）**：批次完成 CRLF 误报根治 + 跨平台 UTF-8 + MinerU 图落盘（修法 a）。**BL-26（高）**：`compute_file_hash` 升级「归一化行尾后字节」（`read_bytes().replace(CRLF→LF)`，**关键决策**：推广 `protocol_version` 先例——非新增口径，是既有 protocol_version 计算法的横向推广，口径一致性优先于「落盘字节」字面忠诚）+ 7 处 content_hash/adapter_version 写入点统一走 helper + 协议文档口径升级（AGENTS §1③/§3 + SCHEMA §8.1/§8.5 + 飞书 SOP §5 + LEARNINGS L24 新 Phase VII 段，L11/L13 标 superseded）+ `.gitattributes * text=auto eol=lf`（产品+vault，不 renormalize）+ vault-test 历史 manifest 一次性 rehash（content_hash + protocol_version）。真验：vault-test lint **0 finding**（manifest_hash_stale 10→0 / protocol_stale 15→0）。**BL-25（低）**：三脚本（compile/lint/ingest_front）各内联 `_ensure_utf8_stdio()` + main 开头调用；**关键决策**：不判断平台（Linux no-op / Windows 修 GBK）——`sys.stdout.reconfigure` 跨平台幂等，无需 `if WINDOWS` 分支；三类异常兜底（AttributeError/ValueError/OSError）。真验：lint 中文输出干净（"== lint 结果（共 0 条）=="，改前 "宿行/总计" 乱码）。**BL-24（中，修法 a）**：`convert_mineru` 扩 4-tuple `(md,status,err,images)`（zip images/* 全提取含 orphan）+ main mineru ok 分支落 `.ingest-in/<stem>.images/` + 改写 md 图链（`_rewrite_image_links`，**关键决策**：据 Task 7 spike 真跑 MinerU full.md 定稿正则，10/10 命中——非臆测格式）+ `_entry` 加 `images_count`。真验：L2 真跑辽宁奥瑞金 PDF → 11 图落盘（含 orphan）+ 图链全改写 + images_count=11。**修法 b（图表→结构化摘要）仍延期**（视觉能力栈，BL-20 同源）。**全局**：pytest 176→**185 passed** + 5 skipped（**基线实测 176——CLAUDE.md 旧标 173 陈旧，本批同步修正**；本批 +9：BL-26+3 / BL-25+3 / BL-24+3）；lint rule **18 不变**（本批改口径/加 helper，未加 rule）。**review 产生延期项**（新登记 BL-27/28/29）：主 vault manifest rehash（本批 scope 锁 vault-test，BL-27）/ agent 编排文档化（BL-24 落 raw 时 `.images/` 一起搬，对齐飞书 SOP B2，BL-28）/ Phase III 测试脚手架「落盘字节」措辞 sweep（冻结脚手架非 active 源，下次解冻时同步，BL-29）。详见 [plan](../superpowers/plans/2026-07-27-bl24-25-26-tech-debt.md) + [spec](../superpowers/specs/2026-07-27-bl24-25-26-tech-debt-design.md)。
- **2026-07-27 BL-24 扩展：raw 图搬运层（原 F18/BL-28，用户反馈触发）**：BL-24 engine 层只落 `.ingest-in/` 图，缺 agent 搬运层→raw 图断（用户反馈「raw 下图不显示」）。补 `place_raw_images(vault,stem,raw_type,raw_id)` helper（落 `raw/<type>/<id>/images/` + 独立 `_RAW_IMG_RE` 规整图链裸 `images/`，与 BL-24 `_rewrite_image_links` 反向）+ `--place-raw-images` CLI + `refs/ingest.md` B2 混合 agent 工作流文档。**关键决策**：raw 布局 B2 混合（有图→`raw/<type>/<id>/{index.md,images/}` 图链裸 images/ 零改写；无图→`raw/<type>/<id>.md` 扁平）——compile/lint 结构无关（已证实 rglob + type 首段派生），wiki→raw 引用跟实际路径走（新条目 compile 自动同步）。辽宁奥瑞金 raw flat→B2 实迁（11 图含 orphan + 4 文件 7 处引用同步 + 卡 content_hash 重算，lint 0/0/0）。review concern 修：helper byte-preserving（read_bytes/write_bytes 不污染行尾，commit `0321e2b`）+ vault-test .gitignore 补 `.ingest-in/`（`fff41ca`）。**BL-28 消解**（agent 编排文档化本扩展完成）。pytest 185→**190 passed** + 5 skipped。

---

*本文件是 Phase IV 及后续的待办真相源；与 [设计 spec](../superpowers/specs/2026-07-12-llm-wiki-design.md) / [开发流程手册](../prompts/2026-07-13-phase-iii-development-flow.md) / [LEARNINGS](../LEARNINGS.md) 配套。每条改动可追溯到 `来源`。*
