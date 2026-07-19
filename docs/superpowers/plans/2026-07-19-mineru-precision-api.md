# MinerU 精准解析 API + curl_cffi 全栈统一 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 `ingest_front.convert_mineru` 从 Agent 轻量 API（urllib+curl_cffi 混用）切到精准解析 API（Bearer token），全 curl_cffi 统一栈，下载 zip 解压取 full.md。

**Architecture:** 精准解析 4 步全 curl_cffi——POST `/api/v4/file-urls/batch` 申请上传 URL → PUT 上传文件到 OSS 签名 URL → GET `/api/v4/extract-results/batch/{batch_id}` 轮询（state 含 `converting`）→ curl_cffi 下载 `full_zip_url` zip + `zipfile` 解压取 `full.md`。配置走 env：`MINERU_API_KEY`（必需）/ `MINERU_MODEL`（默认 vlm）。token 缺失或 MinerU 不可达 → PDF/图片分支整支跳过（对齐现有 ping 不可达模式）。轻量 API 代码退役删除。

**Tech Stack:** Python ≥3.10；curl_cffi（函数级 import，`impersonate="chrome"` 解 cdn-mineru TLS 指纹）；zipfile/io/time stdlib；pytest（L1 mock + L2 integration）。

## Global Constraints

- **语言**：中文叙述 + 英文标识符/技术名词；commit message 中文规范，结尾 `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`。
- **cwd**：产品仓库根 `E:\AIProject\my-llm-wiki`，绝不 cd 进 vault（LEARNINGS L10）。
- **venv**：所有 pytest / python 命令在 `.venv` 跑（`.venv/Scripts/python.exe`）；Windows GBK 控制台编码用 `PYTHONUTF8=1 PYTHONIOENCODING=utf-8` 环境变量。
- **依赖隔离**：curl_cffi 仅 `ingest_front.convert_mineru`/`check_mineru_reachable` 函数级 import；compile.py / lint.py 保持零第三方依赖不动。
- **subprocess UTF-8 契约**：markitdown 分支不改（`encoding="utf-8", errors="replace", env={PYTHONUTF8=1, PYTHONIOENCODING=utf-8}`）。
- **TDD**：每代码任务 RED（写失败测试→验证失败）→ GREEN（最小实现→验证通过）→ commit；不跳 RED 直接 GREEN。
- **真相源**：spec `docs/superpowers/specs/2026-07-19-mineru-precision-api-design.md`（§0.1 调研证据 / §3 4 步流程 / §6 风险）。动手前必读 LEARNINGS L19/L20/L21/L22。
- **本机实测已证**（spec §0.1）：mineru.net API 域 requests/curl_cffi 通；cdn-mineru CDN 域仅 curl_cffi 通（OpenSSL 栈被 anti-bot 拒，WinError 10053）。故全 curl_cffi。

## File Structure

- **Modify** `.claude/skills/llm-wiki/engine/ingest_front.py`：核心改造（convert_mineru 重写 / check_mineru_reachable curl_cffi 化 / main token+model+reachable 检测 / 删轻量常量与 urllib import / version 标记）。
- **Modify** `tests/test_ingest_front.py`：L1 mock 改造（test_convert_mineru_returns_md / rate_limited / switch_off 三处 mock 从 urllib 改 curl_cffi + 精准解析 4 步形态）+ 新增（token 缺失跳过 / model 配置 / converting 状态 / zip 解压 / 错误码映射）。
- **Modify** `tests/test_ingest_front_integration.py`：L2 两个 mineru 测试加 token/model 参数 + 无 token skip。
- **Modify** `docs/LEARNINGS.md`：L20 更新（curl_cffi 从 Step4 局部 → 精准解析全栈）。
- **Modify** `docs/superpowers/specs/2026-07-18-bl3-ingest-front-design.md` §9：MinerU 行更新（轻量 → 精准解析 + zip + token）。
- **Modify** `.superpowers/sdd/mineru-spike.md`：加「四次 spike：精准解析 + curl_cffi 全栈」段（Task 4 L2 实测后补 PUT/zip 结论）。
- **Modify** `CLAUDE.md`：BL-3 状态段 + curl_cffi 脚注。
- **Modify** `docs/backlog/future-work-and-tech-debt.md`：登记此重构。

---

