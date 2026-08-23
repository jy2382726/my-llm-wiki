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


def test_rename_raw_titled_dry_run_and_sync(tmp_path):
    from compile import rename_raw_titled, load_manifest
    from test_raw_tags import _mk_raw_vault               # 复用三形态 fixture（tests/ 无 __init__.py，
    root, _ = _mk_raw_vault(tmp_path)                     # pytest rootdir 模式下同目录裸名 import）
    r = rename_raw_titled(root, dry_run=True)
    assert r["renamed"] == 2 and not (root / "raw/doc/some-id/d.md").exists()   # dry-run 不落盘
    r2 = rename_raw_titled(root)
    assert r2["renamed"] == 2 and r2["skipped"] == []
    # fm title=某文 / d → 文件名 某文.md / d.md（title 优先于目录名）
    assert (root / "raw/web/来源甲/AI_专题/某文/某文.md").exists()
    assert (root / "raw/doc/some-id/d.md").exists()
    m = load_manifest(root)
    assert m["mou-wen"]["raw_hashes"] == {"raw/web/来源甲/AI_专题/某文/某文.md": "deadbeef"}
    assert m["agent-loop"]["origin"] == "raw/web/来源甲/AI_专题/某文/某文.md"     # concept 条目 origin 同步
    assert not (root / "raw/web/来源甲/AI_专题/某文/index.md").exists()


def test_rename_raw_titled_target_exists_skip(tmp_path):
    from compile import rename_raw_titled
    from test_raw_tags import _mk_raw_vault
    root, _ = _mk_raw_vault(tmp_path)
    (root / "raw/doc/some-id/d.md").write_text("占位", encoding="utf-8")        # 目标已占
    r = rename_raw_titled(root)
    assert r["renamed"] == 1
    assert r["skipped"] == [("raw/doc/some-id/index.md", "target-exists")]
    assert (root / "raw/doc/some-id/index.md").exists()                          # 保留待人工


def test_rename_raw_titled_no_title_keep(tmp_path, monkeypatch):
    from compile import rename_raw_titled
    import compile as C
    from test_raw_tags import _mk_raw_vault
    root, _ = _mk_raw_vault(tmp_path)
    monkeypatch.setattr(C, "derive_raw_title", lambda p: "")                     # 三级全空（安全网）
    r = rename_raw_titled(root)
    assert r["renamed"] == 0 and len(r["skipped"]) == 2
    assert (root / "raw/doc/some-id/index.md").exists()                          # 兜底保留 index.md
