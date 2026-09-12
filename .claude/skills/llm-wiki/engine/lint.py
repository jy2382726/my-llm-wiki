#!/usr/bin/env python3
"""lint.py — vault 结构层 lint 脚本（T5e）。

由 the agent 或用户手动调用；负责可机器判别的**结构层**检查（Python 字符串能力范围内），
**以报告为主**（不阻断编译、不改卡 / raw / manifest）。**语义判断**（术语归一 / tag 合并建议 /
语义近重复 / stale 复查）由 the agent 周期性跑（AGENTS §6）。

**实现进度**：`run_lint`（29 类结构 Finding）已实现（T5e + M1 summary/topic_structure + M4 raw_lost/references_archived + Skill/vault 解耦 protocol_stale + raw_hashes_stale + raw_unanchored + isolated_source + alias_conflict + adapter_stale + BL-54/55 raw 双轴四 rule）；CLI `main`
已实现（T5f，默认跑 run_lint 报告 + 汇总）。`--refresh-topics`（F4）已实现：重生全库 topic 卡前两区
（显式写动作，调 compile._regen_topics_two_zones）。配套延期：`--fix`（破坏性自动修，首交付仅报告）。
语义层（术语归一 / tag 合并 / 语义近重复 / stale 复查）由 the agent 周期性跑（AGENTS §6），不在本脚本。

复用 compile（同目录 import）：build_link_index（broken_link 解析）/ parse_card /
load_manifest / _iter_wiki_cards。stdlib 优先（pathlib/re/datetime/fnmatch），runtime 零依赖。

检查清单（29 rule，SCHEMA §7 / §10.2 / §9 / §8 / §4.4 / §5.3 / 附录 C3/C6）：
    - orphan（0 入链 = 缺陷；topic/source 豁免；只计静态 [[wikilink]]）
    - isolated_source（source 卡无出链无入链 = 孤立；提示分层建模/融入或标 standalone；warning；BL-37；与 orphan 互补——orphan 豁免 source，本 rule 专查 source）
    - broken_link（[[x]] 经 slug 精确或 alias 大小写不敏感未命中）
    - missing_frontmatter（卡无 frontmatter 或通用必填字段缺）
    - summary（summary 含 [[ ]] 双链；缺 summary 由 missing_frontmatter 查）
    - tag_near_dup（全库 tags 大小写近重复）
    - alias_conflict（同一 alias 大小写不敏感被 ≥2 卡声明；SCHEMA §4.4 唯一性；warning；plan 前置门 + lint 日常兜底）
    - manifest_missing_entry（卡存在但 manifest 无该 slug 条目）
    - manifest_dangling_entry（manifest 有条目但卡文件缺失 或 type 不符）
    - manifest_hash_stale（卡存在 + manifest 有条目但 content_hash ≠ 磁盘卡字节（归一化行尾后字节口径）；被改未 commit 兜底；warning，BL-1；BL-26 行尾归一后纯 CRLF 漂移不再误触发）
    - conflicts_dead_link（conflicts[].card 指向不存在的 slug）
    - unresolved_conflicts（卡有非空 conflicts 字段）
    - stale（自 updated 起 > 阈值天；domain_overrides 命中用其值，否则 stale_days_default）
    - confidence_collapse（status=stable 中 >80% high → 警告；分母=stable）
    - tier1_eval_suggested（wiki/INDEX.md 行数 > 300）
    - topic_structure（type=topic 卡缺 Dataview 块 / ![[嵌入]] / 静态 [[列表]] 任一区）
    - raw_lost（卡 raw_hashes 键 ∪ origin 指向的 raw 文件不存在；全源失联=可归档候选，部分失联=警告）
    - raw_hashes_stale（raw 文件存在但 sha256 ≠ manifest 记录；raw 已改待重编；warning；与 raw_lost 互补——失联走 raw_lost 不重复报）
    - adapter_stale（卡锚定**存在** raw 的 type 指纹 ≠ manifest av 映射该项；失联豁免；warning；多源逐 type）
    - adapter_version_legacy（manifest av 为旧单值 str → 迁移提示；warning）
    - raw_unanchored（raw 文件存在但无任何卡锚定（raw_hashes/origin 均未引用）；orphan raw；warning；BL-36②；raw 视角，与 raw_lost/raw_hashes_stale 互补）
    - raw_type_unknown（raw 路径首段 ∉ 6 类封闭集；warning；BL-3）
    - references_archived（活跃卡 [[slug]] 指向归档卡；broken_link 改查 manifest 分流）
    - protocol_stale（卡 protocol_version ≠ 当前协议指纹；候选重编清单；warning；§9.4）
    - raw_tag_missing（raw frontmatter 缺其落盘形态应产出的路径轴（语义树三轴/id 目录式与扁平仅 type）；warning；BL-55；compile --sync-raw-tags 盖章）
    - raw_semantic_missing（被 source 型卡锚定的 raw 缺语义投影 tag；warning；BL-55）
    - mirror_drift（raw 语义 tag ≠ 锚定 source 卡 tags 投影现值（纯镜像不变式）；语义轴全缺时让位 raw_semantic_missing 不双报；warning；BL-55）
    - raw_prefix_collision（raw 正文出现 raw/ 或 wiki/ 前缀 inline tag——CSS 白名单压制前提被撞车；warning；BL-54）
    - raw_index_filename（目录式 raw 文件名仍为 index.md——标题化残留，三级取值链全空除外；warning）

真相源：protocol/SCHEMA.md（各 lint 规则落点）+ spec §7 + 附录 C6。
"""

from pathlib import Path
import datetime
import fnmatch
import re
import sys

from compile import (build_link_index, load_manifest, parse_card, _iter_wiki_cards,
                     _regen_topics_two_zones, _write_manifest, compute_file_hash,
                     compute_adapter_version,
                     _config_path, _parse_config_text, _collect_alias_owners,
                     _strip_fenced_blocks, _path_axes_for_raw, _semantic_axes_for_raws,
                     PROTOCOL_DIR, TEMPLATES_DIR, compute_protocol_version)


