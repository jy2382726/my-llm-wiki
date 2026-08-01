# BL-34/36 设计：raw 图链正则放宽 + origin/av 四入口统一 + 派生卡 sources 锚定约束

> 版本 v1 · 2026-08-01 · 基础 commit `523e96d`
> 真相源：[`engine/ingest_front.py`](../../../.claude/skills/llm-wiki/engine/ingest_front.py) `_RAW_IMG_RE`/`place_raw_images` + [`engine/compile.py`](../../../.claude/skills/llm-wiki/engine/compile.py) `_derive_raw_hashes`/`commit_session`/`sync_manifest`/`recover`/`rederive_raw_hashes` + [`protocol/AGENTS.md`](../../../.claude/skills/llm-wiki/protocol/AGENTS.md) §1② + [`protocol/SCHEMA.md`](../../../.claude/skills/llm-wiki/protocol/SCHEMA.md) §8.1/§8.2 + [`engine/lint.py`](../../../.claude/skills/llm-wiki/engine/lint.py) `_check_raw_lost`/`_check_raw_hashes_stale`
> 前置：B 根治 raw_hashes 从 sources 派生（`2026-08-01-raw-hashes-from-sources.md`，已合并 master）+ BL-24 扩展（`place_raw_images` B2 搬运层）+ BL-32（source 卡 `## 原文` 注入）
> 范围：三条同源收尾——① BL-34 `place_raw_images` 正则不支持 stem 含空格/`)` → raw 图断；② BL-36①③ origin/av 四入口分两派（commit/recover 用 journal raw、sync/rederive 用 sources[0]）+ 派生字节级重复；③ BL-36② 派生卡 sources 锚定约束缺位（orphan raw 再现风险）。三者本质同一：**raw_hashes / origin / sources 派生体系的最后一公里收口**。

---

## 0. 背景与动机

B 根治（2026-08-01）让 manifest `raw_hashes` 从 source 卡 frontmatter `sources`（权威多源列表）派生，消除了「单源签名漏记次要源」根因。但 final review 与 vault orphan 溯源暴露三处遗留：

| # | 现象 | 触发 | 严重度 |
|---|---|---|---|
| BL-34 | `place_raw_images` 图链规整正则在 stem 含空格/`)` 时失配 → 图链不规整、raw 图断 | vault-test 入库 `Agent Skill开发与Harness驾驭工程实战课件(4)` 实测 | 中（现实图断） |
| BL-36①③ | origin 四入口分两派（journal raw vs sources[0]）+ sync/rederive origin/av 派生字节级重复 | B 根治 final review Minor 1+4 | 中（latent：两 vault 0 命中，非规约态 over-compile 噪音 + lint 失明） |
| BL-36② | 派生卡（query/howto/concept）派生自 raw 时 frontmatter 漏记 `sources` → raw 无锚定 → orphan | vault 2 orphan（hn-rag-future-of-llms / sentence-transformers）溯源 | 中（现实 orphan，BL-37 大规模分层建模会放大） |

BL-36 是 BL-37（知识编译深度建模）的铺路：BL-37 会引入大量派生卡，**先建立 sources 锚定约束 + origin 统一口径**，BL-37 才能在干净框架内建模，不放大 orphan 噪音。

---

## 1. 现状分析

### 1.1 BL-34：`_RAW_IMG_RE` 失配（ingest_front.py:76）

```python
_RAW_IMG_RE = re.compile(r'!\[([^\]]*)\]\([^)\s]*images/([^)\s]+)(?:\s+"[^"]*")?\)')
```

- `[^)\s]*`（prefix 段）在 stem 含空格或 `)` 时提前停：stem `Agent Skill开发与Harness驾驭工程实战课件(4)` → 图链 `![](Agent Skill...(4).images/x.jpg)` 在首个空格/`)` 截断，剩余非 `images/` 开头 → 匹配失败 → `_RAW_IMG_RE.sub` 不替换 → index.md 图链仍带 `<stem>.images/` 前缀，而图落在 `images/` → **图显示断裂**。
- 辽宁奥瑞金 stem 无空格/`)` 未触发；本次 Agent Skill 课件实测触发，手动 byte-replace 绕过。

