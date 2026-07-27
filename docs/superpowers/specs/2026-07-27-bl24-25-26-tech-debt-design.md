# BL-24 / BL-25 / BL-26 技术债批次设计

> 版本 v2 · 2026-07-27 · 基础 commit `f7798fe`（v1 commit `1c18e73`；v2 吸收对抗审查 finding F1/F7/F8-F20）
> 真相源：[`docs/backlog/future-work-and-tech-debt.md`](../../backlog/future-work-and-tech-debt.md) BL-24/25/26 登记 + engine 源码（`compile.py` / `lint.py` / `ingest_front.py`）+ [`docs/LEARNINGS.md`](../../LEARNINGS.md) L11/L13/L20/L23
> 前置：BL-1/BL-2（`manifest_hash_stale` lint + AGENTS hash 口径，2026-07-18 完成）+ BL-23（MinerU 精准解析，2026-07-19 完成）
> 范围：三条独立技术债一次性收口——BL-26（高优·系统性）、BL-25（低优·环境）、BL-24（中优·功能缺失）。三债互不依赖，可同批次实施、分模块 review。

---

## 0. 背景与动机

三条债在 2026-07-19 ~ 2026-07-26 的真实入库实测（vault-test）中相继浮出。**BL-26 + BL-25 同源**（Windows 跨平台：行尾 + 编码不稳定暴露的工程缺陷），**BL-24 是独立的功能缺失**（MinerU 图落盘，与 Windows 无关）；本批次为工程效率打包同做，三债互不依赖、可分模块 review：

| ID | 来源实测 | 一句话痛点 |
|---|---|---|
| **BL-26** | 2026-07-26 两轮实证（anthropic-contextual-retrieval / domain-ai-rag） | `manifest_hash_stale` 对**纯行尾漂移**（CRLF↔LF）误报——BL-1/BL-2「content_hash 基于落盘字节」在 Windows + autocrlf 下的系统性缺陷，**每次 commit 都可能复发**（domain-ai-rag 这轮全程未碰 Obsidian 仍犯） |
| **BL-25** | 2026-07-26 飞书 AI 教程批量入库 | engine 脚本（compile/lint/ingest_front）stdout 中文在 Windows GBK 控制台乱码，影响可读性 + 误判风险 |
| **BL-24** | 2026-07-19 辽宁奥瑞金两化融合评估报告 PDF 入库 | MinerU 精准解析 zip 含 `full.md` + `images/`，`convert_mineru` 只取 md 丢弃 images → md 图链全断 + 图表数据未进摘要 |

### 0.1 BL-26 的关键升级（中→高）

BL-26 登记时（2026-07-26 首登）疑为 Obsidian 触发；**二次实证**（commit `f14186a` 后复发，全程未碰 Obsidian）证明是 **compile 重生 topic 卡 + git commit 流程自身**在 Windows + autocrlf 下产生行尾漂移——非孤立事件，是 my-llm-wiki 流程在 Windows 的**系统性缺陷**，每次 commit 都可能复发，lint 持续噪声干扰辨真假问题。据此优先级 中→高，本轮必须根治。

### 0.2 设计期新发现（改变 BL-26 方案权衡）

读 engine 源码时发现一个**项目内已有先例**：`protocol_version`（`compile.py:631-639`）早已对协议文件做 `read_bytes().replace(b"\r\n", b"\n")` 行尾归一，注释明写「区别于 content_hash（保落盘字节）：protocol_version 是协议内容指纹，**行尾非逻辑**」。即项目已论证过「行尾非逻辑内容」并实践了归一化——只是 `content_hash` 当初（LEARNINGS L11 对策）选了「落盘字节」口径，在行尾不稳定环境下暴露成缺陷。

这让 BL-26 的根治方案从「新发明」变成「**把 protocol_version 的归一化推广到所有内容指纹**」——有先例、有论证、低风险。

---

## 1. 目标 / 非目标

**目标**：

