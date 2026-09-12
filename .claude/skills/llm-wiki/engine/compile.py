#!/usr/bin/env python3
"""compile.py — vault 编译器胶水脚本（T5 实现：薄胶水函数 + CLI 路由）。

由 the agent（Claude Code / Codex / openclaw 等）按 protocol/AGENTS.md 四段工作流调用；
负责 sha256 增量、待编译清单生成、alias 预检、原子提交（manifest / INDEX / log）。

**实现进度**：`parse_card`（T5a，frontmatter 解析，stdlib 极简 YAML）+ `--plan`/`--sync` 双比对
核心（T5b：compute_file_hash / compute_adapter_version / load_manifest / build_link_index /
sync_manifest / plan_compile）+ `regen_index`（T5c）+ `commit_session`（T5d）+ CLI `main`（T5f，
路由 + 退出码）均已实现。结构层 lint 在独立 `lint.py`（T5e，run_lint + 15 rule）。

CLI（spec 附录 C7 / SCHEMA §8）：
    compile.py --plan [path]            # 算每 raw 的 sha256 + adapter_version，与 manifest 比对输出待编译清单；alias 唯一性预检（SCHEMA §4.4）
    compile.py --commit <sid>           # 读 session journal 作变更集；提交校验通过后原子更新 manifest/INDEX/log，清空 journal
    compile.py --sync                   # 新出现的 wiki 卡注册进 manifest（source 卡按 frontmatter sources 建 raw_hashes，manual 卡 origin=manual/raw_hashes={}）
    compile.py --archive [--apply]      # 归档 raw 失联的单源卡到 archive/（F3 · dry-run / --apply 执行）
    compile.py --restore <slug>         # 恢复归档卡到 wiki/（F3）
    compile.py --recover [path]         # 崩溃恢复：收敛 manifest 到与磁盘一致态（附录 C2 v1.6 · F7 · 实现中，main 友好提示）
    compile.py --rename <old> <new>     # slug 改名：迁移 manifest 条目 + 全库替换双链 + 旧 slug 入 aliases（SCHEMA §4.2 · F6 · 实现中，main 友好提示）

退出码：0=成功/无事；1=用法错误/未知/配套延期；2=batch 超限；3=journal 残留。

约定：相对产品 repo 根执行（`python .claude/skills/llm-wiki/engine/compile.py ... <vault>`，cwd = repo 根，`<vault>` 是位置参数）。
真相源：protocol/AGENTS.md（协议）+ protocol/SCHEMA.md（卡片契约）+ spec v1.3。
"""

from pathlib import Path
import datetime
import hashlib
import itertools
import json
import os
import re
import sys

from ingest_front import sanitize_filename, derive_raw_title   # BL-57：文件名标题化纯函数（ingest_front 保持独立）


# ---- Skill 内路径常量（cwd 无关，相对 __file__）------------------------------
# engine 在 .claude/skills/llm-wiki/engine/；protocol/ 与 templates/ 是其兄弟目录。
_ENGINE_DIR = Path(__file__).resolve().parent
PROTOCOL_DIR = _ENGINE_DIR.parent / "protocol"     # AGENTS.md / SCHEMA.md / adapters/
TEMPLATES_DIR = _ENGINE_DIR.parent / "templates"   # config.example 等 bootstrap 种子

# config DEFAULTS（partial override 的基底；vault/config 覆盖之）。
# model / api_endpoint 无默认（agent / env 注入），不在此。
_CONFIG_DEFAULTS = {
    "compile_batch_limit": 10,
    "stale_days_default": 90,
    "domain_overrides": {},
}


# ---- parse_card（T5a）-----------------------------------------------------------
# 极简 YAML frontmatter 解析（stdlib，runtime 零依赖）。
# 覆盖 SCHEMA §5/§6 真实卡 frontmatter 子集：标量 / 带引号标量（含冒号）/
# inline 列表 / block 列表（标量或对象元素）/ 对象数组（conflicts）/ 中文值 / 空字符串。
# key 判据用 colon-SPACE（YAML 标准），故 `arxiv:2005.11401`（无空格）正确判为标量。
# --------------------------------------------------------------------------------

# YAML key 标志：标识符 + colon + 空格（区分 `card: bar` 与 `arxiv:2005.11401`）。
_MAP_KEY_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_\-]*: ")


def parse_card(path) -> tuple[dict, str]:
    """解析 Markdown 卡：返回 (frontmatter_dict, body_str)。

    frontmatter 在首对 --- 之间（YAML）；body 是其后的正文（含标题行）。
    path: 卡文件路径（str 或 Path）。
    无 frontmatter 的文件返回 ({}, 全文)。
    """
    text = Path(path).read_text(encoding="utf-8-sig")  # utf-8-sig 自动剥 BOM
    return _parse_card_text(text)


def _parse_card_text(text) -> tuple[dict, str]:
    """解析 Markdown 卡文本（不含文件 IO）→ (frontmatter_dict, body_str)。
    被 parse_card 与 _has_substantive_change（F5 bump diff）复用。"""
    lines = text.split("\n")

    # 首个非空行必须是 ---
    start = 0
    while start < len(lines) and lines[start].strip() == "":
        start += 1
    if start >= len(lines) or lines[start].strip() != "---":
        return ({}, text)

    # 闭合 ---
    end = None
    for idx in range(start + 1, len(lines)):
        if lines[idx].strip() == "---":
            end = idx
            break
    if end is None:  # 无闭合 → 视为缺 frontmatter
        return ({}, text)

    fm_lines = lines[start + 1:end]
    body = "\n".join(lines[end + 1:]).lstrip()  # strip 首部换行，保证 body.startswith("# ")
    return (_parse_frontmatter(fm_lines), body)


def _parse_frontmatter(lines) -> dict:
    """逐行解析 frontmatter（顶层 mapping）为 dict。"""
    result = {}
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        if line.strip() == "" or line.lstrip().startswith("#"):
            i += 1
            continue
        stripped = line.lstrip()
        if len(line) - len(stripped) != 0:
            # 顶层只接 indent 0；越界缩进跳过（防御）
            i += 1
            continue
        key, sep, val = stripped.partition(":")
        if sep != ":":
            i += 1
            continue
        # colon-SPACE 判定（与 _MAP_KEY_RE 一致）：val 须为空（block list 前缀 `key:`）
        # 或以空格开头（`key: value`）；拒绝 `arxiv:2005.11401`（colon-no-space，非顶层 key）。
        if val and not val.startswith(" "):
            i += 1
            continue
        key = key.strip()
        val = val.strip()
        if val == "":
            # 空值 → 后接 block 列表？peek 下一非空行
            j = i + 1
            while j < n and lines[j].strip() == "":
                j += 1
            if j < n:
                nxt = lines[j]
                nxt_stripped = nxt.lstrip()
                nxt_indent = len(nxt) - len(nxt_stripped)
                if nxt_indent > 0 and nxt_stripped.startswith("- "):
                    items, i = _parse_block_list(lines, j, nxt_indent)
                    result[key] = items
                    continue
            result[key] = ""
            i += 1
            continue
        result[key] = _parse_value(val)
        i += 1
    return result


def _parse_block_list(lines, i, indent):
    """解析 block 列表（元素为标量 或 对象）。返回 (list, next_i)。"""
    items = []
    n = len(lines)
    while i < n:
        line = lines[i]
        if line.strip() == "":
            i += 1
            continue
        stripped = line.lstrip()
        cur_indent = len(line) - len(stripped)
        if cur_indent != indent or not stripped.startswith("- "):
            break
        content = stripped[2:].strip()
        if _MAP_KEY_RE.match(content):  # `- key: value` → 对象元素
            obj, i = _parse_block_map_item(lines, i, indent, content)
            items.append(obj)
        else:                           # 标量元素
            items.append(_parse_value(content))
            i += 1
    return items, i


def _parse_block_map_item(lines, i, list_indent, first_content):
    """解析 block 列表里的一个对象元素（如 conflicts 的 - card: bar）。返回 (dict, next_i)。"""
    obj = {}
    map_indent = list_indent + 2  # key 在 `- ` 之后两列
    k, _, v = first_content.partition(":")
    obj[k.strip()] = _parse_value(v.strip())
    i += 1
    n = len(lines)
    while i < n:
        line = lines[i]
        if line.strip() == "":
            i += 1
            continue
        stripped = line.lstrip()
        if len(line) - len(stripped) == map_indent and ":" in stripped:
            k2, _, v2 = stripped.partition(":")
            obj[k2.strip()] = _parse_value(v2.strip())
            i += 1
        else:
            break
    return obj, i


def _parse_value(val):
    """标量 或 inline 列表。"""
    val = val.strip()
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if inner == "":
            return []
        return [_parse_scalar(part.strip()) for part in _split_inline_list(inner)]
    return _parse_scalar(val)


def _split_inline_list(inner):
    """quote-aware split：仅引号外逗号分割（容忍元素内含逗号，如 ["hello, world", foo]）。
    简单状态机：遍历 inner，跟踪引号（" / '），仅引号外逗号分割。各元素再由调用方 _parse_scalar 剥引号。"""
    parts = []
    cur = []
    in_quote = None  # None / '"' / "'"
    for ch in inner:
        if in_quote:
            cur.append(ch)
            if ch == in_quote:
                in_quote = None
        elif ch in ('"', "'"):
            in_quote = ch
            cur.append(ch)
        elif ch == ",":
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return parts


def _parse_scalar(s):
    """剥离首尾匹配的单/双引号；双引号串还原 "" 转义（与 _scalar_str 对称，round-trip 不变量）。
    单引号串仅剥外层——_scalar_str 从不产单引号串（需引号时一律双引号），故单引号无转义须还原。"""
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
        inner = s[1:-1]
        if s[0] == '"':
            inner = inner.replace('""', '"')   # YAML 双引号转义还原（_scalar_str 的逆）
        return inner
    return s


# ---- F5 updated bump diff（SCHEMA §14）----------------------------------------
# 实质变更判定（updated bump 用）：frontmatter 逐字段比（排除 hash/updated）+
# 正文按 ## 顶级节分段比（排除 ## 相关）；_normalize_text 归一纯空白差异。
# 与 parse_card 对称（复用 _parse_card_text）。truth: SCHEMA §14（T2 精化后）。
# ------------------------------------------------------------------------------

_RELATED_SECTION = "## 相关"


def _normalize_text(s):
    """规范化文本用于实质比对：去每行尾空白 + 去空行 + 去首尾空白。
    纯空白/空行差异经此归一后相等 → 不计实质（SCHEMA §14 单字符阈值）。"""
    lines = [ln.rstrip() for ln in str(s).split("\n")]
    lines = [ln for ln in lines if ln.strip()]
    return "\n".join(lines).strip()


def _split_body_sections(body):
    """按顶级 `## ` 节切分 body → dict[section_title, section_text]。
    节标题 = `## xxx` 行；节内容 = 标题行到下一 `## ` 或文末。
    非 `## ` 开头的内容（首 `# title` 行、引言段）归哨兵键 '<intro>'。"""
    sections = {}
    current_key = "<intro>"
    current_lines = []
    for line in body.split("\n"):
        if line.startswith("## "):
            sections.setdefault(current_key, []).append("\n".join(current_lines))
            current_key = line.strip()
            current_lines = []
        else:
            current_lines.append(line)
    sections.setdefault(current_key, []).append("\n".join(current_lines))
    return {k: v[0] for k, v in sections.items()}


def _has_substantive_change(old_text, new_text):
    """SCHEMA §14 实质变更判定（updated bump 用）。
    (1) frontmatter 逐字段比（排除 hash/updated；值经 _normalize_text 规范）；
    (2) 正文按 ## 节分段比（排除 ## 相关 节）；任一非相关节规范化后不同 → 实质。
    纯空白/空行/##相关 追加 → 非实质（不 bump）。"""
    old_fm, old_body = _parse_card_text(old_text)
    new_fm, new_body = _parse_card_text(new_text)
    # (1) frontmatter 字段比（排除 hash/updated）
    old_keys = {k for k in old_fm.keys() if k not in ("hash", "updated")}
    new_keys = {k for k in new_fm.keys() if k not in ("hash", "updated")}
    if old_keys != new_keys:
        return True
    for k in old_keys:
        if _normalize_text(old_fm[k]) != _normalize_text(new_fm[k]):
            return True
    # (2) body 节比（排除 ## 相关）
    old_secs = _split_body_sections(old_body)
    new_secs = _split_body_sections(new_body)
    non_rel_old = {k: v for k, v in old_secs.items() if k != _RELATED_SECTION}
    non_rel_new = {k: v for k, v in new_secs.items() if k != _RELATED_SECTION}
    if set(non_rel_old.keys()) != set(non_rel_new.keys()):
        return True
    for k in non_rel_old:
        if _normalize_text(non_rel_old[k]) != _normalize_text(non_rel_new[k]):
            return True
    return False


def _bump_updated_inplace(staging_path):
    """读 staging 卡 → 把 frontmatter updated 改为 today → 写回。
    供 commit_session updated bump 用（SCHEMA §14）。today = datetime.date.today().isoformat()。
    无 frontmatter / 无 updated 字段 → 防御性不动（missing_frontmatter lint 另报）。"""
    text = staging_path.read_text(encoding="utf-8-sig")
    lines = text.split("\n")
    end = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end = idx
            break
    if end is None:
        return
    today = datetime.date.today().isoformat()
    bumped = False
    for idx in range(0, end):
        if lines[idx].startswith("updated:"):
            lines[idx] = f"updated: {today}"
            bumped = True
            break
    if not bumped:
        lines.insert(end, f"updated: {today}")
    staging_path.write_text("\n".join(lines), encoding="utf-8")


# ---- F9 frontmatter 序列化器（与 parse_card 对称 · SCHEMA §5.1）-----------------
# 手写（守 runtime 零依赖，不加 pyyaml）。canonical 风格：标量按需引号 / 标量列表 inline /
# 对象数组（conflicts）block / canonical 字段顺序。round-trip：parse_card(serialize(fm)) == fm。
# ------------------------------------------------------------------------------

# canonical 字段顺序（SCHEMA §5 / §6 模板）。未知字段原序追加末尾。
_FM_FIELD_ORDER = (
    "id", "type", "title", "summary", "aliases", "tags",
    "sources", "entity-type", "tag-of", "compares",
    "decision-status", "question", "standalone",
    "status", "confidence", "created", "updated", "hash", "conflicts",
)

# 标量需引号的前缀（flow/block 指示符；[[wikilink]] 以 [ 开头落此）。
_FM_SCALAR_QUOTE_PREFIXES = ("[", "{", "-", '"', "'")


