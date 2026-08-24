# LEARNINGS — my-llm-wiki 开发经验教训

> **来源**：Phase I（T0–T4 · 手工可用）+ Phase II（T5–T7 · 自动化）开发测试过程复盘。
> **用途**：日后开发的踩坑预警。每条 = 一个可复用教训。
> **证据基准**：两仓 git log（产品 repo / vault 独立 repo）+ 实施计划修订记录 + Phase II 验收记录。commit hash 标仓库名以避两仓混淆（`产品:` / `vault:`）。
> **结构**：按开发阶段划分、**倒序**——最新阶段在上（当前：Phase IX · BL-39…46 优化修复批次）；较早阶段（Phase VIII / VII / VI / V / IV / 〇 Phase III / 二 Phase II / 一 Phase I）在下。每条六字段：阶段/功能 · 现象 · 根因 · 对策 · 证据 · 普适教训。
> **维护**：新增踩坑按 L<n> 追加到对应阶段段。spec/plan 文档对齐缺口已于 v1.4 收口（见各条「对策」里「spec 已显式化」标注），本文不再单列对齐清单。

---

## Phase IX · BL-39…46 优化修复批次（编排层 engine 化 + entity 判据 · 2026-08-15）【最新】

### L27. plan 内经验性预期数字（提及计数）与实测不符——经验数字进 plan 须标「待实测」，执行以实测为准、超阈不扩 scope 登记后续

- **阶段 / 功能**：Phase IX · BL-39…46 批次 · T12 主 vault entity 存量回填（BL-41 SCHEMA §15 判据首应用）。
- **现象**：plan 按 §15「≥3 提及建 entity」判据扫主 vault 存量，预期清单 3 实体（easy-dataset / mmlu / ollama）+ 备注「DeepSeek 提及不足 3 不建」；T12 实测 DeepSeek **17 卡语义真提及**（5 concept + 9 source + 3 topic）——远超阈却不在 plan 预期内，按判据本应建卡。当时 scope 锁 3 卡未扩（批次纪律，正确决策），登记 BL-47 后续补建。
- **根因**：plan 写作时「DeepSeek 提及不足 3」是**经验性预期**（无 grep 实测支撑），却写成了判据结论——提及计数是机械可测的事实，plan 用了记忆/印象估计。LLM 写 plan 时对库内容的量化断言天然不可靠，未经实测的数字与实测数字在同一文本里无区分标记。
- **对策**：① 经验性数字进 plan 必须标注「待实测」，不可写成判据结论（或 plan 阶段直接跑 grep 实测再写）；② 执行期实测与预期不符 → **执行以实测为准**；③ 超阈项不扩 scope（批次纪律），登记 backlog（BL-47）走后续批次——「≥3 规则不选择性适用」的判据一致性靠后续批次补，不靠单批顺手扩 scope。
- **证据**：BL-41 T12 实测（2026-08-15，主 vault 17 卡 DeepSeek 语义提及 vs plan 预期「<3」）；BL-47 登记；vault entity 回填 commit `e74996d`（scope 锁 3 卡）。
- **普适教训**：**plan 里的量化断言（计数 / 阈值命中 / 规模）分两类——实测值可直接写、经验预期必须标「待实测」**；LLM 对语料的量化记忆不可靠，判据结论只能建立在执行期实测上。实测与预期不符时「实测为准 + 不扩 scope + 登记」三件套，既保批次纪律又保判据一致性。延续 L13/L14「plan 不是绝对真理」——从「判据 / 枚举 / 文档引用可能错」扩到「经验性数字必然待验」。

### L28. 机械命令的「设计内分支」在生产编排里可能是主路径——append-related skipped_staging 处置路径须随命令文档化

- **阶段 / 功能**：Phase IX · BL-39…46 批次 · T12 主 vault entity 存量回填（`--append-related` 生产首跑）。
- **现象**：多实体批量回填时，一张提及卡同时进多个 entity 的候选清单 → 该卡 append 第二个实体的反链时 `--append-related` 报 `skipped_staging` 跳过不写行（staging 已被本批前序 append 占用，防覆盖 by design）。生产实测处置路径 = **Edit staging 卡手工并入本批反链 + `--journal-append updated` 刷 hash + commit last-wins**——该路径 AGENTS/refs 均无文档，agent 须现场重新摸索。
- **根因**：`--append-related` 文档化时只覆盖单实体 happy path（命令 → staging → journal → commit）；「staging 占用」在单实体场景是边角，在**多实体共享提及卡**场景是必经路径（触发概率随批内实体数上升）——分支的主副地位随编排场景翻转，文档没跟上。L25 同族（agent 编排路径缺文档），但本条的缺口在命令侧：engine 命令的 by-design 分支出口没有配套编排文档。
- **对策**：登记 BL-48（文档层小修）：AGENTS §1②d 或 refs/ingest.md 补「staging 占用 → 手工并入」处置段（Edit staging + `--journal-append updated` + commit last-wins 三步）。不触 engine——skipped_staging 防覆盖语义正确。**（2026-08-16 补注：已被取代——BL-51 改 engine 自动并入，`skipped_staging` key 已不存在（现 `merged_staging` + merge 前乐观锁复查，产品 `5486983`+`5d64bdc`）；本条对策中「不触 engine」的判断作废，教训本身（命令分支须随编排文档化）仍成立。）**
- **证据**：T12 主 vault entity 回填实测（2026-08-15，11 追加卡中共享提及卡触发 skipped_staging 分支）；BL-48 登记。
- **普适教训**：**新机械命令文档化时须问「哪个设计内分支在生产编排里会成为主路径」**——分支的主副不是命令本身的属性，是编排场景的属性（单实体 vs 多实体、单批 vs 并发批）。happy path 文档 + 边角分支沉默 = agent 下次遇到必经路径时无文档可循、现场重新摸索。命令文档须覆盖其所有「编排中可达」的出口，不只 happy path。延续 L25（跨层参数契约文档化）——从「参数语义」扩到「分支出口的编排语义」。

### L29. plan 的「行为声称句」是对抗审查盲区——plan 审查时无代码可对照，必须靠实现后的 diff review 回验

- **阶段 / 功能**：Phase IX · BL-39…46 批次 · T3 `--find-related` CLI（模块 A review 抓到）。
- **现象**：plan 注记称「`--find-related <slug>` 单参数时 slug==vault_root，命令语义是『找 cwd vault 里的这张卡』，可接受」——**描述的不是代码真实行为**：`vault_root = positionals[-1]` 在单参时把 slug 本身当 vault 路径，实际搜 `./<slug>/`（不存在）→ 静默「0 候选」rc=0。该 plan 经**两轮 subagent 对抗审查**（3C+4I+9M）全部通过，最后是模块 A 的**代码级 review** 才抓到（标 Important，plan-mandated）。
- **根因**：plan 对抗审查的对象是 plan 文本，而「代码会怎样运行」的**行为声称句**（描述运行时语义的辩解句）在 plan 阶段**无代码可对照、无法证伪**——审查者只能核对内部一致性，不能核对「声称 vs 实现」。两轮审查都把这个辩解句当设计决策放过了。
- **对策**：① plan 里描述运行时行为的句子视为「待实现验证的假设」——实现后的 diff review 必须回验每条行为声称（本批靠模块级 review 兜住）；② reviewer 看到 plan 辩解句（「XX 时语义是 YY，可接受」）要主动怀疑并对照实现；③ 发现 plan 事实错误时按「让代码实现 spec 意图」优先于「改接口迁就 plan 错误描述」——本例 spec A1 契约本就是「vault 尾置缺省 cwd」，修 main 路由（单参 vault="."）而非把 vault 改必填。
- **证据**：产品 `e6093ef`（fix：单参 vault 缺省 cwd，对齐 spec A1）+ `ed977c7`（plan 原句事实订正）；模块 A review Important-1（plan-mandated）→ fix → re-review 接受闭环。
- **普适教训**：**plan 对抗审查抓「设计缺陷」，抓不了「行为谎言」**——判据/枚举/引用可静态核对（L13/L14/L16），但「代码会怎样」的声称只有实现后才可验证。行为声称句 + 辩解语气（「可接受」）是审查盲区高发形态；实现后 review 是唯一兜底层。延续 L13/L14「plan 不是绝对真理」——从「判据/边界/引用可能错」扩到「行为描述必然待验」。

### L30. 修复（fix）场景的测试同样要判别性——修前挂 / 修后过，否则没钉住语义

- **阶段 / 功能**：Phase IX · BL-39…46 批次 · 模块 A fix（find-related 单参）+ final review fix（I-1 pipe 变体）。
- **现象**：单参 fix 第一版只加断言 `main(["--find-related", "c"]) == 0`——re-review 指出**在旧代码下也通过**（旧代码搜 `./c/` 同样返回空 rc=0），断言不判别、没钉住「cwd 缺省」语义；final review ⑦ 补成 `os.chdir(root)` + 候选卡 + stdout 捕获的真判别形态。对照正例：I-1（pipe 变体）的 fix 测试经 **stash 复演**验证——无 fix 两测 FAILED、有 fix 全 PASS。
- **根因**：修复场景常犯「fix 后跑绿即收」——没有 RED 对照（旧代码下跑同测试），绿灯只说明「现在不错」，不说明「测试能区分对错」。TDD 的 RED 纪律在 fix dispatch 里默认丢失（fix 时测试往往与修复同时落，没人先在旧代码上跑一遍）。
- **对策**：① fix dispatch 的测试指令明确「断言须在旧代码下失败」；② 判别性验证最可靠的办法是 **stash 复演**：`git stash` 恢复旧代码 → 跑新测试确认 FAILED → unstash → 确认 PASS；③ 弱断言（rc=0 这类修前修后都过的）只能钉「不崩溃」，要钉语义须加环境控制（chdir）+ 非空结果断言。
- **证据**：模块 A re-review Minor（单参断言非判别）→ final review ⑦ 修（产品 `a96ff43`）；I-1 fix 的 stash 复演（fix subagent 报告，final reviewer 独立复核成立）。
- **普适教训**：**TDD 的 RED 纪律要延伸到修复场景**——修复的测试若不能在旧代码下失败，就没有钉住被修的语义，等于白写。判别性验证的黄金标准是「旧代码跑新测试 = FAIL」（stash 复演），「新代码跑新测试 = PASS」只是半个证明。延续 L13「TDD 首跑验证 brief」——从「新功能的 RED」扩到「修复的判别性」。