- **BL-26**：`manifest_hash_stale` 对纯 CRLF↔LF 漂移**零误报**（hash 归一行尾，免疫 Obsidian/compile write_text/git autocrlf 三类触发源）+ 附带行尾卫生（`.gitattributes`）
- **BL-25**：engine 三脚本 stdout/stderr **跨平台**强制 UTF-8（Linux/Mac 无变化、Windows 修正），不判断平台、不依赖用户设 env
- **BL-24**：`convert_mineru` 落盘 MinerU zip 的 `images/` 资源 + 改写 md 图链，止血 PDF/图片入库的图丢失（修法 a；修法 b 图表摘要后评估）

**非目标（YAGNI）**：

- **不**强制 compile.write_text 写 LF（`newline="\n"`）——hash 归一后，磁盘 CRLF/LF 都不影响 hash，写盘保持现状（十余处 write_text 不动，最小爆破半径）
- **不**做 `git renormalize` 一次性清库（避免海量 diff；B 已免疫，renormalize 仅卫生价值，让后续提交自然归一即可）
- **不**做 BL-24 修法 b（图表→结构化摘要）——属 agent 编卡层 + 视觉能力栈（与 BL-20 scan OCR 同源），单列后续评估
- **不**改 ingest_front 其他分支（md 拷 / Office·文本 markitdown）的落盘结构——仅 MinerU 分支加图落盘
- **不**改 BL-1 lint rule 的 severity（保持 warning）——归一后误报消失，warning 级别仍合理（真 stale 仍报）

---

## 2. 关键设计决策

### 2.1 三债主方案

| ID | 决策点 | 选择 | 理由 |
|---|---|---|---|
| **BL-26** | CRLF 误报根治 | **方案 B 为主（hash 归一）+ 方案 A 卫生（.gitattributes）** | B 免疫所有行尾漂移（含 Obsidian 直接写 CRLF，A 单独挡不住）；有 `protocol_version` 先例；A 仅作 git diff 卫生，非根治依赖 |
| **BL-25** | stdout 乱码 | **代码 reconfigure（三脚本内联 `_ensure_utf8_stdio`）** | 无条件 utf-8 跨平台无害（Linux no-op / Windows 修正）；自包含、不依赖用户设 env；符合薄脚本哲学 |
| **BL-24** | 本轮范围 | **修法 a 先行（落图 + 改链），b 后评估** | a 止血断链是基础；b 触 AGENTS 编卡协议 + 视觉能力，分轮更稳 |

### 2.2 六个设计细节决议（用户已全量同意推荐）

| # | 决策点 | 选择 | 理由 |
|---|---|---|---|
| D1 | **`adapter_version` 归一？** | **是**（`compute_adapter_version` L628 改用 `compute_file_hash(ap)`） | `compute_file_hash` 归一后，content_hash + raw_hashes + adapter_version 三字段自动归一；D1 仅需把 L628 散落直算也改走 helper（口径统一），堵死 adapter 文件行尾漂移误触发整类重编 |
| D2 | **`.gitattributes` + renormalize 强度** | **只加声明，不跑 renormalize** | B 已让 .gitattributes 与防误报解耦；renormalize 产生一次性海量 diff + blame 断层，不值；后续提交自然归一 |
| D3 | **BL-25 helper 放哪** | **三脚本各内联一份** | 4 行一次性启动配置，DRY 收益低；维持「三脚本各自独立、可单独拷走运行」薄脚本哲学；与现有 `_ENGINE_DIR` 内联风格一致 |
| D4 | **`convert_mineru` 返回签名** | **4-tuple `(md, status, err, images)`** | 现有 3-tuple 加一位最自然；调用点仅 main L361 + 测试；YAGNI（不预判字段膨胀，若后续 BL-24 b / BL-20 再扩可升 dict） |
| D5 | **BL-24 落盘结构** | **扁平 + `images/` + 链接改写**（待 §5.1 spike 验证） | 不动 `_unique_stem`/`_index.json` 扁平假设；中间态 `.ingest-in/<stem>.md` + `.ingest-in/<stem>.images/`；用 `images/` 对齐飞书 B2 省 agent 转换 |
| D6 | **链接改写范围** | **仅 Markdown 图片语法 `![alt](images/…)`**（待 §5.1 spike 验证 title/HTML 变体） | 改写是资源引用迁移，只动资源引用；过度匹配（`<img>` / 文本字面）误伤正文说明文字 |