def _inject_source_links(card_path, sources, title) -> bool:
    """BL-32：source 卡正文末尾机械注入 `## 原文` 段（markdown link 指向 raw，Obsidian 可点
    追溯）。完全由 frontmatter `sources` 派生——agent 不手写。

    幂等：正文已有 `## 原文` 标题行 → 跳过。byte-preserving：read_bytes/write_bytes +
    检测原行尾、section 跟随（不翻转；对齐 BL-26 口径）。路径转换：sources 存 vault 根
    相对（raw/...），markdown link 转成 wiki 卡相对（../../raw/...）。
    返回是否改写（True=注入；False=幂等跳过 / sources 空）。"""
    if not sources:
        return False
    src_list = _normalize_sources(sources)
    if not src_list:
        return False
    raw_bytes = card_path.read_bytes()
    text = raw_bytes.decode("utf-8")
    if re.search(r'^## 原文[ \t]*\r?$', text, re.M):        # 幂等（行首 ## 原文 标题；\r? 兼容 CRLF）
        return False
    eol = "\r\n" if b"\r\n" in raw_bytes else "\n"
    lines = []
    for src in src_list:
        src_norm = src.strip().replace("\\", "/")
        p = Path(src_norm)
        stem = p.stem
        label = (stem if stem and stem != "index" else p.parent.name) or src_norm
        if len(src_list) == 1 and title:
            label = title                              # 单源用卡 title（更可读）
        lines.append(f"- 📄 [{label}](../../{src_norm})")
    section = eol * 2 + "## 原文" + eol + eol + eol.join(lines) + eol
    card_path.write_bytes((text.rstrip() + section).encode("utf-8"))
    return True


def _needs_scalar_quote(s):
    """标量是否需双引号（与 parse_card 对称：避免被误解析）。
    空 / 首尾空白 / 含 ': ' / 以 flow-block 指示符开头 → 引。"""
    if s == "":
        return True
    if s != s.strip():
        return True
    if ": " in s:
        return True
    if s.startswith(_FM_SCALAR_QUOTE_PREFIXES):
        return True
    return False


def _scalar_str(val):
    """标量 → YAML 文本片段（按需双引号，内嵌双引号转义为 ""）。非 str → str(val)。"""
    s = val if isinstance(val, str) else str(val)
    if _needs_scalar_quote(s):
        return '"' + s.replace('"', '""') + '"'
    return s


def _ordered_items(fm):
    """按 _FM_FIELD_ORDER yield 已知字段；未知字段按原序追加（reformat 保未知字段）。"""
    seen = set()
    for k in _FM_FIELD_ORDER:
        if k in fm:
            seen.add(k)
            yield k, fm[k]
    for k, v in fm.items():
        if k not in seen:
            yield k, v


def _serialize_value_block(key, value):
    """对象数组（list[dict]）→ block YAML 文本（含 key: 行 + 缩进项）。conflicts 走此。"""
    lines = [f"{key}:"]
    for obj in value:
        if not isinstance(obj, dict):
            lines.append(f"  - {_scalar_str(obj)}")
            continue
        first = True
        for ok, ov in obj.items():
            prefix = "  - " if first else "    "
            lines.append(f"{prefix}{ok}: {_scalar_str(ov)}")
            first = False
    return "\n".join(lines)


def _serialize_frontmatter(fm):
    """dict → 极简 YAML frontmatter 文本（--- 之间，不含 --- 围栏）。
    与 parse_card 对称：_parse_card_text("---\n"+_serialize_frontmatter(fm)+"\n---\n"+body)[0] == fm。
    规范（SCHEMA §5.1）：标量按需引号；标量列表 inline `[a, b]`（空 `[]`）；
    对象数组 block `- key: value`；字段顺序 _FM_FIELD_ORDER（未知字段原序追加）。"""
    out = []
    for key, value in _ordered_items(fm):
        if isinstance(value, list) and value and all(isinstance(e, dict) for e in value):
            out.append(_serialize_value_block(key, value))
        elif isinstance(value, list):
            if not value:
                out.append(f"{key}: []")
            else:
                items = ", ".join(_scalar_str(e) for e in value)
                out.append(f"{key}: [{items}]")
        else:
            sval = "" if value is None else value
            out.append(f"{key}: {_scalar_str(sval)}")
    return "\n".join(out)


# ---- F4 topic 前两区机械重生（spec §F4 / SCHEMA §6.4）------------------------
# compile 期（--commit 后）自动 + lint.py --refresh-topics 手动，两入口复用同一函数（DRY）。
# zone ①静态列表 + ②Dataview 机械生；zone ③导读嵌入 agent 手编，重生不触碰。
# 成员按 tag-of 反查（含子 tag）；定位句派生成员卡 summary。不 bump updated（机械重组）。
# ------------------------------------------------------------------------------

# zone canonical 标题（SCHEMA §6.4）。
_ZONE1_HEADER = "## 成员卡（静态列表 · Agent 可读，编译期双写 · 全量）"
_ZONE2_HEADER = "## 成员卡（Dataview 表 · 人类扫全貌，实时刷新）"


def _build_topic_static_list(members):
    """构造 zone① 静态成员列表文本（SCHEMA §6.4）。
    members: list[(slug, summary)]（已按 slug 字典序；调用方 sort）。
    每行 `- [[slug]] — <summary>`（em dash U+2014，与 regen_index 一致）；
    成员缺 summary → `- [[slug]]`（不留尾随分隔符）；空列表 → 占位「（暂无成员卡）」。"""
    lines = [_ZONE1_HEADER, ""]
    for slug, summary in members:
        summary = (summary or "").strip()
        if summary:
            lines.append(f"- [[{slug}]] — {summary}")
        else:
            lines.append(f"- [[{slug}]]")
    if not members:
        lines.append("（暂无成员卡）")
    return "\n".join(lines)


def _build_topic_dataview(topic_slug, tag_of):
    """构造 zone② Dataview TABLE 文本（SCHEMA §6.4）。
    `TABLE title, status, confidence FROM #<tag-of> WHERE file.name != "<slug>" SORT file.name ASC`。"""
    return "\n".join([
        _ZONE2_HEADER, "",
        "```dataview",
        "TABLE title, status, confidence",
        f"FROM #{tag_of}",
        f'WHERE file.name != "{topic_slug}"',
        "SORT file.name ASC",
        "```",
    ])


# Dataview 围栏块（zone② 锚点）：匹配 ```dataview ... ``` ，非贪婪到首个闭合三反引号。
# IGNORECASE 容忍 ```dataviewjs（topic 卡用 ```dataview，防御性放宽）。
_DATAVIEW_BLOCK_RE = re.compile(r"```dataview[\s\S]*?```", re.IGNORECASE)
# 静态成员列表链接 [[slug]]（负向后顾排除 ![[嵌入]]；与 lint._STATIC_LINK_RE 同义）。
_STATIC_LINK_RE = re.compile(r"(?<!!)\[\[")


def _strip_trailing_static_section(head):
    """从 head（Dataview 块之前的文本）剥除末尾的 zone①② `## ` 节，只留 intro。
    head = DV 块之前的全部 = intro + 旧 zone① + 旧 zone② 标题（DV 标题行紧邻围栏，亦落 head）。
    intro 按定义不含 `## `（只有 `# title` + 段落，SCHEMA §6.4），故 head 中首个 `## ` 行起
    全部均为旧 zone①② 残留 → 剥其及之后即得 intro。无 `## ` 行 → 原样返回（不误伤 intro）。
    返回剥除后的 head（rstrip 尾空白）。

    注：brief 原判据「末 ## 节含静态 [[ ]] 链接才剥」会漏剥紧邻 DV 块的 zone② 标题节
    （不含静态链接），致旧 zone① 残留；故改为剥首个 `## ` 行起全部。`_STATIC_LINK_RE`
    保留定义，与 lint._STATIC_LINK_RE 语义同源（静态链接判据，本函数不再依赖）。"""
    lines = head.split("\n")
    for i, line in enumerate(lines):
        if line.startswith("## "):
            return "\n".join(lines[:i]).rstrip()
    return head


def _regen_topic_body(topic_slug, tag_of, members, old_body):
    """重写 topic 卡 body 的 zone①②，保留 intro + zone③（SCHEMA §6.4 / spec §F4）。
    以 Dataview 围栏块为唯一锚点：tail=DV 块之后（zone③ + 余，原样）；head=DV 块之前，
    剥其末尾 zone① 节得 intro。重组 = intro + zone① + zone② + tail。
    无 Dataview 锚点 → 返回 old_body 不变（不重生；lint topic_structure 另报）。"""
    zone1 = _build_topic_static_list(members)
    zone2 = _build_topic_dataview(topic_slug, tag_of)
    dv = _DATAVIEW_BLOCK_RE.search(old_body)
    if not dv:
        return old_body
    tail = old_body[dv.end():].strip("\n")
    head = old_body[:dv.start()].rstrip()
    intro = _strip_trailing_static_section(head).rstrip()
    parts = [p for p in (intro, zone1, zone2, tail) if p]
    return "\n\n".join(parts) + "\n"


def _find_topic_members(vault_root, tag_of, exclude_slug):
    """按 tag-of 反查全库成员卡（spec §F4 / SCHEMA §6.4）。
    成员 = 任一 tag 等于 tag-of 或以其为前缀（tag-of/...子 tag，对齐 Dataview FROM #tag 语义）。
    排除 topic 自身（exclude_slug）。返回 list[(slug, summary)]，按 slug 字典序。
    summary 取成员卡 frontmatter（缺 → ""）。"""
    if not tag_of:
        return []
    prefix = tag_of + "/"
    members = []
    for slug, _tdir, fm in _iter_wiki_cards(vault_root):
        if slug == exclude_slug:
            continue
        tags = fm.get("tags", [])
        if isinstance(tags, str):
            tags = [tags]
        hit = False
        for t in tags:
            t = str(t)
            if t == tag_of or t.startswith(prefix):
                hit = True
                break
        if hit:
            summary = fm.get("summary", "")
            summary = summary if isinstance(summary, str) else str(summary)
            members.append((slug, summary))
    members.sort(key=lambda m: m[0])
    return members


def _replace_body_preserving_fm(text, new_body):
    """重组卡文本：保留 frontmatter（首对 --- 之间，含围栏）原样，替换其后的 body。
    无 frontmatter → 返回 new_body（防御，topic 卡恒有 fm）。"""
    lines = text.split("\n")
    close_idx = None
    seen_open = False
    for i, ln in enumerate(lines):
        if ln.strip() == "---":
            if not seen_open:
                seen_open = True
            else:
                close_idx = i
                break
    if close_idx is None:
        return new_body
    fm_block = "\n".join(lines[:close_idx + 1])
    return fm_block + "\n" + new_body


def _regen_topics_two_zones(vault_root):
    """扫全库 topic 卡（wiki/topics/），重生 zone①②，写回改动的卡（spec §F4）。
    返回 {slug: new_content_hash}（仅改动的卡）。**不动 manifest**——manifest 同步由调用方负责
    （commit_session 合并进内存 manifest；lint --refresh-topics 自行 load+write）。
    topic 无 tag-of / 无 Dataview 锚点 → 跳过。幂等（二次调用对已 canonical 卡无改动）。"""
    root = Path(vault_root)
    changed = {}
    topics_dir = root / "wiki" / "topics"
    if not topics_dir.exists():
        return changed
    for card in sorted(topics_dir.glob("*.md")):
        slug = card.stem
        text = card.read_text(encoding="utf-8-sig")
        fm, old_body = _parse_card_text(text)
        if fm.get("type") != "topic":
            continue
        tag_of = fm.get("tag-of", "")
        if not tag_of or not isinstance(tag_of, str):
            continue
        members = _find_topic_members(root, tag_of, exclude_slug=slug)
        new_body = _regen_topic_body(slug, tag_of, members, old_body)
        if new_body == old_body:
            continue
        new_text = _replace_body_preserving_fm(text, new_body)
        card.write_text(new_text, encoding="utf-8")
        changed[slug] = compute_file_hash(card)
    return changed


# ---- T5b：--plan 双比对 + alias 前置 + --sync + batch + journal --------------
# 增量编译核心（M5）。stdlib 优先（hashlib/json/pathlib/re/os/itertools），复用 parse_card。
# 真相源：SCHEMA §8（manifest 结构 + 跳过判定）、§4.4（alias 唯一性）、§5（frontmatter）。
# L4 裁决（brief §5）：sync_manifest 对所有未登记卡一律 origin=manual / raw_hashes={}，
# 不为 source 卡读 sources 建 raw 关联（预期后果：T4 raw 在真实 --plan 会标 to_compile）。
# ----------------------------------------------------------------------------

# raw type 封闭集（SCHEMA §2.5 单一源；lint._RAW_TYPES 镜像；契约测试兜底）。
# 注意：这是 raw 路径首段（来源形态），与下方 _INDEX_TYPE_ORDER（card type，编卡产物）是两层（L3）。
# video 占位非目标。doc = 本地办公文档 + 通用兜底（BL-3）。
_BOOTSTRAP_RAW_TYPES = ("web", "paper", "code", "chat", "doc", "video")

# bootstrap 种的 .obsidian/ 图谱配置：隐 raw（search=-path:raw/，主 vault 先例沿用）。
_OBSIDIAN_GRAPH_JSON = """{
  "collapse-filter": true,
  "search": "-path:raw/",
  "showTags": false,
  "showAttachments": false,
  "hideUnresolved": false,
  "showOrphans": true,
  "collapse-color-groups": true,
  "colorGroups": [],
  "collapse-display": false,
  "showArrow": false,
  "textFadeMultiplier": 0,
  "nodeSizeMultiplier": 1,
  "lineSizeMultiplier": 1,
  "collapse-forces": true,
  "centerStrength": 0.518713248970312,
  "repelStrength": 10,
  "linkStrength": 1,
  "linkDistance": 250,
  "scale": 5.41643554428904,
  "close": true
}
"""

# wiki/ 下 8 种 type 子目录（SCHEMA §2）。build_link_index / sync_manifest / _iter_wiki_cards
# 只扫这 8 个。(type 单数, 落盘目录复数) 按 SCHEMA §2 / §11 固定序：
# concept→entity→source→topic→comparison→howto→decision→query。勿改序。
# _INDEX_TYPE_ORDER 是单一源；_TYPE_DIRS / _TYPE_TO_DIR 派生（A3 DRY，避免三套常量漂移）。
_INDEX_TYPE_ORDER = (
    ("concept", "concepts"),
    ("entity", "entities"),
    ("source", "sources"),
    ("topic", "topics"),
    ("comparison", "comparisons"),
    ("howto", "howtos"),
    ("decision", "decisions"),
    ("query", "queries"),
)
_TYPE_DIRS = tuple(dir_name for _, dir_name in _INDEX_TYPE_ORDER)   # _iter_wiki_cards 用
_TYPE_TO_DIR = dict(_INDEX_TYPE_ORDER)                             # commit_session 用