### 1.2 BL-36①③：origin/av 四入口分两派（compile.py）

`raw_hashes` 已被 B 根治统一为 `_derive_raw_hashes(root, sources)`（四入口一致）。**分两派的是 `origin` 与 `adapter_version`**：

| 入口 | 行号 | origin 来源 | raw_hashes | adapter_version |
|---|---|---|---|---|
| `commit_session` | L1153-1162 | journal `raw` | `_derive_raw_hashes(sources)` | 主源 raw_type（算） |
| `recover` | L1652 / L1671（两处注册块） | journal `entry.raw` | `_derive_raw_hashes(sources)` | **`""`**（临时态，下次 commit 重建） |
| `sync_manifest` | L782-795 | `sources[0]` | `_derive_raw_hashes(sources)` | 主源 raw_type（算） |
| `rederive_raw_hashes` | L1519-1532 | `sources[0]` | `_derive_raw_hashes(sources)` | 主源 raw_type（算） |

**两派后果**：非规约态（journal `raw` ≠ `sources[0]`）时——
- `origin` 可能 ∉ `raw_hashes` keys → `plan_compile` 的反向索引 / `excluded_raws` 把 origin raw 当依赖，但 `raw_lost` / `raw_hashes_stale` 只查 `raw_hashes`，对 origin raw **失明**；
- origin raw 永驻 `to_compile`（over-compile 噪音）。

两 vault 当前 0 命中（规约态 source 卡 journal raw == sources[0]），属 latent。sync / rederive 的 origin + raw_type 派生逻辑（L784-791 / L1522-1528）字节级重复。

### 1.3 BL-36②：派生卡 sources 锚定约束缺位

- **AGENTS §1②** 现有 type 判断：「碎片/辅助 raw → 融入相关 source 卡的 `sources` 或提炼 `concept`/`query`」。但**没明文**「派生卡派生自 raw 时 frontmatter `sources` 必记该 raw」。
- **SCHEMA §8.2 L544** 现状自称：「多源衍生卡的源追踪属设计开放问题，不在本契约钉死」。
- **后果**：query/howto/concept 等派生卡若内容实际派生自某 raw 但 frontmatter 漏记 `sources` → manifest `origin=manual`、`raw_hashes={}` → raw 无任何卡锚定 → orphan。vault 两 orphan（hn-rag / sentence-transformers）即此模式，事后补 sources 锚定（vault `ab7c0ac`）。
- **lint 现状**：`raw_lost`（卡→raw 不存在）/ `raw_hashes_stale`（卡→raw 内容变）都是「卡视角」；**无「raw 视角」** rule 查「raw 存在但无卡锚定」。故 orphan raw 不报，靠 `plan` 的 to_compile 间接发现。

---

## 2. 设计

### 2.1 BL-34：正则放宽（engine/ingest_front.py，**不触 pv**）

`_RAW_IMG_RE` 的 prefix 段 `[^)\s]*` → `.*?`（非贪婪匹配到首个 `images/`）：

```python
# 前：r'!\[([^\]]*)\]\([^)\s]*images/([^)\s]+)(?:\s+"[^"]*")?\)'
# 后：r'!\[([^\]]*)\]\(.*?images/([^)\s]+)(?:\s+"[^"]*")?\)'
```

- `.*?` 放行 stem 里的空格 / `)` / 中文等任意字符（`.` 默认不跨行，图链单行内成立）。
- group(2) 文件名段 `[^)\s]+` **保留不动**——MinerU 图文件名是扁平 64-hex.jpg，不含空格/`)`，文件名段无需放宽；保留也更稳（防 `.*?` 回溯歧义）。
- 非贪婪 `.*?` 到首个 `images/`：一行多图链时，正则从每个 `![` 起匹，各自命中本链的 `images/`，不跨链。

### 2.2 BL-36①③：origin/av 四入口统一 + 抽 helper（engine/compile.py，**不触 pv**）

**新 helper**（置于 `_derive_raw_hashes` 之后）：

