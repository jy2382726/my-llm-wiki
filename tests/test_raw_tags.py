"""BL-54/55 raw tag 体系单测：sanitize/形态分档/投影/盖章幂等/commit 时序/lint 四 rule。"""
import sys, json
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".claude/skills/llm-wiki/engine"))
from compile import (_sanitize_tag_segment, _path_axes_for_raw, _semantic_axes_for_raws, load_manifest,
                     stamp_raw_tags, compute_file_hash, commit_session, main)


def test_sanitize_basic_and_edges():
    assert _sanitize_tag_segment("AI_智能体") == "AI_智能体"
    assert _sanitize_tag_segment("a b") == "a_b"          # 半角空格→_
    assert _sanitize_tag_segment("a　b") == "a_b"          # 全角空格→_
    assert _sanitize_tag_segment("理论：RAG") == "理论_RAG"  # 全角冒号→_
    assert _sanitize_tag_segment("a(b)") == "ab"          # 非法字符删除
    with pytest.raises(ValueError):
        _sanitize_tag_segment("（）")                       # 全非法→空→fail loud


def test_path_axes_three_forms():
    assert _path_axes_for_raw("raw/web/来源甲/AI_专题/某文/index.md") == \
        ["raw/type/web", "raw/src/来源甲", "raw/topic/AI_专题"]       # 语义树（dirs≥2）
    assert _path_axes_for_raw("raw/web/来源甲/index.md") == \
        ["raw/type/web"]                                              # 深度1=id 形，仅 type
    assert _path_axes_for_raw("raw/doc/some-id/index.md") == ["raw/type/doc"]
    assert _path_axes_for_raw("raw/web/flat1.md") == ["raw/type/web"]  # 扁平
    assert _path_axes_for_raw("raw/web/my src/T/index.md") == \
        ["raw/type/web", "raw/src/my_src", "raw/topic/T"]              # sanitize 生效
    # BL-57：判据与文件名解耦——标题化文件名同形态同轴（rename 前后不变式）
    assert _path_axes_for_raw("raw/web/来源甲/AI_专题/某文/某文.md") == \
        ["raw/type/web", "raw/src/来源甲", "raw/topic/AI_专题"]
    assert _path_axes_for_raw("raw/doc/some-id/some-id.md") == ["raw/type/doc"]
    with pytest.raises(ValueError):
        _path_axes_for_raw("raw/foo.md")                              # 无 type 段