# manifest 文件名（vault 根，committed）。
_MANIFEST_NAME = ".compile-manifest.json"


def compute_file_hash(path) -> str:
    """文件内容的 sha256（hex）——**归一化行尾后字节**（read_bytes 后 replace CRLF→LF），
    CRLF/LF 同 hash，免疫 Windows 行尾漂移（BL-26，对齐 protocol_version L637 归一先例）。
    取代旧「纯落盘字节」口径（L11/L13，superseded by L24）——行尾非逻辑内容，归一后真正反映「内容是否变」。"""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _normalize_sources(sources):
    """规范化 frontmatter `sources` 字段为 list[str]：标量→单元素 list，
    过滤非 str / 空白元素。raw_hashes 派生与 ## 原文 段注入共用，保证两路同口径（DRY）。"""
    src_list = sources if isinstance(sources, list) else [sources]
    return [s for s in src_list if isinstance(s, str) and s.strip()]


def _derive_raw_hashes(root, sources):
    """raw_hashes 推导：source 卡 frontmatter `sources`（权威多源列表）为真相源——
    遍历每个 source，**存在**的文件记 {规范路径: compute_file_hash}（路径 \\→/），
    不存在的源不记（与单源「文件存在才记」一致）。commit/sync/recover 共用，口径统一。
    origin / adapter_version 由调用方按各自语义处理（commit：journal raw 主源；
    sync：sources[0] 主源；recover：entry raw 主源、adapter_version 留空 `{}` 待下次 commit
    重建——manifest 临时态）——本 helper 只管 raw_hashes。"""
    hashes = {}
    for src in sources:
        if src and (Path(root) / src).exists():
            hashes[src.replace("\\", "/")] = compute_file_hash(Path(root) / src)
    return hashes


def _derive_sources_fields(root, sources, fallback_raw=None, card_type=None):
    """origin / raw_hashes / adapter_version 派生（commit/sync/recover/rederive 四入口统一）。
    前置：`sources` 须为 `_normalize_sources` 归一化后的 list[str]（本 helper 不再归一，调用方负责）。
    - card_type in ("topic", "entity") → 永远 manual（topic 与 entity 必纯派生——entity 是
      聚合层永不记 sources，SCHEMA/AGENTS 同款；topic 为枢纽页机械 regen 无 raw 锚定）；
    - sources 非空：origin=sources[0]、raw_hashes=_derive_raw_hashes(sources)、
      av=**存在的**各源 raw_type → adapter 指纹的映射（同 type 多源共一项；「存在才记」
      与 raw_hashes 同口径——不存在源的 type 不进映射，lint 侧对失联 raw 豁免比对）；
    - sources 空 + fallback_raw（commit/recover 传 journal raw）文件存在：origin=fallback_raw、
      raw_hashes={}、av={该 raw_type: 指纹}；
    - 否则：manual / {} / {}。
    recover 调后须将 av 覆盖为 {}（manifest 临时态，下次 commit 重建）。
    origin/av 统一消除「journal raw vs sources[0]」两派；raw_hashes 仍由 _derive_raw_hashes 管。"""
    if card_type in ("topic", "entity"):
        return ("manual", {}, {})
    if sources:
        primary = sources[0].replace("\\", "/")
        raw_hashes = _derive_raw_hashes(root, sources)
    elif fallback_raw and (Path(root) / fallback_raw).exists():
        primary = fallback_raw.replace("\\", "/")
        raw_hashes = {}
    else:
        return ("manual", {}, {})
    av = {}
    if sources:
        for rp in raw_hashes:
            parts = rp.split("/")
            if len(parts) > 1 and parts[0] == "raw" and parts[1]:
                av[parts[1]] = compute_adapter_version(PROTOCOL_DIR / "adapters", parts[1])
    else:
        parts = Path(primary).as_posix().replace("\\", "/").split("/")
        if len(parts) > 1 and parts[0] == "raw" and parts[1]:
            av[parts[1]] = compute_adapter_version(PROTOCOL_DIR / "adapters", parts[1])
    return (primary, raw_hashes, av)


# ---------------------------------------------------------------------------
# BL-54/55：raw tag 统一盖章（路径轴 + 语义轴；--commit 开头与 --sync-raw-tags 共用）。
# 路径轴按落盘形态分档（判据 = 目录深度，与文件名无关）：语义树 raw/<type>/<src>/<topic>/…/<标题>.md
# 三轴；id 目录式 raw/<type>/<id>/<标题>.md 与扁平 raw/<type>/<id>.md 仅 type 轴。
# ---------------------------------------------------------------------------

_TAG_SEG_ILLEGAL = re.compile(r"[^0-9A-Za-z_一-鿿-]")


def _sanitize_tag_segment(seg: str) -> str:
    """raw tag 路径段 sanitize：空格/全角空格/全角冒号 → `_`，其余非法字符删除
    （白名单 = ASCII 字母数字/_-/ + CJK 基本区——é/①/全角数字等被删，存量段实测零触发）；
    结果为空 → ValueError（fail loud，该文件不落盘、由 lint 兜底）。"""
    out = seg.replace(" ", "_").replace("　", "_").replace("：", "_")
    out = _TAG_SEG_ILLEGAL.sub("", out)
    if not out:
        raise ValueError(f"raw tag 路径段 sanitize 后为空: {seg!r}")
    return out


def _path_axes_for_raw(rel_posix: str) -> list:
    """raw 落盘形态判定 + 路径轴推导。rel_posix 形如
    raw/web/来源甲/AI_专题/某文/标题.md。返回固定序 [type, src, topic]（按形态截取）。
    判据 = 纯目录深度（与文件名解耦）：目录段（raw/<type>/ 与文件之间）≥2 = 语义树
    三轴；1 = id 目录式、0 = 扁平（均仅 type）。"""
    parts = rel_posix.split("/")
    if len(parts) < 3:
        raise ValueError(f"raw 路径形态非法（须 raw/<type>/…）: {rel_posix}")
    axes = [f"raw/type/{_sanitize_tag_segment(parts[1])}"]
    dirs = parts[2:-1]                     # type 与文件之间的目录段（不看文件名）
    if len(dirs) >= 2:                     # ≥2 段 = 语义树；<2 段 = id 目录式/扁平（仅 type）
        axes.append(f"raw/src/{_sanitize_tag_segment(dirs[0])}")
        axes.append(f"raw/topic/{_sanitize_tag_segment(dirs[1])}")
    return axes


def _fm_tags_list(fm) -> list:
    """frontmatter tags 字段 → list（str 单值容错）。"""
    tags = fm.get("tags", [])
    return [tags] if isinstance(tags, str) else list(tags or [])


def _anchored_raws_of_entry(entry) -> set:
    """manifest 条目锚定的 raw 集合（raw_hashes 键 + 非 manual origin）。"""
    raws = set(entry.get("raw_hashes", {}).keys())
    origin = entry.get("origin")
    if origin and origin != "manual":
        raws.add(origin)
    return raws


def _semantic_axes_for_raws(vault_root) -> dict:
    """语义轴投影（spec §5.3）：raw 语义 tag ≡ ∪(锚定该 raw 的 manifest type=source 卡
    frontmatter tags − wiki/source/* 项)，逐项 wiki/X→raw/X。
    判据钉死 type=source——concept 卡同样持有 raw_hashes，按「有 sources 即投影」会把
    概念 tags 全量灌进语义轴并随概念提取膨胀。返回 {raw rel posix: sorted(tags)}。"""
    root = Path(vault_root)
    manifest = load_manifest(root)
    out = {}
    for slug, entry in manifest.items():
        if not isinstance(entry, dict) or entry.get("type") != "source" or entry.get("archived"):
            continue
        card_p = root / "wiki" / _TYPE_TO_DIR["source"] / f"{slug}.md"
        if not card_p.exists():
            continue
        fm, _ = parse_card(str(card_p))
        mapped = {"raw/" + t[len("wiki/"):] for t in _fm_tags_list(fm)
                  if t.startswith("wiki/") and not t.startswith("wiki/source/")}
        if not mapped:
            continue
        for rel in _anchored_raws_of_entry(entry):
            out.setdefault(rel, set()).update(mapped)
    return {rel: sorted(tags) for rel, tags in out.items()}


def _stamp_raw_tags_text(text: str, tags_line: str):
    """frontmatter 内 tags 行写入（行级、EOL 保留——对齐 _append_related_line 口径）：
    已有顶格 tags: 行 → 原位替换；无 → 插在首行 --- 后；无 frontmatter → None（跳过，
    lint raw_tag_missing 兜底）。tags 行未变 → None（幂等零写盘）。返回新文本或 None。"""
    eol = "\r\n" if "\r\n" in text else "\n"
    norm = text.replace("\r\n", "\n")
    lines = norm.split("\n")
    if not lines or lines[0].strip() != "---":
        return None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            break
        if lines[i].startswith("tags:"):
            if lines[i] == tags_line:
                return None
            lines[i] = tags_line
            out = "\n".join(lines)
            return out.replace("\n", "\r\n") if eol == "\r\n" else out
    lines.insert(1, tags_line)
    out = "\n".join(lines)
    return out.replace("\n", "\r\n") if eol == "\r\n" else out


def stamp_raw_tags(vault_root) -> dict:
    """BL-54/55 统一盖章（--commit 开头与 --sync-raw-tags 共用；spec §5.2/§5.3/§8）：
    全 raw（跳 images）幂等盖「路径轴 + 语义轴」进 frontmatter tags 键（固定序
    type→src→topic→语义字典序，语义轴来自 _semantic_axes_for_raws 投影，纯镜像——
    手改会在下次盖章被洗掉）；与磁盘现值不同才写；触碰 raw 同步刷新 manifest **全部**
    引用条目（含 concept 条目）raw_hashes；有触碰才 _write_manifest。
    sanitize/形态异常逐文件 stderr 警告 + 跳过（不阻断 commit），lint 兜底。"""
    root = Path(vault_root)
    semantic = _semantic_axes_for_raws(root)
    manifest = load_manifest(root)
    touched = []
    raw_dir = root / "raw"
    if raw_dir.exists():
        for p in sorted(raw_dir.rglob("*.md")):
            if "images" in p.parts:
                continue
            rel = p.relative_to(root).as_posix()
            try:
                axes = _path_axes_for_raw(rel) + semantic.get(rel, [])
            except ValueError as e:
                print(f"warning: raw tag 盖章跳过（{e}）", file=sys.stderr)
                continue
            # byte-preserving（审查 I3）：read_text/write_text 经 universal newlines 会把
            # CRLF 翻 LF、Windows 写回再翻 CRLF（LF raw 被整文件行尾翻转）；bytes 往返 +
            # _stamp_raw_tags_text 内 EOL 检测才真正生效（_inject_source_links 同型先例）。
            text = p.read_bytes().decode("utf-8")
            new_text = _stamp_raw_tags_text(text, "tags: [" + ", ".join(axes) + "]")
            if new_text is not None:
                p.write_bytes(new_text.encode("utf-8"))
                touched.append(rel)
    refreshed = 0
    if touched:
        for rel in touched:
            new_sha = compute_file_hash(root / rel)
            for entry in manifest.values():
                if isinstance(entry, dict) and rel in entry.get("raw_hashes", {}):
                    entry["raw_hashes"][rel] = new_sha
                    refreshed += 1
        _write_manifest(root, manifest)
    return {"stamped": len(touched), "touched_raws": touched, "hash_refreshed": refreshed}


def rename_raw_titled(vault_root, dry_run=False) -> dict:
    """BL-57 存量迁移：目录式 index.md → <标题>.md（derive_raw_title 三级链）。
    同步 manifest 全部条目的 raw_hashes 键与 origin（旧→新路径，hash 值不变——含
    concept 条目）；目标已存在 / 三级取值全空 → skipped 保留原状（lint 点名）。
    stdout 逐行 `renamed: <old> -> <new>`（映射供卡联动 sed 复用）；dry_run 只报告
    不落盘。返回 {"renamed": n, "skipped": [(rel, reason), ...]}。"""
    root = Path(vault_root)
    manifest = load_manifest(root)
    renamed, skipped = 0, []
    raw_dir = root / "raw"
    if raw_dir.exists():
        for p in sorted(raw_dir.rglob("index.md")):
            if "images" in p.parts:
                continue
            rel = p.relative_to(root).as_posix()
            title = derive_raw_title(p)
            if not title:
                skipped.append((rel, "no-title"))
                print(f"skipped: {rel} (no-title)")
                continue
            new_rel = p.parent.relative_to(root).as_posix() + "/" + title + ".md"
            if (root / new_rel).exists():
                skipped.append((rel, "target-exists"))
                print(f"skipped: {rel} (target-exists)")
                continue
            if not dry_run:
                os.replace(root / rel, root / new_rel)
                for entry in manifest.values():
                    if not isinstance(entry, dict):
                        continue
                    if rel in entry.get("raw_hashes", {}):
                        entry["raw_hashes"][new_rel] = entry["raw_hashes"].pop(rel)
                    if entry.get("origin") == rel:
                        entry["origin"] = new_rel
            renamed += 1
            print(f"renamed: {rel} -> {new_rel}")
    if not dry_run and renamed:
        _write_manifest(root, manifest)
    print(f"rename-raw-titled: renamed {renamed} / skipped {len(skipped)}"
          + ("（dry-run）" if dry_run else ""))
    return {"renamed": renamed, "skipped": skipped}


def compute_adapter_version(adapters_dir, type) -> str:
    """adapters/<type>.md 文件内容的 sha256（hex）。若无该 adapter 文件，返回 ""。"""
    ap = Path(adapters_dir) / f"{type}.md"
    if not ap.exists():
        return ""
    return compute_file_hash(ap)


def compute_protocol_version() -> str:
    """当前协议指纹 = sha256(AGENTS.md + SCHEMA.md 内容字节，行尾归一 LF)。
    normalize 行尾（CRLF→LF）使指纹跨平台稳定（不受 git autocrlf wt 漂移影响）。
    BL-26 后 content_hash（compute_file_hash）也归一 CRLF→LF——两者口径一致，
    均以「归一化行尾后字节」作内容指纹（行尾非逻辑内容，归一后真正反映「内容是否变」）。
    区别仅在结构：本函数两文件分别 replace 再 concat（非单文件，不复用 compute_file_hash）。
    AGENTS.md / SCHEMA.md 任一改动 → 指纹变（触发 lint protocol_stale）。
    两者须存在；缺失 → 抛 FileNotFoundError（协议文件不该缺）。"""
    ag = (PROTOCOL_DIR / "AGENTS.md").read_bytes().replace(b"\r\n", b"\n")
    sc = (PROTOCOL_DIR / "SCHEMA.md").read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(ag + sc).hexdigest()