### Task 1: convert_mineru 重写（精准解析 4 步全 curl_cffi + zip 解压 + 错误码映射）

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/ingest_front.py:121-212`（轻量常量段 + convert_mineru 整段重写）
- Test: `tests/test_ingest_front.py:162-215`（test_convert_mineru_returns_md / rate_limited 改精准解析形态）

**Interfaces:**
- Consumes: `curl_cffi.requests`（函数内 import）；stdlib `io`/`zipfile`/`time`。
- Produces: `convert_mineru(file: Path, token: str = None, model: str = None) -> (md|None, status, err|None)`，status ∈ {ok, failed, rate_limited, low_text}。**签名向后兼容**：token/model 默认 None，内部从 env 读（`_read_mineru_token()`/`_read_mineru_model()`，本任务定义）——旧 `convert_mineru(f)` 调用仍工作，**main 此任务不改**（Task 2 改 main 检测/跳过/version）。另产 `_map_mineru_err(data: dict) -> str`、常量 `_MINERU_PRECISION_BASE`。

- [ ] **Step 1: 改失败测试 test_convert_mineru_returns_md 为精准解析 4 步形态**

打开 `tests/test_ingest_front.py`，把 `test_convert_mineru_returns_md`（:162-203）整段替换为：

```python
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
    def fake_put(url, *, data=None, headers=None, timeout=None, impersonate=None):
        calls["put_data"] = data
        return FakeResp(status_code=200)
    def fake_get(url, *, headers=None, timeout=None, impersonate=None):
        if "extract-results/batch" in url:  # Step 3 轮询
            return FakeResp(json_body={"code": 0, "data": {"extract_result": [
                {"state": "done", "full_zip_url": "https://cdn.example.com/r.zip"}]}})
        return FakeResp(content=zip_bytes)  # Step 4 下载 zip

    monkeypatch.setattr(curl_cffi.requests, "post", fake_post)
    monkeypatch.setattr(curl_cffi.requests, "put", fake_put)
    monkeypatch.setattr(curl_cffi.requests, "get", fake_get)

    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake content")
    md, status, err = ingest_front.convert_mineru(pdf, "fake-token", "vlm")
    assert status == "ok" and err is None, f"err={err}"
    assert md == md_text and "中" in md  # 钉 UTF-8 解码
    assert calls["put_data"] == b"%PDF-1.4 fake content"  # 验 PUT 上传了文件字节
```

- [ ] **Step 2: 改失败测试 test_convert_mineru_rate_limited 为 curl_cffi status_code 429**

把 `test_convert_mineru_rate_limited`（:206-215）整段替换为：

```python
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
    md, status, err = ingest_front.convert_mineru(pdf, "fake-token", "vlm")
    assert status == "rate_limited" and md is None
```

- [ ] **Step 3: 新增失败测试（converting 状态 + zip 子目录回退 + 错误码映射）**

在 `test_ingest_front.py` 的 `test_convert_mineru_rate_limited` 之后追加三个测试：

```python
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
    monkeypatch.setattr(curl_cffi.requests, "put", lambda *a, **k: FR(status_code=200) if False else FR())
    monkeypatch.setattr(curl_cffi.requests, "get", lambda url, **k: FR(
        {"code": 0, "data": {"extract_result": [next(states)]}}) if "extract-results" in url else FR(content=zb))
    pdf = tmp_path / "x.pdf"; pdf.write_bytes(b"%PDF-1.4 x")
    md, status, err = ingest_front.convert_mineru(pdf, "t", "vlm")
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
    monkeypatch.setattr(curl_cffi.requests, "put", lambda *a, **k: FR())
    monkeypatch.setattr(curl_cffi.requests, "get", lambda url, **k: FR(
        {"code": 0, "data": {"extract_result": [
            {"state": "done", "full_zip_url": "https://cdn/r.zip"}]}}) if "extract-results" in url else FR(content=zb))
    pdf = tmp_path / "x.pdf"; pdf.write_bytes(b"%PDF-1.4 x")
    md, status, err = ingest_front.convert_mineru(pdf, "t", "vlm")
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
    md, status, err = ingest_front.convert_mineru(pdf, "bad-token", "vlm")
    assert status == "failed" and md is None
    assert "token" in err and "MINERU_API_KEY" in err  # _map_mineru_err 映射
```

- [ ] **Step 4: 运行测试验证全失败（RED）**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_ingest_front.py::test_convert_mineru_returns_md tests/test_ingest_front.py::test_convert_mineru_rate_limited tests/test_ingest_front.py::test_convert_mineru_polls_through_converting tests/test_ingest_front.py::test_convert_mineru_zip_fullmd_in_subdir tests/test_ingest_front.py::test_convert_mineru_token_err_mapped -v`

Expected: 5 FAIL（旧 convert_mineru 是轻量 API 形态，新测试 mock curl_cffi 精准解析形态，不匹配；且签名缺 token/model 参数 → TypeError）。

- [ ] **Step 5: 重写 convert_mineru + 常量 + _map_mineru_err（GREEN）**

打开 `.claude/skills/llm-wiki/engine/ingest_front.py`，把 `:121-124`（轻量常量段）+ `:162-212`（convert_mineru 整段）替换。

先替换常量段（:121-124，`_MINERU_ENDPOINT`/`_MINERU_POLL`/`_MINERU_POLL_INTERVAL`/`_MINERU_POLL_DEADLINE`）为：

