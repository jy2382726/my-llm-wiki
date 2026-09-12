"""test_compile.py — compile.py 单元测试（T5a parse_card + T5b --plan/--sync）。

测试经 tests/conftest.py 把 engine 目录入 sys.path，故 `from compile import ...` 直 import。
- T5a：parse_card 8 个用例（含 1 个真实卡边界用例 colon-in-element）。
- T5b：--plan 双比对 / alias 前置 / --sync / batch / journal 残留 / build_link_index，共 7 个
  （brief §7 verbatim 意图，helper 落测试文件顶部）。
"""

import json
import os
from pathlib import Path

import compile
from compile import (
    parse_card,
    compute_file_hash,
    compute_adapter_version,
    load_manifest,
    build_link_index,
    sync_manifest,
    plan_compile,
    regen_index,
    commit_session,
    PROTOCOL_DIR,
)


import datetime as _dt


def _staging_hash(root, slug):
    """算 <vault>/.staging/<slug>.md 的真实 sha256（重算校验测试用）。
    BL-26：归一化行尾（与 compile 写入点 compute_file_hash 同口径）。"""
    return compute_file_hash(root / ".staging" / f"{slug}.md")


def test_parse_card_round_trip(tmp_path):
    p = tmp_path / "card.md"
    p.write_text("---\nid: foo\ntype: concept\ntitle: Foo\naliases: [F]\n"
                 "tags: [wiki/x]\nstatus: draft\nconfidence: medium\n"
                 "created: 2026-07-12\nupdated: 2026-07-12\nhash: abc\n---\n# Foo\nbody\n",
                 encoding="utf-8")
    fm, body = parse_card(str(p))
    assert fm["id"] == "foo" and fm["type"] == "concept"
    assert fm["tags"] == ["wiki/x"] and fm["aliases"] == ["F"]
    assert body.startswith("# Foo")


def test_frontmatter_roundtrip_value_with_internal_quotes():
    """F9·#5：_scalar_str 转义内部 " 为 ""，_parse_scalar 须还原 → serialize↔parse 对称。
    值以引号开头（_needs_scalar_quote 触发双引号包裹 + 转义）是唯一咬人分支；
    _serialize_frontmatter docstring 声明 round-trip == fm，此测钉死该不变量。"""
    from compile import _serialize_frontmatter, _parse_card_text
    fm = {"id": "x", "type": "concept", "title": '"quoted"'}
    text = "---\n" + _serialize_frontmatter(fm) + "\n---\nbody"
    parsed, _body = _parse_card_text(text)
    assert parsed["title"] == '"quoted"'   # 转义须还原，不得残留 ""


def test_parse_card_conflicts_array(tmp_path):   # 触发 R1 的结构（对象数组）
    p = tmp_path / "card.md"
    p.write_text("---\nconflicts:\n  - card: bar\n    claim: \"x\"\n---\nbody\n", encoding="utf-8")
    fm, _ = parse_card(str(p))
    assert fm["conflicts"][0]["card"] == "bar"
    assert fm["conflicts"][0]["claim"] == "x"


def test_parse_card_chinese_title_aliases(tmp_path):
    p = tmp_path / "card.md"
    p.write_text("---\nid: ctrag\ntype: concept\ntitle: 编译时RAG\naliases: [编译期RAG, 编译时检索]\n"
                 "tags: [wiki/ai/rag]\nstatus: stable\nconfidence: high\n"
                 "created: 2026-07-12\nupdated: 2026-07-12\nhash: abc\n---\n# 编译时RAG\n正文\n",
                 encoding="utf-8")
    fm, body = parse_card(str(p))
    assert fm["title"] == "编译时RAG"
    assert fm["aliases"] == ["编译期RAG", "编译时检索"]
    assert body.startswith("# 编译时RAG")


def test_parse_card_block_list(tmp_path):   # 真实 comparison 卡格式
    p = tmp_path / "card.md"
    p.write_text("---\nid: ctrag-vs-rrag\ntype: comparison\ntitle: 对比\n"
                 "aliases:\n  - alpha\n  - 贝塔\n"
                 "compares:\n  - \"[[some-slug]]\"\n  - plain value\n"
                 "status: stable\nconfidence: high\ncreated: 2026-07-13\nupdated: 2026-07-13\nhash: \"\"\n---\n# 对比\n",
                 encoding="utf-8")
    fm, _ = parse_card(str(p))
    assert fm["aliases"] == ["alpha", "贝塔"]
    assert fm["compares"] == ["[[some-slug]]", "plain value"]


def test_parse_card_quoted_title_with_colon(tmp_path):   # 真实 source 卡格式
    p = tmp_path / "card.md"
    p.write_text('---\ntitle: "Lewis et al. 2020: RAG"\ntype: source\n---\n# T\n',
                 encoding="utf-8")
    fm, _ = parse_card(str(p))
    assert fm["title"] == "Lewis et al. 2020: RAG"


def test_parse_card_empty_hash_string(tmp_path):   # 衍生卡 hash:""
    p = tmp_path / "card.md"
    p.write_text('---\nid: x\nhash: ""\n---\n# x\n', encoding="utf-8")
    fm, _ = parse_card(str(p))
    assert fm["hash"] == ""


def test_parse_card_no_frontmatter(tmp_path):   # 缺 frontmatter → ({}, 全文)
    p = tmp_path / "card.md"
    p.write_text("# 只是个 markdown\n正文\n", encoding="utf-8")
    fm, body = parse_card(str(p))
    assert fm == {}
    assert "只是个 markdown" in body


def test_parse_card_inline_list_with_colon_in_element(tmp_path):
    """真实 source 卡 aliases：元素含 colon-in-element（arxiv:2005.11401）与括号。

    区分点：colon-SPACE 是 YAML key 标志，colon-no-space（arxiv:xxxx）是标量。
    """
    p = tmp_path / "card.md"
    p.write_text("---\naliases: [Lewis et al. 2020, RAG paper, arxiv:2005.11401, RAG (Lewis 2020)]\n---\n# T\n",
                 encoding="utf-8")
    fm, _ = parse_card(str(p))
    assert fm["aliases"] == ["Lewis et al. 2020", "RAG paper", "arxiv:2005.11401", "RAG (Lewis 2020)"]


def test_parse_card_inline_list_with_quoted_elements(tmp_path):
    """B1：inline list 带引号元素 + A8 含逗号引号元素（quote-aware split）。"""
    p = tmp_path / "card.md"
    p.write_text('---\nid: q\ntype: concept\ntitle: Q\naliases: ["[[x]]", wiki/y]\n'
                 'tags: [wiki/ai/rag, "literal, comma"]\nstatus: stable\nconfidence: high\n'
                 'created: 2026-07-13\nupdated: 2026-07-13\nhash: ""\n---\n# Q\n',
                 encoding="utf-8")
    fm, _ = parse_card(str(p))
    assert fm["aliases"] == ["[[x]]", "wiki/y"]
    assert fm["tags"] == ["wiki/ai/rag", "literal, comma"]  # A8：含逗号引号元素不被 split 破坏


# ============================================================================
# T5b — --plan 双比对 + alias 前置 + --sync + batch + journal（brief §7）
# ----------------------------------------------------------------------------
# helper 约定（brief §7「测试基础设施约定」）：测试本地，落在 test 文件顶部，
# 用 tmp_path 构造临时 vault。非被测接口。
# ============================================================================

_TYPE_DIRS = ("concepts", "entities", "sources", "topics", "comparisons",
              "howtos", "decisions", "queries")


def _setup_minimal_vault(root):
    """建 vault 骨架：wiki/<8 目录>/、raw/{web,paper,code,chat}/、
    .session/、wiki/INDEX.md（空）、wiki/log.md（空）。返回 root（Path）。
    注：adapters 现住 Skill protocol/，测试需合成 adapter 时单独建并显式传 adapters_dir。"""
    root = Path(root)
    for t in _TYPE_DIRS:
        (root / "wiki" / t).mkdir(parents=True, exist_ok=True)
    for t in ("web", "paper", "code", "chat"):
        (root / "raw" / t).mkdir(parents=True, exist_ok=True)
    (root / ".session").mkdir(parents=True, exist_ok=True)
    (root / "wiki" / "INDEX.md").write_text("# INDEX\n", encoding="utf-8")
    (root / "wiki" / "log.md").write_text("# log\n", encoding="utf-8")
    return root


def _write_card(root, type_dir, slug, frontmatter_text, body="# t\n"):
    """写一张卡到 wiki/<type_dir>/<slug>.md，frontmatter_text 是 --- 之间的 YAML 字符串。"""
    p = root / "wiki" / type_dir / f"{slug}.md"
    p.write_text(f"---\n{frontmatter_text}\n---\n{body}", encoding="utf-8")
    return p


def _write_raw(root, type_dir, name, content="raw content\n"):
    """写 raw/<type_dir>/<name>.md，返回 (Path, 相对 vault 根路径)。"""
    p = root / "raw" / type_dir / f"{name}.md"
    p.write_text(content, encoding="utf-8")
    rel = str(p.relative_to(root)).replace("\\", "/")
    return p, rel


def _write_manifest(root, manifest_dict):
    """写 .compile-manifest.json。"""
    p = root / ".compile-manifest.json"
    p.write_text(json.dumps(manifest_dict, ensure_ascii=False, indent=2),
                 encoding="utf-8")
    return p


def test_load_manifest_corrupt_json_returns_empty(tmp_path):
    """B2：manifest 损坏 JSON → 返回 {}（A9 加 stderr 警告，但不抛）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    (v / ".compile-manifest.json").write_text("{这不是合法 json", encoding="utf-8")
    assert load_manifest(vault_root=str(v)) == {}


def test_compute_adapter_version_missing_file(tmp_path):
    """B2：adapter 文件缺失 → 返回 ''。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    assert compute_adapter_version(v / "adapters", "nonexistent") == ""


def test_unchanged_raw_skipped(tmp_path):
    # 建卡 foo（origin=raw/web/foo.md, raw_hashes={raw/web/foo.md: <h>}, adapter_version=<av>）
    # + raw/web/foo.md（内容算 h/av）+ manifest 登记此卡
    # plan_compile → foo 的 raw 在 skipped，to_compile 为空
    root = _setup_minimal_vault(tmp_path)
    # 合成 adapter（adapters 现住 Skill protocol/，测试自建合成目录 + 显式传 adapters_dir）
    (root / "adapters" / "web.md").parent.mkdir(parents=True, exist_ok=True)
    (root / "adapters" / "web.md").write_text("adapter v1\n", encoding="utf-8")
    _, raw_rel = _write_raw(root, "web", "foo", "raw body\n")
    h = compute_file_hash(root / raw_rel)
    av = compute_adapter_version(root / "adapters", "web")
    _write_card(root, "concepts", "foo",
                f"id: foo\ntype: concept\naliases: []\nhash: {h}", "# foo\n")
    _write_manifest(root, {
        "foo": {"type": "concept", "origin": raw_rel,
                "raw_hashes": {raw_rel: h}, "content_hash": "x",
                "adapter_version": {"web": av}, "last_session": "", "updated": "2026-07-13"},
    })
    result = plan_compile(root, adapters_dir=str(root / "adapters"))
    assert raw_rel in result["skipped"]
    assert result["to_compile"] == []
    assert result["alias_conflicts"] == []


def test_adapter_version_change_recompiles(tmp_path):
    # 同上建好未变状态；改写 adapters/web.md（adapter_version 变）
    # plan_compile → foo 的 raw 进 to_compile
    root = _setup_minimal_vault(tmp_path)
    # 合成 adapter（adapters 现住 Skill protocol/，测试自建合成目录 + 显式传 adapters_dir）
    (root / "adapters" / "web.md").parent.mkdir(parents=True, exist_ok=True)
    (root / "adapters" / "web.md").write_text("adapter v1\n", encoding="utf-8")
    _, raw_rel = _write_raw(root, "web", "foo", "raw body\n")
    h = compute_file_hash(root / raw_rel)
    av = compute_adapter_version(root / "adapters", "web")
    _write_card(root, "concepts", "foo",
                f"id: foo\ntype: concept\naliases: []\nhash: {h}", "# foo\n")
    _write_manifest(root, {
        "foo": {"type": "concept", "origin": raw_rel,
                "raw_hashes": {raw_rel: h}, "content_hash": "x",
                "adapter_version": {"web": av}, "last_session": "", "updated": "2026-07-13"},
    })
    # 改写 adapter → adapter_version 变
    (root / "adapters" / "web.md").write_text("adapter v2 CHANGED\n", encoding="utf-8")
    result = plan_compile(root, adapters_dir=str(root / "adapters"))
    assert raw_rel in result["to_compile"]
    assert result["skipped"] == []


def test_alias_conflict_excluded_rest_proceeds(tmp_path):
    # 两卡同 alias（大小写不敏感，如 "RAG" vs "rag"）+ 一张干净卡
    # （各有对应 raw + manifest origin=raw）
    # plan_compile → alias_conflicts 非空；干净卡对应 raw 在 to_compile；冲突卡对应 raw 不在
    root = _setup_minimal_vault(tmp_path)
    _, ra = _write_raw(root, "web", "a", "body a\n")
    _, rb = _write_raw(root, "web", "b", "body b\n")
    _, rc = _write_raw(root, "web", "c", "body c\n")
    # a、b 同 alias（大小写不敏感）；c 干净
    _write_card(root, "concepts", "a",
                'id: a\ntype: concept\naliases: [RAG]\nhash: ""', "# a\n")
    _write_card(root, "concepts", "b",
                'id: b\ntype: concept\naliases: [rag]\nhash: ""', "# b\n")
    _write_card(root, "concepts", "c",
                'id: c\ntype: concept\naliases: [clean]\nhash: ""', "# c\n")
    # manifest origin=raw 但 raw_hashes 故意写错 → 三条 raw 初始均 to_compile
    _write_manifest(root, {
        "a": {"type": "concept", "origin": ra, "raw_hashes": {ra: "wrong"},
              "content_hash": "x", "adapter_version": {}, "last_session": "", "updated": ""},
        "b": {"type": "concept", "origin": rb, "raw_hashes": {rb: "wrong"},
              "content_hash": "x", "adapter_version": {}, "last_session": "", "updated": ""},
        "c": {"type": "concept", "origin": rc, "raw_hashes": {rc: "wrong"},
              "content_hash": "x", "adapter_version": {}, "last_session": "", "updated": ""},
    })
    result = plan_compile(root)
    # alias 冲突非空，且涉及的两 slug 正是 a、b
    assert len(result["alias_conflicts"]) >= 1
    involved = set()
    for s1, s2 in result["alias_conflicts"]:
        involved.add(s1)
        involved.add(s2)
    assert involved == {"a", "b"}
    # 干净卡 c 对应 raw 仍在 to_compile
    assert rc in result["to_compile"]
    # 冲突卡 a、b 对应 raw 被剔除
    assert ra not in result["to_compile"]
    assert rb not in result["to_compile"]


def test_sync_registers_manual_card(tmp_path):
    # 建一张 wiki 卡，无 manifest
    # sync_manifest → 返回含该 slug；load_manifest → origin=="manual", raw_hashes=={}
    root = _setup_minimal_vault(tmp_path)
    _write_card(root, "concepts", "manual1",
                'id: manual1\ntype: concept\naliases: []\nupdated: 2026-07-13\nhash: ""', "# m\n")
    new_slugs = sync_manifest(root)
    assert "manual1" in new_slugs
    manifest = load_manifest(root)
    entry = manifest["manual1"]
    assert entry["origin"] == "manual"
    assert entry["raw_hashes"] == {}


def test_plan_batch_limit_exceeded(tmp_path):
    # 建 >10 个 raw（每个对应未登记状态）→ plan_compile.batch_limit_exceeded is True
    root = _setup_minimal_vault(tmp_path)
    for i in range(11):
        _write_raw(root, "web", f"r{i:02d}", f"body {i}\n")
    result = plan_compile(root)
    assert len(result["to_compile"]) == 11
    assert result["batch_limit_exceeded"] is True


def test_plan_staging_residue_detected(tmp_path):
    """review I2：.staging/ 有 md 残留（journal 为空，plan 旧版不可见）→
    plan_compile.staging_residue is True；staging 空/无目录 → False。"""
    root = _setup_minimal_vault(tmp_path)
    # 无 staging 目录 → False
    assert plan_compile(root).get("staging_residue") is False
    # 空 staging 目录 → False
    (root / ".staging").mkdir()
    assert plan_compile(root).get("staging_residue") is False
    # 有残留卡（无对应 journal——模拟 agent 弃批/中断）→ True
    (root / ".staging" / "orphan.md").write_text("# 半成品\n", encoding="utf-8")
    assert plan_compile(root)["staging_residue"] is True


def test_journal_residue_detected(tmp_path):
    # .session/abc.jsonl 写一行非空 → plan_compile.journal_residue is True
    # 空目录 / 空 journal → False
    root = _setup_minimal_vault(tmp_path)
    # 无 journal → False
    assert plan_compile(root)["journal_residue"] is False
    # 空 journal 文件（0 字节）→ False
    (root / ".session" / "s1.jsonl").write_text("", encoding="utf-8")
    assert plan_compile(root)["journal_residue"] is False
    # 非空 journal → True
    (root / ".session" / "s2.jsonl").write_text('{"card":"x"}\n', encoding="utf-8")
    assert plan_compile(root)["journal_residue"] is True


def test_build_link_index_collects_slugs_and_aliases(tmp_path):
    # 建几张卡（含 alias）→ build_link_index 返回 slugs 含全部、alias_to_slug 含 alias（lower）
    root = _setup_minimal_vault(tmp_path)
    _write_card(root, "concepts", "rag",
                "id: rag\ntype: concept\naliases: [RAG, RetrievAug]", "# rag\n")
    _write_card(root, "entities", "karpathy",
                "id: karpathy\ntype: entity\naliases: [Karpathy]", "# k\n")
    slugs, alias_to_slug = build_link_index(root)
    assert "rag" in slugs and "karpathy" in slugs
    assert alias_to_slug.get("rag") == "rag"
    assert alias_to_slug.get("retrievaug") == "rag"
    assert alias_to_slug.get("karpathy") == "karpathy"


# ============================================================================
# T5c — regen_index 机械重组（M6 机械；brief §5）
# ----------------------------------------------------------------------------
# 4 测试：human-notes 守护 / 纯文本（不用 [[ ]]）/ type 固定序+slug 排序 / 空组存在。
# 卡写入 wiki/<复数目录>/<slug>.md（SCHEMA §2 真实目录命名；_write_card 自动建父目录）。
# ============================================================================

def test_index_regen_preserves_human_notes(tmp_path):
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "alpha", "id: alpha\ntype: concept\ntitle: Alpha\nstatus: stable\n", "# Alpha\n")
    _write_card(v, "concepts", "beta",  "id: beta\ntype: concept\ntitle: 贝塔\nstatus: draft\n",  "# 贝塔\n")
    old = "# INDEX\n<!-- human-notes:start -->\n保留这段\n<!-- human-notes:end -->\n"
    new = regen_index(str(v), old)
    assert "保留这段" in new
    assert "<!-- human-notes:start -->" in new and "<!-- human-notes:end -->" in new


def test_index_uses_plain_text_not_wikilinks(tmp_path):
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "alpha", "id: alpha\ntype: concept\ntitle: Alpha\nstatus: stable\n", "# Alpha\n")
    new = regen_index(str(v), "")
    assert "[[" not in new              # C1 / §10.2：INDEX 不用双链
    assert "alpha" in new and "Alpha" in new


def test_index_type_fixed_order_and_slug_sort(tmp_path):
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "queries", "zeta", "id: zeta\ntype: query\ntitle: Z\nstatus: stable\n", "# Z\n")
    _write_card(v, "concepts", "alpha", "id: alpha\ntype: concept\ntitle: A\nstatus: stable\n", "# A\n")
    new = regen_index(str(v), "")
    # concept 组在 query 组之前（固定序）
    assert new.index("## concept") < new.index("## query")


def test_index_empty_group_present(tmp_path):
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "alpha", "id: alpha\ntype: concept\ntitle: A\nstatus: stable\n", "# A\n")
    new = regen_index(str(v), "")
    assert "## topic" in new            # 即使无 topic 卡，组标题仍在（固定 8 组）