# ============================================================================
# 常量
# ============================================================================

# 通用必填 frontmatter 字段（SCHEMA §5）。
_REQUIRED_FIELDS = ("id", "type", "title", "summary", "aliases", "tags",
                    "status", "confidence", "created", "updated", "hash")

# orphan 规则豁免的 type（SCHEMA §10.2）：topic（靠 tag 覆盖度）、source（靠反链）。
_ORPHAN_EXEMPT_TYPES = ("topic", "source")

# raw type 封闭集（SCHEMA §2.5 单一源；compile._BOOTSTRAP_RAW_TYPES 镜像；契约测试兜底）。
# 注意：raw 路径首段（来源形态），与 card type 体系是两层（L3）。
_RAW_TYPES = ("web", "paper", "code", "chat", "doc", "video")

# confidence_collapse 阈值（SCHEMA §7.4 / 附录 C3）：status=stable 中 >80% high → 警告。
_COLLAPSE_RATIO = 0.80

# tier1 预警阈值（附录 C6）：INDEX.md >300 行。
_TIER1_INDEX_LINES = 300

# stale 默认阈值（SCHEMA §7.3，无 config 时 fallback）。
_STALE_DAYS_DEFAULT = 90

# 全库级 Finding 用的哨兵 slug（非某卡）。
_STAT_SLUG = "__stat__"
_INDEX_SLUG = "__index__"
_TAGS_SLUG = "__tags__"

# [[wikilink]] 提取正则：[[ 后跟非 ] 内容，再 ]]。捕获组内可能含 `|display` / `#heading`。
_WIKILINK_RE = re.compile(r"\[\[([^\]]+?)\]\]")

# 围栏代码块剥离（_strip_fenced_blocks）自 compile 移入并 import（BL-52 链口径
# 单一真相源；原 _FENCED_RE 本地正则随之删除，compile._FENCED_RE 为唯一实现）。

# topic_structure 规则用（F1 §6.4 三区）：Dataview 围栏块 / 嵌入 / 非围栏静态链接。
# Dataview 块首行 ```dataview（不区分大小写，容忍 ```dataviewjs 等）。
_DATAVIEW_RE = re.compile(r"```dataview", re.IGNORECASE)
# 核心导读嵌入 ![[slug]]（区别于静态 [[slug]]）。
_EMBED_RE = re.compile(r"!\[\[")
# 静态成员列表链接 [[slug]]（负向后顾：排除 ![[ 前缀）。
_STATIC_LINK_RE = re.compile(r"(?<!!)\[\[")


# ============================================================================
# config 解析（stale + domain_overrides；brief §5）
# ----------------------------------------------------------------------------
# compile._load_config 只解析顶层 compile_batch_limit，跳过 domain_overrides 嵌套块。
# lint 的 stale 规则需要 stale_days_default（默认 90）+ domain_overrides。
# 故 lint.py 自行解析这两个键。config 不存在/损坏 → 默认。
# ============================================================================

def _load_lint_config(vault_root) -> dict:
    """读 <vault>/config（committed），无则 templates/config.example。
    解析 stale_days_default（顶层 int，默认 90）+ domain_overrides（嵌套块，pattern→int）。
    返回 {"stale_days_default": int, "domain_overrides": {pattern: int}}。
    解析逻辑复用 compile._parse_config_text（BL-17 DRY，与 compile._load_config 同口径）。"""
    cfg = _config_path(vault_root)
    result = {"stale_days_default": _STALE_DAYS_DEFAULT, "domain_overrides": {}}
    if not cfg.exists():
        return result
    parsed = _parse_config_text(cfg.read_text(encoding="utf-8"))
    if "stale_days_default" in parsed:
        result["stale_days_default"] = parsed["stale_days_default"]
    if "domain_overrides" in parsed:
        result["domain_overrides"] = parsed["domain_overrides"]
    return result


# ============================================================================
# 辅助：链接解析 / 入链计数 / stale 阈值
# ============================================================================

def _link_target(raw):
    """从 [[...]] 捕获内容取链接目标：剥 `|display`（显示别名）与 `#heading`（块引用）。"""
    target = raw.split("|", 1)[0]   # 去显示文本
    target = target.split("#", 1)[0]  # 去块引用
    return target.strip()


def _resolve(target, slugs, alias_to_slug):
    """解析 [[target]] 到 slug；不可解析（断链）→ None。
    §4.3：先精确匹配 slug，再大小写不敏感匹配 aliases。
    冲突 alias（alias_to_slug[value] is None）→ 歧义，按 brief §4 视为"未确定命中"→
    返回 None 但调用方区分（broken_link 对歧义不报）。"""
    if target in slugs:
        return target
    low = target.lower()
    if low in alias_to_slug:
        return alias_to_slug[low]   # None 表示冲突 alias（歧义）
    return None


def _extract_links(body):
    """yield 卡 body 中每个 [[...]] 的原始捕获内容（未 resolve）。"""
    for m in _WIKILINK_RE.finditer(body):
        yield m.group(1)


def _count_inbound(cards, slugs, alias_to_slug):
    """扫所有卡 body 的 [[wikilink]]，建 slug→入链数（不计 INDEX / Dataview，只计静态 [[ ]]）。
    自指（卡链到自己）不计。仅统计可解析到具体 slug 的链（断链/歧义不计）。
    扫描前先 _strip_fenced_blocks 移除围栏代码块（SCHEMA §10.2）。"""
    inbound = {c["slug"]: 0 for c in cards}
    for c in cards:
        body = _strip_fenced_blocks(c["body"])
        for raw in _extract_links(body):
            target = _link_target(raw)
            if not target:
                continue
            resolved = _resolve(target, slugs, alias_to_slug)
            if resolved and resolved != c["slug"]:  # 排除自指；歧义(None)不计
                if resolved in inbound:
                    inbound[resolved] += 1
    return inbound