```python
# ---------- MinerU 在线分支（精准解析 API，全 curl_cffi）----------
# spec 2026-07-19 §3 + §0.1：本机实测 mineru.net ✅ / cdn-mineru 仅 curl_cffi 通（OpenSSL 被拒）。
# 精准解析 API（Bearer token，≤200MB/200页，vlm/pipeline 模型）；轻量 API 已退役。
_MINERU_PRECISION_BASE = "https://mineru.net/api/v4"  # 精准解析 API 域（POST 申请 / PUT 上传 / GET 轮询）
_MINERU_POLL_INTERVAL = 3   # 轮询间隔（秒）
_MINERU_POLL_DEADLINE = 300  # 轮询总超时（与 markitdown 对齐）

_MINERU_ERR_MAP = {
    "A0202": "MinerU token 无效，检查 MINERU_API_KEY（含 Bearer 前缀？换新 token）",
    "A0211": "MinerU token 已过期，请到 mineru.net API 管理页续期",
    "-60018": "MinerU 每日解析额度已用尽，明日再试",
    "-60005": "文件超过 MinerU 200MB 上限，拆分后重试",
    "-60006": "文件超过 MinerU 200 页上限，指定 page_ranges 或拆分",
}


def _map_mineru_err(data: dict) -> str:
    """精准解析 code != 0 → 中文提示（A0202 token / -60018 额度 等已知码映射，其余带 code+msg）。"""
    code = data.get("code")
    hint = _MINERU_ERR_MAP.get(str(code))
    if hint:
        return hint
    return f"MinerU 提交失败: {data.get('msg', '')} (code={code})"
```

再加配置读取 helper（在 `_map_mineru_err` 之后、`convert_mineru` 之前插入；Task 2 main 也会用）：

```python
def _read_mineru_token() -> str:
    """MINERU_API_KEY env（MinerU 精准解析 token，mineru.net API 管理页创建）。空串=未配。"""
    return os.environ.get("MINERU_API_KEY", "").strip()


def _read_mineru_model() -> str:
    """MINERU_MODEL env（默认 vlm；可选 pipeline）。spec 2026-07-19 D4。"""
    return os.environ.get("MINERU_MODEL", "vlm").strip() or "vlm"
```

再替换 convert_mineru 整段（:162-212）为：

```python
def convert_mineru(file: Path, token: str = None, model: str = None):
    """MinerU 精准解析 API（Bearer token，异步 4 步，全 curl_cffi）：
    POST file-urls/batch 申请上传 URL → PUT 上传 → GET 轮询（state 含 converting）→
    下载 full_zip_url zip + zipfile 解压取 full.md。
    返回 (md|None, status, err|None)。status ∈ {ok, failed, rate_limited, low_text}。
    token/model 为 None 时从 env 读（_read_mineru_token/_read_mineru_model）——
    向后兼容旧 convert_mineru(f) 调用（Task 1 不改 main）。测试显式传避免依赖 env。
    真相源：spec 2026-07-19 §0.1/§3 + mineru-spike.md。curl_cffi 仿 requests 默认不加
    Content-Type（spec §0.1 ② SDK put_file 证据），PUT 过 OSS 签名。"""
    import io, zipfile
    from curl_cffi import requests as _cffi
    token = token or _read_mineru_token()
    model = model or _read_mineru_model()
    auth = {"Authorization": f"Bearer {token}"}
    try:
        # Step 1：申请上传 URL（精准解析 batch 接口，单文件申请 1 链接；extract/task 只接 URL 不能直传）
        r1 = _cffi.post(f"{_MINERU_PRECISION_BASE}/file-urls/batch",
            headers={**auth, "Content-Type": "application/json"}, impersonate="chrome", timeout=60,
            json={"files": [{"name": file.name, "is_ocr": False,
                             "enable_table": True, "enable_formula": True, "language": "ch"}],
                  "model_version": model})
        if r1.status_code == 429:
            return None, "rate_limited", "MinerU 限流（提交撞顶）"
        d1 = r1.json()
        if d1.get("code") != 0:
            return None, "failed", _map_mineru_err(d1)
        batch_id = d1["data"]["batch_id"]
        file_url = d1["data"]["file_urls"][0]
        # Step 2：PUT 上传文件字节到 OSS 签名 URL（curl_cffi 默认不加 Content-Type → 匹配签名）
        with open(file, "rb") as fh: data = fh.read()
        r2 = _cffi.put(file_url, data=data, impersonate="chrome", timeout=120)
        if r2.status_code not in (200, 201):
            return None, "failed", f"MinerU 上传失败 HTTP {r2.status_code}"
        # Step 3：轮询 batch 结果（state ∈ waiting-file/pending/running/converting/done/failed）
        deadline = time.monotonic() + _MINERU_POLL_DEADLINE
        zip_url = None
        while time.monotonic() < deadline:
            r3 = _cffi.get(f"{_MINERU_PRECISION_BASE}/extract-results/batch/{batch_id}",
                headers=auth, impersonate="chrome", timeout=60)
            if r3.status_code == 429:
                return None, "rate_limited", "MinerU 限流（轮询撞顶）"
            item = r3.json()["data"]["extract_result"][0]
            st = item.get("state")
            if st == "done":
                zip_url = item.get("full_zip_url"); break
            if st == "failed":
                return None, "failed", f"MinerU 解析失败: {item.get('err_msg')}"
            time.sleep(_MINERU_POLL_INTERVAL)  # waiting-file/pending/running/converting 继续
        if zip_url is None:
            return None, "failed", "MinerU 轮询超时"
        # Step 4：下载 zip（cdn-mineru CDN，curl_cffi impersonate 解 TLS 指纹）+ 解压取 full.md
        r4 = _cffi.get(zip_url, impersonate="chrome", timeout=120)
        if r4.status_code != 200:
            return None, "failed", f"MinerU zip 下载失败 HTTP {r4.status_code}"
        with zipfile.ZipFile(io.BytesIO(r4.content)) as zf:
            names = zf.namelist()
            md_name = "full.md" if "full.md" in names else next(
                (n for n in names if n.endswith("full.md")), None)
            if md_name is None:
                return None, "failed", "MinerU zip 内无 full.md"
            md = zf.read(md_name).decode("utf-8", "replace")
        if not md.strip():
            return None, "low_text", "MinerU 返回空文本"
        return md, "ok", None
    except ModuleNotFoundError:
        return None, "failed", "MinerU 需 curl_cffi：pip install curl_cffi（urllib/requests 被 cdn-mineru anti-bot 拒）"
    except Exception as e:
        return None, "failed", f"MinerU 异常: {e}"
```

