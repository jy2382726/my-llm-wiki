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


def test_derive_raw_title_chain(tmp_path):
    from ingest_front import derive_raw_title
    d = tmp_path / "raw/web/来源甲/AI_专题/目录甲"; d.mkdir(parents=True)
    f1 = d / "index.md"
    f1.write_text("---\ntitle: 标题甲\n---\n\n# 另一个\n", encoding="utf-8")
    assert derive_raw_title(f1) == "标题甲"                      # ① fm title 优先（h1 不覆盖）
    f2 = d / "b.md"
    f2.write_text("---\nsource_url: x\n---\n\n# 正文标题 B\n", encoding="utf-8")
    assert derive_raw_title(f2) == "正文标题_B"                  # ② h1（无 title 键；空格→_）
    f3 = d / "c.md"
    f3.write_text("无 fm 无 h1 的正文\n", encoding="utf-8")
    assert derive_raw_title(f3) == "目录甲"                      # ③ 目录名兜底
