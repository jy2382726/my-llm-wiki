import json, os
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
    """MinerU 精准解析 API 4 步（spec 2026-07-19 §3，全 curl_cffi）：
    POST file-urls/batch 申请 → PUT 上传 → GET 轮询 done → GET zip 解压 full.md。
    mock curl_cffi.requests 的 post/put/get 按步返；zip 用真 zipfile 构造含 full.md 的字节。"""
    pytest.importorskip("curl_cffi")
    import ingest_front
    import curl_cffi.requests
    monkeypatch.setattr(ingest_front.time, "sleep", lambda s: None)  # 跳过轮询等待

    import io, zipfile
    md_text = "# pdf 内容 中"
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("full.md", md_text)
    zip_bytes = zip_buf.getvalue()

    class FakeResp:
        def __init__(self, *, status_code=200, json_body=None, content=b""):
            self.status_code = status_code
            self._json = json_body
            self.content = content
        def json(self):
            return self._json

    calls = {"put_data": None}
    def fake_post(url, *, headers=None, json=None, timeout=None, impersonate=None):
        return FakeResp(json_body={"code": 0, "data": {
            "batch_id": "bid-1", "file_urls": ["https://oss.example.com/signed"]}})
    class FakeUrlen:
        # urllib.request.urlopen 返响应对象；convert_mineru 调 .read() 后丢弃。捕获 req.data 验上传字节。
        def read(self): return b""
    def fake_urlopen(req, timeout=None):
        calls["put_data"] = req.data
        return FakeUrlen()
    def fake_get(url, *, headers=None, timeout=None, impersonate=None):
        if "extract-results/batch" in url:  # Step 3 轮询
            return FakeResp(json_body={"code": 0, "data": {"extract_result": [
                {"state": "done", "full_zip_url": "https://cdn.example.com/r.zip"}]}})
        return FakeResp(content=zip_bytes)  # Step 4 下载 zip

    monkeypatch.setattr(curl_cffi.requests, "post", fake_post)
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)  # Step 2 PUT 改 urllib（R1 fix）
    monkeypatch.setattr(curl_cffi.requests, "get", fake_get)

    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake content")
    md, status, err, _ = ingest_front.convert_mineru(pdf, "fake-token", "vlm")
    assert status == "ok" and err is None, f"err={err}"
    assert md == md_text and "中" in md  # 钉 UTF-8 解码
    assert calls["put_data"] == b"%PDF-1.4 fake content"  # 验 PUT 上传了文件字节


def test_convert_mineru_returns_md_and_images(tmp_path, monkeypatch):
    """BL-24: convert_mineru 返回 4-tuple，images dict 含 zip 内 images/* 全部（含 orphan）。"""
    pytest.importorskip("curl_cffi")
    import ingest_front
    import curl_cffi.requests
    monkeypatch.setattr(ingest_front.time, "sleep", lambda s: None)

    import io, zipfile
    pdf = tmp_path / "x.pdf"; pdf.write_bytes(b"%PDF-1.4 fake")
    md_text = "# t\n![](images/a.jpg) ![](images/b.png)"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("full.md", md_text)
        zf.writestr("images/a.jpg", b"JPGDATA")
        zf.writestr("images/b.png", b"PNGDATA")
        zf.writestr("images/orphan.jpg", b"ORPHAN")  # orphan：zip 有但 md 无引用
    zip_bytes = buf.getvalue()

    class FakeResp:
        def __init__(self, *, status_code=200, json_body=None, content=b""):
            self.status_code = status_code
            self._json = json_body
            self.content = content
        def json(self):
            return self._json

    def fake_post(url, *, headers=None, json=None, timeout=None, impersonate=None):
        return FakeResp(json_body={"code": 0, "data": {
            "batch_id": "b", "file_urls": ["https://oss.example.com/signed"]}})
    class FakeUrlen:
        def read(self): return b""
    def fake_urlopen(req, timeout=None):
        return FakeUrlen()
    def fake_get(url, *, headers=None, timeout=None, impersonate=None):
        if "extract-results/batch" in url:
            return FakeResp(json_body={"code": 0, "data": {"extract_result": [
                {"state": "done", "full_zip_url": "https://cdn.example.com/r.zip"}]}})
        return FakeResp(content=zip_bytes)

    monkeypatch.setattr(curl_cffi.requests, "post", fake_post)
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    monkeypatch.setattr(curl_cffi.requests, "get", fake_get)

    md, status, err, images = ingest_front.convert_mineru(pdf, "tok", "vlm")
    assert status == "ok"
    assert md == md_text
    assert set(images.keys()) == {"a.jpg", "b.png", "orphan.jpg"}  # 全部 images/* 提取（含 orphan）
    assert images["a.jpg"] == b"JPGDATA"
    assert images["b.png"] == b"PNGDATA"
    assert images["orphan.jpg"] == b"ORPHAN"


def test_convert_mineru_rate_limited(tmp_path, monkeypatch):
    """curl_cffi 不抛 HTTPError（仿 requests），429 靠 status_code 判 → rate_limited。"""
    pytest.importorskip("curl_cffi")
    import ingest_front
    import curl_cffi.requests
    class FakeResp:
        status_code = 429
        def json(self): return {"code": 0}
    monkeypatch.setattr(curl_cffi.requests, "post",
        lambda *a, **k: FakeResp())
    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    md, status, err, _ = ingest_front.convert_mineru(pdf, "fake-token", "vlm")
    assert status == "rate_limited" and md is None