- [ ] **Step 6: 运行测试验证通过（GREEN）**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_ingest_front.py -k "convert_mineru" -v`

Expected: 5 PASS（returns_md / rate_limited / converting / zip_subdir / token_err）。

- [ ] **Step 7: 跑全量 L1 确认未回归（main 旧调用 convert_mineru(f) 仍工作——token/model 默认 None 内部读 env）**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_ingest_front.py -v 2>&1 | tail -20`

Expected: 全 PASS。convert_mineru 单元 5 测试 PASS；非 mineru 测试不受影响。**关键**：因签名向后兼容（token/model=None 默认读 env），main 的 `convert_mineru(f)` 旧调用不崩，本任务 commit 全绿（Task 2 才改 main 显式传参与检测）。

- [ ] **Step 8: Commit**

```bash
git add .claude/skills/llm-wiki/engine/ingest_front.py tests/test_ingest_front.py
git commit -m "feat: convert_mineru 切精准解析 API + 全 curl_cffi（Task 1）

- 轻量 API(markdown_url) → 精准解析(file-urls/batch + zip 解压 full.md)
- urllib Step1-3 + curl_cffi Step4 → 全 curl_cffi(impersonate chrome)
- 新签名 convert_mineru(file, token, model='vlm') + _map_mineru_err(A0202/-60018 等)
- 状态机含 converting；zip full.md 子目录回退
- main 调用 + check_mineru_reachable 待 Task 2/3 跟进

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 2: 配置参数 + main 分支跳过（token/reachable/model）+ version 标记

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/ingest_front.py:215-301`（main 函数：启动自检段 + PDF/图片分支调用）
- Test: `tests/test_ingest_front.py`（新增 token 缺失跳过 + model 配置测试）

**Interfaces:**
- Consumes: Task 1 的 `convert_mineru(file, token, model)`；现有 `mineru_mode()` / `check_mineru_reachable()`。
- Produces: main 启动读取 `MINERU_API_KEY` / `MINERU_MODEL`；token 缺失或不可达 → PDF/图片分支整支跳过；成功落盘 `version=model`。

- [ ] **Step 1: 写失败测试（token 缺失 → PDF 分支跳过 + warning）**

在 `tests/test_ingest_front.py` 末尾追加：

```python
# ---------- Task 2: 配置参数 + main token/reachable/model + version ----------


def test_mineru_branch_skipped_when_token_missing(tmp_path, monkeypatch, capsys):
    """mineru 模式但缺 MINERU_API_KEY → PDF/图片分支整支跳过（failed + 提示），不调 convert_mineru。"""
    import ingest_front
    monkeypatch.delenv("INGEST_PDF_BACKEND", raising=False)  # 默认 mineru
    monkeypatch.delenv("MINERU_API_KEY", raising=False)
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
```

- [ ] **Step 2: 运行验证失败（RED）**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_ingest_front.py::test_mineru_branch_skipped_when_token_missing tests/test_ingest_front.py::test_mineru_model_default_vlm_overridable -v`

Expected: FAIL（main 还用旧 `convert_mineru(f)` 调用 + 无 `_read_mineru_model` helper + 无 token 检测）。

- [ ] **Step 3: 改 main——加配置 helper + token/reachable 检测 + 分支跳过 + version 标记（GREEN）**

打开 `.claude/skills/llm-wiki/engine/ingest_front.py`。

（配置 helper `_read_mineru_token`/`_read_mineru_model` 已在 Task 1 定义，本任务 main 直接调用，不重复定义。）

替换 main 启动自检段（:228-233，`mineru_ping_ok = ...` 两行 warning 段）为：

```python
    mineru_on = mineru_mode()
    mineru_reachable = mineru_on and check_mineru_reachable()
    token = _read_mineru_token()
    model = _read_mineru_model()
    if not check_markitdown():
        sys.stderr.write("warning: markitdown 未装（Office/文本将 failed）。pip install 'markitdown[all]'\n")
    if mineru_on and not token:
        sys.stderr.write("warning: 缺 MINERU_API_KEY（MinerU 精准解析 token），PDF/图片分支整支跳过\n")
    if mineru_on and not mineru_reachable:
        sys.stderr.write("warning: MinerU 在线不可达（PDF/图片分支整支跳过，逐份标 failed）\n")