def load_manifest(vault_root=None) -> dict:
    """读 vault/.compile-manifest.json（card-slug 主键，结构见 SCHEMA §8.1）。
    vault_root=None → 用 cwd 作 fallback（测试一律显式传 vault_root）。
    文件不存在 / JSON 损坏 → 返回 {}（不抛）。"""
    root = Path(vault_root) if vault_root is not None else Path.cwd()
    path = root / _MANIFEST_NAME
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        sys.stderr.write(f"warning: .compile-manifest.json 损坏（{e}），当作空 manifest 处理\n")
        return {}


def _write_manifest(vault_root, manifest: dict) -> None:
    """原子写 manifest（write-temp + os.replace，同卷安全；UTF-8，缩进 2）。"""
    path = Path(vault_root) / _MANIFEST_NAME
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(tmp, path)


def _iter_wiki_cards(vault_root):
    """扫 wiki/<8 目录>/*.md，yield (slug, type_dir, frontmatter)。
    复用 parse_card 读 frontmatter；解析异常 → frontmatter={}。"""
    wiki = Path(vault_root) / "wiki"
    for tdir in _TYPE_DIRS:
        d = wiki / tdir
        if not d.exists():
            continue
        for card in sorted(d.glob("*.md")):
            try:
                fm, _ = parse_card(str(card))
            except Exception:
                fm = {}
            yield card.stem, tdir, fm


def _card_aliases(frontmatter):
    """从 frontmatter 取 aliases（list）；容忍标量 / 缺失 → list[str]。"""
    aliases = frontmatter.get("aliases", [])
    if isinstance(aliases, str):
        return [aliases]
    if isinstance(aliases, list):
        return [str(a) for a in aliases]
    return []


def _collect_alias_owners(vault_root):
    """扫 _iter_wiki_cards + _card_aliases，返回 owners: alias_lower -> list[slug]。
    build_link_index 与 _alias_conflict_pairs 共用（A2 DRY，避免两处重复构建 owners dict）。"""
    owners = {}
    for slug, _tdir, fm in _iter_wiki_cards(vault_root):
        for al in _card_aliases(fm):
            owners.setdefault(al.lower(), []).append(slug)
    return owners


def build_link_index(vault_root) -> tuple[set, dict]:
    """扫 wiki/<8 目录>/*.md 全部卡，返回 (slugs, alias_to_slug)：
    - slugs: set[str]——全库卡 slug（文件名 stem）。
    - alias_to_slug: dict[alias_lower -> slug]；单卡声明 → 其 slug；
      多卡声明（冲突）→ None 哨兵（调用方 plan_compile 另扫冲突对）。
    复用 parse_card 读 frontmatter（aliases 字段，大小写不敏感）。"""
    slugs = set()
    for slug, _tdir, _fm in _iter_wiki_cards(vault_root):
        slugs.add(slug)
    owners = _collect_alias_owners(vault_root)
    alias_to_slug = {}
    for al_lower, owner_list in owners.items():
        alias_to_slug[al_lower] = owner_list[0] if len(owner_list) == 1 else None
    return slugs, alias_to_slug


def sync_manifest(vault_root) -> list[str]:
    """扫 wiki/ 找 manifest 未登记的卡，注册，写回 .compile-manifest.json，
    返回新登记的 slug 列表。

    按 frontmatter sources 建 raw_hashes（source 卡）/ {}（manual 卡）：
    有 sources → origin=sources[0]、raw_hashes 各源、adapter_version=各存在源 type 映射；
    无 sources → origin=manual、raw_hashes={}、adapter_version={}。
    其他字段：type（frontmatter）、content_hash（卡字节 sha256）、protocol_version、
    last_session=""、updated（frontmatter，缺则 ""，不造日期）。"""
    root = Path(vault_root)
    manifest = load_manifest(root)
    new_slugs = []
    for slug, tdir, fm in _iter_wiki_cards(root):
        if slug in manifest:
            continue
        card_path = root / "wiki" / tdir / f"{slug}.md"
        sources = _normalize_sources(fm.get("sources"))
        origin, raw_hashes, adapter_version = _derive_sources_fields(
            root, sources, card_type=fm.get("type", ""))
        manifest[slug] = {
            "type": fm.get("type", ""),
            "origin": origin,
            "raw_hashes": raw_hashes,
            "content_hash": compute_file_hash(card_path),
            "adapter_version": adapter_version,
            "protocol_version": compute_protocol_version(),
            "last_session": "",
            "updated": fm.get("updated", "") or "",
        }
        new_slugs.append(slug)
    if new_slugs:
        _write_manifest(root, manifest)
    return new_slugs


def _config_path(vault_root):
    """config 路径：<vault>/config 存在则用之，否则 templates/config.example（BL-17 与 lint 共用）。"""
    root = Path(vault_root)
    cfg = root / "config"
    if not cfg.exists():
        cfg = TEMPLATES_DIR / "config.example"
    return cfg


def _parse_config_text(text):
    """解析 config 文本 → {key: value}（标量 int/str + domain_overrides dict）。
    compile._load_config 与 lint._load_lint_config 共用（BL-17 DRY）；基于 lint 原正确的 block
    解析：顶层键 colon-SPACE；`domain_overrides:` 开 block，缩进行 `"pattern": int` 入 dict。
    跳过注释 / 空行；标量去行内注释（# 前须空格，A10）；纯数字 → int。"""
    result = {}
    in_overrides = False
    top_key_re = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*)$")
    override_re = re.compile(r'^\s*"?([^":\s]+)"?\s*:\s*(\d+)\s*$')
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        m_top = top_key_re.match(line)
        if m_top:
            key, val = m_top.group(1), m_top.group(2).strip()
            val = val.split(" #")[0].rstrip()  # 去行内注释（# 前须空格，避免误伤值内 #，A10）
            if key == "domain_overrides":
                in_overrides = True
                result["domain_overrides"] = {}
                continue
            in_overrides = False
            if re.fullmatch(r"\d+", val):
                val = int(val)
            result[key] = val
            continue
        if in_overrides and (line.startswith(" ") or line.startswith("\t")):
            m_ov = override_re.match(line)
            if m_ov:
                result.setdefault("domain_overrides", {})[m_ov.group(1).strip()] = int(m_ov.group(2))
    return result


def _load_config(vault_root) -> dict:
    """读 <vault>/config（committed，partial override），无则 templates/config.example，
    合并到 _CONFIG_DEFAULTS 之上（残缺键回落默认）。"""
    cfg = _config_path(vault_root)
    merged = dict(_CONFIG_DEFAULTS)
    if not cfg.exists():
        return merged
    merged.update(_parse_config_text(cfg.read_text(encoding="utf-8")))
    return merged


def _has_journal_residue(vault_root) -> bool:
    """<vault>/.session/ 下存在任一非空（st_size>0）.jsonl → True。"""
    session_dir = Path(vault_root) / ".session"
    if not session_dir.exists():
        return False
    return any(jf.stat().st_size > 0 for jf in session_dir.glob("*.jsonl"))


def _alias_conflict_pairs(vault_root):
    """扫全库 aliases，返回 (conflict_pairs, conflicted_slugs)：
    - conflict_pairs: list[(slug_a, slug_b)]——每个被多卡声明的 alias 的 2-combinations。
    - conflicted_slugs: set[str]——所有卷入冲突的 slug。"""
    owners = _collect_alias_owners(vault_root)
    pairs, conflicted = [], set()
    for owner_list in owners.values():
        unique = sorted(set(owner_list))
        if len(unique) >= 2:
            for a, b in itertools.combinations(unique, 2):
                pairs.append((a, b))
                conflicted.add(a)
                conflicted.add(b)
    return pairs, conflicted


def plan_compile(vault_root, raw_dir=None, adapters_dir=None) -> dict:
    """核心：算每 raw 的 sha256+adapter_version 与 manifest 双比对，输出待编译清单；
    （av 为映射，按该 raw 的 type 取项比对；旧单值 str 恒不匹配 → 待重编自愈）
    alias 前置预检（冲突卡对应 raw 剔除）；batch 超限检测；journal 残留检测。

    返回 PlanResult（dict，字段名锁定，brief §2）：
        to_compile, skipped, alias_conflicts, batch_limit_exceeded, batch_limit, journal_residue。
    raw_dir 默认 vault_root/raw；adapters_dir 默认 PROTOCOL_DIR/adapters。"""
    root = Path(vault_root)
    raw_root = Path(raw_dir) if raw_dir is not None else root / "raw"
    adapters = Path(adapters_dir) if adapters_dir is not None else PROTOCOL_DIR / "adapters"
    manifest = load_manifest(root)

    # 反向索引：raw 相对路径 → 依赖它的卡 slug 列表（raw_hashes 含之 或 origin==之）。
    raw_to_slugs = {}
    for slug, entry in manifest.items():
        for rp in entry.get("raw_hashes", {}).keys():
            raw_to_slugs.setdefault(rp, []).append(slug)
        origin = entry.get("origin")
        if origin and origin != "manual":
            raw_to_slugs.setdefault(origin, []).append(slug)

    # --- 逐 raw 双比对（sha256 + adapter_version，两者皆未变才 skipped）---
    to_compile, skipped = [], []
    if raw_root.exists():
        for raw_path in sorted(raw_root.rglob("*.md")):
            rel = str(raw_path.relative_to(root)).replace("\\", "/")
            h = compute_file_hash(raw_path)
            parts = raw_path.relative_to(raw_root).parts
            rtype = parts[0] if parts else ""
            av = compute_adapter_version(adapters, rtype)
            matched = False
            for slug in raw_to_slugs.get(rel, []):
                entry = manifest[slug]
                av_rec = entry.get("adapter_version")
                if (entry.get("raw_hashes", {}).get(rel) == h
                        and isinstance(av_rec, dict)
                        and av_rec.get(rtype) == av):
                    matched = True
                    break
            (skipped if matched else to_compile).append(rel)

    # --- alias 前置预检（SCHEMA §4.4）---
    # 冲突对由 _alias_conflict_pairs 扫描（brief §4 step3 允许）。build_link_index 不在此跑
    # （lint 自行调；plan_compile 不读其返回值——原 _slugs/_alias_to_slug 未用，A1 删死代码）。
    alias_conflicts, conflicted_slugs = _alias_conflict_pairs(root)
    # 冲突卡对应的 raw 从 to_compile 剔除（首轮 1:1：冲突卡先不重编，待人工归一）
    excluded_raws = set()
    for slug in conflicted_slugs:
        entry = manifest.get(slug, {})
        excluded_raws.update(entry.get("raw_hashes", {}).keys())
        origin = entry.get("origin")
        if origin and origin != "manual":
            excluded_raws.add(origin)
    to_compile = [r for r in to_compile if r not in excluded_raws]

    # --- batch 超限（config compile_batch_limit，默认 10）---
    batch_limit = _load_config(root).get("compile_batch_limit", 10)
    batch_limit_exceeded = len(to_compile) > batch_limit

    # --- journal 残留（.session/ 下非空 .jsonl）---
    journal_residue = _has_journal_residue(root)
    # review I2：staging 残留检测——journal 为空的 .staging/*.md 对 plan 旧版不可见
    #（agent 弃批/中断产物）；提示 agent 跑 --recover 清理或确认后并入。
    staging_residue = (root / ".staging").is_dir() and any(
        (root / ".staging").glob("*.md"))

    return {
        "to_compile": to_compile,
        "skipped": skipped,
        "alias_conflicts": alias_conflicts,
        "batch_limit_exceeded": batch_limit_exceeded,
        "batch_limit": batch_limit,
        "journal_residue": journal_residue,
        "staging_residue": staging_residue,
    }


# ---- regen_index（T5c）--------------------------------------------------------
# M6 机械层：读全库卡 frontmatter 的 slug/title/status，按 type 固定序机械重组
# INDEX.md 全文（**不写盘**——写盘由 commit_session 负责，5d）。保留人工批注（human-notes
# 标记对）。不调 LLM；只读 wiki/ 卡（SCHEMA §11 / §10.2）。stdlib 优先。
# _INDEX_TYPE_ORDER（上方已定义，单一源）提供 (type, dir) 映射 + 固定序；regen_index 用其
# 单数 type 作 INDEX 组标题。不复用 _iter_wiki_cards（后者只 yield 复数目录名）。
# ------------------------------------------------------------------------------

_HN_START = "<!-- human-notes:start -->"
_HN_END = "<!-- human-notes:end -->"


def _extract_human_notes(old_text):
    """从旧 INDEX 文本抽取成对的 human-notes 标记块（含标记本身，原样）。
    标记不成对（仅 start 或仅 end）或无标记 → 返回 ""（不注回，SCHEMA §11）。
    SCHEMA §11 暗示单 human-notes 块；若 old_text 含多块，只保第一个（find 首个 start→end，C3）。"""
    if not old_text:
        return ""
    i = old_text.find(_HN_START)
    if i < 0:
        return ""
    j = old_text.find(_HN_END, i + len(_HN_START))
    if j < 0:
        return ""
    return old_text[i:j + len(_HN_END)]


def regen_index(vault_root, old_index_text) -> str:
    """机械重组 INDEX.md 全文（返回新文本，**不写盘**——写盘由调用方 commit_session 负责，5d）。

    - vault_root: vault 根路径。
    - old_index_text: 旧 INDEX.md 全文（str）；从其抽取 human-notes 标记对内容注回。可为 ""。
    返回：新 INDEX.md 全文（str）。

    规则（SCHEMA §11 + §2 + §10.2）：
    - 按 8 type 固定序分组（concept→entity→source→topic→comparison→howto→decision→query）；
      组内按 slug 字典序（确定重组，同输入同输出，避免无意义 git diff，I3）。
    - 每条纯文本一行：`- {slug} — {title} ({status})`（与现有 INDEX.md 一致；**不用 [[ ]]**，
      §10.2 孤儿规则——避免每卡被计 1 入链）。
    - 空组仍输出组标题 + `（暂无 {type} 卡）`（固定 8 组恒在）。
    - 固定简短 header（不依赖 old，最小 diff 与确定性）。
    - human-notes 标记对（成对）原样注回到末尾（type 分组之后）。
    """
    wiki = Path(vault_root) / "wiki"
    out = ["# INDEX", "",
           "> 由 compile.py 机械重组（slug/title/status，不走 LLM）；保留下方 human-notes。", ""]

    for type_name, dir_name in _INDEX_TYPE_ORDER:
        out.append(f"## {type_name}")
        out.append("")
        entries = []
        d = wiki / dir_name
        if d.exists():
            for card in d.glob("*.md"):
                try:
                    fm, _ = parse_card(str(card))
                except Exception:
                    fm = {}
                slug = card.stem
                title = fm.get("title") or slug
                status = fm.get("status") or "?"  # 缺失/空 → "?"（避免空括号 "()"，A12）
                summary = fm.get("summary") or ""
                entries.append((slug, title, status, summary))
        entries.sort(key=lambda e: e[0])
        if entries:
            for slug, title, status, summary in entries:
                line = f"- {slug} — {title} ({status})"
                if summary:
                    line += f" — {summary}"
                out.append(line)
        else:
            out.append(f"（暂无 {type_name} 卡）")
        out.append("")

    hn = _extract_human_notes(old_index_text)
    if hn:
        out.append(hn)

    return "\n".join(out).rstrip("\n") + "\n"