def test_convert_mineru_polls_through_converting(tmp_path, monkeypatch):
    """轮询遇 converting（精准解析独有态）不退出，继续轮询到 done。"""
    pytest.importorskip("curl_cffi")
    import ingest_front, curl_cffi.requests, io, zipfile
    monkeypatch.setattr(ingest_front.time, "sleep", lambda s: None)
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf: zf.writestr("full.md", "# ok")
    zb = zip_buf.getvalue()
    states = iter([
        {"state": "pending"},
        {"state": "running"},
        {"state": "converting"},  # 精准解析格式转换中——不能误退出
        {"state": "done", "full_zip_url": "https://cdn.example.com/r.zip"},
    ])
    class FR:
        def __init__(self, body=None, content=b""):
            self.status_code = 200; self._body = body; self.content = content
        def json(self): return self._body
    monkeypatch.setattr(curl_cffi.requests, "post", lambda *a, **k: FR(
        {"code": 0, "data": {"batch_id": "b", "file_urls": ["https://oss/x"]}}))
    class _FU:  # urllib urlopen 响应（Step 2 PUT R1 fix）
        def read(self): return b""
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=None: _FU())
    monkeypatch.setattr(curl_cffi.requests, "get", lambda url, **k: FR(
        {"code": 0, "data": {"extract_result": [next(states)]}}) if "extract-results" in url else FR(content=zb))
    pdf = tmp_path / "x.pdf"; pdf.write_bytes(b"%PDF-1.4 x")
    md, status, err, _ = ingest_front.convert_mineru(pdf, "t", "vlm")
    assert status == "ok" and md == "# ok", f"err={err}"


def test_convert_mineru_zip_fullmd_in_subdir(tmp_path, monkeypatch):
    """full.md 在 zip 子目录（如 images/ 同级或子路径）→ endswith 回退命中。"""
    pytest.importorskip("curl_cffi")
    import ingest_front, curl_cffi.requests, io, zipfile
    monkeypatch.setattr(ingest_front.time, "sleep", lambda s: None)
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("layout.json", "{}")
        zf.writestr("auto/018e/full.md", "# 子目录里的 md")  # 非根 full.md
    zb = zip_buf.getvalue()
    class FR:
        def __init__(self, body=None, content=b""):
            self.status_code = 200; self._body = body; self.content = content
        def json(self): return self._body
    monkeypatch.setattr(curl_cffi.requests, "post", lambda *a, **k: FR(
        {"code": 0, "data": {"batch_id": "b", "file_urls": ["https://oss/x"]}}))
    class _FU:  # urllib urlopen 响应（Step 2 PUT R1 fix）
        def read(self): return b""
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout=None: _FU())
    monkeypatch.setattr(curl_cffi.requests, "get", lambda url, **k: FR(
        {"code": 0, "data": {"extract_result": [
            {"state": "done", "full_zip_url": "https://cdn/r.zip"}]}}) if "extract-results" in url else FR(content=zb))
    pdf = tmp_path / "x.pdf"; pdf.write_bytes(b"%PDF-1.4 x")
    md, status, err, _ = ingest_front.convert_mineru(pdf, "t", "vlm")
    assert status == "ok" and md == "# 子目录里的 md", f"err={err}"


def test_convert_mineru_token_err_mapped(tmp_path, monkeypatch):
    """精准解析业务错误 code != 0 → _map_mineru_err 中文提示（A0202 token 无效）。"""
    pytest.importorskip("curl_cffi")
    import ingest_front, curl_cffi.requests
    class FR:
        status_code = 200
        def json(self): return {"code": "A0202", "msg": "token error"}
    monkeypatch.setattr(curl_cffi.requests, "post", lambda *a, **k: FR())
    pdf = tmp_path / "x.pdf"; pdf.write_bytes(b"%PDF-1.4 x")
    md, status, err, _ = ingest_front.convert_mineru(pdf, "bad-token", "vlm")
    assert status == "failed" and md is None
    assert "token" in err and "MINERU_API_KEY" in err  # _map_mineru_err 映射