### L31. SDD subagent 中途死掉的恢复路径——git status 定位实际状态 + SendMessage 恢复同 agent 续做

- **阶段 / 功能**：Phase IX · BL-39…46 批次 · final review fix subagent（API 服务端错误中途死亡）。
- **现象**：fix subagent 完成 10 个文件的全部编辑后、**两次 commit 之前**被 API 错误杀死（`Agent terminated early due to an API error`）。若重派新 agent：需重新读全部上下文、可能与工作区半成品冲突、重复劳动；若放弃：编辑成果全部悬空。
- **根因**：长链路 subagent（多 finding 修复 + 多文件 + 验证 + commit）跨越多个工具调用，任一环节遇 API 服务端错误即整段死亡——而 Claude Code 的 agent 可经 SendMessage **从 transcript 恢复**（上下文保留），这一恢复路径在死亡时不是第一反应。
- **对策**：实测有效的恢复三步：① **先 `git status` 定位实际状态**（本例：10 文件已改 / 0 commit / HEAD 未动——编辑都在、只缺收尾）；② **SendMessage 恢复同一个 agent**（上下文保留），告知中断点与工作区现状，令其自查完整性后从中断点续做（勿重派新 agent）；③ 恢复产物交 **reviewer 独立复核**（防死亡前最后一段输出不完整）。ledger 记中断点 + git 状态是恢复的定位依据。
- **证据**：final fix subagent API 死亡（2026-08-15，10 文件改/0 commit）→ git status 定位 → SendMessage 恢复同 agent → 补齐 commit（`2924945`/`a96ff43`）+ report → opus final reviewer 独立复核通过。
- **普适教训**：**subagent 非正常死亡 ≠ 工作丢失**——先查工作区实际状态（git status / 产物文件），再恢复**同** agent 续做（上下文保留是最大资产），最后独立复核产物完整性。「重派新 agent」是下策（重复+冲突），「放弃重做」是错策。执行中断的通用模式：**状态定位 → 同 agent 恢复 → 独立验证**。

### L32. 改协议目录下文件前先查 pv 覆盖范围——修复成本（是否触发两 vault re-migrate）由它决定

- **阶段 / 功能**：Phase IX · BL-39…46 批次 · 模块 B review 后续处置 + final review triage。
- **现象**：模块 B review 报 adapters/paper.md:25 嵌旧 §15 标题（Minor）——若按「留给 final review 顺手修」的默认节奏，修完会**误以为触 pv** 而考虑两 vault re-migrate；实查 `compute_protocol_version`（compile.py:703-713）发现 **pv 只 hash AGENTS.md + SCHEMA.md 两文件**，adapters/refs/SOP/docs 修改全部免费。反向应用：final review 的 M-G 三处（AGENTS L46/L64 + SCHEMA L56 含义列）确在 pv 覆盖内——修复 = 两 vault force migrate，故攒进 BL-48 等下次必然触 pv 的批次捎带。
- **根因**：pv（protocol_version）的语义是「协议指纹」，但「协议目录下哪些文件进指纹」是实现细节（两文件显式列表，非目录递归）——不读实现凭直觉以为「协议目录下的都算」，导致修复时机决策（现在修 vs 攒批修）失据。
- **对策**：决定协议侧修复时机前先跑/读 `compute_protocol_version` 覆盖范围：**AGENTS/SCHEMA 字节变 = 必触 pv = 两 vault force migrate**（成本高，攒批）；**adapters / refs / SOP / docs / CLAUDE.md = 免费**（当场修）。修复清单按此分桶排期。
- **证据**：compile.py:703-713（pv = sha256(AGENTS+SCHEMA)，adapters 不在内）；本批 adapters 标题对齐当场免费修（`a96ff43`）；M-G 三处因触 pv 攒 BL-48（登记册 final review 扩充段）。
- **普适教训**：**「改 X 的成本」由 X 的下游覆盖范围决定，不直觉**——类似 hash/指纹/缓存失效这类机制，修改前先查「什么进指纹、什么不进」，把修复清单按失效成本分桶（免费即修 / 高成本攒批）。本仓具体化：pv 只看 AGENTS+SCHEMA 两文件，这是「协议改动集中一个模块、回填一次」批次结构的成本依据。

### L33. session journal 是瞬态的（commit 后清空）——查历史 session 生产记录须去 wiki/log.md

- **阶段 / 功能**：Phase IX · BL-39…46 批次 · T12 主 vault entity 回填备料（查 journal `model` 字段惯例）。
- **现象**：T12 dispatch 前查 `vault/.session/*.jsonl` 找 journal `model` 值的既有惯例——**全部文件 0 字节**（含最近几个 session），一度无从下手；改查 `vault/wiki/log.md`（commit 产物）找到 `model: glm-5.3` / `glm-5.2` 惯例，T12 的 `--journal-append --model` 才有据可填。
- **根因**：`.session/<sid>.jsonl` 是 commit_session 的**输入**（消费后清空，防跨批残留），设计上就是瞬态工作区；持久记录在 commit 产物 `wiki/log.md`（session 汇总）与 manifest。把 journal 文件当历史档案查是角色误认。
- **对策**：查历史生产记录（model/tokens/session 明细）的路径：**`wiki/log.md`（session 汇总，commit 产物）→ `.compile-manifest.json`（每卡终态）**；`.session/` 只对「进行中未 commit 的批」有意义。给 implementer 传生产惯例值前先走对查询路径。
- **证据**：T12 备料实测（2026-08-15，`vault/.session/` 4 个 jsonl 全 EMPTY；log.md grep 得 `model: glm-5.3`）。
- **普适教训**：**流水线里「输入侧工作区」与「输出侧档案」是不同角色，查询要走对侧**——被消费即清空的暂存（journal/staging）不是历史来源，commit 产物（log/manifest）才是。给下游 task 传「生产惯例值」时，先确认值的第一手来源在哪一层，避免在瞬态层扑空后瞎猜。

### L34. 公开分发的安装链路两条隐形坑——pip 读 requirements 的 GBK 解码崩溃 + 镜像对 Python 客户端 403（皆被「已装依赖短路」掩盖）

- **阶段 / 功能**：Phase IX · BL-58 公开分发地基 · T9 匿名 clone smoke 实证（2026-08-24）。
- **现象**：全新 clone 上 `python install.py` 的 pip 步骤两连挂——① `UnicodeDecodeError: 'gbk' codec can't decode`：pip 的 `auto_decode` 无 BOM 时回落 locale 编码，中文 Windows=GBK 撞上 `requirements-dev.txt` 的中文注释；② `Could not find a version ... (from versions: none)`：清华 tuna 镜像对本机 Python 客户端（urllib/pip UA）返 **403 anti-bot**（curl 同 URL 200；pypi.org 与阿里镜像对 Python 放行）——L20 同族（CDN 按 TLS/UA 指纹拒 Python 栈）。
- **为何开发期从未暴露**：主 repo `.venv` 依赖全装齐，`pip install -r` 走「already satisfied」**短路、根本不碰网络也不重新解码文件**——装机成功历史 ≠ 安装链路健康。「手验安装模式 rc=0」验证的是幂等重跑，不是净机首装。
- **对策**：① 安装器调 pip 的子进程**强制 `PYTHONUTF8=1`**（`env={**os.environ, "PYTHONUTF8": "1"}`，BL-58 `ef6f54b`，+1 测钉住）；pip 失败时**打印 stderr 尾 6 行**（`capture_output` 吞错会让 `(from versions: none)` 这类无细节错误无从排障）；② 镜像 403 属环境侧：`PIP_INDEX_URL` 换镜像即可（install.py 透传 env），已向用户呈报其全局 pip.ini（tuna）现状。
- **普适教训**：**分发链路的「首装净机路径」必须真跑一次（全新 clone + 新 venv），开发机的 already-satisfied/缓存会让安装器两套解码与网络路径全部空转**；给 pip 传 requirements 前想清楚文件的编码与目标机 locale（含中文注释的 requirements + 非 UTF-8 locale = 定时炸弹）；`from versions: none` 无 verbose 输出时第一怀疑对象是**索引端拒答**（403/TLS 指纹）而非网络不通。

---

## Phase VIII · 测试入库复盘（Agent Skill 课件实测 · 2026-08-01）

### L25. 暂存 stem 与 raw_id 是两套标识符——agent 编排勿把 helper `<stem>` 传成 slug

- **阶段 / 功能**：Phase VIII · 测试入库复盘 · Agent Skill 课件 PDF 入库（vault-test，2026-08-01）。
- **现象**：MinerU 归一化入库 `Agent Skill开发与Harness驾驭工程实战课件(4).pdf` 时，agent 编排调 `--place-raw-images <vault> <stem> <type> <id>` helper，`<stem>` 与 `<id>` 是两套不同标识符，含义易混：
  - `<stem>` = `.ingest-in/<stem>.md` 的 stem，即原文件名 `f.stem`（**含空格/中文/()** 等特殊字符原样保留），helper 靠它定位 `.ingest-in/<stem>.images/` 图源目录。
  - `<id>` = agent 起的 raw slug（`[a-z0-9-]` 受限字符集），是 raw 落点 `raw/<type>/<id>/` 的目录名。
  - 传播链：原文件名 → `.ingest-in/<stem>.md` + `<stem>.images/` → index.md 图链前缀（`<stem>.images/xxx.jpg`）→ helper 第 2 参数 `<stem>`。
