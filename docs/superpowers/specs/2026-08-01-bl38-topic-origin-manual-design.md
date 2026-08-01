# BL-38：纯派生 topic 卡 origin 误派生根治设计

> **状态**：设计（brainstorm 已对齐，待 spec review）
> **日期**：2026-08-01
> **触发**：BL-37 真实验收（agent-skill 课件入库，`domain-ai-agent` topic 卡）
> **相关**：[backlog BL-38](../../backlog/future-work-and-tech-debt.md)
> **基线**：pytest 227 passed + 5 skipped · lint 21 rule

---

## 1. 背景与现象

BL-37 验收时，opus subagent 把 Agent Skill 课件编译成 `source + concept×5 + topic` 知识网络。其中 `domain-ai-agent` 是一张 **topic 卡**——tag 枢纽页，聚合 5 张 concept，本身不直接对应任何 raw 原文。

manifest 的 `origin` 字段语义（[SCHEMA §8.1](../../../.claude/skills/llm-wiki/protocol/SCHEMA.md)）：

| 卡的类型 | origin 应为 |
|---|---|
| 有 `sources` 的卡（source 卡、派生自 raw 的 concept） | `<raw_path>` |
| 纯派生 / 手写卡（topic、无 raw 锚定的统领 concept） | `"manual"` |

topic 卡的 frontmatter **没有 `sources`**（正确，纯派生），`origin` 应为 `manual`。但 commit 之后 manifest 写成：

```json
{ "type": "topic",
  "origin": "raw/doc/agent-skill-harness-engineering",   // ❌ 应为 manual
  "adapter_version": "<doc.md sha256>",                  // ❌ topic 与 doc adapter 无关
  "raw_hashes": {} }
```

事后用 `--rederive-raw-hashes` 修正回 `manual`（幂等）。**根因未动**，下次 commit 纯派生 topic 还会重犯。

### 危害
1. **语义错误**：暗示 topic 卡派生自某 raw，实际是归纳。
2. **同步追踪误导**：lint 的 `raw_hashes_stale` / `raw_lost` 会以为 topic 锚定在该 raw——raw 一改就报 topic 待重编，但 topic 是纯归纳，raw 改了不该重编它。
3. **adapter_version 误挂**：给 topic 挂上 doc adapter 版本（adapter 是 raw→卡归一化器版本，topic 无归一化过程）。

---

## 2. 根因（双面）

### 2.1 engine：`fallback_raw` 分支不区分「漏记 sources」与「纯派生」

`commit_session`（compile.py:1162-1163）派生 manifest 字段：

```python
origin, raw_hashes, adapter_version = _derive_sources_fields(
    root, _normalize_sources(fm.get("sources")), fallback_raw=raw)   # raw 来自 journal 条目
```

`_derive_sources_fields`（compile.py:667-688）三分支：

```python
if sources:                                  # ① 卡有 sources
    primary = sources[0]...                  #    → origin = sources[0]   ✅
elif fallback_raw and (Path(root)/fallback_raw).exists():   # ② 误派生点
    primary = fallback_raw.replace("\\", "/")                #   → origin = journal raw
    raw_hashes = {}
else:                                                        # ③
    return ("manual", {}, "")                                #   → manual   ✅
```

分支 ② 的设计初衷是给「**漏记 sources 的 source 卡**」兜底——source 卡明明派生自某 raw，agent 在 frontmatter 忘写 sources，commit 时还能从 journal 的 `raw` 字段救回。但该分支**无法区分**两种「卡没有 sources」：

- (A) source 卡漏记 sources（该 fallback）✅
- (B) 纯派生卡本来就不该有 sources（该 manual）❌

验收时 topic 卡走进分支 ②：无 sources（对），但 journal 填了 `raw = raw/doc/agent-skill-harness-engineering`（整个 session 的 raw 就是这个 PDF），fallback_raw 命中 → origin 误设 raw 路径。

> **关键**：只有 **topic** 能凭 type 硬规则区分——SCHEMA §6.4 / §8.1 反复明定 topic 永远 `origin=manual`（枢纽页、机械 regen、无 raw 锚定的合法形态）。**concept 不能一刀切**：concept 既可能纯派生（manual），也可能派生自 raw 却漏记 sources（fallback 兜底**仍必要**）。

