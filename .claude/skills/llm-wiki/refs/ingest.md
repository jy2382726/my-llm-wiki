# ingest：吃新/改源（四段编译）

目标 vault `<vault>`。cwd=repo 根。

## MinerU token 配置（.env）

PDF/图片走 MinerU 精准解析（需 token）。配法（任一）：
- **Skill .env**（推荐）：复制 `.claude/skills/llm-wiki/.env.example` 为 `.claude/skills/llm-wiki/.env`，填 `MINERU_API_KEY=<token>`。ingest_front 启动自动读（shell env 优先——已 export 的同名变量不被覆盖）。
- **shell env**：`export MINERU_API_KEY=<token>`（重启 Claude Code 才继承 session）。
- **缺 token**：PDF/图片分支整支跳过 + 提示（Office/文本/md 分支不受影响）。

token 从 mineru.net → 头像 → API 管理 → 创建（精准解析，免费，每天 1000 页）。模型可选 `vlm`（默认）/ `pipeline`（`MINERU_MODEL` env）。

1. 接 raw：
   - **文件/文件夹**：`python .claude/skills/llm-wiki/engine/ingest_front.py <input> <vault>` 归一化（Office/文本→markitdown、PDF/图片→MinerU 在线[可关]、md→拷）→ 产 `<vault>/.ingest-in/<stem>.md` + `.ingest-in/<stem>.images/`（有图时）+ `_index.json`（每条含 `images_count`）；agent 读清单 → type 识别（6 选 1，SCHEMA §2.5，分不清落 doc）→ 按 `protocol/adapters/<type>.md` 去 chrome + 提元数据 → **B2 混合布局写 raw**（对齐飞书 SOP「raw 留图保真」）：
     - **`images_count > 0`**：Write `<vault>/raw/<type>/<id>/<标题>.md`（B2 目录式，**文件名=文档标题**——取值链 frontmatter `title` → 首个 h1 → 目录名，空格→`_`、Windows 非法字符→`_`、全角冒号保留、>80 截断、保留设备名追加 `_`；三级全空才保留 `index.md`（lint `raw_index_filename` 点名）；图链暂带 `<stem>.images/` 前缀原样拷过）→ 调 `python .claude/skills/llm-wiki/engine/ingest_front.py --place-raw-images <vault> <stem> <type> <id>`（**注意 `<stem>` ≠ `<id>`**：`<stem>` = `.ingest-in/<stem>.md` 的 stem，即原文件名 `f.stem`，**含空格/中文/()** 等特殊字符原样；`<id>` = agent 起的 raw slug（`[a-z0-9-]`）。helper 靠 `<stem>` 定位 `.ingest-in/<stem>.images/` 图源目录，传错（如传成 slug）→ 找不到目录 → 静默 no-op、图断）把 `.ingest-in/<stem>.images/` 的图落到 `raw/<type>/<id>/images/` 并把该 md 图链规整成裸 `images/<file>`（同目录相对引用天然成立）。
     - **`images_count == 0`**：Write `<vault>/raw/<type>/<id>.md`（扁平），**不调** helper。
     - **orphan 图（MinerU 提取但 md 未引用）是预期**：MinerU 对 PDF 表格做双轨——原图存 `images/`、内容转 HTML `<table>` 文本入 md，故 md 不回引这类表格原图（文本表格利于 RAG 全文检索 + LLM 摘要，优于图片表格）。`--place-raw-images` 全量落盘含 orphan（保留作人类查阅源证据）。agent 不必把表格型 orphan 当漏引用排查；仅当 orphan 明显是含独立信息的图（纯截图/流程图，md 无等价文本）才需关注。
     - raw 的 frontmatter tags 由 commit/`--sync-raw-tags` 机械生成（形态分档路径轴 + source 卡投影语义轴），落盘时不写 tags 键。
   - **URL**：agent 调 `mcp__web-reader__webReader(url)` → 按 `adapters/web.md` 清洗 → Write `raw/web/<id>.md`。
   - **飞书型批量带图 md**（源已是 md + 配套 `images/`，如飞书文档库/博客合集）：绕主管道，走 `python .claude/skills/llm-wiki/engine/ingest_front.py --normalize-md <src_dir> <dest_dir>`（行级删 chrome 键 + images 全量拷 + 缺 h1 报告、目标侧文件名=标题（同取值链；源侧 `index.md` 系飞书导出格式不改）；`--strip-keys` 默认 `html_blocks,images`）。批量循环拼路径**一律正斜杠** `"$DEST/$name"`，**禁用反斜杠** `"$DEST\\$name"`——命令经工具调用 JSON 编码层（`\\` 解码成 `\`）再经 bash 双引号转义（`\$` = 转义的 `$`，变量不展开、反斜杠被消耗）两层解释后，N 次循环会**静默**写进同一个字面量 `$name` 目录（index.md 相互覆盖、images 混堆，零报错；正斜杠 Git Bash 与 Python pathlib 均原生支持）。
   - **编排成本**：type 识别每份约 1 次 LLM 调用（N 份 ≈ N 次，是本方案主要 token 开销）；超 `compile_batch_limit`（默认 10）分批 commit。归一化（ingest_front）本身是确定性管道，不烧 LLM token。
   - **`.ingest-in/_index.json` 是瞬态 agent 决策清单，不进 manifest**（与 manifest 的 raw_hashes / adapter_version 严格分层；manifest 只记编卡产物，归一化行尾后字节口径）。
   - compile 读 raw rglob → 卡 sources/origin/raw_hashes 自动跟实际路径（B2 目录式记 `raw/<type>/<id>/<标题>.md`，扁平记 `raw/<type>/<id>.md`，新旧条目 compile 自动同步）。
   - 落 raw 后清理 `.ingest-in/` 对应暂存（agent 编排责任）。
2. `python .claude/skills/llm-wiki/engine/compile.py --plan <vault>` → 算 sha256+adapter_version（映射，按各 raw 的 type 取项比对），输出待编译清单（未变跳过；alias 冲突前置；batch/journal 残留检测）。
3. **按 `protocol/AGENTS.md` 四段 ② 编卡**：写 1 主卡 + 更新 5-15 关联卡到 `<vault>/.staging/<slug>.md`；写完主卡 staging 后必跑 `compile.py --find-related <slug> <vault>` 出候选清单；关联卡反链用 `--append-related <sid> <link-slug> <to-slug>... <vault>`（**参数方向勿传反**：`<link-slug>` = **被追加的链接文本**——通常是本批新卡 slug；`<to-slug>...` = **接收链接的被改卡**清单，engine 遍历 to-slugs 往其 `## 相关` 追加 `[[link-slug]]`；传反时新卡不在 wiki/ 报 `缺卡` 被守卫拦住、零副作用。同批新卡仅在 staging、未进 wiki/，不能作 to-slug——**须先 `--commit` 主卡批**，再补既有卡反链、二次 commit 收尾，session 可跨 batch）——目标卡已有 staging（多实体共享提及卡必经，含历史残留）时命令**自动并入**（直接改既有 staging 追加行 + journal updated，汇总行报 `staging 并入 N` / result key `merged_staging`），无需手工处置；出口五类：正常追加 / `staging 并入 N`（`merged_staging`）/ `幂等跳过 N`（已含该链——转义管道与锚点形态也算、围栏内字面量不算）/ `冲突 N`（乐观锁失配或须先 `--sync`）/ `缺卡 N`；每写/改一张卡调 `compile.py --journal-append <sid> <card> <action> <vault> [--raw <p>] [--tokens <n>] [--model <m>]`（hash 由 engine 算）；confidence 按 AGENTS §4。
4. `python .claude/skills/llm-wiki/engine/compile.py --commit <sid> <vault>` → 原子落盘 + 更新 manifest/INDEX/log + 清空 journal。提交卡写当前 protocol_version。
5. **commit 后补语义轴盖章（幂等，两触发形态）**：本批**新落了 raw**（commit 内盖章时语义轴投影只看 manifest，新 source 卡彼时仍在 staging）**或改动了既有 source 卡的 tags**（含词表治理，SCHEMA §3 既有约定）→ `python .claude/skills/llm-wiki/engine/compile.py --sync-raw-tags <vault>` 把 raw 语义轴对齐到 source 卡现值 → 复验 `lint.py <vault>` **0 finding** 作批次收尾。无此两形态的批次可跳过本步。

