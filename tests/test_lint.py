"""test_lint.py — lint.py 结构层单元测试（T5e，brief §7）。

测试经 tests/conftest.py 把 engine 目录入 sys.path，故 `from lint import run_lint` 直 import。
5 测试（brief §7 verbatim 断言意图）+ 本地 helper（tmp_path 构造缺陷样本 vault）。
helper 约定同 test_compile.py（本地、非被测接口）。
"""

import json
from pathlib import Path

import lint
from lint import run_lint
from compile import compute_file_hash


# ============================================================================
# helper（本地，非被测接口）
# ============================================================================

_TYPE_DIRS = ("concepts", "entities", "sources", "topics", "comparisons",
              "howtos", "decisions", "queries")


def _setup_lint_vault(root):
    """建 vault 骨架：wiki/<8 目录>/ + wiki/INDEX.md（空小文件）。返回 root（Path）。"""
    root = Path(root)
    for t in _TYPE_DIRS:
        (root / "wiki" / t).mkdir(parents=True, exist_ok=True)
    (root / "wiki" / "INDEX.md").write_text("# INDEX\n", encoding="utf-8")
    return root


def _write_card(root, type_dir, slug, frontmatter_text, body="# t\n"):
    """写一张卡到 wiki/<type_dir>/<slug>.md。frontmatter_text 是 --- 之间的 YAML 字符串；
    None → 无 frontmatter（纯 body，用于 missing_frontmatter 测试）。"""
    p = root / "wiki" / type_dir / f"{slug}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    if frontmatter_text is None:
        p.write_text(body, encoding="utf-8")
    else:
        p.write_text(f"---\n{frontmatter_text}\n---\n{body}", encoding="utf-8")
    return p


def _write_manifest(root, manifest_dict):
    """写 .compile-manifest.json。"""
    p = root / ".compile-manifest.json"
    p.write_text(json.dumps(manifest_dict, ensure_ascii=False, indent=2),
                 encoding="utf-8")
    return p


# 通用完整 frontmatter 模板（避免每卡重复写 10 字段，lint 不关心具体值）。
_FM_TEMPLATE = (
    "id: {slug}\n"
    "type: {type}\n"
    "title: {title}\n"
    "summary: {summary}\n"
    "aliases: []\n"
    "tags: [{tags}]\n"
    "status: {status}\n"
    "confidence: {confidence}\n"
    "created: 2026-07-13\n"
    "updated: {updated}\n"
    'hash: ""'
)


def _fm(slug, type="concept", tags="wiki/x", status="stable",
        confidence="high", updated="2026-07-13", title=None, summary="测试摘要"):
    """生成完整通用 frontmatter 文本（含 summary 共 10 必填字段齐）。"""
    return _FM_TEMPLATE.format(
        slug=slug, type=type, title=title or slug, tags=tags,
        status=status, confidence=confidence, updated=updated,
        summary=summary,
    )


# ============================================================================
# 测试（brief §7 verbatim 断言）
# ============================================================================

def test_lint_orphan_brokenlink_missingmeta_tagdup(tmp_path):
    # 建卡：1 张 concept 孤儿卡（0 入链，非 topic/source）+ 1 张含 [[nonexistent]] 断链 +
    #       1 张无 frontmatter + 1 张 tags 含 wiki/AI 与另一张 wiki/ai 近重复
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "orphan1", _fm("orphan1"), "# orphan1\n正文无出链\n")
    _write_card(v, "concepts", "withbroken", _fm("withbroken"),
                "# wb\n链到 [[nonexistent]]\n")
    _write_card(v, "concepts", "nofm", None, "# 无 frontmatter\n正文\n")  # None → 无 ---
    # 注意：Windows FS 大小写不敏感，两张 tag-dup 卡须用不同 slug（否则文件名碰撞）。
    _write_card(v, "concepts", "tagalpha", _fm("tagalpha", tags="wiki/AI"), "# a\n")
    _write_card(v, "concepts", "tagbeta", _fm("tagbeta", tags="wiki/ai"), "# b\n")
    rules = {f["rule"] for f in run_lint(str(tmp_path / "vault"))}
    assert {"orphan", "broken_link", "missing_frontmatter", "tag_near_dup"} <= rules


def test_lint_manifest_bidirectional(tmp_path):
    # 建卡 + manifest：1 张卡 manifest 无条目（missing_entry）+ manifest 1 条目卡文件不存在（dangling）
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "present1", _fm("present1"), "# present1\n")
    _write_manifest(v, {
        "ghost": {"type": "concept", "origin": "manual", "raw_hashes": {},
                  "content_hash": "x", "adapter_version": {},
                  "last_session": "", "updated": "2026-07-13"},
    })
    rules = {f["rule"] for f in run_lint(str(tmp_path / "vault"))}
    assert "manifest_missing_entry" in rules and "manifest_dangling_entry" in rules


def test_lint_conflicts_stale_collapse(tmp_path):
    # 建卡：1 张 conflicts 引用已删卡（dead_link）+ 1 张有 conflicts（unresolved）+
    #       1 张 updated 很久以前（stale）+ 多张 stable/high 触发 collapse
    v = _setup_lint_vault(tmp_path / "vault")
    # conflicts 卡（draft，不进 collapse 分母）：conflicts 引用已删 slug "deleted-card"
    conflicts_fm = (_fm("cflit", status="draft") +
                    "\nconflicts:\n  - card: deleted-card\n    claim: \"对立\"")
    _write_card(v, "concepts", "cflit", conflicts_fm, "# c\n")
    # stale 卡（draft，updated=2020-01-01 远超 90 天）
    _write_card(v, "concepts", "stale1",
                _fm("stale1", status="draft", updated="2020-01-01"), "# stale\n")
    # 5 张 stable+high 触发 collapse（5/5=100% > 80%）
    for i in range(5):
        _write_card(v, "concepts", f"hi{i}",
                    _fm(f"hi{i}", status="stable", confidence="high"), "# h\n")
    rules = {f["rule"] for f in run_lint(str(tmp_path / "vault"))}
    assert {"conflicts_dead_link", "unresolved_conflicts", "stale", "confidence_collapse"} <= rules


def test_lint_topic_source_exempt_from_orphan(tmp_path):
    # 建 topic 卡 + source 卡（均 0 入链）→ 不报 orphan
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "topics", "topic1",
                _fm("topic1", type="topic", tags="wiki/x"), "# topic1\n无出链\n")
    _write_card(v, "sources", "source1",
                _fm("source1", type="source", tags="wiki/x"), "# source1\n无出链\n")
    findings = run_lint(str(tmp_path / "vault"))
    assert all(f["rule"] != "orphan" for f in findings)


def test_lint_tier1_warn_index_size(tmp_path):
    # 建 INDEX.md >300 行 → tier1_eval_suggested
    v = _setup_lint_vault(tmp_path / "vault")
    idx = v / "wiki" / "INDEX.md"
    idx.write_text("# INDEX\n" + "\n".join(f"- line {i}" for i in range(305)),
                   encoding="utf-8")
    rules = {f["rule"] for f in run_lint(str(tmp_path / "vault"))}
    assert "tier1_eval_suggested" in rules