- **根因**：ingest_front 归一化产物用原文件名 stem（保真、含特殊字符），raw 布局用 agent 起的 slug（路径/引用友好、受限字符集）——两套标识符服务不同目标（溯源 vs 引用稳定），并存合理。但 helper 参数同时收两个、命名又都泛化（stem / id），agent 编排时若不细读 helper 契约易把 `<stem>` 传成 slug。
- **对策**：① helper 调用处（`refs/ingest.md` 第 1 步 `images_count > 0` 分支）补注释显式区分 `<stem>`（原文件名 stem，含特殊字符）≠ `<id>`（raw slug）；② **传错后果**：helper 靠 `<stem>` 定位 `.ingest-in/<stem>.images/`，传 slug 找不到目录 → **静默 no-op、图断**（不报错，难排查）；③ 关联 BL-34：stem 含 `()`/空格 还触发 `place_raw_images` 图链规整正则 `[^)\s]*` 提前停（独立 bug，正则待放宽）。
- **证据**：vault-test Agent Skill 课件入库实测（2026-08-01，47.6MB PDF → 171KB / 2351 行 + 49 图，lint 0 finding）；BL-34 登记（正则 bug）；`refs/ingest.md` B-2 注释补充。
- **普适教训**：**一条流水线里同一对象在不同阶段用不同标识符是常见设计（保真层 vs 规范层），但跨层 helper 参数须显式标注每个参数属于哪层**——命名泛化（stem / id）+ 文档不区分 = agent 易混传。helper **静默 no-op**（找不到目录不报错）是最难排查的失败模式，参数契约文档化是第一道防线。延续 L18「文件搬家后内部引用须跟手改」精神——管道跨层传递的参数语义须在调用点显式说明。

### L26. 编卡手动步骤（hash / journal / sid）是 agent 易错点——未来辅助工具首选自动化点

- **阶段 / 功能**：Phase VIII · 测试入库复盘 · Agent Skill 课件编卡环节（2026-08-01）。
- **现象**：ingest 第 3 步「按 AGENTS §1③ 编卡」是 agent 手动编排最易出错的环节——agent 须依次：① 写卡到 `.staging/<slug>.md`；② 用 `compute_file_hash`（**归一化行尾后字节**，BL-26 口径）算 hash；③ 拼 journal 多字段行（`card/action/baseline_content_hash/new_content_hash/raw/tokens/model`）append 到 `.session/<sid>.jsonl`；④ 管理 sid（同一批用一个 sid）。任一步错（hash 口径错、字段漏、sid 断）→ commit 失败或 manifest 漂移。
- **根因**：编卡是「LLM 创作内容 + 机械记录元数据」的混合环节——内容创作是 LLM 强项，但元数据记录（hash 计算 / 字段拼接 / sid 管理）是确定性机械操作，LLM 做机械操作易漏字段 / 口径错（L11/L13 hash 口径、L22 字节核对 char vs byte 都是此类）。这些机械步骤本可脚本化，但目前留在 agent 手动（by design，Phase III 验证「编译器 = LLM」路径）。
- **对策**：未来做「agent 编卡辅助工具」时，**首选自动化点是这些机械元数据步骤**（hash 计算 + journal 拼接 + sid 管理），而非内容创作。可做薄 helper：agent 写完 staging 卡 → 调 helper 算 hash + 拼 journal 行（agent 只提供 slug/action/raw/tokens/model，hash 自动算）→ commit 不变。把 LLM 锁在「内容创作」、把机械记录交给确定性脚本。
- **证据**：Agent Skill 课件编卡实测（2026-08-01）；L11/L13（hash 口径）+ L22（char vs byte）历史教训均出在 agent 手动算 hash / 字节核对环节。
- **普适教训**：**LLM-as-compiler 流水线里，「内容创作」留给 LLM、「机械元数据记录」首选脚本化**——LLM 做确定性操作（hash / 计数 / 字段拼接）的错误率高于脚本，且错误隐蔽（L11 hash 漂移潜伏到 lint 才抓）。设计此类流水线时，识别「哪步是创作、哪步是机械」并把后者逐步自动化，是降低 agent 易错率的主要杠杆。延续 L1「阶段过渡须显式 bootstrap」——手动 → 自动的过渡同样须显式补 helper，不能靠 agent「记得算对」。

---

## Phase VII · BL-24/25/26 技术债批次（hash 口径升级 + stdout UTF-8 + MinerU 图落盘）

### L24. content_hash「落盘字节」口径在 Windows 行尾漂移下系统性误报——升级「归一化行尾后字节」（L11/L13 superseded）

- **阶段 / 功能**：Phase VII · BL-26 · Task 1-3（`compute_file_hash` 归一化行尾 + 6 处散落 content_hash 改走 helper + 协议文档口径升级）。
- **现象**：`manifest_hash_stale` lint rule（BL-1）对**纯行尾漂移**（CRLF↔LF，内容零变化）误报——2026-07-26 两轮实证：① `anthropic-contextual-retrieval` lint 报 stale 但 `git diff` 无内容行变化，磁盘纯 LF×24，manifest 记 CRLF hash `3f7c18e3`，归一后匹配；② `domain-ai-rag` commit `f14186a` 后复发，**全程未碰 Obsidian**——证明 compile 重生 topic 卡 + git commit 流程**自身**在 Windows + autocrlf 下产生行尾漂移。每次 commit 都可能复发，lint 持续噪声干扰辨真假问题。
- **根因**：BL-1/BL-2 的「落盘字节」口径（LEARNINGS L11/L13 对策：`read_bytes()` 不 `.encode()`）是对 L11 早期「`encode()` 内存字符串 hash」缺陷的修正，但**只在「行尾稳定」前提下成立**。Windows + autocrlf + Obsidian + `compile.write_text`（`newline=None` 默认落盘 CRLF）多源触发下行尾不稳定——落盘字节 hash 跟着行尾变 → 内容未改但 hash 变 → manifest 失配 → BL-1 误报 stale。项目内早有反例先例：`compute_protocol_version`（`compile.py:631-639`）早已对协议文件做 `read_bytes().replace(b"\r\n", b"\n")` 行尾归一，注释明写「行尾非逻辑」——只是 content_hash 当初选了「纯字节」口径，在行尾不稳定环境下暴露成系统性缺陷。
- **对策**：**升级到「归一化行尾后字节」**（推广 `protocol_version` 先例到所有内容指纹）——`compute_file_hash` 加 `.replace(b"\r\n", b"\n")`；6 处散落 content_hash 写入点（regen_topic / commit manifest / F5 staging 校验 ×2 / rename / recover）统一改走 `compute_file_hash`；`compute_adapter_version` 也改走 helper（adapter_version 自动归一）。协议文档同步：AGENTS §1③/§3 + SCHEMA §8.1/§8.5 + 飞书 SOP §5 全改「归一化行尾后字节」。L11/L13 标 `superseded by L24`（双向 reference）。配套：`.gitattributes * text=auto eol=lf`（卫生层，与防误报解耦）。
- **证据**：产品 `e6c225a`（Task 1 compute_file_hash 归一）+ `a3abdd6`（Task 2 6 处散落改走 helper）+ 本 task（Task 3 协议文档口径升级 + L24）；spec §3.2/§3.4 升级表；A1 验收（vault-test `domain-ai-rag` / `anthropic-contextual-retrieval` lint 清零）。
- **普适教训**：**「反映磁盘真实变化」≠「反映字节变化」——行尾不是逻辑变化，内容指纹应归一行尾**。L11/L13「落盘字节」是对「内存字符串 hash」的修正，但只解了「字符串 ≠ 字节」一层，没解「字节 ≠ 内容」第二层（行尾漂移使字节变但内容未变）。两层缺陷的对称根治：内容指纹 = 反映「逻辑内容」的字节，须归一所有非逻辑字节差异（行尾是首类）。延续 L22「字节口径类计算（hash/len/diff）统一用 read_bytes」——进一步：**hash 这种「内容指纹」须归一化行尾，len/diff 这种「字节统计」仍按落盘字节**（两者语义不同）。先例推广是低风险路径：项目内已有 `protocol_version` 归一实践 + 论证，「把先例推广到所有内容指纹」比「新发明」风险低。

---

## Phase VI · BL-3 入库前端（ingest_front 归一化 + MinerU 在线）

### L19. urllib PUT+data 自动加 form-urlencoded Content-Type 破坏 OSS 预签名

- **阶段/功能**：Phase VI · BL-3 · Task 6 convert_mineru Step2 PUT 上传 OSS 签名 URL。
- **现象**：MinerU Agent 轻量 API Step2 PUT 文件到 OSS 签名 URL 返 **403 SignatureDoesNotMatch**；OSS 返回的 StringToSign 第3行（Content-Type 位）= `application/x-www-form-urlencoded`，但 MinerU 签名假设 PUT 不带 Content-Type（API 文档示例 `requests.put(data=f)` 行为）。
- **根因**：**Python urllib 的 `Request(url, data=..., method="PUT")` 在 data 非 None 且无 Content-type header 时，自动加 `Content-Type: application/x-www-form-urlencoded`**（urllib `do_request_` 逻辑）。OSS 预签名校验客户端请求的 Content-Type 必须与签名时一致——urllib 偷加的 form-urlencoded ≠ 签名时空 → 403。requests 不自动加 CT（文档示例 OK），urllib 加（崩）。
- **对策**：PUT 显式空 Content-Type 阻止 urllib 默认：`urllib.request.Request(file_url, data=data, method="PUT", headers={"Content-type": ""})`。空 header 使 `request.has_header('Content-type')` 为真 → urllib 不加默认 → OSS 收到空 CT = 签名时空，匹配。实测 200。
- **证据**：产品 `22d53a8`（convert_mineru PUT 加 `Content-type: ""`）；spike 笔记 `.superpowers/sdd/mineru-spike.md`「二次 spike」段（OSS StringToSign 实测 3 种 CT 全 403 + 空 CT 200）。
- **普适教训**：**Python urllib 在 Request 有 data 时自动加 `Content-Type: application/x-www-form-urlencoded`**——对要求特定/空 CT 的 HTTP 签名服务（OSS/S3 预签名、Webhook 签名校验）会破坏签名。用 `headers={"Content-type": ""}` 或 http.client 显式控制。**urllib ≠ requests 的默认行为差异**是隐蔽坑（文档示例用 requests，照搬 urllib 必踩）。