### 2.2 协议：journal `raw` 字段语义未钉

AGENTS §1③ 的 journal 格式只给了字段形状 `"raw": "<raw_path>"`，**没规定纯派生卡 `raw` 该留空**。agent 编排时知道「session 的 raw 是这个 PDF」，顺手给每张卡（含 topic）都填了 `raw`——对 source 卡对，对 topic 卡错，但协议没告诉 agent 区分。

两面合击：agent 错填 journal raw（2.2），engine 兜底分支照单全收（2.1）→ topic origin 误派生。

---

## 3. 目标 / 非目标

### 目标
1. **engine 兜底**：`_derive_sources_fields` 加 `card_type` 参数，`topic` → 永远 manual（四入口统一覆盖：commit / sync / recover / rederive）。
2. **协议引导**：AGENTS §1③ 钉 journal `raw` 字段语义（纯派生卡留空），让 agent 编排时就不填错。

### 非目标（YAGNI）
- **不加 lint rule**：engine 在 commit/recover 写入时即保证 topic `origin=manual`，两 vault 存量已全干净——lint 检测一个 engine 不会产生的值，收益低。与 BL-37 `isolated_source` 不同（那条是 agent 判断密集的软引导，lint 是唯一自动手段；这条是 engine 硬兜底）。
- **不 engine 兜底 concept**：concept 无「必然纯派生」的 type 保证，engine 无法仅凭 type 区分漏记 sources 与纯派生（见 §7）。

---

## 4. 设计

### 4.1 方案对比（engine 实现位置）

| 方案 | 做法 | 评价 |
|---|---|---|
| A. 调用点裁剪 | commit/recover 各加 `fallback_raw = raw if type!="topic" else None` | 改 2 处；sync/rederive 本就对、不受益；新入口要记得加，future-proof 差 |
| **B. helper type-aware（采用）** | `_derive_sources_fields` 加 `card_type` 参数，函数体首行短路 topic | 1 处真相；四入口传参一次性全覆盖；与 BL-36①③「四入口统一派生」自然延续 |
| C. 混合 | helper 断言 + 调用点裁剪 | 过度设计 |

采用 **B**。四入口在调用 helper 时**都已有含 type 的 fm 在作用域内**（已逐处核实），传参零障碍：

| 入口 | type 来源 | 现状是否传 fallback_raw | 改后行为 |
|---|---|---|---|
| commit (L1124, L1162) | `fm.get("type")` | 是 → **会误派生** | 修：topic→manual |
| recover (L1628, L1631) | `rec_fm.get("type")` | 是 → **会误派生** | 修：topic→manual |
| sync (L802, L807) | `fm.get("type")` | 否（本就 manual） | 统一：显式 manual（行为不变） |
| rederive (L1517, L1521) | `fm.get("type")` | 否（本就 manual） | 统一：显式 manual（行为不变） |

### 4.2 engine 改动（helper type-aware）

`_derive_sources_fields` 加 `card_type` 参数，函数体首行短路：

```python
def _derive_sources_fields(root, sources, fallback_raw=None, card_type=None):
    """origin / raw_hashes / adapter_version 派生（commit/sync/recover/rederive 四入口统一）。
    前置：`sources` 须为 `_normalize_sources` 归一化后的 list[str]（本 helper 不再归一，调用方负责）。
    - card_type=="topic" → 永远 manual（topic 必纯派生，SCHEMA §6.4 枢纽页机械 regen 无 raw 锚定）；
    - sources 非空：origin=sources[0]、raw_hashes=_derive_raw_hashes(sources)、av=主源 raw_type；
    - sources 空 + fallback_raw（commit/recover 传 journal raw）文件存在：origin=fallback_raw、raw_hashes={}、av=raw_type；
    - 否则：manual / {} / ''。
    recover 调后须将 av 覆盖为 ''（manifest 临时态，下次 commit 重建）。"""
    if card_type == "topic":
        return ("manual", {}, "")
    if sources:
        ...   # 原逻辑不动
```

四入口调用加 `card_type=`：