```

替换 PDF/图片分支（:279-290，`elif not mineru_ping_ok:` ... `else:` 段）为：

```python
            elif not mineru_reachable or not token:
                # 启动 ping 不可达 或 token 缺失 → 整支跳过（spec §5：仅中止 pdf/图片分支），不逐份重试
                e = _entry(f, "failed", "mineru-online")
                e["quality_note"] = "MinerU 不可用（网络不可达或缺 MINERU_API_KEY），整支跳过"
                entries.append(e); continue
            else:
                md, status, err = convert_mineru(f, token, model)
                if status != "ok":
                    e = _entry(f, status, "mineru-online"); e["quality_note"] = err or ""
                    entries.append(e); continue
                stem = _unique_stem(ingest_dir, f.stem)
                (ingest_dir / f"{stem}.md").write_text(md, encoding="utf-8")
                entries.append(_entry(f, "ok", "mineru-online", stem=stem, version=model))
```

（关键变化：`elif not mineru_ping_ok:` → `elif not mineru_reachable or not token:`；`convert_mineru(f)` → `convert_mineru(f, token, model)`；`version="online-free"` → `version=model`。）

- [ ] **Step 4: 运行验证通过（GREEN）**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_ingest_front.py::test_mineru_branch_skipped_when_token_missing tests/test_ingest_front.py::test_mineru_model_default_vlm_overridable -v`

Expected: 2 PASS。

- [ ] **Step 5: 跑全量 L1 确认无回归**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_ingest_front.py -v 2>&1 | tail -25`

Expected: 全 PASS（test_pdf_uses_markitdown_when_switch_off :218 和 test_pdf_markitdown_fallback :240 仍 mock `ingest_front.urllib.request.urlopen`——此刻 urllib import 还在，能过；Task 3 删 urllib 时再改这两测试）。注意：这两测试在 Task 3 删 urllib import 后会 fail（`ingest_front.urllib` 不存在），Task 3 处理。

- [ ] **Step 6: Commit**

```bash
git add .claude/skills/llm-wiki/engine/ingest_front.py tests/test_ingest_front.py
git commit -m "feat: main 加 MINERU_API_KEY/MINERU_MODEL 配置 + token/不可达分支跳过（Task 2）

- _read_mineru_token/_read_mineru_model helper（env，默认 model=vlm）
- main 启动检测：缺 token 或不可达 → PDF/图片分支整支跳过 + warning
- convert_mineru(f, token, model) 新调用；version=model（vlm/pipeline）替 online-free

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 3: check_mineru_reachable curl_cffi 化 + 删轻量残留 + urllib import 清理

**Files:**
- Modify: `.claude/skills/llm-wiki/engine/ingest_front.py:11`（顶部 import 删 urllib）+ `:150-159`（check_mineru_reachable）
- Modify: `tests/test_ingest_front.py:218-237`（test_pdf_uses_markitdown_when_switch_off：mock urllib bomb → mock convert_mineru bomb）

**Interfaces:**
- Consumes: curl_cffi（函数内 import）。
- Produces: `check_mineru_reachable` 用 curl_cffi（统一栈）；顶部不再 import urllib（ingest_front 仅 mineru 分支用过）。

- [ ] **Step 1: 改失败测试 test_pdf_uses_markitdown_when_switch_off（mock 对象改 convert_mineru）**

把 `tests/test_ingest_front.py:218-237`（test_pdf_uses_markitdown_when_switch_off）整段替换为：

```python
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
```

- [ ] **Step 2: 运行验证（此刻仍 PASS——mock convert_mineru 不依赖 urllib；作为 Task 3 改动基线）**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_ingest_front.py::test_pdf_uses_markitdown_when_switch_off -v`

Expected: PASS（mock convert_mineru，不触 urllib；这是为 Step 4 删 urllib 铺路）。

- [ ] **Step 3: 重写 check_mineru_reachable 用 curl_cffi**

打开 `.claude/skills/llm-wiki/engine/ingest_front.py`，替换 `check_mineru_reachable`（:150-159）为：

```python
def check_mineru_reachable(timeout: int = 5) -> bool:
    """ping MinerU 在线（curl_cffi，统一栈）。GET 精准解析域判网络可达——
    非「连接拒绝/超时」即视为可达（含 4xx/5xx 也算 TCP/HTTP 可达）。
    curl_cffi 未装 → False（早失败，mineru 分支整支跳过，对齐 token 缺失处理）。"""
    try:
        from curl_cffi import requests as _cffi
        _cffi.get(_MINERU_PRECISION_BASE, timeout=timeout, impersonate="chrome")
        return True  # 任何 HTTP 响应都算可达
    except Exception:
        return False  # 网络拒绝/DNS/超时/curl_cffi 缺 → 不可达