def test_lint_dataview_block_not_counted_as_inbound(tmp_path):
    # 卡 C 的 body 含 ```dataview 围栏块，块内有 [[A]]；卡 A 存在，A 无其他入链。
    # SCHEMA §10.2：Dataview 块不计为静态入链 → A 的入链仍为 0 → 应报 orphan。
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "A", _fm("A"), "# A\n无入链\n")
    _write_card(v, "concepts", "C", _fm("C"),
                "# C\n```dataview\nlist from #wiki/x\n[[A]]\n```\n正文不含双链\n")
    findings = run_lint(str(tmp_path / "vault"))
    # A 唯一"入链"来自 C 的 dataview 块，不计 → A 仍孤儿
    assert any(f["rule"] == "orphan" and f["slug"] == "A" for f in findings)


def test_lint_broken_link_dataview_block_exempt(tmp_path):
    # 卡 body 含 ```dataview 围栏块内 [[nonexistent]]（不存在的卡）。
    # SCHEMA §10.2：Dataview 块排除在静态链接语义外，出/入链对称 → 不报 broken_link。
    # （与 test_lint_dataview_block_not_counted_as_inbound 的入链豁免对称。）
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "withdv", _fm("withdv"),
                "# wb\n```dataview\nlist from #wiki/x\n[[nonexistent]]\n```\n正文无双链\n")
    findings = run_lint(str(tmp_path / "vault"))
    assert all(not (f["rule"] == "broken_link" and f["slug"] == "withdv")
               for f in findings)


# ============================================================================
# T5f — CLI main() 路由（brief §6）
# ----------------------------------------------------------------------------
# 2 测试：默认 run_lint 报告（rc=0，有 finding 也不阻断）/ --fix 配套延期仅报告（rc=0）。
# lint 以报告为主，不阻断编译（SCHEMA §7 / AGENTS §6 / I1）。
# ============================================================================

def test_cli_lint_default_reports(tmp_path, monkeypatch):
    v = tmp_path / "vault"; _setup_lint_vault(v)
    rc = lint.main([str(v)])                  # 显式 vault_path（lint main([]) 会用 cwd，BL-18）
    assert rc == 0                            # 报告为主，不阻断（即使有 finding）


def test_cli_lint_fix_deferred(tmp_path, monkeypatch):
    v = tmp_path / "vault"; _setup_lint_vault(v)
    rc = lint.main(["--fix", str(v)])
    assert rc == 0                            # --fix 配套延期，仅报告


# ============================================================================
# Minor 清理 B5 — 缺 frontmatter 卡跳过 orphan（missing_frontmatter 已报，不重复）
# ============================================================================

def test_lint_no_frontmatter_skips_orphan(tmp_path):
    """B5：缺 frontmatter 的卡只报 missing_frontmatter，不重复报 orphan。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "nofm", None, "# 无 frontmatter\n正文\n")
    findings = run_lint(str(tmp_path / "vault"))
    nofm_rules = {f["rule"] for f in findings if f["slug"] == "nofm"}
    assert "missing_frontmatter" in nofm_rules
    assert "orphan" not in nofm_rules  # B5：fm={} 跳过 orphan


# ============================================================================
# Phase III · M1 · F2 — summary 规则（has_wikilink 检测）
# ============================================================================

def test_lint_summary_wikilink_reported(tmp_path):
    """summary 含 [[ ]] → 报 summary（warning）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    fm = _fm("sumbad") + '\nsummary: "见 [[retrieval-augmented-generation]]"'
    _write_card(v, "concepts", "sumbad", fm, "# s\n")
    findings = run_lint(str(tmp_path / "vault"))
    assert any(f["rule"] == "summary" and f["slug"] == "sumbad" for f in findings)


def test_lint_summary_clean_not_reported(tmp_path):
    """summary 纯文本不含双链 → 不报 summary。"""
    v = _setup_lint_vault(tmp_path / "vault")
    fm = _fm("sumgood") + '\nsummary: 把检索与生成耦合的范式'
    _write_card(v, "concepts", "sumgood", fm, "# s\n")
    findings = run_lint(str(tmp_path / "vault"))
    assert all(f["rule"] != "summary" for f in findings)


def test_lint_summary_non_string_no_crash(tmp_path):
    """#2：summary 非 str（list 异常 frontmatter）→ _check_summary isinstance 守卫跳过，
    不报 summary、不抛 TypeError（None 缺字段分支由 missing_frontmatter 同路径覆盖）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    fm = _fm("sumlist") + "\nsummary: [a, b]"   # list 覆盖模板里的 str summary
    _write_card(v, "concepts", "sumlist", fm, "# s\n")
    findings = run_lint(str(tmp_path / "vault"))   # 不抛异常即守卫生效
    assert all(f["rule"] != "summary" for f in findings)


# ============================================================================
# Phase III · M1 · F1 — topic_structure 规则（type=topic 三区完整性）
# ============================================================================

def _topic_fm(slug="t1", title="T"):
    """topic 卡完整 frontmatter（含 summary）。"""
    return (f"id: {slug}\ntype: topic\ntitle: {title}\nsummary: 主题枢纽\n"
            f"aliases: []\ntags: [wiki/ai/rag]\ntag-of: wiki/ai/rag\n"
            f"status: stable\nconfidence: high\ncreated: 2026-07-13\n"
            f'updated: 2026-07-13\nhash: ""')


def _setup_topic_vault(tmp_path):
    """建 lint vault + 一张 concept 卡 a（供 topic 测试的 [[a]] / ![[a]] 命中，免 broken_link 噪音）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "a", _fm("a"), "# a\n")
    return v


def test_topic_structure_missing_dataview(tmp_path):
    """缺 Dataview 围栏块 → 报 topic_structure。"""
    v = _setup_topic_vault(tmp_path)
    body = "# T\n## 静态\n- [[a]]\n## 导读\n![[a]]\n"   # 有静态 [[]] + 嵌入，缺 ```dataview
    _write_card(v, "topics", "t1", _topic_fm(), body)
    findings = run_lint(str(tmp_path / "vault"))
    assert any(f["rule"] == "topic_structure" and f["slug"] == "t1" for f in findings)


def test_topic_structure_missing_embed(tmp_path):
    """缺 ![[ ]] 嵌入 → 报 topic_structure。"""
    v = _setup_topic_vault(tmp_path)
    body = "# T\n## 静态\n- [[a]]\n```dataview\nTABLE title FROM #wiki/ai/rag\n```\n"  # 缺嵌入
    _write_card(v, "topics", "t2", _topic_fm("t2"), body)
    findings = run_lint(str(tmp_path / "vault"))
    assert any(f["rule"] == "topic_structure" and f["slug"] == "t2" for f in findings)


def test_topic_structure_missing_static_link(tmp_path):
    """缺非围栏区静态 [[ ]] → 报 topic_structure（![[ 不算静态列表链接）。"""
    v = _setup_topic_vault(tmp_path)
    body = "# T\n```dataview\nTABLE title FROM #wiki/ai/rag\n```\n## 导读\n![[a]]\n"  # 缺静态 [[]]
    _write_card(v, "topics", "t3", _topic_fm("t3"), body)
    findings = run_lint(str(tmp_path / "vault"))
    assert any(f["rule"] == "topic_structure" and f["slug"] == "t3" for f in findings)


def test_topic_structure_compliant_not_reported(tmp_path):
    """三区齐全 → 不报 topic_structure。"""
    v = _setup_topic_vault(tmp_path)
    body = ("# T\n## 静态\n- [[a]]\n"
            "```dataview\nTABLE title FROM #wiki/ai/rag\n```\n"
            "## 导读\n![[a]]\n")
    _write_card(v, "topics", "t4", _topic_fm("t4"), body)
    findings = run_lint(str(tmp_path / "vault"))
    assert all(not (f["rule"] == "topic_structure" and f["slug"] == "t4") for f in findings)