### L20. Python OpenSSL 栈被 CDN 按 TLS 指纹（JA3）anti-bot 拒——curl_cffi 模拟浏览器解

- **阶段/功能**：Phase VI · BL-3 · Task 6 convert_mineru Step4 GET cdn-mineru CDN 下载 markdown。
- **现象**：urllib/requests（都 OpenSSL 栈）GET `cdn-mineru.openxlab.org.cn` 全 `WinError 10053`（连接中止）/ SSL UNEXPECTED_EOF；ssl context 5 种组合（default/browser UA/TLS1.2/TLS1.2+UA/no-verify）**全败**；**curl（Windows Schannel）秒下 200 + 正确 md**。
- **根因**：本机 Windows Python OpenSSL 的 **TLS 指纹（JA3）被该 CDN anti-bot 识别拒绝**（栈级，非 TLS 版本/cert/UA——5 种 ssl context 全败证明）。curl 用 Schannel（Windows 系统 TLS 栈），指纹不同放行。requests/httpx 都基于 OpenSSL，同问题。
- **对策**：`curl_cffi`（pip，绑 libcurl + 模拟浏览器 JA3）—— `curl_cffi.get(md_url, impersonate="chrome")` 实测 200 + 正确 md。**用户授权放宽 engine 零依赖**（本机无纯 stdlib 解），convert_mineru Step4 局部用 curl_cffi（函数内 import 隔离，compile/lint 仍零依赖）。注：curl_cffi.put 加默认 header 破坏 OSS 签名（403），故仅 Step4 CDN GET 用，Step1-3 保持 urllib。
- **2026-07-19 更新（精准解析重构）**：curl_cffi 从「仅轻量 API Step4 CDN GET」扩为「精准解析 3 步（POST / GET 轮询 / CDN zip 下载）+ Step 2 PUT urllib 空 CT 例外」——**非「全 curl_cffi」**。新证据：官方 `mineru-open-sdk` 的 `_api.py` 下载 zip 用 `httpx.get`（同 OpenSSL 栈本机撞墙 + `download()` 硬编码 httpx 不可 hook）→ 官方 SDK 在本机出局，手写 curl_cffi+urllib 混合是本机唯一可靠方案。**R1（精准解析 Task 4 验证）**：curl_cffi.put+data **强制** `Content-Type: application/octet-stream`，`headers={"Content-Type":""}` 无法覆盖 → 破坏 OSS 空 CT 签名（diag_put.py 4 组合全 403）→ Step 2 PUT 回退 urllib 空 CT（L19 证通），详见 L23。spec §0.1 ② 推断「curl_cffi 仿 requests 不加 CT」错（写时没回查 mineru-spike.md :183 已记 curl_cffi.put 破坏签名），L21 教训再现。
- **证据**：产品 `2044421`（Step4 curl_cffi）；spike「三次 spike」段（urllib/requests 10053 + curl 200 + curl_cffi chrome 200 实测）；L2 mineru table/scan 真跑 PASS；精准解析重构 `646113d`（Step 2 urllib R1 fix）。
- **普适教训**：**Python urllib/requests/httpx 都基于 OpenSSL，可能被某些 CDN/反爬按 TLS 指纹（JA3）拒绝**（本机 Windows 尤甚——OpenSSL vs Schannel 差异）。**curl 可达 ≠ Python 库可达**。跨平台 CDN 下载的稳健解是 **curl_cffi（impersonate 浏览器指纹）**或 subprocess curl，而非换 urllib/requests/httpx（同 OpenSSL 栈，换库不换栈不解）。**「换 HTTP 库」不能解 TLS 指纹问题——需换 TLS 栈**。

### L21. spike 读 API 文档 ≠ 真跑验证——PUT 签名 + CDN TLS 两处 L2 才揭出（spike 闭环）

- **阶段/功能**：Phase VI · BL-3 · Task 6 前置 MinerU spike（三次）。
- **现象**：Task 6 前 spike 读 mineru API 文档（web-reader）定 4 步流程 + 写 convert_mineru；Task 6 L1 mock 全绿；**Task 9 L2 真跑揭出两处 spike 未发现的问题**：① PUT 403（urllib 自动加 CT，spike 读文档用 requests 思维未注意 urllib 差异）② CDN TLS（spike 读文档没真跑 CDN 下载，不知 OpenSSL 被拒）。
- **根因**：**spike 只读文档没真跑全流程**（POST+PUT+轮询+CDN）。文档示例用 requests（不自动加 CT、不遇 TLS 指纹），实际用 urllib（加 CT）+ 本机 Windows OpenSSL（被 CDN 拒）——文档与实际实现的栈差异 + 环境差异，读文档看不出，真跑才暴露。L1 mock 验结构（urllib 调用形式）不验真实 HTTP 语义（CT/签名/TLS）。
- **对策**：**spike 闭环 = 读文档 + 真跑 curl/python 验证关键步骤**（尤其签名/上传/下载这些 L1 mock 看不见的）。BL-3 三次 spike：① 读文档定流程（未真跑，漏 PUT/CDN）② L2 揭 PUT 403 → 真跑诊断（OSS StringToSign）③ L2 揭 CDN TLS → 真跑诊断（ssl context 矩阵 + curl_cffi 对比）。后续 spike 默认「读 + curl 真跑」。
- **证据**：spike 笔记三次段；Task 9 L2 揭出 → Task 6 follow-up fix（`22d53a8` PUT + `2044421` CDN）。
- **普适教训**：**spike 读 API 文档只是起点，真跑验证才闭环**——文档示例的 HTTP 库（requests）与实际实现（urllib）默认行为差异（自动 CT）、运行环境差异（OpenSSL vs Schannel TLS 指纹），读文档看不出。涉及签名/上传/下载/反爬的 API，spike 必须**真跑关键步骤**（curl 或目标库），不能停在「读文档 + 写 mock」。L1 mock 验结构不验语义，L2 真跑是唯一兜底——分层测试的价值正在此。

### L22. implementer self-check 字节核对按字符数非 read_bytes——verbatim 契约桩 verifiable false claim

- **阶段/功能**：Phase VI · BL-3 · Task 3 adapters/doc.md 契约桩 + Task 8 web.md 充实（verbatim 文档）。
- **现象**：Task 3 implementer self-check report 称「doc.md 1408B 字节级 EQUAL=True」，磁盘实际 **2177B**（54 行）。review A 抓到 verifiable false claim。
- **根因**：implementer 的字节核对脚本把**中文字符按 1 字节算**（char count），非 UTF-8 实际 3 字节（read_bytes len）。中文-heavy 的 verbatim 文档，字符数 ≠ 字节数，self-check 误报「字节级 EQUAL」。
- **对策**：**verbatim 文档字节核对用 `Path.read_bytes()` 后 `len()`**（落盘字节，中文 UTF-8 3 字节），非字符数。review A #1 教训沉淀，后续 Task 8 web.md 字节核对用 read_bytes（3408B 整文 / 914B 段 exact match True，正确）。
- **证据**：review A I1（Task 3 report 1408B vs 实际 2177B）；Task 8 web.md read_bytes 核对正确（review C 确认）。
- **普适教训**：**字节 ≠ 字符**——中文/emoji 等 UTF-8 多字节字符，`len(str)` 是字符数，`len(path.read_bytes())` 才是字节数。verbatim 契约/文档的字节级核对（diff EQUAL 断言）必须用 read_bytes，否则中文-heavy 内容 self-check 持续误报「字节一致」。延续 L11（content_hash 用 read_bytes 落盘字节口径）——字节口径类计算（hash/len/diff）统一用 read_bytes。

### L23. curl_cffi ≠ requests/httpx 默认 header——PUT+data 强制 octet-stream 破坏 OSS 预签名

- **阶段/功能**：Phase VI · MinerU 精准解析重构 · `convert_mineru` Step 2 PUT 上传 OSS 签名 URL（精准解析 `/api/v4/file-urls/batch` 申请的 OSS 预签名）。
- **现象**：curl_cffi.put(data=...) 上传 OSS 签名 URL 全 **403 SignatureDoesNotMatch**；diag_put.py 4 组合（默认 / `headers={"Content-Type":""}` / 去 impersonate / 双 header）**全 403**；OSS 返回 StringToSign 第 3 行（Content-Type 位）= `application/octet-stream`，但签名假设 PUT 空 CT。`headers={"Content-Type":""}` 无法覆盖 curl_cffi 的默认 octet-stream。
- **根因**：**curl_cffi 基于 curl（libcurl），非 requests/httpx**——binary data 默认 `Content-Type: application/octet-stream` 是 curl 的行为（非 requests 风格）；空 CT header 不生效（异于 urllib `{"Content-type": ""}` 阻默认的 L19 对策）。spec §0.1 ② 曾据 API 相似性推断「curl_cffi 仿 requests，put 不加 CT 大概率过签名」——R1 实测证伪：**API 仿 requests ≠ 默认 header 行为同 requests**。
- **对策**：**预签名 PUT（OSS/S3）用 urllib/httpx 显式控 CT，勿用 curl_cffi**；curl_cffi 仅用于 anti-bot CDN GET（TLS 指纹）。精准解析 4 步栈分治：Step 1 POST + Step 3 GET 轮询 + Step 4 CDN zip（curl_cffi，解 mineru.net api 域可达 + cdn-mineru TLS 指纹）+ Step 2 PUT（urllib 空 CT 例外，匹配 OSS 空 CT 签名）。函数内 `import urllib.request` 局部使用，不污染其他 3 步的 curl_cffi 栈。
- **证据**：产品 `646113d`（R1 fix Step 2 urllib）；diag_put.py 4 组合全 403 + mineru-spike.md 四次段（curl_cffi.put 破坏签名观测）；L19（urllib 空 CT 200）对照。
- **普适教训**：**curl_cffi ≠ requests/httpx**——API 表面仿 requests，但底层是 curl，默认 header（CT/UA）行为与 requests 不同（binary data 自动 octet-stream 是 curl 习惯）。涉及 **HTTP 签名**（OSS/S3 预签名、Webhook HMAC）的请求，优先 urllib/httpx 显式控 header，**curl_cffi 仅靠 TLS 指纹解 anti-bot**（其设计初衷）。延续 L21「写新结论前回查既有 spike」：spec §0.1 ② 推断若当时回查 mineru-spike.md :183（已记 curl_cffi.put 破坏签名），不会下「curl_cffi 仿 requests 不加 CT」的错误推断——同一坑两次踩。

