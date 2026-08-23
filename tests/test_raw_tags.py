"""BL-54/55 raw tag 体系单测：sanitize/形态分档/投影/盖章幂等/commit 时序/lint 四 rule。"""
import sys, json
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".claude/skills/llm-wiki/engine"))
from compile import (_sanitize_tag_segment, _path_axes_for_raw, _semantic_axes_for_raws, load_manifest)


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