```python
# commit (L1162)
origin, raw_hashes, adapter_version = _derive_sources_fields(
    root, _normalize_sources(fm.get("sources")), fallback_raw=raw, card_type=card_type)

# sync (L807)
origin, raw_hashes, adapter_version = _derive_sources_fields(
    root, sources, card_type=fm.get("type", ""))

# recover (L1631)
rec_origin, rec_raw_hashes, _ = _derive_sources_fields(
    root, _normalize_sources(rec_fm.get("sources")), fallback_raw=entry.get("raw"),
    card_type=rec_fm.get("type", ""))

# rederive (L1521)
new_origin, new_raw_hashes, new_adapter_version = _derive_sources_fields(
    root, sources, card_type=fm.get("type", ""))
```

> `card_type` 默认 `None`：现有单测若不传则行为不变（向后兼容，不强制改全部既有测试）。

### 4.3 协议改动（AGENTS §1③，**触 protocol_version**）

AGENTS §1③ journal 格式的 `raw` 字段加语义注。措辞须自闭环（不引 BL-# / spec）：

```
   "raw": "<raw_path>",        # 仅派生自 raw 的卡填（source / 派生 concept）；纯派生卡（topic 枢纽 / 无 raw 锚定的统领 concept）留空 ""——engine 对 topic 强制 origin=manual，填了亦忽略
   "tokens": <int>, "model": "<model-name>"}
```

> 不改 SCHEMA——`origin` 字段契约（§8.1 `manual` 取值）已完备，topic 必 manual 在 §6.4/§8.1 已明定。本条只在 AGENTS 输入侧（journal）补语义，与既有输出侧契约闭合。

---

## 5. 测试策略

| 测试 | 覆盖 |
|---|---|
| `test_derive_sources_fields_topic_always_manual` | `card_type="topic"` + 各种 sources/fallback_raw 组合 → 都 `("manual", {}, "")` |
| `test_commit_topic_origin_manual_even_with_journal_raw` | **回归**（BL-38 现场复刻）：topic 卡 journal 填 raw → commit 后 manifest `origin=manual` |
| `test_recover_topic_origin_manual` | topic recover → `origin=manual`（修复 commit 不修 recover 的旧陷阱） |
| `test_concept_fallback_still_works` | concept sources 空 + journal raw → 仍 `origin=raw path`（fallback 兜底未误伤） |
| `test_rederive_topic_idempotent` | topic rederive 无变化（origin 已 manual，幂等） |

---

## 6. 触 protocol_version / 回填

- AGENTS §1③ 字节变 → `protocol_version` 变。
- 两 vault `compile.py --migrate-protocol-version <vault> --force` 回填（**只刷 pv**，不动 content_hash/origin——origin 已全干净，见下）。
- 回填后 lint `protocol_stale` 清零。

**存量现状**（已核实）：两 vault 全部 topic 卡 origin 已是 `manual`——
- vault：`domain-ai-rag` → manual ✅
- vault-test：`domain-ai-rag` + `domain-ai-agent` → manual ✅

故本批**无存量 origin 修复**，纯「防未来」。

---

## 7. 已知边界（concept residual，不兜底）

concept 卡存在同类潜在问题：一张纯派生统领 concept（该 manual）若 agent 顺手在 journal 填 raw，`fallback_raw` 同样会误派生。但 concept **无「必然纯派生」的 type 保证**——concept 也可能派生自 raw 却漏记 sources（此时 fallback 是对的），engine 无法仅凭 type 区分两者。

→ concept 的同类问题**只靠 §4.3 协议引导软约束**（AGENTS §1③ 已说「统领 concept 留空 raw」），不在 engine 兜底范围。本设计只根治 topic（唯一有 type 保证的纯派生）。

---

## 8. 验收

- **pytest**：227 → ~232（+5）passed，5 skipped 不变；无回归。
- **engine 兜底验证**：vault-test 重建 `domain-ai-agent` topic 卡 commit（或直接 rederive 现有卡），manifest `origin=manual` 即使 journal 填了 raw。
- **pv 回填**：两 vault force migrate 后 lint `protocol_stale` 清零。
- **自闭环复核**：AGENTS §1③ 改动 grep 无 `BL-#` / spec 路径引用。