---

## Phase V · Skill/vault 解耦（engine + 协议搬入产品 repo `.claude/skills/llm-wiki/`）

### L17. engine 搬出 vault 后路径解析分三类 + 测试 fixture / setup_seed.py 全面依赖 vault/.scripts

- **阶段/功能**：Phase V · T1–T9 · engine + AGENTS + SCHEMA 从 `vault/.scripts/` 搬到产品 repo `.claude/skills/llm-wiki/`。
- **现象**：① 搬迁首跑 pytest 大面积红——`setup_seed.py` 与 fixture 全面依赖 `vault/.scripts/`（`adapters/` 目录、`compile.py` 路径、`.session/.staging` 位置），engine 一搬路径全断；② Windows 下删 vault-test 旧 `.git` 目录时，`shutil.rmtree` 因 `.git/objects/*.pack` 只读属性报 `PermissionError`，须 `bash rm -rf` 兜底（future tech debt）。
- **根因**：① engine 搬出后，路径解析必须分三类——**compile.py 自身靠 cwd（repo 根）**；**protocol 靠 `Path(__file__)` 自定位（cwd 无关）**；**vault 内容靠位置参数 `<vault>`**。混用则 Windows 下 cwd 漂移即崩；② 测试 fixture 里写死的 `.scripts/` 路径（`_staging_hash` 等）与 setup_seed.py 拷贝逻辑要同步改，否则 130 测试因路径找不到而误红；③ `shutil.rmtree` 在 Windows 对只读文件不递归改 writable，是 Python stdlib 老问题。
- **对策**：① 三类路径解析显式化——`_ENGINE_DIR = Path(__file__).resolve().parent`（cwd 无关）+ vault 内容全部经位置参数；② T9 扩展 `setup_seed.py`：不再拷 `adapters/` 到 vault-test（共用 `protocol/adapters`）+ `config` 从 `templates/` 拷到 vault-test 根 + 瞬态写根 `.session/.staging`；fixture 里所有 `vault/.scripts/` 路径同步改；③ Windows 删 `.git` 用 `bash rm -rf`（Cygwin/MSYS 绕过只读位），记为 future tech debt（自动化 CI 须显式处理）。
- **证据**：产品 repo T9 `3ac6475`（setup_seed.py 适配 engine 新位置 + backfill protocol_version）；pytest 142 全绿（含 protocol_stale 新分支测试）；T1–T9 commit 链见 [重构 spec](superpowers/specs/2026-07-18-skill-vault-decouple-design.md)。
- **普适教训**：**搬迁工程里路径解析须按「相对什么定位」分类**——本仓库三类（cwd / `__file__` / 位置参数）混用是设计取舍（不同模块需求不同），但每一处的「靠什么定位」必须显式写注释，否则 Windows cwd 漂移即崩。**测试 fixture + seed 脚本对源码路径的依赖是搬迁的隐形债**——源码路径一改，fixture 全红（path-not-found ≠ 真功能坏，是误红），搬迁 plan 必须把 fixture 同步改列成显式 task。延续 L10「跨调用持久的 shell 状态是隐性 bug 源」——cwd 漂移在新架构下被放大（engine 靠 cwd 定位自己，而非像 vault 时代靠相对 vault 根）。

### L18. 协议文件搬家后，文件内的相对链接须跟手改——"内容不变仅搬家"是陷阱

- **阶段/功能**：Phase V · T1（SCHEMA 从 `vault/wiki/` 搬到 `protocol/`，与 AGENTS.md 同目录）+ T10（文档交叉引用更新）。
- **现象**：final whole-branch review 抓到 `AGENTS.md` 3 处失效相对链接——① L7/L27 `[wiki/SCHEMA.md](wiki/SCHEMA.md)` 指向已不存在的 `vault/wiki/SCHEMA.md`（SCHEMA 已搬 `protocol/SCHEMA.md`，与 AGENTS.md 同目录，相对链接应是 `SCHEMA.md`）；② L28 `[protocol/adapters/](protocol/adapters/)` 从 `protocol/AGENTS.md` 解析得 `protocol/protocol/adapters/`（双 `protocol/`）。Obsidian / Markdown 渲染器 404。
- **根因**：T1 brief 称「SCHEMA 内容不变仅搬家」，implementer verbatim 照搬内容（链接原样）；但「搬家」改变了文件**相对位置**，相对链接 target 须跟手改。T10 brief 只列「AGENTS.md manifest 描述加 protocol_version 字段」，未列「修 AGENTS.md 内指向 SCHEMA/adapters 的相对链接」。controller（brief 作者）未核对「文件搬家后其内部相对链接是否仍 valid」——L16（brief 文档引用须核对真相源）的变体：L16 是「章节号/路径引用」，本条是「文件内相对链接 target 随文件位置变化」。
- **对策**：文件搬家 task 的 brief 须把「检查文件内所有相对链接 target，按新位置重算」列为显式 step；controller 审 brief 时 grep 文件内 `](...md)` 类相对链接，逐一核对新位置下是否 valid。
- **证据**：final whole-branch review I3（AGENTS.md L7/L27/L28）；修复见 Phase V 收尾 commit。
- **普适教训**：**「文件搬家」≠「内容字节不变」**——相对链接（`[x](path)` / `![[x]]` / `@import`）的 target 相对文件当前位置解析，文件一动位置，所有相对链接 target 语义全变。搬家 task 不能只「mv + 改外部引用」，还须「扫文件内相对链接、按新位置重算」。延续 L16「plan/brief 作者对引用准确性负责」——引用类（章节号/路径/相对链接）错误要么 controller 写时核对真相源，要么 reviewer 给事实 binding 兜底。

---

## Phase IV · 技术债批次（BL-1/2/11/13）

### L16. brief 的文档引用（章节号/路径/标识符）须交叉核对真相源——verbatim implementer 照抄不纠

- **阶段/功能**：Phase IV · 技术债批次 · T3（BL-1 lint rule）+ T4（BL-2 AGENTS 口径）。
- **现象**：plan brief 写 manifest lint rule 的 SCHEMA 落点为「§7」，实际 **§8.5**（§7 是 status/confidence 双轴，SCHEMA.md:426/525）。T3 implementer 据 brief 更具体的「与 `manifest_dangling_entry` 相邻」约束**放对位置**（§8.5），但 T4 AGENTS 引用 verbatim 抄 brief 的「§7」→ task-reviewer 据 controller 给的「实际落点 §8.5」事实 binding 抓到 → fix（commit `e8049cd`，§7→§8.5）。
- **根因**：controller（plan/brief 作者）写文档引用（章节号/路径/标识符）时凭记忆，未交叉核对真相源（SCHEMA 实际章节结构）；verbatim implementer 忠实转录 brief，不主动校验引用正确性（其职责是照抄，非纠错）。
- **对策**：controller 写 plan/brief 时，所有**文档引用**（章节号/文件路径/标识符名）当场交叉核对真相源（grep/Read 确认落点）；或在 task-reviewer prompt 给事实 binding（本次「实际落点 §8.5」让 reviewer 兜底抓到）。
- **证据**：T4 commit `40e0781`（AGENTS §3 引用「SCHEMA §7」笔误）→ `e8049cd`（fix→§8.5）；T3 implementer 据「相邻」约束放对，故仅 T4 抄错。
- **普适教训**：**plan/brief 作者（controller）对其中引用的准确性负责**——verbatim implementer 忠实转录，不纠正 brief 的引用错误。延续 L13/L14「plan 非绝对真理」：plan 不仅判据/枚举/测试可能错，**文档引用（章节号/路径/标识符）也可能错**；引用类错误要么 controller 写时核对真相源，要么在 reviewer 给事实 binding 让其兜底。

---

## 〇、Phase III · 模块化开发（M1–M5）【已完成】

### L9. haiku 在「整段替换/契约文档」Task 越界 + verbatim 字符级失误（M1·T8）