```

- [ ] **Step 4: 删顶部 urllib import**

替换 `:11`（`import sys, os, json, shutil, subprocess, datetime, urllib.request, urllib.error, time`）为：

```python
import sys, os, json, shutil, subprocess, datetime, time
```

（删 `urllib.request, urllib.error`——ingest_front 全文件不再用 urllib；zip 用 stdlib `io`/`zipfile` 在 convert_mineru 函数内 import。）

- [ ] **Step 5: 运行全量 L1 验证无回归（含 urllib 删除后无残留引用）**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_ingest_front.py -v 2>&1 | tail -30`

Expected: 全 PASS。若有测试因 `ingest_front.urllib` 残留引用失败 → grep 全仓 `ingest_front.urllib` / `urllib.request` 在 tests/ 的引用，改 mock 对象（test_pdf_markitdown_fallback :240 若仍 mock urllib 需同步改 convert_mineru——检查并按 Step 1 模式修）。

辅助检查（若有残留）：`grep -rn "ingest_front.urllib\|ingest_front\.urllib" tests/` 应无输出。

- [ ] **Step 6: Commit**

```bash
git add .claude/skills/llm-wiki/engine/ingest_front.py tests/test_ingest_front.py
git commit -m "refactor: check_mineru_reachable 切 curl_cffi + 删 urllib import（Task 3）

- check_mineru_reachable 用 curl_cffi（统一栈；curl_cffi 缺 → False 早失败）
- 删顶部 urllib.request/urllib.error import（ingest_front 全文件不再用 urllib）
- test_pdf_uses_markitdown_when_switch_off mock 对象 urlopen → convert_mineru

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 4: L2 集成测试改精准解析（需 token，喊用户填）+ R1 PUT 签名实测

> **⚠️ 这一步需要用户配合：填 `MINERU_API_KEY`。** 执行到 Step 2 前停下，喊用户提供 token（mineru.net → API 管理 → 创建 token），在 `.venv` 环境设 `MINERU_API_KEY=<token>` 后继续。

**Files:**
- Modify: `tests/test_ingest_front_integration.py:48-74`（两个 mineru 真跑测试加 token/model 参数 + 无 token skip）

**Interfaces:**
- Consumes: Task 1-3 的 `convert_mineru(file, token, model)` + env `MINERU_API_KEY`。
- Produces: L2 真跑验证（vlm 真实输出 + 表格语法）；R1（curl_cffi.put 是否过 OSS 签名）实测结论。

- [ ] **Step 1: 改 L2 两个 mineru 测试加 token/model 参数 + 无 token skip**

打开 `tests/test_ingest_front_integration.py`，替换 `test_mineru_real_pdf_table`（:48-60）和 `test_mineru_real_pdf_scan`（:63-74）为：

```python
@pytest.mark.integration
def test_mineru_real_pdf_table(tmp_path):
    """L2: 真调 MinerU 精准解析转含表格 PDF。需网络 + INGEST_PDF_BACKEND=mineru + MINERU_API_KEY。
    R1 实测点：curl_cffi.put 是否过 OSS 签名（spec §0.1 ② SDK 证据→预期过）。"""
    import ingest_front, os
    pdf = FIX / "table_type.pdf"
    if not pdf.exists():
        pytest.skip("无 table_type.pdf fixture")
    if not ingest_front.mineru_mode():
        pytest.skip("INGEST_PDF_BACKEND!=mineru")
    token = os.environ.get("MINERU_API_KEY", "").strip()
    if not token:
        pytest.skip("缺 MINERU_API_KEY（喊用户填）")
    model = os.environ.get("MINERU_MODEL", "vlm")
    md, status, err = ingest_front.convert_mineru(pdf, token, model)
    assert status == "ok", f"MinerU 转 PDF 失败: {status} {err}"
    assert "|" in md, "MinerU 输出无表格语法（|）"
    assert len(md.strip()) > 50


@pytest.mark.integration
def test_mineru_real_pdf_scan(tmp_path):
    """L2: 扫描 PDF → MinerU 精准解析 OCR → 含正文（非空白）。"""
    import ingest_front, os
    pdf = FIX / "scan_type.pdf"
    if not pdf.exists():
        pytest.skip("无 scan_type.pdf fixture")
    if not ingest_front.mineru_mode():
        pytest.skip("INGEST_PDF_BACKEND!=mineru")
    token = os.environ.get("MINERU_API_KEY", "").strip()
    if not token:
        pytest.skip("缺 MINERU_API_KEY（喊用户填）")
    model = os.environ.get("MINERU_MODEL", "vlm")
    md, status, err = ingest_front.convert_mineru(pdf, token, model)
    assert status in ("ok", "low_text"), f"MinerU 转 scan PDF: {status} {err}"
    assert len(md.strip()) > 20, "扫描 PDF OCR 输出过短"
