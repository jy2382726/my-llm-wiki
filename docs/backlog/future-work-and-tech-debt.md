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
> 优先级：高 / 中 / 低 / 微 / 长期。状态：⬜未开工 / 🔨进行中 / ✅已完成 / ❌评估剔除。

| ID | 类型 | 条目 | 来源 | 影响 / 理由 | 优先级 | 状态 |
|----|:--:|------|------|------------|:--:|:--:|
| BL-1 | 🟠 | `manifest_hash_stale` lint rule：卡存在 + manifest 有条目但 `content_hash` ≠ 磁盘 → 报 | LEARNINGS L11/L13 · backlog #7 | **堵 CRLF hash 漂移复发**（M1 起潜伏 8/9 卡的根因）；现 lint 只查 manifest 存在性、不查 hash 相等，是已知的潜伏债 | 高 | ✅ |
| BL-2 | 🟠 | AGENTS §3 / §1③ 指导 the agent 用 `read_bytes()`（落盘字节）算 journal 的 `new_content_hash` / `baseline_content_hash` | LEARNINGS L11/L13 · backlog #7 | 与 BL-1 配套：lint 兜底已落磁盘漂移，但正常编译路径（agent 手算 hash 写 journal）口径未钉到协议级，有复发风险 | 高 | ✅ |
| BL-3 | 🟢 | adapter 层充实（4 个）+ **URL/页面自动抓取清洗 → 标准 raw**（低人工） | handbook Part 3.3 · spec §4.3 · vault CLAUDE.md 地基① · 2026-07-14 用户诉求 | Phase IV 主体。现 `raw/ 只吃 Markdown`、清洗靠 agent（LLM，by design，编译时 RAG）；用户诉求=给 URL/贴文档直接出干净 raw，减少手工。`adapters/*.md` 是**契约桩**（非程序），确定性 HTML→md 清洗 + 自动抓取属 `web.md` TODO(T4-充实) **未做**。已实现的「agent 驱动 ingest」见 [E2E 手册 S1](../guides/phase-iii-e2e-test-manual.md)。 | 高 | ⬜ |
| BL-4 | 🔬 | 规模实测：从 9 卡验证到 100–400 卡天花板 | vault CLAUDE.md 规模天花板 | 机械 regen / alias 冲突检测 / lint 性能 / INDEX 体量在百卡级是否仍顺——**未实测** | 中 | ⬜ |
| BL-5 | ⚪ | 语义 lint 的触发周期与阈值（术语归一 / tag 合并拆分 / 语义去重 / stale 复查） | AGENTS §6 | 现语义 lint 是 the agent 周期手动跑，周期与阈值「随用随定，不写死」——是流程不是系统；须 BL-4 实测后定 | 中 | ⬜ |
| BL-6 | 🟢 | 检索 / 派生层 `.search/`（只读） | vault CLAUDE.md 地基②/③ · design spec | 甜点区内「读 INDEX + 沿双链」够用；超规模或要语义检索时才需要。**可能像 M5 评估后剔除**（Path A 不适用） | 低 | ⬜ |
| BL-7 | ⚪ | LLM 成本护栏阈值（batch 上限 / 缓存 / 重算策略的硬阈值） | design spec · AGENTS §1④ | 现仅 `compile_batch_limit` 默认 10；其他成本护栏「实测后定」，未落 | 中 | ⬜ |
| BL-8 | ⚪ | CI（pytest / lint 自动跑） | 现状（手动跑） | 个人项目可能 YAGNI；多人 / 防回归时再上 | 低 | ⬜ |
| BL-9 | ⚪ | 周期性 lint 调度（cron / Obsidian 插件触发） | AGENTS §6 | 现靠人记着跑；规模上来后需自动化触发 | 低 | ⬜ |
| BL-10 | 🟢 | 产品化 Path B（`src/` 充实成独立工具，不依赖 Claude Code 当编译器） | CLAUDE.md（src/ Path A 空，预留 Path B） | 长期；取决于是否要分发给非 Claude Code 用户 | 长期 | ⬜ |
| BL-11 | 🟠 | recover 注册块（created/DEGRADE）`raw_hashes` 恒 `{}`，不复用 `commit_session` 的 `{origin:hash}` 推导 | backlog #12 | 影响小：origin 保留 + plan 反查 + 下次 commit 重建；三处注册块一致用 `{}` | 低 | ✅ |
| BL-12 | 🟠 | `_check_broken_link`：归档卡按 alias 引用 → 误报 broken_link（应 references_archived） | backlog #11 | YAGNI：`build_link_index` 不扫 `archive/`，归档 alias 解析本已失效；归档卡按惯例用 slug 引用 | 低 | ⬜ |
| BL-13 | 🟠 | `rename_card` ③ 全库替换扫描含未删旧卡 old.md（④ 才删），多一次写-删往返 | backlog #14 | 纯微性能，功能正确；③ 循环加 `if slug==old: continue` 即可 | 微 | ✅ |
| BL-14 | 🟠 | recover RECOVER 分支 `man_entry` 非 dict 时只 os.replace 不建 manifest 条目 | backlog #13 | **经分析基本不可达**（`wiki_card_dirs` 不含不在磁盘的卡 → 走 suspect 分支）；属 CLAUDE.md §2「不为不可能场景加处理」，defense-in-depth 可选 | 微 | ⬜ |
| BL-15 | 🟠 | `compute_raw_hash` 命名误导（lint 算**卡文件** hash 也复用，非 raw 专用） | Phase IV final review | 功能正确（即 `sha256(read_bytes)`），仅命名层误导；未来 rename `compute_file_hash` 类通用名 | 低 | ⬜ |
| BL-16 | 🟠 | recover 注册块 `origin` 不规范化（Windows 反斜杠）vs `raw_hashes` key 规范化不一致 | Phase IV final review（BL-11 相邻） | BL-11 surgical 未动 origin；未来统一 origin 规范化口径（与 raw_hashes key 对齐） | 低 | ⬜ |
| BL-17 | 🟠 | compile `_load_config` 复用 lint `_load_lint_config` 的 block 解析（DRY）；根治 `domain_overrides` 被解析成 `""` 覆盖 DEFAULTS `{}` 的 latent bug | Phase V final review M1+M4 | compile `_load_config` regex 不解析 block（`domain_overrides:` 行被解析成 `""`，覆盖 DEFAULTS `{}`）；lint 侧正确解析。根治=抽共享 `_parse_config` helper（M4 DRY），M1 是其症状。当前 compile 无 caller 读 `domain_overrides`（latent 不坏）。注：删 `_CONFIG_DEFAULTS["domain_overrides"]` **不可行**——破坏 spec §7「DEFAULTS 镜像 config.example」契约 + SCHEMA §13 键清单 | 低 | ⬜ |
| BL-18 | 🟠 | CLI 测去 `monkeypatch.chdir(v)`，改显式传 vault_path（顺带钉 cwd 契约） | Phase V final review M5 · Phase II 既有 | 多个 CLI 路由测 `monkeypatch.chdir` 进 vault 再跑 `main(["--plan"])`，依赖「缺省 cwd」fallback；与 SKILL.md「cwd=repo 根绝不 cd」契约反向误导读者。Phase II 既有测试模式，功能正确 | 低 | ⬜ |
| BL-19 | 🔬 | `protocol_stale` 端到端集成测：真改 `protocol/AGENTS.md` 一行 → lint 全卡 stale → `--force` migrate → 清零 | Phase V final review 建议 | 当前 `protocol_stale` 只有单测（合成 fixture），无端到端验证协议变更闭环。spec §10 step 5 验收手工跑过，自动化兜底缺 | 低 | ⬜ |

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

---

*本文件是 Phase IV 及后续的待办真相源；与 [设计 spec](../superpowers/specs/2026-07-12-llm-wiki-design.md) / [开发流程手册](../prompts/2026-07-13-phase-iii-development-flow.md) / [LEARNINGS](../LEARNINGS.md) 配套。每条改动可追溯到 `来源`。*