def test_convert_mineru_missing_curl_cffi_friendly(monkeypatch, tmp_path):
    """BL-33: curl_cffi 缺失 → except ModuleNotFoundError 返友好提示（非传播给调用方）。

    import 移进 try 内后，缺失走 except ModuleNotFoundError 返「MinerU 需 curl_cffi：pip install...」。
    旧 import 在 try 外时此 except 是死代码，缺失直接传播 ModuleNotFoundError 给调用方。"""
    import builtins, sys
    import ingest_front
    # 阻断 curl_cffi import（模拟未装）+ 清已缓存模块（否则 from-import 走缓存不调 __import__）
    real_import = builtins.__import__
    def fake_import(name, *a, **k):
        if name == "curl_cffi" or name.startswith("curl_cffi."):
            raise ModuleNotFoundError(f"No module named '{name}'")
        return real_import(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", fake_import)
    for mod in [m for m in list(sys.modules) if m == "curl_cffi" or m.startswith("curl_cffi.")]:
        monkeypatch.delitem(sys.modules, mod, raising=False)
    pdf = tmp_path / "f.pdf"; pdf.write_bytes(b"%PDF-1.4 test")
    md, status, err, imgs = ingest_front.convert_mineru(pdf, "tok", "vlm")
    assert status == "failed"
    assert md is None
    assert imgs == {}
    assert "curl_cffi" in err
    assert "pip install curl_cffi" in err  # 友好提示含安装指引


def test_convert_mineru_timeout_message(tmp_path, monkeypatch):
    """BL-22: POST 抛 curl_cffi Timeout → status=failed + err 含「超时」方向可辨。
    patch 模块级 curl_cffi.requests.post（_cffi 是其函数内引用，patch 等效——见 test:202 惯例）。"""
    pytest.importorskip("curl_cffi")
    import ingest_front, curl_cffi.requests
    from curl_cffi.requests.exceptions import Timeout as _CffiTimeout
    def boom(*a, **k):
        raise _CffiTimeout("connect timed out")
    monkeypatch.setattr(curl_cffi.requests, "post", boom)
    pdf = tmp_path / "x.pdf"; pdf.write_bytes(b"%PDF-1.4 x")
    md, status, err, _ = ingest_front.convert_mineru(pdf, "tok", "vlm")
    assert status == "failed" and md is None
    assert "超时" in err  # 细分文案，非「MinerU 异常」兜底


def test_convert_mineru_connerror_message(tmp_path, monkeypatch):
    """BL-22: POST 抛 curl_cffi ConnectionError → status=failed + err 含「不可达」方向可辨。
    ConnectionError 含 DNSError 等子类，一把抓够（brief L22）。"""
    pytest.importorskip("curl_cffi")
    import ingest_front, curl_cffi.requests
    from curl_cffi.requests.exceptions import ConnectionError as _CffiConnError
    def boom(*a, **k):
        raise _CffiConnError("dns fail")
    monkeypatch.setattr(curl_cffi.requests, "post", boom)
    pdf = tmp_path / "x.pdf"; pdf.write_bytes(b"%PDF-1.4 x")
    md, status, err, _ = ingest_front.convert_mineru(pdf, "tok", "vlm")
    assert status == "failed" and md is None
    assert "不可达" in err  # 细分文案，非「MinerU 异常」兜底


def test_pdf_uses_markitdown_when_switch_off(tmp_path, monkeypatch):
    """INGEST_PDF_BACKEND=markitdown 时 pdf 走本地 markitdown，不触 MinerU（convert_mineru 不应被调）。"""
    import ingest_front
    monkeypatch.setenv("INGEST_PDF_BACKEND", "markitdown")
    monkeypatch.setattr(ingest_front, "check_markitdown", lambda: True)
    class FakeResult:
        stdout, stderr, returncode = "# md fallback", "", 0
    monkeypatch.setattr(ingest_front.subprocess, "run", lambda *a, **k: FakeResult())
    bombed = {"hit": False}
    def bomb(*a, **k):
        bombed["hit"] = True; raise AssertionError("开关关不应触 MinerU")
    monkeypatch.setattr(ingest_front, "convert_mineru", bomb)  # 不再 mock urllib（Task 3 删 import）
    v = tmp_path / "vault"; v.mkdir(); src = tmp_path / "in"; src.mkdir()
    (src / "a.pdf").write_bytes(b"%PDF-1.4 fake")  # 真 PDF 头过 magic 护栏
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 0 and bombed["hit"] is False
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
    assert rc == 0  # 全 unsupported（无 failed）→ rc=0 + warning（BL-21 收窄，旧 rc=2 已废）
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


# ---------- BL-21: rc=2 触发语义收窄（全 unsupported 走 rc=0 + warning）----------


def test_rc0_when_all_unsupported(tmp_path, monkeypatch, capsys):
    """BL-21: 全 unsupported（无 failed）→ rc=0 + stderr warning（不再误触发 rc=2）。"""
    import ingest_front
    monkeypatch.setattr(ingest_front, "check_mineru_reachable", lambda timeout=5: False)  # 隔离网络
    v = tmp_path / "vault"; v.mkdir(); src = tmp_path / "in"; src.mkdir()
    (src / "a.xyz").write_bytes(b"x")  # 未知扩展名 → else 分支 unsupported
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 0  # 全 unsupported（无 failed）→ rc=0，不再误 rc=2
    err = capsys.readouterr().err.lower()
    assert "份 unsupported" in err  # 精确钉 BL-21 unsupported warning 文案「N 份 unsupported」（前置 markitdown/token/reachable warning 不含此短语）


def test_rc0_partial_failure(tmp_path, monkeypatch):
    """BL-21: 部分 failed（有 ok）→ rc=0（rc=2 仅全 failed 触发，单份失败不阻塞）。"""
    import ingest_front
    monkeypatch.setattr(ingest_front, "check_markitdown", lambda: True)
    monkeypatch.setattr(ingest_front, "check_mineru_reachable", lambda timeout=5: False)  # 隔离网络
    class FR: stdout, stderr, returncode = "", "boom", 1  # docx → failed
    monkeypatch.setattr(ingest_front.subprocess, "run", lambda *a, **k: FR())
    v = tmp_path / "vault"; v.mkdir(); src = tmp_path / "in"; src.mkdir()
    (src / "a.docx").write_bytes(b"x")                   # failed（markitdown returncode=1）
    (src / "b.md").write_text("# ok", encoding="utf-8")  # ok（copy 分支，不经 subprocess）
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 0  # 有 ok → rc=0


# ---------- Task 2: 配置参数 + main token/reachable/model + version ----------


def test_mineru_branch_skipped_when_token_missing(tmp_path, monkeypatch, capsys):
    """mineru 模式但缺 MINERU_API_KEY → PDF/图片分支整支跳过（failed + 提示），不调 convert_mineru。"""
    import ingest_front
    monkeypatch.delenv("INGEST_PDF_BACKEND", raising=False)  # 默认 mineru
    monkeypatch.delenv("MINERU_API_KEY", raising=False)
    # 隔离 .env 注入：main() 调 _load_dotenv 会从 Skill .env 重新注入 MINERU_API_KEY，
    # 单 delenv 不够（开发机配了 .env 时被绕过）→ mock _read_mineru_token 强制 token 缺失，
    # 使测试在「有 .env」与「无 .env」环境都确定通过（finishing 合并验证发现，预存 BL-3 隔离 bug）。
    monkeypatch.setattr(ingest_front, "_read_mineru_token", lambda: "")
    monkeypatch.setattr(ingest_front, "check_mineru_reachable", lambda timeout=5: True)  # 网络通
    bombed = {"hit": False}
    def bomb(*a, **k):
        bombed["hit"] = True; raise AssertionError("缺 token 不应调 convert_mineru")
    monkeypatch.setattr(ingest_front, "convert_mineru", bomb)
    v = tmp_path / "vault"; v.mkdir(); src = tmp_path / "in"; src.mkdir()
    (src / "a.pdf").write_bytes(b"%PDF-1.4 real")  # 真 PDF 头过 magic 护栏
    rc = ingest_front.main([str(src), str(v)])
    assert rc == 2  # 全 failed（跳过）→ rc=2 silent 保护
    assert bombed["hit"] is False
    idx = json.loads((v / ".ingest-in" / "_index.json").read_text(encoding="utf-8"))
    assert idx[0]["status"] == "failed" and idx[0]["converter"] == "mineru-online"
    assert "MINERU_API_KEY" in idx[0]["quality_note"]
    err = capsys.readouterr().err
    assert "MINERU_API_KEY" in err  # 启动 warning


def test_mineru_model_default_vlm_overridable(monkeypatch):
    """MINERU_MODEL 默认 vlm；=pipeline 覆盖。测 helper 本身（Task 1 已定义）。"""
    import ingest_front
    monkeypatch.delenv("MINERU_MODEL", raising=False)
    assert ingest_front._read_mineru_model() == "vlm"
    monkeypatch.setenv("MINERU_MODEL", "pipeline")
    assert ingest_front._read_mineru_model() == "pipeline"


# ---------- .env 配置加载（MinerU token，Skill 级）----------


def test_load_dotenv_reads_env(tmp_path, monkeypatch):
    """_load_dotenv 读 .env 注入 os.environ（去引号 + 跳注释/空行/无等号）。"""
    import ingest_front
    env_file = tmp_path / ".env"
    env_file.write_text(
        '# comment line\n\nMINERU_TEST_KEY="value-123"\nMINERU_TEST_BARE=bare\nNO_EQUALS_LINE\n',
        encoding="utf-8")
    monkeypatch.delenv("MINERU_TEST_KEY", raising=False)
    monkeypatch.delenv("MINERU_TEST_BARE", raising=False)
    try:
        ingest_front._load_dotenv(env_file)
        assert os.environ.get("MINERU_TEST_KEY") == "value-123"
        assert os.environ.get("MINERU_TEST_BARE") == "bare"
    finally:
        os.environ.pop("MINERU_TEST_KEY", None)
        os.environ.pop("MINERU_TEST_BARE", None)


def test_load_dotenv_shell_env_priority(tmp_path, monkeypatch):
    """shell env 优先：_load_dotenv 不覆盖已设的 env（用户 shell export 不被 .env 覆盖）。"""
    import ingest_front
    env_file = tmp_path / ".env"
    env_file.write_text("MINERU_TEST_PRIOR=from-file\n", encoding="utf-8")
    monkeypatch.setenv("MINERU_TEST_PRIOR", "from-shell")  # monkeypatch 测试后自动还原
    ingest_front._load_dotenv(env_file)
    assert os.environ.get("MINERU_TEST_PRIOR") == "from-shell"  # shell 优先，未被 .env 覆盖


def test_load_dotenv_missing_file_no_crash(tmp_path):
    """无 .env 静默不崩（向后兼容：用户没建 .env 仍靠 shell env）。"""
    import ingest_front
    ingest_front._load_dotenv(tmp_path / "nonexistent.env")  # 不抛即过


# ---------- Task 6: BL-25 _ensure_utf8_stdio 三脚本内联 ----------


def test_ensure_utf8_stdio_swallows_attribute_error(monkeypatch):
    """BL-25: stream 无 reconfigure（AttributeError）→ 不崩。"""
    import ingest_front
    class FakeStream:
        encoding = "ascii"
        # 无 reconfigure 方法
    monkeypatch.setattr(ingest_front.sys, "stdout", FakeStream())
    monkeypatch.setattr(ingest_front.sys, "stderr", FakeStream())
    ingest_front._ensure_utf8_stdio()  # 不抛


def test_ensure_utf8_stdio_swallows_value_error(monkeypatch):
    """BL-25: reconfigure 抛 ValueError → 不崩。"""
    import ingest_front
    class BadStream:
        def reconfigure(self, **kw): raise ValueError("bad encoding")
    monkeypatch.setattr(ingest_front.sys, "stdout", BadStream())
    monkeypatch.setattr(ingest_front.sys, "stderr", BadStream())
    ingest_front._ensure_utf8_stdio()


def test_ensure_utf8_stdio_swallows_oserror(monkeypatch):
    """BL-25: reconfigure 抛 OSError（已关闭/管道）→ 不崩。"""
    import ingest_front
    class ClosedStream:
        def reconfigure(self, **kw): raise OSError("stream closed")
    monkeypatch.setattr(ingest_front.sys, "stdout", ClosedStream())
    monkeypatch.setattr(ingest_front.sys, "stderr", ClosedStream())
    ingest_front._ensure_utf8_stdio()


# ---------- Task 9: BL-24 main 落盘 + 改链 + _entry.images_count ----------


def test_mineru_main_lands_images_and_rewrites_links(tmp_path, monkeypatch):
    """BL-24: main ok 分支落 <stem>.images/ + md 链接改写 images/→<stem>.images/。"""
    import ingest_front
    # mock convert_mineru 返 md + 2 images（同 Task 8 mock，直接 monkeypatch convert_mineru）
    md = "# t\n![](images/a.jpg)"
    monkeypatch.setattr(ingest_front, "convert_mineru",
                        lambda f, t, m: (md, "ok", None, {"a.jpg": b"JPGDATA"}))
    monkeypatch.setattr(ingest_front, "check_mineru_reachable", lambda timeout=5: True)
    monkeypatch.setattr(ingest_front, "_read_mineru_token", lambda: "tok")
    pdf = tmp_path / "in.pdf"; pdf.write_bytes(b"%PDF-1.4 fake")
    vault = tmp_path / "vault"; vault.mkdir()
    rc = ingest_front.main([str(pdf), str(vault)])
    assert rc == 0
    stem = "in"
    assert (vault / ".ingest-in" / f"{stem}.images" / "a.jpg").read_bytes() == b"JPGDATA"
    md_out = (vault / ".ingest-in" / f"{stem}.md").read_text(encoding="utf-8")
    assert f"{stem}.images/a.jpg" in md_out
    assert "images/a.jpg" not in md_out.replace(f"{stem}.images/a.jpg", "")  # 原链接已改
    # I-1（BL-24 review）：_entry.images_count 入 _index.json（A6 关键产出，须有断言防回归）
    import json
    idx = json.loads((vault / ".ingest-in" / "_index.json").read_text(encoding="utf-8"))
    assert idx[0]["images_count"] == 1


def test_rewrite_image_links_only_image_syntax():
    """BL-24 D6: 仅改 ![](images/…) 图片语法，不碰正文 images/ 字面。"""
    import ingest_front
    md = '见 ![](images/a.jpg) 与 images/ 目录说明'
    out = ingest_front._rewrite_image_links(md, "stem.images")
    assert "stem.images/a.jpg" in out        # 图片语法已改
    assert "images/ 目录说明" in out           # 正文字面未动


# ---------- Task 11: BL-24 扩展 place_raw_images（agent 搬 .ingest-in 图到 raw）----------


def test_place_raw_images_lands_to_b2_dir(tmp_path):
    """BL-24 扩展：.ingest-in/<stem>.images/{a.jpg,b.png} + raw/doc/<id>/index.md
    （含 <stem>.images/<file> 链）→ place_raw_images → raw/doc/<id>/images/ 落盘
    + index.md 图链规整成裸 images/<file>（B2 目录式 index.md + 同目录 images/）。"""
    import ingest_front
    v = tmp_path / "vault"
    stem = "note"
    raw_id = "note-2026"
    # .ingest-in 暂存图（BL-24 main 已落盘）
    img_dir = v / ".ingest-in" / f"{stem}.images"
    img_dir.mkdir(parents=True)
    (img_dir / "a.jpg").write_bytes(b"JPGDATA")
    (img_dir / "b.png").write_bytes(b"PNGDATA")
    # agent 已写 B2 目录式 raw md（图链暂带 <stem>.images/ 前缀——agent 拷 md 时原样带过来）
    raw_dir = v / "raw" / "doc" / raw_id
    raw_dir.mkdir(parents=True)
    (raw_dir / "index.md").write_text(
        f"# t\n![]({stem}.images/a.jpg) ![]({stem}.images/b.png)", encoding="utf-8")
    # 调 helper
    n = ingest_front.place_raw_images(v, stem, "doc", raw_id)
    # 落盘 2 图
    assert n == 2
    assert (raw_dir / "images" / "a.jpg").read_bytes() == b"JPGDATA"
    assert (raw_dir / "images" / "b.png").read_bytes() == b"PNGDATA"
    # 图链规整成裸 images/（剥 stem 前缀）
    md_out = (raw_dir / "index.md").read_text(encoding="utf-8")
    assert "![](images/a.jpg)" in md_out
    assert "![](images/b.png)" in md_out
    assert f"{stem}.images/" not in md_out  # stem 前缀已剥


def test_place_raw_images_normalizes_legacy_bare_images(tmp_path):
    """遗留裸 images/<file> 链（无 stem 前缀）→ 规整后仍是裸 images/<file>（不误伤，无双重前缀）。"""
    import ingest_front
    v = tmp_path / "vault"
    stem = "note"
    raw_id = "r1"
    img_dir = v / ".ingest-in" / f"{stem}.images"
    img_dir.mkdir(parents=True)
    (img_dir / "x.jpg").write_bytes(b"X")
    raw_dir = v / "raw" / "doc" / raw_id
    raw_dir.mkdir(parents=True)
    # index.md 含遗留裸 images/ 链（agent 拷旧 md 未加 stem 前缀）
    (raw_dir / "index.md").write_text("# t\n![](images/x.jpg)", encoding="utf-8")
    n = ingest_front.place_raw_images(v, stem, "doc", raw_id)
    assert n == 1
    md_out = (raw_dir / "index.md").read_text(encoding="utf-8")
    assert md_out == "# t\n![](images/x.jpg)"  # 仍裸 images/，无 stem.images/images/ 双重前缀


def test_place_raw_images_stem_with_space_and_paren(tmp_path):
    """BL-34：stem 含空格 + ) 时 <stem>.images/<file> 图链须规整成裸 images/<file>。
    旧正则 [^)\\s]* 在空格/) 截断 → 匹配失败 → 图链不规整、raw 图断。"""
    import ingest_front
    v = tmp_path / "vault"
    stem = "Agent Skill开发与Harness驾驭工程实战课件(4)"
    raw_id = "agent-skill-harness"
    img_dir = v / ".ingest-in" / f"{stem}.images"
    img_dir.mkdir(parents=True)
    (img_dir / "a.jpg").write_bytes(b"JPGDATA")
    raw_dir = v / "raw" / "doc" / raw_id
    raw_dir.mkdir(parents=True)
    (raw_dir / "index.md").write_text(
        f"# t\n![]({stem}.images/a.jpg)", encoding="utf-8")
    n = ingest_front.place_raw_images(v, stem, "doc", raw_id)
    assert n == 1
    assert (raw_dir / "images" / "a.jpg").read_bytes() == b"JPGDATA"
    md_out = (raw_dir / "index.md").read_text(encoding="utf-8")
    assert "![](images/a.jpg)" in md_out
    assert f"{stem}.images/" not in md_out   # stem 前缀已剥


def test_place_raw_images_does_not_cross_link_boundary(tmp_path):
    """BL-34 修复回归测：同行两图链时，正则前缀 (?:(?!]\().)*? 负向前瞻 ]( 防止 re.sub 跨链静默删除。
    场景：第一链 ![](diagrams/flow.png)（非 images/）+ 第二链 <stem>.images/x.jpg（需规整）；
    旧正则 .*? 会跨过第一链的 ) 甚至第二链的 ]( → 第一链被吞；新正则停在 ]( → 两链都保留。"""
    import ingest_front
    v = tmp_path / "vault"
    stem = "doc-with-two-images"
    raw_id = "two-img-test"
    img_dir = v / ".ingest-in" / f"{stem}.images"
    img_dir.mkdir(parents=True)
    (img_dir / "flow.png").write_bytes(b"PNG")
    (img_dir / "x.jpg").write_bytes(b"JPG")
    raw_dir = v / "raw" / "doc" / raw_id
    raw_dir.mkdir(parents=True)
    # 同行两图链：第一链非 images/（该保留），第二链需规整
    (raw_dir / "index.md").write_text(
        "![](diagrams/flow.png) ![](stem.images/x.jpg)", encoding="utf-8")
    n = ingest_front.place_raw_images(v, stem, "doc", raw_id)
    assert n == 2
    md_out = (raw_dir / "index.md").read_text(encoding="utf-8")
    # 关键断言：第一链仍存在（未吞）
    assert "![](diagrams/flow.png)" in md_out
    # 第二链已规整成裸 images/
    assert "![](images/x.jpg)" in md_out
    # 旧前缀已剥
    assert "stem.images/" not in md_out


def test_place_raw_images_noop_when_no_images(tmp_path):
    """.ingest-in/<stem>.images/ 不存在 → no-op，返 0，不建 raw/<id>/images/、不改 md。"""
    import ingest_front
    v = tmp_path / "vault"
    raw_id = "r2"
    raw_dir = v / "raw" / "doc" / raw_id
    raw_dir.mkdir(parents=True)
    (raw_dir / "index.md").write_text("# t\n正文无图", encoding="utf-8")
    # .ingest-in/<stem>.images/ 不存在（images_count==0 时 agent 写扁平 raw/<id>.md，
    # 本 helper 不应被调；即使误调也安全 no-op）
    n = ingest_front.place_raw_images(v, "note", "doc", raw_id)
    assert n == 0
    assert not (raw_dir / "images").exists()  # 不建空目录
    # md 未动
    assert (raw_dir / "index.md").read_text(encoding="utf-8") == "# t\n正文无图"


def test_place_raw_images_other_type(tmp_path):
    """raw_type 路由非 doc 硬编码：raw_type=web → raw/web/<id>/images/ 落点。"""
    import ingest_front
    v = tmp_path / "vault"
    stem = "url-cap"
    raw_id = "web-r1"
    img_dir = v / ".ingest-in" / f"{stem}.images"
    img_dir.mkdir(parents=True)
    (img_dir / "p.jpg").write_bytes(b"P")
    raw_dir = v / "raw" / "web" / raw_id
    raw_dir.mkdir(parents=True)
    (raw_dir / "index.md").write_text(
        f"# t\n![]({stem}.images/p.jpg)", encoding="utf-8")
    n = ingest_front.place_raw_images(v, stem, "web", raw_id)
    assert n == 1
    assert (raw_dir / "images" / "p.jpg").read_bytes() == b"P"
    assert "![](images/p.jpg)" in (raw_dir / "index.md").read_text(encoding="utf-8")


def test_place_raw_images_preserves_line_endings(tmp_path):
    """BL-24 扩展（Task 12 review concern#2）：place_raw_images 重写图链 byte-preserving，
    不把 LF→CRLF（Windows read_text/write_text 会污染行尾；read_bytes/write_bytes 不翻转）。"""
    import ingest_front
    v = tmp_path / "vault"
    stem = "doc-lf"
    (v / ".ingest-in" / f"{stem}.images").mkdir(parents=True)
    (v / ".ingest-in" / f"{stem}.images" / "a.jpg").write_bytes(b"JPG")
    raw_dir = v / "raw" / "doc" / stem
    raw_dir.mkdir(parents=True)
    index_md = raw_dir / "index.md"
    index_md.write_bytes(b"# t\n![](stem.images/a.jpg)\nbody line\n")  # LF 字节
    n = ingest_front.place_raw_images(v, stem, "doc", stem)
    assert n == 1
    out = index_md.read_bytes()
    assert b"\r\n" not in out                       # 无 CRLF 污染
    assert b"![](images/a.jpg)" in out              # 链改写对


# ---------- BL-30：可选测试增强四条（_ensure_utf8_stdio spy / CLI smoke / CRLF 保持 / place 端到端）----------


def test_ensure_utf8_stdio_happy_path_calls_reconfigure(monkeypatch):
    """BL-25 M1 / BL-30 ①：happy-path——reconfigure 可用时确实被调（encoding=utf-8）。
    现有 3 异常兜底测只验「不崩」；本测钉死「成功时真调了 reconfigure」——函数体若被掏空
    （改成 pass）异常测照样过，但 UTF-8 修正功能丢了，本测抓此回归。"""
    import ingest_front
    calls = []

    class SpyStream:
        def reconfigure(self, **kw):
            calls.append(kw)

    monkeypatch.setattr(ingest_front.sys, "stdout", SpyStream())
    monkeypatch.setattr(ingest_front.sys, "stderr", SpyStream())
    ingest_front._ensure_utf8_stdio()
    assert len(calls) == 2  # stdout + stderr 各一次
    assert all(c == {"encoding": "utf-8", "errors": "replace"} for c in calls)


def test_place_raw_images_cli_routes_and_lands(tmp_path):
    """BL-24 ext M1 / BL-30 ②：--place-raw-images CLI 子命令路由可达——main 解析 argv →
    调 helper → rc=0 + 图落 raw + 链改写。helper 5 直调测不覆盖 main L361-367 的路由/参数解析。"""
    import ingest_front
    v = tmp_path / "vault"
    stem = "cli-doc"
    raw_id = "cli-r1"
    (v / ".ingest-in" / f"{stem}.images").mkdir(parents=True)
    (v / ".ingest-in" / f"{stem}.images" / "a.jpg").write_bytes(b"JPG")
    raw_dir = v / "raw" / "doc" / raw_id
    raw_dir.mkdir(parents=True)
    (raw_dir / "index.md").write_text(f"# t\n![]({stem}.images/a.jpg)", encoding="utf-8")
    rc = ingest_front.main(["--place-raw-images", str(v), stem, "doc", raw_id])
    assert rc == 0
    assert (raw_dir / "images" / "a.jpg").read_bytes() == b"JPG"
    assert "![](images/a.jpg)" in (raw_dir / "index.md").read_text(encoding="utf-8")


def test_place_raw_images_cli_bad_args_returns_1(capsys):
    """BL-30 ② 补充：参数数错（len(argv) != 5）→ rc=1 + stderr usage。钉 main 参数解析边界。"""
    import ingest_front
    rc = ingest_front.main(["--place-raw-images", "v", "stem", "doc"])  # 4 个（少 raw_id）
    assert rc == 1
    assert "用法" in capsys.readouterr().err


def test_place_raw_images_preserves_crlf(tmp_path):
    """BL-24 ext M3 / BL-30 ③：CRLF 行尾 byte-preserving——helper 不归一行尾（CRLF→CRLF）。
    与 preserves_line_endings（LF→LF）互补，钉死双向契约：堵「主动归一行尾」回归（有人受
    BL-26 归一思路误导给 helper 加 md.replace(\\r\\n,\\n)——LF 测抓不到，因 LF 输入归一后仍 LF；
    本测 CRLF 输入被归一成 LF 即报：assert b"\\r\\n" in out 失败）。"""
    import ingest_front
    v = tmp_path / "vault"
    stem = "doc-crlf"
    (v / ".ingest-in" / f"{stem}.images").mkdir(parents=True)
    (v / ".ingest-in" / f"{stem}.images" / "a.jpg").write_bytes(b"JPG")
    raw_dir = v / "raw" / "doc" / stem
    raw_dir.mkdir(parents=True)
    index_md = raw_dir / "index.md"
    index_md.write_bytes(b"# t\r\n![](stem.images/a.jpg)\r\nbody line\r\n")  # CRLF 字节
    n = ingest_front.place_raw_images(v, stem, "doc", stem)
    assert n == 1
    out = index_md.read_bytes()
    assert b"![](images/a.jpg)" in out               # 链改写对
    assert b"\r\r\n" not in out                       # 无双重污染
    assert out.count(b"\r\n") == out.count(b"\n")     # 换行仍全 CRLF（未被翻成裸 LF / 未归一）


def test_place_raw_images_end_to_end_main_to_raw(tmp_path, monkeypatch):
    """BL-24 ext I2 / BL-30 ④：真端到端——main ingest 落 .ingest-in/<stem>.images/ →
    模拟 agent 拷 .ingest-in/<stem>.md 到 raw/doc/<id>/index.md → main --place-raw-images
    → raw 落图 + 链改写。唯一跨 main+helper 集成测，钉两段命名契约（.ingest-in stem 索引图源、
    raw_id 是 raw 目标——两参数解耦，本测显式覆盖）。"""
    import ingest_front
    # 段 1：main ingest（mock convert_mineru 返 md + 2 图）
    md = "# t\n![](images/a.jpg) ![](images/b.jpg)"
    monkeypatch.setattr(ingest_front, "convert_mineru",
                        lambda f, t, m: (md, "ok", None, {"a.jpg": b"JA", "b.jpg": b"JB"}))
    monkeypatch.setattr(ingest_front, "check_mineru_reachable", lambda timeout=5: True)
    monkeypatch.setattr(ingest_front, "_read_mineru_token", lambda: "tok")
    pdf = tmp_path / "in.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    vault = tmp_path / "vault"
    vault.mkdir()
    rc = ingest_front.main([str(pdf), str(vault)])
    assert rc == 0
    stem = "in"
    assert (vault / ".ingest-in" / f"{stem}.images" / "a.jpg").exists()  # main 段已落图
    # 段 2：模拟 agent byte 拷 .ingest-in/<stem>.md → raw/doc/<id>/index.md（图链 <stem>.images/ 原样带过来）
    raw_id = "end2end-r1"
    raw_dir = vault / "raw" / "doc" / raw_id
    raw_dir.mkdir(parents=True)
    src_md = vault / ".ingest-in" / f"{stem}.md"
    (raw_dir / "index.md").write_bytes(src_md.read_bytes())
    # 段 3：main --place-raw-images 路由调 helper（stem 索引图源、raw_id 落 raw 目标）
    rc = ingest_front.main(["--place-raw-images", str(vault), stem, "doc", raw_id])
    assert rc == 0
    assert (raw_dir / "images" / "a.jpg").read_bytes() == b"JA"
    assert (raw_dir / "images" / "b.jpg").read_bytes() == b"JB"
    md_out = (raw_dir / "index.md").read_text(encoding="utf-8")
    assert "![](images/a.jpg)" in md_out and "![](images/b.jpg)" in md_out
    assert f"{stem}.images/" not in md_out           # stem 前缀已剥成裸 images/


# ============================================================================
# BL-44① --normalize-md（飞书型批量 md 归一化）
# ============================================================================

def _mk_feishu_src(tmp_path, fm_extra="html_blocks: <div>x</div>\nimages: 12\n", body="# T\n\n正文\n\n![i](images/01.png)\n", crlf=False):
    src = tmp_path / "src"; (src / "images").mkdir(parents=True)
    md = f"---\ntitle: T\nsource_url: https://x\n{fm_extra}---\n{body}"
    if crlf:
        (src / "index.md").write_bytes(md.replace("\n", "\r\n").encode("utf-8"))
    else:
        (src / "index.md").write_text(md, encoding="utf-8")
    (src / "images" / "01.png").write_bytes(b"\x89PNG fake")
    (src / "images" / "02.png").write_bytes(b"\x89PNG orphan")   # 未引用图
    return src

def test_normalize_md_strips_keys_and_copies_images(tmp_path):
    from ingest_front import normalize_md
    src = _mk_feishu_src(tmp_path)
    dest = tmp_path / "dest"
    report = normalize_md(str(src), str(dest))
    text = (dest / "T.md").read_text(encoding="utf-8")
    assert "html_blocks" not in text and "images: 12" not in text
    assert "title: T" in text and "source_url" in text          # 其余键保真
    assert (dest / "images" / "01.png").exists() and (dest / "images" / "02.png").exists()
    assert report == {"stripped": ["html_blocks", "images"], "images": 2, "missing_h1": False, "filename": "T.md"}

def test_normalize_md_missing_h1_reported(tmp_path):
    from ingest_front import normalize_md
    src = _mk_feishu_src(tmp_path, body="正文无标题\n")
    report = normalize_md(str(src), str(tmp_path / "d2"))
    assert report["missing_h1"] is True
    d2 = (tmp_path / "d2" / "T.md")
    assert d2.exists()                                   # 报告不拦截：dest 照常落盘
    lines = d2.read_text(encoding="utf-8").splitlines()  # 报告不自动加 h1：body 首个非空行非 `# `
    close = next(i for i, ln in enumerate(lines) if i > 0 and ln.strip() == "---")
    body_first = next((ln for ln in lines[close + 1:] if ln.strip() != ""), "")
    assert not body_first.startswith("# ")

def test_normalize_md_crlf_byte_preserving(tmp_path):
    from ingest_front import normalize_md
    src = _mk_feishu_src(tmp_path, crlf=True)
    dest = tmp_path / "d3"
    normalize_md(str(src), str(dest))
    raw = (dest / "T.md").read_bytes()
    assert b"\r\n" in raw          # CRLF 保持（byte-preserving，删除行除外）

def test_normalize_md_multiline_value_rejected(tmp_path):
    """多行折叠值（删键删不干净）→ diff 校验拦下，报错不落盘。"""
    from ingest_front import normalize_md
    src = _mk_feishu_src(tmp_path, fm_extra="html_blocks: >\n  <div>folded</div>\nimages: 12\n")
    try:
        normalize_md(str(src), str(tmp_path / "d4"))
        assert False, "应抛 ValueError"
    except ValueError:
        pass
    assert not (tmp_path / "d4" / "T.md").exists()   # 报错不落盘（fm title: T → 新代码目标名 T.md）

def test_normalize_md_cli_routes(tmp_path):
    from ingest_front import main
    src = _mk_feishu_src(tmp_path)
    assert main(["--normalize-md", str(src), str(tmp_path / "d5")]) == 0
    assert main(["--normalize-md", str(src)]) == 1
    assert main(["--normalize-md", str(src), str(tmp_path / "d6"), "--strip-keys"]) == 1  # 缺值不崩（rc=1 usage）

def test_normalize_md_copy_failure_leaves_no_half_md(tmp_path, monkeypatch):
    """⑤：拷图中途 OSError → dest 无 index.md（先拷图后写 md，无半成品 md；重跑覆盖自愈）。"""
    from ingest_front import normalize_md
    import ingest_front as _if
    src = _mk_feishu_src(tmp_path)
    dest = tmp_path / "d6"
    real = _if.shutil.copyfile
    def boom(src_f, dst_f, *a, **k):
        if "02.png" in str(src_f):
            raise OSError("disk full")
        return real(src_f, dst_f, *a, **k)
    monkeypatch.setattr(_if.shutil, "copyfile", boom)
    try:
        normalize_md(str(src), str(dest))
        assert False, "应抛 OSError"
    except OSError:
        pass
    assert not (dest / "T.md").exists()   # 旧序先写 md → 此断言在旧代码下挂（判别性）

def test_place_raw_images_titled_md_and_fail_loud(tmp_path):
    """BL-57：helper 与文件名解耦——目录内唯一 md（任意名）规整图链；0/多 md fail loud。"""
    from ingest_front import place_raw_images
    v = tmp_path / "v1"
    (v / ".ingest-in/stem.images").mkdir(parents=True)
    (v / ".ingest-in/stem.images/a.jpg").write_bytes(b"x")
    raw_dir = v / "raw/doc/my-id"; raw_dir.mkdir(parents=True)
    (raw_dir / "我的标题.md").write_text("# t\n![](stem.images/a.jpg)", encoding="utf-8")
    assert place_raw_images(v, "stem", "doc", "my-id") == 1
    assert "![](images/a.jpg)" in (raw_dir / "我的标题.md").read_text(encoding="utf-8")
    # 0 md（有图却未写 md）→ fail loud
    v2 = tmp_path / "v2"
    (v2 / ".ingest-in/s2.images").mkdir(parents=True)
    (v2 / ".ingest-in/s2.images/b.jpg").write_bytes(b"x")
    (v2 / "raw/doc/x2").mkdir(parents=True)
    with pytest.raises(ValueError):
        place_raw_images(v2, "s2", "doc", "x2")
    # 多 md（目录须唯一）→ fail loud
    (v2 / "raw/doc/x2/m1.md").write_text("# a", encoding="utf-8")
    (v2 / "raw/doc/x2/m2.md").write_text("# b", encoding="utf-8")
    with pytest.raises(ValueError):
        place_raw_images(v2, "s2", "doc", "x2")

def test_normalize_md_titled_output_filename(tmp_path):
    """BL-57：目标侧文件名 = 标题（fm title → h1 → 目录名三级链）。"""
    from ingest_front import normalize_md
    src = _mk_feishu_src(tmp_path)                          # fm title: T
    report = normalize_md(str(src), str(tmp_path / "d1"))
    assert (tmp_path / "d1" / "T.md").exists()
    assert not (tmp_path / "d1" / "index.md").exists()
    assert report["filename"] == "T.md"
    # 无 fm：h1 成标题
    src3 = tmp_path / "s3"; (src3 / "images").mkdir(parents=True)
    (src3 / "index.md").write_text("# 顶层标题\n\n正文\n", encoding="utf-8")
    (src3 / "images/01.png").write_bytes(b"x")
    r3 = normalize_md(str(src3), str(tmp_path / "d3"))
    assert (tmp_path / "d3" / "顶层标题.md").exists() and r3["filename"] == "顶层标题.md"
    # fm 有 strip 键但无 title 键：h1 仍成标题（删键使 fm 缩短，h1 检测须用删键后口径）
    src4 = tmp_path / "s4"; (src4 / "images").mkdir(parents=True)
    (src4 / "index.md").write_text("---\nhtml_blocks: <div>x</div>\n---\n\n# 删键后的标题\n", encoding="utf-8")
    r4 = normalize_md(str(src4), str(tmp_path / "d4"))
    assert r4["filename"] == "删键后的标题.md"
