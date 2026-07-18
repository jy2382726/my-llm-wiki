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


def test_check_markitdown_missing(tmp_path, monkeypatch):
    import ingest_front
    monkeypatch.setattr(ingest_front.shutil, "which", lambda name: None)
    assert ingest_front.check_markitdown() is False


def test_convert_markitdown_uses_utf8_env(tmp_path, monkeypatch):
    """验 subprocess 带 UTF-8 编码契约 + env（修 Windows 首崩 CPython#105312）。"""
    import ingest_front
    captured = {}
    class FakeResult:
        stdout = "# 转出的中文 md"
        stderr = ""
        returncode = 0
    def fake_run(cmd, **kw):
        kw["cmd"] = cmd  # 钉 cmd 进 kw 以便断言（subprocess.run 不接受 cmd= kwarg，靠 fake 捕获）
        captured["kw"] = kw
        return FakeResult()
    monkeypatch.setattr(ingest_front.subprocess, "run", fake_run)
    md, status, err = ingest_front.convert_markitdown(tmp_path / "x.docx")
    assert md == "# 转出的中文 md"
    assert status == "ok" and err is None
    assert captured["kw"]["encoding"] == "utf-8"
    assert captured["kw"]["errors"] == "replace"
    assert captured["kw"]["env"].get("PYTHONUTF8") == "1"
    assert captured["kw"]["env"].get("PYTHONIOENCODING") == "utf-8"
    assert captured["kw"]["cmd"][0] == "markitdown"


def test_convert_markitdown_failure_returns_error(tmp_path, monkeypatch):
    import ingest_front
    class FakeResult:
        stdout = ""
        stderr = "boom"
        returncode = 1
    monkeypatch.setattr(ingest_front.subprocess, "run", lambda *a, **k: FakeResult())
    md, status, err = ingest_front.convert_markitdown(tmp_path / "bad.docx")
    assert status == "failed" and md is None and "boom" in err


def test_docx_dispatched_to_markitdown(tmp_path, monkeypatch):
    """main 集成：docx → markitdown 分支（mock）。"""
    import ingest_front
    monkeypatch.setattr(ingest_front, "check_markitdown", lambda: True)
    class FakeResult:
        stdout, stderr, returncode = "# doc md", "", 0
    monkeypatch.setattr(ingest_front.subprocess, "run", lambda *a, **k: FakeResult())
    v = tmp_path / "vault"; v.mkdir()
    src = tmp_path / "in"; src.mkdir()
    (src / "a.docx").write_bytes(b"PK fake docx")
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 0
    import json
    idx = json.loads((v / ".ingest-in" / "_index.json").read_text(encoding="utf-8"))
    assert idx[0]["ext"] == ".docx" and idx[0]["status"] == "ok" and idx[0]["converter"] == "markitdown-local"


def test_single_failure_does_not_block_others(tmp_path, monkeypatch):
    """单份 markitdown 失败不阻塞其它份（Task 5 continue 行为）。
    从 Task 7 移入——它验的是本 task 的 markitdown continue，非 Task 7 的 converter_version。"""
    import ingest_front
    import json
    monkeypatch.setattr(ingest_front, "check_markitdown", lambda: True)
    calls = {"n": 0}
    class Flaky:
        stdout, stderr, returncode = "", "", 0
    def flaky_run(cmd, **kw):
        calls["n"] += 1
        if calls["n"] == 1:  # 第一份失败
            fl = Flaky(); fl.returncode = 1; fl.stderr = "boom"; return fl
        fl = Flaky(); fl.stdout = "# ok"; return fl
    monkeypatch.setattr(ingest_front.subprocess, "run", flaky_run)
    v = tmp_path / "vault"; v.mkdir()
    src = tmp_path / "in"; src.mkdir()
    (src / "a.docx").write_bytes(b"x"); (src / "b.docx").write_bytes(b"x")
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 0  # 不阻塞（部分 failed 仍 rc=0；全 failed 才 rc=2，Task 7 加）
    idx = json.loads((v / ".ingest-in" / "_index.json").read_text(encoding="utf-8"))
    statuses = sorted(e["status"] for e in idx)
    assert statuses == ["failed", "ok"]