def test_index_regen_includes_summary(tmp_path):
    """F2：regen_index 每条拼接 summary（有 summary 时追加 — {summary}）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "alpha",
                "id: alpha\ntype: concept\ntitle: Alpha\nsummary: 一句话摘要\nstatus: stable\n",
                "# Alpha\n")
    new = regen_index(str(v), "")
    assert "一句话摘要" in new
    # 格式：- alpha — Alpha (stable) — 一句话摘要
    assert "- alpha — Alpha (stable) — 一句话摘要" in new


def test_index_regen_omits_summary_when_absent(tmp_path):
    """F2：卡缺 summary 时条目不追加 — 后缀（防御；必填后此分支极少触发）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "beta",
                "id: beta\ntype: concept\ntitle: Beta\nstatus: stable\n", "# Beta\n")
    new = regen_index(str(v), "")
    assert "- beta — Beta (stable)" in new      # 无 summary 后缀
    assert "- beta — Beta (stable) —" not in new  # 不留尾随分隔符


def test_index_regen_multi_card_mixed_summary(tmp_path):
    """#3：同组多卡、summary 有无混合 → 各条目拼接互不干扰（现仅单卡覆盖）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "alpha",
                "id: alpha\ntype: concept\ntitle: Alpha\nsummary: 有摘要\nstatus: stable\n",
                "# A\n")
    _write_card(v, "concepts", "beta",
                "id: beta\ntype: concept\ntitle: Beta\nstatus: stable\n", "# B\n")  # 无 summary
    new = regen_index(str(v), "")
    assert "- alpha — Alpha (stable) — 有摘要" in new
    assert "- beta — Beta (stable)" in new
    assert "- beta — Beta (stable) —" not in new   # 无 summary 不留尾随分隔符


# ============================================================================
# T5d — commit_session 原子提交（M5 提交半；brief §8）
# ----------------------------------------------------------------------------
# 5 测试：happy path 原子 / 空 journal noop / 同卡取最后 / skipped 排除 /
# manifest 自洽。helper：_write_journal / _write_staging_card / _journal_line_count。
# 复用 T5b/T5c 的 _setup_minimal_vault / _write_card。
# ============================================================================
def _write_journal(root, sid, card, new_content_hash, tokens=100, model="m",
                   raw=None, action="created"):
    """写 .session/<sid>.jsonl 一行（append 模式；多卡调多次）。
    返回该 jsonl 路径。"""
    p = root / ".session" / f"{sid}.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    entry = {"card": card, "action": action,
             "baseline_content_hash": "base", "new_content_hash": new_content_hash,
             "raw": raw, "tokens": tokens, "model": model}
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return p


def _write_staging_card(root, slug, type="concept", title="T", status="stable",
                        updated="2026-07-13", body="# T\n"):
    """写 .staging/<slug>.md（含 minimal frontmatter）。"""
    p = root / ".staging" / f"{slug}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    fm = (f'id: {slug}\ntype: {type}\ntitle: {title}\nstatus: {status}\n'
          f'updated: {updated}\nhash: ""')
    p.write_text(f"---\n{fm}\n---\n{body}", encoding="utf-8")
    return p


def _journal_line_count(root, sid):
    """返回 .session/<sid>.jsonl 的非空行数（验证清空）。"""
    p = root / ".session" / f"{sid}.jsonl"
    if not p.exists():
        return 0
    return sum(1 for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip())


def test_commit_happy_path_atomic(tmp_path):
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_staging_card(v, "foo")
    h_foo = _staging_hash(v, "foo")
    _write_journal(v, sid="s1", card="foo", new_content_hash=h_foo, tokens=1234, model="m")
    result = commit_session("s1", str(v))
    assert "foo" in result["committed"]
    m = load_manifest(vault_root=str(v))
    assert m["foo"]["content_hash"] == h_foo
    assert m["foo"]["last_session"] == "s1"
    # staging 卡已落盘到 wiki/concepts/foo.md
    assert (v / "wiki" / "concepts" / "foo.md").exists()
    # INDEX 经 regen_index 重组（含 ## concept 组）
    idx = (v / "wiki" / "INDEX.md").read_text(encoding="utf-8")
    assert "## concept" in idx and "foo" in idx
    # log append（含 sid + tokens）
    log = (v / "wiki" / "log.md").read_text(encoding="utf-8")
    assert "s1" in log and "1234" in log
    assert "- raw_bytes: 0" in log   # BL-53：无 raw session → 0
    # journal 清空
    assert _journal_line_count(v, "s1") == 0


def test_commit_log_raw_bytes(tmp_path):
    """BL-53：log 行记 raw_bytes（session raw 清单 stat 求和，确定性统计；锁 tokens→raw_bytes→model 行序）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    raw_rel = "raw/web/x.md"
    p = v / raw_rel; p.parent.mkdir(parents=True, exist_ok=True)
    payload = "hello 世界"                      # UTF-8 恰 12 字节（6 ASCII + 2 CJK×3）
    p.write_bytes(payload.encode("utf-8"))
    _write_staging_card(v, "foo")
    h_foo = _staging_hash(v, "foo")
    _write_journal(v, sid="s9", card="foo", new_content_hash=h_foo, raw=raw_rel)
    commit_session("s9", str(v))
    log = (v / "wiki" / "log.md").read_text(encoding="utf-8")
    # 三行序列断言：锁行序 + 锁值（_write_journal 默认 tokens=100 / model="m"）
    assert f"- tokens: 100\n- raw_bytes: {len(payload.encode('utf-8'))}\n- model: m" in log


def test_commit_empty_journal_noop(tmp_path):
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    # 记录盘状态（B3：验"盘未动"——early return 不写 manifest/INDEX/log）
    idx_before = (v / "wiki" / "INDEX.md").read_text(encoding="utf-8")
    log_before = (v / "wiki" / "log.md").read_text(encoding="utf-8")
    man_path = v / ".compile-manifest.json"
    man_before = man_path.read_bytes() if man_path.exists() else b""
    result = commit_session("nonexistent", str(v))
    assert result["committed"] == [] and result["skipped"] == [] and result["suspect"] == []
    # 盘未动（B3）
    assert (v / "wiki" / "INDEX.md").read_text(encoding="utf-8") == idx_before
    assert (v / "wiki" / "log.md").read_text(encoding="utf-8") == log_before
    assert (man_path.read_bytes() if man_path.exists() else b"") == man_before


def test_commit_same_card_last_journal_wins(tmp_path):
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_staging_card(v, "foo")
    h_foo = _staging_hash(v, "foo")
    _write_journal(v, sid="s2", card="foo", new_content_hash="old", tokens=10, model="m")
    _write_journal(v, sid="s2", card="foo", new_content_hash=h_foo, tokens=20, model="m")  # 同卡第二条（last wins）
    commit_session("s2", str(v))
    m = load_manifest(vault_root=str(v))
    assert m["foo"]["content_hash"] == h_foo   # I5：取最后一条（== staging 真实 hash）


def test_commit_skipped_conflict_excluded(tmp_path):
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_journal(v, sid="s3", card="bar", new_content_hash=None, action="skipped:conflict")
    _write_staging_card(v, "baz")
    h_baz = _staging_hash(v, "baz")
    _write_journal(v, sid="s3", card="baz", new_content_hash=h_baz, action="created")
    result = commit_session("s3", str(v))
    assert "baz" in result["committed"] and "bar" in result["skipped"]
    assert not (v / "wiki" / "concepts" / "bar.md").exists()   # skipped 不落盘


def test_commit_manifest_atomic_last_write(tmp_path):
    # 验证 manifest 最后写（regen/log 在前；本测试主要验 happy path 后 manifest 自洽）
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_staging_card(v, "foo")
    h_foo = _staging_hash(v, "foo")
    _write_journal(v, sid="s4", card="foo", new_content_hash=h_foo, tokens=5, model="m")
    commit_session("s4", str(v))
    m = load_manifest(vault_root=str(v))
    assert "foo" in m and m["foo"]["content_hash"] == h_foo


def test_commit_plan_roundtrip_skips_unchanged(tmp_path):
    """Critical #1 防护：commit 写的 adapter_version 用 raw_type（非 card_type），
    使后续 plan 对未变 raw 正确 skip（M5 跳过契约）。

    修前 manifest 存 adapter_version=""（card_type concept 查不到 adapter 文件）→
    plan 算实际 av=sha256(adapters/web.md)，"" == av False → 该 raw 总落 to_compile。

    注：adapters 现住 Skill protocol/（commit_session 与 plan_compile 默认都读它）。
    raw_type=web → 真 web.md adapter 存在 → av != ""；card_type=concept → concept.md
    不存在。本测试仍能区分 raw_type/card_type 口径。
    """
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _, raw_rel = _write_raw(v, "web", "foo", "raw body\n")
    # journal raw=raw/web/foo.md（raw_type=web）；staging 卡 type=concept（≠raw_type）
    # T1：raw_hashes 从卡 frontmatter `sources` 派生 → staging 卡须带 sources（与 journal raw 对齐），
    # 否则 commit 写 raw_hashes={} → plan 反查不到 raw → 不 skip。_write_staging_card 无 sources 参数，故用 _write_staging_full。
    _write_staging_full(v, "foo",
                        f'id: foo\ntype: concept\ntitle: T\nstatus: stable\n'
                        f'updated: 2026-07-13\nsources: ["{raw_rel}"]\nhash: ""')
    h_foo = _staging_hash(v, "foo")
    _write_journal(v, sid="s1", card="foo", new_content_hash=h_foo, raw=raw_rel)
    commit_session("s1", str(v))

    m = load_manifest(vault_root=str(v))
    av_expected = compute_adapter_version(PROTOCOL_DIR / "adapters", "web")
    assert m["foo"]["adapter_version"] != ""                # Critical #1 修前为 ""
    assert m["foo"]["adapter_version"] == {"web": av_expected}       # == adapters/web.md 的 sha256

    # plan：raw/web/foo.md 未变 + adapter_version 未变 → skipped（M5 跳过成立）
    r = plan_compile(str(v))
    assert raw_rel in r["skipped"]
    assert raw_rel not in r["to_compile"]


# ============================================================================
# T5f — CLI main() 路由（brief §6）
# ----------------------------------------------------------------------------
# 5 测试：--plan 路由+退出码 / --sync / --commit / 无参用法 / 显式 vault_path。
# main(argv) 的 argv = list[str]（不含脚本名，sys.argv[1:]）。退出码语义见模块 docstring：
# 0=成功/无事；1=用法错误/未知/配套延期；2=batch 超限；3=journal 残留。
# 复用 T5b/T5d helper：_setup_minimal_vault / _write_journal / _write_staging_card。
# ============================================================================

def test_cli_plan_routes_and_exit_code(tmp_path, monkeypatch):
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    rc = compile.main(["--plan", str(v)])     # 显式 vault_path（cwd 契约：cwd=repo 根，BL-18）
    assert rc in (0, 2, 3)                    # 0=无事、2=batch、3=journal


def test_cli_plan_also_syncs_new_wiki_cards(tmp_path):
    """AGENTS §1①：--plan 顺手 sync 新出现的 wiki 卡进 manifest（每次编译前收纳手写/漏登卡）。

    plan_compile 本身保持纯读（不写盘）；sync 落在 CLI --plan 命令层——与 AGENTS §1①
    「the agent 运行 compile.py --plan」的描述对齐。sync_manifest 幂等：无新卡时不写盘。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "manual1",
                'id: manual1\ntype: concept\naliases: []\nupdated: 2026-07-13\nhash: ""', "# m\n")
    assert "manual1" not in load_manifest(v)          # 手写卡未登记
    rc = compile.main(["--plan", str(v)])
    assert rc in (0, 2, 3)
    assert "manual1" in load_manifest(v)              # --plan 顺手 sync：现已登记
    assert load_manifest(v)["manual1"]["origin"] == "manual"


def test_cli_sync_routes(tmp_path, monkeypatch):
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    rc = compile.main(["--sync", str(v)])
    assert rc == 0


def test_cli_commit_routes(tmp_path, monkeypatch):
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_staging_card(v, "foo")
    h_foo = _staging_hash(v, "foo")
    _write_journal(v, sid="s1", card="foo", new_content_hash=h_foo)
    rc = compile.main(["--commit", "s1", str(v)])
    assert rc == 0
    assert (v / "wiki" / "concepts" / "foo.md").exists()


def test_cli_no_args_usage_exit1(tmp_path, monkeypatch):
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    rc = compile.main([])                     # 无 flag → 用法错误 rc=1（不访问 vault_root，不依赖 cwd）
    assert rc == 1


def test_cli_explicit_vault_path(tmp_path):
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    rc = compile.main(["--sync", str(v)])     # 显式 vault_path（最后一个非 flag 参数）
    assert rc == 0


# ============================================================================
# Minor 清理 B4 / B6 — 延期 flag 退出码守护 + batch/journal 优先级固化
# ============================================================================

def test_cli_rename_nonexistent_exit1(tmp_path, monkeypatch):
    """F6：--rename 不存在的 slug → rc=1（报错，不崩）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    assert compile.main(["--rename", "old", "new", str(v)]) == 1


def test_cli_commit_no_sid_exit1(tmp_path, monkeypatch):
    """B4：--commit 无 sid → rc=1。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    assert compile.main(["--commit"]) == 1   # 无 sid → rc=1（不访问 vault_root，不依赖 cwd）


def test_cli_plan_batch_and_journal_priority(tmp_path, monkeypatch):
    """B6：batch + journal 同时为真 → batch 优先（rc=2，非 rc=3）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    for i in range(11):  # >10 raw → batch_limit_exceeded
        _write_raw(v, "web", f"r{i}", f"raw {i}\n")
    # 非空 journal → journal_residue
    (v / ".session").mkdir(parents=True, exist_ok=True)
    (v / ".session" / "residue.jsonl").write_text(
        '{"card":"x","action":"created","new_content_hash":"h","tokens":1,"model":"m"}\n',
        encoding="utf-8")
    assert compile.main(["--plan", str(v)]) == 2  # batch 优先于 journal


# ============================================================================
# Phase III · M3 · F5 — commit_session 重算校验（附录 C2 v1.3 · suspect 真判）
# ============================================================================

def test_commit_suspect_on_hash_mismatch(tmp_path):
    """F5：staging 重算 hash != journal new_content_hash → suspect（跳过提交、不落盘）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_journal(v, sid="s1", card="foo", new_content_hash="wronghash")
    _write_staging_card(v, "foo")
    result = commit_session("s1", str(v))
    assert "foo" in result["suspect"]
    assert "foo" not in result["committed"]
    assert not (v / "wiki" / "concepts" / "foo.md").exists()   # suspect 不落盘
    m = load_manifest(vault_root=str(v))
    assert "foo" not in m                                       # suspect 不进 manifest


def test_commit_suspect_on_staging_missing(tmp_path):
    """F5：journal 有条目但 staging 文件缺失 → suspect（附录 C2 v1.3：文件须存在）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_journal(v, sid="s2", card="foo", new_content_hash="deadbeef")
    # 不写 staging
    result = commit_session("s2", str(v))
    assert "foo" in result["suspect"]
    assert result["committed"] == []


def test_commit_suspect_on_staging_missing_leaves_manifest_unchanged(tmp_path):
    """#4：staging 缺失→suspect 时 manifest 不更新该卡（已有条目 content_hash 原样保留）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_manifest(v, {"foo": {"type": "concept", "origin": "manual", "raw_hashes": {},
                                "content_hash": "original-hash", "adapter_version": {},
                                "last_session": "", "updated": "2026-07-13"}})
    _write_journal(v, sid="s2", card="foo", new_content_hash="deadbeef")
    # 不写 staging → suspect
    commit_session("s2", str(v))
    m = load_manifest(vault_root=str(v))
    assert m["foo"]["content_hash"] == "original-hash"   # suspect 不更新 manifest


def test_commit_recompute_match_passes(tmp_path):
    """F5：staging 重算 hash == journal new_content_hash → 正常 committed（不误判 suspect）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_staging_card(v, "foo")
    _write_journal(v, sid="s3", card="foo", new_content_hash=_staging_hash(v, "foo"))
    result = commit_session("s3", str(v))
    assert "foo" in result["committed"]
    assert result["suspect"] == []
    assert (v / "wiki" / "concepts" / "foo.md").exists()


# ============================================================================
# Phase III · M3 · F5 — updated bump（SCHEMA §14 · 实质变更才 bump）
# ============================================================================
from compile import _has_substantive_change


def _write_staging_full(root, slug, fm_text, body="# T\n"):
    """写完整 frontmatter + body 的 staging 卡（bump 测试用，控制 body 节内容）。"""
    p = root / ".staging" / f"{slug}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"---\n{fm_text}\n---\n{body}", encoding="utf-8")
    return p


def _old_card(root, type_dir, slug, fm_text, body="# T\n"):
    """预写一张旧 wiki 卡（模拟 commit 前已存在的卡，供 bump 比对）。"""
    p = root / "wiki" / type_dir / f"{slug}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"---\n{fm_text}\n---\n{body}", encoding="utf-8")
    return p


def test_bump_on_substantive_body_change(tmp_path):
    """F5：非 ##相关 节正文改 → bump updated=today。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    old_fm = 'id: foo\ntype: concept\ntitle: Foo\nstatus: stable\nupdated: 2026-01-01\nhash: ""'
    _old_card(v, "concepts", "foo", old_fm, body="# Foo\n## 定义\n旧定义。\n")
    new_fm = 'id: foo\ntype: concept\ntitle: Foo\nstatus: stable\nupdated: 2026-01-01\nhash: ""'
    _write_staging_full(v, "foo", new_fm, body="# Foo\n## 定义\n新定义（实质改）。\n")
    _write_journal(v, sid="sb1", card="foo", new_content_hash=_staging_hash(v, "foo"), action="updated")
    commit_session("sb1", str(v))
    today = _dt.date.today().isoformat()
    m = load_manifest(vault_root=str(v))
    assert m["foo"]["updated"] == today                       # bump
    on_disk = (v / "wiki" / "concepts" / "foo.md").read_text(encoding="utf-8")
    assert f"updated: {today}" in on_disk                     # 卡 frontmatter 也 bump


def test_no_bump_on_related_only(tmp_path):
    """F5：仅 ##相关 节追加链接 → 不 bump（SCHEMA §14）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    old_fm = 'id: foo\ntype: concept\ntitle: Foo\nstatus: stable\nupdated: 2026-01-01\nhash: ""'
    _old_card(v, "concepts", "foo", old_fm, body="# Foo\n## 定义\n定义。\n## 相关\n- [[a]]\n")
    new_fm = 'id: foo\ntype: concept\ntitle: Foo\nstatus: stable\nupdated: 2026-01-01\nhash: ""'
    _write_staging_full(v, "foo", new_fm, body="# Foo\n## 定义\n定义。\n## 相关\n- [[a]]\n- [[b]]\n")
    _write_journal(v, sid="sb2", card="foo", new_content_hash=_staging_hash(v, "foo"), action="updated")
    commit_session("sb2", str(v))
    m = load_manifest(vault_root=str(v))
    assert m["foo"]["updated"] == "2026-01-01"                # 不 bump


def test_no_bump_on_whitespace_only(tmp_path):
    """F5：仅空白/空行差异 → 不 bump（_normalize_text 归一）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    old_fm = 'id: foo\ntype: concept\ntitle: Foo\nstatus: stable\nupdated: 2026-01-01\nhash: ""'
    _old_card(v, "concepts", "foo", old_fm, body="# Foo\n## 定义\n定义。\n\n\n")
    new_fm = 'id: foo\ntype: concept\ntitle: Foo\nstatus: stable\nupdated: 2026-01-01\nhash: ""'
    _write_staging_full(v, "foo", new_fm, body="# Foo\n## 定义\n  定义。  \n")
    _write_journal(v, sid="sb3", card="foo", new_content_hash=_staging_hash(v, "foo"), action="updated")
    commit_session("sb3", str(v))
    m = load_manifest(vault_root=str(v))
    assert m["foo"]["updated"] == "2026-01-01"                # 不 bump


def test_no_bump_on_created_action(tmp_path):
    """F5：action=created（无旧卡）→ 不 bump（agent 已设 updated）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_staging_card(v, "foo", updated="2026-01-01")       # default action=created
    _write_journal(v, sid="sb4", card="foo", new_content_hash=_staging_hash(v, "foo"), action="created")
    commit_session("sb4", str(v))
    m = load_manifest(vault_root=str(v))
    assert m["foo"]["updated"] == "2026-01-01"                # 不 bump