---

## 3. BL-26 设计（CRLF 误报根治）

### 3.1 现状（事实基础 · 行号准）

**hash 计算的三个入口**（`compile.py`）：

| 函数 | 位置 | 当前算法 | 走它的字段 |
|---|---|---|---|
| `compute_file_hash(path)` | L607-610 | `sha256(read_bytes())` 纯字节，**不归一** | raw_hashes（plan L853 + commit `_derive_raw_hashes` L1088/1517/1536）+ lint `manifest_hash_stale`（lint.py:388） |
| `compute_adapter_version` | L623-628 | L628 内联 `sha256(read_bytes())`，**不归一** | adapter_version（plan L856 双比对） |
| （散落直算） | L570/738/1043/1067/1349/1501 | `sha256(x.read_bytes())`，**不走 helper、不归一** | content_hash（regen_topic / commit manifest / F5 校验 / rename / recover） |
| `compute_protocol_version` | L631-639 | `read_bytes().replace(b"\r\n", b"\n")`（AGENTS+SCHEMA 两文件 concat）**已归一** ✅ | protocol_version（先例） |

**lint 比对**（`lint.py:376-391`）：`compute_file_hash(c["path"]) != man_hash` → 报 stale。两侧纯字节，CRLF↔LF 即失配。

**协议口径**（文字描述级）：
- AGENTS.md L54：「`baseline_content_hash` / `new_content_hash` 计算口径见 §3（**基于落盘字节**，非 `.encode()`）」← BL-2 钉
- SCHEMA.md L524：「`content_hash` = 卡文件本身的 sha256」+ L557：「`manifest_hash_stale` …（**落盘字节口径**，`compute_file_hash`）」
- SCHEMA.md L526：「`protocol_version` …（`sha256(AGENTS.md+SCHEMA.md)` 内容字节，**行尾归一 CRLF→LF**）」← 归一先例

**漂移源头**：`compile.py` 所有 `write_text(text, encoding="utf-8")` 无 `newline=`（L324/569/661/1116/1331/1343 等十余处）→ Windows 落盘 CRLF；后续 git autocrlf / Obsidian / 编辑器任意一者改 LF → 磁盘行尾变 → read_bytes hash 变 → stale。

### 3.2 方案 B：hash 归一（核心）

**单一改动点**：`compute_file_hash(path)`（L607-610）加 `.replace(b"\r\n", b"\n")`：

```python
def compute_file_hash(path) -> str:
    """文件内容的 sha256（hex）——**归一化行尾后字节**（read_bytes 后 replace CRLF→LF），
    CRLF/LF 同 hash，免疫 Windows 行尾漂移（BL-26，对齐 protocol_version L637 归一先例）。
   取代旧「纯落盘字节」口径（L11/L13）——行尾非逻辑内容，归一后真正反映「内容是否变」。"""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
```

**自动覆盖面**（零额外改动）：
- `raw_hashes`：plan L853 + commit `_derive_raw_hashes`（L1088/1517/1536）全走 `compute_file_hash` → 自动归一
- lint `manifest_hash_stale`：lint.py:388 调 `compute_file_hash` → 自动归一

**需单独改的**（⚠️ **必要**，非可选 DRY——这 6 处是 content_hash 的写入点：commit/rename/recover/regen_topic/F5；若不归一，manifest 记未归一 hash，lint 归一后仍误报 stale，BL-26 对 commit 后的卡失效。统一走 `compute_file_hash` 既归一又消散落）：
- L570（`_regen_topic` 改卡后）`hashlib.sha256(card.read_bytes())` → `compute_file_hash(card)`
- L628（`compute_adapter_version`）`hashlib.sha256(ap.read_bytes())` → `compute_file_hash(ap)`（D1：adapter_version 归一；**单文件**结构，直接复用 helper）
- L738（commit manifest content_hash）→ `compute_file_hash(card_path)`
- L1043（F5 `disk_hash`）+ L1067（F5 `final_hash`）→ `compute_file_hash(staging_path)`
- L1349（rename `new_hash`）→ `compute_file_hash(new_path)`
- L1501（recover `actual_hash`）→ `compute_file_hash(card_path)`