```

- [ ] **Step 2: ⚠️ 停下喊用户填 MINERU_API_KEY**

向用户确认：「L2 真跑需要 MinerU 精准解析 token。请到 mineru.net → 头像 → API 管理 → 创建 token，然后在终端设 `MINERU_API_KEY=<你的token>`（或在 `.venv` 激活后 `export MINERU_API_KEY=...`）。设好后告诉我，我跑 L2。」

等用户提供 token 并设置环境变量后再继续 Step 3。

- [ ] **Step 3: 跑 L2 真跑验证（含 R1 PUT 签名实测）**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 MINERU_API_KEY="$MINERU_API_KEY" .venv/Scripts/python.exe -m pytest tests/test_ingest_front_integration.py::test_mineru_real_pdf_table tests/test_ingest_front_integration.py::test_mineru_real_pdf_scan -m integration -v`

（用户在 shell 已 export MINERU_API_KEY；此处显式透传确保子进程可见。）

Expected:
- **R1 验证**：若 `convert_mineru` 返回 `status=ok` → curl_cffi.put 直过 OSS 签名（spec §0.1 ② 预期成立），R1 风险解除。
- **R1 失败情况**：若返 `failed` + err 含「上传失败 HTTP 403」→ curl_cffi.put 破坏签名。**应对**：改 convert_mineru Step 2 为 `_cffi.put(file_url, data=data, headers={"Content-Type": ""}, impersonate="chrome", timeout=120)`（显式空 CT，对齐 L19 urllib 对策；curl_cffi 支持 headers 覆盖）。改后重跑本步确认 ok。
- table_type → md 含 `|`；scan_type → md 非空正文（>20 字符）。

- [ ] **Step 4: 跑全量测试套件确认整体绿**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/ -v 2>&1 | tail -30`

Expected: L1 全 PASS + L2 integration（mineru 两个 PASS，markitdown 视装机 PASS/skip，fixtures gate PASS）。

- [ ] **Step 5: 把 R1 实测结论回写 spike 笔记**

在 `.superpowers/sdd/mineru-spike.md` 末尾追加「四次 spike：精准解析 + curl_cffi 全栈（2026-07-19）」段，记录：
- 精准解析 4 步实测结果（POST file-urls/batch / PUT / 轮询 extract-results/batch / zip 下载）
- **R1 结论**：curl_cffi.put（impersonate chrome）是否直过 OSS 签名（过 / 需空 CT fallback）
- zip 结构实测（full.md 路径：根 or 子目录）
- vlm 真实输出质量（表格/正文）

- [ ] **Step 6: Commit**

```bash
git add tests/test_ingest_front_integration.py
git commit -m "test: L2 mineru 测试切精准解析 + R1 PUT 签名实测（Task 4）

- test_mineru_real_pdf_table/scan 加 token/model 参数 + 无 token skip
- R1 实测结论：curl_cffi.put [过签名 / 需空CT fallback]（见 spike 四次段）
- L2 真跑 PASS：vlm 输出含表格语法 + 正文非空

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

（commit message 里 `[过签名 / 需空CT fallback]` 按 Step 3 实测结果二选一填实。）

---

### Task 5: 文档同步（LEARNINGS L20 / spec §9 / spike / CLAUDE.md / backlog）

**Files:**
- Modify: `docs/LEARNINGS.md`（L20 段更新）
- Modify: `docs/superpowers/specs/2026-07-18-bl3-ingest-front-design.md` §9（MinerU 行）
- Modify: `CLAUDE.md`（BL-3 状态段 + curl_cffi 脚注）
- Modify: `docs/backlog/future-work-and-tech-debt.md`（登记此重构）

> 非代码任务，checklist 形式（非 TDD）。Task 4 R1 实测结论先到位再改 L20。

- [ ] **Step 1: 更新 LEARNINGS L20（curl_cffi 从 Step4 局部 → 精准解析全栈）**

打开 `docs/LEARNINGS.md`，找到 L20 段（「Python OpenSSL 栈被 CDN 按 TLS 指纹…」），在「对策」与「证据」之间补一句精准解析重构结论：

> **2026-07-19 更新（精准解析重构）**：curl_cffi 从「仅轻量 API Step4 CDN GET」扩为「精准解析 API 全栈」（POST/PUT/轮询/zip 下载全 curl_cffi）。新证据：官方 `mineru-open-sdk` 的 `_api.py` 下载 zip 用 `httpx.get`（同 OpenSSL 栈，本机同样撞墙，且 download() 硬编码不可 hook）→ 官方 SDK 在本机出局，全 curl_cffi 是本机唯一可靠方案。顺证 PUT 签名：SDK `put_file` 用 `httpx.put(content=data)` 不加 Content-Type 即过签名，curl_cffi 仿 requests 同理直过（L2 实测确认：[过 / 需空CT]）。

（`[过 / 需空CT]` 按 Task 4 实测填实。）

