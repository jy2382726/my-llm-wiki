"""BL-54/55 raw tag 体系单测：sanitize/形态分档/投影/盖章幂等/commit 时序/lint 四 rule。"""
import sys, json
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".claude/skills/llm-wiki/engine"))
from compile import (_sanitize_tag_segment, _path_axes_for_raw)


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