**`compute_protocol_version`（L631-639）保留内联归一**——结构不同（AGENTS+SCHEMA 两文件分别 replace 再 concat，**非单文件**故不复用 compute_file_hash），逻辑已与 compute_file_hash 一致，无需改。

### 3.3 方案 A：行尾卫生（.gitattributes）

- 产品 repo 根 + vault repo 根各加 `.gitattributes`：
  ```
  * text=auto eol=lf
  ```
- **不跑 `git add --renormalize`**（D2）——避免一次性海量 diff；后续新提交自然归一。
- **隐式副作用**（预期内、无实际危害）：现有 CRLF 文件继续 CRLF 落盘，首次被修改时才改写为 LF；B 已让 hash 免疫行尾，故仅 git diff 偶下行尾噪声，不影响 lint。
- 与「防误报」解耦：纯 git diff 卫生价值。

### 3.4 协议文档同步（⚠️ 口径升级——协议行为变更，非措辞修订）

| 文件 | 行 | 现状 | 改为 |
|---|---|---|---|
| AGENTS.md | L54 | 「基于**落盘字节**，非 `.encode()`」 | 「基于**归一化行尾后字节**（`read_bytes()` 后 `replace(b"\r\n", b"\n")`），非 `.encode()`」+ 注 BL-26 升级理由 |
| SCHEMA.md | L524 | 「content_hash = 卡文件本身的 sha256」 | 「content_hash = 卡文件内容的 sha256（**行尾归一 CRLF→LF**，同 protocol_version 口径）」 |
| SCHEMA.md | L557 | 「（**落盘字节口径**，`compute_file_hash`）」 | 「（**归一化行尾后字节口径**，`compute_file_hash` 内 replace CRLF→LF）」 |
| 飞书 SOP | §5 | 「content_hash 基于**落盘字节**（read_bytes，非 .encode——否则 CRLF 漂移，BL-1）」 | 同步为归一口径 + 注 BL-26 |
| LEARNINGS | L11/L13 | 「落盘字节」编码规范 | L11/L13 标 **「superseded by L24」** + 措辞改「归一化行尾后字节」；新增 **L24** 顶部标「升级 L11/L13 口径」（双向 reference） |

**LEARNINGS L24（新增）要点**：BL-1/BL-2 的「落盘字节」是对 L11（encode→read_bytes）的修正，但只在「行尾稳定」前提下成立；Windows + autocrlf + Obsidian + compile.write_text 多源触发下行尾不稳定，落盘字节 hash 跟着行尾变 → 误报。根治 = 升级到「归一化行尾后字节」（推广 protocol_version 先例）。教训：**「反映磁盘真实变化」≠「反映字节变化」——行尾不是逻辑变化，内容指纹应归一行尾**。

**全文 grep 兜底**（plan task，L16 教训适用）：上述 5 处是已知行号，实施时须 `grep -rn "content_hash\|read_bytes\|落盘字节\|行尾归一"` 全协议 + docs，确认无遗漏的「落盘字节」口径措辞漏改。

### 3.5 数据流（改后）

```
写盘（compile.write_text，保持现状 CRLF 落盘）
  → 算 hash：read_bytes + replace(CRLF→LF)  ← 统一 compute_file_hash
  → manifest content_hash（归一）
lint 比对：compute_file_hash(磁盘) vs manifest content_hash  ← 两侧都归一
  → 纯 CRLF↔LF 漂移：两侧同 hash → 不报 stale ✅
  → 真实内容变化：hash 变 → 仍报 stale ✅
```

**升级后语义**：stale warning 数量下降（行尾漂移被滤），**报告的全是真内容变化**（仍 warning 级别，不改 severity）——用户可信任「lint 报的 stale 即真问题」。

---