- [ ] **Step 2: 更新 BL-3 spec §9（MinerU 行：轻量 → 精准解析）**

打开 `docs/superpowers/specs/2026-07-18-bl3-ingest-front-design.md`，找到 §9（MinerU 行，原「轻量 API 4 步 + markdown_url + PUT Content-type='' + CDN curl_cffi」），替换为：

> **MinerU 精准解析 API（2026-07-19 重构，见 `2026-07-19-mineru-precision-api-design.md`）**：全 curl_cffi 4 步——POST `/api/v4/file-urls/batch`（Bearer token）申请上传 URL → PUT 上传 OSS 签名 URL → GET `/api/v4/extract-results/batch/{batch_id}` 轮询（state 含 converting）→ curl_cffi 下载 `full_zip_url` zip + zipfile 解压 `full.md`。`MINERU_API_KEY`/`MINERU_MODEL`（默认 vlm）env 配置。轻量 API 退役。本机实测 mineru.net ✅ / cdn-mineru 仅 curl_cffi 通。

- [ ] **Step 3: 更新 CLAUDE.md（BL-3 状态段 + curl_cffi 脚注）**

打开 `CLAUDE.md`：
- 在「BL-3 入库前端」段末尾补一行：「**MinerU 精准解析重构（2026-07-19）**：轻量 API → 精准解析 API（Bearer token，全 curl_cffi，zip 解压 full.md），见 [重构 spec](docs/superpowers/specs/2026-07-19-mineru-precision-api-design.md)。」
- 在「技术栈已锁定」段的 curl_cffi 脚注（原「CDN 下载局部例外用 curl_cffi」）改为：「`ingest_front.convert_mineru`/`check_mineru_reachable` 用 `curl_cffi`（精准解析 API 全栈：本机 Windows OpenSSL vs cdn-mineru CDN TLS 栈级不兼容 + 官方 SDK 用 httpx 同撞墙，无纯 stdlib/requests 解，2026-07-18 起 BL-3 授权，2026-07-19 扩为全栈）」。

- [ ] **Step 4: 登记 backlog**

打开 `docs/backlog/future-work-and-tech-debt.md`，在 BL-3 相关项附近登记：

> **BL-23 MinerU 精准解析重构（2026-07-19，✅）**：convert_mineru 切精准解析 API（Bearer token）+ 全 curl_cffi 统一 + zip 解压 full.md。轻量 API 退役。详见 [spec](../superpowers/specs/2026-07-19-mineru-precision-api-design.md) + [plan](../superpowers/plans/2026-07-19-mineru-precision-api.md)。（若 Task 4 R1 实测 curl_cffi.put 需空 CT fallback，此处记录该结论。）

- [ ] **Step 5: 跑全量测试 + lint 终验**

Run: `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/ 2>&1 | tail -5`

Expected: 全 L1 PASS + L2 结果与 Task 4 一致（integration 默认 skip，`-m integration` 才跑）。

可选：真 vault lint 确认 protocol_stale 无新增（`python .claude/skills/llm-wiki/engine/lint.py <vault>`）——此次未动协议文件，应 0 stale。

- [ ] **Step 6: Commit**

```bash
git add docs/LEARNINGS.md docs/superpowers/specs/2026-07-18-bl3-ingest-front-design.md CLAUDE.md docs/backlog/future-work-and-tech-debt.md
git commit -m "docs: MinerU 精准解析重构收尾——LEARNINGS L20 + spec §9 + CLAUDE.md + backlog（Task 5）

- LEARNINGS L20: curl_cffi 从 Step4 局部 → 精准解析全栈 + SDK httpx 出局证据
- BL-3 spec §9: MinerU 行 轻量 → 精准解析 4 步
- CLAUDE.md: BL-3 状态段 + curl_cffi 脚注
- backlog: 登记 BL-23

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## 自验清单（每任务必跑 pytest；review 模块级——Task 1-3 一组代码 / Task 4 验证 / Task 5 文档）

- Task 1 后：convert_mineru 5 个 L1 测试 PASS（returns_md / rate_limited / converting / zip_subdir / token_err）。
- Task 2 后：token 缺失跳过 + model 配置测试 PASS；全 L1 无回归。
- Task 3 后：check_mineru_reachable curl_cffi + urllib import 删除；全 L1 PASS（无 `ingest_front.urllib` 残留）。
- Task 4 后：L2 真跑（需用户 token）mineru 2 测试 PASS；R1 PUT 签名结论落 spike。
- Task 5 后：文档同步 + 全量 pytest 绿。

## 风险与回退

- **R1（Task 4 验证）**：curl_cffi.put 若破坏 OSS 签名 → 显式 `headers={"Content-Type": ""}` fallback（L19 对策）。
- **zip full.md 路径**：精确匹配 + `endswith` 回退（Task 1 测试覆盖子目录）；都无 → failed 明确报错。
- **curl_cffi 未装**：check_mineru_reachable 返 False + convert_mineru 返 failed 带安装提示 → mineru 分支整支跳过（早失败，不崩）。