def _stale_days_for_card(tags, config):
    """卡 tags 命中某 domain_overrides 通配 → 用其值；否则 stale_days_default。
    多 pattern 命中取首个（config 仅一条，确定性可接受）。"""
    for tag in tags:
        for pat, days in config["domain_overrides"].items():
            if fnmatch.fnmatch(tag, pat):
                return days
    return config["stale_days_default"]


def _days_since(updated_str):
    """updated（YYYY-MM-DD）距今天数；不可解析 → None（不报 stale）。"""
    if not updated_str:
        return None
    try:
        d = datetime.date.fromisoformat(str(updated_str))
    except (ValueError, TypeError):
        return None
    return (datetime.date.today() - d).days


# ============================================================================
# 逐 rule 检查
# ============================================================================

def _check_missing_frontmatter(c, findings):
    """missing_frontmatter：卡无 frontmatter 或通用必填字段缺。severity=error。"""
    fm = c["fm"]
    if not fm:
        findings.append({"rule": "missing_frontmatter", "slug": c["slug"],
                         "severity": "error",
                         "msg": "卡无 frontmatter"})
        return
    missing = [f for f in _REQUIRED_FIELDS if f not in fm]
    if missing:
        findings.append({"rule": "missing_frontmatter", "slug": c["slug"],
                         "severity": "error",
                         "msg": f"缺必填字段: {', '.join(missing)}"})


def _check_summary(c, findings):
    """summary：summary 含 [[ ]] → has_wikilink（warning）。
    缺 summary 由 missing_frontmatter 统一查（summary 已入 _REQUIRED_FIELDS，免双报）。"""
    fm = c["fm"]
    if not fm:
        return
    summary = fm.get("summary")
    if isinstance(summary, str) and _WIKILINK_RE.search(summary):
        findings.append({"rule": "summary", "slug": c["slug"],
                         "severity": "warning",
                         "msg": "summary 含双链 [[ ]]（破坏 INDEX 纯文本孤儿规则 §10.2）"})


def _check_topic_structure(c, findings):
    """topic_structure：type=topic 的卡须含三区（Dataview 围栏块 + ![[嵌入]] + 非围栏静态 [[]]）。
    缺任一 → warning（SCHEMA §6.4 / spec §5.5）。复用 _strip_fenced_blocks 区分围栏内外：
    ① Dataview 块查原始 body；②③ 嵌入与静态链接查去围栏后的 body（嵌入/静态均在正文区）。"""
    if not c["fm"] or c["fm"].get("type") != "topic":
        return
    body = c["body"]
    issues = []
    if not _DATAVIEW_RE.search(body):
        issues.append("缺 Dataview 围栏块")
    non_fenced = _strip_fenced_blocks(body)
    if not _EMBED_RE.search(non_fenced):
        issues.append("缺核心导读嵌入 ![[ ]]")
    if not _STATIC_LINK_RE.search(non_fenced):
        issues.append("缺静态成员列表 [[ ]]")
    if issues:
        findings.append({"rule": "topic_structure", "slug": c["slug"],
                         "severity": "warning",
                         "msg": "topic 三区结构不完整：" + "；".join(issues)})


def _check_orphan(c, inbound, findings):
    """orphan：非 topic/source 型且 0 入链 = 缺陷。severity=warning。
    缺 frontmatter 的卡跳过（missing_frontmatter 已报，不重复 orphan，B5）。"""
    if not c["fm"]:
        return
    ctype = c["fm"].get("type", "")
    if ctype in _ORPHAN_EXEMPT_TYPES:
        return
    if inbound.get(c["slug"], 0) == 0:
        findings.append({"rule": "orphan", "slug": c["slug"],
                         "severity": "warning",
                         "msg": f"0 入链（type={ctype or '未知'}，非 topic/source 豁免）"})


def _check_isolated_source(c, inbound, findings):
    """isolated_source：source 卡全卡 [[slug]] 出链 == 0 且入链 == 0 → warning（BL-37）。
    提示 agent 评估分层建模（AGENTS §1②b）/ 网络融入（§1②c）。与 orphan 不同——
    orphan（§10.2）豁免 source（靠被反链衡量）；本 rule 专查 source 连接度。
    standalone: true 声明独立主题（如 aorijing 评估报告）豁免。签名同构 _check_orphan。"""
    if not c["fm"] or c["fm"].get("type") != "source":
        return
    if c["fm"].get("standalone") == "true":               # 豁免（字符串，parse_card 不解析 bool）
        return
    outlinks = list(_extract_links(_strip_fenced_blocks(c["body"])))  # 全卡出链（去围栏）
    if not outlinks and inbound.get(c["slug"], 0) == 0:   # 无出链且无入链
        findings.append({"rule": "isolated_source", "slug": c["slug"],
                         "severity": "warning",
                         "msg": "source 卡孤立（无出链/入链）：评估分层建模或网络融入，或标 standalone: true 声明独立主题"})


def _check_broken_link(c, slugs, alias_to_slug, archived_slugs, findings):
    """broken_link：[[x]] 经 slug 精确或 alias 大小写不敏感未命中。severity=error。
    冲突 alias（歧义）不报 broken_link（保守，brief §4）。
    F3：target 是 archived slug（manifest archived=true）→ 报 references_archived（非 broken_link）。
    扫描前先 _strip_fenced_blocks 移除围栏代码块（SCHEMA §10.2；与 _count_inbound
    入链计数对称，Dataview 块内 [[link]] 不计静态出链）。"""
    body = _strip_fenced_blocks(c["body"])
    seen = set()  # 同卡同 target 去重（A11：报全部断链，不 early return 刷屏）
    for raw in _extract_links(body):
        target = _link_target(raw)
        if not target or target in seen:
            continue
        if target in slugs:
            continue
        low = target.lower()
        if low in alias_to_slug:
            continue  # 解析命中（含歧义 None 哨兵，保守不报）
        seen.add(target)
        if target in archived_slugs:
            findings.append({"rule": "references_archived", "slug": c["slug"],
                             "severity": "warning",
                             "msg": f"引用归档卡 [[{target}]]（已移至 archive/）"})
        else:
            findings.append({"rule": "broken_link", "slug": c["slug"],
                             "severity": "error",
                             "msg": f"断链 [[{target}]] 未命中现存卡 / alias"})