## 4. BL-25 设计（stdout 跨平台 UTF-8）

### 4.1 改动

三脚本（compile.py / lint.py / ingest_front.py）各内联一份 helper（D3），`main()` 开头调用：

```python
def _ensure_utf8_stdio():
    """跨平台强制 stdout/stderr UTF-8（BL-25）：不判断平台，统一 utf-8——
    Linux/Mac 本就 utf-8 则无变化，Windows GBK 则修正。reconfigure 不可用 /
    stream 已关闭 / 重定向到非 TextIOWrapper 时静默跳过，绝不阻塞脚本逻辑。"""
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass  # 老 Python 无 reconfigure / 不支持 / 已关闭 → 跳过
```

### 4.2 跨平台保证（回应「不只 Windows」约束）

- **无 `if sys.platform == 'win32'`**——统一行为：Linux/Mac 同编码 reconfigure 是 no-op；非 utf-8 locale（POSIX C）反被修正为 utf-8（改善，非破坏）。
- `errors="replace"`：编码失败用 `?` 替代，绝不抛 `UnicodeEncodeError` 中断脚本。
- `try/except` 三类异常兜底：老 Python 无 `reconfigure`（AttributeError，对齐已锁 ≥3.10 仍保留防御）、stream 不支持（ValueError）、已关闭/管道（OSError）。
- 不影响文件 IO（文件操作本就显式 `encoding="utf-8"`，如 `write_text(..., encoding="utf-8")`）。

---

## 5. BL-24 设计（MinerU 图落盘 · 修法 a）

### 5.1 前置 spike（必做，对齐 LEARNINGS L21「spike 要真跑」）

**plan Task 0（编码前 spike，对齐 LEARNINGS L21）**：拿真 MinerU zip（辽宁奥瑞金评估报告或任意带图 PDF 的解析产物）看 `full.md` 的**图片链接实际格式**——确认是 `![](images/xxx.jpg)` 还是含变体（`./images/x`、带 title `![](images/x "t")`、HTML `<img>`）、images 是否带子目录。**D5（落盘结构）+ D6（改写正则）均待此 spike 验证后定稿**——若格式混乱超预期，回头修订 D5/D6。

### 5.2 改动

**① `convert_mineru` 返回签名扩展**（D4，ingest_front.py:208-282）：

```python
def convert_mineru(file, token=None, model=None):
    """...返回 (md|None, status, err|None, images)。images = {filename: bytes}
    （zip 内 images/* 全提取）；status != 'ok' 时 images={}。"""
```

zip 解析段（L269-275）扩展：取 full.md 的同时遍历 `zf.namelist()`，收集 `images/` 开头条目 → `{basename: bytes}`。

**全部 ~12 处 return 同步 4-tuple**（L231/234/247/255/261/264/268/274/277/278/280/282）：失败路径补 `images={}`、唯一 ok 路径（L278）补实际 images dict——漏任一处，对应失败路径解构报错（仅 mineru 失败时爆雷，happy-path 测试覆盖度低，须显式列全）。

**② main ok 分支落盘 + 改链**（ingest_front.py:361-367）：

```python
md, status, err, images = convert_mineru(f, token, model)
if status != "ok":
    e = _entry(f, status, "mineru-online"); e["quality_note"] = err or ""
    entries.append(e); continue
stem = _unique_stem(ingest_dir, f.stem)
# 图落 .ingest-in/<stem>.images/（D5 扁平结构 + 对齐飞书 B2 命名，省 agent 转换）
if images:
    img_dir = ingest_dir / f"{stem}.images"
    img_dir.mkdir(parents=True, exist_ok=True)
    for name, data in images.items():
        (img_dir / name).write_bytes(data)
    # md 图片链接改写（D6 仅 ![](images/…) → ![](<stem>.images/…)）
    md = _rewrite_image_links(md, f"{stem}.images")
(ingest_dir / f"{stem}.md").write_text(md, encoding="utf-8")
entries.append(_entry(f, "ok", "mineru-online", stem=stem, version=model, images_count=len(images)))
```