def _mk_raw_vault(tmp_path):
    """最小 vault：语义树/id/扁平三形态 raw + source 卡（锚定语义树）+ concept 卡
    （同锚一个 raw，验证 type=source 过滤）+ manifest。返回 (root, tree_raw_path)。"""
    root = tmp_path / "vault"
    tree_rel = "raw/web/来源甲/AI_专题/某文/index.md"
    (root / tree_rel).parent.mkdir(parents=True)
    (root / tree_rel).write_text("---\ntitle: 某文\n---\n\n# 某文\n\n正文\n", encoding="utf-8")
    (root / "raw/doc/some-id/index.md").parent.mkdir(parents=True)
    (root / "raw/doc/some-id/index.md").write_text("---\ntitle: d\n---\n# d\n", encoding="utf-8")
    (root / "raw/web/flat1.md").write_text("---\ntitle: f\n---\n# f\n", encoding="utf-8")
    for d, slug, ctype, tags, srcs in [
        ("sources", "mou-wen", "source",
         "[wiki/ai/agent, wiki/tooling/openclaw, wiki/source/blog]", [tree_rel]),
        ("concepts", "agent-loop", "concept", "[wiki/ai/agent]", [tree_rel]),
    ]:
        (root / "wiki" / d).mkdir(parents=True)
        (root / "wiki" / d / f"{slug}.md").write_text(
            f"---\nid: {slug}\ntype: {ctype}\ntitle: t\naliases: []\ntags: {tags}\n"
            f"status: stable\nconfidence: high\ncreated: 2026-08-23\nupdated: 2026-08-23\n"
            f"sources: [{', '.join(srcs)}]\n---\n\n## 摘要\nx\n", encoding="utf-8")
    manifest = {
        "mou-wen": {"type": "source", "origin": tree_rel,
                    "raw_hashes": {tree_rel: "deadbeef"}, "content_hash": "x"},
        "agent-loop": {"type": "concept", "origin": tree_rel,
                       "raw_hashes": {tree_rel: "deadbeef"}, "content_hash": "x"},
    }
    (root / ".compile-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return root, root / tree_rel


def test_semantic_projection_filters_source_type_and_prefix(tmp_path):
    root, _ = _mk_raw_vault(tmp_path)
    sem = _semantic_axes_for_raws(root)
    # 仅 source 卡 tags 参与投影：剔除 wiki/source/blog；wiki/X→raw/X；
    # concept 卡 agent-loop 同锚该 raw 但 type≠source → 不参与（其 wiki/ai/agent 不重复引入）
    assert sem == {"raw/web/来源甲/AI_专题/某文/index.md": ["raw/ai/agent", "raw/tooling/openclaw"]}


def test_stamp_writes_axes_idempotent_and_refreshes_hash(tmp_path):
    root, tree = _mk_raw_vault(tmp_path)
    manifest_before = load_manifest(root)
    r1 = stamp_raw_tags(root)
    assert r1["stamped"] == 3                     # 三形态 raw 全盖章
    text = tree.read_text(encoding="utf-8")
    assert "tags: [raw/type/web, raw/src/来源甲, raw/topic/AI_专题, raw/ai/agent, raw/tooling/openclaw]" in text
    assert "tags: [raw/type/doc]" in (root / "raw/doc/some-id/index.md").read_text(encoding="utf-8")
    assert "tags: [raw/type/web]" in (root / "raw/web/flat1.md").read_text(encoding="utf-8")
    # 幂等：二跑零写盘、字节不动
    before_bytes = tree.read_bytes()
    r2 = stamp_raw_tags(root)
    assert r2["stamped"] == 0 and tree.read_bytes() == before_bytes
    # manifest hash 刷新：两条引用条目（source+concept）都更新为磁盘现值
    m = load_manifest(root)
    new_sha = compute_file_hash(tree)
    assert m["mou-wen"]["raw_hashes"]["raw/web/来源甲/AI_专题/某文/index.md"] == new_sha
    assert m["agent-loop"]["raw_hashes"]["raw/web/来源甲/AI_专题/某文/index.md"] == new_sha
    assert manifest_before["mou-wen"]["raw_hashes"]["raw/web/来源甲/AI_专题/某文/index.md"] == "deadbeef"


def test_commit_stamps_raw_before_hashing(tmp_path):
    root, tree = _mk_raw_vault(tmp_path)
    # journal 一条 updated（staging=wiki 现值副本）驱动 commit 走完整流程
    (root / ".staging").mkdir()
    import shutil
    shutil.copy(root / "wiki/sources/mou-wen.md", root / ".staging/mou-wen.md")
    from compile import journal_append
    journal_append(root, "s1", "mou-wen", "updated")
    r = commit_session("s1", root)
    assert r["committed"] == ["mou-wen"] and not r["suspect"]
    # 盖章在 commit 内发生（raw 获得全轴 tags）且 manifest hash = 投影后字节
    assert "raw/topic/AI_专题" in tree.read_text(encoding="utf-8")
    m = load_manifest(root)
    assert m["mou-wen"]["raw_hashes"]["raw/web/来源甲/AI_专题/某文/index.md"] == compute_file_hash(tree)


def test_cli_sync_raw_tags(tmp_path, capsys):
    root, _ = _mk_raw_vault(tmp_path)
    assert main(["--sync-raw-tags", str(root)]) == 0
    assert "盖章 3" in capsys.readouterr().out
    assert main(["--sync-raw-tags", str(root)]) == 0      # 幂等重跑
    assert "盖章 0" in capsys.readouterr().out


from lint import run_lint


def _rules(root, only=None):
    fs = run_lint(str(root))
    return {f["rule"] for f in fs if only is None or f["rule"] in only}


def test_lint_four_raw_tag_rules(tmp_path):
    only = {"raw_tag_missing", "raw_semantic_missing", "mirror_drift", "raw_prefix_collision"}
    root, tree = _mk_raw_vault(tmp_path)
    # 初始（未盖章）：三 raw 缺路径轴 + 语义树 raw 缺语义轴
    assert _rules(root, only) == {"raw_tag_missing", "raw_semantic_missing"}
    stamp_raw_tags(root)                                     # 盖章后：四 rule 全清
    assert _rules(root, only) == set()
    # 手改语义轴（加一个投影外 tag）→ mirror_drift；语义轴全缺由 raw_semantic_missing 单报（drift 让位不双报）
    text = tree.read_text(encoding="utf-8").replace(
        "tags: [raw/type/web", "tags: [raw/evil/x, raw/type/web")
    tree.write_text(text, encoding="utf-8")
    assert _rules(root, only) == {"mirror_drift"}
    # 正文撞前缀 inline tag → raw_prefix_collision（fenced 内不算）
    (root / "raw/web/flat1.md").write_text(
        "---\ntags: [raw/type/web]\n---\n\n# f\n\n看 #raw/type/web 与 `#wiki/ai/x`\n"
        "\n```\n#raw/type/doc 字面量不计\n```\n", encoding="utf-8")
    stamp_raw_tags(root)                                     # 盖章幂等不洗正文
    assert "raw_prefix_collision" in _rules(root, only)


def test_lint_raw_index_filename(tmp_path):
    root, _ = _mk_raw_vault(tmp_path)
    slugs = {f["slug"] for f in run_lint(str(root)) if f["rule"] == "raw_index_filename"}
    assert slugs == {"raw/web/来源甲/AI_专题/某文/index.md", "raw/doc/some-id/index.md"}
    import os
    os.replace(root / "raw/web/来源甲/AI_专题/某文/index.md",
               root / "raw/web/来源甲/AI_专题/某文/某文.md")
    os.replace(root / "raw/doc/some-id/index.md", root / "raw/doc/some-id/some-id.md")
    slugs2 = {f["slug"] for f in run_lint(str(root)) if f["rule"] == "raw_index_filename"}
    assert slugs2 == set()            # 标题化后消失；rename 不引其他 raw rule（T3 判据等价）
