import json
from pathlib import Path
import pytest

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
    monkeypatch.setattr(ingest_front, "check_mineru_reachable", lambda timeout=5: False)  # 隔离网络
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
    monkeypatch.setattr(ingest_front, "check_mineru_reachable", lambda timeout=5: False)  # 隔离网络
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
    monkeypatch.setattr(ingest_front, "check_mineru_reachable", lambda timeout=5: False)  # 隔离网络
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


# ---------- Task 6: MinerU 在线分支 + INGEST_PDF_BACKEND 开关 + ping + magic 护栏 ----------


def test_mineru_mode_default_on(monkeypatch):
    """INGEST_PDF_BACKEND 未设 → 默认 mineru → True。"""
    import ingest_front
    monkeypatch.delenv("INGEST_PDF_BACKEND", raising=False)
    assert ingest_front.mineru_mode() is True


def test_mineru_mode_off_when_markitdown(monkeypatch):
    """INGEST_PDF_BACKEND=markitdown → False（关 MinerU，全本地）。"""
    import ingest_front
    monkeypatch.setenv("INGEST_PDF_BACKEND", "markitdown")
    assert ingest_front.mineru_mode() is False


def test_convert_mineru_returns_md(tmp_path, monkeypatch):
    """MinerU Agent 轻量 API 4 步异步（spike 实测真相）：
    POST 申请→PUT 上传→轮询 GET done→下载 GET md。
    Step1-3 urllib（mock urlopen 3 次按序返），Step4 CDN GET curl_cffi（mock get 返含中文 md）。
    钉 '中' UTF-8 解码（防 decode 改 ascii 仍过）。"""
    pytest.importorskip("curl_cffi")  # curl_cffi 装则跑（.venv 有），未装 clean skip（非 ImportError）
    import ingest_front
    import curl_cffi.requests  # Step4 CDN 分支依赖（dev 已装；隔离 urllib OpenSSL 被该 CDN 拒）
    monkeypatch.setattr(ingest_front.time, "sleep", lambda s: None)  # 跳过轮询等待

    class FakeResp:
        def __init__(self, body): self._body = body
        def read(self): return self._body
        def __enter__(self): return self
        def __exit__(self, *a): pass

    # urllib 3 步响应序列（Step1 POST JSON / Step2 PUT b"" / Step3 轮询 GET done JSON）
    steps = iter([
        b'{"code":0,"data":{"task_id":"tid-123","file_url":"https://oss.example.com/signed"}}',
        b"",
        b'{"code":0,"data":{"state":"done","markdown_url":"https://cdn.example.com/full.md"}}',
    ])

    def fake_urlopen(req, timeout=None):
        return FakeResp(next(steps))

    monkeypatch.setattr(ingest_front.urllib.request, "urlopen", fake_urlopen)

    # Step4 CDN GET 走 curl_cffi（convert_mineru 内 `from curl_cffi import requests as _cffi`，
    # _cffi 即 curl_cffi.requests 模块对象——patch 其 get 属性生效）
    class FakeCffiResp:
        def __init__(self, text): self.text = text
    def fake_cffi_get(url, timeout=None, impersonate=None):
        return FakeCffiResp("# pdf 内容 中")
    monkeypatch.setattr(curl_cffi.requests, "get", fake_cffi_get)

    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    md, status, err = ingest_front.convert_mineru(pdf)
    assert status == "ok" and err is None
    assert md is not None and "中" in md  # 钉 UTF-8 解码（\xe4\xb8\xad=中）
    assert "pdf" in md


def test_convert_mineru_rate_limited(tmp_path, monkeypatch):
    """POST 触 HTTP 429 → status=rate_limited（spike: IP 限频撞顶）。"""
    import ingest_front, urllib.error
    def raise_429(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, None)
    monkeypatch.setattr(ingest_front.urllib.request, "urlopen", raise_429)
    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    md, status, err = ingest_front.convert_mineru(pdf)
    assert status == "rate_limited" and md is None


def test_pdf_uses_markitdown_when_switch_off(tmp_path, monkeypatch):
    """INGEST_PDF_BACKEND=markitdown 时 pdf 走本地 markitdown，不触 MinerU。"""
    import ingest_front
    monkeypatch.setenv("INGEST_PDF_BACKEND", "markitdown")
    monkeypatch.setattr(ingest_front, "check_markitdown", lambda: True)
    class FakeResult:
        stdout, stderr, returncode = "# md fallback", "", 0
    monkeypatch.setattr(ingest_front.subprocess, "run", lambda *a, **k: FakeResult())
    called = {"urlopen": False}
    def bomb(req, timeout=None):
        called["urlopen"] = True
        raise AssertionError("不应触 MinerU")
    monkeypatch.setattr(ingest_front.urllib.request, "urlopen", bomb)
    v = tmp_path / "vault"; v.mkdir()
    src = tmp_path / "in"; src.mkdir()
    (src / "a.pdf").write_bytes(b"%PDF-1.4 fake")  # 真 PDF 头过 magic 护栏
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 0 and called["urlopen"] is False
    idx = json.loads((v / ".ingest-in" / "_index.json").read_text(encoding="utf-8"))
    assert idx[0]["converter"] == "markitdown-local"