def _append_journal_line(sid, vault_root, entry: dict) -> Path:
    """append 一行 JSON 到 <vault>/.session/<sid>.jsonl（目录/文件如缺则建）。
    journal-append CLI 与 append_related（BL-39）共用（DRY）。字段序 = AGENTS §1③。"""
    session_dir = Path(vault_root) / ".session"
    session_dir.mkdir(parents=True, exist_ok=True)
    path = session_dir / f"{sid}.jsonl"
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return path


def journal_append(vault_root, sid, card, action, raw="", tokens=0, model="") -> dict:
    """--journal-append 核心（BL-44②）：agent 只声明语义字段，hash 全由 engine 算。
    - baseline：created → None；updated → manifest[card].content_hash（无条目 → None）；
      skipped:* → wiki 卡磁盘现值（卡不在 → None）——对齐 AGENTS §3 冲突记录语义。
    - new：staging 卡存在 → compute_file_hash（归一口径）；skipped:* → None。
    - created/updated 要求 staging 存在（缺失抛 FileNotFoundError，CLI 转 rc=1）。"""
    root = Path(vault_root)
    staging = root / ".staging" / f"{card}.md"
    manifest = load_manifest(root)
    if action.startswith("skipped"):
        baseline = None
        for tdir in _TYPE_DIRS:
            wiki_p = root / "wiki" / tdir / f"{card}.md"
            if wiki_p.exists():
                baseline = compute_file_hash(wiki_p)
                break
        new_hash = None
    else:
        if not staging.exists():
            raise FileNotFoundError(f"staging 卡缺失: {staging}")
        baseline = None if action == "created" else manifest.get(card, {}).get("content_hash")
        new_hash = compute_file_hash(staging)
    entry = {
        "card": card, "action": action,
        "baseline_content_hash": baseline, "new_content_hash": new_hash,
        "raw": raw or "", "tokens": tokens, "model": model or "",
    }
    _append_journal_line(sid, root, entry)
    return entry


def _append_related_line(text: str, link_slug: str) -> str:
    """在 ## 相关 节尾追加 `- [[link]]` 行；无该节 → 文末建节。
    byte-preserving（审查 I1）：读入方须传 read_bytes().decode（非 read_text——后者
    universal newlines 会把 CRLF 翻成 LF）；本函数检测主导行尾 eol，操作态归一 LF、
    产出统一回 eol（混合行尾卡会被统一为主导 eol——vault 实际不存在，hash 归一无碍）。"""
    eol = "\r\n" if "\r\n" in text else "\n"
    norm = text.replace("\r\n", "\n")
    lines = norm.split("\n")
    sec_start = None
    for i, ln in enumerate(lines):
        if ln.startswith("## 相关"):
            sec_start = i
            break
    if sec_start is None:
        out = norm.rstrip("\n") + f"\n\n## 相关\n- [[{link_slug}]]\n"
    else:
        insert_at = len(lines)
        for i in range(sec_start + 1, len(lines)):
            if lines[i].startswith("## "):
                insert_at = i
                break
        j = insert_at
        while j > sec_start + 1 and lines[j - 1].strip() == "":
            j -= 1
        lines.insert(j, f"- [[{link_slug}]]")
        out = "\n".join(lines)
    return out.replace("\n", eol) if eol == "\r\n" else out


# 围栏代码块正则（SCHEMA §10.2）：``` ... ``` 块内的 [[link]] 不计为语义链。
# DOTALL 跨行、非贪婪匹配首个闭合 ```；未闭合围栏不匹配（保留原文，保守）。
# BL-52 起为 compile/lint 共用单一真相源（lint 从此处 import），链口径不再分叉。
_FENCED_RE = re.compile(r"```.*?```", re.DOTALL)


def _strip_fenced_blocks(text):
    """移除围栏代码块（``` ... ```，含 ```dataview）内的内容（SCHEMA §10.2）。
    Dataview 查询块内的 [[link]] 不计为静态入链。未闭合围栏不匹配（保留原文，保守）。
    行内反引码 `[[x]]` 不移除（SCHEMA 只要求 Dataview 块；行内双链极少，YAGNI）。
    BL-52：自 lint 移入（compile._has_link 与 lint 各 rule 共用）。"""
    return _FENCED_RE.sub("", text)


def _has_link(text: str, slug: str) -> bool:
    """正文是否含指向 slug 的双链（精确闭合 `[[slug]]` 或带 alias/锚点/转义管道
    前缀 `[[slug|`/`[[slug#`/`[[slug\\|`）。判定前先剥围栏代码块（SCHEMA §10.2；
    BL-52：围栏内 [[slug]] 字面量不算语义链，与 lint 链口径一致）。"""
    stripped = _strip_fenced_blocks(text)
    return (f"[[{slug}]]" in stripped) or (f"[[{slug}|" in stripped) \
        or (f"[[{slug}#" in stripped) or (f"[[{slug}\\|" in stripped)


def append_related(vault_root, sid, link_slug, to_slugs) -> dict:
    """--append-related 核心（BL-39）：把 [[link_slug]] 追加到 N 张 wiki 既有卡 ## 相关。
    逐卡（跳过不阻塞其余）：
    - staging 已有该卡 → **merged_staging（BL-51：engine 自动并入）**——直接改既有
      staging 追加行 + journal updated（与 agent 手工处置等价：本批半成品基底已过
      乐观锁；commit last-wins + 提交校验双重兜底；多实体批量反链零手工链）；
    - wiki 卡缺失 → missing；manifest 无条目 → skipped_conflict + 提示先 --sync（**plan 层
      防御增强，spec A2 未列**——防 journal 写了但卡无 manifest 条目的账实不符）；
    - 乐观锁冲突（磁盘 ≠ manifest）→ skipped_conflict + journal skipped:conflict 行
      （baseline=磁盘现值、new=null，对齐 AGENTS §3）；
    - 正文已含 [[link_slug]] → skipped_idempotent（无 journal 行；staging 文本同查）；
    - 否则 staging 写追加版 + journal updated 行（tokens=0/model=engine/raw=""）。
    不 bump updated（§14：_has_substantive_change 排除 ## 相关，commit 侧天然不 bump）。"""
    root = Path(vault_root)
    manifest = load_manifest(root)
    result = {"appended": [], "merged_staging": [], "skipped_conflict": [],
              "skipped_idempotent": [], "missing": []}
    for slug in to_slugs:
        staging_p = root / ".staging" / f"{slug}.md"
        if staging_p.exists():
            # BL-51：staging 占用 → engine 自动并入（staging 是安全半成品：写入时已过
            # 乐观锁；幂等同查 staging 文本；journal updated 刷最终 hash）。
            # review I1：并入前复查乐观锁——staging 的成立前提是 wiki 基底仍 == manifest；
            # 批次窗口内 wiki 被外部改（Obsidian/他批）→ 不并入报冲突；wiki 卡已删 → missing。
            merge_card = None
            for tdir in _TYPE_DIRS:
                cand = root / "wiki" / tdir / f"{slug}.md"
                if cand.exists():
                    merge_card = cand; break
            if merge_card is None:
                result["missing"].append(slug); continue   # 基底已不存在，不复活旧半成品
            if slug in manifest:
                merge_disk = compute_file_hash(merge_card)
                if merge_disk != manifest[slug].get("content_hash"):
                    result["skipped_conflict"].append(slug)
                    _append_journal_line(sid, root, {
                        "card": slug, "action": "skipped:conflict",
                        "baseline_content_hash": merge_disk, "new_content_hash": None,
                        "raw": "", "tokens": 0, "model": "engine"})
                    print(f"  跳过 {slug}: 乐观锁冲突（wiki 基底 ≠ manifest，staging 不并入）")
                    continue
            #（slug 不在 manifest：无 baseline 可比，维持并入——commit 侧自愈注册，结局无害）
            st_text = staging_p.read_bytes().decode("utf-8")
            if _has_link(st_text, link_slug):
                result["skipped_idempotent"].append(slug); continue
            new_text = _append_related_line(st_text, link_slug)
            staging_p.write_bytes(new_text.encode("utf-8"))
            _append_journal_line(sid, root, {
                "card": slug, "action": "updated",
                "baseline_content_hash": manifest[slug].get("content_hash") if slug in manifest else None,
                "new_content_hash": compute_file_hash(staging_p),
                "raw": "", "tokens": 0, "model": "engine"})
            result["merged_staging"].append(slug)
            print(f"  并入 {slug}: 已有 staging，追加 [[{link_slug}]]")
            continue
        card_path = None
        for tdir in _TYPE_DIRS:
            cand = root / "wiki" / tdir / f"{slug}.md"
            if cand.exists():
                card_path = cand; break
        if card_path is None:
            result["missing"].append(slug); continue
        if slug not in manifest:
            result["skipped_conflict"].append(slug)
            print(f"  跳过 {slug}: manifest 无条目（先跑 --sync 注册）")
            continue
        text = card_path.read_bytes().decode("utf-8")   # 不翻译行尾（审查 I1）
        if _has_link(text, link_slug):
            result["skipped_idempotent"].append(slug); continue
        disk_hash = compute_file_hash(card_path)
        if disk_hash != manifest[slug].get("content_hash"):
            result["skipped_conflict"].append(slug)
            _append_journal_line(sid, root, {
                "card": slug, "action": "skipped:conflict",
                "baseline_content_hash": disk_hash, "new_content_hash": None,
                "raw": "", "tokens": 0, "model": "engine"})
            print(f"  跳过 {slug}: 乐观锁冲突（磁盘 ≠ manifest）")
            continue
        new_text = _append_related_line(text, link_slug)
        staging = root / ".staging" / f"{slug}.md"
        staging.parent.mkdir(parents=True, exist_ok=True)
        staging.write_bytes(new_text.encode("utf-8"))   # bytes 落盘不引入行尾转换
        _append_journal_line(sid, root, {
            "card": slug, "action": "updated",
            "baseline_content_hash": manifest[slug].get("content_hash"),
            "new_content_hash": compute_file_hash(staging),
            "raw": "", "tokens": 0, "model": "engine"})
        result["appended"].append(slug)
    return result


_STOPWORDS = {"the", "a", "an", "of", "for", "and", "to", "in", "on", "with", "guide", "survey"}


def _title_tokens(title) -> set:
    """标题 token 化（小写、非字母数字切分、去停用词）；中文无空格天然弱（tags/alias 主通道）。"""
    toks = re.split(r"[^A-Za-z0-9]+", str(title or "").lower())
    return {t for t in toks if len(t) > 1 and t not in _STOPWORDS}


def _tags_overlap(a, b) -> bool:
    """共享 tag：精确相等或前缀包含（对齐 F4 成员反查含子 tag；spec I6 与 §2 同步此口径）。"""
    for ta in a:
        for tb in b:
            if ta == tb or ta.startswith(tb + "/") or tb.startswith(ta + "/"):
                return True
    return False


def find_related(vault_root, slug) -> list:
    """--find-related 核心（BL-40）：读 staging 卡（无则回退 wiki）按 §2 四启发式扫全库候选。
    只读，不写盘不进 journal。返回 [{slug, signals}] 按命中信号数降序、同数 slug 字典序。"""
    root = Path(vault_root)
    src = root / ".staging" / f"{slug}.md"
    if not src.exists():
        for tdir in _TYPE_DIRS:
            cand = root / "wiki" / tdir / f"{slug}.md"
            if cand.exists():
                src = cand; break
    if not src.exists():
        return []
    fm, body = parse_card(str(src))
    my_tags = fm.get("tags") or []
    if isinstance(my_tags, str):
        my_tags = [my_tags]
    my_alias_set = {a.lower() for a in _card_aliases(fm)}
    my_alias_set.update({str(fm.get("slug", slug)).lower(), str(fm.get("title", "")).lower()})
    my_tokens = _title_tokens(fm.get("title"))
    results = []
    for cand_slug, tdir, cand_fm in _iter_wiki_cards(root):
        if cand_slug == slug:
            continue
        cand_body = (root / "wiki" / tdir / f"{cand_slug}.md").read_text(encoding="utf-8")
        cand_tags = cand_fm.get("tags") or []
        if isinstance(cand_tags, str):
            cand_tags = [cand_tags]
        signals = []
        if _tags_overlap(my_tags, cand_tags):
            signals.append("tag")
        cand_alias_set = {a.lower() for a in _card_aliases(cand_fm)}
        cand_alias_set.update({cand_slug.lower(), str(cand_fm.get("title", "")).lower()})
        if my_alias_set & cand_alias_set:
            signals.append("alias")
        if _has_link(cand_body, slug) or _has_link(body, cand_slug):
            signals.append("backlink")
        if my_tokens & _title_tokens(cand_fm.get("title")):
            signals.append("title")
        if signals:
            results.append({"slug": cand_slug, "signals": signals})
    results.sort(key=lambda r: (-len(r["signals"]), r["slug"]))
    return results


# ---- commit_session（T5d）-----------------------------------------------------
# M5 提交半：读 session journal 作变更集（不靠 git diff），staging 卡原子落盘到 wiki/，
# 更新 manifest + INDEX + log，清空 journal。复用 T5b（_write_manifest / compute_file_hash /
# compute_adapter_version / load_manifest / parse_card）+ T5c（regen_index）。
# 真相源：AGENTS §1④（--commit 流程）+ SCHEMA §8（manifest）+ §12（log）+ §2（type→目录）。
# 配套延期（brief §7）：--recover 不做（重算校验 T3 / updated bump T4 / log 轮转 T5 已实现）。
# _TYPE_TO_DIR（上方已定义，单一源派生）提供 type→复数目录映射；commit_session 用之。
# ------------------------------------------------------------------------------