def test_bump_on_frontmatter_field_change(tmp_path):
    """F5：frontmatter 实质字段（非 hash/updated）改 → bump。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    old_fm = 'id: foo\ntype: concept\ntitle: 旧标题\nstatus: stable\nupdated: 2026-01-01\nhash: ""'
    _old_card(v, "concepts", "foo", old_fm, body="# Foo\n")
    new_fm = 'id: foo\ntype: concept\ntitle: 新标题\nstatus: stable\nupdated: 2026-01-01\nhash: ""'
    _write_staging_full(v, "foo", new_fm, body="# Foo\n")
    _write_journal(v, sid="sb5", card="foo", new_content_hash=_staging_hash(v, "foo"), action="updated")
    commit_session("sb5", str(v))
    today = _dt.date.today().isoformat()
    m = load_manifest(vault_root=str(v))
    assert m["foo"]["updated"] == today                       # title 改 = 实质 → bump


# ============================================================================
# Phase III · M3 · F5 — log 轮转（SCHEMA §12 · >1000 行归档 log-YYYY-MM.md）
# ============================================================================

def test_log_rotates_over_1000_lines(tmp_path):
    """F5：log.md >1000 行 → append session 前归档到 log-YYYY-MM.md，log.md 重置。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    # 预写 1001 行 log
    (v / "wiki" / "log.md").write_text("\n".join(f"line {i}" for i in range(1001)) + "\n", encoding="utf-8")
    _write_staging_card(v, "foo")
    _write_journal(v, sid="sr1", card="foo", new_content_hash=_staging_hash(v, "foo"))
    commit_session("sr1", str(v))
    ym = _dt.date.today().strftime("%Y-%m")
    archive = v / "wiki" / f"log-{ym}.md"
    assert archive.exists()                          # 归档生成
    assert "line 0" in archive.read_text(encoding="utf-8")   # 旧内容进归档
    log_after = (v / "wiki" / "log.md").read_text(encoding="utf-8")
    assert "line 0" not in log_after                 # log.md 已重置
    assert "sr1" in log_after                        # 新 session 在重置后的 log.md


def test_log_no_rotate_under_threshold(tmp_path):
    """F5：log.md ≤1000 行 → 不轮转，session 直接 append。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    (v / "wiki" / "log.md").write_text("\n".join(f"line {i}" for i in range(500)) + "\n", encoding="utf-8")
    _write_staging_card(v, "foo")
    _write_journal(v, sid="sr2", card="foo", new_content_hash=_staging_hash(v, "foo"))
    commit_session("sr2", str(v))
    ym = _dt.date.today().strftime("%Y-%m")
    assert not (v / "wiki" / f"log-{ym}.md").exists()   # 无归档
    log_after = (v / "wiki" / "log.md").read_text(encoding="utf-8")
    assert "line 0" in log_after and "sr2" in log_after  # 原内容 + 新 session 共在


def test_log_rotate_appends_to_existing_archive(tmp_path):
    """F5：archive 已存在 → 同月二次轮转 append（不覆盖预置内容）。

    _rotate_log_if_needed 的 archive append 分支（SCHEMA §12）：log.md >1000 行且
    当月 archive 已存在 → 把旧 log.md 内容 append 到 archive（rstrip + \\n\\n 分隔），
    而非覆盖。预置 archive 含 PRESET_ARCHIVE_MARKER，轮转后该标记须仍在 + 旧 log
    内容也并入；log.md 重置为 header（'# log\\n'）。
    """
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    # 预写 >1000 行 log（含标记行 line 0，供断言 append 进 archive）
    (v / "wiki" / "log.md").write_text("\n".join(f"line {i}" for i in range(1001)) + "\n",
                                       encoding="utf-8")
    # 预置当月 archive（模拟同月早先已轮转过一次）
    ym = _dt.date.today().strftime("%Y-%m")
    archive = v / "wiki" / f"log-{ym}.md"
    archive.write_text("PRESET_ARCHIVE_MARKER\n", encoding="utf-8")
    # 直接触发轮转（聚焦 _rotate_log_if_needed 的 append 分支）
    compile._rotate_log_if_needed(v / "wiki" / "log.md")
    # ① archive 仍含预置标记（未被覆盖）+ 旧 log.md 内容 append 进来
    archive_text = archive.read_text(encoding="utf-8")
    assert "PRESET_ARCHIVE_MARKER" in archive_text
    assert "line 0" in archive_text
    # ② log.md 重置为 header
    assert (v / "wiki" / "log.md").read_text(encoding="utf-8") == "# log\n"


# ============================================================================
# Phase III · M3 · F9 — _serialize_frontmatter（与 parse_card round-trip）
# ============================================================================
from compile import _serialize_frontmatter, _parse_card_text


def _round_trip(fm, body="# T\n"):
    """serialize fm → 包围栏 → parse_card → 返回解析后的 fm。"""
    text = f"---\n{_serialize_frontmatter(fm)}\n---\n{body}"
    return _parse_card_text(text)[0]


def test_serialize_round_trip_scalars(tmp_path):
    fm = {"id": "foo", "type": "concept", "title": "编译时 RAG",
          "status": "stable", "created": "2026-07-12", "hash": "abc123"}
    assert _round_trip(fm) == fm


def test_serialize_round_trip_inline_list(tmp_path):
    fm = {"id": "foo", "aliases": ["Compile-Time RAG", "编译期RAG", "ctrag"],
          "tags": ["wiki/ai/rag", "wiki/architecture"]}
    out = _round_trip(fm)
    assert out["aliases"] == fm["aliases"]
    assert out["tags"] == fm["tags"]


def test_serialize_round_trip_conflicts_object_array(tmp_path):
    """对象数组（conflicts）block 序列化 → parse 回 list[dict]。"""
    fm = {"id": "foo", "conflicts": [
        {"card": "bar", "claim": "x: y", "source": "raw/web/a.md", "note": "n"}]}
    out = _round_trip(fm)
    assert out["conflicts"] == fm["conflicts"]


def test_serialize_round_trip_empty_string_and_empty_list(tmp_path):
    fm = {"id": "foo", "hash": "", "aliases": [], "tags": []}
    out = _round_trip(fm)
    assert out["hash"] == ""
    assert out["aliases"] == []
    assert out["tags"] == []


def test_serialize_quotes_colon_space_value(tmp_path):
    """含 ': ' 的标量 → 双引号（避免被当 YAML key）。"""
    fm = {"id": "foo", "title": "Lewis et al. 2020: RAG"}
    text = _serialize_frontmatter(fm)
    assert 'title: "Lewis et al. 2020: RAG"' in text
    assert _round_trip(fm)["title"] == fm["title"]


def test_serialize_quotes_wikilink_element(tmp_path):
    """[[wikilink]] 以 [ 开头 → 引号（避免被当 inline list）。"""
    fm = {"id": "foo", "aliases": ["[[x]]", "wiki/y"]}
    text = _serialize_frontmatter(fm)
    assert '"[[x]]"' in text
    out = _round_trip(fm)
    assert out["aliases"] == ["[[x]]", "wiki/y"]


def test_serialize_canonical_field_order(tmp_path):
    """已知字段按 _FM_FIELD_ORDER 输出（id 在前，conflicts 在后）。"""
    fm = {"conflicts": [{"card": "b"}], "hash": "", "id": "foo", "type": "concept",
          "title": "T", "updated": "2026-07-12", "created": "2026-07-12"}
    text = _serialize_frontmatter(fm)
    # id 在 type 前，type 在 title 前，...，hash 在 conflicts 前
    assert text.index("id:") < text.index("type:") < text.index("title:")
    assert text.index("hash:") < text.index("conflicts:")
    # created 在 updated 前（canonical 序）
    assert text.index("created:") < text.index("updated:")


def test_serialize_frontmatter_standalone_before_status():
    """standalone 进 _FM_FIELD_ORDER，定位 status 前（source 专属可选字段）。
    reformat 后位置稳定，不落未知字段末尾区。"""
    from compile import _serialize_frontmatter
    fm = {"id": "aorijing-x", "type": "source", "title": "T", "summary": "s",
          "aliases": [], "tags": [], "sources": ["raw/doc/x.md"],
          "standalone": "true",
          "status": "stable", "confidence": "medium",
          "created": "2026-08-01", "updated": "2026-08-01"}
    out = _serialize_frontmatter(fm)
    assert out.index("standalone:") < out.index("status:")


def test_serialize_frontmatter_omits_standalone_when_absent():
    """非 source 卡 fm 无 standalone → 序列化不出现 standalone 行。"""
    from compile import _serialize_frontmatter
    fm = {"id": "rag", "type": "concept", "title": "T", "summary": "s",
          "aliases": [], "tags": [], "status": "stable", "confidence": "high",
          "created": "2026-08-01", "updated": "2026-08-01"}
    out = _serialize_frontmatter(fm)
    assert "standalone" not in out


# ============================================================================
# Phase III · M2 · F4 — topic zone 构造纯函数（_build_topic_static_list / _build_topic_dataview）
# ============================================================================
from compile import _build_topic_static_list, _build_topic_dataview


def test_build_topic_static_list_with_summaries(tmp_path):
    """F4：zone① 全量成员，每行 [[slug]] — summary。"""
    members = [("zeta", "Z 摘要"), ("alpha", "A 摘要"), ("mid", "M 摘要")]
    out = _build_topic_static_list(members)
    assert out.startswith("## 成员卡（静态列表 · Agent 可读，编译期双写 · 全量）")
    assert "- [[zeta]] — Z 摘要" in out
    assert "- [[alpha]] — A 摘要" in out


def test_build_topic_static_list_empty_members(tmp_path):
    """F4：无成员 → 占位行（暂无成员卡）。"""
    out = _build_topic_static_list([])
    assert "（暂无成员卡）" in out


def test_build_topic_static_list_member_without_summary(tmp_path):
    """F4：成员缺 summary → 行不追加 — 后缀（防御；M1 后 summary 必填此分支极少）。"""
    members = [("nosum", "")]
    out = _build_topic_static_list(members)
    assert "- [[nosum]]" in out
    assert "- [[nosum]] —" not in out   # 不留尾随分隔符


def test_build_topic_dataview_canonical_format(tmp_path):
    """F4：zone② = canonical header + TABLE title,status,confidence FROM #tag WHERE!=slug SORT。"""
    out = _build_topic_dataview("wiki-ai-rag", "wiki/ai/rag")
    assert out.startswith("## 成员卡（Dataview 表 · 人类扫全貌，实时刷新）")
    assert "```dataview" in out and "```" in out
    assert "TABLE title, status, confidence" in out
    assert "FROM #wiki/ai/rag" in out
    assert 'WHERE file.name != "wiki-ai-rag"' in out
    assert "SORT file.name ASC" in out


# ============================================================================
# Phase III · M2 · F4 — topic body 重建（_regen_topic_body · 以 Dataview 块为锚点）
# ============================================================================
from compile import _regen_topic_body


def _topic_body_with(dv_block, static_section="", embed_section="## 核心导读\n\n![[keep-a]]\n"):
    """组装 topic body 测试骨架：intro + 可选 zone① + zone②(DV) + zone③(embed)。"""
    intro = "# T\n\nintro para.\n"
    parts = [intro]
    if static_section:
        parts.append(static_section)
    parts.append("## 成员卡（Dataview 表）\n\n" + dv_block)
    if embed_section:
        parts.append(embed_section)
    return "\n\n".join(parts) + "\n"


def test_regen_topic_body_replaces_zone1_and_preserves_zone3(tmp_path):
    """F4：重生替换 zone①（含旧成员）+ zone②，zone③嵌入原样保留。"""
    dv = '```dataview\nTABLE title\nFROM #wiki/x\nWHERE file.name != "t1"\n```'
    old_static = "## 静态成员卡\n\n- [[old]] — stale text\n- [[gone]] — removed\n"
    body = _topic_body_with(dv, static_section=old_static)
    members = [("alpha", "A 摘要"), ("beta", "B 摘要")]
    new_body = _regen_topic_body("t1", "wiki/x", members, body)
    assert "- [[alpha]] — A 摘要" in new_body
    assert "- [[beta]] — B 摘要" in new_body
    assert "stale text" not in new_body
    assert "[[gone]]" not in new_body
    assert "TABLE title, status, confidence" in new_body
    assert "FROM #wiki/x" in new_body
    assert "## 核心导读" in new_body
    assert "![[keep-a]]" in new_body


def test_regen_topic_body_canonical_zone_headers(tmp_path):
    """F4：重生后 zone①② header 归一到 SCHEMA §6.4 canonical（即便旧 header 不同名）。"""
    dv = "```dataview\nTABLE title FROM #wiki/x\n```"
    old_static = "## 静态成员卡（编译期双写，Agent 可读）\n\n- [[a]] — x\n"
    body = _topic_body_with(dv, static_section=old_static)
    new_body = _regen_topic_body("t1", "wiki/x", [("a", "x")], body)
    assert "## 成员卡（静态列表 · Agent 可读，编译期双写 · 全量）" in new_body
    assert "## 成员卡（Dataview 表 · 人类扫全貌，实时刷新）" in new_body


def test_regen_topic_body_inserts_zone1_when_missing(tmp_path):
    """F4：缺 zone①（intro 直接接 DV）→ 重生补 zone①。"""
    dv = "```dataview\nTABLE title FROM #wiki/x\n```"
    body = _topic_body_with(dv, static_section="")
    new_body = _regen_topic_body("t1", "wiki/x", [("a", "A 摘要")], body)
    assert "- [[a]] — A 摘要" in new_body
    assert "## 核心导读" in new_body


def test_regen_topic_body_no_dataview_returns_unchanged(tmp_path):
    """F4：无 Dataview 锚点 → body 原样返回（不重生；lint topic_structure 另报缺区）。"""
    body = "# T\n\nintro\n\n## 静态\n- [[a]]\n\n## 导读\n![[a]]\n"
    new_body = _regen_topic_body("t1", "wiki/x", [("a", "A")], body)
    assert new_body == body


def test_regen_topic_body_preserves_intro_paragraphs(tmp_path):
    """F4：intro（# title + 段落，无 ## ）原样保留。"""
    dv = "```dataview\nTABLE title FROM #wiki/x\n```"
    body = ("# T\n\n这是 intro 第一段。\n\n这是 intro 第二段。\n\n"
            "## 静态\n- [[a]] — x\n\n## 成员卡（Dataview 表）\n\n" + dv + "\n\n## 导读\n![[a]]\n")
    new_body = _regen_topic_body("t1", "wiki/x", [("a", "x")], body)
    assert "这是 intro 第一段。" in new_body
    assert "这是 intro 第二段。" in new_body


# ============================================================================
# Phase III · M2 · F4 — 成员反查 + 共享重生函数（_find_topic_members / _regen_topics_two_zones）
# ============================================================================
from compile import _find_topic_members, _regen_topics_two_zones

# _fm helper：brief T5 测试假定存在但 test_compile.py 原无；对齐 test_lint.py 的
# _FM_TEMPLATE / _fm 签名（同一 frontmatter 模板，避免两测试文件 helper 漂移）。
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
    """生成完整通用 frontmatter 文本（含 summary 共 10 必填字段齐）。
    与 test_lint.py._fm 同模板；不生成 type=topic / tag-of 等专属字段（brief §57）。"""
    return _FM_TEMPLATE.format(
        slug=slug, type=type, title=title or slug, tags=tags,
        status=status, confidence=confidence, updated=updated,
        summary=summary,
    )


def test_find_topic_members_exact_and_subtag(tmp_path):
    """F4：成员 = tags 含 tag-of 或其子 tag（tag-of/...）；排除 topic 自身。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "exact", _fm("exact", tags="wiki/x"), "# e\n")
    _write_card(v, "concepts", "sub", _fm("sub", tags="wiki/x/sub"), "# s\n")
    _write_card(v, "concepts", "unrelated", _fm("unrelated", tags="wiki/y"), "# u\n")
    members = _find_topic_members(str(v), "wiki/x", exclude_slug="t1")
    slugs = [s for s, _ in members]
    assert "exact" in slugs and "sub" in slugs
    assert "unrelated" not in slugs
    assert "t1" not in slugs


def test_find_topic_members_sorted_by_slug(tmp_path):
    """F4：成员按 slug 字典序（确定性，与 Dataview SORT 一致）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "zeta", _fm("zeta", tags="wiki/x"), "# z\n")
    _write_card(v, "concepts", "alpha", _fm("alpha", tags="wiki/x"), "# a\n")
    members = _find_topic_members(str(v), "wiki/x", exclude_slug="t1")
    assert [s for s, _ in members] == ["alpha", "zeta"]


def test_find_topic_members_carries_summary(tmp_path):
    """F4：成员 tuple 含 summary（供 zone① 派生定位句）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "m1",
                _fm("m1", tags="wiki/x", summary="成员摘要文本"), "# m\n")
    members = _find_topic_members(str(v), "wiki/x", exclude_slug="t1")
    assert members[0][1] == "成员摘要文本"


def test_regen_topics_two_zones_writes_and_returns_hashes(tmp_path):
    """F4：扫 topic 卡，重生 zone①②，写回磁盘，返回 {slug: new_hash}。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "mem1",
                _fm("mem1", tags="wiki/x", summary="M1 摘要"), "# m1\n")
    topic_fm = ('id: t1\ntype: topic\ntitle: T1\nsummary: hub\naliases: []\n'
                'tags: [wiki/x]\ntag-of: wiki/x\nstatus: stable\n'
                'confidence: high\ncreated: 2026-07-13\nupdated: 2026-07-13\nhash: ""')
    topic_body = ('# T1\n\nintro.\n\n## 静态\n- [[stale]] — old\n\n'
                  '```dataview\nTABLE title FROM #wiki/x\nWHERE file.name != "t1"\n```\n\n'
                  '## 核心导读\n![[mem1]]\n')
    _write_card(v, "topics", "t1", topic_fm, topic_body)
    old_text = (v / "wiki" / "topics" / "t1.md").read_text(encoding="utf-8")
    changed = _regen_topics_two_zones(str(v))
    assert "t1" in changed
    new_text = (v / "wiki" / "topics" / "t1.md").read_text(encoding="utf-8")
    assert new_text != old_text
    assert "- [[mem1]] — M1 摘要" in new_text
    assert "[[stale]]" not in new_text
    assert "![[mem1]]" in new_text
    assert changed["t1"] == compute_file_hash(v / "wiki" / "topics" / "t1.md")


def test_regen_topics_two_zones_idempotent(tmp_path):
    """F4：二次重生无改动（已 canonical）→ 返回空 dict。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "mem1", _fm("mem1", tags="wiki/x", summary="M1"), "# m\n")
    topic_fm = ('id: t1\ntype: topic\ntitle: T1\nsummary: hub\naliases: []\n'
                'tags: [wiki/x]\ntag-of: wiki/x\nstatus: stable\n'
                'confidence: high\ncreated: 2026-07-13\nupdated: 2026-07-13\nhash: ""')
    topic_body = ('# T1\n\nintro.\n\n## 成员卡（静态列表 · Agent 可读，编译期双写 · 全量）\n\n'
                  '- [[mem1]] — M1\n\n'
                  '```dataview\nTABLE title, status, confidence\nFROM #wiki/x\n'
                  'WHERE file.name != "t1"\nSORT file.name ASC\n```\n\n'
                  '## 核心导读\n![[mem1]]\n')
    _write_card(v, "topics", "t1", topic_fm, topic_body)
    _regen_topics_two_zones(str(v))
    changed2 = _regen_topics_two_zones(str(v))
    assert changed2 == {}


def test_regen_topics_two_zones_skips_no_tagof(tmp_path):
    """F4：topic 无 tag-of → 跳过（不重生、不报错）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    topic_fm = ('id: t1\ntype: topic\ntitle: T1\nsummary: hub\naliases: []\n'
                'tags: [wiki/x]\nstatus: stable\nconfidence: high\n'
                'created: 2026-07-13\nupdated: 2026-07-13\nhash: ""')
    _write_card(v, "topics", "t1", topic_fm,
                '# T1\n\n```dataview\nTABLE title FROM #wiki/x\n```\n')
    assert _regen_topics_two_zones(str(v)) == {}