def _check_conflicts(c, slugs, findings):
    """conflicts_dead_link（conflicts[].card 指向不存在 slug；warning）
    + unresolved_conflicts（卡有非空 conflicts；info）。"""
    conflicts = c["fm"].get("conflicts")
    if not conflicts or not isinstance(conflicts, list):
        return
    findings.append({"rule": "unresolved_conflicts", "slug": c["slug"],
                     "severity": "info",
                     "msg": f"卡有 {len(conflicts)} 条未决 conflicts"})
    for entry in conflicts:
        if isinstance(entry, dict):
            ref = entry.get("card", "")
            if ref and ref not in slugs:
                findings.append({"rule": "conflicts_dead_link", "slug": c["slug"],
                                 "severity": "warning",
                                 "msg": f"conflicts 引用已删卡 [[{ref}]]"})


def _check_stale(c, config, findings):
    """stale：自 updated 起 > 阈值天（domain_overrides 命中用其值，否则 default）。
    纯时间驱动；confidence=high 子集在 msg 标"高危复查"。severity=warning。"""
    days = _days_since(c["fm"].get("updated", ""))
    if days is None:
        return
    threshold = _stale_days_for_card(_card_tags(c["fm"]), config)
    if days > threshold:
        extra = "（高危复查：confidence=high）" if c["fm"].get("confidence") == "high" else ""
        findings.append({"rule": "stale", "slug": c["slug"],
                         "severity": "warning",
                         "msg": f"自 updated 起 {days} 天 > 阈值 {threshold}{extra}"})


def _card_tags(fm):
    """从 frontmatter 取 tags（list[str]）；容忍标量 / 缺失 → list。"""
    tags = fm.get("tags", [])
    if isinstance(tags, str):
        return [tags]
    if isinstance(tags, list):
        return [str(t) for t in tags]
    return []


def _check_tag_near_dup(cards, findings):
    """tag_near_dup：全库 tags 大小写近重复（domain/AI vs domain/ai）。severity=warning。
    同一 lower 形式有 ≥2 种原始拼写 → 报告。"""
    by_lower = {}  # lower_tag -> set(原始拼写)
    for c in cards:
        for t in _card_tags(c["fm"]):
            by_lower.setdefault(t.lower(), set()).add(t)
    for low, variants in by_lower.items():
        if len(variants) >= 2:
            findings.append({"rule": "tag_near_dup", "slug": _TAGS_SLUG,
                             "severity": "warning",
                             "msg": f"tag 大小写近重复: {' vs '.join(sorted(variants))}"})


def _check_alias_conflict(vault_root, findings):
    """alias_conflict：同一 alias（大小写不敏感）被 ≥2 张卡声明 → warning（SCHEMA §4.4 唯一性）。
    plan 前置门已检测（剔除冲突卡 raw 出 to_compile）；本 rule 是 lint 日常兜底——堵「落盘后
    lint 看不见」盲区（plan-only 检测的补充）。报而不拦（与 plan「不阻断整批」一致）。
    一条 alias 一个 finding（≥3 卡同 alias 合并报，不拆 pair）；slug 取冲突卡之一做锚。"""
    owners = _collect_alias_owners(vault_root)
    for al_lower, owner_list in owners.items():
        unique = sorted(set(owner_list))
        if len(unique) >= 2:
            cards_str = " / ".join(f"[[{s}]]" for s in unique)
            findings.append({"rule": "alias_conflict", "slug": unique[0],
                             "severity": "warning",
                             "msg": f"alias 冲突：「{al_lower}」被 {cards_str} 同时声明（SCHEMA §4.4 唯一性）"})


def _check_manifest_missing(cards, manifest, findings):
    """manifest_missing_entry：卡存在但 manifest 无该 slug 条目。severity=warning。"""
    for c in cards:
        if c["slug"] not in manifest:
            findings.append({"rule": "manifest_missing_entry", "slug": c["slug"],
                             "severity": "warning",
                             "msg": "卡存在但 manifest 未登记（请跑 compile.py --sync）"})


def _check_manifest_dangling(cards, manifest, findings):
    """manifest_dangling_entry：manifest 有条目但卡文件缺失，或 type 与卡不符。severity=warning。
    注：manifest 无 dir 字段；type↔dir 1:1（SCHEMA §2），查 type 即等价查 dir（C2）。
    F3：archived=true 条目跳过（归档卡在 archive/ 不在 wiki/，非 dangling）。"""
    cards_by_slug = {c["slug"]: c for c in cards}
    for slug, entry in manifest.items():
        if isinstance(entry, dict) and entry.get("archived"):
            continue                    # F3：归档卡在 archive/ 不在 wiki/，非 dangling
        if slug not in cards_by_slug:
            findings.append({"rule": "manifest_dangling_entry", "slug": slug,
                             "severity": "warning",
                             "msg": "manifest 有条目但卡文件缺失"})
            continue
        fm_type = cards_by_slug[slug]["fm"].get("type", "")
        man_type = entry.get("type", "") if isinstance(entry, dict) else ""
        if man_type and fm_type and man_type != fm_type:
            findings.append({"rule": "manifest_dangling_entry", "slug": slug,
                             "severity": "warning",
                             "msg": f"manifest type({man_type}) 与卡 type({fm_type}) 不符"})


