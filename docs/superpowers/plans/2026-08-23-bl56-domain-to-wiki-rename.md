# BL-56 前缀改名（domain/ → wiki/）实施 Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 两 vault 全部 wiki 卡 tag 根前缀 `domain/` 改名 `wiki/`（含 topic 卡改名、双链、config 值、协议文本、tests），全程协议原生路径收敛，验收 lint 双 0。

**Architecture:** 纯机械迁移、engine **零改动**。编排核心 = `rename`（11+3 张 topic，重写 wiki 双链）→ `cp` 全卡入 staging → 外科手术 sed（仅 `domain/`→`wiki/`，**不动 `domain-*` aliases 历史名**）→ `--journal-append updated` × N（staging 缓冲满足 journal 对 staging 的硬要求）→ 单次 `--commit`（F5 校验 + updated 自动 bump + F4 zone 重生 + INDEX/log/manifest 收敛）。

**Tech Stack:** bash（路径一律正斜杠）+ 既有 engine CLI；pytest 基线 282 passed + 5 skipped 不变。

**Spec:** [2026-08-21-bl54-55-raw-tag-namespace-design.md §4](../specs/2026-08-21-bl54-55-raw-tag-namespace-design.md)（本 plan 含对 spec §4 编排的两处已验证修正，见「关键机制事实」）。

## Global Constraints

- **sed 模式仅一条**：`s|domain/|wiki/|g`。**禁止**任何 `domain-` 模式（`domain-ai-rag` 是 rename 写入 aliases 的历史名，误伤会产生与 id 重复的 alias）。
- **已知保护对象（审查 C1 实测）**：`code-secret-garden-openclaw-feishu-integration.md:22` 正文含 OpenClaw channels 配置键 `enabled/domain/dmPolicy`——该卡**禁用 blanket sed**，单独用 tags 行锚定模式处理（Task 3 Step 3）。
- **shell 变量不跨 Bash 调用持久**：`ENG=`/`SID=` 只在定义它的那次调用内有效——每个代码块自带定义（或单块内完成）。
- engine 命令失败闸：`--commit` **恒 rc=0**（suspect 不影响退出码）——须目测输出核对 `committed==N 且 suspect/skipped==0`；rename 循环逐张 `|| exit 1`。
- engine 调用形态：`python .claude/skills/llm-wiki/engine/compile.py <flag>… vault`（cwd=repo 根；vault 位置参数尾置）。
- pytest 命令：`.venv/Scripts/python.exe -m pytest -q`（cwd=repo 根）。
- vault / vault-test 是独立 git 仓库：各自 commit；产品 repo 最后统一 commit 协议+tests+登记册。
- 本批**不做** SCHEMA §3 双根 charter（那是 BL-54/55 批）；本批协议改动仅限 domain→wiki 字面替换。
- `updated` bump **不需要手工 sed**：commit 的 F5 逻辑（`_has_substantive_change` 含 tags 字段比对）检测到实质变更自动 bump（spec §4 步 1 的「sed 同时 bump」据此修正）。
- log.md 历史行不动；INDEX 由 rename/commit 自动重生，不手工编辑。
- **Git Bash `sed -i` 剥 CR（2026-08-23 执行期发现，用户裁定接受并记录）**：CRLF 正本经 staging sed 后落盘变 LF——hash 归一口径（BL-26/L24：CRLF 与 LF 同 hash）+ vault `.gitattributes eol=lf` 吸收（git diff 零行尾噪声），验收零影响，实质向仓声明标准收敛；主 vault 46/248 张，vault-test Task 4 同型照跑。

## 关键机制事实（已读 engine 源码验证，执行者不必重读）

1. `--journal-append <sid> <card> updated <vault>` **要求 `.staging/<card>.md` 存在**（compile.py:1091 raise FileNotFoundError），hash 算的是 staging 卡——所以必须 cp→sed staging，而非 sed wiki。
2. `--commit` 的 F5 校验 staging hash == journal hash（:1375-1377）；`os.replace(staging→wiki)`（:1415）；实质变更自动 `_bump_updated_inplace`（:1403-1405）；F4 自动重生 topic 两区并同步 manifest hash（:1457-1459）——**refresh-topics 不需单独跑**。
3. `--rename <old> <new> <vault>` 只重写 **wiki** 卡内的 `[[old]]` 双链（:1666-1676，`_iter_wiki_cards` 不含 staging）——所以 **rename 必须在 cp staging 之前**，staging 副本才携带已重写双链。
4. `--rename` 自带 manifest 迁移 + content_hash 重算（:1682-1690）+ 旧 slug 入 aliases。
5. `--migrate-protocol-version <vault> --force` 刷 manifest protocol_version（落后条目）。