`_rewrite_image_links(md, new_dir)`：正则 `!\[([^\]]*)\]\(images/([^)\s]+)(?:\s+"[^"]*")?\)` → `![\1]({new_dir}/\2)`（仅图片语法，D6；支持可选 title；**最终正则待 §5.1 spike 验证 MinerU 实际链接格式后定**）。

**③ `_entry` 加 `images_count=0` 参数**（ingest_front.py:62，跟现有 `version=""` 默认参数风格；unsupported 等分支不显式传 → defaults 0）——供 agent 编排 + 质量参考。

**④ agent 编排提示**（⚠️ 本批次仅 engine 落盘；raw 搬运属 agent 编排层，详细文档化移出本批次、入 backlog）：

PDF 经 ingest_front 后，agent 编排需将 `.ingest-in/<stem>.md` + `.ingest-in/<stem>.images/` **一起搬** raw——落点对齐飞书 SOP B2「raw 留图保真」（如 `raw/<type>/<id>.md` + 同名 images 目录，或 `raw/<type>/<id>/{index.md, images/}`）。

### 5.3 lint/compile 兼容

`.images/` 是图片目录（非 .md）：`compile rglob("*.md")` 不扫、lint `raw_type_unknown` 只查 .md 的 type 首段 → 图片不干扰（飞书 SOP §2 已实测 images/ 不报）。

---

## 6. 测试策略

### 6.1 BL-26（TDD RED→GREEN）

- **新增**：CRLF 卡与 LF 卡 `compute_file_hash` 相等（钉死归一）——同内容两份（一份写 CRLF、一份 LF），hash 断言相等。
- **新增**：`manifest_hash_stale` 对纯 CRLF↔LF 漂移不报——manifest 记 LF hash，磁盘改 CRLF，lint 不报 stale（RED：旧纯字节口径下报；GREEN：归一后不报）。
- **新增**：adapter_version 归一——adapter 文件 CRLF/LF 同 av（D1）。
- **副作用更新**：现有 fixture 卡若 CRLF，归一后 hash 变 → 预期 hash 值更新为归一值（反而让 Windows/Linux 测试机 hash 一致，跨平台改进）。
- **全量回归**：pytest 173 passed + 5 skipped 基线不退化。

### 6.2 BL-25

- **单元**：三类异常各 mock 一条——① 假 stream 无 `reconfigure`（AttributeError）；② mock `reconfigure` 抛 ValueError；③ mock 抛 OSError。验证 `_ensure_utf8_stdio()` 均不崩。
- **手工验收**（不可机器回归）：Windows GBK 控制台跑 compile/lint，中文路径/标题不乱码。记入验收清单。

### 6.3 BL-24

- **单元**：合成 zip fixture（full.md + 2 图）→ `convert_mineru`（mock curl_cffi）返回 md + images dict 2 项；main 落盘后 `.ingest-in/<stem>.images/` 有 2 文件 + md 链接改写正确。
- **L2**（skipped 若无 MINERU_API_KEY）：真 MinerU 跑带图 PDF 验图落盘 + 链接可达。

---

## 7. 验收标准

| # | 验收项 | 验证方法 |
|---|---|---|
| A1 | BL-26：纯 CRLF↔LF 漂移不报 stale | 单元测 GREEN + **前置：一次性迁移历史 manifest content_hash**（现有 stale 卡的 manifest 记旧未归一 hash，lint 归一后仍不等，须 rehash 脚本或全 vault 重 commit 一轮用新口径重写）→ 真验：vault-test 跑 lint，原 stale 卡（domain-ai-rag / anthropic-contextual-retrieval）清零 |
| A2 | BL-26：真实内容变化仍报 stale | 单元测（改内容 → stale） |
| A3 | BL-26：三指纹口径统一 | adapter_version/content_hash/raw_hashes 全走归一；散落 `sha256(x.read_bytes())` 消灭 |
| A4 | BL-26：协议文档口径一致 | AGENTS L54 / SCHEMA L524/557 / 飞书 SOP §5 全改「归一化行尾后字节」 |
| A5 | BL-25：跨平台 UTF-8 | 单元测不崩 + Windows 手工验中文不乱码 + Linux 跑 pytest 全绿（无回归） |
| A6 | BL-24：图落盘 + 链接改写 | 单元测 + L2 真 PDF 图落盘 |
| A7 | 全量回归 | pytest **既有 173 passed + 5 skipped 不退** + **新增 ≥ 5 passed**（BL-26 归一测 ≥ 3 + BL-24 落盘测 ≥ 2）；真 vault lint 0 `manifest_hash_stale`（A1 迁移后既有 stale 全清） |