# ============================================================================
# Phase III · M2 · F4 — lint --refresh-topics 手动入口（调 compile 共享函数）
# ============================================================================


def _topic_card_fm(slug="t1", tag_of="wiki/x"):
    """topic 卡完整 frontmatter（含 summary / tag-of）。"""
    return (f"id: {slug}\ntype: topic\ntitle: {slug.upper()}\nsummary: hub\n"
            f"aliases: []\ntags: [{tag_of}]\ntag-of: {tag_of}\nstatus: stable\n"
            f"confidence: high\ncreated: 2026-07-13\nupdated: 2026-07-13\nhash: \"\"")


def test_refresh_topics_regens_zone1(tmp_path, monkeypatch):
    """F4：--refresh-topics 重生 topic 卡 zone①（成员派生 summary）；rc=0。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "mem1",
                _fm("mem1", tags="wiki/x", summary="M1 摘要"), "# m1\n")
    topic_body = ('# T1\n\nintro.\n\n## 静态\n- [[stale]] — old\n\n'
                  '```dataview\nTABLE title FROM #wiki/x\nWHERE file.name != "t1"\n```\n\n'
                  '## 核心导读\n![[mem1]]\n')
    _write_card(v, "topics", "t1", _topic_card_fm(), topic_body)
    rc = lint.main(["--refresh-topics", str(v)])
    assert rc == 0
    after = (v / "wiki" / "topics" / "t1.md").read_text(encoding="utf-8")
    assert "- [[mem1]] — M1 摘要" in after
    assert "[[stale]]" not in after
    assert "![[mem1]]" in after          # zone③ 保留


def test_refresh_topics_syncs_manifest(tmp_path, monkeypatch):
    """F4：--refresh-topics 改动 topic 卡 → manifest content_hash 同步到新磁盘字节。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "mem1", _fm("mem1", tags="wiki/x", summary="M1"), "# m\n")
    topic_body = ('# T1\n\n## 静态\n- [[stale]] — old\n\n'
                  '```dataview\nTABLE title FROM #wiki/x\nWHERE file.name != "t1"\n```\n\n'
                  '## 核心导读\n![[mem1]]\n')
    _write_card(v, "topics", "t1", _topic_card_fm(), topic_body)
    _write_manifest(v, {
        "t1": {"type": "topic", "origin": "manual", "raw_hashes": {},
               "content_hash": "oldhash", "adapter_version": {},
               "last_session": "", "updated": "2026-07-13"},
    })
    lint.main(["--refresh-topics", str(v)])
    import json as _json
    m = _json.loads((v / ".compile-manifest.json").read_text(encoding="utf-8"))
    new_disk_hash = compute_file_hash(v/"wiki"/"topics"/"t1.md")
    assert m["t1"]["content_hash"] == new_disk_hash
    assert m["t1"]["content_hash"] != "oldhash"


def test_refresh_topics_no_topics_rc0(tmp_path, monkeypatch):
    """F4：无 topic 卡 → rc=0，不崩。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "c1", _fm("c1"), "# c\n")
    assert lint.main(["--refresh-topics", str(v)]) == 0


def test_refresh_topics_idempotent_manifest_unchanged(tmp_path, monkeypatch):
    """F4：二次 --refresh-topics（已 canonical）→ manifest 内容不变。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "mem1", _fm("mem1", tags="wiki/x", summary="M1"), "# m\n")
    topic_body = ('# T1\n\n## 静态\n- [[mem1]] — M1\n\n'
                  '```dataview\nTABLE title FROM #wiki/x\nWHERE file.name != "t1"\n```\n\n'
                  '## 核心导读\n![[mem1]]\n')
    _write_card(v, "topics", "t1", _topic_card_fm(), topic_body)
    lint.main(["--refresh-topics", str(v)])
    m_after1 = (v / ".compile-manifest.json").read_bytes()
    lint.main(["--refresh-topics", str(v)])
    assert (v / ".compile-manifest.json").read_bytes() == m_after1


# ============================================================================
# Phase III · M4 · F3 — raw_lost / references_archived / broken_link-vs-archived
# ============================================================================

def test_lint_raw_lost_all_sources_lost(tmp_path):
    """F3：单源卡 raw_hashes 所有源失联 → raw_lost（可归档候选）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "ghost1", _fm("ghost1"), "# ghost\n")
    _write_manifest(v, {
        "ghost1": {"type": "concept", "origin": "raw/web/gone.md",
                   "raw_hashes": {"raw/web/gone.md": "abc"}, "content_hash": "x",
                   "adapter_version": {}, "last_session": "", "updated": "2026-07-13"},
    })
    # raw/web/gone.md 不存在 → 全源失联
    findings = run_lint(str(v))
    raw_lost = [f for f in findings if f["rule"] == "raw_lost"]
    assert len(raw_lost) >= 1
    assert raw_lost[0]["slug"] == "ghost1"


def test_lint_raw_lost_partial_sources_warning(tmp_path):
    """F3：多源卡部分源失联 → raw_lost（警告，部分失联）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "multi", _fm("multi"), "# multi\n")
    (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "web" / "exists.md").write_text("raw\n", encoding="utf-8")
    _write_manifest(v, {
        "multi": {"type": "concept", "origin": "raw/web/exists.md",
                  "raw_hashes": {"raw/web/exists.md": "abc", "raw/web/gone.md": "def"},
                  "content_hash": "x", "adapter_version": {},
                  "last_session": "", "updated": "2026-07-13"},
    })
    findings = run_lint(str(v))
    raw_lost = [f for f in findings if f["rule"] == "raw_lost" and f["slug"] == "multi"]
    assert len(raw_lost) >= 1   # 部分失联也报


def test_lint_raw_lost_all_present_no_finding(tmp_path):
    """F3：单源卡 raw_hashes 所有源存在 → 不报 raw_lost。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "ok", _fm("ok"), "# ok\n")
    (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "web" / "ok.md").write_text("raw\n", encoding="utf-8")
    _write_manifest(v, {
        "ok": {"type": "concept", "origin": "raw/web/ok.md",
               "raw_hashes": {"raw/web/ok.md": "abc"}, "content_hash": "x",
               "adapter_version": {}, "last_session": "", "updated": "2026-07-13"},
    })
    findings = run_lint(str(v))
    assert not any(f["rule"] == "raw_lost" and f["slug"] == "ok" for f in findings)


def test_raw_lost_origin_dangling_after_rederive(tmp_path):
    """rederive 后失联源已从 raw_hashes 除名、origin 悬空 → raw_lost 仍报（扩查 origin）。
    旧代码 raw_hashes={} 直接 continue → 静默（RED 判别点）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "c1", _fm("c1"), "# c1\n")
    _write_manifest(v, {
        "c1": {"type": "concept", "origin": "raw/doc/gone.md", "raw_hashes": {},
               "content_hash": "x", "adapter_version": {},
               "last_session": "", "updated": "2026-09-12"},
    })
    findings = [f for f in run_lint(str(v)) if f["rule"] == "raw_lost" and f["slug"] == "c1"]
    assert len(findings) == 1