def _check_manifest_hash_stale(cards, manifest, findings):
    """manifest_hash_stale：卡在 wiki/ + manifest 有 dict 条目 + content_hash 存在
    且 ≠ 磁盘卡字节 hash（归一化行尾后字节，compute_file_hash 口径，L24）。severity=warning（BL-1）。
    archived 卡不在 cards（_iter_wiki_cards 扫 wiki/），自然豁免（与 dangling 一致）；
    manual 卡（raw_hashes={}）也查——content_hash 须与磁盘一致。"""
    for c in cards:
        entry = manifest.get(c["slug"])
        if not isinstance(entry, dict):
            continue                          # missing/dangling 另有 rule 报
        man_hash = entry.get("content_hash")
        if not man_hash:
            continue                          # 无 content_hash（异常条目）不报，避免噪音
        if compute_file_hash(c["path"]) != man_hash:
            findings.append({"rule": "manifest_hash_stale", "slug": c["slug"],
                             "severity": "warning",
                             "msg": "manifest content_hash ≠ 磁盘卡字节（被改未 commit）"})


def _check_raw_lost(manifest, vault_root, findings):
    """raw_lost：卡 raw_hashes 键 ∪ origin（≠manual）指向的 raw 文件不存在 → finding（F3）。
    检查集为并集（origin 与 raw_hashes 同文件天然去重不双报）；「全源失联」判定基数 = 并集。
    origin 扩查消「rederive 后失联源除名、origin 悬空」的静默缺口。manual 卡
    （并集空）不涉及。severity=warning。扫描 manifest 条目（不扫 wiki 卡）。"""
    root = Path(vault_root)
    for slug, entry in manifest.items():
        if not isinstance(entry, dict):
            continue
        if entry.get("archived"):
            continue  # 已归档卡不报 raw_lost
        check_set = set(entry.get("raw_hashes", {}).keys())
        origin = entry.get("origin")
        if origin and origin != "manual":
            check_set.add(origin)
        if not check_set:
            continue  # manual 卡不涉及
        lost = [rp for rp in check_set if not (root / rp).exists()]
        if not lost:
            continue
        if len(lost) == len(check_set):
            findings.append({"rule": "raw_lost", "slug": slug,
                             "severity": "warning",
                             "msg": f"raw 全源失联（{', '.join(sorted(lost))}）→ 可归档候选（--archive）"})
        else:
            findings.append({"rule": "raw_lost", "slug": slug,
                             "severity": "warning",
                             "msg": f"raw 部分失联（{', '.join(sorted(lost))}）→ 仅警告，不归档"})


def _check_raw_hashes_stale(manifest, vault_root, findings):
    """raw_hashes_stale：卡 raw_hashes 键指向的 raw 文件**存在**但 sha256 ≠ manifest 记录
    （compute_file_hash 归一 LF 口径，与 commit 落盘口径一致）→ warning。
    raw 失联（文件不存在）走 raw_lost，不重复报（本 rule 只管「文件在但内容对不上」）。
    manual 卡（raw_hashes={}）不涉及。双覆盖：① 用户改 raw（sha256 变）；
    ② manifest 记录漂移（raw 没改但记录错）——都报。slug=卡 slug（「该卡的 raw 过期」）。
    severity=warning（与 raw_lost / manifest_hash_stale 一致）。"""
    root = Path(vault_root)
    for slug, entry in manifest.items():
        if not isinstance(entry, dict):
            continue
        if entry.get("archived"):
            continue  # 已归档卡不报（与 raw_lost 一致）
        raw_hashes = entry.get("raw_hashes", {})
        if not raw_hashes:
            continue  # manual 卡不涉及
        stale = []
        for rp, recorded_hash in raw_hashes.items():
            p = root / rp
            if not p.exists():
                continue  # 失联走 raw_lost，不重复报
            if compute_file_hash(p) != recorded_hash:
                stale.append(rp)
        if stale:
            findings.append({"rule": "raw_hashes_stale", "slug": slug,
                             "severity": "warning",
                             "msg": f"raw 已改，source 卡待重编（跑 compile --plan）：{', '.join(stale)}"})


def _check_adapter_stale(manifest, vault_root, findings):
    """adapter_stale：卡锚定的**存在** raw 的 type 对应 adapter 当前指纹 ≠ manifest
    adapter_version 映射该项 → warning（adapter 文档改动后存量卡待重编；与 --plan
    双比对同判据）。多源卡逐 type 比对，任一失配即报。**失联豁免**：raw 文件不存在
    则跳过该 raw（对齐 raw_hashes_stale「失联走 raw_lost 不重复报」——防「主源已删
    × origin 无存在性检查」的永久误报镜像）。旧单值 str 格式走
    adapter_version_legacy，本 rule 不报（分流防双报）。manual 卡（无锚定 raw）/
    archived 跳过；adapter 文件缺失（cur ""==映射值 ""）不报；映射缺键一律报。"""
    root = Path(vault_root)
    for slug, entry in manifest.items():
        if not isinstance(entry, dict) or entry.get("archived"):
            continue
        recorded = entry.get("adapter_version", {})
        if isinstance(recorded, str):
            continue  # 旧格式走 adapter_version_legacy
        raw_paths = set(entry.get("raw_hashes", {}).keys())
        origin = entry.get("origin")
        if origin and origin != "manual":
            raw_paths.add(origin)
        if not raw_paths:
            continue  # manual 卡不涉及
        stale_types = set()
        for rp in raw_paths:
            parts = rp.split("/")
            if len(parts) < 2:
                continue
            if not (root / rp).exists():
                continue  # 失联走 raw_lost，不重复报
            t = parts[1]
            if recorded.get(t) != compute_adapter_version(PROTOCOL_DIR / "adapters", t):
                stale_types.add(t)
        if stale_types:
            findings.append({"rule": "adapter_stale", "slug": slug,
                             "severity": "warning",
                             "msg": f"adapter 已改（{', '.join(sorted(stale_types))}），卡待重编（跑 compile --plan）"})