---

### Task 1: 前置盘点——sed 误伤面验证

**Files:** 无修改（只读盘点）。

- [ ] **Step 1: 枚举两 vault 全部 domain 形态**

```bash
grep -rho "domain[a-z0-9/-]*" vault/wiki vault-test/wiki --include="*.md" | sort | uniq -c | sort -rn | head -40
```

预期形态仅三类：`domain/ai/...` 等 tag 串（tags/tag-of/标题）、`domain-ai-...` topic slug（双链与文件名）、少量正文 prose 引用。

- [ ] **Step 2: 误伤面逐行审计（不做任何 `-v domain/` 过滤——预检目的就是看见每一行）**

```bash
# 非已知语境（frontmatter tags / tag-of / topic 标题）之外的 domain/ 正文行——逐行人审
grep -rn "domain/" vault/wiki --include="*.md" \
  | grep -v "tags: \[" | grep -v "tag-of:" | grep -v "title: 主题：" | grep -v "主题：domain/"
grep -rn "domain/" vault-test/wiki --include="*.md" \
  | grep -v "tags: \[" | grep -v "tag-of:" | grep -v "title: 主题：" | grep -v "主题：domain/"
```

预期（2026-08-23 实测基线；**同日执行期勘误**——原「主 vault 恰 1 行 / vault-test 3 行」系作者枚举语境类不全、漏 topics 枢纽页自引用三类，实测 T1 已停批呈裁、用户拍板按本勘误基线放行）：主 vault **35 行** = 1 行保护对象 `code-secret-garden-openclaw-feishu-integration.md:22` 的 `enabled/domain/dmPolicy`（OpenClaw channels 配置键，**保护对象**，Task 3 Step 3 单独处理）+ **34 行 topics 枢纽页 tag 自引用**（11 `summary:` + 11 dataview `FROM #domain/…` + 11 一句话简介 + 1 related 描述——tag 体系引用，替换是**预期行为**非误伤；`FROM #domain/…` 不随改名替换则改名后查询的是死 tag）；vault-test **12 行** = 3 行 `— domain/ai/rag 主题枢纽` 类 prose + 9 行 topics 同类自引用。topics 目录与保护对象之外的任何行 → 停，逐行裁定后更新本 plan 再继续。

- [ ] **Step 3: 确认 vault 内容干净 + 无残留（porcelain 幻影 M 是常态——以内容 diff 为准）**

```bash
git -C vault diff --quiet && echo "vault 内容干净" ; git -C vault-test diff --quiet && echo "vault-test 内容干净"
find vault/.staging vault-test/.staging -name "*.md" 2>/dev/null      # 预期无输出
find vault/.session vault-test/.session -type f -size +0c 2>/dev/null # 预期无输出（历史空 journal st_size=0 是常态，engine 只认非空）
```

预期：两 vault 内容 diff 为空（porcelain 显示 M 但 diff 为空 = stat-dirty 幻影，放行）；staging 无 .md；session 无非空 journal。

---

### Task 2: tests sweep + 产品 repo 提交

**Files:** Modify: `tests/test_compile.py`、`tests/test_lint.py`（仅此两个 .py 含 domain，共 134 处）。

- [ ] **Step 1: 预检 tests 中 domain- 形态可安全替换**

```bash
grep -rn "domain-driven\|domain specific" tests/*.py | head
```

预期：零命中（fixtures 中 `domain-` 只作 topic slug 用，双模式替换自洽）。

- [ ] **Step 2: sweep（tests 内 tag 串与 slug 都要换，双模式安全）**

```bash
sed -i 's|domain/|wiki/|g; s|domain-|wiki-|g' tests/test_compile.py tests/test_lint.py
grep -n "domain" tests/test_compile.py tests/test_lint.py
```

预期：残留仅为 `domain_overrides` 键名相关行（test_compile.py 5 行——engine 键名保留，tests 同样保留）；无其他 domain 形态。

- [ ] **Step 3: 全量 pytest**

```bash
.venv/Scripts/python.exe -m pytest -q
```

预期：**282 passed + 5 skipped**（fixtures 内部自洽替换，行为等价）。

- [ ] **Step 4: 提交产品 repo**

```bash
git add tests/test_compile.py tests/test_lint.py
git commit -m "test(bl56): fixtures/断言 domain/→wiki/ 前缀 sweep（282 基线不变）"
```

---

### Task 3: 主 vault 迁移（rename → cp staging → sed → journal → commit）

**Files:** vault 内 248 卡 + 11 topic 改名 + manifest/INDEX/log（全部经 engine 命令收敛，不手工编辑 vault 文件——sed 仅作用于 `.staging/` 副本）。