def test_raw_lost_origin_same_file_no_double(tmp_path):
    """origin == raw_hashes 唯一键（同文件）→ 单条 finding 不双报。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "c1", _fm("c1"), "# c1\n")
    (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "web" / "a.md").write_text("a", encoding="utf-8")
    _write_manifest(v, {
        "c1": {"type": "concept", "origin": "raw/web/a.md",
               "raw_hashes": {"raw/web/a.md": "h"},
               "content_hash": "x", "adapter_version": {},
               "last_session": "", "updated": "2026-09-12"},
    })
    findings = [f for f in run_lint(str(v)) if f["rule"] == "raw_lost"]
    assert findings == []


def test_raw_lost_fallback_branch_card_origin_missing(tmp_path):
    """fallback 分支卡（origin 有值、raw_hashes={}）origin 失联 → 报（旧静默，检测面增强）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "c1", _fm("c1"), "# c1\n")
    _write_manifest(v, {
        "c1": {"type": "concept", "origin": "raw/web/gone.md", "raw_hashes": {},
               "content_hash": "x", "adapter_version": {},
               "last_session": "", "updated": "2026-09-12"},
    })
    findings = [f for f in run_lint(str(v)) if f["rule"] == "raw_lost" and f["slug"] == "c1"]
    assert len(findings) == 1
    assert "全源失联" in findings[0]["msg"]


def test_lint_references_archived(tmp_path):
    """F3：活跃卡 [[archived-slug]] 指向归档卡 → references_archived（非 broken_link）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "active1", _fm("active1"),
                "# active\n引用 [[archived-card]]\n")
    _write_manifest(v, {
        "active1": {"type": "concept", "origin": "manual", "raw_hashes": {},
                    "content_hash": "x", "adapter_version": {},
                    "last_session": "", "updated": "2026-07-13"},
        "archived-card": {"type": "concept", "origin": "raw/web/gone.md",
                          "raw_hashes": {"raw/web/gone.md": "abc"}, "content_hash": "y",
                          "adapter_version": {}, "last_session": "",
                          "updated": "2026-07-13", "archived": True, "archived_at": "2026-07-13"},
    })
    findings = run_lint(str(v))
    rules = {f["rule"] for f in findings if f["slug"] == "active1"}
    assert "references_archived" in rules
    assert "broken_link" not in rules   # 归档卡不报 broken_link
    assert not any(f["rule"] == "raw_lost" and f["slug"] == "archived-card"
                   for f in findings)   # F3：archived 卡即使 raw 全失联也不报 raw_lost


def test_lint_archived_card_not_orphan(tmp_path):
    """F3：归档卡（在 archive/ 不在 wiki/）不被 _iter_wiki_cards 扫到 → 不触发 orphan/missing。"""
    v = _setup_lint_vault(tmp_path / "vault")
    # archive/ 有一张卡（不在 wiki/，故 _iter_wiki_cards 不扫到）
    (v / "archive" / "concepts").mkdir(parents=True, exist_ok=True)
    (v / "archive" / "concepts" / "archived1.md").write_text(
        f"---\n{_fm('archived1')}\n---\n# archived\n", encoding="utf-8")
    _write_manifest(v, {
        "archived1": {"type": "concept", "origin": "manual", "raw_hashes": {},
                      "content_hash": "x", "adapter_version": {},
                      "last_session": "", "updated": "2026-07-13",
                      "archived": True, "archived_at": "2026-07-13"},
    })
    findings = run_lint(str(v))
    # 归档卡不在 wiki/ → 不被扫到 → 不触发 orphan / manifest_missing / manifest_dangling
    assert not any(f["slug"] == "archived1" and f["rule"] == "orphan" for f in findings)
    assert not any(f["slug"] == "archived1" and f["rule"] == "manifest_missing_entry" for f in findings)
    assert not any(f["slug"] == "archived1" and f["rule"] == "manifest_dangling_entry" for f in findings)


def test_lint_broken_link_not_archived(tmp_path):
    """F3：[[nonexistent]] 真·断链（非归档卡）→ 仍报 broken_link（不受 archived 影响）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "card1", _fm("card1"),
                "# c\n链到 [[truly-nonexistent]]\n")
    _write_manifest(v, {
        "card1": {"type": "concept", "origin": "manual", "raw_hashes": {},
                  "content_hash": "x", "adapter_version": {},
                  "last_session": "", "updated": "2026-07-13"},
    })
    findings = run_lint(str(v))
    rules = {f["rule"] for f in findings if f["slug"] == "card1"}
    assert "broken_link" in rules
    assert "references_archived" not in rules


# ============================================================================
# 技术债 BL-1 — manifest_hash_stale（content_hash ≠ 磁盘字节 hash；warning）
# ============================================================================

def test_manifest_hash_stale(tmp_path):
    """BL-1：卡存在 + manifest 有条目但 content_hash ≠ 磁盘字节 → 报 manifest_hash_stale
    （warning）。hash 相等不报；manual 卡（raw_hashes={}）也查。"""
    v = _setup_lint_vault(tmp_path / "vault")
    p_ok = _write_card(v, "concepts", "ok", _fm("ok"), "# ok\n")
    p_drift = _write_card(v, "concepts", "drift", _fm("drift"), "# drift\n")
    _write_manifest(v, {
        "ok": {"type": "concept", "content_hash": compute_file_hash(p_ok), "raw_hashes": {}},
        "drift": {"type": "concept", "content_hash": "0" * 64, "raw_hashes": {}},  # manual 卡，hash 漂移
    })
    findings = run_lint(str(v))
    stale = {f["slug"] for f in findings if f["rule"] == "manifest_hash_stale"}
    assert stale == {"drift"}                       # drift 报、ok 不报
    assert all(f["severity"] == "warning"
               for f in findings if f["rule"] == "manifest_hash_stale")


# ============================================================================
# Skill/vault 解耦 T3 — protocol_stale（manifest 条目 protocol_version ≠ 当前）
# ============================================================================

def test_protocol_stale_flags_outdated(tmp_path, monkeypatch):
    """manifest 条目 protocol_version ≠ 当前 → protocol_stale finding。"""
    import lint, compile
    root = _setup_lint_vault(tmp_path)
    (root / "wiki" / "concepts" / "a.md").write_text(
        "---\nid: a\ntype: concept\ntitle: A\nsummary: s\naliases: []\n"
        "tags: [wiki/x]\nstatus: stable\nconfidence: high\n"
        "created: 2026-07-18\nupdated: 2026-07-18\nhash: h\n---\n# A\nbody [[b]]\n",
        encoding="utf-8")
    (root / "wiki" / "concepts" / "b.md").write_text(
        "---\nid: b\ntype: concept\ntitle: B\nsummary: s\naliases: []\n"
        "tags: [wiki/x]\nstatus: stable\nconfidence: high\n"
        "created: 2026-07-18\nupdated: 2026-07-18\nhash: h\n---\n# B\nbody\n",
        encoding="utf-8")
    current = compile.compute_protocol_version()
    man = {"a": {"type": "concept", "protocol_version": "olddeadbeef"},
           "b": {"type": "concept", "protocol_version": current}}
    compile._write_manifest(root, man)
    findings = lint.run_lint(root)
    stale = [f for f in findings if f["rule"] == "protocol_stale"]
    assert [f["slug"] for f in stale] == ["a"]
    assert all(f["severity"] == "warning" for f in stale)