def _check_adapter_version_legacy(manifest, findings):
    """adapter_version_legacy：manifest 条目 adapter_version 为 str（旧单值格式，含 ""）
    → warning，提示一次性迁移。新格式恒映射（manual/topic/entity 为 {}），str 检测
    无歧义；`--rederive-raw-hashes` 迁移后永久 0。archived 跳过。"""
    for slug, entry in manifest.items():
        if not isinstance(entry, dict) or entry.get("archived"):
            continue
        if isinstance(entry.get("adapter_version", {}), str):
            findings.append({"rule": "adapter_version_legacy", "slug": slug,
                             "severity": "warning",
                             "msg": "manifest adapter_version 为旧单值格式，"
                                    "跑 compile --rederive-raw-hashes 一次性迁移"})


def _check_raw_unanchored(manifest, vault_root, findings):
    """raw_unanchored：raw 文件存在但无任何卡锚定（raw_hashes/origin 均未引用）→ warning。
    防 orphan raw 再现（派生卡漏 sources → raw 无主，BL-36②）。raw 视角，与 raw_lost
    （卡→raw 不存在）、raw_hashes_stale（卡→raw 内容变）互补。slug=raw 相对路径。
    边界：刚 ingest 未 compile 的 raw 也会报（提示编译信号，agent 可忽略）。"""
    root = Path(vault_root)
    anchored = set()
    for slug, entry in manifest.items():
        if not isinstance(entry, dict):
            continue
        anchored.update(entry.get("raw_hashes", {}).keys())
        origin = entry.get("origin")
        if origin and origin != "manual":
            anchored.add(origin)
    raw_dir = root / "raw"
    if not raw_dir.exists():
        return
    for p in raw_dir.rglob("*.md"):
        if "images" in p.parts:
            continue
        rel = p.relative_to(root).as_posix().replace("\\", "/")
        if rel not in anchored:
            findings.append({"rule": "raw_unanchored", "slug": rel,
                             "severity": "warning",
                             "msg": f"raw 无卡锚定（未进任何卡 sources/raw_hashes）：{rel}"})


def _check_raw_type_unknown(vault_root, findings):
    """raw_type_unknown：raw 路径首段 ∉ 6 类封闭集 → warning。severity=warning（BL-3）。
    扫 raw/**/*.md，取首段（raw/<type>/...）判 ∈ _RAW_TYPES；同一 rtype 去重只报一次。
    SCHEMA §2.5。与 _check_raw_lost 同构（接 vault_root + mutate findings，不需 cards）。

    Edge case：直接落 raw/ 根（无 <type> 子目录）的 md（如 raw/foo.md）→ parts[0]="foo.md"
    被按 unknown type 报、slug=foo.md（属结构错放，行为合理；约定 raw 必须落在 <type>/ 下）。"""
    raw_root = Path(vault_root) / "raw"
    if not raw_root.exists():
        return
    seen = set()
    for p in raw_root.rglob("*.md"):
        parts = p.relative_to(raw_root).parts
        if not parts:
            continue
        rtype = parts[0]
        if rtype in _RAW_TYPES or rtype in seen:
            continue
        seen.add(rtype)
        findings.append({
            "slug": rtype,
            "rule": "raw_type_unknown",
            "severity": "warning",
            "msg": f"raw type '{rtype}' ∉ 封闭 6 类 {_RAW_TYPES}（SCHEMA §2.5）"
        })


def _check_confidence_collapse(cards, findings):
    """confidence_collapse：status=stable 中 >80% high → 警告（分母=stable，排除 draft）。
    severity=warning。全库级，slug 用哨兵。"""
    stable = [c for c in cards if c["fm"].get("status") == "stable"]
    if not stable:
        return
    high = sum(1 for c in stable if c["fm"].get("confidence") == "high")
    ratio = high / len(stable)
    if ratio > _COLLAPSE_RATIO:
        findings.append({"rule": "confidence_collapse", "slug": _STAT_SLUG,
                         "severity": "warning",
                         "msg": (f"confidence 防塌缩警告：stable 卡 {high}/{len(stable)} "
                                 f"({ratio:.0%}) 为 high > {_COLLAPSE_RATIO:.0%}")})


def _check_tier1_index(root, findings):
    """tier1_eval_suggested：wiki/INDEX.md 行数 > 300 → 建议评估 Tier 1。severity=info。"""
    idx = root / "wiki" / "INDEX.md"
    if not idx.exists():
        return
    try:
        n = len(idx.read_text(encoding="utf-8").splitlines())
    except OSError:
        return
    if n > _TIER1_INDEX_LINES:
        findings.append({"rule": "tier1_eval_suggested", "slug": _INDEX_SLUG,
                         "severity": "info",
                         "msg": f"INDEX.md {n} 行 > {_TIER1_INDEX_LINES}，建议评估 Tier 1"})


def _check_protocol_stale(cards, manifest, findings):
    """protocol_stale：卡在 wiki/ + manifest 有 dict 条目 + protocol_version ≠ 当前。
    severity=warning。落后卡 = 候选重编清单（§9.4）。条目无 protocol_version（异常 / 老格式）
    亦报（msg 区分，两分支均指向候选重编——不提供一键 migrate：协议变更性质不同，盲刷
    protocol_version 会掩盖该重编的卡，见 BL-31）。"""
    current = compute_protocol_version()
    for c in cards:
        entry = manifest.get(c["slug"])
        if not isinstance(entry, dict):
            continue
        pv = entry.get("protocol_version")
        if pv != current:
            msg = ("无 protocol_version（老格式？候选重编：compile --commit 补字段）"
                   if not pv else
                   "protocol_version 落后于当前协议（候选重编）")
            findings.append({"rule": "protocol_stale", "slug": c["slug"],
                             "severity": "warning", "msg": msg})


# ============================================================================
# run_lint（入口）
# ============================================================================