- **阶段 / 功能**：Phase III · M1 · T8（SCHEMA §6.4 重写 topic 三区模板）。
- **现象**：haiku implementer 重写 §6.4 时：① **越界**改了 §13 config 表格分隔符（加宽第三列，违反「只改 §6.4」surgical changes）；② §6.4 summary 值 `domain/ai/rag`（斜杠）误写成 `domain/ai-rag`（连字符），与 tag / tag-of 矛盾（**verbatim 字符级失误**）。task-reviewer 抓到（1 Critical + 1 Important），fix subagent 两处恢复。
- **根因**：haiku 在「整段替换 / 跨章节编辑」类 Task 的上下文跟踪弱（误触相邻章节）+ verbatim 字符级精度不足（斜杠 `/` / 连字符 `-` / en dash `–` / em dash `—` 视觉相似易混）。对比同模块 T9（AGENTS §2.6 加段）用 **sonnet**，逐字节比对 brief 完全相等（codepoint 验证 en dash U+2013 / 叹号 U+0021 / em dash U+2014 精确），一次过。
- **对策**：**契约 / 协议文档 Task**（SCHEMA / AGENTS 等 verbatim 敏感）implementer 用 **sonnet**（非 haiku）；dispatch 强调 verbatim + 加 grep / codepoint 验证关键字符。**机械代码 Task**（plan 含完整代码的 TDD，如 T4/T5/T10 lint TDD）haiku 仍可用（均一次过）。
- **证据**：vault `c93e9ef`（T8 原始，越界+失误）→ `6612034`（T8 fix 两处恢复，re-review 0/0/0）；T9 `e7533c4`（sonnet verbatim 精确，一次过）。
- **普适教训**：**模型分层不只看任务「大小」，看「verbatim 精度要求」**——契约 / 协议文档字符级精确（dash / slash / quote）用更强模型；纯机械代码转录（TDD plan 含完整代码）可用便宜模型。reviewer 的 **codepoint 级核对**比 grep 命中更可靠（grep 不区分 en dash / em dash / 连字符的视觉相似性，T6 reviewer 曾把 `domain/ai/rag` 的 diff 渲染误读为连字符，后读盘证伪）。

### L10. bash cwd 跨调用持久 + SDD review-package 双仓适配（M1·T7→T8）

- **阶段 / 功能**：Phase III · M1 · SDD 流程（subagent-driven-development）在双仓（产品 repo + 独立 vault repo）的适配。
- **现象**：T7 验收用 `cd vault && pytest` 改了 bash cwd，**cwd 跨工具调用持久**（harness 特性）→ 下一次 `task-brief` 脚本（内部用 `git rev-parse --show-toplevel`）误把 T8 brief 写到 `vault/.superpowers/sdd/` 而非产品 repo。另外 SDD 的 `review-package` 脚本内部硬编码 `git log/diff`（无 `-C` flag），对 vault Task 无法直接用。
- **根因**：① Claude Code bash 的 cwd **跨调用持久**（非每调用重置），`cd` 副作用泄漏到后续命令；② SDD skill 脚本假设单仓（git toplevel = 工作区），双仓场景未预留适配点。
- **对策**：① **所有 bash 命令开头固定 `cd /e/AIProject/my-llm-wiki &&`** 确保 cwd = 产品 repo 根（vault 操作一律 `git -C vault`，**不 `cd vault`**）；② vault Task 的 review package **手动用 `git -C vault log/diff` 生成等价 diff 文件**喂 reviewer（不改 skill 脚本）；③ ledger 记双仓 commit range（产品 repo 无前缀 / vault 加 `vault` 前缀），compaction 后可分别 `git log` / `git -C vault log` 恢复。
- **证据**：本会话 T7 后 T8 brief 误写 `vault/.superpowers/sdd/`（已 `rm -rf` 修复 + cwd 回产品 repo 后重提）；M1 全程 T2–T11 的 vault review package 均手动 `git -C vault` 生成。
- **普适教训**：**跨调用持久的 shell 状态（cwd / env）是隐性 bug 源**——多仓项目里，每条 bash 命令显式锚定 cwd（开头 `cd` 绝对路径）比依赖「上次留下的 cwd」稳（同 L6「优先 `git -C` / 绝对路径替代 `cd`」精神的延伸，但 `cd` 不可避免时须每调用重锚）。引入外部 skill / 脚本时，**先核对其对「仓库根」的假设**（git toplevel / 相对路径落点），双仓场景预先想好适配（`-C` flag / 手动生成等价产物），不要等误写才发现。

### L11. CRLF + manifest content_hash 跨平台漂移（M3·T8）

> ⚠️ superseded by L24（2026-07-27 BL-26）：本条「落盘字节」口径升级为「归一化行尾后字节」——Windows 行尾不稳定下落盘字节 hash 跟着行尾变致误报。

- **阶段 / 功能**：Phase III · M3 · T8（F9 全量 reformat）。
- **现象**：reformat 前发现 8/9 卡 manifest `content_hash` ≠ 磁盘卡字节 hash（drift）；lint 未报（`manifest_missing`/`manifest_dangling` 基于存在性，不查 hash 相等）。F9 reformat 顺带 heal（drift=0）。
- **根因**：M1 retro-fit 脚本用 `hashlib.sha256(new_text.encode("utf-8"))`（**LF 字节**）算 journal `new_content_hash`，但 Windows `Path.write_text`（newline=None）落盘 **CRLF** + git autocrlf → 磁盘字节 CRLF ≠ manifest LF hash。M3 T3 重算校验改用 `read_bytes`（CRLF）但 M1 后未再 commit 直到 T8，漂移潜伏（lint 不查 hash 相等故放过）。
- **对策**：T8 temp script 改 `hashlib.sha256(stg.read_bytes())`（**落盘字节**，跨平台）+ F9 reformat 重写所有卡 `content_hash` → heal。**AGENTS §3 须指导 agent 用 `read_bytes` 算 `new_content_hash`**（Phase IV）+ `manifest_hash_stale` lint rule（卡存在 + manifest 有条目但 hash ≠ 磁盘）兜底。
- **证据**：vault `6a5e33d`（T8 heal drift=0）；M1 retro-fit 用 `encode`（LF）是漂移源头。
- **普适教训**：**跨平台 hash 口径须用落盘字节（`read_bytes`）而非内存字符串 `encode`**——`write_text` 的 newline 转换（Windows CRLF / Unix LF）使「内存字符串 hash」≠「磁盘字节 hash」。manifest 这类「记录磁盘态 hash」的字段，计算口径必须与磁盘字节一致。lint 的 manifest 校验若只查存在性不查 hash 相等，会放过漂移（潜伏债）——配 `manifest_hash_stale` rule 兜底。

### L12. _serialize_frontmatter round-trip 不保 frontmatter 后空行（M3·T7/T8）

- **阶段 / 功能**：Phase III · M3 · T7（F9 序列化器）+ T8（reformat）。
- **现象**：T8 reformat 后 9 卡 frontmatter 后空行被移除（5 卡唯一字节变化），轻微违反 brief「body 不变」。
- **根因**：`parse_card` 的 `body = "\n".join(lines[end+1:]).lstrip()`（compile.py:73）剥离 body 前导换行；`_serialize_frontmatter` 重写 `---\n{fm}\n---\n{body}` 不含 frontmatter 后空行 → round-trip 不保该空行。是 parse/serialize 的**固有性质**（lstrip + 重写），非 bug。
- **对策**：accept（cosmetic 空行，不影响 fm/body 内容）；保空行须改 parse_card（不 lstrip）或 serialize（加空行），破坏 round-trip 简洁 + canonical 化目标。入 backlog 标注无需修。
- **证据**：vault `6a5e33d`（T8 5 卡 -1 空行）。
- **普适教训**：**round-trip 序列化器的「不变集」须显式定义**——fm 字段值 round-trip（T7 测），但格式细节（frontmatter 后空行 / 缩进 / 引号风格）不在不变集（canonical 化刻意统一）。设计 serialize 时明确「保什么（值）、不保什么（格式）」，避免 reformat 意外移除被当 bug。

### L13. CRLF hash 在新函数复发（L11 延续）+ brief 判据 bug 由 TDD 首跑兜底（M2·T4/T5）

> ⚠️ superseded by L24（2026-07-27 BL-26）：本条「落盘字节」口径升级为「归一化行尾后字节」——Windows 行尾不稳定下落盘字节 hash 跟着行尾变致误报。

- **阶段 / 功能**：Phase III · M2 · T4（body 重建 `_regen_topic_body`）+ T5（成员反查 + 共享函数 `_regen_topics_two_zones`）。
- **现象**：① T5 `_regen_topics_two_zones` 用 `hashlib.sha256(new_text.encode("utf-8"))`(LF) 算 hash（L11 复发），reviewer 抓（compile.py 其他 5 处 content_hash 全用 `read_bytes`，T5 是唯一例外）；② T4 brief 的 `_strip_trailing_static_section` 判据（末 `## ` 节含静态 `[[]]` 链接才剥）有 bug——fixture 把 zone②标题与 DV 围栏块拼同 part，`dv.start()` 落 zone②标题后，标题节不含静态链接→判据不成立→不剥→旧 zone①残留，TDD **首跑 GREEN 1 FAIL** 定位。
- **根因**：① **L11 教训未主动扩散到新写代码**——新写算磁盘态 hash 的函数默认 `encode`，忘了 `read_bytes`（L11 当时只修了 retro-fit/reformat 脚本 + AGENTS 口径，没立成编码规范）；② **brief 不是绝对真理**——plan agent 写的判据（`_strip_trailing_static_section`）可能有边界 bug（zone②标题落 head 的边角），静态审 plan 难发现。
- **对策**：① T5 fix 改 `card.read_bytes()`（L11 标准应用）；② T4 fix 改「剥首个 `## ` 行起全部」（intro 按 SCHEMA §6.4 无 `## `，不伤 intro）；③ **L11 立成编码规范**：所有算「磁盘态 content_hash」的函数第一反应 `read_bytes`（落盘字节），不用 `encode`（内存字符串）；④ **brief 判据须 TDD 首跑验证**——RED→GREEN 首跑 FAIL 是验证 brief 边界的机制。
- **证据**：M2 T4 commit `31ccaee`（brief bug 修复）+ T5 commit `229ebe1`（CRLF read_bytes fix）；T4 首跑 FAIL 是发现 brief bug 的关键（静态审 + Self-Review 未抓）。
- **普适教训**：① **跨 Task 踩坑教训须主动扩散到新写代码**——不要等 reviewer 抓复发，L11 这类「hash 口径」教训应沉淀为编码规范（新写 hash 函数默认 read_bytes），而非逐次事后修；② **brief（plan agent 产出）非绝对真理**——判据/边界可能有 bug，TDD RED→GREEN **首跑 FAIL** 是验证 brief 的机制（T4 首跑定位 `_strip` bug，是 TDD 价值的真体现，非假绿）；reviewer（独立核 diff）+ TDD（首跑验证 brief）双重兜底 brief bug。