def commit_session(sid, vault_root) -> dict:
    """读 `<vault>/.session/<sid>.jsonl` 作变更集（AGENTS §1④，不靠 git diff）；
    同 card 多条 journal 取最后一条（I5，new_content_hash 最新）；staging 卡逐个
    os.replace 到 wiki/<复数目录>/<slug>.md；regen_index 重组 INDEX.md 并写盘；append
    log.md（tokens/model 取自 journal）；write-temp+rename 原子写 manifest（manifest/hash
    正本**最后写**）；清空 journal（最终门控）。返回 CommitResult。

    CommitResult = {"committed": [slug], "skipped": [slug], "suspect": [slug]}；
    suspect = staging 缺失 / 重算 hash != journal 的卡（附录 C2 v1.3，F5）。"""
    root = Path(vault_root)
    journal_path = root / ".session" / f"{sid}.jsonl"

    # journal 不存在 / 空（0 行）→ 无事可提交，不写盘（brief §3）
    if not journal_path.exists():
        return {"committed": [], "skipped": [], "suspect": []}
    raw_lines = [ln for ln in journal_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not raw_lines:
        return {"committed": [], "skipped": [], "suspect": []}

    # BL-54/55：统一盖章先于一切 sha 计算（log_raw_to_sha / raw_hashes / content_hash
    # 同读投影后字节——log 账本与 manifest 对同一 raw 记同一 sha）；盖章自管 manifest
    # hash 刷新与落盘，本函数后续 load_manifest 读到已收敛态。
    stamp_raw_tags(root)

    # 按 card 去重，取最后一条（I5：同卡多次改取最新 new_content_hash）
    by_card = {}
    for ln in raw_lines:
        e = json.loads(ln)
        by_card[e["card"]] = e

    committed, skipped, suspect = [], [], []
    staging_dir = root / ".staging"
    manifest = load_manifest(root)
    manifest_updates = {}
    log_raw_to_sha = {}   # raw 相对路径 → sha256（保序去重；文件不存在 → None）
    total_tokens = 0
    log_models = []       # 去重 model（保序）

    for slug, entry in by_card.items():
        # session 级 log 聚合：tokens 含 skipped 卡的编译尝试开销（session 级总开销，非仅 committed，C1）
        total_tokens += entry.get("tokens") or 0
        raw = entry.get("raw") or ""
        if raw and raw not in log_raw_to_sha:
            log_raw_to_sha[raw] = (compute_file_hash(root / raw)
                                   if (root / raw).exists() else None)
        model = entry.get("model") or ""
        if model and model not in log_models:
            log_models.append(model)

        # skipped:conflict 或 new_content_hash=null → 入 skipped（brief §3）
        new_hash = entry.get("new_content_hash")
        if entry.get("action") == "skipped:conflict" or new_hash is None:
            skipped.append(slug)
            continue

        # F5 提交校验（附录 C2 v1.3）：重算 staging 卡 content_hash == journal new_content_hash
        # 且文件存在；缺失 / 不一致 → suspect（跳过提交、报告），不提交损坏卡。
        staging_path = staging_dir / f"{slug}.md"
        if not staging_path.exists():
            suspect.append(slug)
            continue
        disk_hash = compute_file_hash(staging_path)
        if disk_hash != new_hash:
            suspect.append(slug)
            continue

        # 读 staging frontmatter：type（→复数目录）+ updated（不造日期）
        fm, _ = parse_card(str(staging_path))
        card_type = fm.get("type", "")
        dir_name = _TYPE_TO_DIR.get(card_type)
        if dir_name is None:          # type 无效 → skipped（不阻塞其余卡）
            skipped.append(slug)
            continue

        # BL-32：source 卡机械注入 ## 原文 段（markdown link 可点追溯 raw，spec §3.1/§7.1）。
        # F5 校验已过（用注入前 staging hash）；注入后重算 disk_hash 供后续 final_hash。
        if card_type == "source":
            if _inject_source_links(staging_path, fm.get("sources") or [], fm.get("title", "")):
                disk_hash = compute_file_hash(staging_path)

        # F5 updated bump（SCHEMA §14）：action=updated 且旧 wiki 卡存在 → 比对；
        # 实质变更 → _bump_updated_inplace 改写 staging updated=today + 重算 final_hash。
        # 否则 final_hash = disk_hash（T3 重算通过的值）。created / 旧卡缺失 → 不 bump。
        final_hash = disk_hash
        if entry.get("action") != "created":
            old_path = root / "wiki" / dir_name / f"{slug}.md"
            if old_path.exists():
                old_text = old_path.read_text(encoding="utf-8")
                new_text = staging_path.read_text(encoding="utf-8")
                if _has_substantive_change(old_text, new_text):
                    _bump_updated_inplace(staging_path)
                    final_hash = compute_file_hash(staging_path)

        # bump 后 updated 值（final_hash != disk_hash 当作 bump 发生 → today；否则原 fm updated）
        updated_val = (datetime.date.today().isoformat()
                       if final_hash != disk_hash
                       else (fm.get("updated", "") or ""))

        # os.replace 原子落盘（staging 先落盘；同卷，R3）
        dest = root / "wiki" / dir_name / f"{slug}.md"
        dest.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staging_path, dest)

        # manifest 字段裁决：origin/av/raw_hashes 统一走 _derive_sources_fields（BL-36①③）。
        # sources 非空→origin=sources[0]；sources 空→fallback journal raw；再空→manual。
        # recover 临时态语义不适用 commit（commit 写完整字段）。
        origin, raw_hashes, adapter_version = _derive_sources_fields(
            root, _normalize_sources(fm.get("sources")), fallback_raw=raw,
            card_type=card_type)

        manifest_updates[slug] = {
            "type": card_type,
            "origin": origin,
            "raw_hashes": raw_hashes,
            "content_hash": final_hash,       # F5：bump 改写 staging 则用 final_hash
            "adapter_version": adapter_version,
            "protocol_version": compute_protocol_version(),
            "last_session": sid,
            "updated": updated_val,            # F5：实质变更 bump 到 today，否则原值
        }
        committed.append(slug)

    # 原子提交流程（brief §4 step4-6）：staging 落盘（上方循环）→ regen INDEX 写盘 →
    # append log → manifest/hash 正本**最后写** → 清空 journal（最终门控）。
    # 仅当有 committed 卡才写 INDEX/log/manifest（无 committed = 无产出，只清空 journal）。
    if committed:
        manifest.update(manifest_updates)

        index_path = root / "wiki" / "INDEX.md"
        old_index = index_path.read_text(encoding="utf-8") if index_path.exists() else ""
        index_path.write_text(regen_index(str(root), old_index), encoding="utf-8")

        # BL-53 raw_bytes：session raw 清单（log_raw_to_sha，去重后）内各文件 stat 求和；
        # missing raw 跳过不计（与 log_raw_to_sha 对 missing 记 None 的既有防御同型）。
        log_raw_bytes = sum((root / r).stat().st_size for r in log_raw_to_sha
                            if (root / r).exists())
        _append_session_log(root / "wiki" / "log.md", sid, log_raw_to_sha,
                            committed, total_tokens, log_models, log_raw_bytes)

        # F4 topic 前两区机械重生（compile 期入口 · spec §F4）：扫全库 topic 卡，
        # 重生 zone①静态列表 + zone②Dataview（成员按 tag-of 反查，定位句派生 summary），
        # 写回 wiki/topics/。改动的 topic 卡 content_hash 同步进 manifest（updated / last_session
        # 不改——机械重组非语义编辑）。此时 journal'd 卡已落盘，成员反查读到最新。
        topic_changes = _regen_topics_two_zones(str(root))
        for tslug, new_hash in topic_changes.items():
            if tslug in manifest:
                manifest[tslug]["content_hash"] = new_hash

        _write_manifest(root, manifest)                       # manifest/hash 正本最后写

    # 清空 journal（brief §4 step7；最终门控；截断 0 字节，plan_compile.journal_residue 不误报）
    journal_path.write_bytes(b"")

    return {"committed": committed, "skipped": skipped, "suspect": suspect}


_LOG_ROTATE_LINES = 1000


def _rotate_log_if_needed(log_path):
    """F5 log 轮转（SCHEMA §12）：log.md 行数 > 1000 → 内容并入 log-YYYY-MM.md（当月），
    log.md 重置为 header（'# log'）。archive 已存在 → append（同月多次轮转不覆盖）；
    不存在 → 新建。log_path 不存在 → 空操作（_append_session_log 会创建）。"""
    if not log_path.exists():
        return
    n = len(log_path.read_text(encoding="utf-8").splitlines())
    if n <= _LOG_ROTATE_LINES:
        return
    archive_path = log_path.parent / f"log-{datetime.date.today().strftime('%Y-%m')}.md"
    old_content = log_path.read_text(encoding="utf-8")
    if archive_path.exists():
        archive_path.write_text(
            archive_path.read_text(encoding="utf-8").rstrip("\n") + "\n\n" + old_content,
            encoding="utf-8")
    else:
        archive_path.write_text(old_content, encoding="utf-8")
    log_path.write_text("# log\n", encoding="utf-8")


def _append_session_log(log_path, sid, raw_to_sha, card_ids, tokens, models, raw_bytes):
    """append 一条 session 记录到 log.md（SCHEMA §12 / 现有 log.md 风格）。
    append-only（不重写历史）；append 前先 _rotate_log_if_needed：log.md >1000 行则归档
    （F5，SCHEMA §12）。date 用 datetime.date.today().isoformat()
    （log date = 提交时间，非"造日期"——与 sync_manifest 的 updated 不造日期原则不冲突）。"""
    _rotate_log_if_needed(log_path)
    date_str = datetime.date.today().isoformat()
    raws = list(raw_to_sha.keys())
    if raws:
        raw_line = ", ".join(raws)
        sha_line = ", ".join(raw_to_sha[r] or "?" for r in raws)
    else:
        raw_line = "无"
        sha_line = "-"
    model_line = ", ".join(models) if models else ""
    entry = (
        f"\n\n### session: {sid}\n\n"
        f"- date: {date_str}\n"
        f"- sid: {sid}\n"
        f"- raw: {raw_line}\n"
        f"- sha256: {sha_line}\n"
        f"- card_ids: [{', '.join(card_ids)}]\n"
        f"- tokens: {tokens}\n"
        f"- raw_bytes: {raw_bytes}\n"
        f"- model: {model_line}\n"
    )
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(entry)


# ---- F3 库管理命令（归档/恢复 · SCHEMA §8.5 · 不走 staging/journal）------------
# raw 失联的单源卡移 archive/ + manifest 标 archived；原子（逐个 os.replace +
# 失败回滚 + manifest 最后写）。归档卡移出活跃集（INDEX 自动排除）。
# ------------------------------------------------------------------------------

def archive_cards(vault_root, apply=False) -> dict:
    """F3：扫 raw_hashes 全源失联的单源卡，归档至 archive/<type>/<slug>.md（SCHEMA §8.5）。
    apply=False → dry-run（列候选，不移文件；archive 后 lint references_archived 自然报引用影响）；
    apply=True → 移文件 + manifest 标 archived/archived_at + regen INDEX + _write_manifest 最后写。
    多源卡部分失联不归档；manual 卡（raw_hashes={}）不涉及；已归档卡跳过。
    原子：逐个 os.replace(wiki→archive)，任一失败 → 已移的 os.replace 回 wiki + manifest 不写。
    返回：apply → {"archived": [slug]}；dry-run → {"candidates": [slug], "archived": []}；
    无可归档 → {"archived": []}（两键恒在，dry-run / 空时 archived 为空列表）。"""
    root = Path(vault_root)
    manifest = load_manifest(root)
    candidates = []
    for slug, entry in manifest.items():
        if not isinstance(entry, dict) or entry.get("archived"):
            continue
        raw_hashes = entry.get("raw_hashes", {})
        if not raw_hashes:
            continue  # manual 卡不涉及
        lost = [rp for rp in raw_hashes.keys() if not (root / rp).exists()]
        if lost and len(lost) == len(raw_hashes):
            candidates.append(slug)
    if not candidates:
        print("无可归档卡（raw_hashes 全源失联的单源卡）。")
        return {"archived": []}
    if not apply:
        print(f"将归档 {len(candidates)} 卡（dry-run，--apply 执行）:")
        for slug in candidates:
            print(f"  - {slug}")
        return {"candidates": candidates, "archived": []}
    # apply：原子移动
    moved = []  # [(slug, src, dst)]
    try:
        for slug in candidates:
            entry = manifest[slug]
            dir_name = _TYPE_TO_DIR.get(entry.get("type", ""))
            if not dir_name:
                continue
            src = root / "wiki" / dir_name / f"{slug}.md"
            dst = root / "archive" / dir_name / f"{slug}.md"
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.replace(src, dst)   # 原子移动
            moved.append((slug, src, dst))
            entry["archived"] = True
            entry["archived_at"] = datetime.date.today().isoformat()
    except OSError as e:
        # 回滚：已移的移回 wiki/
        for slug, src, dst in moved:
            os.replace(dst, src)
            manifest[slug]["archived"] = False
            manifest[slug].pop("archived_at", None)
        print(f"归档失败（{e}），已回滚 {len(moved)} 卡。manifest 未改。")
        raise
    # 全部移动成功 → regen INDEX + manifest 最后写
    index_path = root / "wiki" / "INDEX.md"
    old_index = index_path.read_text(encoding="utf-8") if index_path.exists() else ""
    index_path.write_text(regen_index(str(root), old_index), encoding="utf-8")
    _write_manifest(root, manifest)
    print(f"归档 {len(moved)} 卡：{', '.join(s for s, _, _ in moved)}")
    return {"archived": [s for s, _, _ in moved]}


def restore_card(vault_root, slug) -> dict:
    """F3：从 archive/<type>/<slug>.md 恢复到 wiki/<type>/<slug>.md（SCHEMA §8.5）。
    清 manifest archived/archived_at + regen INDEX + _write_manifest 最后写。
    raw 仍缺则保留 raw_hashes（lint 重报 raw_lost 提醒）。返回 {"restored": [slug]}。"""
    root = Path(vault_root)
    manifest = load_manifest(root)
    entry = manifest.get(slug)
    if not entry or not isinstance(entry, dict):
        print(f"{slug} 不在 manifest。")
        return {"restored": []}
    if not entry.get("archived"):
        print(f"{slug} 未归档（archived != true）。")
        return {"restored": []}
    dir_name = _TYPE_TO_DIR.get(entry.get("type", ""))
    if not dir_name:
        print(f"{slug} type 无效：{entry.get('type', '')}")
        return {"restored": []}
    src = root / "archive" / dir_name / f"{slug}.md"
    dst = root / "wiki" / dir_name / f"{slug}.md"
    if not src.exists():
        print(f"归档卡文件不存在：{src}")
        return {"restored": []}
    dst.parent.mkdir(parents=True, exist_ok=True)
    os.replace(src, dst)
    entry["archived"] = False
    entry["archived_at"] = None
    index_path = root / "wiki" / "INDEX.md"
    old_index = index_path.read_text(encoding="utf-8") if index_path.exists() else ""
    index_path.write_text(regen_index(str(root), old_index), encoding="utf-8")
    _write_manifest(root, manifest)
    print(f"恢复 {slug} → wiki/{dir_name}/。")
    return {"restored": [slug]}