- [ ] **Step 1: rename 11 张 topic 卡**

```bash
ENG=.claude/skills/llm-wiki/engine/compile.py; SID=20260823-bl56-rename
for t in domain-ai-agent domain-ai-deployment domain-ai-evaluation domain-ai-finetuning \
         domain-ai-foundations domain-ai-landscape domain-ai-llm domain-ai-multimodal \
         domain-ai-prompting domain-ai-rag domain-ai-training; do
  python $ENG --rename "$t" "wiki-${t#domain-}" vault || exit 1
done
```

断点续跑口径：rename 幂等——中断后重跑，已改名者报「不在 manifest」rc=1 良性跳过（循环 `|| exit 1` 会停在中断处，手工跳过已完成的继续即可）；staging/journal 半成品中断 → `--recover` 清理后从 Step 2 重做（cp/sed/journal 全可重放）。

预期输出 ×11：`改名 domain-ai-X → wiki-ai-X（旧 slug 入 aliases，全库双链已替换）。`

- [ ] **Step 2: 全卡 cp 入 staging（必须 Step 1 之后——副本携带已重写双链）**

```bash
mkdir -p vault/.staging
for f in vault/wiki/*/*.md; do cp "$f" "vault/.staging/$(basename "$f")"; done
ls vault/.staging | wc -l
```

预期：**248**（wiki 子目录一层全部卡；INDEX.md/log.md 在 wiki/ 根不匹配 `*/*.md`）。

- [ ] **Step 3: 外科手术 sed（唯一模式 + C1 保护对象单独处理）**

```bash
# ① blanket sed 排除 C1 保护卡（OpenClaw channels 配置键 enabled/domain/dmPolicy 在其正文）
for f in vault/.staging/*.md; do
  [ "$(basename "$f")" = "code-secret-garden-openclaw-feishu-integration.md" ] && continue
  sed -i 's|domain/|wiki/|g' "$f"
done
# ② 保护卡仅 tags 行锚定替换（frontmatter 第 7 行 tags: [domain/tooling/openclaw, domain/source/blog]）
sed -i 's|^\(tags: \[.*\)domain/|\1wiki/|g; s|^\(tags: \[.*\)domain/|\1wiki/|g' \
  vault/.staging/code-secret-garden-openclaw-feishu-integration.md
# ③ 残留核验
grep -l "domain" vault/.staging/*.md
grep -n "domain" vault/.staging/code-secret-garden-openclaw-feishu-integration.md
```

预期（**2026-08-23 执行期勘误，用户两轮裁定**——原「仅列 11 张」先改 12 后实测定稿 18：漏数 6 个与改名无关的既有裸 domain 串文件）：③第一命令列 **18 个文件** = 11 张 wiki-ai-* staging 卡（aliases 里 `domain-ai-X` 历史名）+ C1 保护卡 + 6 个既有裸串文件（easy-agent-18/31 的 `WebFetch(domain:…)` 权限语法 + vertical-domain-eval 等 4 卡的 slug/双链子串——sed 设计内不触碰）；**判定口径 = `grep -l "domain/" vault/.staging/*.md` 仅剩保护卡 1 个文件**（斜杠形态零残留即 sed 完整覆盖）。③第二命令仅命中 :22 的 `enabled/domain/dmPolicy` 行（**保护成功**）+ :7 tags 行已无 domain。逐份抽查：`grep -n "domain" vault/.staging/wiki-ai-rag.md` 只命中 aliases 行。

- [ ] **Step 4: journal × 248**

```bash
for f in vault/.staging/*.md; do
  s=$(basename "$f" .md)
  python $ENG --journal-append $SID "$s" updated vault || exit 1
done
```

预期：248 行 `journal append: <slug> (updated)`；任何 rc=1（staging 缺失）即停。

- [ ] **Step 5: 单次 commit 收敛**

```bash
python $ENG --commit $SID vault
```

预期（**人工核对——commit 恒 rc=0，suspect 不影响退出码**）：`committed 248 / suspect 0 / skipped 0`——任何不符立即停批排查；updated 全量 bump 为今日（声明代价）；F4 自动重生 11 张 topic 两区（zone② Dataview 的 `WHERE file.name != "wiki-ai-X"` 用新 slug 重生——rename 遗留的旧 slug 失配自愈）。

- [ ] **Step 6: 验收主 vault**