### L14. plan 内部不一致 + 规格枚举缺口由 TDD/模块级 review 双重抓（M4）

- **阶段 / 功能**：Phase III · M4（F3 archive / F6 rename / F7 recover）。
- **现象**：M4 实施中 pytest 自验 + 模块级 review 抓到 3 类 plan 缺陷：
  ① **plan 测试 ↔ 实现返回结构不一致**——T8 `archive_cards` dry-run plan 实现返回 `{"candidates":[...]}`，但 T7 测试断言 `result["archived"]==[]`（KeyError）。TDD RED→GREEN 首跑抓。
  ② **plan 测试 fixture 默认值掩盖设计**——T9 `test_rename_updates_index` fixture `_fm("old-slug")` 让 title==slug；rename 不改 title（设计正确：title 人为、slug 是 id）→ INDEX 含 "old-slug"，与断言冲突。TDD 首跑抓。
  ③ **plan 规格枚举不全**——T9 rename plan 只评估修复 `[[old|display]]`，漏 `[[old#heading]]`（块引用双链，lint `_link_target` 用 `split("#")` 认可此语法）。模块级 review 抓（Y1）。
- **根因**：① plan agent 写测试与实现时返回结构未对齐；② fixture 默认（`_fm` slug 作 title）与设计假设（title≠slug）冲突，掩盖 rename 不改 title 的设计；③ 规格的「双链形态」枚举不完整（只想到 `[[x]]`/`[[x|d]]`，漏 `[[x#h]]`），未对照解析层穷举。
- **对策**：① plan 内部测试断言 ↔ 实现返回结构须对齐（plan agent 自检）；② 测试 fixture 关键字段（title≠slug 等）显式设不同值，避免默认掩盖设计；③ 规格枚举语法形态集合时，对照解析层（lint `_link_target` 的 `split("#"|"|")`）穷举，防遗漏。
- **证据**：T8 `9d13fd7`（dry-run 返回加 `archived:[]`）；T9 `55595af`（fixture `title≠slug`）；Y1 `0640953`（rename `#heading` 正则 `[#|]`）。
- **普适教训**：**plan 不是绝对真理**（L13 延续）——TDD 首跑（RED→GREEN）验证 plan 内部一致性（测试↔实现），模块级 review 验证规格枚举完整性（语法形态穷举）。规格涉及「语法形态集合」（双链 / 路径 / 字段）须对照解析层穷举。**模块级 review**（用户 2026-07-14 反馈：模块完成后统一 review 非 task 级，省 token）既能发现跨 task 一致性 + 规格缺口，又避免 task 级 review 的重复开销——已沉淀为工作流 memory。

### L15. serialize↔parse 转义不对称 round-trip bug（Phase III 收尾 · minor 批量 #5 · F9 延伸）

- **阶段 / 功能**：Phase III 收尾 · minor 批量修复 #5（compile.py `_parse_scalar`，F9 序列化器延伸）。
- **现象**：triage 发现 `_serialize_frontmatter`（`_scalar_str`）把标量内部 `"` 转义为 `""`，但 `_parse_scalar` 只剥外层引号、**不还原 `""`→`"`** → 以引号开头的标量值（如 `title: '"quoted"'`）round-trip 损坏（`"quoted"` ↔ 序列化 `"""quoted"""` ↔ 解析回 `""quoted""`）。违反 `_serialize_frontmatter` docstring 自声明的 round-trip == fm 不变量。9 真卡 0 行含裸双引号故未触发，是潜伏 bug。
- **根因**：F9（M3）实现序列化器时只写了转义端（`_scalar_str` 的 `"`→`""`），parse 端的逆运算（`""`→`"`）漏了——**serialize/parse 这类互逆对的转义须双向对称**，单边实现 = 半个不变量。L12 已记录 round-trip「不变集」须显式定义，但当时只核「值保不保」未核「转义还原」。
- **对策**：`_parse_scalar` 双引号分支补 `inner.replace('""','"')`（与 `_scalar_str` 严格对称；单引号串 serialize 从不产生故不还原）。TDD RED（钉死 round-trip 不变量的失败测试）→ GREEN。
- **证据**：本次 minor 批量收尾；测试 `test_frontmatter_roundtrip_value_with_internal_quotes`，pytest 126 全绿。
- **普适教训**：**互逆对（serialize↔parse / encode↔decode / escape↔unescape）的转义规则必须双向对称实现**——写了 escape 端必须核对 unescape 端，否则 round-trip 不变量只剩一半。triage 潜伏 bug 时**对照函数自身 docstring 声明的不变量找缺口**（docstring 说「round-trip == fm」就钉个 round-trip 测试验证）。延续 L12「round-trip 不变集须显式定义」——不变量不只写在 docstring，**须有测试钉死**。

---

## 一、Phase II · 自动化（T5–T7）

### L1. 跨阶段产物交接的「闭环盲区」（manifest bootstrap）

- **阶段 / 功能**：Phase II · T5e（`lint.py` 结构层）↔ Phase I · T4（手工 ingest 验证门）。
- **现象**：Phase II 启动 `lint.py` 时，对 Phase I 手工产出的 8 张卡**全部报 `manifest_missing_entry`**；`compile.py --plan` 把 T4 的 4 篇 raw **全标 `to_compile`**（重复编译）→ M7 Gate 直接 fail。
- **根因**：Phase I 的 T4 用**手工流程绕过了 manifest**——manifest 要到 Phase II T5b 才生成，T4 的卡从未登记。design spec §10 路线图 step4→step5「验证顺手后」隐含了这个过渡，但**没写成显式步骤**：手工阶段产物如何接入自动化阶段的工具链，是空白。
- **对策**：① Phase II 启动第一步强制 `compile.py --sync` 把 8 卡注册进 manifest（`origin=manual, raw_hashes={}`）；② 在 T5e Gate 补 **F3 端到端**验收——`lint.py` 对 8 卡 + **真实 manifest** 跑通，manifest↔lint 闭环（hash 双向同步 / orphan / broken_link / missing/dangling entry）全可判。**spec §10 step4→step5 已显式化此过渡（v1.4）**。
- **证据**：`vault:c970dbc`（feat 5e + L4 manifest bootstrap + F3 端到端）、`产品:362fa82`（plan T5e Gate 落实 F3 + L4）、`docs/prompts/phase-ii-kickoff.md`「启动第一步」。
- **普适教训**：**当一个阶段用「绕过工具链的手工流程」产出物，下一阶段工具链接管时，必须显式补一个 bootstrap / 导入步骤把旧产物纳入**，否则工具链的完整性校验会误报，且最容易在最关键的验收 Gate 上爆雷。spec/plan 应把「阶段过渡」写成显式步骤，不能藏在隐含语义里。
  - *观测类 Gate 方法论*：L1 爆雷的 M7 是观测类 Gate——验收 LLM 产物、无法脚本回归，必须固定「黄金查询集 + 可机械核旁证」（hash 清单 / 路径可达 / git diff），否则「通过」流于主观、不可复现。

### L2. 「单数概念名 ↔ 复数目录名」映射陷阱（`_TYPE_DIRS`）

- **阶段 / 功能**：Phase II · T5b（`compile.py` plan/sync）→ T5c（`regen_index`）。
- **现象**：`compile.py` 初版扫 wiki 卡时**返回 0 张**，真实 vault 里的卡全失效，测试对真实数据全挂。
- **根因**：design spec §5.2 的 type 表里，type 名是**单数**（`concept` / `entity` / …），落盘目录是**复数**（`concepts/` / `entities/` / …）。初版代码想当然用单数 type 当目录名去找卡，自然扫不到。spec 表格「两列」都是真相，但代码只读了一列。
- **对策**：引入显式 `_TYPE_DIRS` 单复数映射表作唯一真相，扫卡/落盘都查它。**spec §5.2 已显式化「须维护单复数映射表」要求（v1.4）**。
- **证据**：`vault:d8fcdec`（fix 5b：`_TYPE_DIRS` 单数→复数目录，SCHEMA §2，修真实 vault 0 卡失效）、`vault:bfb4d8f`（连带修 5c 过时 NOTE：`_iter_wiki_cards` 已改复数）。
- **普适教训**：**设计文档里同一对象若有两个不同名字（概念名 `type` ↔ 物理名 目录），代码里必须用一张显式映射表作唯一真相，不能想当然推导**。读 spec 表格要同时看「两列」并把映射关系落到代码常量。这类 bug 的特征：单测全绿（用例 fixture 常自洽）、真实数据全挂——**真实数据必须进测试夹具**。

### L3. 变量语义混淆：`adapter_version` 用 `card_type` 而非 `raw_type`

- **阶段 / 功能**：Phase II · T5d（`commit_session` 原子提交）→ final whole-branch review（opus）发现 Critical。
- **现象**：M5 增量跳过在 `--commit` 路径**失灵**——已 commit 的卡下次 `--plan` 仍被标 `to_compile`。
- **根因**：`adapter_version` = `adapters/<type>.md` 内容 sha256，这里的 `<type>` 是 **raw type**（adapter 按 raw 维度组织，design §4.3 数据流 `raw/<type>/<id>.md` → adapter）。`commit_session` 记 manifest 时却用 **card type**（卡目录名）派生，去 `adapters/<card_type>.md` 找 adapter（找不到或找错）。于是 manifest 记的 `adapter_version` 与 `plan_compile` 算的永远对不上 → 跳过判定恒为假 → 无限重编。
- **对策**：`commit_session` 统一用 `raw_type`（从 raw 路径派生，与 `plan_compile.rtype` 一致）；新增 **commit→plan 往返测试**（commit 后再 plan，断言被跳过；修前 fail / 修后 pass）。
- **证据**：`vault:21d64de`（fix T5 final review：commit `adapter_version` 用 `raw_type` + manifest 最后写 + broken_link 围栏块 + 死代码清理）、plan Phase II 验收记录（`产品:61df336` 内嵌）。
- **普适教训**：**一个系统里同一对象在不同层有不同 type（raw 层 vs 卡片层），跨层引用（adapter → type）必须显式选定正确的层并注释说明**；两个变量都含 `type` 字样就易混。增量编译这类「跨函数 / 跨阶段一致性」逻辑，光靠单点单测不够，**必须有「往返测试」兜底**（A 操作后 B 操作，断言 A 的产物被 B 正确识别）。