def rename_card(vault_root, old, new) -> dict:
    """F6：slug 改名（SCHEMA §4.2）——迁移 manifest 条目 + 全库替换 [[old]]→[[new]] +
    旧 slug 入新卡 aliases。不走 staging/journal（运维命令）。
    流程：① 查 old 存在 + new 不冲突 → ② 读旧卡 + 加 old 到 aliases + 改 id → 写新卡 →
    ③ 全库替换 [[old]]→[[new]]（含 [[old|display]] 保留 display）→ ④ 删旧卡 →
    ⑤ manifest 迁移（del old, add new）+ regen INDEX + _write_manifest 最后写。
    返回 {"renamed": [new]} 或 {"renamed": []}（old 不存在 / new 已存在）。"""
    root = Path(vault_root)
    manifest = load_manifest(root)
    if old not in manifest:
        print(f"{old} 不在 manifest。")
        return {"renamed": []}
    if new in manifest:
        print(f"{new} 已存在（slug 碰撞），不覆盖。")
        return {"renamed": []}

    entry = manifest[old]
    dir_name = _TYPE_TO_DIR.get(entry.get("type", ""))
    if not dir_name:
        print(f"{old} type 无效：{entry.get('type', '')}")
        return {"renamed": []}

    old_path = root / "wiki" / dir_name / f"{old}.md"
    new_path = root / "wiki" / dir_name / f"{new}.md"
    if not old_path.exists():
        print(f"旧卡文件不存在：{old_path}")
        return {"renamed": []}

    # ① 读旧卡 + 加 old 到 aliases + 改 id
    fm, body = parse_card(str(old_path))
    aliases = fm.get("aliases", [])
    if isinstance(aliases, str):
        aliases = [aliases]
    if old not in aliases:
        aliases = list(aliases) + [old]
    fm["aliases"] = aliases
    fm["id"] = new
    # 用 _serialize_frontmatter 重写（canonical 风格）
    new_text = f"---\n{_serialize_frontmatter(fm)}\n---\n{body}"

    # ② 写新卡
    new_path.parent.mkdir(parents=True, exist_ok=True)
    new_path.write_text(new_text, encoding="utf-8")

    # ③ 全库替换 [[old]]→[[new]]（含 [[old|display]]，保留 display）
    _WIKILINK_OLD_RE = re.compile(r"\[\[" + re.escape(old) + r"([#|][^\]]*)?\]\]")
    for slug, tdir, _fm in _iter_wiki_cards(root):
        if slug == old:
            continue  # BL-13：旧卡 ④ 才删，③ 跳过避免多一次写-删往返
        card_path = root / "wiki" / tdir / f"{slug}.md"
        text = card_path.read_text(encoding="utf-8-sig")
        if _WIKILINK_OLD_RE.search(text):
            new_card_text = _WIKILINK_OLD_RE.sub(
                lambda m: f"[[{new}{m.group(1) or ''}]]", text)
            card_path.write_text(new_card_text, encoding="utf-8")

    # ④ 删旧卡
    old_path.unlink()

    # ⑤ manifest 迁移 + regen INDEX + _write_manifest 最后写
    new_hash = compute_file_hash(new_path)
    manifest[new] = dict(entry)
    manifest[new]["content_hash"] = new_hash
    del manifest[old]

    index_path = root / "wiki" / "INDEX.md"
    old_index = index_path.read_text(encoding="utf-8") if index_path.exists() else ""
    index_path.write_text(regen_index(str(root), old_index), encoding="utf-8")
    _write_manifest(root, manifest)
    print(f"改名 {old} → {new}（旧 slug 入 aliases，全库双链已替换）。")
    return {"renamed": [new]}


def bootstrap_vault(new_vault_path) -> dict:
    """新建空 vault（§6 bootstrap 动词）：目录骨架 + 空 INDEX/log + 空 manifest +
    从 templates seed 的 config + .obsidian 基础配置 + .gitignore（瞬态）+ git init。
    不调 LLM；确定性。返回 {"bootstrapped": <path>}。"""
    root = Path(new_vault_path)
    if root.exists() and any(root.iterdir()):
        print(f"目标非空：{root}（bootstrap 仅建空 vault，中止）")
        return {"bootstrapped": ""}
    # raw 目录（SCHEMA §2.5；_BOOTSTRAP_RAW_TYPES 单一源）
    for t in _BOOTSTRAP_RAW_TYPES:
        (root / "raw" / t).mkdir(parents=True, exist_ok=True)
    # wiki 8 type 目录
    for _type, dn in _INDEX_TYPE_ORDER:
        (root / "wiki" / dn).mkdir(parents=True, exist_ok=True)
    # 空 INDEX.md / log.md
    (root / "wiki" / "INDEX.md").write_text("# INDEX\n", encoding="utf-8")
    (root / "wiki" / "log.md").write_text("# log\n", encoding="utf-8")
    # 空 manifest（无条目；protocol_stale 只扫 wiki 卡，空库不报）
    _write_manifest(root, {})
    # config 从 templates seed（若模板在）
    cfg_src = TEMPLATES_DIR / "config.example"
    if cfg_src.exists():
        (root / "config").write_text(cfg_src.read_text(encoding="utf-8"), encoding="utf-8")
    # .gitignore：瞬态（vault 根 dot-dirs）+ .search/
    (root / ".gitignore").write_text(
        ".session/\n.staging/\n.ingest-in/\n.cache/\n.search/\n"
        ".obsidian/*\n!.obsidian/graph.json\n!.obsidian/snippets/\n"
        "!.obsidian/appearance.json\n!.obsidian/community-plugins.json\n", encoding="utf-8")
    # .obsidian seed（BL-58 分发地基）：新库开箱即带假 tag 压制 / 图谱隐 raw / Dataview
    # 启用清单。幂等由函数头「目标非空中止」前置保证（bootstrap 只在空目录落文件，
    # 不加逐文件存在守卫——避免不可达分支）。CSS 模板缺失则跳过 CSS 仍种其余三件
    # （对齐上方 config seed 的容错风格）。
    obsidian = root / ".obsidian"
    (obsidian / "snippets").mkdir(parents=True, exist_ok=True)
    css_src = TEMPLATES_DIR / "raw-tag-whitelist.css"
    if css_src.exists():
        (obsidian / "snippets" / "raw-tag-whitelist.css").write_bytes(css_src.read_bytes())
    (obsidian / "appearance.json").write_text(
        '{"enabledCssSnippets": ["raw-tag-whitelist"]}', encoding="utf-8")
    (obsidian / "graph.json").write_text(_OBSIDIAN_GRAPH_JSON, encoding="utf-8")
    (obsidian / "community-plugins.json").write_text('["dataview"]', encoding="utf-8")
    # git init（独立 repo，对齐 v1.6 §4.4）
    import subprocess
    try:
        subprocess.run(["git", "init", str(root)], check=True,
                       capture_output=True)
    except (FileNotFoundError, subprocess.CalledProcessError) as e:
        print(f"warning: git init 失败（{e}），目录骨架已建，请手工 git init。")
    print(f"bootstrap 完成：{root}（空 vault，含 raw/wiki 骨架 + config + .obsidian 基础配置 + .gitignore + git init）。")
    return {"bootstrapped": str(root)}


def migrate_protocol_version(vault_root, force=False) -> dict:
    """迁移：给 protocol_version 落后于当前的 manifest 条目刷新。
    - force=False（默认）：只补**缺** protocol_version 的（迁移期 backfill，幂等）。
    - force=True：刷新所有 protocol_version ≠ 当前的（含缺；协议变更后确认对齐，不重编内容）。
    返回 {"migrated": [slug]}（实际刷新的；已对齐的不计入，幂等）。"""
    root = Path(vault_root)
    manifest = load_manifest(root)
    current = compute_protocol_version()
    migrated = []
    for slug, entry in manifest.items():
        if not isinstance(entry, dict):
            continue
        pv = entry.get("protocol_version")
        if (force and pv != current) or (not force and pv is None):
            entry["protocol_version"] = current
            migrated.append(slug)
    if migrated:
        _write_manifest(root, manifest)
    print(f"迁移：{len(migrated)} 条目{'强制刷新' if force else '补'} protocol_version（{', '.join(migrated) or '无'}）。")
    return {"migrated": migrated}


def rederive_raw_hashes(vault_root) -> dict:
    """重算 manifest 全条目的 raw_hashes / origin / adapter_version——按 wiki 卡 frontmatter
    `sources` 派生（与 sync/commit 新口径一致）。用于历史 manifest 漏记修复（旧单源口径遗留：
    raw_hashes={} 或只记主源、origin 错标 manual）。

    派生口径（与 sync_manifest 对齐）：
    - 有 sources → origin=sources[0]、raw_hashes=各源、adapter_version=各存在源 type 映射。
    - 无 sources → origin=manual、raw_hashes={}、adapter_version={}。

    只在 raw_hashes/origin/adapter_version 实际变化时改 entry（幂等 + 报告真实改动数）；
    **不动** content_hash / protocol_version / last_session / updated / archived
    （不触 protocol_stale、不改变更集）。changed 非空才 _write_manifest。

    返回 {"rederived": [slug]}（实际改动的 slug 列表）。"""
    root = Path(vault_root)
    manifest = load_manifest(root)
    rederived = []
    for slug, entry in manifest.items():
        if not isinstance(entry, dict):
            continue
        dir_name = _TYPE_TO_DIR.get(entry.get("type", ""))
        if not dir_name:
            continue
        card_path = root / "wiki" / dir_name / f"{slug}.md"
        if not card_path.exists():
            continue  # 卡不在磁盘，跳过（不动该条目）
        try:
            fm, _ = parse_card(str(card_path))
        except Exception:
            fm = {}
        sources = _normalize_sources(fm.get("sources"))
        new_origin, new_raw_hashes, new_adapter_version = _derive_sources_fields(
            root, sources, card_type=fm.get("type", ""))
        changed = False
        if entry.get("raw_hashes") != new_raw_hashes:
            entry["raw_hashes"] = new_raw_hashes
            changed = True
        if entry.get("origin") != new_origin:
            entry["origin"] = new_origin
            changed = True
        if entry.get("adapter_version") != new_adapter_version:
            entry["adapter_version"] = new_adapter_version
            changed = True
        if changed:
            rederived.append(slug)
    if rederived:
        _write_manifest(root, manifest)
    print(f"重算：{len(rederived)} 条目 raw_hashes/origin/adapter_version（{', '.join(rederived) or '无'}）。")
    return {"rederived": rederived}


# ---- F7 崩溃恢复（--recover · 方案三 session journal 反演 · SCHEMA 附录 C2 v1.6）--------
# 按磁盘实际状态 + journal 意图，逐卡收敛 manifest 到与磁盘一致态。
# 四态判定：FORWARD（已落盘）/ MAINTAIN（未触及）/ ROLLBACK（未落盘）/ SUSPECT（损坏）。
# 全基于磁盘真值裁决 → 幂等。manifest 最后写（_write_manifest）。
# ---------------------------------------------------------------------------------------

def recover(vault_root) -> dict:
    """F7：检测 staging 残留 / 非空 session journal，按磁盘实际状态 + journal 意图
    收敛 manifest 到与磁盘一致态（附录 C2 v1.6）。已落盘卡前进、未落盘卡回退。
    清理 staging 残留、清空 journal。幂等（全基于磁盘真值裁决）。
    返回 {"recovered": [slug], "suspect": [slug], "staging_cleaned": int}。"""
    root = Path(vault_root)
    session_dir = root / ".session"
    staging_dir = root / ".staging"

    # 1. 收集所有非空 journal，by_card 去重（last wins，按文件名排序）
    by_card = {}
    journal_files = []
    if session_dir.exists():
        for jf in sorted(session_dir.glob("*.jsonl")):
            lines = [ln for ln in jf.read_text(encoding="utf-8").splitlines() if ln.strip()]
            if lines:
                journal_files.append(jf)
                for ln in lines:
                    e = json.loads(ln)
                    by_card[e["card"]] = e

    # 无 journal 残留 → 检查 staging 残留
    if not journal_files:
        staging_cleaned = 0
        if staging_dir.exists():
            for sf in staging_dir.glob("*.md"):
                sf.unlink()
                staging_cleaned += 1
        if staging_cleaned:
            print(f"清理 {staging_cleaned} 个 staging 残留（无 journal）。")
        else:
            print("无崩溃残留（journal 空 + staging 空），无事可做。")
        return {"recovered": [], "suspect": [], "staging_cleaned": staging_cleaned}

    # 2. load_manifest + 构建 wiki slug→dir 映射（created 卡找 type 用）
    manifest = load_manifest(root)
    wiki_card_dirs = {}
    for slug, tdir, _fm in _iter_wiki_cards(root):
        wiki_card_dirs[slug] = tdir

    # backfill protocol_version（迁移期或历史条目缺 → 补当前；幂等）
    _pv = compute_protocol_version()
    for _slug, _e in manifest.items():
        if isinstance(_e, dict) and "protocol_version" not in _e:
            _e["protocol_version"] = _pv

    recovered = []
    suspect = []

    # 3. 逐卡四态判定
    for slug, entry in by_card.items():
        new_hash = entry.get("new_content_hash")
        baseline = entry.get("baseline_content_hash")
        action = entry.get("action", "")

        # skipped:conflict → 未写 → 跳过
        if new_hash is None:
            staging_path = staging_dir / f"{slug}.md"
            if staging_path.exists():
                staging_path.unlink()
            continue

        # 确定 type → dir
        man_entry = manifest.get(slug)
        if isinstance(man_entry, dict):
            card_type = man_entry.get("type", "")
            dir_name = _TYPE_TO_DIR.get(card_type, "")
        else:
            dir_name = wiki_card_dirs.get(slug, "")

        # 确定磁盘状态
        card_path = root / "wiki" / dir_name / f"{slug}.md" if dir_name else None
        actual_hash = None
        if card_path and card_path.exists():
            actual_hash = compute_file_hash(card_path)

        staging_path = staging_dir / f"{slug}.md"
        staging_exists = staging_path.exists()

        if actual_hash is not None:
            # 卡在磁盘：读 frontmatter 供注册块算 raw_hashes（FORWARD/DEGRADE 共用；幂等，磁盘真值裁决）
            try:
                rec_fm, _ = parse_card(str(card_path))
            except Exception:
                rec_fm = {}
            rec_origin, rec_raw_hashes, _ = _derive_sources_fields(
                root, _normalize_sources(rec_fm.get("sources")), fallback_raw=entry.get("raw"),
                card_type=rec_fm.get("type", ""))
            # 卡在磁盘
            if actual_hash == new_hash:
                # FORWARD：已落盘 → manifest content_hash = new_hash
                if isinstance(man_entry, dict):
                    man_entry["content_hash"] = new_hash
                else:
                    # created 卡已落盘但 manifest 无条目 → 注册
                    manifest[slug] = {
                        "type": _dir_to_type(dir_name),
                        "origin": rec_origin,
                        "raw_hashes": rec_raw_hashes,
                        "content_hash": actual_hash,
                        "adapter_version": {},
                        "protocol_version": compute_protocol_version(),
                        "last_session": "",
                        "updated": "",
                    }
                recovered.append(slug)
            elif baseline and actual_hash == baseline:
                # MAINTAIN：未触及 → manifest 保 baseline，不动
                pass
            else:
                # DEGRADE：baseline 缺失 → 信磁盘（卡在磁盘，manifest 对齐 actual_hash）
                if isinstance(man_entry, dict):
                    man_entry["content_hash"] = actual_hash
                else:
                    manifest[slug] = {
                        "type": _dir_to_type(dir_name),
                        "origin": rec_origin,
                        "raw_hashes": rec_raw_hashes,
                        "content_hash": actual_hash,
                        "adapter_version": {},
                        "protocol_version": compute_protocol_version(),
                        "last_session": "",
                        "updated": "",
                    }
                recovered.append(slug)
        else:
            # 卡不在磁盘（正常窗口下 updated 卡永在磁盘；此分支=异常：旧卡被外部删）
            if action == "created":
                # ROLLBACK：created 未落盘（无旧版可丢）→ 删 staging 若有，manifest 不建
                # 幂等：staging 已删也无妨（action=created 恒 ROLLBACK，不误报 SUSPECT）
                if staging_exists:
                    staging_path.unlink()
            elif staging_exists:
                # RECOVER：updated/source 旧版被外部删、staging 新版是唯一副本 → 救数据
                # os.replace(staging→wiki) 落盘新版 + manifest=new（与 commit_session 同构）
                if not dir_name:
                    suspect.append(slug)        # type 无效无法落盘 → SUSPECT
                else:
                    dest = root / "wiki" / dir_name / f"{slug}.md"
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(staging_path, dest)
                    if isinstance(man_entry, dict):
                        man_entry["content_hash"] = new_hash
                    recovered.append(slug)
            else:
                # SUSPECT：非 created 卡不在磁盘 + staging 不在 → 真损坏（新旧版都没了）
                suspect.append(slug)

    # 4. 清所有 staging 残留（含 skipped:conflict 的 + 四态判定中未删的）
    staging_cleaned = 0
    if staging_dir.exists():
        for sf in staging_dir.glob("*.md"):
            sf.unlink()
            staging_cleaned += 1

    # 5. regen INDEX
    index_path = root / "wiki" / "INDEX.md"
    old_index = index_path.read_text(encoding="utf-8") if index_path.exists() else ""
    index_path.write_text(regen_index(str(root), old_index), encoding="utf-8")

    # 6. _write_manifest（收敛后 manifest · 最后写 · 原子）
    _write_manifest(root, manifest)

    # 7. 清空所有 journal
    for jf in journal_files:
        jf.write_bytes(b"")

    print(f"recover 完成：recovered {len(recovered)}，suspect {len(suspect)}，"
          f"staging cleaned {staging_cleaned}。")
    return {"recovered": recovered, "suspect": suspect,
            "staging_cleaned": staging_cleaned}