def test_regen_topics_two_zones_skips_non_topic_and_no_dir(tmp_path):
    """F4：非 topic 卡不扫；wiki/topics/ 不存在 → 空（不崩）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "c1", _fm("c1", tags="wiki/x"), "# c\n")
    assert _regen_topics_two_zones(str(v)) == {}   # 无 topic 卡
    import shutil
    shutil.rmtree(v / "wiki" / "topics")
    assert _regen_topics_two_zones(str(v)) == {}   # 目录不存在


def test_regen_topics_two_zones_skips_non_topic_card_in_topics_dir(tmp_path):
    """#8：topics/ 下混入非 topic 卡（type != topic）→ continue 跳过，不出现在 changed、不崩。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "topics", "stray", _fm("stray", type="concept", tags="wiki/x"), "# stray\n")
    assert _regen_topics_two_zones(str(v)) == {}


# ============================================================================
# Phase III · M2 · F4 — commit_session 集成 compile 期入口（--commit 后自动重生 topic）
# ============================================================================

def test_commit_regens_topic_after_member_committed(tmp_path):
    """F4：commit 一张成员卡 → topic 卡 zone① 自动重生（含新成员 + 派生 summary）。
    topic 卡 content_hash 同步进 manifest；updated 不 bump。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "old-mem",
                _fm("old-mem", tags="wiki/x", summary="老成员摘要"), "# old\n")
    topic_fm = ('id: t1\ntype: topic\ntitle: T1\nsummary: hub\naliases: []\n'
                'tags: [wiki/x]\ntag-of: wiki/x\nstatus: stable\n'
                'confidence: high\ncreated: 2026-07-13\nupdated: 2026-07-13\nhash: ""')
    topic_body = ('# T1\n\nintro.\n\n## 静态\n- [[old-mem]] — stale text\n\n'
                  '```dataview\nTABLE title FROM #wiki/x\nWHERE file.name != "t1"\n```\n\n'
                  '## 核心导读\n![[old-mem]]\n')
    _write_card(v, "topics", "t1", topic_fm, topic_body)
    _write_manifest(v, {
        "old-mem": {"type": "concept", "origin": "manual", "raw_hashes": {},
                    "content_hash": compute_file_hash(v/"wiki"/"concepts"/"old-mem.md"),
                    "adapter_version": {}, "last_session": "", "updated": "2026-07-13"},
        "t1": {"type": "topic", "origin": "manual", "raw_hashes": {},
               "content_hash": compute_file_hash(v/"wiki"/"topics"/"t1.md"),
               "adapter_version": {}, "last_session": "", "updated": "2026-07-13"},
    })
    new_fm = ('id: member-a\ntype: concept\ntitle: Member A\nsummary: 新成员摘要\n'
              'aliases: []\ntags: [wiki/x]\nstatus: stable\n'
              'created: 2026-07-13\nupdated: 2026-07-13\nhash: ""')
    _write_staging_full(v, "member-a", new_fm, body="# Member A\n")
    _write_journal(v, sid="cm1", card="member-a",
                   new_content_hash=_staging_hash(v, "member-a"), action="created")
    commit_session("cm1", str(v))
    topic_after = (v / "wiki" / "topics" / "t1.md").read_text(encoding="utf-8")
    assert "- [[old-mem]] — 老成员摘要" in topic_after
    assert "- [[member-a]] — 新成员摘要" in topic_after
    assert "stale text" not in topic_after
    assert "![[old-mem]]" in topic_after
    m = load_manifest(vault_root=str(v))
    new_t1_hash = compute_file_hash(v/"wiki"/"topics"/"t1.md")
    assert m["t1"]["content_hash"] == new_t1_hash
    assert m["t1"]["updated"] == "2026-07-13"      # 不 bump


def test_commit_no_topics_noop(tmp_path):
    """F4：vault 无 topic 卡时 commit → 不崩、正常提交。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_staging_card(v, "foo")
    _write_journal(v, sid="cn1", card="foo", new_content_hash=_staging_hash(v, "foo"))
    result = commit_session("cn1", str(v))
    assert "foo" in result["committed"]


def test_commit_topic_member_change_reflected(tmp_path):
    """F4：commit 新增一张 wiki/x 成员卡 → topic 静态列表随之含新成员。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    topic_fm = ('id: t1\ntype: topic\ntitle: T1\nsummary: hub\naliases: []\n'
                'tags: [wiki/x]\ntag-of: wiki/x\nstatus: stable\n'
                'confidence: high\ncreated: 2026-07-13\nupdated: 2026-07-13\nhash: ""')
    topic_body = ('# T1\n\nintro.\n\n## 静态\n（暂无）\n\n'
                  '```dataview\nTABLE title FROM #wiki/x\nWHERE file.name != "t1"\n```\n\n'
                  '## 核心导读\n![[switcher]]\n')
    _write_card(v, "topics", "t1", topic_fm, topic_body)
    _write_manifest(v, {
        "t1": {"type": "topic", "origin": "manual", "raw_hashes": {},
               "content_hash": compute_file_hash(v/"wiki"/"topics"/"t1.md"),
               "adapter_version": {}, "last_session": "", "updated": "2026-07-13"},
    })
    new_fm = ('id: switcher\ntype: concept\ntitle: Switcher\nsummary: 切换者\n'
              'aliases: []\ntags: [wiki/x]\nstatus: stable\n'
              'created: 2026-07-13\nupdated: 2026-07-13\nhash: ""')
    _write_staging_full(v, "switcher", new_fm, body="# S\n")
    _write_journal(v, sid="cs1", card="switcher",
                   new_content_hash=_staging_hash(v, "switcher"), action="created")
    commit_session("cs1", str(v))
    topic_after = (v / "wiki" / "topics" / "t1.md").read_text(encoding="utf-8")
    assert "- [[switcher]] — 切换者" in topic_after


# ============================================================================
# Phase III · M4 · F3 — compile.py --archive / --restore（TDD RED）
# ============================================================================
from compile import archive_cards, restore_card


def _write_card_with_raw(root, type_dir, slug, raw_type, raw_name,
                         fm_extra="", body="# t\n"):
    """建卡 + 对应 raw + manifest 条目（origin=raw, raw_hashes={raw: hash}）。返回 raw_rel。"""
    _write_card(root, type_dir, slug,
                f'id: {slug}\ntype: {type_dir[:-1]}\n{fm_extra}hash: ""', body)
    _, raw_rel = _write_raw(root, raw_type, raw_name, f"raw for {slug}\n")
    h = compute_file_hash(root / raw_rel)
    _write_manifest(root, {
        slug: {"type": type_dir[:-1], "origin": raw_rel,
               "raw_hashes": {raw_rel: h}, "content_hash": "x",
               "adapter_version": {}, "last_session": "", "updated": "2026-07-13"},
    })
    return raw_rel


def test_archive_dry_run_lists_candidates(tmp_path):
    """F3：--archive（无 --apply）→ 列候选 + 不移文件 + manifest 不改。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    raw_rel = _write_card_with_raw(v, "concepts", "ghost", "web", "ghost-raw")
    (v / raw_rel).unlink()   # 删 raw → 全源失联
    result = archive_cards(str(v), apply=False)
    assert "ghost" in result["candidates"]
    assert result["archived"] == []
    # 文件未移
    assert (v / "wiki" / "concepts" / "ghost.md").exists()
    assert not (v / "archive" / "concepts" / "ghost.md").exists()
    # manifest 未改
    m = load_manifest(vault_root=str(v))
    assert m["ghost"].get("archived") is not True


def test_archive_apply_moves_and_marks_manifest(tmp_path):
    """F3：--archive --apply → 移卡到 archive/ + manifest 标 archived + INDEX 排除。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    raw_rel = _write_card_with_raw(v, "concepts", "ghost", "web", "ghost-raw")
    (v / raw_rel).unlink()
    result = archive_cards(str(v), apply=True)
    assert "ghost" in result["archived"]
    # 文件已移
    assert not (v / "wiki" / "concepts" / "ghost.md").exists()
    assert (v / "archive" / "concepts" / "ghost.md").exists()
    # manifest 标 archived
    m = load_manifest(vault_root=str(v))
    assert m["ghost"]["archived"] is True
    assert m["ghost"]["archived_at"] is not None
    # INDEX 排除归档卡
    idx = (v / "wiki" / "INDEX.md").read_text(encoding="utf-8")
    assert "ghost" not in idx


def test_restore_moves_back_and_clears_archived(tmp_path):
    """F3：--restore <slug> → 移回 wiki/ + 清 archived + INDEX 重新包含。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    raw_rel = _write_card_with_raw(v, "concepts", "ghost", "web", "ghost-raw")
    (v / raw_rel).unlink()
    archive_cards(str(v), apply=True)
    # restore
    result = restore_card(str(v), "ghost")
    assert "ghost" in result["restored"]
    assert (v / "wiki" / "concepts" / "ghost.md").exists()
    assert not (v / "archive" / "concepts" / "ghost.md").exists()
    m = load_manifest(vault_root=str(v))
    assert m["ghost"].get("archived") is not True
    assert m["ghost"].get("archived_at") is None
    idx = (v / "wiki" / "INDEX.md").read_text(encoding="utf-8")
    assert "ghost" in idx


def test_archive_skips_multi_source_partial_loss(tmp_path):
    """F3：多源卡部分失联 → 不归档（仅 lint 警告）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _, raw1 = _write_raw(v, "web", "r1", "raw1\n")
    _, raw2 = _write_raw(v, "web", "r2", "raw2\n")
    _write_card(v, "concepts", "multi", 'id: multi\ntype: concept\nhash: ""', "# m\n")
    _write_manifest(v, {
        "multi": {"type": "concept", "origin": raw1,
                  "raw_hashes": {raw1: "a", raw2: "b"}, "content_hash": "x",
                  "adapter_version": {}, "last_session": "", "updated": "2026-07-13"},
    })
    (v / raw2).unlink()   # 部分失联
    result = archive_cards(str(v), apply=True)
    assert "multi" not in result["archived"]
    assert (v / "wiki" / "concepts" / "multi.md").exists()   # 未移


def test_archive_atomic_rollback_on_failure(tmp_path):
    """F3：--apply 移文件中途失败 → 已移的回滚 + manifest 不写。
    模拟：第一张卡移成功后第二张卡 src 不存在 → 回滚第一张。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    # 卡 a：有 raw 失联
    raw_a = _write_card_with_raw(v, "concepts", "a", "web", "ra")
    (v / raw_a).unlink()
    # 卡 b：manifest 有条目但 wiki 卡文件不存在（模拟损坏）→ os.replace 失败
    _, raw_b = _write_raw(v, "web", "rb", "rb\n")
    (v / raw_b).unlink()
    _write_manifest(v, {
        "a": {"type": "concept", "origin": raw_a, "raw_hashes": {raw_a: "a"},
              "content_hash": "x", "adapter_version": {},
              "last_session": "", "updated": "2026-07-13"},
        "b": {"type": "concept", "origin": raw_b, "raw_hashes": {raw_b: "b"},
              "content_hash": "x", "adapter_version": {},
              "last_session": "", "updated": "2026-07-13"},
    })
    # b 的 wiki 卡不存在 → os.replace 失败 → 回滚 a
    try:
        archive_cards(str(v), apply=True)
    except OSError:
        pass
    # a 回滚（仍在 wiki/）
    assert (v / "wiki" / "concepts" / "a.md").exists()
    # manifest 未改
    m = load_manifest(vault_root=str(v))
    assert m["a"].get("archived") is not True


def test_archive_no_candidates_returns_empty(tmp_path):
    """F3：无可归档卡 → 返回空。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "ok", 'id: ok\ntype: concept\nhash: ""', "# ok\n")
    _write_manifest(v, {
        "ok": {"type": "concept", "origin": "manual", "raw_hashes": {},
               "content_hash": "x", "adapter_version": {},
               "last_session": "", "updated": "2026-07-13"},
    })
    result = archive_cards(str(v), apply=True)
    assert result["archived"] == []


# ============================================================================
# Phase III · M4 · F6 — compile.py --rename（TDD）
# ============================================================================
from compile import rename_card


def test_rename_migrates_manifest_and_replaces_links(tmp_path):
    """F6：--rename old→new → manifest 迁移 + 全库 [[old]]→[[new]] + 旧 slug 入 aliases。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "old-slug", _fm("old-slug", title="Old"),
                "# Old\n正文 [[other]]\n")
    _write_card(v, "concepts", "referrer", _fm("referrer"),
                "# R\n引用 [[old-slug]]\n")
    _write_manifest(v, {
        "old-slug": {"type": "concept", "origin": "manual", "raw_hashes": {},
                     "content_hash": compute_file_hash(v/"wiki"/"concepts"/"old-slug.md"),
                     "adapter_version": {}, "last_session": "", "updated": "2026-07-13"},
        "referrer": {"type": "concept", "origin": "manual", "raw_hashes": {},
                     "content_hash": "x", "adapter_version": {},
                     "last_session": "", "updated": "2026-07-13"},
    })
    result = rename_card(str(v), "old-slug", "new-slug")
    assert "new-slug" in result["renamed"]
    # 旧卡删除，新卡存在
    assert not (v / "wiki" / "concepts" / "old-slug.md").exists()
    assert (v / "wiki" / "concepts" / "new-slug.md").exists()
    # manifest 迁移
    m = load_manifest(vault_root=str(v))
    assert "old-slug" not in m
    assert "new-slug" in m
    # 旧 slug 入 aliases
    new_fm, _ = parse_card(str(v / "wiki" / "concepts" / "new-slug.md"))
    assert "old-slug" in new_fm.get("aliases", [])
    # 全库 [[old-slug]] → [[new-slug]]
    ref_text = (v / "wiki" / "concepts" / "referrer.md").read_text(encoding="utf-8")
    assert "[[new-slug]]" in ref_text
    assert "[[old-slug]]" not in ref_text


def test_rename_updates_index(tmp_path):
    """F6：--rename 后 INDEX 含 new-slug、不含 old-slug。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "old-slug", _fm("old-slug", title="Old Title"), "# O\n")
    _write_manifest(v, {
        "old-slug": {"type": "concept", "origin": "manual", "raw_hashes": {},
                     "content_hash": "x", "adapter_version": {},
                     "last_session": "", "updated": "2026-07-13"},
    })
    rename_card(str(v), "old-slug", "new-slug")
    idx = (v / "wiki" / "INDEX.md").read_text(encoding="utf-8")
    assert "new-slug" in idx
    assert "old-slug" not in idx


def test_rename_nonexistent_returns_error(tmp_path):
    """F6：--rename 不存在的 slug → 报错 rc=1（不崩）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_manifest(v, {})
    result = rename_card(str(v), "nonexistent", "new")
    assert result["renamed"] == []