def test_protocol_stale_clean_when_current(tmp_path):
    """所有条目 protocol_version = 当前 → 0 protocol_stale finding。"""
    import lint, compile
    root = _setup_lint_vault(tmp_path)
    (root / "wiki" / "concepts" / "a.md").write_text(
        "---\nid: a\ntype: concept\ntitle: A\nsummary: s\naliases: []\n"
        "tags: [wiki/x]\nstatus: stable\nconfidence: high\n"
        "created: 2026-07-18\nupdated: 2026-07-18\nhash: h\n---\n# A\nbody\n",
        encoding="utf-8")
    current = compile.compute_protocol_version()
    compile._write_manifest(root, {"a": {"type": "concept", "protocol_version": current}})
    findings = lint.run_lint(root)
    assert not [f for f in findings if f["rule"] == "protocol_stale"]


def test_protocol_stale_flags_missing_version(tmp_path):
    """manifest 条目无 protocol_version 键（老格式历史条目）→ protocol_stale finding，
    msg 指向候选重编（锁「无字段」分支；BL-31：去误导性 --migrate-protocol-version 提示）。"""
    import lint, compile
    root = _setup_lint_vault(tmp_path)
    (root / "wiki" / "concepts" / "a.md").write_text(
        "---\nid: a\ntype: concept\ntitle: A\nsummary: s\naliases: []\n"
        "tags: [wiki/x]\nstatus: stable\nconfidence: high\n"
        "created: 2026-07-18\nupdated: 2026-07-18\nhash: h\n---\n# A\nbody\n",
        encoding="utf-8")
    # 无 protocol_version 键（老格式历史条目）
    compile._write_manifest(root, {"a": {"type": "concept"}})
    findings = lint.run_lint(root)
    stale = [f for f in findings if f["rule"] == "protocol_stale"]
    assert [f["slug"] for f in stale] == ["a"]
    assert "重编" in stale[0]["msg"]


def test_protocol_stale_e2e_protocol_change(tmp_path, monkeypatch):
    """BL-19: 真改协议文件 → pv 变 → lint 全卡 stale → migrate 刷 → 清零（闭环）。"""
    import shutil, lint, compile
    root = _setup_lint_vault(tmp_path)
    # 拷协议到 tmp（避免污染真 protocol/）+ monkeypatch PROTOCOL_DIR
    tmp_proto = tmp_path / "proto"
    shutil.copytree(compile.PROTOCOL_DIR, tmp_proto)
    monkeypatch.setattr(compile, "PROTOCOL_DIR", tmp_proto)
    pv0 = compile.compute_protocol_version()
    # 建两张卡 + manifest pv=pv0（完整 frontmatter 10 字段，复用 test_lint.py:507-516 现有
    # protocol_stale 测模板——缺字段会被 missing_frontmatter 分支跳过，验不到 stale）
    (root / "wiki/concepts/a.md").write_text(
        "---\nid: a\ntype: concept\ntitle: A\nsummary: s\naliases: []\n"
        "tags: [wiki/x]\nstatus: stable\nconfidence: high\n"
        "created: 2026-07-18\nupdated: 2026-07-18\nhash: h\n---\n# A\nbody\n", encoding="utf-8")
    (root / "wiki/concepts/b.md").write_text(
        "---\nid: b\ntype: concept\ntitle: B\nsummary: s\naliases: []\n"
        "tags: [wiki/x]\nstatus: stable\nconfidence: high\n"
        "created: 2026-07-18\nupdated: 2026-07-18\nhash: h\n---\n# B\nbody\n", encoding="utf-8")
    compile._write_manifest(root, {"a": {"type": "concept", "protocol_version": pv0},
                                   "b": {"type": "concept", "protocol_version": pv0}})
    # 改协议文件（追加注释字节）→ pv 变
    (tmp_proto / "AGENTS.md").write_text(
        (tmp_proto / "AGENTS.md").read_text(encoding="utf-8") + "\n<!-- test mutation -->\n",
        encoding="utf-8")
    pv1 = compile.compute_protocol_version()
    assert pv0 != pv1                                # 协议变更 → pv 真变
    # lint → 全卡 stale（manifest pv0 ≠ 当前 pv1）
    stale = [f for f in lint.run_lint(root) if f["rule"] == "protocol_stale"]
    assert {f["slug"] for f in stale} == {"a", "b"}
    # migrate 刷 pv → lint 清零（**必须 force=True**：默认 force=False 只补「缺 protocol_version
    # 键」的条目，而 a/b 已有 pv0 旧值非缺 → 不会被刷 → 清零失败。compile.py:1441 签名）
    compile.migrate_protocol_version(root, force=True)   # force=True 刷所有 ≠ 当前的条目
    assert not [f for f in lint.run_lint(root) if f["rule"] == "protocol_stale"]


def test_raw_type_single_source_mirror():
    """SCHEMA §2.5 raw type 集 == compile bootstrap == lint 白名单（防 BL-17 式漂移）。"""
    import re
    from pathlib import Path
    import compile as compile_mod
    import lint as lint_mod

    schema = Path(".claude/skills/llm-wiki/protocol/SCHEMA.md").read_text(encoding="utf-8")
    # 抓 §2.5 表格的 raw type 列：| `web` | ... 行
    m = re.search(r"## 2\.5 raw type 标准集.*?(?=\n## )", schema, re.S)
    assert m, "SCHEMA §2.5 raw type 章节缺失"
    table = m.group(0)
    # 锁表格行首列（^| + re.M），防正文 `source`/`concept` 等纯字母反引号词被误抓；
    # 先验正好 6 个，防有人加第 7 类时 [:6] 静默截断、漂移漏抓。
    schema_types = tuple(re.findall(r"^\|\s*`([a-z]+)`\s*\|", table, re.M))
    assert len(schema_types) == 6, f"SCHEMA §2.5 表格 raw type 行数 = {len(schema_types)}（应 6）"
    assert schema_types == compile_mod._BOOTSTRAP_RAW_TYPES == lint_mod._RAW_TYPES


def test_check_raw_type_unknown_warns_on_unknown_type(tmp_path):
    """raw 路径首段 ∉ 6 类 → warning。直调 _check 函数（mutate findings）。"""
    import lint
    v = tmp_path
    (v / "raw" / "report").mkdir(parents=True)
    (v / "raw" / "report" / "x.md").write_text("# x", encoding="utf-8")
    findings = []
    lint._check_raw_type_unknown(v, findings)
    assert len(findings) == 1
    assert findings[0]["severity"] == "warning"
    assert findings[0]["rule"] == "raw_type_unknown"
    assert findings[0]["slug"] == "report"
    assert "report" in findings[0]["msg"]


def test_check_raw_type_unknown_passes_known_types(tmp_path):
    """raw/doc/ 等合法 type 不报；同 rtype 多文件只报一次。"""
    import lint
    v = tmp_path
    (v / "raw" / "doc").mkdir(parents=True)
    (v / "raw" / "doc" / "a.md").write_text("# a", encoding="utf-8")
    (v / "raw" / "web").mkdir(parents=True)
    (v / "raw" / "web" / "b.md").write_text("# b", encoding="utf-8")
    findings = []
    lint._check_raw_type_unknown(v, findings)
    assert findings == []


def test_check_raw_type_unknown_dedup_same_rtype(tmp_path):
    """I2：同一未知 rtype 多文件去重只报一次（钉死 seen set 契约）。
    若有人误删 seen 改成每文件报，此测试转 RED。"""
    import lint
    v = tmp_path
    (v / "raw" / "report").mkdir(parents=True)
    (v / "raw" / "report" / "a.md").write_text("# a", encoding="utf-8")
    (v / "raw" / "report" / "b.md").write_text("# b", encoding="utf-8")
    (v / "raw" / "report" / "c.md").write_text("# c", encoding="utf-8")
    findings = []
    lint._check_raw_type_unknown(v, findings)
    assert len(findings) == 1
    assert findings[0]["slug"] == "report"