```python
def _derive_sources_fields(root, sources, fallback_raw=None):
    """origin / raw_hashes / adapter_version 派生（commit/sync/recover/rederive 四入口统一）。
    - sources 非空：origin=sources[0]、raw_hashes=_derive_raw_hashes(sources)、av=主源 raw_type 的 adapter 指纹；
    - sources 空：fallback_raw（commit/recover 传 journal raw）文件存在 → origin=fallback_raw、raw_hashes={}、av=raw_type；
    - 否则：origin=manual、raw_hashes={}、av=''。
    recover 调用后须将 av 覆盖为 ''（manifest 临时态，待下次 commit 重建——保留 BL-11 设计）。
    origin/av 口径统一消除「journal raw vs sources[0]」两派；raw_hashes 仍由 _derive_raw_hashes 管。"""
    if sources:
        primary = sources[0].replace("\\", "/")
        raw_hashes = _derive_raw_hashes(root, sources)
    elif fallback_raw and (Path(root) / fallback_raw).exists():
        primary = fallback_raw.replace("\\", "/")
        raw_hashes = {}
    else:
        return ("manual", {}, "")
    raw_type = ""
    parts = Path(primary).as_posix().replace("\\", "/").split("/")
    if len(parts) > 1 and parts[0] == "raw":
        raw_type = parts[1]
    av = compute_adapter_version(PROTOCOL_DIR / "adapters", raw_type) if raw_type else ""
    return (primary, raw_hashes, av)
```

**四入口改造**：

| 入口 | 改造 |
|---|---|
| `commit_session` (L1153-1162) | 删 `raw_hashes, origin, adapter_version = {}, "manual", ""` + `if raw and exists:` 守卫块；改为 `origin, raw_hashes, adapter_version = _derive_sources_fields(root, _normalize_sources(fm.get("sources")), fallback_raw=raw)` |
| `sync_manifest` (L782-795) | 删 `if sources: ... else: ...` 双分支；改为 `origin, raw_hashes, adapter_version = _derive_sources_fields(root, sources)`（无 fallback——sync 注册新卡，sources 空即 manual） |
| `recover` (L1652 / L1671 两处) | `origin, raw_hashes, _av = _derive_sources_fields(root, _normalize_sources(rec_fm.get("sources")), fallback_raw=entry.get("raw"))`；注册块 `adapter_version` 字段仍硬写 `""`（覆盖 helper 的 `_av`，保 BL-11 临时态语义） |
| `rederive_raw_hashes` (L1519-1532) | 删 `if sources: new_* ... else: new_*` 三段重复；改为 `new_origin, new_raw_hashes, new_adapter_version = _derive_sources_fields(root, sources)` |

**关键安全性（规约态零行为变化）**：

| 场景 | 旧行为 | 新行为 | 变化 |
|---|---|---|---|
| sources 非空（规约态，sources[0]==journal raw） | origin=journal raw | origin=sources[0] | **无**（相等） |
| sources 非空、sources[0]≠journal raw（非规约态） | origin=journal raw | origin=sources[0] | **改**（消除两派，目标所在） |
| sources 空、journal raw 存在 | origin=journal raw | fallback→origin=journal raw | **无**（fallback 保留） |
| sources 空、无 journal raw | origin=manual | origin=manual | **无** |
| recover av | `""` | helper 算后覆盖 `""` | **无** |

→ 规约态（两 vault 全部 source 卡）**manifest 零变化**；rederive_raw_hashes 跑后两 vault manifest 与现状一致（幂等验证）。

### 2.3 BL-36②：sources 锚定约束 + lint rule（**触 pv**·两 vault 回填）

#### (a) AGENTS §1② 加约束

在现有 type 判断段（「碎片/辅助 raw → 融入相关 source 卡的 `sources` 或提炼 `concept`/`query`」）之后补明文：

> **派生卡 sources 锚定**：派生卡（`query`/`howto`/`concept` 等）若内容派生自某 raw，frontmatter `sources` **必记**该 raw 路径——使其成为编译卡（`origin=<raw_path>`、`raw_hashes` 记源），随源 raw 变更触发重编。仅**纯派生卡**（`topic` 枢纽、无 raw 锚定的统领 `concept`）才 `origin=manual`、`raw_hashes={}`。漏记 sources 会被 lint `raw_unanchored`（§8.5）提示。

#### (b) SCHEMA §8.2 收口