def test_rename_new_slug_collision_returns_error(tmp_path):
    """F6：--rename old→new 但 new 已存在 → 报错（不覆盖）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "old", _fm("old"), "# o\n")
    _write_card(v, "concepts", "new", _fm("new"), "# n\n")
    _write_manifest(v, {
        "old": {"type": "concept", "origin": "manual", "raw_hashes": {},
                "content_hash": "x", "adapter_version": {},
                "last_session": "", "updated": "2026-07-13"},
        "new": {"type": "concept", "origin": "manual", "raw_hashes": {},
                "content_hash": "y", "adapter_version": {},
                "last_session": "", "updated": "2026-07-13"},
    })
    result = rename_card(str(v), "old", "new")
    assert result["renamed"] == []
    # old 未删
    assert (v / "wiki" / "concepts" / "old.md").exists()


def test_rename_replaces_heading_link(tmp_path):
    """F6：rename 替换 [[old#heading]] → [[new#heading]]（块引用双链，M4 review Y1）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "old-slug", _fm("old-slug", title="Old"), "# Old\n")
    _write_card(v, "concepts", "referrer", _fm("referrer"),
                "# R\n引用 [[old-slug#section]]\n")
    _write_manifest(v, {
        "old-slug": {"type": "concept", "origin": "manual", "raw_hashes": {},
                     "content_hash": "x", "adapter_version": {},
                     "last_session": "", "updated": "2026-07-13"},
        "referrer": {"type": "concept", "origin": "manual", "raw_hashes": {},
                     "content_hash": "y", "adapter_version": {},
                     "last_session": "", "updated": "2026-07-13"},
    })
    rename_card(str(v), "old-slug", "new-slug")
    ref_text = (v / "wiki" / "concepts" / "referrer.md").read_text(encoding="utf-8")
    assert "[[new-slug#section]]" in ref_text
    assert "[[old-slug#section]]" not in ref_text


# ============================================================================
# Phase III · M4 · F7 — compile.py --recover 崩溃恢复（TDD · 方案三 journal 反演）
# ============================================================================
from compile import recover


def test_recover_window_a_staging_residue_journal_nonempty(tmp_path):
    """F7 窗口 A：staging 残留 + journal 非空 + wiki 卡=baseline → MAINTAIN + 删 staging + 清 journal。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    # wiki 有一张卡（baseline hash）
    _write_card(v, "concepts", "foo",
                'id: foo\ntype: concept\nupdated: 2026-07-13\nhash: ""', "# foo\n")
    foo_disk_hash = compute_file_hash(v/"wiki"/"concepts"/"foo.md")
    _write_manifest(v, {
        "foo": {"type": "concept", "origin": "manual", "raw_hashes": {},
                "content_hash": foo_disk_hash, "adapter_version": {},
                "last_session": "", "updated": "2026-07-13"},
    })
    # staging 残留（未落盘）+ journal 非空
    _write_staging_card(v, "foo")
    staging_h = _staging_hash(v, "foo")
    _write_journal(v, sid="crash1", card="foo", new_content_hash=staging_h,
                   action="updated")
    result = recover(str(v))
    # wiki 卡未变（baseline）
    assert compute_file_hash(v/"wiki"/"concepts"/"foo.md") == foo_disk_hash
    # staging 删除
    assert not (v / ".staging" / "foo.md").exists()
    # journal 清空
    assert _journal_line_count(v, "crash1") == 0
    # manifest 保 baseline
    m = load_manifest(vault_root=str(v))
    assert m["foo"]["content_hash"] == foo_disk_hash


def test_recover_window_b_partial_replace_manifest_converges(tmp_path):
    """F7 窗口 B：部分卡已 os.replace 到 wiki（new hash），manifest 仍旧 → FORWARD 已落盘卡。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    # wiki 卡 = new hash（已被 os.replace 覆盖）
    new_fm = 'id: foo\ntype: concept\ntitle: New\nupdated: 2026-07-13\nhash: ""'
    _write_card(v, "concepts", "foo", new_fm, "# foo new\n")
    new_disk_hash = compute_file_hash(v/"wiki"/"concepts"/"foo.md")
    # manifest 仍记旧 hash（baseline）
    _write_manifest(v, {
        "foo": {"type": "concept", "origin": "manual", "raw_hashes": {},
                "content_hash": "old_baseline_hash", "adapter_version": {},
                "last_session": "", "updated": "2026-07-13"},
    })
    # journal 记 new_content_hash（= staging 的 hash，staging 已被 os.replace 走 → 不在）
    _write_journal(v, sid="crash2", card="foo", new_content_hash=new_disk_hash,
                   action="updated")
    result = recover(str(v))
    # manifest 收敛到磁盘 hash
    m = load_manifest(vault_root=str(v))
    assert m["foo"]["content_hash"] == new_disk_hash
    # journal 清空
    assert _journal_line_count(v, "crash2") == 0


def test_recover_window_c_manifest_already_converged(tmp_path):
    """F7 窗口 C：manifest 已新（=磁盘）+ journal 未清 → 幂等（再写一遍 + 清 journal）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "foo",
                'id: foo\ntype: concept\nupdated: 2026-07-13\nhash: ""', "# foo\n")
    disk_hash = compute_file_hash(v/"wiki"/"concepts"/"foo.md")
    _write_manifest(v, {
        "foo": {"type": "concept", "origin": "manual", "raw_hashes": {},
                "content_hash": disk_hash, "adapter_version": {},
                "last_session": "", "updated": "2026-07-13"},
    })
    _write_journal(v, sid="crash3", card="foo", new_content_hash=disk_hash,
                   action="updated")
    result = recover(str(v))
    m = load_manifest(vault_root=str(v))
    assert m["foo"]["content_hash"] == disk_hash   # 幂等
    assert _journal_line_count(v, "crash3") == 0


def test_recover_created_card_not_landed_rollback(tmp_path):
    """F7：created 卡未落盘（staging 在、wiki 无、manifest 无）→ ROLLBACK（删 staging）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_staging_card(v, "newcard")
    staging_h = _staging_hash(v, "newcard")
    _write_journal(v, sid="crash4", card="newcard", new_content_hash=staging_h,
                   action="created")
    # manifest 无 newcard 条目
    _write_manifest(v, {})
    result = recover(str(v))
    # staging 删除
    assert not (v / ".staging" / "newcard.md").exists()
    # wiki 无 newcard
    assert not (v / "wiki" / "concepts" / "newcard.md").exists()
    # manifest 不建条目
    m = load_manifest(vault_root=str(v))
    assert "newcard" not in m
    assert _journal_line_count(v, "crash4") == 0


def test_recover_idempotent(tmp_path):
    """F7 幂等：recover 后再 recover → 结果一致（无 suspect、无变化）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_card(v, "concepts", "foo",
                'id: foo\ntype: concept\nupdated: 2026-07-13\nhash: ""', "# foo\n")
    disk_hash = compute_file_hash(v/"wiki"/"concepts"/"foo.md")
    _write_manifest(v, {
        "foo": {"type": "concept", "origin": "manual", "raw_hashes": {},
                "content_hash": "old", "adapter_version": {},
                "last_session": "", "updated": "2026-07-13"},
    })
    _write_journal(v, sid="crash5", card="foo", new_content_hash=disk_hash,
                   action="updated")
    recover(str(v))
    # 二次 recover（journal 已清 → 无事）
    result2 = recover(str(v))
    assert result2["recovered"] == []
    assert result2["suspect"] == []
    m = load_manifest(vault_root=str(v))
    assert m["foo"]["content_hash"] == disk_hash   # 仍一致


def test_recover_created_no_suspect_when_staging_cleaned(tmp_path):
    """F7 幂等修正：created 卡 staging 已被上次 recover 删 + journal 未清 → 重跑不报 SUSPECT。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    # 模拟首次 recover 删了 created staging 后崩在清 journal 前：staging 无、wiki 无、manifest 无、journal 还在
    _write_journal(v, sid="crash6", card="ghost", new_content_hash="abc",
                   action="created")
    _write_manifest(v, {})
    result = recover(str(v))
    assert result["suspect"] == []           # created 不在磁盘 = ROLLBACK，不误报 SUSPECT
    m = load_manifest(vault_root=str(v))
    assert "ghost" not in m                  # manifest 不建条目
    assert _journal_line_count(v, "crash6") == 0


def test_recover_updated_rescue_from_staging(tmp_path):
    """F7 选项 A：updated 卡旧版被外部删 + staging 新版在 → RECOVER 落盘救数据 + manifest=new。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_staging_card(v, "foo")            # staging 新版（updated 的 agent 重写产物）
    staging_h = _staging_hash(v, "foo")
    _write_manifest(v, {                      # wiki 无 foo.md（旧卡被外部删）+ manifest 记 baseline
        "foo": {"type": "concept", "origin": "manual", "raw_hashes": {},
                "content_hash": "old_baseline", "adapter_version": {},
                "last_session": "", "updated": "2026-07-13"},
    })
    _write_journal(v, sid="crash7", card="foo", new_content_hash=staging_h,
                   action="updated")
    result = recover(str(v))
    # 救数据：staging 落盘到 wiki
    assert (v / "wiki" / "concepts" / "foo.md").exists()
    assert compute_file_hash(v/"wiki"/"concepts"/"foo.md") == staging_h
    m = load_manifest(vault_root=str(v))
    assert m["foo"]["content_hash"] == staging_h   # manifest 收敛到 new（=磁盘）
    assert not (v / ".staging" / "foo.md").exists()
    assert _journal_line_count(v, "crash7") == 0


def test_recover_no_residue_noop(tmp_path):
    """F7：无 journal 残留 + 无 staging → 无事（rc=0）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    result = recover(str(v))
    assert result["recovered"] == []
    assert result["suspect"] == []


def test_cli_recover_routes(tmp_path, monkeypatch):
    """F7：--recover 路由 → rc=0（无残留时）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    assert compile.main(["--recover", str(v)]) == 0


def test_rename_replaces_links_and_skips_old(tmp_path):
    """BL-13：rename 端到端——old 卡含 [[old]] 自引用 + 他卡引用 [[old]]，改名后：
    new 卡 body 自引用替换为 [[new]]、aliases 含 old、他卡引用替换、old 卡删除、manifest 迁移。
    锁 rename 功能防回归（BL-13 skip 无独立可观测行为，此测验证整体正确性）。"""
    v = tmp_path / "vault"
    (v / "wiki" / "concepts").mkdir(parents=True)
    # old 卡：body 含 [[old]] 自引用
    old = v / "wiki" / "concepts" / "old.md"
    old.write_text("---\nid: old\ntype: concept\ntitle: Old\naliases: []\n"
                   "tags: [wiki/x]\nstatus: stable\nconfidence: high\n"
                   "created: 2026-07-18\nupdated: 2026-07-18\nhash: \"\"\n---\n"
                   "# Old\n自引用 [[old]]\n", encoding="utf-8")
    # 他卡引用 [[old]]
    other = v / "wiki" / "concepts" / "other.md"
    other.write_text("---\nid: other\ntype: concept\ntitle: Other\naliases: []\n"
                     "tags: [wiki/x]\nstatus: stable\nconfidence: high\n"
                     "created: 2026-07-18\nupdated: 2026-07-18\nhash: \"\"\n---\n"
                     "# Other\n引用 [[old]] 和 [[old|显示]]\n", encoding="utf-8")
    (v / "wiki" / "INDEX.md").write_text("# INDEX\n", encoding="utf-8")
    # manifest 注册 old
    (v / ".compile-manifest.json").write_text(
        json.dumps({"old": {"type": "concept", "content_hash":
            compute_file_hash(old)}}), encoding="utf-8")

    result = compile.rename_card(str(v), "old", "new")

    assert result == {"renamed": ["new"]}
    new = v / "wiki" / "concepts" / "new.md"
    assert new.exists() and not old.exists()              # 新建 + 旧删
    new_text = new.read_text(encoding="utf-8")
    assert "[[new]]" in new_text and "[[old]]" not in new_text   # 自引用替换
    assert "old" in compile.parse_card(str(new))[0]["aliases"]   # 旧 slug 入 aliases
    other_text = other.read_text(encoding="utf-8")
    assert "[[new]]" in other_text and "[[new|显示]]" in other_text  # 他卡引用替换（保留 display）
    assert "[[old]]" not in other_text
    man = compile.load_manifest(vault_root=str(v))
    assert "new" in man and "old" not in man             # manifest 迁移


def test_recover_registers_raw_hashes(tmp_path):
    """BL-11：recover created 注册块须推导 raw_hashes（与 commit_session 同口径），
    不再恒 {}。raw 存在 → {规范路径: hash}；raw 缺 → {}。"""
    v = tmp_path / "vault"
    (v / "wiki" / "concepts").mkdir(parents=True)
    (v / ".session").mkdir(parents=True)
    (v / "wiki" / "INDEX.md").write_text("# INDEX\n", encoding="utf-8")

    # raw 文件存在
    raw_rel = "raw/web/r1.md"
    raw_path = v / raw_rel.replace("/", os.sep)
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_text("# raw\n正文", encoding="utf-8")

    # created 卡：已落盘（FORWARD 分支：actual_hash == new_hash）
    slug = "newcard"
    card = v / "wiki" / "concepts" / f"{slug}.md"
    # T1：recover raw_hashes 从卡 frontmatter `sources` 派生 → 卡须带 sources（与 journal raw 对齐），
    # 否则 rec_raw_hashes={} → 断言 fail。
    card.write_text(f"---\nid: newcard\ntype: concept\nsources: [\"{raw_rel}\"]\n---\n# new\n",
                    encoding="utf-8")
    card_hash = compute_file_hash(card)

    # journal：created + raw（用反斜杠写，验证 helper 规范化）
    (v / ".session" / "s1.jsonl").write_text(
        json.dumps({"card": slug, "action": "created",
                    "baseline_content_hash": None, "new_content_hash": card_hash,
                    "raw": raw_rel.replace("/", "\\"), "tokens": 100, "model": "haiku"}) + "\n",
        encoding="utf-8")
    # manifest 无 newcard 条目（created，待注册）
    (v / ".compile-manifest.json").write_text("{}", encoding="utf-8")

    compile.recover(str(v))
    man = compile.load_manifest(v)
    # raw_hashes 推导：key 规范化（\→/）
    assert man[slug]["raw_hashes"] == {raw_rel: compute_file_hash(raw_path)}
    # BL-16：origin 也规范化（与 raw_hashes key 口径对齐；commit_session L1050 已规范，recover 注册块对齐）
    assert man[slug]["origin"] == raw_rel


def test_recover_raw_hashes_empty_when_raw_missing(tmp_path):
    """BL-11：raw 路径文件不存在 → raw_hashes == {}。"""
    v = tmp_path / "vault"
    (v / "wiki" / "concepts").mkdir(parents=True)
    (v / ".session").mkdir(parents=True)
    (v / "wiki" / "INDEX.md").write_text("# INDEX\n", encoding="utf-8")
    slug = "newcard2"
    card = v / "wiki" / "concepts" / f"{slug}.md"
    card.write_text("---\nid: newcard2\ntype: concept\n---\n# n\n", encoding="utf-8")
    (v / ".session" / "s2.jsonl").write_text(
        json.dumps({"card": slug, "action": "created", "baseline_content_hash": None,
                    "new_content_hash": compute_file_hash(card),
                    "raw": "raw/web/gone.md", "tokens": 50, "model": "haiku"}) + "\n",
        encoding="utf-8")
    (v / ".compile-manifest.json").write_text("{}", encoding="utf-8")
    compile.recover(str(v))
    assert compile.load_manifest(v)[slug]["raw_hashes"] == {}


def test_compute_protocol_version_deterministic():
    from compile import compute_protocol_version
    v1 = compute_protocol_version()
    v2 = compute_protocol_version()
    assert v1 == v2 and len(v1) == 64  # sha256 hex


def test_compute_protocol_version_normalizes_crlf(tmp_path, monkeypatch):
    """protocol_version 行尾归一（CRLF wt == LF wt），跨平台不受 git autocrlf 漂移影响。
    protocol_version 是协议内容指纹，行尾归一；BL-26 后 content_hash 也归一，两者口径一致。"""
    import compile
    proto = tmp_path / "protocol"
    proto.mkdir()
    ag = "# AGENTS\nline1\nline2\n"
    sc = "# SCHEMA\nx\ny\n"
    (proto / "AGENTS.md").write_bytes(ag.encode())
    (proto / "SCHEMA.md").write_bytes(sc.encode())
    monkeypatch.setattr(compile, "PROTOCOL_DIR", proto)
    v_lf = compile.compute_protocol_version()
    # 同内容改 CRLF 行尾
    (proto / "AGENTS.md").write_bytes(ag.replace("\n", "\r\n").encode())
    (proto / "SCHEMA.md").write_bytes(sc.replace("\n", "\r\n").encode())
    v_crlf = compile.compute_protocol_version()
    assert v_lf == v_crlf  # normalize 后行尾不影响指纹


def test_commit_writes_protocol_version(tmp_path, monkeypatch):
    import compile
    # 造 vault + journal + staging 卡
    root = tmp_path
    (root / ".session").mkdir()
    (root / ".staging").mkdir()
    (root / "wiki" / "concepts").mkdir(parents=True)
    (root / "raw" / "web").mkdir(parents=True)
    (root / "raw" / "web" / "a.md").write_text("src", encoding="utf-8")
    card = "---\nid: a\ntype: concept\ntitle: A\nsummary: sum\naliases: []\n" \
           "tags: [wiki/x]\nstatus: draft\nconfidence: medium\n" \
           "created: 2026-07-18\nupdated: 2026-07-18\nhash: h\n---\n# A\nbody [[b]]\n"
    staging = root / ".staging" / "a.md"
    staging.write_text(card, encoding="utf-8")
    chash = compile.compute_file_hash(staging)
    (root / ".session" / "s1.jsonl").write_text(
        json.dumps({"card": "a", "action": "created",
                    "baseline_content_hash": None, "new_content_hash": chash,
                    "raw": "raw/web/a.md", "tokens": 100, "model": "m"}) + "\n",
        encoding="utf-8")
    result = compile.commit_session("s1", str(root))
    assert "a" in result["committed"]
    man = compile.load_manifest(root)
    assert man["a"]["protocol_version"] == compile.compute_protocol_version()


def test_sync_writes_protocol_version(tmp_path):
    import compile
    root = tmp_path
    (root / "wiki" / "concepts").mkdir(parents=True)
    (root / "wiki" / "concepts" / "m.md").write_text(
        "---\nid: m\ntype: concept\ntitle: M\nsummary: s\naliases: []\n"
        "tags: [wiki/x]\nstatus: draft\nconfidence: medium\n"
        "created: 2026-07-18\nupdated: 2026-07-18\nhash: h\n---\n# M\nbody\n",
        encoding="utf-8")
    new = compile.sync_manifest(str(root))
    assert "m" in new
    man = compile.load_manifest(root)
    assert man["m"]["protocol_version"] == compile.compute_protocol_version()


def test_config_partial_override_uses_defaults(tmp_path):
    """vault/config 残缺 → 缺键回落 DEFAULTS。"""
    import compile
    root = tmp_path
    (root / "config").write_text("model: my-model\n", encoding="utf-8")  # 仅 model，无 batch_limit
    cfg = compile._load_config(str(root))
    assert cfg["model"] == "my-model"            # override
    assert cfg["compile_batch_limit"] == 10      # DEFAULT（残缺回落）
    assert cfg["stale_days_default"] == 90       # DEFAULT


def test_config_override_wins(tmp_path):
    """vault/config 显式值胜过 DEFAULTS。"""
    import compile
    root = tmp_path
    (root / "config").write_text("compile_batch_limit: 5\n", encoding="utf-8")
    cfg = compile._load_config(str(root))
    assert cfg["compile_batch_limit"] == 5


def test_bootstrap_creates_skeleton(tmp_path):
    import compile
    new_vault = tmp_path / "newvault"
    result = compile.bootstrap_vault(str(new_vault))
    assert result == {"bootstrapped": str(new_vault)}
    # raw 6 目录（SCHEMA §2.5；_BOOTSTRAP_RAW_TYPES 单一源）
    for t in compile._BOOTSTRAP_RAW_TYPES:
        assert (new_vault / "raw" / t).is_dir()
    # wiki 8 目录 + 空 INDEX/log
    for d in ("concepts", "entities", "sources", "topics", "comparisons",
              "howtos", "decisions", "queries"):
        assert (new_vault / "wiki" / d).is_dir()
    assert (new_vault / "wiki" / "INDEX.md").exists()
    assert (new_vault / "wiki" / "log.md").exists()
    # manifest 空 + 当前 protocol_version 元数据（{} 无条目，protocol_stale 不报）
    assert compile.load_manifest(str(new_vault)) == {}
    # config 来自 templates seed
    assert (new_vault / "config").exists()
    # .gitignore 含瞬态
    gi = (new_vault / ".gitignore").read_text(encoding="utf-8")
    assert ".session/" in gi and ".staging/" in gi and ".ingest-in/" in gi and ".cache/" in gi
    # git init
    assert (new_vault / ".git").is_dir()


def test_migrate_protocol_version_backfills(tmp_path):
    """既有 manifest 条目无 protocol_version → 迁移补当前。"""
    import compile
    root = tmp_path
    (root / "wiki" / "concepts").mkdir(parents=True)
    (root / "wiki" / "concepts" / "a.md").write_text(
        "---\nid: a\ntype: concept\ntitle: A\nsummary: s\naliases: []\n"
        "tags: [wiki/x]\nstatus: stable\nconfidence: high\n"
        "created: 2026-07-18\nupdated: 2026-07-18\nhash: h\n---\n# A\nbody\n",
        encoding="utf-8")
    compile._write_manifest(root, {"a": {"type": "concept", "content_hash": "x"}})  # 无 protocol_version
    result = compile.migrate_protocol_version(str(root))
    assert result == {"migrated": ["a"]}
    man = compile.load_manifest(root)
    assert man["a"]["protocol_version"] == compile.compute_protocol_version()
    # 幂等：再跑无变更
    assert compile.migrate_protocol_version(str(root)) == {"migrated": []}


def test_migrate_protocol_version_force_refreshes_stale(tmp_path):
    """force=True 刷新落后 protocol_version 到当前（不只补缺；协议变更后确认对齐）。"""
    import compile
    root = tmp_path
    (root / "wiki" / "concepts").mkdir(parents=True)
    (root / "wiki" / "concepts" / "a.md").write_text(
        "---\nid: a\ntype: concept\ntitle: A\nsummary: s\naliases: []\n"
        "tags: [wiki/x]\nstatus: stable\nconfidence: high\n"
        "created: 2026-07-18\nupdated: 2026-07-18\nhash: h\n---\n# A\nbody\n",
        encoding="utf-8")
    current = compile.compute_protocol_version()
    # 已有 protocol_version 但落后（旧值）
    compile._write_manifest(root, {"a": {"type": "concept", "protocol_version": "oldstalevalue"}})
    # force=False（默认）不刷新已有落后卡（幂等补缺）
    assert compile.migrate_protocol_version(str(root)) == {"migrated": []}
    man = compile.load_manifest(root)
    assert man["a"]["protocol_version"] == "oldstalevalue"  # 未刷新
    # force=True 刷新落后到当前
    result = compile.migrate_protocol_version(str(root), force=True)
    assert result == {"migrated": ["a"]}
    man = compile.load_manifest(root)
    assert man["a"]["protocol_version"] == current
    # force 幂等：再跑（已对齐）无变更
    assert compile.migrate_protocol_version(str(root), force=True) == {"migrated": []}


def test_derive_sources_fields_three_branches(tmp_path):
    """BL-36①③：_derive_sources_fields 三分支——
    sources 非空：origin=sources[0]、raw_hashes 各源、av=各存在源 type 映射；
    sources 空 + fallback_raw 存在：origin=fallback_raw、raw_hashes={}、av=该 raw_type 映射；
    sources 空 + 无 fallback：manual / {} / {}。"""
    import compile
    root = _setup_minimal_vault(tmp_path)
    _, a_rel = _write_raw(root, "web", "a", "raw A\n")
    _, b_rel = _write_raw(root, "web", "b", "raw B\n")
    ha = compute_file_hash(root / a_rel)
    av_web = compute_adapter_version(PROTOCOL_DIR / "adapters", "web")
    # 分支1：sources 非空（多源）
    origin, raw_hashes, av = compile._derive_sources_fields(
        str(root), [a_rel, b_rel])
    assert origin == a_rel
    assert raw_hashes == {a_rel: ha, b_rel: compute_file_hash(root / b_rel)}
    assert av == {"web": av_web}
    # 分支2：sources 空 + fallback_raw 存在
    origin, raw_hashes, av = compile._derive_sources_fields(
        str(root), [], fallback_raw=a_rel)
    assert origin == a_rel
    assert raw_hashes == {}
    assert av == {"web": av_web}
    # 分支3：sources 空 + fallback_raw 不存在
    origin, raw_hashes, av = compile._derive_sources_fields(
        str(root), [], fallback_raw="raw/web/missing.md")
    assert origin == "manual"
    assert raw_hashes == {}
    assert av == {}
    # 分支4：sources 空 + 无 fallback
    origin, raw_hashes, av = compile._derive_sources_fields(str(root), [])
    assert origin == "manual" and raw_hashes == {} and av == {}


def test_derive_sources_fields_topic_always_manual(tmp_path):
    """BL-38：card_type=="topic" → 永远 manual（topic 必纯派生，SCHEMA §6.4 枢纽页机械
    regen 无 raw 锚定），无论 sources / fallback_raw 传什么——短路在 sources 判断之前。"""
    import compile
    root = _setup_minimal_vault(tmp_path)
    _, a_rel = _write_raw(root, "web", "a", "raw A\n")
    # topic + 有 sources + 有 fallback → 仍 manual（短路优先于 sources 分支）
    origin, raw_hashes, av = compile._derive_sources_fields(
        str(root), [a_rel], fallback_raw=a_rel, card_type="topic")
    assert origin == "manual" and raw_hashes == {} and av == {}
    # topic + 无 sources + 有 fallback → manual（BL-38 现场：修复前此处误派生为 raw path）
    origin, raw_hashes, av = compile._derive_sources_fields(
        str(root), [], fallback_raw=a_rel, card_type="topic")
    assert origin == "manual" and raw_hashes == {} and av == {}
    # topic + 无 sources + 无 fallback → manual
    origin, raw_hashes, av = compile._derive_sources_fields(
        str(root), [], card_type="topic")
    assert origin == "manual" and raw_hashes == {} and av == {}


def test_derive_sources_fields_multi_type_map(tmp_path):
    """BL-60：多源跨 type → av 为各存在源 type 的映射（同 type 共一项、不存在源不进映射）。"""
    v = tmp_path / "v"
    (v / "raw" / "web").mkdir(parents=True)
    (v / "raw" / "doc").mkdir(parents=True)
    (v / "raw" / "web" / "a.md").write_text("a", encoding="utf-8")
    (v / "raw" / "web" / "b.md").write_text("b", encoding="utf-8")
    (v / "raw" / "doc" / "c.md").write_text("c", encoding="utf-8")
    srcs = ["raw/web/a.md", "raw/doc/c.md", "raw/web/b.md", "raw/doc/ghost.md"]
    origin, hashes, av = compile._derive_sources_fields(v, srcs)
    av_web = compile.compute_adapter_version(compile.PROTOCOL_DIR / "adapters", "web")
    av_doc = compile.compute_adapter_version(compile.PROTOCOL_DIR / "adapters", "doc")
    assert origin == "raw/web/a.md"
    assert set(hashes) == {"raw/web/a.md", "raw/doc/c.md", "raw/web/b.md"}  # ghost 不记
    assert av == {"web": av_web, "doc": av_doc}


def test_derive_sources_fields_single_source_map(tmp_path):
    v = tmp_path / "v"
    (v / "raw" / "web").mkdir(parents=True)
    (v / "raw" / "web" / "a.md").write_text("a", encoding="utf-8")
    _, _, av = compile._derive_sources_fields(v, ["raw/web/a.md"])
    assert av == {"web": compile.compute_adapter_version(compile.PROTOCOL_DIR / "adapters", "web")}


def test_derive_sources_fields_fallback_raw_map(tmp_path):
    """sources 空 + fallback_raw 存在 → 单 type 映射、raw_hashes={}。"""
    v = tmp_path / "v"
    (v / "raw" / "doc").mkdir(parents=True)
    (v / "raw" / "doc" / "x.md").write_text("x", encoding="utf-8")
    origin, hashes, av = compile._derive_sources_fields(v, [], fallback_raw="raw/doc/x.md")
    assert origin == "raw/doc/x.md"
    assert hashes == {}
    assert av == {"doc": compile.compute_adapter_version(compile.PROTOCOL_DIR / "adapters", "doc")}


def test_derive_sources_fields_entity_short_circuit_empty_map(tmp_path):
    """entity/topic 短路 → ("manual", {}, {})——av 空 dict 非 str。"""
    assert compile._derive_sources_fields(tmp_path, ["raw/web/a.md"], card_type="entity") \
        == ("manual", {}, {})


def test_plan_old_str_av_selfheals_to_compile(tmp_path):
    """旧单值 str av（即便是现值）→ plan 匹配的 isinstance 门恒不匹配 → to_compile
    （commit 重写为映射即自愈）。旧代码 str==str 匹配 → skipped → 本测 RED。"""
    root = _setup_minimal_vault(tmp_path)
    (root / "adapters" / "web.md").parent.mkdir(parents=True, exist_ok=True)
    (root / "adapters" / "web.md").write_text("adapter v1\n", encoding="utf-8")
    _, raw_rel = _write_raw(root, "web", "foo", "raw body\n")
    h = compute_file_hash(root / raw_rel)
    av = compute_adapter_version(root / "adapters", "web")  # 旧单值格式（str）
    _write_card(root, "concepts", "foo",
                f"id: foo\ntype: concept\naliases: []\nhash: {h}", "# foo\n")
    _write_manifest(root, {
        "foo": {"type": "concept", "origin": raw_rel,
                "raw_hashes": {raw_rel: h}, "content_hash": "x",
                "adapter_version": av, "last_session": "", "updated": "2026-09-12"},
    })
    result = plan_compile(root, adapters_dir=str(root / "adapters"))
    assert raw_rel in result["to_compile"]  # raw 字节与 hash 均未变，仅 av 旧格式 → 仍列待编
    assert result["skipped"] == []


def test_plan_cross_type_card_vouches_each_type(tmp_path):
    """跨 type 多源卡（av 映射全记现值）为其锚定的每个 type 的 raw 正确 vouch → 双 skipped。
    旧代码 dict != str 恒不匹配 → 双 to_compile → 本测 RED。"""
    root = _setup_minimal_vault(tmp_path)
    (root / "adapters").mkdir(parents=True, exist_ok=True)
    (root / "adapters" / "web.md").write_text("adapter web\n", encoding="utf-8")
    (root / "adapters" / "doc.md").write_text("adapter doc\n", encoding="utf-8")
    (root / "raw" / "doc").mkdir(parents=True, exist_ok=True)   # _setup_minimal_vault 无 doc 型目录
    _, w_rel = _write_raw(root, "web", "w1", "w\n")
    _, d_rel = _write_raw(root, "doc", "d1", "d\n")
    hw, hd = compute_file_hash(root / w_rel), compute_file_hash(root / d_rel)
    av = {"web": compute_adapter_version(root / "adapters", "web"),
          "doc": compute_adapter_version(root / "adapters", "doc")}
    _write_card(root, "concepts", "c1", "id: c1\ntype: concept\naliases: []", "# c1\n")
    _write_manifest(root, {
        "c1": {"type": "concept", "origin": w_rel,
               "raw_hashes": {w_rel: hw, d_rel: hd}, "content_hash": "x",
               "adapter_version": av, "last_session": "", "updated": "2026-09-12"},
    })
    result = plan_compile(root, adapters_dir=str(root / "adapters"))
    assert set(result["skipped"]) >= {w_rel, d_rel}
    assert result["to_compile"] == []


def test_rederive_raw_hashes(tmp_path):
    """T3：rederive_raw_hashes 按 wiki 卡 frontmatter sources 重算 manifest
    raw_hashes/origin/adapter_version（与 sync/commit 口径一致），修复历史漏记。

    - 多源 source 卡漏记（raw_hashes={} + origin=manual）→ 补全为多源全记 + origin 主源 + av。
    - manual 卡（无 sources）→ 不变（raw_hashes={} / origin=manual），不计入 changed。
    - 不动 content_hash / protocol_version（rederive 只动 raw_hashes/origin/adapter_version 三字段）。"""
    root = _setup_minimal_vault(tmp_path)
    _, a_rel = _write_raw(root, "web", "a", "raw A\n")
    _, b_rel = _write_raw(root, "web", "b", "raw B\n")
    ha = compute_file_hash(root / a_rel)
    hb = compute_file_hash(root / b_rel)
    av_web = compute_adapter_version(PROTOCOL_DIR / "adapters", "web")
    # source 卡（多源）+ manual 卡
    _write_card(root, "sources", "src1",
                f'id: src1\ntype: source\ntitle: S\n'
                f'sources: ["{a_rel}", "{b_rel}"]\nhash: ""',
                "# S\n")
    _write_card(root, "concepts", "man1",
                'id: man1\ntype: concept\naliases: []\nupdated: 2026-07-13\nhash: ""',
                "# M\n")
    # manifest 故意漏记：src1 raw_hashes={} + origin=manual（旧单源口径遗留）；
    # man1 已正确（manual）。钉死 content_hash/pv 快照验证 rederive 不动这两字段。
    src1_ch = compute_file_hash(root / "wiki" / "sources" / "src1.md")
    man1_ch = compute_file_hash(root / "wiki" / "concepts" / "man1.md")
    pv = compile.compute_protocol_version()
    _write_manifest(root, {
        "src1": {"type": "source", "origin": "manual", "raw_hashes": {},
                 "content_hash": src1_ch, "adapter_version": {},
                 "protocol_version": pv, "last_session": "s1", "updated": "2026-07-13"},
        "man1": {"type": "concept", "origin": "manual", "raw_hashes": {},
                 "content_hash": man1_ch, "adapter_version": {},
                 "protocol_version": pv, "last_session": "", "updated": "2026-07-13"},
    })
    result = compile.rederive_raw_hashes(str(root))
    assert result == {"rederived": ["src1"]}                     # manual 未变，不计入
    m = load_manifest(root)
    # src1 补全：多源全记 + origin 主源 + adapter_version
    assert m["src1"]["raw_hashes"] == {a_rel: ha, b_rel: hb}
    assert m["src1"]["origin"] == a_rel
    assert m["src1"]["adapter_version"] == {"web": av_web}
    # man1 不变（manual 卡 rederive 后仍空 / manual）
    assert m["man1"]["raw_hashes"] == {}
    assert m["man1"]["origin"] == "manual"
    assert m["man1"]["adapter_version"] == {}
    # 不动 content_hash / protocol_version / last_session
    assert m["src1"]["content_hash"] == src1_ch
    assert m["src1"]["protocol_version"] == pv
    assert m["src1"]["last_session"] == "s1"
    assert m["man1"]["content_hash"] == man1_ch
    # 幂等：再跑无变更
    assert compile.rederive_raw_hashes(str(root)) == {"rederived": []}


def test_commit_then_rederive_is_noop(tmp_path):
    """commit 已按 frontmatter sources 写多源 raw_hashes → rederive 不应变
    （commit 与 rederive 派生口径一致；抓 origin/av 副线分歧回归）。"""
    import compile
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    (v / "raw" / "web" / "a.md").write_text("raw A\n", encoding="utf-8")
    (v / "raw" / "web" / "b.md").write_text("raw B\n", encoding="utf-8")
    _write_source_staging(v, "src1", sources=["raw/web/a.md", "raw/web/b.md"], title="T")
    h = _staging_hash(v, "src1")
    _write_journal(v, sid="s1", card="src1", new_content_hash=h,
                   raw="raw/web/a.md", action="created")
    commit_session("s1", str(v))
    m = load_manifest(vault_root=str(v))
    assert m["src1"]["raw_hashes"] == {
        "raw/web/a.md": compute_file_hash(v / "raw" / "web" / "a.md"),
        "raw/web/b.md": compute_file_hash(v / "raw" / "web" / "b.md")}
    assert m["src1"]["origin"] == "raw/web/a.md"   # BL-36①：commit origin == sources[0]
    # commit 写的与 rederive 算的口径一致 → no-op
    assert compile.rederive_raw_hashes(str(v)) == {"rederived": []}


def test_commit_origin_uses_sources_not_journal_raw(tmp_path):
    """BL-36①：commit origin 取 sources[0]，非 journal raw（四入口统一）。
    非规约态 journal raw≠sources[0] → origin=sources[0]（与 sync/rederive 一致）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    (v / "raw" / "web" / "a.md").write_text("raw A\n", encoding="utf-8")   # sources[0]
    (v / "raw" / "web" / "b.md").write_text("raw B\n", encoding="utf-8")   # journal raw（非规约）
    _write_source_staging(v, "src1", sources=["raw/web/a.md"], title="T")
    h = _staging_hash(v, "src1")
    _write_journal(v, sid="s1", card="src1", new_content_hash=h,
                   raw="raw/web/b.md", action="created")   # journal raw=b ≠ sources[0]=a
    commit_session("s1", str(v))
    m = load_manifest(vault_root=str(v))
    assert m["src1"]["origin"] == "raw/web/a.md"   # sources[0]，非 journal raw b
    assert m["src1"]["raw_hashes"] == {"raw/web/a.md": compute_file_hash(v / "raw" / "web" / "a.md")}


def test_commit_topic_origin_manual_even_with_journal_raw(tmp_path):
    """BL-38 回归：topic 卡 journal 填 raw → commit 后 manifest origin=manual
    （修复前 fallback_raw 命中 → origin 误设 raw path，BL-37 验收现场）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    (v / "raw" / "web" / "a.md").write_text("raw A\n", encoding="utf-8")
    _write_staging_card(v, "t1", type="topic", title="T")          # topic 卡无 sources
    h = _staging_hash(v, "t1")
    _write_journal(v, sid="s1", card="t1", new_content_hash=h,
                   raw="raw/web/a.md", action="created")           # journal 填 raw（现场）
    commit_session("s1", str(v))
    m = load_manifest(vault_root=str(v))
    assert m["t1"]["origin"] == "manual"          # 非 raw/web/a.md
    assert m["t1"]["raw_hashes"] == {}
    assert m["t1"]["adapter_version"] == {}


def test_recover_topic_origin_manual(tmp_path):
    """BL-38：recover topic 卡（journal 填 raw）→ origin=manual（recover 与 commit 同病同治，
    修复前 recover fallback_raw 亦误派生）。构造套 test_recover_derives_multi_source_raw_hashes。"""
    root = _setup_minimal_vault(tmp_path)
    _, a_rel = _write_raw(root, "web", "a", "raw A\n")
    slug = "t1"
    _write_card(root, "topics", slug,
                f'id: {slug}\ntype: topic\ntitle: T\nhash: ""', "# T\n")
    card_hash = compute_file_hash(root / "wiki" / "topics" / f"{slug}.md")
    _write_manifest(root, {})
    _write_journal(root, sid="rec1", card=slug, new_content_hash=card_hash,
                   raw=a_rel, action="created")
    recover(str(root))
    m = load_manifest(root)
    assert m[slug]["origin"] == "manual"          # 非 a_rel
    assert m[slug]["raw_hashes"] == {}
    assert m[slug]["adapter_version"] == {}


def test_commit_concept_fallback_still_works(tmp_path):
    """BL-38 防回归：concept 卡 sources 空 + journal raw → origin=raw path（fallback 兜底
    保留）。concept 无「必然纯派生」type 保证，可能合法漏 sources，fallback 仍必要——
    证明 topic 短路只命中 topic，未误伤 concept。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    (v / "raw" / "web" / "a.md").write_text("raw A\n", encoding="utf-8")
    _write_staging_card(v, "c1", type="concept", title="C")        # concept 无 sources
    h = _staging_hash(v, "c1")
    _write_journal(v, sid="s1", card="c1", new_content_hash=h,
                   raw="raw/web/a.md", action="created")
    commit_session("s1", str(v))
    m = load_manifest(vault_root=str(v))
    assert m["c1"]["origin"] == "raw/web/a.md"     # fallback 兜底仍工作（非 manual）


def test_rederive_topic_idempotent(tmp_path):
    """BL-38：topic 卡 origin=manual → rederive 无变化。注：rederive 入口不传 fallback_raw
    （topic 无 sources 本就 manual），接线前后均 pass；此测锁定 rederive(topic)→manual 合约
    + 覆盖 rederive 接线点（L1521）被调用。"""
    import compile
    root = _setup_minimal_vault(tmp_path)
    _, a_rel = _write_raw(root, "web", "a", "raw A\n")
    slug = "t1"
    _write_card(root, "topics", slug,
                f'id: {slug}\ntype: topic\ntitle: T\nhash: ""', "# T\n")
    card_hash = compute_file_hash(root / "wiki" / "topics" / f"{slug}.md")
    _write_manifest(root, {"t1": {"type": "topic", "origin": "manual",
                                  "raw_hashes": {}, "content_hash": card_hash,
                                  "adapter_version": {}, "protocol_version": "x",
                                  "last_session": "", "updated": ""}})
    assert compile.rederive_raw_hashes(str(root)) == {"rederived": []}


def test_load_config_parses_domain_overrides_block(tmp_path):
    """BL-17：_load_config 解析 domain_overrides block → dict（非 "" 覆盖 DEFAULTS）。
    compile 旧 _load_config 单行 regex 把 `domain_overrides:` 解析成 ""，覆盖 DEFAULTS {}，
    违反「残缺键回落默认」意图。抽共享 _parse_config_text helper（lint 正确 block 解析）后归正。"""
    import compile
    root = tmp_path
    (root / "config").write_text(
        "compile_batch_limit: 5\nstale_days_default: 30\n"
        'domain_overrides:\n  "wiki/ai/*": 60\n  "wiki/math/*": 365\n',
        encoding="utf-8")
    cfg = compile._load_config(str(root))
    assert cfg["compile_batch_limit"] == 5
    assert cfg["stale_days_default"] == 30
    assert cfg["domain_overrides"] == {"wiki/ai/*": 60, "wiki/math/*": 365}  # dict，非 ""


def test_doc_adapter_version_nonblank():
    """doc.md 契约桩存在 → compute_adapter_version('doc') 返回非空 sha256。
    钉死 doc raw type 的 adapter 桩不被误删（本 task 建文件）。"""
    import compile
    av = compile.compute_adapter_version(".claude/skills/llm-wiki/protocol/adapters", "doc")
    assert av != "", "adapters/doc.md 缺失或为空（doc raw type 无 adapter 桩）"


def test_adapter_version_changes_with_content(tmp_path):
    """adapters/<type>.md 内容变 → compute_adapter_version 变（adapter 文件驱动契约，spec §4.3）。"""
    import compile
    ad = tmp_path / "adapters"; ad.mkdir()
    (ad / "web.md").write_text("# v1\n内容一", encoding="utf-8")
    v1 = compile.compute_adapter_version(str(ad), "web")
    (ad / "web.md").write_text("# v1\n内容二（改）", encoding="utf-8")
    v2 = compile.compute_adapter_version(str(ad), "web")
    assert v1 != "", "adapter_version 不应为空"
    assert v1 != v2, "web.md 内容变了，adapter_version 应变"


def test_compute_file_hash_normalizes_crlf_lf(tmp_path):
    """BL-26: CRLF 与 LF 同内容 → 同 hash（归一化行尾，免疫 Windows 漂移）。"""
    lf = tmp_path / "lf.md"
    lf.write_bytes(b"# title\nbody line\n")
    crlf = tmp_path / "crlf.md"
    crlf.write_bytes(b"# title\r\nbody line\r\n")
    assert compute_file_hash(lf) == compute_file_hash(crlf)


def test_compute_file_hash_content_change_detected(tmp_path):
    """BL-26: 真实内容变化 → hash 变（归一不掩盖真变化）。"""
    a = tmp_path / "a.md"; a.write_bytes(b"# title\n")
    b = tmp_path / "b.md"; b.write_bytes(b"# different\n")
    assert compute_file_hash(a) != compute_file_hash(b)


# ============================================================================
# BL-32 — source 卡 ## 原文 段机械注入（raw↔wiki 可点追溯，spec 2026-07-27 §3.1）
# compile commit_session 对 type=source 卡据 frontmatter sources 在正文末尾注入
# `## 原文` 段（markdown link 指向 raw，Obsidian 阅读视图可点跳原文；spec §7.1 compile 机械注入）。
# ============================================================================

def _write_source_staging(root, slug, sources, title="T", body="# T\n\n正文。\n",
                          updated="2026-07-27"):
    """写带 sources 的 source 型 staging 卡（_write_staging_card 不带 sources 参数，故单独建）。"""
    p = root / ".staging" / f"{slug}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    src_yaml = ", ".join(f'"{s}"' for s in sources)
    fm = (f'id: {slug}\ntype: source\ntitle: {title}\nstatus: stable\n'
          f'updated: {updated}\nsources: [{src_yaml}]\nhash: ""')
    p.write_text(f"---\n{fm}\n---\n{body}", encoding="utf-8")
    return p


def test_source_card_gets_raw_links_section(tmp_path):
    """BL-32：source 卡 commit 后正文末尾含 ## 原文 段 + markdown link 指向 raw。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    (v / "raw" / "doc" / "r1").mkdir(parents=True)
    (v / "raw" / "doc" / "r1" / "index.md").write_text("# 原始文档\n", encoding="utf-8")
    _write_source_staging(v, "src1", sources=["raw/doc/r1/index.md"], title="原始文档摘要")
    h = _staging_hash(v, "src1")
    _write_journal(v, sid="s1", card="src1", new_content_hash=h,
                   raw="raw/doc/r1/index.md", action="created")
    commit_session("s1", str(v))
    card = (v / "wiki" / "sources" / "src1.md").read_text(encoding="utf-8")
    assert "## 原文" in card
    assert "../../raw/doc/r1/index.md" in card          # markdown link 相对 wiki 卡（../../）
    # manifest content_hash == 注入后卡 hash（注入改了正文，hash 须重算）
    m = load_manifest(vault_root=str(v))
    assert m["src1"]["content_hash"] == compute_file_hash(v / "wiki" / "sources" / "src1.md")


def test_source_links_idempotent(tmp_path):
    """BL-32：staging 已含 ## 原文 段（手写/旧版拷来）→ commit 不重复注入。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    (v / "raw" / "doc" / "r1").mkdir(parents=True)
    (v / "raw" / "doc" / "r1" / "index.md").write_text("# 原\n", encoding="utf-8")
    body = "# 摘要\n\n正文。\n\n## 原文\n\n- 📄 [旧链](../../raw/doc/r1/index.md)\n"
    _write_source_staging(v, "src1", sources=["raw/doc/r1/index.md"], body=body)
    h = _staging_hash(v, "src1")
    _write_journal(v, sid="s1", card="src1", new_content_hash=h,
                   raw="raw/doc/r1/index.md", action="created")
    commit_session("s1", str(v))
    card = (v / "wiki" / "sources" / "src1.md").read_text(encoding="utf-8")
    assert card.count("## 原文") == 1                    # 不重复注入


def test_non_source_card_no_injection(tmp_path):
    """BL-32：非 source 卡（concept）不注入 ## 原文 段。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    _write_staging_card(v, "c1", type="concept", title="概念", body="# 概念\n\n定义。\n")
    h = _staging_hash(v, "c1")
    _write_journal(v, sid="s1", card="c1", new_content_hash=h, action="created")
    commit_session("s1", str(v))
    card = (v / "wiki" / "concepts" / "c1.md").read_text(encoding="utf-8")
    assert "## 原文" not in card


def test_source_links_multi_sources(tmp_path):
    """BL-32：多源卡（sources 多值）→ ## 原文 段列多条 markdown link。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    (v / "raw" / "web" / "a.md").write_text("# A\n", encoding="utf-8")  # raw/web 由 _setup 建
    (v / "raw" / "web" / "b.md").write_text("# B\n", encoding="utf-8")
    _write_source_staging(v, "src1", sources=["raw/web/a.md", "raw/web/b.md"])
    h = _staging_hash(v, "src1")
    _write_journal(v, sid="s1", card="src1", new_content_hash=h,
                   raw="raw/web/a.md", action="created")
    commit_session("s1", str(v))
    card = (v / "wiki" / "sources" / "src1.md").read_text(encoding="utf-8")
    assert card.count("- 📄") == 2
    assert "../../raw/web/a.md" in card and "../../raw/web/b.md" in card
    # T1 回归：多源全进 raw_hashes（Gap2 修复核心——修前只 journal raw 主源 a 进 raw_hashes）
    m = load_manifest(vault_root=str(v))
    a_rel, b_rel = "raw/web/a.md", "raw/web/b.md"
    assert m["src1"]["raw_hashes"] == {
        a_rel: compute_file_hash(v / a_rel),
        b_rel: compute_file_hash(v / b_rel),
    }


def test_source_links_byte_preserving(tmp_path):
    """BL-32：CRLF 卡注入后原内容行尾保持（helper 检测原行尾，section 跟随；不翻转）。"""
    v = tmp_path / "vault"; _setup_minimal_vault(v)
    (v / "raw" / "doc" / "r1").mkdir(parents=True)
    (v / "raw" / "doc" / "r1" / "index.md").write_text("# 原\n", encoding="utf-8")
    _write_source_staging(v, "src1", sources=["raw/doc/r1/index.md"], title="摘要")
    sp = v / ".staging" / "src1.md"
    # 规范成 CRLF（先归一 LF 再转 CRLF；防 write_text 平台差异致 \r\r\n 双重）
    sp.write_bytes(sp.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    h = _staging_hash(v, "src1")                              # BL-26 归一口径，CRLF/LF 同 hash
    _write_journal(v, sid="s1", card="src1", new_content_hash=h,
                   raw="raw/doc/r1/index.md", action="created")
    commit_session("s1", str(v))
    card_bytes = (v / "wiki" / "sources" / "src1.md").read_bytes()
    assert b"\r\n" in card_bytes                          # CRLF 保留（未翻成 LF）
    assert "## 原文".encode() in card_bytes
    assert b"\r\r\n" not in card_bytes                    # 无双重污染


# ============================================================================
# T1 多源 raw_hashes 回归——sync / recover 注册块按 frontmatter `sources` 派生
# ============================================================================

def test_sync_registers_source_card_raw_hashes(tmp_path):
    """T1：sync 注册带 sources 的 source 卡 → origin=sources[0] / raw_hashes=derive(sources)
    / adapter_version=主源 raw_type。多源全记（Gap2 修复核心）。

    对照 test_sync_registers_manual_card（manual 卡 origin=manual/raw_hashes={}）——
    本测钉 source 卡分支：有 sources → 三字段按 sources 派生。"""
    root = _setup_minimal_vault(tmp_path)
    _, a_rel = _write_raw(root, "web", "a", "raw A\n")
    _, b_rel = _write_raw(root, "web", "b", "raw B\n")
    ha = compute_file_hash(root / a_rel)
    hb = compute_file_hash(root / b_rel)
    _write_card(root, "sources", "src1",
                f'id: src1\ntype: source\ntitle: Src\n'
                f'sources: ["{a_rel}", "{b_rel}"]\nupdated: 2026-07-13\nhash: ""',
                "# Src\n")
    new_slugs = sync_manifest(root)
    assert "src1" in new_slugs
    m = load_manifest(root)
    entry = m["src1"]
    assert entry["type"] == "source"
    assert entry["origin"] == a_rel                                      # 主源 = sources[0]
    assert entry["raw_hashes"] == {a_rel: ha, b_rel: hb}                 # 多源全记
    assert entry["adapter_version"] == {"web": compute_adapter_version(PROTOCOL_DIR / "adapters", "web")}


def test_recover_derives_multi_source_raw_hashes(tmp_path):
    """T1：recover FORWARD 多源 source 卡 → raw_hashes 全源（读卡 frontmatter sources 派生，
    非 journal 单 raw）。套 test_recover_registers_raw_hashes 构造模式（多源化）。"""
    root = _setup_minimal_vault(tmp_path)
    _, a_rel = _write_raw(root, "web", "a", "raw A\n")
    _, b_rel = _write_raw(root, "web", "b", "raw B\n")
    ha = compute_file_hash(root / a_rel)
    hb = compute_file_hash(root / b_rel)
    # 多源 source 卡已落盘（FORWARD 分支：actual_hash == new_hash）
    slug = "msrc"
    _write_card(root, "sources", slug,
                f'id: {slug}\ntype: source\ntitle: M\n'
                f'sources: ["{a_rel}", "{b_rel}"]\nhash: ""',
                "# M\n")
    card_hash = compute_file_hash(root / "wiki" / "sources" / f"{slug}.md")
    # manifest 缺该卡 + journal created（raw=主源 a，new_content_hash=卡 hash）
    _write_manifest(root, {})
    _write_journal(root, sid="rec1", card=slug, new_content_hash=card_hash,
                   raw=a_rel, action="created")
    recover(str(root))
    m = load_manifest(root)
    assert m[slug]["raw_hashes"] == {a_rel: ha, b_rel: hb}     # 多源全记（非 journal 单 raw）


# ============================================================================
# BL-44② --journal-append（hash 由 engine 算，agent 不手写 jsonl）
# ============================================================================

def test_journal_append_created_baseline_null(tmp_path):
    """created：baseline=null、new=staging 归一 hash、字段全落行。"""
    from compile import journal_append
    root = _setup_minimal_vault(tmp_path)
    _write_staging_card(root, "newcard")            # 既有 helper（L438）
    entry = journal_append(str(root), "s1", "newcard", "created", raw="raw/web/a.md", tokens=42, model="m1")
    lines = (root / ".session" / "s1.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    import json as _j
    row = _j.loads(lines[0])
    assert row["card"] == "newcard" and row["action"] == "created"
    assert row["baseline_content_hash"] is None
    assert row["new_content_hash"] == compute_file_hash(root / ".staging" / "newcard.md")
    assert row["raw"] == "raw/web/a.md" and row["tokens"] == 42 and row["model"] == "m1"


def test_journal_append_updated_baseline_from_manifest(tmp_path):
    """updated：baseline=manifest 现值（写前乐观锁基线）。"""
    from compile import journal_append
    root = _setup_minimal_vault(tmp_path)
    p = _write_card(root, "concepts", "old", "id: old\ntype: concept")
    _write_manifest(root, {"old": {"content_hash": "abc"}})
    _write_staging_card(root, "old")
    entry = journal_append(str(root), "s1", "old", "updated")
    import json as _j
    row = _j.loads((root / ".session" / "s1.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert row["baseline_content_hash"] == "abc"


def test_journal_append_skipped_no_staging_allowed(tmp_path):
    """skipped:conflict：允许无 staging，new=null，baseline=wiki 卡磁盘现值。"""
    from compile import journal_append
    root = _setup_minimal_vault(tmp_path)
    p = _write_card(root, "concepts", "old", "id: old\ntype: concept")
    _write_staging_card(root, "old")                # staging 也清掉
    (root / ".staging" / "old.md").unlink()
    entry = journal_append(str(root), "s1", "old", "skipped:conflict")
    import json as _j
    row = _j.loads((root / ".session" / "s1.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert row["new_content_hash"] is None
    assert row["baseline_content_hash"] == compute_file_hash(p)


def test_journal_append_missing_staging_raises(tmp_path):
    """created/updated 无 staging 卡 → FileNotFoundError（CLI 转 rc=1，堵账实不符）。"""
    from compile import journal_append
    root = _setup_minimal_vault(tmp_path)
    try:
        journal_append(str(root), "s1", "ghost", "created")
        assert False, "应抛 FileNotFoundError"
    except FileNotFoundError:
        pass


def test_journal_append_same_card_multi_line_last_wins(tmp_path):
    """同卡多行（created 后 updated）→ commit 取 last-wins（钉既有行为）。"""
    from compile import journal_append, commit_session
    root = _setup_minimal_vault(tmp_path)
    _write_staging_card(root, "c1")
    journal_append(str(root), "s1", "c1", "created")
    # 改 staging 内容后再 append updated
    sp = root / ".staging" / "c1.md"
    sp.write_text(sp.read_text(encoding="utf-8") + "\n补充。\n", encoding="utf-8")
    journal_append(str(root), "s1", "c1", "updated")
    result = commit_session("s1", str(root))
    assert result["committed"] == ["c1"]
    assert (root / "wiki" / "concepts" / "c1.md").read_text(encoding="utf-8").endswith("补充。\n")


def test_journal_append_cli_routes(tmp_path):
    """CLI：--journal-append 路由 + 参数错误 rc=1。"""
    from compile import main
    root = _setup_minimal_vault(tmp_path)
    _write_staging_card(root, "c1")
    assert main(["--journal-append", "s1", "c1", "created", str(root)]) == 0
    assert main(["--journal-append", "s1", str(root)]) == 1        # 缺 card/action
    assert main(["--journal-append", "s1", "ghost", "created", str(root)]) == 1  # staging 缺失


# ============================================================================
# BL-39 --append-related（关联卡反链追加机械命令）
# ============================================================================

def test_append_related_appends_and_journals(tmp_path):
    from compile import append_related
    root = _setup_minimal_vault(tmp_path)
    p1 = _write_card(root, "concepts", "t1", "id: t1\ntype: concept\nupdated: 2026-08-01", "# t1\n\n## 相关\n- [[x]]\n")
    p2 = _write_card(root, "concepts", "t2", "id: t2\ntype: concept\nupdated: 2026-08-01", "# t2\n")
    man = {s: {"content_hash": compute_file_hash(root / "wiki" / "concepts" / f"{s}.md")}
           for s in ("t1", "t2")}
    _write_manifest(root, man)
    res = append_related(str(root), "s1", "newcard", ["t1", "t2"])
    assert res["appended"] == ["t1", "t2"]
    # t1：已有 ## 相关 节 → 节尾追加
    t1 = (root / ".staging" / "t1.md").read_text(encoding="utf-8")
    assert "## 相关\n- [[x]]\n- [[newcard]]" in t1
    # t2：无节 → 文末建节
    t2 = (root / ".staging" / "t2.md").read_text(encoding="utf-8")
    assert t2.rstrip().endswith("## 相关\n- [[newcard]]")
    # journal 两行 updated、baseline=manifest、new=staging hash
    import json as _j
    rows = [_j.loads(l) for l in (root / ".session" / "s1.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [r["action"] for r in rows] == ["updated", "updated"]
    assert rows[0]["baseline_content_hash"] == man["t1"]["content_hash"]
    assert rows[0]["new_content_hash"] == compute_file_hash(root / ".staging" / "t1.md")
    assert rows[0]["model"] == "engine" and rows[0]["tokens"] == 0 and rows[0]["raw"] == ""

def test_append_related_idempotent_no_journal(tmp_path):
    """正文已含 [[link]] → 跳过且不写 journal 行。"""
    from compile import append_related
    root = _setup_minimal_vault(tmp_path)
    _write_card(root, "concepts", "t1", "id: t1\ntype: concept", "# t1\n\n## 相关\n- [[newcard]]\n")
    h = compute_file_hash(root / "wiki" / "concepts" / "t1.md")
    _write_manifest(root, {"t1": {"content_hash": h}})
    res = append_related(str(root), "s1", "newcard", ["t1"])
    assert res["skipped_idempotent"] == ["t1"] and res["appended"] == []
    assert not (root / ".session" / "s1.jsonl").exists()

def test_append_related_idempotent_pipe_variant(tmp_path):
    """final review I-1：正文已含 [[link|别名]] / [[link#锚点]]（pipe/锚点变体）→ 同判幂等跳过，
    不写 journal、不落 staging（防语义重复链接）。"""
    from compile import append_related
    root = _setup_minimal_vault(tmp_path)
    _write_card(root, "concepts", "t1", "id: t1\ntype: concept", "# t1\n\n## 相关\n- [[newcard|别名]]\n")
    _write_card(root, "concepts", "t2", "id: t2\ntype: concept", "# t2\n\n见 [[newcard#sec]]。\n")
    man = {s: {"content_hash": compute_file_hash(root / "wiki" / "concepts" / f"{s}.md")}
           for s in ("t1", "t2")}
    _write_manifest(root, man)
    res = append_related(str(root), "s1", "newcard", ["t1", "t2"])
    assert res["skipped_idempotent"] == ["t1", "t2"] and res["appended"] == []
    assert not (root / ".session" / "s1.jsonl").exists()
    assert not (root / ".staging" / "t1.md").exists() and not (root / ".staging" / "t2.md").exists()

def test_append_related_conflict_writes_skipped_journal(tmp_path):
    """乐观锁冲突（磁盘 ≠ manifest）→ 写 skipped:conflict 行（baseline=磁盘现值、new=null）不阻塞其余。"""
    from compile import append_related
    root = _setup_minimal_vault(tmp_path)
    _write_card(root, "concepts", "t1", "id: t1\ntype: concept", "# t1\n")
    p2 = _write_card(root, "concepts", "t2", "id: t2\ntype: concept", "# t2\n")
    _write_manifest(root, {"t1": {"content_hash": "stale"}, "t2": {"content_hash": compute_file_hash(p2)}})
    res = append_related(str(root), "s1", "newcard", ["t1", "t2"])
    assert res["skipped_conflict"] == ["t1"] and res["appended"] == ["t2"]
    import json as _j
    rows = [_j.loads(l) for l in (root / ".session" / "s1.jsonl").read_text(encoding="utf-8").splitlines()]
    assert rows[0]["action"] == "skipped:conflict" and rows[0]["new_content_hash"] is None
    assert rows[0]["baseline_content_hash"] == compute_file_hash(root / "wiki" / "concepts" / "t1.md")

def test_append_related_staging_exists_merges(tmp_path):
    """BL-51：目标卡已有 staging（本批半成品或历史残留）→ engine 自动并入——
    直接改 staging 追加行 + journal updated（与 agent 手工处置等价），不再 skip。"""
    import json as _j
    from compile import append_related
    root = _setup_minimal_vault(tmp_path)
    _write_card(root, "concepts", "t1", "id: t1\ntype: concept", "# t1\n\n## 相关\n- [[x]]\n")
    h = compute_file_hash(root / "wiki" / "concepts" / "t1.md")
    _write_manifest(root, {"t1": {"content_hash": h}})
    # 第一次 append A → 走正常分支建 staging（追加 [[new-a]]）
    res1 = append_related(str(root), "s1", "new-a", ["t1"])
    assert res1["appended"] == ["t1"]
    # 第二次 append B → 同卡 staging 已存在 → 自动并入
    res2 = append_related(str(root), "s1", "new-b", ["t1"])
    assert res2.get("merged_staging") == ["t1"]
    staging = (root / ".staging" / "t1.md").read_text(encoding="utf-8")
    assert "[[new-a]]" in staging and "[[new-b]]" in staging
    rows = [_j.loads(l) for l in (root / ".session" / "s1.jsonl").read_text(encoding="utf-8").splitlines()]
    upd = [r for r in rows if r["card"] == "t1"]
    assert len(upd) == 2 and all(r["action"] == "updated" for r in upd)
    assert upd[-1]["new_content_hash"] == compute_file_hash(root / ".staging" / "t1.md")
    assert upd[-1]["baseline_content_hash"] == h


def test_append_related_staging_merge_idempotent(tmp_path):
    """BL-51 边界：staging 已含该 link → 幂等跳过（归 skipped_idempotent，无新 journal 行）。"""
    import json as _j
    from compile import append_related
    root = _setup_minimal_vault(tmp_path)
    _write_card(root, "concepts", "t1", "id: t1\ntype: concept", "# t1\n")
    h = compute_file_hash(root / "wiki" / "concepts" / "t1.md")
    _write_manifest(root, {"t1": {"content_hash": h}})
    append_related(str(root), "s1", "new-a", ["t1"])          # 建 staging（含 [[new-a]]）
    res = append_related(str(root), "s1", "new-a", ["t1"])    # 同 link 再来 → 幂等
    assert "t1" in res["skipped_idempotent"]
    staging = (root / ".staging" / "t1.md").read_text(encoding="utf-8")
    assert staging.count("[[new-a]]") == 1
    rows = [_j.loads(l) for l in (root / ".session" / "s1.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len([r for r in rows if r["card"] == "t1"]) == 1   # 只有第一次的 journal 行

# BL-52 — _has_link 口径（围栏剥离 + 转义管道，与 lint 链口径对齐 SCHEMA §10.2）
# ============================================================================

def test_has_link_fenced_literal_not_counted():
    """BL-52①：围栏代码块内的 [[slug]] 字面量不算语义链（SCHEMA §10.2）——
    幂等判定不误报「已含」（旧裸子串查会 → 真链静默漏加）。"""
    from compile import _has_link
    text = "# t\n\n## 相关\n- [[other]]\n\n```\n示例写法 [[new-a]]\n```\n"
    assert not _has_link(text, "new-a")     # 围栏内字面量不算
    assert _has_link(text, "other")         # 围栏外真链仍判已含


def test_has_link_escaped_pipe_counted():
    """BL-52②：Obsidian 表格转义管道 [[slug\\|alias]] 判已含（幂等，不重复加链）。"""
    from compile import _has_link
    text = "# t\n\n| 列 |\n|---|\n| [[new-a\\|别名]] |\n"
    assert _has_link(text, "new-a")


def test_has_link_normal_forms_regression():
    """回归：正常三形态（精确/alias/锚点）判定不变；前缀撞名不算。"""
    from compile import _has_link
    assert _has_link("x [[new-a]] y", "new-a")
    assert _has_link("x [[new-a|别名]] y", "new-a")
    assert _has_link("x [[new-a#章节]] y", "new-a")
    assert not _has_link("x [[new-ab]] y", "new-a")


def test_append_related_fenced_literal_still_appends(tmp_path):
    """BL-52① 集成：wiki 卡正文围栏块含 [[new-a]] 字面量 → append 仍追加真链
    （不误判幂等静默丢链；staging 围栏内容原样保留）。"""
    from compile import append_related
    root = _setup_minimal_vault(tmp_path)
    body = "# t1\n\n```\n示例 [[new-a]]\n```\n"
    _write_card(root, "concepts", "t1", "id: t1\ntype: concept", body)
    h = compute_file_hash(root / "wiki" / "concepts" / "t1.md")
    _write_manifest(root, {"t1": {"content_hash": h}})
    res = append_related(str(root), "s1", "new-a", ["t1"])
    assert res["appended"] == ["t1"]
    out = (root / ".staging" / "t1.md").read_text(encoding="utf-8")
    assert "示例 [[new-a]]" in out          # 围栏内容保留
    assert "## 相关" in out and "- [[new-a]]" in out   # 真链照加

def test_append_related_merge_conflict_when_wiki_edited(tmp_path):
    """review I1：staging 占用时 wiki 基底被外部改（磁盘 ≠ manifest）→
    不并入，报 skipped_conflict + journal skipped:conflict 行（对齐正常分支/AGENTS §3）。"""
    import json as _j
    from compile import append_related
    root = _setup_minimal_vault(tmp_path)
    _write_card(root, "concepts", "t1", "id: t1\ntype: concept", "# t1\n")
    h = compute_file_hash(root / "wiki" / "concepts" / "t1.md")
    _write_manifest(root, {"t1": {"content_hash": h}})
    append_related(str(root), "s1", "new-a", ["t1"])           # 建 staging（过锁）
    # 批次窗口内外部改 wiki 卡（manifest 未跟上）→ staging 基底前提失效
    (root / "wiki" / "concepts" / "t1.md").write_text(
        "# t1 被外部大改\n", encoding="utf-8")
    res = append_related(str(root), "s1", "new-b", ["t1"])
    assert "t1" in res["skipped_conflict"] and not res.get("merged_staging")
    staging = (root / ".staging" / "t1.md").read_text(encoding="utf-8")
    assert "[[new-b]]" not in staging                           # 未并入
    rows = [_j.loads(l) for l in (root / ".session" / "s1.jsonl").read_text(encoding="utf-8").splitlines()]
    last = [r for r in rows if r["card"] == "t1"][-1]
    assert last["action"] == "skipped:conflict" and last["new_content_hash"] is None
    assert last["baseline_content_hash"] == compute_file_hash(root / "wiki" / "concepts" / "t1.md")


def test_append_related_merge_missing_when_wiki_card_gone(tmp_path):
    """review I1 边界：staging 占用但 wiki 卡已被删（异常态）→ 归 missing，
    不并入不复活（防旧半成品静默发布）。"""
    from compile import append_related
    root = _setup_minimal_vault(tmp_path)
    _write_card(root, "concepts", "t1", "id: t1\ntype: concept", "# t1\n")
    h = compute_file_hash(root / "wiki" / "concepts" / "t1.md")
    _write_manifest(root, {"t1": {"content_hash": h}})
    append_related(str(root), "s1", "new-a", ["t1"])           # 建 staging
    (root / "wiki" / "concepts" / "t1.md").unlink()             # wiki 卡没了
    res = append_related(str(root), "s1", "new-b", ["t1"])
    assert res["missing"] == ["t1"] and not res.get("merged_staging")
    staging = (root / ".staging" / "t1.md").read_text(encoding="utf-8")
    assert "[[new-b]]" not in staging


def test_append_related_merge_then_commit_lands(tmp_path):
    """review I1 回归：锁复查不误伤正常链路——merge 后 commit 落地、wiki 含两链、manifest 刷新。"""
    from compile import append_related, commit_session, load_manifest
    root = _setup_minimal_vault(tmp_path)
    _write_card(root, "concepts", "t1", "id: t1\ntype: concept\nupdated: 2026-08-01", "# t1\n")
    h = compute_file_hash(root / "wiki" / "concepts" / "t1.md")
    _write_manifest(root, {"t1": {"content_hash": h}})
    append_related(str(root), "s1", "new-a", ["t1"])
    res2 = append_related(str(root), "s1", "new-b", ["t1"])
    assert res2.get("merged_staging") == ["t1"]
    out = commit_session("s1", str(root))
    assert out["committed"] == ["t1"] and not out["suspect"]
    landed = (root / "wiki" / "concepts" / "t1.md").read_text(encoding="utf-8")
    assert "[[new-a]]" in landed and "[[new-b]]" in landed
    assert load_manifest(root)["t1"]["content_hash"] == compute_file_hash(
        root / "wiki" / "concepts" / "t1.md")


def test_append_related_missing_card_reported(tmp_path):
    from compile import append_related
    root = _setup_minimal_vault(tmp_path)
    res = append_related(str(root), "s1", "newcard", ["ghost"])
    assert res["missing"] == ["ghost"]

def test_append_related_cli_routes(tmp_path):
    from compile import main
    root = _setup_minimal_vault(tmp_path)
    p = _write_card(root, "concepts", "t1", "id: t1\ntype: concept", "# t1\n")
    _write_manifest(root, {"t1": {"content_hash": compute_file_hash(p)}})
    assert main(["--append-related", "s1", "newcard", "t1", str(root)]) == 0
    assert main(["--append-related", "s1", str(root)]) == 1        # 缺 link/to


# ============================================================================
# BL-40 --find-related（编卡检索统一入口，四信号）
# ============================================================================

def test_find_related_tag_exact_and_prefix(tmp_path):
    from compile import find_related
    root = _setup_minimal_vault(tmp_path)
    _write_staging_card(root, "base", type="concept", title="Base")
    # 直接改 staging frontmatter 不便——用整文件写
    (root / ".staging" / "base.md").write_text(
        "---\nid: base\ntype: concept\ntitle: Base\ntags: [wiki/ai/eval]\n---\n# Base\n", encoding="utf-8")
    _write_card(root, "concepts", "exact", "id: exact\ntype: concept\ntitle: E\ntags: [wiki/ai/eval]", "# E\n")
    _write_card(root, "concepts", "parent", "id: parent\ntype: concept\ntitle: P\ntags: [wiki/ai]", "# P\n")
    _write_card(root, "concepts", "other", "id: other\ntype: concept\ntitle: O\ntags: [wiki/tooling]", "# O\n")
    res = find_related(str(root), "base")
    slugs = {r["slug"]: r["signals"] for r in res}
    assert "tag" in slugs["exact"] and "tag" in slugs["parent"]   # 精确 + 前缀
    assert "other" not in slugs

def test_find_related_alias_case_insensitive(tmp_path):
    from compile import find_related
    root = _setup_minimal_vault(tmp_path)
    (root / ".staging").mkdir()   # _setup_minimal_vault 不建 .staging，直写前须建（对齐既有先例）
    (root / ".staging" / "base.md").write_text(
        "---\nid: base\ntype: concept\ntitle: MMLU Benchmark\ntags: []\naliases: [MMLU]\n---\n# M\n", encoding="utf-8")
    _write_card(root, "concepts", "cand", "id: cand\ntype: concept\ntitle: X\ntags: []\naliases: [mmlu]", "# X\n")
    res = find_related(str(root), "base")
    assert any("alias" in r["signals"] for r in res if r["slug"] == "cand")

def test_find_related_backlink_either_direction(tmp_path):
    from compile import find_related
    root = _setup_minimal_vault(tmp_path)
    (root / ".staging").mkdir()   # _setup_minimal_vault 不建 .staging，直写前须建（对齐既有先例）
    (root / ".staging" / "base.md").write_text(
        "---\nid: base\ntype: concept\ntitle: B\ntags: []\n---\n# B\n\n见 [[to-base]]。\n", encoding="utf-8")
    _write_card(root, "concepts", "to-base", "id: tb\ntype: concept\ntitle: T\ntags: []", "# T\n")  # base → 候选
    _write_card(root, "concepts", "from-out", "id: fo\ntype: concept\ntitle: F\ntags: []", "# F\n\n- [[base]]\n")  # 候选 → base
    _write_card(root, "concepts", "from-pipe", "id: fp\ntype: concept\ntitle: G\ntags: []", "# G\n\n- [[base|基底]]\n")  # 候选 → base（pipe 变体，final review I-1）
    res = find_related(str(root), "base")
    slugs = {r["slug"] for r in res}
    assert {"to-base", "from-out", "from-pipe"} <= slugs

def test_find_related_title_token_overlap(tmp_path):
    from compile import find_related
    root = _setup_minimal_vault(tmp_path)
    (root / ".staging").mkdir()   # _setup_minimal_vault 不建 .staging，直写前须建（对齐既有先例）
    (root / ".staging" / "base.md").write_text(
        "---\nid: base\ntype: concept\ntitle: RAG Architecture Guide\ntags: []\n---\n# R\n", encoding="utf-8")
    _write_card(root, "concepts", "cand", "id: cand\ntype: concept\ntitle: Modern RAG Survey\ntags: []", "# C\n")
    _write_card(root, "concepts", "noise", "id: noise\ntype: concept\ntitle: Cooking Tips\ntags: []", "# N\n")
    res = find_related(str(root), "base")
    assert any("title" in r["signals"] for r in res if r["slug"] == "cand")
    assert not any(r["slug"] == "noise" for r in res)

def test_find_related_sorted_by_signal_count(tmp_path):
    from compile import find_related
    root = _setup_minimal_vault(tmp_path)
    (root / ".staging").mkdir()   # _setup_minimal_vault 不建 .staging，直写前须建（对齐既有先例）
    (root / ".staging" / "base.md").write_text(
        "---\nid: base\ntype: concept\ntitle: Quantization\ntags: [wiki/ai/deploy]\naliases: [Quant]\n---\n# Q\n", encoding="utf-8")
    _write_card(root, "concepts", "two", "id: two\ntype: concept\ntitle: Quantization Methods\ntags: [wiki/ai/deploy]\naliases: []", "# 2\n")
    _write_card(root, "concepts", "one", "id: one\ntype: concept\ntitle: Other\ntags: [wiki/ai/deploy]\naliases: []", "# 1\n")
    res = find_related(str(root), "base")
    assert res[0]["slug"] == "two"          # 2 信号（tag+title）排前
    assert [r["slug"] for r in res[1:]] == ["one"]  # 同数按字典序

def test_find_related_no_card_returns_empty(tmp_path):
    from compile import find_related
    root = _setup_minimal_vault(tmp_path)
    assert find_related(str(root), "ghost") == []

def test_find_related_cli_routes(tmp_path):
    from compile import main
    root = _setup_minimal_vault(tmp_path)
    _write_card(root, "concepts", "c", "id: c\ntype: concept\ntitle: T\ntags: [wiki/ai]", "# T\n")
    _write_card(root, "concepts", "peer", "id: peer\ntype: concept\ntitle: P\ntags: [wiki/ai]", "# P\n")
    assert main(["--find-related", "c", str(root)]) == 0
    assert main(["--find-related"]) == 1                # 真正缺参（positionals 空 → rc=1；审查 C2 修订）
    import os, io, contextlib
    old = os.getcwd(); os.chdir(root)                   # 单参：slug + cwd 缺省——真搜 cwd vault（final review ⑦）
    try:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main(["--find-related", "c"])
    finally:
        os.chdir(old)
    assert rc == 0 and "peer" in buf.getvalue()         # cwd 缺省真命中（tag 信号），非空转 rc=0

def test_plan_reports_batch_limit(tmp_path):
    """plan_compile 返回含 batch_limit 生效值 + _print_plan 打印（BL-46①）。"""
    from compile import plan_compile
    root = _setup_minimal_vault(tmp_path)
    (root / "config").write_text("compile_batch_limit: 20\n", encoding="utf-8")
    result = plan_compile(str(root))
    assert result["batch_limit"] == 20
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        from compile import _print_plan
        _print_plan(result)
    assert "batch_limit: 20" in buf.getvalue()

def test_entity_journal_raw_short_circuits_to_manual(tmp_path):
    """A6：entity journal 误填 raw 仍 origin=manual（与 topic 同型防误兜底）。
    card_type 取自 staging frontmatter（compile.py:1127-1128 实读），staging 已 type: entity。"""
    root = _setup_minimal_vault(tmp_path)
    _, raw_rel = _write_raw(root, "web", "e1", "raw\n")
    _write_staging_card(root, "ent1", type="entity", title="E")
    # journal raw 违规填了 raw_rel（agent 误填形态）
    _write_journal(root, "s1", "ent1", compute_file_hash(root / ".staging" / "ent1.md"))
    import json as _j
    jp = root / ".session" / "s1.jsonl"
    rows = [_j.loads(l) for l in jp.read_text(encoding="utf-8").splitlines()]
    rows[0]["raw"] = raw_rel
    jp.write_text("\n".join(_j.dumps(r) for r in rows) + "\n", encoding="utf-8")
    from compile import commit_session
    commit_session("s1", str(root))
    import compile as _c
    m = _c.load_manifest(str(root))
    assert m["ent1"]["origin"] == "manual" and m["ent1"]["raw_hashes"] == {}

def test_entity_sync_short_circuits(tmp_path):
    root = _setup_minimal_vault(tmp_path)
    _write_card(root, "entities", "ent1",
                "id: ent1\ntype: entity\ntitle: E\nsources: [raw/web/e1.md]")
    _, raw_rel = _write_raw(root, "web", "e1", "raw\n")
    from compile import sync_manifest
    sync_manifest(str(root))
    import compile as _c
    m = _c.load_manifest(str(root))
    assert m["ent1"]["origin"] == "manual" and m["ent1"]["raw_hashes"] == {}


# ============================================================================
# Task 7 — 跨命令集成测（A2×commit updated 不 bump + B5 topic 占位端到端）
# ============================================================================

def test_append_related_commit_keeps_updated(tmp_path):
    """A2×commit 集成：--append-related → commit，updated 不 bump + manifest hash 更新（§14）。"""
    from compile import append_related, commit_session, load_manifest
    root = _setup_minimal_vault(tmp_path)
    _write_card(root, "concepts", "t1",
                "id: t1\ntype: concept\nupdated: 2026-08-01", "# t1\n\n正文。\n")
    h = compute_file_hash(root / "wiki" / "concepts" / "t1.md")
    _write_manifest(root, {"t1": {"type": "concept", "origin": "manual", "raw_hashes": {},
                                  "content_hash": h, "adapter_version": {}, "protocol_version": "x",
                                  "last_session": "", "updated": "2026-08-01"}})
    append_related(str(root), "s1", "newcard", ["t1"])
    commit_session("s1", str(root))
    final = load_manifest(str(root))
    card_text = (root / "wiki" / "concepts" / "t1.md").read_text(encoding="utf-8")
    assert "updated: 2026-08-01" in card_text                 # 不 bump
    assert final["t1"]["content_hash"] == compute_file_hash(root / "wiki" / "concepts" / "t1.md")

def test_topic_placeholder_zone_regen_e2e(tmp_path):
    """B5 端到端：新 topic 按合法占位形态（zone① 标题+占位行 / zone② 完整 Dataview / zone③ 导读）
    → commit → F4 重生三区完整、占位行消失、成员填充。"""
    root = _setup_minimal_vault(tmp_path)
    # 成员卡：tag wiki/ai/rag
    _write_card(root, "concepts", "member-a",
                "id: member-a\ntype: concept\ntitle: A\nsummary: 成员A定位\ntags: [wiki/ai/rag]\nupdated: 2026-08-01",
                "# A\n")
    # topic staging：合法占位形态
    body = ("# 主题：wiki/ai/rag\n\n（本页是 wiki/ai/rag 枢纽页。）\n\n"
            "## 成员卡（静态列表 · Agent 可读，编译期双写 · 全量）\n\n"
            "（成员列表由 commit F4 机械重生填充）\n\n"
            "## 成员卡（Dataview 表 · 人类扫全貌，实时刷新）\n\n"
            "```dataview\nTABLE title, status, confidence\nFROM #wiki/ai/rag\n"
            "WHERE file.name != \"wiki-ai-rag\"\nSORT file.name ASC\n```\n\n"
            "## 核心导读（正文嵌入 · 人类精读，agent 自选若干）\n\n![[member-a]]\n")
    _write_staging_full(root, "wiki-ai-rag",
                        "id: wiki-ai-rag\ntype: topic\ntitle: 主题：wiki/ai/rag\n"
                        "summary: wiki/ai/rag 枢纽页\ntags: [wiki/ai/rag]\n"
                        "tag-of: wiki/ai/rag\nupdated: 2026-08-01", body)
    from compile import commit_session, journal_append
    journal_append(str(root), "s1", "wiki-ai-rag", "created")
    commit_session("s1", str(root))
    out = (root / "wiki" / "topics" / "wiki-ai-rag.md").read_text(encoding="utf-8")
    assert "（成员列表由 commit F4 机械重生填充）" not in out   # 占位被替换
    assert "[[member-a]] — 成员A定位" in out                   # 成员 + 定位句（派生 summary）
    assert "![[member-a]]" in out                              # zone ③ 保留

def test_topic_bare_placeholder_not_stripped(tmp_path):
    """B5 对照：裸文本占位（无 ## 头错误形态）不被剥除——钉住剥除行为，防未来误改协议措辞。"""
    root = _setup_minimal_vault(tmp_path)
    _write_card(root, "concepts", "member-a",
                "id: member-a\ntype: concept\ntitle: A\nsummary: 定位\ntags: [wiki/ai/rag]\nupdated: 2026-08-01", "# A\n")
    body = ("# 主题：wiki/ai/rag\n\n（简介。）\n\n（成员列表由 commit F4 机械重生填充）\n\n"
            "## 成员卡（Dataview 表 · 人类扫全貌，实时刷新）\n\n"
            "```dataview\nTABLE title, status, confidence\nFROM #wiki/ai/rag\n"
            "WHERE file.name != \"wiki-ai-rag\"\nSORT file.name ASC\n```\n\n"
            "## 核心导读（正文嵌入 · 人类精读，agent 自选若干）\n\n![[member-a]]\n")
    _write_staging_full(root, "wiki-ai-rag",
                        "id: wiki-ai-rag\ntype: topic\ntitle: T\nsummary: s\n"
                        "tags: [wiki/ai/rag]\ntag-of: wiki/ai/rag\nupdated: 2026-08-01", body)
    from compile import commit_session, journal_append
    journal_append(str(root), "s1", "wiki-ai-rag", "created")
    commit_session("s1", str(root))
    out = (root / "wiki" / "topics" / "wiki-ai-rag.md").read_text(encoding="utf-8")
    assert "（成员列表由 commit F4 机械重生填充）" in out      # 裸占位残留（错误形态的既定行为）


def test_bootstrap_seeds_obsidian(tmp_path):
    """BL-58：bootstrap 种 .obsidian/ 四件套——假 tag 压制 CSS（与模板字节一致）+
    启用清单 + 图谱隐 raw + Dataview 启用预置。"""
    import compile
    new_vault = tmp_path / "ov"
    compile.bootstrap_vault(str(new_vault))
    snip = new_vault / ".obsidian" / "snippets" / "raw-tag-whitelist.css"
    assert snip.exists()
    tpl = compile.TEMPLATES_DIR / "raw-tag-whitelist.css"
    assert tpl.exists()
    assert snip.read_bytes() == tpl.read_bytes()
    import json
    ap = json.loads((new_vault / ".obsidian" / "appearance.json").read_text(encoding="utf-8"))
    assert ap == {"enabledCssSnippets": ["raw-tag-whitelist"]}
    g = json.loads((new_vault / ".obsidian" / "graph.json").read_text(encoding="utf-8"))
    assert g["search"] == "-path:raw/"
    cp = json.loads((new_vault / ".obsidian" / "community-plugins.json").read_text(encoding="utf-8"))
    assert cp == ["dataview"]


def test_bootstrap_gitignore_whitelists_obsidian(tmp_path):
    """BL-58：vault gitignore 白名单含 appearance/community-plugins（Obsidian 设置随
    vault git 分发，修换机器 clone 丢启用状态的既有缺口）。"""
    import compile
    new_vault = tmp_path / "ov2"
    compile.bootstrap_vault(str(new_vault))
    gi = (new_vault / ".gitignore").read_text(encoding="utf-8")
    for line in ("!.obsidian/graph.json", "!.obsidian/snippets/",
                 "!.obsidian/appearance.json", "!.obsidian/community-plugins.json"):
        assert line in gi