def test_run_lint_aggregates_raw_type_unknown(tmp_path):
    """端到端：run_lint 整体扫描时聚合 raw_type_unknown（防漏注册假绿）。"""
    import lint
    v = tmp_path
    (v / "wiki" / "concepts").mkdir(parents=True)  # run_lint 需 wiki 骨架
    (v / "raw" / "report").mkdir(parents=True)
    (v / "raw" / "report" / "x.md").write_text("# x", encoding="utf-8")
    findings = lint.run_lint(v)
    rules = [f["rule"] for f in findings]
    assert "raw_type_unknown" in rules


# ============================================================================
# 技术债 BL-26 — manifest content_hash 归一（CRLF/LF 漂移不误报 stale）
# ============================================================================
# Task 1 已让 compute_file_hash 归一化行尾；此测是 end-state 回归守卫：manifest 记归一
# hash（写入点 = commit/recover/sync/refresh-topics/rename），磁盘 CRLF↔LF 纯漂移不报 stale。
# 注：Task 1 后此测直接 PASS（它测的是 compute_file_hash 归一，而非写入点是否调它）；
# Task 2 真正的 RED 在 test_compile.py 全量（写入点改 compute_file_hash 后 expected hash 失配）。
# ============================================================================

def test_stale_not_triggered_by_pure_crlf_lf_drift(tmp_path):
    """BL-26：manifest 记归一 hash，磁盘 CRLF↔LF 漂移不报 manifest_hash_stale。"""
    root = tmp_path
    (root / "wiki").mkdir()
    card = root / "wiki" / "c.md"
    card.write_bytes(b"# c\nbody\n")  # LF
    man = {"c": {"type": "source", "content_hash": compute_file_hash(card),
                 "adapter_version": {}, "raw_hashes": {}, "confidence": "medium",
                 "tags": [], "origin": "manual", "last_session": "", "updated": ""}}
    (root / ".compile-manifest.json").write_text(json.dumps(man), encoding="utf-8")
    # 磁盘 LF → CRLF（纯行尾漂移，内容不变）
    card.write_bytes(card.read_bytes().replace(b"\n", b"\r\n"))
    findings = run_lint(root)
    assert not any(f["rule"] == "manifest_hash_stale" for f in findings)


# ============================================================================
# BL-35 — raw_hashes_stale（raw 文件存在但 sha256 ≠ manifest 记录；warning）
# ============================================================================