L544 现状「多源衍生卡的源追踪属设计开放问题，不在本契约钉死」→ 改为契约化表述：

> 派生自 raw 的卡（任意 type）`sources` 必记该 raw、`origin=<raw_path>`、`raw_hashes` 记源；仅纯派生卡（无 raw 锚定，如 topic 枢纽）才 `origin=manual`、`raw_hashes={}`。

（具体措辞实施时据当前 SCHEMA §8.2 文本定；方向是「开放问题」→「明确约束」。）

#### (c) 新 lint rule `raw_unanchored`（engine/lint.py，rule 19→**20**，severity=warning）

```python
def _check_raw_unanchored(manifest, vault_root, findings):
    """raw_unanchored：raw 文件存在但无任何卡锚定（raw_hashes/origin 均未引用）→ warning。
    防 orphan raw 再现（派生卡漏 sources → raw 无主）。raw 视角，与 raw_lost（卡→raw 不存在）、
    raw_hashes_stale（卡→raw 内容变）互补。"""
    root = Path(vault_root)
    # 1. 锚定集 = 全 manifest 卡 raw_hashes.keys() ∪ {origin | origin != "manual"}
    anchored = set()
    for slug, entry in manifest.items():
        if not isinstance(entry, dict):
            continue
        anchored.update(entry.get("raw_hashes", {}).keys())
        origin = entry.get("origin")
        if origin and origin != "manual":
            anchored.add(origin)
    # 2. 扫 raw/ 实际 raw 文件（排除 images/ 段），∉ 锚定集 → warning
    raw_dir = root / "raw"
    if not raw_dir.exists():
        return
    for rp in raw_dir.rglob("*.md"):
        if "images" in rp.parts:
            continue
        rel = rp.relative_to(root).as_posix().replace("\\", "/")
        if rel not in anchored:
            findings.append({"rule": "raw_unanchored", "slug": rel,
                             "severity": "warning", "line": 0,
                             "msg": f"raw 无卡锚定（未进任何卡 sources/raw_hashes）：{rel}"})
```

- 路径口径：`relative_to(root).as_posix()` 与 manifest `raw_hashes` key 口径一致（`raw/<type>/<id>.md` 或 B2 目录式 `raw/<type>/<id>/index.md`）。
- 排除 `images/` 段：B2 目录式 raw 的图不当作 orphan raw。
- **边界（噪音权衡，已接受）**：刚 ingest 未 compile 的 raw 也会 warning——视为「提示编译」信号；agent 有意暂存的 raw 可忽略。合理孤立 raw（独立主题、暂不建卡）同 warning，靠人甄别。

#### (d) 触 pv 回填

AGENTS + SCHEMA 改 → `compute_protocol_version()` 变 → 两 vault 全卡 `protocol_stale`。回填：跑 `migrate_protocol_version(force=True)`（compile.py 现有入口）刷两 vault 全卡 `protocol_version` 到当前指纹。

---

## 3. 触 pv 与改动面汇总

| 子项 | 改动文件 | 触 pv | 两 vault 回填 |
|---|---|---|---|
| BL-34 正则 | `engine/ingest_front.py` + `tests/test_ingest_front.py` | 否 | 否 |
| BL-36①③ helper + 四入口 | `engine/compile.py` + `tests/test_compile.py` | 否 | 否（rederive 幂等验证） |
| BL-36② 协议约束 | `protocol/AGENTS.md` §1② + `protocol/SCHEMA.md` §8.2 | **是** | **是**（force migrate） |
| BL-36② lint rule | `engine/lint.py` + `tests/test_lint.py` | 否 | 否（lint 报告，不改卡） |

→ 只有 BL-36② 的协议文本改动触 pv。engine 改动（①③ + lint rule）不触 pv（origin 派生口径 / lint 检测是实现细节，协议只描述 origin 语义，见 SCHEMA §8.1 L511/526）。

---

## 4. 测试策略

### 4.1 BL-34（test_ingest_front.py）
- `test_place_raw_images_stem_with_space_and_paren`：stem `Agent Skill开发与Harness驾驭工程实战课件(4)`，图链 `<stem>.images/x.jpg` → 规整成 `images/x.jpg`，验图落 `raw/<type>/<id>/images/`。