### L4. 正则未区分「围栏块内外」（Dataview 链接假象）

- **阶段 / 功能**：Phase II · T5e（`lint.py` 的 `orphan` 与 `broken_link` 规则）。
- **现象**：① `orphan` 规则把 Dataview 查询块里的链接当成真实入链，让本该报孤儿的卡「假达标」；② `broken_link` 反向踩坑——围栏块内的链接被当断链误报。**同一类问题在两个 rule 上踩了两次**。
- **根因**：基于正则的链接提取没有先排除 ` ```dataview ``` ` 围栏块，把代码块字面量当语义链接。SCHEMA §10.2 早已把「Dataview 块不计入入链」写成规则，但**规则停在文档、没在代码强制**。
- **对策**：`lint.py` 引入 `_FENCED_RE` 先剥围栏块再提取链接。
- **证据**：`vault:87e09e6`（fix 5e：orphan 入链计数排除 Dataview 围栏块，SCHEMA §10.2）、`vault:21d64de`（fix：`broken_link` 围栏块，第二次踩同类）。
- **普适教训**：**解析结构化 Markdown 时，「围栏代码块内的内容是字面量、不是语义」是高频坑**。任何基于正则的链接 / 标签 / frontmatter 提取，都必须先排除围栏块。更一般地：**文档里写定的规则（如「X 不计入 Y」）必须在代码里强制实现，否则 lint 自己就会违反自己引用的规则**——同类问题重复踩，说明第一次修完没回头扫「同根因的其他 rule」。

### L5. 基础设施产物未提前 gitignore

- **阶段 / 功能**：Phase II · T5（pytest 测试基础设施）+ T6（Obsidian 挂载）。
- **现象**：working tree 反复被工具产物污染（`__pycache__/`、`.pytest_cache/`、`.obsidian/`），被迫分多次补 `.gitignore` commit，制造噪音历史。
- **根因**：引入新工具链（pytest / Obsidian）时，**没在第一时间把它的产物目录加进 `.gitignore`**，而是等污染了 working tree 再补。T0 骨架阶段写 `.gitignore` 时，T5 的 pytest、T6 的 Obsidian 都已在路线图上，本可预判。
- **对策**：分三次补 gitignore；教训沉淀为「引入工具链第一步即写 gitignore」。
- **证据**：`vault:09dbd0b`（忽略 `__pycache__` + `.pytest_cache`）、`vault:6d571ff`（忽略 `.obsidian/`）。
- **普适教训**：**引入新工具链的第一步就该把它的产物目录写进 `.gitignore`**，而非等污染再补——尤其当该工具链已在路线图上时，骨架阶段的 `.gitignore` 就该预判。小而高频，但每次都是一条本可避免的噪音 commit。

---

## 二、Phase I · 手工可用（T0–T4）+ 规划期

> Phase I 实施期（vault `b808055`→`c5c2eda`）无 `fix` commit，整体较顺；本阶段踩坑主要集中在**规划期**（实施计划对抗审查发现），已在动手前修正，未进 vault 历史。

### L6. cwd 语境不一致（spec §4.4 vs 实际 repo 根）

- **阶段 / 功能**：Phase I · T0（双仓 git init）+ 规划期（实施计划对抗审查）。
- **现象**：design spec §4.4 原文 `cd my-llm-wiki && git init` 假设命令「从父目录起」执行；但 Claude Code 实际 cwd 就是产品 repo 根（`my-llm-wiki/`）。照 spec 原文跑会 init 错位置或找不到目录。
- **根因**：设计稿写 init 命令时默认「从父目录起」，但实际执行 cwd 是 repo 根。两套 cwd 假设未对齐，且 spec 未显式标注命令的 cwd 前提。
- **对策**：实施计划全局约束统一「所有命令假设 cwd = 产品 repo 根」，vault 操作一律用 `git -C vault`（不 `cd`）；spec §4.4 原文保留但在 plan 标注实际 cwd 语境。
- **证据**：plan 全局约束「平台 / cwd」+ 修订记录「`git -C` cwd 语境修正」（对抗审查 4🔴阻塞之一）。
- **普适教训**：**设计文档里的 shell 命令示例必须显式标注 cwd 假设**，且跨文档（spec / plan / README）的 cwd 语境要统一。优先用 `git -C <path>` / 绝对路径替代 `cd`，从根上消除「当前在哪个目录」的歧义——`cd` 的副作用在多步命令 / subagent 场景下是隐性 bug 源。

### L7. TDD 子任务「先用后定义」（regen_index 顺序）

- **阶段 / 功能**：Phase II · T5 规划期（子任务拆分）—— 对抗审查发现，动手前修正。
- **现象**：原计划 T5 子任务序里，`commit_session`（5d）调用 `regen_index`，但 `regen_index` 要到 5c 才定义——若按原序实施，5d 会引用尚未存在的函数。
- **根因**：拆 TDD 子任务时只看「功能边界」，没画函数依赖图，被调函数的定义排在了调用者之后。
- **对策**：子任务序调整为 5a→5b→5c→5d→5e→5f——`regen_index` 在 5c 创建供 5d 调用；`build_link_index` / `sync_manifest` 在 5b 创建供 5e lint 复用；`main()` 在 5f 调 5a–5e 已测函数。共享接口块显式标注「X 在子任务 i 创建、供子任务 j 复用」。
- **证据**：plan 修订记录「T5 子任务序调为 5a→5b→5c→5d→5e→5f（regen_index 前移避免先用后定义）」（对抗审查 4🔴阻塞之一）。
- **普适教训**：**TDD / 依赖序任务拆分时，被调函数的定义必须先于调用者**。拆分时画一张函数依赖图排子任务序，防「先用后定义」。共享接口契约要标明每个函数的「创建子任务」与「复用子任务」，让执行者一眼看到依赖方向。

### L8. 测试基础设施缺硬约定（pytest dev 依赖 / 落点 / import）

- **阶段 / 功能**：Phase II · T5 规划期 —— 对抗审查发现，动手前修正。
- **现象**：原计划 T5 只说「TDD pytest」，但没写清：pytest 是 runtime 还是 dev 依赖？测试文件落哪（产品 repo `tests/` 还是 `vault/.scripts/`）？怎么 import 被测模块？留模糊的话，多个 subagent 实施时会各自为政。
- **根因**：TDD 计划只锁了「测什么」，没锁「测试怎么跑」——后者是硬契约，模糊会导致落点 / 依赖性质 / import 方式的碎片化。
- **对策**：plan 补「测试基础设施约定」块——pytest = **dev 依赖**（与 runtime 零依赖不冲突）；测试落 `vault/.scripts/test_<mod>.py`（与被测同目录，**不建**根 `tests/`）；`from compile import ...` 同目录直 import；fixture 用 pytest 内建 `tmp_path`。
- **证据**：plan T5「测试基础设施约定」块 + 修订记录「测试基础设施约定补齐（pytest=dev 依赖 + fixture 落点）」（对抗审查 4🔴阻塞之一）。
- **普适教训**：**TDD 计划要先写「测试怎么跑」（runner / 依赖性质 / 落点 / import 方式 / fixture 约定）为硬契约，再写「测什么」**。「零依赖 runtime + dev-only pytest」这类组合尤其要显式声明，否则「零依赖」与「要 pytest」看似矛盾。
  - *对抗审查方法论*：本阶段 L6–L8 全部由对抗审查发现。**审查 / 评审产出的 finding 也要逐条对照真相源（spec / 任务规范）核查、有理有据地驳回，而非照单全收**——本计划二次核对驳回 18 条中的 8 条（含 G3 `--commit` 重算校验：plan 已分「成功路径原子 vs 损坏检测延期」两语义），盲目实现被驳回项 = 越界 + 浪费。记录「驳回理由」与「接受理由」同等重要。

---

## 三、复盘范围与方法

- **覆盖阶段**：Phase I（T0 双仓 git / T1 SCHEMA / T2 AGENTS / T3 骨架 / T4 手工 ingest + domain 词表）+ Phase II（T5a–5f compile.py+lint.py / T6 Obsidian / T7 终验）。Phase III（backlog F1+）尚未实施；其敲定的「topic 三区结构」已落 spec v1.4 §5.5，模板与 lint 规则待 F1 实施跟进。
- **证据来源**：① vault repo git log（21 commits，`b808055` 初始化 → `0dff36e` 清理 21 minor）；② 产品 repo git log（8 commits，docs/plan/spec 演进）；③ `docs/superpowers/plans/2026-07-12-implementation-plan.md` 修订记录（两轮对抗审查 + 阶段视图）；④ `docs/superpowers/specs/2026-07-13-phase-iii-backlog.md`（F1 规格）；⑤ `docs/prompts/phase-ii-kickoff.md`（启动第一步）；⑥ design spec v1.4 + SCHEMA.md 章节核对。
- **结论时效**：本文结论反映 spec v1.4 + Phase II 验收 PASS（`产品:61df336` / `产品:7b6728b`）时的状态。spec v1.4 已收口 L1/L2 相关的对齐缺口（§10 阶段过渡、§5.2 单复数映射）；Phase III F1 实施后，L1/L4 应回头复核「三区结构 lint 规则」是否引入新坑。

---

*文档结束。新增踩坑按 L<n> 追加到对应阶段段（Phase II 在上 / Phase I 在下）；每条保持六字段结构。*