def test_lint_raw_hashes_stale_detected(tmp_path):
    """BL-35：raw 文件存在但 sha256 ≠ manifest 记录（用户改了 raw）→ 报 raw_hashes_stale。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "src1", _fm("src1"), "# src1\n")
    (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
    raw_p = v / "raw" / "web" / "src1.md"
    raw_p.write_text("原始内容\n", encoding="utf-8")
    _write_manifest(v, {
        "src1": {"type": "concept", "origin": "raw/web/src1.md",
                 # 故意记一个错的 hash（≠ 磁盘真实 hash）→ 模拟「raw 已改 / 记录漂移」
                 "raw_hashes": {"raw/web/src1.md": "0" * 64},
                 "content_hash": "x", "adapter_version": {},
                 "last_session": "", "updated": "2026-07-13"},
    })
    findings = run_lint(str(v))
    stale = [f for f in findings if f["rule"] == "raw_hashes_stale" and f["slug"] == "src1"]
    assert len(stale) == 1
    assert stale[0]["severity"] == "warning"
    assert "raw/web/src1.md" in stale[0]["msg"]


def test_lint_raw_hashes_stale_not_triggered_when_match(tmp_path):
    """BL-35：raw 文件存在且 sha256 == manifest 记录（raw 未改）→ 不报 raw_hashes_stale。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "ok", _fm("ok"), "# ok\n")
    (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
    raw_p = v / "raw" / "web" / "ok.md"
    raw_p.write_text("稳定内容\n", encoding="utf-8")
    _write_manifest(v, {
        "ok": {"type": "concept", "origin": "raw/web/ok.md",
               "raw_hashes": {"raw/web/ok.md": compute_file_hash(raw_p)},  # 记录 = 真实
               "content_hash": "x", "adapter_version": {},
               "last_session": "", "updated": "2026-07-13"},
    })
    findings = run_lint(str(v))
    assert not any(f["rule"] == "raw_hashes_stale" for f in findings)


def test_lint_raw_hashes_stale_not_duplicated_when_raw_lost(tmp_path):
    """BL-35 边界：raw 失联（文件不存在）→ raw_lost 报，raw_hashes_stale **不重复**报。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "ghost1", _fm("ghost1"), "# ghost\n")
    _write_manifest(v, {
        "ghost1": {"type": "concept", "origin": "raw/web/gone.md",
                   # raw 文件不存在 + hash 也「对不上」（但失联优先走 raw_lost）
                   "raw_hashes": {"raw/web/gone.md": "0" * 64},
                   "content_hash": "x", "adapter_version": {},
                   "last_session": "", "updated": "2026-07-13"},
    })
    # raw/web/gone.md 不存在
    findings = run_lint(str(v))
    assert any(f["rule"] == "raw_lost" and f["slug"] == "ghost1" for f in findings)
    assert not any(f["rule"] == "raw_hashes_stale" and f["slug"] == "ghost1"
                   for f in findings)  # 失联不重复报 raw_hashes_stale


# ============================================================================
# BL-50 — adapter_stale（manifest adapter_version ≠ 当前 adapters/<type>.md 指纹；warning）
# ============================================================================

def _write_av_card(v, slug, av, raw_rel="raw/web/src.md", raw_type="web"):
    """造一张 origin=raw 的卡 + raw 文件 + 指定 adapter_version 的 manifest 条目。"""
    import compile as C
    _write_card(v, "concepts", slug, _fm(slug), f"# {slug}\n")
    (v / "raw" / raw_type).mkdir(parents=True, exist_ok=True)
    (v / "raw" / raw_type / "src.md").write_text("# raw\n", encoding="utf-8")
    _write_manifest(v, {
        slug: {"type": "concept", "origin": raw_rel,
               "raw_hashes": {raw_rel: C.compute_file_hash(v / raw_rel)},
               "content_hash": "x", "adapter_version": av,
               "last_session": "", "updated": "2026-08-16"},
    })


def test_adapter_stale_reports_when_adapter_changed(tmp_path):
    """BL-50：av=陈旧值（≠当前 adapters/web.md 指纹）→ 报 warning。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_av_card(v, "src1", {"web": "0" * 64})
    findings = run_lint(str(v))
    stale = [f for f in findings if f["rule"] == "adapter_stale" and f["slug"] == "src1"]
    assert len(stale) == 1
    assert stale[0]["severity"] == "warning"
    assert "web" in stale[0]["msg"]


def test_adapter_stale_clean_when_fresh(tmp_path):
    """BL-50：av=当前指纹 → 不报。"""
    import compile as C
    v = _setup_lint_vault(tmp_path / "vault")
    fresh = C.compute_adapter_version(C.PROTOCOL_DIR / "adapters", "web")
    _write_av_card(v, "src1", {"web": fresh})
    findings = [f for f in run_lint(str(v)) if f["rule"] == "adapter_stale"]
    assert not findings


def test_adapter_stale_manual_card_skipped(tmp_path):
    """BL-50：manual 卡（raw_hashes={} + origin=manual）无 raw 锚定 → 不涉及。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "m1", _fm("m1"), "# m1\n")
    _write_manifest(v, {
        "m1": {"type": "concept", "origin": "manual", "raw_hashes": {},
               "content_hash": "x", "adapter_version": {},
               "last_session": "", "updated": "2026-08-16"},
    })
    findings = [f for f in run_lint(str(v)) if f["rule"] == "adapter_stale"]
    assert not findings


def test_adapter_stale_archived_skipped(tmp_path):
    """BL-50：archived 条目跳过（与 raw_lost / raw_hashes_stale 一致）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_av_card(v, "src1", {"web": "0" * 64})  # av 陈旧 + archived → 豁免
    m = json.loads((v / ".compile-manifest.json").read_text(encoding="utf-8"))
    m["src1"]["archived"] = True
    _write_manifest(v, m)
    findings = [f for f in run_lint(str(v)) if f["rule"] == "adapter_stale"]
    assert not findings


def test_adapter_stale_no_adapter_file_empty_av(tmp_path):
    """BL-50：type 无 adapter 文件（cur=""==recorded ""）→ 相等不报。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_av_card(v, "src1", {"nosuchtype": ""}, raw_rel="raw/nosuchtype/src.md", raw_type="nosuchtype")
    findings = [f for f in run_lint(str(v)) if f["rule"] == "adapter_stale"]
    assert not findings


def test_adapter_stale_e2e_adapter_byte_change(tmp_path, monkeypatch):
    """BL-50 端到端：改 adapters/web.md 字节 → 存量卡报（对齐 plan 双比对检测面）。"""
    import compile as C
    import shutil
    v = _setup_lint_vault(tmp_path / "vault")
    fresh = C.compute_adapter_version(C.PROTOCOL_DIR / "adapters", "web")
    _write_av_card(v, "src1", {"web": fresh})
    # 拷协议到 tmp + 改 web.md 字节（防污染真 protocol/，先例 test_protocol_stale_e2e）
    tmp_proto = tmp_path / "proto"
    shutil.copytree(C.PROTOCOL_DIR, tmp_proto)
    ap = tmp_proto / "adapters" / "web.md"
    ap.write_text(ap.read_text(encoding="utf-8") + "\n<!-- av 变更 -->\n", encoding="utf-8")
    monkeypatch.setattr(lint, "PROTOCOL_DIR", tmp_proto)  # rule 内经 lint 模块绑定取协议目录
    findings = run_lint(str(v))
    stale = [f for f in findings if f["rule"] == "adapter_stale" and f["slug"] == "src1"]
    assert len(stale) == 1


def test_adapter_stale_multi_type_only_failed_type(tmp_path):
    """BL-60 核心：跨 type 多源卡，仅失配 type 被报（web 现值 + doc 陈旧 → 只报 doc）。
    旧代码（单值比对）下必挂——recorded 为 dict 时 str!=dict 恒真，web 也被报。"""
    import compile as C
    v = _setup_lint_vault(tmp_path / "vault")
    av_web = C.compute_adapter_version(C.PROTOCOL_DIR / "adapters", "web")
    # 建卡 + 2 web raw + 1 doc raw
    _write_card(v, "concepts", "c1", _fm("c1"), "# c1\n")
    (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "doc").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "web" / "a.md").write_text("a", encoding="utf-8")
    (v / "raw" / "web" / "b.md").write_text("b", encoding="utf-8")
    (v / "raw" / "doc" / "c.md").write_text("c", encoding="utf-8")
    _write_manifest(v, {
        "c1": {"type": "concept", "origin": "raw/web/a.md",
               "raw_hashes": {"raw/web/a.md": "h1", "raw/web/b.md": "h2", "raw/doc/c.md": "h3"},
               "content_hash": "x", "adapter_version": {"web": av_web, "doc": "0" * 64},
               "last_session": "", "updated": "2026-09-12"},
    })
    findings = [f for f in run_lint(str(v)) if f["rule"] == "adapter_stale" and f["slug"] == "c1"]
    assert len(findings) == 1
    assert "doc" in findings[0]["msg"]
    assert "web" not in findings[0]["msg"]


def test_adapter_stale_missing_primary_raw_exempt(tmp_path):
    """失联豁免：origin 指向不存在 raw（type 缺映射项）→ 不报 adapter_stale。"""
    import compile as C
    v = _setup_lint_vault(tmp_path / "vault")
    av_web = C.compute_adapter_version(C.PROTOCOL_DIR / "adapters", "web")
    _write_card(v, "concepts", "c1", _fm("c1"), "# c1\n")
    (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "web" / "y.md").write_text("y", encoding="utf-8")
    _write_manifest(v, {
        "c1": {"type": "concept", "origin": "raw/doc/gone.md",
               "raw_hashes": {"raw/web/y.md": "h"},
               "content_hash": "x", "adapter_version": {"web": av_web},
               "last_session": "", "updated": "2026-09-12"},
    })
    findings = [f for f in run_lint(str(v)) if f["rule"] == "adapter_stale"]
    assert not findings


def test_adapter_version_legacy_reports_str(tmp_path):
    """旧单值 str → adapter_version_legacy 专项，且不误报 adapter_stale。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_av_card(v, "src1", "0" * 64)
    findings = run_lint(str(v))
    assert any(f["rule"] == "adapter_version_legacy" and f["slug"] == "src1" for f in findings)
    assert not any(f["rule"] == "adapter_stale" and f["slug"] == "src1" for f in findings)


def test_adapter_stale_missing_key_reports(tmp_path):
    """映射缺该 type 键（recorded.get(t)=None）≠ 当前指纹 → 报。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_av_card(v, "src1", {})  # 空 dict：键缺失
    findings = [f for f in run_lint(str(v)) if f["rule"] == "adapter_stale" and f["slug"] == "src1"]
    assert len(findings) == 1


def test_adapter_stale_multi_type_all_fresh_zero(tmp_path):
    """跨 type 多源卡全 type 现值 → 0 finding（本批核心判别的全匹配面）。
    旧代码下 dict != str 恒真 → web/doc 双报 → assert not FAILS（RED 判别点）。"""
    import compile as C
    v = _setup_lint_vault(tmp_path / "vault")
    av_web = C.compute_adapter_version(C.PROTOCOL_DIR / "adapters", "web")
    av_doc = C.compute_adapter_version(C.PROTOCOL_DIR / "adapters", "doc")
    _write_card(v, "concepts", "c1", _fm("c1"), "# c1\n")
    (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "doc").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "web" / "a.md").write_text("a", encoding="utf-8")
    (v / "raw" / "doc" / "c.md").write_text("c", encoding="utf-8")
    _write_manifest(v, {
        "c1": {"type": "concept", "origin": "raw/web/a.md",
               "raw_hashes": {"raw/web/a.md": "h1", "raw/doc/c.md": "h3"},
               "content_hash": "x", "adapter_version": {"web": av_web, "doc": av_doc},
               "last_session": "", "updated": "2026-09-12"},
    })
    findings = [f for f in run_lint(str(v)) if f["rule"] == "adapter_stale"]
    assert not findings


# ============================================================================
# BL-36② — raw_unanchored（raw 视角查孤立 raw：raw 存在但无任何卡锚定）
# ============================================================================

def test_lint_raw_unanchored_warns_when_no_card(tmp_path):
    """BL-36②：raw 存在但无任何卡锚定（raw_hashes/origin 均未引用）→ raw_unanchored warning。"""
    v = _setup_lint_vault(tmp_path / "vault")
    (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "web" / "orphan.md").write_text("raw\n", encoding="utf-8")   # 无卡引用
    (v / "raw" / "web" / "anchored.md").write_text("raw\n", encoding="utf-8")  # 被 origin 锚定
    _write_card(v, "concepts", "c1", _fm("c1"), "# c\n")
    _write_manifest(v, {
        "c1": {"type": "concept", "origin": "raw/web/anchored.md",
               "raw_hashes": {"raw/web/anchored.md": "abc"}, "content_hash": "x",
               "adapter_version": {}, "last_session": "", "updated": "2026-07-13"},
    })
    findings = run_lint(str(v))
    unanchored = [f for f in findings if f["rule"] == "raw_unanchored"]
    assert len(unanchored) == 1
    assert unanchored[0]["slug"] == "raw/web/orphan.md"
    assert unanchored[0]["severity"] == "warning"


def test_lint_raw_unanchored_quiet_when_all_anchored(tmp_path):
    """BL-36②：所有 raw 均被锚定（raw_hashes 或 origin）→ 不报。"""
    v = _setup_lint_vault(tmp_path / "vault")
    (v / "raw" / "web").mkdir(parents=True, exist_ok=True)
    (v / "raw" / "web" / "a.md").write_text("raw\n", encoding="utf-8")   # origin 锚定
    (v / "raw" / "web" / "b.md").write_text("raw\n", encoding="utf-8")   # raw_hashes 锚定
    _write_card(v, "concepts", "c1", _fm("c1"), "# c\n")
    _write_manifest(v, {
        "c1": {"type": "concept", "origin": "raw/web/a.md",
               "raw_hashes": {"raw/web/b.md": "abc"}, "content_hash": "x",
               "adapter_version": {}, "last_session": "", "updated": "2026-07-13"},
    })
    findings = run_lint(str(v))
    assert not any(f["rule"] == "raw_unanchored" for f in findings)


def test_lint_raw_unanchored_skips_images_dir(tmp_path):
    """BL-36②：B2 目录式 raw 的 images/ 下的图不当 raw 扫（rglob *.md 也只扫 md，
    但显式排除 images 段防误判 index.md 同目录图）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    raw_dir = v / "raw" / "doc" / "pkg"
    (raw_dir / "images").mkdir(parents=True, exist_ok=True)
    (raw_dir / "index.md").write_text("# raw\n", encoding="utf-8")
    _write_card(v, "sources", "src1", _fm("src1"), "# s\n")
    _write_manifest(v, {
        "src1": {"type": "source", "origin": "raw/doc/pkg/index.md",
                 "raw_hashes": {"raw/doc/pkg/index.md": "abc"}, "content_hash": "x",
                 "adapter_version": {}, "last_session": "", "updated": "2026-07-13"},
    })
    findings = run_lint(str(v))
    assert not any(f["rule"] == "raw_unanchored" for f in findings)


# ============================================================================
# BL-37 — isolated_source（source 卡无出链无入链 = 孤立；warning）
# ============================================================================
# 与 orphan 互补——orphan（§10.2）豁免 source（靠被反链衡量）；本 rule 专查 source 连接度。
# 复用现有 _setup_lint_vault/_write_card/_fm/_write_manifest helper（test_lint.py 现有风格）。
# ============================================================================

def _make_isolated_source_vault(tmp_path, slug="iso-src", body="正文无出链",
                                fm_extra=""):
    """造最小 vault：1 张 source 卡。body 默认无 [[]]（出链=0）+ 无其他卡（入链=0）。
    fm_extra 追加 frontmatter 字段（如 standalone）；返回 vault root（Path）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    fm = _fm(slug, type="source") + fm_extra
    _write_card(v, "sources", slug, fm, f"# T\n{body}\n")
    _write_manifest(v, {})
    return v


def test_isolated_source_warns_zero_links(tmp_path):
    """source 卡无出链无入链 → warning。"""
    v = _make_isolated_source_vault(tmp_path, "iso-src")
    findings = [f for f in run_lint(str(v)) if f["rule"] == "isolated_source"]
    assert len(findings) == 1 and findings[0]["slug"] == "iso-src"


def test_isolated_source_silent_with_outlink(tmp_path):
    """source 正文/相关引 [[x]] → 出链>0 → 不报。"""
    v = _make_isolated_source_vault(tmp_path, "iso-src",
                                    body="正文引 [[retrieval-augmented-generation]]")
    findings = [f for f in run_lint(str(v)) if f["rule"] == "isolated_source"]
    assert not findings


def test_isolated_source_silent_with_inlink(tmp_path):
    """另一卡引用本 source → 入链>0 → 不报。"""
    v = _make_isolated_source_vault(tmp_path, "iso-src")
    _write_card(v, "concepts", "c", _fm("c"), "# C\n[[iso-src]]")
    findings = [f for f in run_lint(str(v)) if f["rule"] == "isolated_source"]
    assert not findings


def test_isolated_source_standalone_exempt(tmp_path):
    """source 卡 standalone: true + 无链 → 豁免不报。"""
    v = _make_isolated_source_vault(tmp_path, "iso-src",
                                    fm_extra='\nstandalone: "true"')
    findings = [f for f in run_lint(str(v)) if f["rule"] == "isolated_source"]
    assert not findings


def test_isolated_source_only_source_type(tmp_path):
    """concept 卡孤立 → 不触发 isolated_source（归 orphan，不重复）。"""
    v = _setup_lint_vault(tmp_path / "vault")
    _write_card(v, "concepts", "c", _fm("c"), "# C\n正文")
    _write_manifest(v, {})
    findings = [f for f in run_lint(str(v)) if f["rule"] == "isolated_source"]
    assert not findings


def test_alias_conflict(tmp_path):
    """SCHEMA §4.4：同一 alias（大小写不敏感）被 ≥2 卡声明 → alias_conflict warning。
    plan 前置门已检测并剔除；本 rule 是 lint 日常兜底——堵「落盘后 lint 看不见」盲区。"""
    root = _setup_lint_vault(tmp_path / "vault")
    fm_a = ('id: a\ntype: concept\ntitle: A\nsummary: 概念a\n'
            'aliases: [Flash Attention]\ntags: [wiki/x]\n'
            'status: stable\nconfidence: medium\ncreated: 2026-08-09\n'
            'updated: 2026-08-09\nhash: ""')
    fm_b = ('id: b\ntype: concept\ntitle: B\nsummary: 概念b\n'
            'aliases: [flash attention]\ntags: [wiki/x]\n'
            'status: stable\nconfidence: medium\ncreated: 2026-08-09\n'
            'updated: 2026-08-09\nhash: ""')
    _write_card(root, "concepts", "a", fm_a)
    _write_card(root, "concepts", "b", fm_b)
    findings = [f for f in run_lint(str(root)) if f["rule"] == "alias_conflict"]
    assert len(findings) == 1
    assert findings[0]["severity"] == "warning"
    assert "flash attention" in findings[0]["msg"]   # 大小写不敏感归一到 lower
    # 反例：去掉冲突 alias → 不报
    _write_card(root, "concepts", "b",
                fm_b.replace("aliases: [flash attention]", "aliases: [别的别名]"))
    assert [f for f in run_lint(str(root)) if f["rule"] == "alias_conflict"] == []