---

## 8. 改动清单（文件级）

**实施顺序**（每条独立 commit / 独立 review）：① **BL-26** 先行（核心协议变更先落地 + 历史 hash 迁移）→ ② **BL-25**（独立小改）→ ③ **BL-24**（含 §5.1 spike，独立落盘）。

**engine（`.claude/skills/llm-wiki/engine/`）**：
- `compile.py`：`compute_file_hash`（L607）归一 + 6 处散落 content_hash（L570/738/1043/1067/1349/1501）改走 helper + `compute_adapter_version`（L628）改用 `compute_file_hash(ap)` + `_ensure_utf8_stdio` 内联 + main 调用
- `lint.py`：`_ensure_utf8_stdio` 内联 + main 调用（lint.py:388 `compute_file_hash` 自动归一，无需改）
- `ingest_front.py`：`convert_mineru`（L208）4-tuple + zip 解析（L269）取 images + main（L361）落盘改链 + `_entry`（L62）加 images_count + `_rewrite_image_links` 新增 + `_ensure_utf8_stdio` 内联 + main 调用

**协议（`.claude/skills/llm-wiki/protocol/`）**：
- `AGENTS.md` L54：口径修订
- `SCHEMA.md` L524/557：口径修订

**文档（`docs/`）**：
- `LEARNINGS.md`：L11/L13 措辞修订 + 新增 L24
- `backlog/future-work-and-tech-debt.md`：BL-24/25/26 状态 ⬜→✅ + 维护日志
- `guides/feishu-md-ingest-sop.md` §5：hash 口径同步
- refs/SKILL.md agent 编排提示：移出本批次、入 backlog（F18）——本批次仅 engine 落盘

**配置**：
- 产品 repo 根 `.gitattributes`（新增）
- vault repo 根 `.gitattributes`（新增）

**测试（`tests/`）**：
- `test_compile.py`：BL-26 归一测（CRLF/LF 同 hash / stale 不误报 / adapter_version 归一）+ fixture 预期 hash 更新
- `test_lint.py`：BL-26 stale 归一测
- `test_ingest_front.py`：BL-24 4-tuple + 落盘改链测 + BL-25 `_ensure_utf8_stdio` 兜底测

---

## 9. 关联

- 登记：[`docs/backlog/future-work-and-tech-debt.md`](../../backlog/future-work-and-tech-debt.md) BL-24/25/26
- 踩坑预警：[`docs/LEARNINGS.md`](../../LEARNINGS.md) L11/L13（hash 口径，本次升级）/ L20/L23（MinerU 栈，BL-24 前置）/ L21（spike 闭环，BL-24 前置）
- 前置 spec：[BL-1/2 技术债批次](../plans/2026-07-18-tech-debt-batch.md) · [MinerU 精准解析](2026-07-19-mineru-precision-api-design.md) · [BL-3 入库前端](2026-07-18-bl3-ingest-front-design.md)
- 飞书入库 SOP（B2 raw 留图，BL-24 对齐）：[`docs/guides/feishu-md-ingest-sop.md`](../../guides/feishu-md-ingest-sop.md)
- 设计蓝本：[`docs/superpowers/specs/2026-07-12-llm-wiki-design.md`](2026-07-12-llm-wiki-design.md)

---

*spec v2 · 2026-07-27 · 吸收对抗审查 finding（F1 历史 hash 迁移 / F7 push back：6 处散落直算为必要非 scope creep / F3 return ~12 处 / F8-F20 文档与测试强化）。待用户 review 后转 writing-plans 出实施计划。*