```bash
ENG=.claude/skills/llm-wiki/engine/compile.py
python .claude/skills/llm-wiki/engine/lint.py vault
python $ENG --plan vault
git -C vault diff | grep "^[+-]" | grep -v "^[+-][+-]" \
  | grep -v "domain/\|wiki/\|^[-+]updated:\|aliases\|content_hash\|protocol_version\|last_session" | head
```

预期：lint **0 finding**（含 manifest_hash_stale——commit 已收敛）；plan to_compile 0 / alias_conflicts 0；末条 diff 核验（**2026-08-23 执行期勘误**：工作区 diff 下 11 对 rename 呈「tracked 删侧全文 + untracked 增侧」，删侧正文行是 rename 固有形态**非残留**——git commit 期自动识别 rename 对（实测相似度 80–91%）；过滤正则另需放行 manifest JSON 的 `updated` 等值对行）——**非 rename 删侧的正文行残留即停**（对照 Step 3 保护对象：feishu-integration 卡 :22 应原样保留 `enabled/domain/dmPolicy`；236 张非 rename 卡应零正文变更）。

- [ ] **Step 7: vault git 提交**

```bash
git -C vault add -A
git -C vault commit -m "refactor(bl56): 卡 tag 根前缀 domain/→wiki/（248 卡 + 11 topic 改名，journal+commit 协议原生收敛）"
```

---

### Task 4: vault-test 同套迁移

**Files:** vault-test 内 27 卡 + 3 topic 改名（domain-ai-agent / domain-ai-rag / domain-ai-training）。

- [ ] **Step 1–5: 同 Task 3，替换路径与 topic 清单（ENG/SID 本块重定义——shell 变量不跨调用）**

```bash
ENG=.claude/skills/llm-wiki/engine/compile.py; SID=20260823-bl56-rename
for t in domain-ai-agent domain-ai-rag domain-ai-training; do
  python $ENG --rename "$t" "wiki-${t#domain-}" vault-test || exit 1
done
mkdir -p vault-test/.staging
for f in vault-test/wiki/*/*.md; do cp "$f" "vault-test/.staging/$(basename "$f")"; done
sed -i 's|domain/|wiki/|g' vault-test/.staging/*.md
grep -l "domain" vault-test/.staging/*.md || echo "零残留"
for f in vault-test/.staging/*.md; do
  python $ENG --journal-append $SID "$(basename "$f" .md)" updated vault-test || exit 1
done
python $ENG --commit $SID vault-test
```

预期：cp 计数 27；vault-test 无 C1 类保护对象（3 处 `— domain/ai/rag 主题枢纽` prose 是 tag 引用、替换为预期）；**残留核验口径（2026-08-23 勘误，同 Task 3 ③）**：`grep -l "domain/"` 应**零文件**（无保护卡）；裸串 `grep -l "domain"` 预期 ≥3 张 wiki-ai-* staging 卡（aliases 历史名）+ 既有裸串文件（若有，逐行核对与 tag 无关即放行），出现斜杠形态残留即停；commit committed 27 / suspect 0（人工核对）；lint vault-test 0 finding。

- [ ] **Step 6: vault-test git 提交**

```bash
git -C vault-test add -A && git -C vault-test commit -m "refactor(bl56): 同主 vault 前缀改名收敛（27 卡 + 3 topic）"
```

---

### Task 5: 协议文本 sweep + config 值 + force migrate

**Files:** Modify: `.claude/skills/llm-wiki/protocol/SCHEMA.md`、`.claude/skills/llm-wiki/protocol/AGENTS.md`（1 行）、`.claude/skills/llm-wiki/protocol/adapters/code.md`（3 处，审查 I5 补）、`.claude/skills/llm-wiki/templates/config.example`、`vault/config`、`vault-test/config`。

- [ ] **Step 1: SCHEMA sweep + 残留行手工复核**

```bash
sed -i 's|domain/|wiki/|g' .claude/skills/llm-wiki/protocol/SCHEMA.md
grep -n "domain" .claude/skills/llm-wiki/protocol/SCHEMA.md
```

预期残留（不含 `/` 的行，逐行 Edit）：「预设 domain 词表」类措辞行 → 改词；topic 示例块两处 slug（`id: domain-ai-rag` 与 Dataview `WHERE file.name != "domain-ai-rag"`）→ `wiki-ai-rag`；`domain_overrides` **键名保留不改**。处理后 `grep -n domain` 仅剩 domain_overrides 键名行。

- [ ] **Step 2: AGENTS 1 行 + adapters/code.md + config.example 示例值**

```bash
sed -i 's|domain/|wiki/|g' .claude/skills/llm-wiki/protocol/AGENTS.md
sed -i 's|domain/code/|wiki/code/|g' .claude/skills/llm-wiki/protocol/adapters/code.md
sed -i 's|"domain/ai/\*"|"wiki/ai/*"|' .claude/skills/llm-wiki/templates/config.example
```