## 批次收尾：git 提交与证据呈报

引擎 `--commit` 后**立即对 vault 独立 git 仓提交**（引擎提交 ≠ git 提交，不积压工作区；cwd 保持 repo 根、用 `git -C <vault>` 不 cd 进 vault）：

    git -C <vault> add -A
    git -C <vault> commit -m "ingest: <批次简述>（raw N + 卡 N + 反链 N；lint 0）"

随后向用户**呈报实际捕获值、禁模板占位**（这是批次可核验的唯一形态）：

- raw 卡：完整真实路径 + 盖章后的语义 tag 轴（不止于 `raw/<type>/<id>.md` 模板）；
- 卡：source 主卡 slug、confidence 取值与判据；append-related 实改的既有卡清单（slug + 五出口计数：正常追加 / staging 并入 / 幂等跳过 / 冲突 / 缺卡）；
- 复验：lint 实际输出（0 finding）、复跑 `--plan` 清单为空；
- 提交：本批 session id；git 提交后呈报短哈希与变更文件数（取自 `git -C <vault> show --stat`）。

## 协议变更后的重编

改了 `protocol/` 后，`lint <vault>` 的 `protocol_stale` 列出落后卡 → 对这些卡重跑 ingest（plan 会因 protocol 变 → adapter/内容判定而标 to_compile，或手动重写 staging + commit）→ 提交后其 protocol_version 刷新、掉出清单。