def _dir_to_type(dir_name):
    """复数目录名 → 单数 type（_TYPE_TO_DIR 逆映射）。无匹配 → ""。"""
    for type_name, dn in _INDEX_TYPE_ORDER:
        if dn == dir_name:
            return type_name
    return ""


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
    """CLI 路由：--plan / --commit <sid> / --sync（+ 可选 [vault_path]）。
    调 5b/5d 已测函数；输出走 stdout；退出码见模块 docstring 退出码总表。

    argv = list[str]（不含脚本名，sys.argv[1:]）。
    vault_root 推断：最后一个非 flag 位置参数；缺省 = cwd（假定在 vault 内执行）。"""
    _ensure_utf8_stdio()
    flags, positionals, commit_sid, rename_old, rename_new, restore_slug, ja_args, ar_args, opt_vals = _parse_argv(list(argv))
    vault_root = positionals[-1] if positionals else str(Path.cwd())

    if "--bootstrap" in flags:
        if not positionals:
            print("--bootstrap 需要一个 <new-vault-path> 参数。")
            print(_USAGE)
            return 1
        result = bootstrap_vault(positionals[-1])
        return 0 if result["bootstrapped"] else 1

    if "--migrate-protocol-version" in flags:
        result = migrate_protocol_version(vault_root, force="--force" in flags)
        return 0

    if "--rename-raw-titled" in flags:
        rename_raw_titled(vault_root, dry_run="--dry-run" in flags)
        return 0

    if "--rederive-raw-hashes" in flags:
        rederive_raw_hashes(vault_root)
        return 0

    if "--archive" in flags:
        archive_cards(vault_root, apply=("--apply" in flags))
        return 0

    if "--restore" in flags:
        if restore_slug is None:
            print("--restore 需要一个 <slug> 参数。")
            print(_USAGE)
            return 1
        restore_card(vault_root, restore_slug)
        return 0

    if "--recover" in flags:
        recover(vault_root)
        return 0

    if "--sync-raw-tags" in flags:
        result = stamp_raw_tags(vault_root)
        print(f"sync-raw-tags: 盖章 {result['stamped']} 篇 / manifest hash 刷新 "
              f"{result['hash_refreshed']} 条")
        return 0

    if "--rename" in flags:
        if not rename_old or not rename_new:
            print("--rename 需要 <old> <new> 两个参数。")
            print(_USAGE)
            return 1
        result = rename_card(vault_root, rename_old, rename_new)
        return 0 if result["renamed"] else 1

    if "--plan" in flags:
        # AGENTS §1①：--plan 顺手 sync 新出现的 wiki 卡进 manifest（每次编译前收纳手写/漏登卡）。
        # sync_manifest 幂等（仅注册未登记卡），无新卡时不写盘；plan_compile 随后读到最新 manifest。
        synced = sync_manifest(vault_root)
        if synced:
            _print_sync(synced)
        result = plan_compile(vault_root)
        _print_plan(result)
        if result["batch_limit_exceeded"]:
            print(f"\n待编译 {len(result['to_compile'])} 条超上限，请分批提交（C7）。")
            return 2
        if result["journal_residue"]:
            print("\n检测到非空 session journal 残留；请用 --recover 清理（配套延期）。")
            return 3
        return 0

    if "--journal-append" in flags:
        if len(ja_args) != 3 or not positionals:
            print("--journal-append 需要 <sid> <card> <action> [vault]。")
            print(_USAGE)
            return 1
        sid, card, action = ja_args
        try:
            tokens = int(opt_vals.get("tokens", "0"))
        except ValueError:
            print("--tokens 须为整数。"); return 1
        try:
            entry = journal_append(vault_root, sid, card, action,
                                   raw=opt_vals.get("raw", ""),
                                   tokens=tokens, model=opt_vals.get("model", ""))
        except FileNotFoundError as e:
            print(str(e)); return 1
        print(f"journal append: {card} ({action})")
        return 0

    if "--append-related" in flags:
        if len(ar_args) < 4:      # sid + link + ≥1 to + vault（vault 必须显式）
            print("--append-related 需要 <sid> <link-slug> <to-slug>... <vault>。")
            print(_USAGE)
            return 1
        sid, link_slug = ar_args[0], ar_args[1]
        to_slugs, ar_vault = ar_args[2:-1], ar_args[-1]
        res = append_related(ar_vault, sid, link_slug, to_slugs)
        print(f"append-related [[{link_slug}]]: 追加 {len(res['appended'])} / "
              f"幂等跳过 {len(res['skipped_idempotent'])} / 冲突 {len(res['skipped_conflict'])} / "
              f"staging 并入 {len(res['merged_staging'])} / 缺卡 {len(res['missing'])}")
        return 0

    if "--find-related" in flags:
        if not positionals:
            print("--find-related 需要 <slug> [vault]。")
            print(_USAGE)
            return 1
        slug = positionals[0]
        vr = positionals[-1] if len(positionals) > 1 else "."   # 单参：vault 缺省 cwd（spec A1 尾置缺省）
        results = find_related(vr, slug)
        print(f"find-related [{slug}]（{len(results)} 候选，命中信号数降序）:")
        for r in results:
            print(f"  - {r['slug']}: {'+'.join(r['signals'])}")
        return 0

    if "--commit" in flags:
        if commit_sid is None:
            print("--commit 需要一个 <sid> 参数。")
            print(_USAGE)
            return 1
        result = commit_session(commit_sid, vault_root)
        _print_commit(result, commit_sid)
        return 0

    if "--sync" in flags:
        new_slugs = sync_manifest(vault_root)
        _print_sync(new_slugs)
        return 0

    # 无 flag / 未知 flag → 用法
    print(_USAGE)
    return 1


_USAGE = """\
用法: compile.py [--plan | --commit <sid> | --sync | --archive [--apply] | --restore <slug>] [vault_path]
  --plan [vault]            顺手 sync 新 wiki 卡 + 算 raw sha256+adapter_version 与 manifest 双比对，输出待编译清单
  --commit <sid> [vault]    读 session journal 作变更集，原子提交
  --sync [vault]            新出现的 wiki 卡注册进 manifest（origin=manual）
  --archive [--apply] [vault]  归档 raw 失联的单源卡到 archive/（dry-run / --apply 执行）
  --restore <slug> [vault]  恢复归档卡到 wiki/
  --recover [vault]         崩溃恢复：收敛 manifest 到与磁盘一致态 + 清 staging/journal
  --rename <old> <new> [vault]  slug 改名：迁移 manifest + 全库替换双链 + 旧 slug 入 aliases
  --bootstrap <new-vault-path>  新建空 vault（目录骨架 + 空 INDEX/log/manifest + config + .gitignore + git init）
  --migrate-protocol-version [vault] [--force]  补/刷新 manifest 条目 protocol_version（--force 刷新落后到当前）
  --rename-raw-titled [vault] [--dry-run]  存量迁移：目录式 index.md → <标题>.md + manifest 路径同步（dry-run 只报告）
  --rederive-raw-hashes [vault]   按 wiki 卡 sources 重算 manifest raw_hashes/origin/adapter_version（修复历史漏记；不动 content_hash/pv）
  --sync-raw-tags [vault]    全 raw 统一盖章（路径轴+语义轴）+ manifest hash 刷新（幂等；存量回填/词表治理 resync/恢复三用）
  --journal-append <sid> <card> <action> <vault> [--raw <p>] [--tokens <n>] [--model <m>]  agent 声明语义字段，hash 由 engine 算并 append journal 行（vault 必须显式给，防 .session 落产品 repo）
  --append-related <sid> <link-slug> <to-slug>... <vault>  把 [[link-slug]] 追加到 N 张既有卡 ## 相关（乐观锁+journal 一条龙；vault 必须显式尾置）
  --find-related <slug> [vault]   按四启发式（tag 精确/前缀、alias 大小写不敏感、反链互指、标题 token）输出既有卡候选清单
vault_path 缺省 = 当前目录（假定在 vault 内执行）。
退出码：0=成功/无事；1=用法错误/未知/未实现；2=batch 超限；3=journal 残留。"""


def _parse_argv(args):
    """拆 argv 为 (flags, positionals, commit_sid, rename_old, rename_new, restore_slug,
    ja_args, ar_args, opt_vals)。
    --commit 吞下一个非 flag 参数作 sid；--rename 吞两个（old/new）；
    --restore 吞一个（slug）；--journal-append 吞三个（sid/card/action）；
    --append-related 吞到下一个 flag（sid/link-slug/to-slug...）；--raw/--tokens/--model
    各吞一个值进 opt_vals；其余 --xxx 入 flags；非 flag 入 positionals。"""
    flags, positionals, commit_sid = [], [], None
    rename_old = rename_new = None
    restore_slug = None
    ja_args, ar_args = [], []
    opt_vals = {}
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--commit":
            flags.append("--commit")
            if i + 1 < len(args) and not args[i + 1].startswith("--"):
                commit_sid = args[i + 1]
                i += 1
        elif a == "--rename":
            flags.append("--rename")
            if i + 1 < len(args) and not args[i + 1].startswith("--"):
                rename_old = args[i + 1]
                i += 1
            if i + 1 < len(args) and not args[i + 1].startswith("--"):
                rename_new = args[i + 1]
                i += 1
        elif a == "--restore":
            flags.append("--restore")
            if i + 1 < len(args) and not args[i + 1].startswith("--"):
                restore_slug = args[i + 1]
                i += 1
        elif a == "--journal-append":
            flags.append("--journal-append")
            for _ in range(3):          # 吞 sid / card / action
                if i + 1 < len(args) and not args[i + 1].startswith("--"):
                    ja_args.append(args[i + 1]); i += 1
        elif a == "--append-related":
            flags.append("--append-related")
            while i + 1 < len(args) and not args[i + 1].startswith("--"):
                ar_args.append(args[i + 1]); i += 1   # 吞 sid / link-slug / to-slug...
        elif a in ("--raw", "--tokens", "--model"):
            if i + 1 < len(args) and not args[i + 1].startswith("--"):
                opt_vals[a[2:]] = args[i + 1]; i += 1
        elif a.startswith("--"):
            flags.append(a)
        else:
            positionals.append(a)
        i += 1
    return flags, positionals, commit_sid, rename_old, rename_new, restore_slug, ja_args, ar_args, opt_vals


def _print_list(title, items):
    print(f"{title} ({len(items)}):")
    for it in items:
        if isinstance(it, tuple):       # alias_conflicts 元组对
            print(f"  - {it[0]} <-> {it[1]}")
        else:
            print(f"  - {it}")


def _print_plan(result):
    print("== plan 结果 ==")
    _print_list("to_compile", result["to_compile"])
    _print_list("skipped", result["skipped"])
    _print_list("alias_conflicts", result["alias_conflicts"])
    print(f"batch_limit_exceeded: {result['batch_limit_exceeded']}")
    print(f"batch_limit: {result['batch_limit']}")
    print(f"journal_residue: {result['journal_residue']}")
    print(f"staging_residue: {result['staging_residue']}")


def _print_commit(result, sid):
    print(f"== commit {sid} 结果 ==")
    _print_list("committed", result["committed"])
    _print_list("skipped", result["skipped"])
    _print_list("suspect", result["suspect"])


def _print_sync(new_slugs):
    print("== sync 结果 ==")
    _print_list("新登记", new_slugs)


if __name__ == "__main__":
    import sys
    sys.exit(main(sys.argv[1:]))