def run_lint(vault_root) -> list:
    """对 vault 全库跑结构层 lint，返回 list[Finding]（dict，字段 rule/slug/msg/severity）。
    以报告为主（不阻断编译）。复用 compile.build_link_index / parse_card / load_manifest /
    _iter_wiki_cards。

    Finding = {"rule": str, "slug": str, "msg": str, "severity": str}
    severity ∈ {"error", "warning", "info"}。
    """
    root = Path(vault_root)
    findings = []

    # 收集全库卡（slug / dir / fm / body / path）
    cards = []
    for slug, tdir, fm in _iter_wiki_cards(root):
        path = root / "wiki" / tdir / f"{slug}.md"
        try:
            _, body = parse_card(str(path))
        except Exception:
            body = ""
        cards.append({"slug": slug, "dir": tdir, "fm": fm, "body": body, "path": path})

    slugs = {c["slug"] for c in cards}
    _slugs_idx, alias_to_slug = build_link_index(root)

    # 入链计数（orphan 用）
    inbound = _count_inbound(cards, slugs, alias_to_slug)

    # config（stale 阈值）
    config = _load_lint_config(root)

    # manifest + archived_slugs（broken_link 查归档卡用，F3）
    manifest = load_manifest(root)
    archived_slugs = {s for s, e in manifest.items()
                      if isinstance(e, dict) and e.get("archived")}

    # 逐卡 rule
    for c in cards:
        _check_missing_frontmatter(c, findings)
        _check_summary(c, findings)
        _check_topic_structure(c, findings)
        _check_orphan(c, inbound, findings)
        _check_isolated_source(c, inbound, findings)   # BL-37：source 连接度兜底
        _check_broken_link(c, slugs, alias_to_slug, archived_slugs, findings)
        _check_conflicts(c, slugs, findings)
        _check_stale(c, config, findings)

    # 全库级 rule
    _check_tag_near_dup(cards, findings)
    _check_alias_conflict(root, findings)   # SCHEMA §4.4：alias 唯一性 lint 兜底（plan 前置门补充）
    _check_manifest_missing(cards, manifest, findings)
    _check_manifest_dangling(cards, manifest, findings)
    _check_manifest_hash_stale(cards, manifest, findings)   # BL-1
    _check_raw_lost(manifest, root, findings)
    _check_raw_hashes_stale(manifest, root, findings)
    _check_adapter_stale(manifest, root, findings)   # BL-50：av 陈旧盲区（lint 0 ≠ plan 0）
    _check_adapter_version_legacy(manifest, findings)   # BL-60：旧格式迁移提示
    _check_raw_unanchored(manifest, root, findings)   # BL-36②：raw 视角查孤立 raw
    _check_confidence_collapse(cards, findings)
    _check_tier1_index(root, findings)
    _check_protocol_stale(cards, manifest, findings)
    _check_raw_type_unknown(root, findings)   # BL-3：raw type 封闭护栏
    _check_raw_tag_missing(root, findings)        # BL-55：raw 路径轴分档缺失
    _check_raw_semantic_missing(root, findings)   # BL-55：anchored 语义轴缺失
    _check_mirror_drift(root, findings)           # BL-55：语义轴 ≢ 投影（纯镜像不变式）
    _check_raw_prefix_collision(root, findings)   # BL-54：白名单前缀撞车兜底
    _check_raw_index_filename(root, findings)      # 文件名未标题化残留（防复发兜底层）

    return findings


def _ensure_utf8_stdio():
    """跨平台强制 stdout/stderr UTF-8（BL-25）：不判断平台，统一 utf-8——
    Linux/Mac 本就 utf-8 则无变化，Windows GBK 则修正。reconfigure 不可用 /
    stream 已关闭 / 重定向到非 TextIOWrapper 时静默跳过，绝不阻塞脚本逻辑。"""
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


def main(argv) -> int:
    """CLI 路由：默认 run_lint 报告；--fix 首交付仅报告不修（配套延期）；
    --refresh-topics（F4）重生全库 topic 卡前两区（显式写动作）。

    argv = list[str]（不含脚本名，sys.argv[1:]）。
    退出码：0=报告 / refresh 完成（不阻断）；1=未知 flag。
    vault_root 推断：最后一个非 flag 位置参数；缺省 = cwd。"""
    _ensure_utf8_stdio()
    positionals, has_fix, has_refresh, has_unknown = _parse_lint_argv(list(argv))

    # --refresh-topics（F4 手动入口 · 显式写动作）：调 compile._regen_topics_two_zones
    # 重生全库 topic 卡前两区 + 同步 manifest content_hash。
    if has_refresh:
        vault_root = positionals[-1] if positionals else str(Path.cwd())
        changed = _regen_topics_two_zones(vault_root)
        if changed:
            manifest = load_manifest(vault_root)
            for slug, new_hash in changed.items():
                if slug in manifest:
                    manifest[slug]["content_hash"] = new_hash
            _write_manifest(vault_root, manifest)
        names = ", ".join(sorted(changed)) if changed else "无"
        print(f"--refresh-topics: 重生 {len(changed)} 张 topic 卡的前两区（{names}）。")
        return 0

    if has_unknown:
        print(_LINT_USAGE)
        return 1

    if has_fix:
        print("--fix 破坏性自动修配套延期，首交付仅报告。")

    vault_root = positionals[-1] if positionals else str(Path.cwd())
    findings = run_lint(vault_root)
    _print_findings(findings)
    return 0


_LINT_USAGE = """\
用法: lint.py [--fix] [--refresh-topics] [vault_path]
  (默认) [vault]          跑结构层 lint，输出 findings + 汇总（报告为主，不阻断）
  --fix [vault]           破坏性自动修配套延期，首交付仅报告
  --refresh-topics [vault]  重生全库 topic 卡前两区（zone①静态列表 + ②Dataview，F4）
                           显式写动作：改 wiki/topics/*.md + 同步 manifest content_hash；
                           zone③导读嵌入不触碰。两入口之一（另一为 compile.py --commit 自动）。
vault_path 缺省 = 当前目录。退出码：0=完成；1=未知 flag。"""


