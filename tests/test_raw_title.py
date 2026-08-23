"""BL-57 raw 文件名标题化单测：sanitize / 三级取值链 / rename 迁移子命令。"""
import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".claude/skills/llm-wiki/engine"))
from ingest_front import sanitize_filename


def test_sanitize_filename():
    assert sanitize_filename("理论：什么是 RAG") == "理论：什么是_RAG"   # 空格→_，全角冒号保留
    assert sanitize_filename("Part 1: Intro") == "Part_1__Intro"        # 半角冒号（非法）→_ 替换
    assert sanitize_filename("a<b>c") == "a_b_c"                        # 非法字符替换保长度
    assert sanitize_filename("名字.") == "名字"                          # 结尾 . 剥
    assert sanitize_filename("x" * 100) == "x" * 80                     # 截断 80
    assert sanitize_filename("CON") == "CON_"                           # Windows 保留设备名
    assert sanitize_filename("con") == "con_"                           # 大小写不敏感
    with pytest.raises(ValueError):
        sanitize_filename("")                                           # 空 → fail loud
    with pytest.raises(ValueError):
        sanitize_filename("...")                                        # 全结尾点 → 剥后空
