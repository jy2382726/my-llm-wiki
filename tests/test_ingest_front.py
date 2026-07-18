import json
from pathlib import Path

# engine sys.path 由 tests/conftest.py 统一处理（不在此重复 insert）。


def test_clear_ingest_dir_wipes_and_creates(tmp_path):
    import ingest_front
    v = tmp_path
    d = v / ".ingest-in"
    d.mkdir()
    (d / "old.md").write_text("x", encoding="utf-8")
    ingest_front.clear_ingest_dir(v)
    assert d.exists() and list(d.iterdir()) == []  # 清空但目录还在


def test_unique_stem_on_name_collision(tmp_path):
    """同名异扩展输入（note.md + note.docx）暂存不互相覆盖：note→note-1→note-2（spec §5/§9 slug 冲突 -<n>）。"""
    import ingest_front
    d = tmp_path / ".ingest-in"; d.mkdir()
    assert ingest_front._unique_stem(d, "note") == "note"
    (d / "note.md").write_text("x", encoding="utf-8")
    assert ingest_front._unique_stem(d, "note") == "note-1"
    (d / "note-1.md").write_text("x", encoding="utf-8")
    assert ingest_front._unique_stem(d, "note") == "note-2"


def test_scan_recursive_skips_git(tmp_path):
    import ingest_front
    src = tmp_path / "src"
    (src / "sub").mkdir(parents=True)
    (src / "a.md").write_text("# a", encoding="utf-8")
    (src / "sub" / "b.md").write_text("# b", encoding="utf-8")
    (src / ".git").mkdir()
    (src / ".git" / "c.md").write_text("# c", encoding="utf-8")
    files = list(ingest_front.scan(src))
    rels = sorted(str(f.relative_to(src)).replace("\\", "/") for f in files)
    assert rels == ["a.md", "sub/b.md"]


def test_md_copied_and_unknown_unsupported(tmp_path, monkeypatch):
    import ingest_front
    v = tmp_path / "vault"
    (v / "raw" / "doc").mkdir(parents=True)
    src = tmp_path / "in"
    src.mkdir()
    (src / "note.md").write_text("# note", encoding="utf-8")
    (src / "weird.xyz").write_text("?", encoding="utf-8")
    # 屏蔽 markitdown/mineru 检测（Task 5/6 才接，骨架阶段 stub 成 unsupported）
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 0
    idx = json.loads((v / ".ingest-in" / "_index.json").read_text(encoding="utf-8"))
    by_ext = {e["ext"]: e["status"] for e in idx}
    assert by_ext[".md"] == "ok"
    assert by_ext[".xyz"] == "unsupported"
    assert (v / ".ingest-in").exists()