def _parse_lint_argv(args):
    """拆 argv 为 (positionals, has_fix, has_refresh, has_unknown)。"""
    positionals = []
    has_fix = has_refresh = has_unknown = False
    for a in args:
        if a == "--fix":
            has_fix = True
        elif a == "--refresh-topics":
            has_refresh = True
        elif a.startswith("--"):
            has_unknown = True
        else:
            positionals.append(a)
    return positionals, has_fix, has_refresh, has_unknown


def _print_findings(findings):
    """逐条打印 finding（rule | slug | severity | msg）+ severity 汇总计数。"""
    print(f"== lint 结果（共 {len(findings)} 条）==")
    for f in findings:
        print(f"[{f['severity']}] {f['rule']} | {f['slug']} | {f['msg']}")
    counts = {}
    for f in findings:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1
    parts = [f"{sev}: {n}" for sev, n in sorted(counts.items())]
    print("汇总: " + (", ".join(parts) if parts else "无 finding"))


def _fm_tags_set(fm) -> set:
    tags = fm.get("tags", [])
    return set([tags] if isinstance(tags, str) else (tags or []))


def _iter_raw_md(vault_root):
    """raw md 迭代（跳 images；raw_tag_missing 等共用；raw_unanchored 同型）。"""
    raw_dir = Path(vault_root) / "raw"
    if not raw_dir.exists():
        return
    for p in raw_dir.rglob("*.md"):
        if "images" in p.parts:
            continue
        yield p, p.relative_to(vault_root).as_posix()


def _check_raw_tag_missing(vault_root, findings):
    """raw_tag_missing：raw frontmatter 缺其形态应产出的路径轴（BL-55；spec §5.2 分档——
    语义树需三轴，id 目录式/扁平仅需 type）。新落盘未 commit 的 raw 窗口期会报
    （已知良性——SOP lint 验收在 commit 后）。"""
    for p, rel in _iter_raw_md(vault_root):
        try:
            expected = _path_axes_for_raw(rel)
        except ValueError:
            continue
        try:
            fm, _ = parse_card(str(p))
        except Exception:
            continue
        missing = [t for t in expected if t not in _fm_tags_set(fm)]
        if missing:
            findings.append({"rule": "raw_tag_missing", "slug": rel, "severity": "warning",
                             "msg": f"raw 缺路径轴 {', '.join(missing)}（compile --sync-raw-tags 盖章）"})


def _check_raw_semantic_missing(vault_root, findings):
    """raw_semantic_missing：被 source 型卡锚定的 raw 缺语义投影（BL-55；spec §5.3）。
    判据 = _semantic_axes_for_raws 键集（type=source 反查）——未编译 raw 零噪声。"""
    root = Path(vault_root)
    for rel, expected in sorted(_semantic_axes_for_raws(vault_root).items()):
        if not expected or not (root / rel).exists():
            continue
        try:
            fm, _ = parse_card(str(root / rel))
        except Exception:
            continue
        if not (set(expected) & _fm_tags_set(fm)):
            findings.append({"rule": "raw_semantic_missing", "slug": rel, "severity": "warning",
                             "msg": f"已锚定 raw 缺语义轴 {', '.join(expected)}（commit/盖章恢复）"})


def _check_mirror_drift(vault_root, findings):
    """mirror_drift：raw 语义 tag ≠ 锚定 source 卡 tags 投影现值（BL-55 纯镜像不变式）。
    部分漂移/多出才报——抓手改 raw / 管线 bug / 卡 tags 演进后未盖章；语义轴**全缺**
    （got 空）让位 raw_semantic_missing，不双报（审查 C1 裁决）。"""
    root = Path(vault_root)
    for rel, expected in sorted(_semantic_axes_for_raws(vault_root).items()):
        if not (root / rel).exists():
            continue
        try:
            fm, _ = parse_card(str(root / rel))
            axes = _path_axes_for_raw(rel)
        except Exception:
            continue
        got = _fm_tags_set(fm) - set(axes)
        if got and got != set(expected):
            extra, lack = sorted(got - set(expected)), sorted(set(expected) - got)
            findings.append({"rule": "mirror_drift", "slug": rel, "severity": "warning",
                             "msg": f"语义轴漂移（多: {','.join(extra) or '—'} / 少: {','.join(lack) or '—'}）"
                                    "——--sync-raw-tags 重同步；语义诉求改锚定卡 tags"})


_RAW_INLINE_PREFIX_RE = re.compile(r"#((?:raw|wiki)/[0-9A-Za-z_一-鿿/-]+)")


def _check_raw_prefix_collision(vault_root, findings):
    """raw_prefix_collision：raw 正文出现 raw/ 或 wiki/ 前缀 inline tag（BL-54 CSS 白名单
    漏网兜底——真 tag 只活在 frontmatter）。fenced 块内字面量不计（_strip_fenced_blocks）。"""
    for p, rel in _iter_raw_md(vault_root):
        try:
            _, body = parse_card(str(p))
        except Exception:
            continue
        for m in _RAW_INLINE_PREFIX_RE.finditer(_strip_fenced_blocks(body)):
            findings.append({"rule": "raw_prefix_collision", "slug": rel, "severity": "warning",
                             "msg": f"raw 正文 inline tag 撞白名单前缀 #{m.group(1)}"})


def _check_raw_index_filename(vault_root, findings):
    """raw_index_filename：raw 文件名仍为 index.md → 未走标题命名（目录式约定文件名=标题；
    三级取值全空的兜底文件由此点名，人工命名后消失）。扁平合法名是 <id>.md，故凡
    index.md 一律报。"""
    for p, rel in _iter_raw_md(vault_root):
        if p.name == "index.md":
            findings.append({"rule": "raw_index_filename", "slug": rel, "severity": "warning",
                             "msg": "文件名未标题化（取值链 title→h1→目录名；兜底文件待人工命名）"})


if __name__ == "__main__":
    import sys
    sys.exit(main(sys.argv[1:]))