def test_pdf_markitdown_fallback_records_converter_version(tmp_path, monkeypatch):
    """Task 7 concern fix：开关关（INGEST_PDF_BACKEND=markitdown）PDF 走 markitdown 回退分支，
    converter_version 必须非空（与 :248 主分支同源 _markitdown_version，钉死防回退）。"""
    import ingest_front
    monkeypatch.setenv("INGEST_PDF_BACKEND", "markitdown")
    monkeypatch.setattr(ingest_front, "check_markitdown", lambda: True)
    monkeypatch.setattr(ingest_front, "_markitdown_version", lambda: "0.0.1")
    class FR: stdout, stderr, returncode = "# md fallback", "", 0
    monkeypatch.setattr(ingest_front.subprocess, "run", lambda *a, **k: FR())
    v = tmp_path / "vault"; v.mkdir(); src = tmp_path / "in"; src.mkdir()
    (src / "a.pdf").write_bytes(b"%PDF-1.4 fake")  # 真 PDF 头过 magic 护栏
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 0
    idx = json.loads((v / ".ingest-in" / "_index.json").read_text(encoding="utf-8"))
    assert idx[0]["converter"] == "markitdown-local"
    assert idx[0]["converter_version"] == "0.0.1"  # 非空，与主分支同源


def test_sniff_blocks_fake_pdf(tmp_path, monkeypatch):
    """伪 PDF（.pdf 但文件头非 %PDF）→ unsupported，不送 MinerU（magic 护栏保护配额）。"""
    import ingest_front
    monkeypatch.setattr(ingest_front, "check_mineru_reachable", lambda timeout=5: True)
    v = tmp_path / "vault"; v.mkdir()
    src = tmp_path / "in"; src.mkdir()
    (src / "fake.pdf").write_text("我其实是纯文本", encoding="utf-8")  # 无 %PDF 头
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 2  # 0 ok（全 unsupported）→ rc=2 silent 全失败保护（Task 7）
    idx = json.loads((v / ".ingest-in" / "_index.json").read_text(encoding="utf-8"))
    assert idx[0]["status"] == "unsupported"
    assert "文件头" in idx[0]["quality_note"]


# ---------- Task 7: converter_version + 全 failed rc=2 silent 保护 ----------


def test_converter_version_recorded(tmp_path, monkeypatch):
    import ingest_front, json
    monkeypatch.setattr(ingest_front, "check_markitdown", lambda: True)
    monkeypatch.setattr(ingest_front, "check_mineru_reachable", lambda timeout=5: False)  # 隔离网络（review B I-1）
    monkeypatch.setattr(ingest_front, "_markitdown_version", lambda: "0.0.1")
    class FR: stdout, stderr, returncode = "# x", "", 0
    monkeypatch.setattr(ingest_front.subprocess, "run", lambda *a, **k: FR())
    v = tmp_path / "vault"; v.mkdir(); src = tmp_path / "in"; src.mkdir()
    (src / "a.docx").write_bytes(b"x")
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 0  # 有 ok，正常
    idx = json.loads((v / ".ingest-in" / "_index.json").read_text(encoding="utf-8"))
    assert idx[0]["converter_version"] == "0.0.1"


def test_all_failed_returns_nonzero(tmp_path, monkeypatch):
    """全 failed（0 ok）→ rc=2，防 silent 全失败（#7）。
    部分 failed 仍 rc=0（test_single_failure 验，已移 Task 5）。"""
    import ingest_front
    monkeypatch.setattr(ingest_front, "check_markitdown", lambda: True)
    monkeypatch.setattr(ingest_front, "check_mineru_reachable", lambda timeout=5: False)  # 隔离网络（review B I-1）
    class FR: stdout, stderr, returncode = "", "boom", 1
    monkeypatch.setattr(ingest_front.subprocess, "run", lambda *a, **k: FR())
    v = tmp_path / "vault"; v.mkdir(); src = tmp_path / "in"; src.mkdir()
    (src / "a.docx").write_bytes(b"x")
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 2  # 全 failed → 非 0