AGENTS 预期改 1 行（L81 附近）；`domain_overrides` 键名行不动。自闭环复核：`grep -rn "docs/\|spec §\|BL-5[0-9]" .claude/skills/llm-wiki/protocol/ .claude/skills/llm-wiki/templates/` 预期零新增引用。

- [ ] **Step 3: 两 vault config 值（键名不动）**

对 `vault/config` 与 `vault-test/config` 中的 `"domain/ai/*": 60` 行 Edit 为 `"wiki/ai/*": 60`（若 vault-test 无 overrides 块则跳过）。

- [ ] **Step 4: 全量 pytest（协议变更复核）**

```bash
.venv/Scripts/python.exe -m pytest -q
```

预期：282 passed + 5 skipped。

- [ ] **Step 5: force migrate 两 vault + diff 核验**

```bash
ENG=.claude/skills/llm-wiki/engine/compile.py
python $ENG --migrate-protocol-version vault --force
python $ENG --migrate-protocol-version vault-test --force
git -C vault diff | grep "^[+-]" | grep -v "protocol_version" | head
```

预期：变更行 = `.compile-manifest.json` 内 protocol_version 新旧对 + **两 vault `config` 的 `"wiki/ai/*"` 值行新旧对**（Step 3 已改、未提交——预期内，grep -v protocol_version 后仅剩 diff 头与 config 值对）。vault-test 同核。lint 两 vault 复跑 **双 0**。

- [ ] **Step 6: 两 vault git 提交（manifest 回填）**

```bash
git -C vault add -A && git -C vault commit -m "chore(bl56): protocol_version force migrate 回填"
git -C vault-test add -A && git -C vault-test commit -m "chore(bl56): protocol_version force migrate 回填"
```

---

### Task 6: 终验收 + 登记册收口

- [ ] **Step 1: 终验收清单**

```bash
.venv/Scripts/python.exe -m pytest -q                    # 282 passed + 5 skipped
python .claude/skills/llm-wiki/engine/lint.py vault       # 0
python .claude/skills/llm-wiki/engine/lint.py vault-test  # 0
python $ENG --plan vault; python $ENG --plan vault-test   # to_compile 0 / alias_conflicts 0
grep -rh "^tags:" vault/wiki --include="*.md" | grep -v "wiki/" | head   # 预期空
```

- [ ] **Step 2: Obsidian 实看（用户一步）**：tag 面板顶层组应为 `wiki/`（原 `domain/` 组消失；此时尚无 `raw/` 组——那是 BL-54/55 批）。

- [ ] **Step 3: 登记册收口（产品 repo commit）**：BL-56 行状态 ⬜→✅（附 vault/vault-test commit 哈希 + 维护日志一条：编排实录、updated 全量 bump 代价兑现、双 lint 0）；**顺手修正登记册 BL-56 行内遗留的旧顺序铁律措辞**（「sed→rename→refresh-topics」→「rename→cp staging→sed→journal→commit」，与 spec §4 勘误后一致）；CLAUDE.md 不动（pytest 基线未变、非阶段变化——状态段纪律）。

---

## Self-Review 结论

- **对抗审查吸收（2026-08-23，subagent 1C/4I/6M + 主会话独立复核 C1/I2 属实）**：C1 sed 误伤面（`enabled/domain/dmPolicy` 配置键——预检改逐行审计 + 保护卡单独 tags 锚定替换）；I2 前置门以内容 diff 为准（porcelain 幻影 M 常态）；I3 每代码块自带 ENG/SID；I4 migrate diff 预期纳入 config 值行；I5 协议触面补 adapters/code.md；M6–M11（空 journal 口径/domain_overrides 残留预期/SCHEMA 示例 slug 两行/commit rc=0 人工核对+断点续跑口径/登记册顺序措辞当场修正/commit diff 核验补 Step 6）。
- spec §4 覆盖：触面表逐行对应 Task 1–5；content_hash 收敛 = Task 3/4 Step 4–5；验收行 = Task 6。
- 两处机制修正（对 spec §4，均已验证入 spec 勘误）：① 编排顺序 rename **先行**（rename 只重写 wiki 双链，cp staging 必须在其后）；② updated bump 由 commit F5 自动执行（`_has_substantive_change` 含 tags），无需 sed。
- 风险点已内建拦截：sed 误伤（Task 1 预检 + 仅 `domain/` 模式 + Task 3 Step 3 残留核）、staging 缺失（journal rc=1 即停）、commit suspect（预期 0，非 0 立即停排查）。