### 4.2 BL-36①③（test_compile.py）
- `test_derive_sources_fields_*` 三分支：sources 非空（origin=sources[0]、raw_hashes 各源、av）/ sources 空有 fallback_raw（origin=fallback、raw_hashes={}、av）/ sources 空无 fallback（manual/{}/""）。
- 四入口现有测对齐：commit/sync/recover/rederive 若有断言 origin 来自 journal raw 的，据新口径调整（规约态不触发，预计改动小或无）。
- 幂等：rederive 跑两次 manifest 不变。

### 4.3 BL-36②（test_lint.py）
- `test_raw_unanchored_*`：raw 有卡锚定（在 raw_hashes 或 origin）→ 不报；raw 无锚定 → 报 warning；B2 目录式 raw 的 images/ → 不扫不报。
- 现有 lint 测加 fixture（manifest 含 raw_hashes/origin）确保 `raw_unanchored` 不误报已锚定 raw。

### 4.4 全局
- pytest 213 → 预期 ~218-221（+1 BL-34 / +3 BL-36① / +3 BL-36②，加减据现有测对齐）。
- 两 vault 实测：`rederive_raw_hashes` 验证 ① 统一后 manifest 与现状一致；`lint` 验证 ② raw_unanchored 报告（vault-test 若有 Agent Skill 课件类未锚定 raw 则命中）。

---

## 5. 验收清单

- [ ] BL-34：stem 含空格+`)` 的图链规整测通过；ingest_front.py `_RAW_IMG_RE` 改 `.*?`。
- [ ] BL-36①③：`_derive_sources_fields` helper 落地；commit/sync/recover/rederive 四入口改用它；规约态幂等（rederive 不改 manifest）。
- [ ] BL-36②：AGENTS §1② 加约束 + SCHEMA §8.2 收口 + lint `raw_unanchored`（rule 20）。
- [ ] pytest 全绿（~218+），无回归。
- [ ] 两 vault：force migrate 刷 pv（protocol_stale 清零）+ rederive 幂等 + lint 报告符合预期。
- [ ] lint rule 数 19→20 文档同步（lint.py docstring / SCHEMA §8.5 / AGENTS §8）。
- [ ] backlog BL-34/36 状态改 ✅ + 维护日志。

---

## 6. 风险与权衡

| 风险 | 评估 | 缓解 |
|---|---|---|
| BL-36① 改变 commit/recover 非规约态行为 | 规约态零变化（上表）；非规约态两 vault 0 命中 | rederive 幂等验证 + 四入口现有测对齐 |
| `raw_unanchored` 误报合理孤立 raw | 已接受（warning 非强制，靠人甄别） | rule severity=warning；文档说明「提示编译/可忽略」语义 |
| `.*?` 正则跨图链误伤 | 一行多图链各从 `![` 起匹，不跨链；group(2) 保留 `[^)\s]+` 防回溯 | 测覆盖 stem 含空格/`)` + 多图链 |
| 归档卡 manifest entry 与 raw_unanchored 交互 | F3 archive 对 manifest entry 的处理须核实（归档卡 raw 不应误报 orphan） | plan 核实点：archive 是否保留 manifest entry；若删 entry 导致误报，锚定集纳入归档态或排除归档 raw |
| recover av 覆盖 `""` 与 SCHEMA §8.1 L529「av 仅 origin=raw 时记」张力 | recover 是 manifest 临时态（下次 commit 重建），既有设计 | 不动（BL-11 设计），docstring 已注明 |

---

## 7. 非目标

- **不动 recover av 留空设计**（BL-11，临时态）——本设计只统一 origin/av 派生口径，不改 recover 的 av 语义。
- **不强制建模深度**（BL-37 范畴）——② 的约束是「派生自 raw 必记 sources」（事实性），非「必须分层建模」（BL-37 设计决策）。
- **不动 raw_hashes 派生**（B 根治已统一）——本设计只统一 origin/av。
- **不加 Obsidian 插件 / cron 自动同步**（BL-9 / BL-35 P3，长期）。

---

*本 spec 是 BL-34/36 实施的契约；实施计划由 writing-plans 据此产出。每处改动可追溯至 §2 设计点。*
