#!/usr/bin/env python3
"""ingest_front: 异构文档 → 标准 raw 归一化前端（BL-3）。

依赖：markitdown 走 subprocess（不 import）；MinerU Step1-3 stdlib urllib，
Step4 CDN 下载用 curl_cffi（本机 Windows OpenSSL 被 cdn-mineru CDN anti-bot 拒，
用户 2026-07-18 授权局部放宽零依赖，详见 mineru-spike.md「三次 spike 补充」）。
职责：递归扫描输入 → 按扩展名分流（md 拷 / Office+文本 markitdown / pdf+图片 MinerU /
未识别 unsupported）→ 产 .ingest-in/<id>.md + _index.json。止步于此；
type 识别 + 去 chrome + 落 raw/<type>/ 由 agent 编排（语义）。spec v3。
"""
import sys, os, json, shutil, subprocess, datetime, urllib.request, urllib.error, time
from pathlib import Path

INGEST_DIR = ".ingest-in"  # vault 下瞬态暂存（gitignored）

_EXT_MARKITDOWN = {".docx", ".xlsx", ".pptx", ".html", ".htm", ".csv", ".json", ".txt"}
_EXT_MINERU = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tiff", ".webp"}
_EXT_MD = {".md", ".markdown"}

# 扩展名 → magic 实际类型（与 _sniff_kind 返回值对齐；用于 magic 护栏比对）
_EXT_TO_KIND = {".pdf": "pdf", ".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg",
                ".gif": "gif", ".bmp": "bmp", ".webp": "webp", ".tiff": "tiff"}


def clear_ingest_dir(vault_root) -> Path:
    """清空 <vault>/.ingest-in/（瞬态，每次 run 重建）。返回目录 Path。"""
    d = Path(vault_root) / INGEST_DIR
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    return d


def scan(input_path):
    """递归 yield 文件，跳过 .git 等非内容目录。"""
    skip_dirs = {".git", ".ingest-in", ".staging", ".session", "__pycache__", ".idea", ".vscode"}
    root = Path(input_path)
    if root.is_file():
        yield root
        return
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if any(part in skip_dirs for part in p.parts):
            continue
        yield p


def _unique_stem(ingest_dir: Path, stem: str) -> str:
    """暂存文件名冲突 → 加 -<n> 后缀保唯一（spec §5/§9 slug 冲突）。
    note.md 已在 → note-1；note-1 也在 → note-2。仅落盘分支调用（ok 类）；
    failed/unsupported 不落盘，id 用 file.stem。"""
    candidate, n = stem, 1
    while (ingest_dir / f"{candidate}.md").exists():
        candidate = f"{stem}-{n}"
        n += 1
    return candidate


def _entry(file: Path, status: str, converter: str = "", stem: str = None, version: str = "") -> dict:
    return {
        "id": stem if stem is not None else file.stem,
        "source_path": str(file).replace("\\", "/"),
        "ext": file.suffix.lower(),
        "converter": converter,
        "converter_version": version,
        "converted_at": datetime.date.today().isoformat(),
        "status": status,
        "suggested_type": "",
        "quality_note": "",
    }


def check_markitdown() -> bool:
    """shutil.which 跨平台检测 markitdown（不用 POSIX which，Windows 无）。"""
    return shutil.which("markitdown") is not None


def convert_markitdown(file: Path):
    """subprocess 调 markitdown CLI → md。返回 (md|None, status, error|None)。
    status ∈ {ok, failed}（与 convert_mineru 3-tuple 同构，main 统一 if status != "ok"）。
    UTF-8 编码契约（中文 Windows 默认 GBK 解码会崩，CPython #105312）。"""
    try:
        result = subprocess.run(
            ["markitdown", str(file)],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"},
            timeout=300,
        )
    except subprocess.TimeoutExpired:
        return None, "failed", "markitdown 超时"
    except FileNotFoundError:
        return None, "failed", "markitdown 未安装"
    if result.returncode != 0:
        return None, "failed", result.stderr or f"markitdown rc={result.returncode}"
    return result.stdout, "ok", None


_MD_VERSION_CACHE = None

def _markitdown_version(force_refresh: bool = False) -> str:
    """启动时取一次 markitdown --version，缓存。失败 → 'unknown'。
    force_refresh=True 绕缓存重取（测试隔离用，防跨 test 复用旧 cache，#8）。"""
    global _MD_VERSION_CACHE
    if _MD_VERSION_CACHE is not None and not force_refresh:
        return _MD_VERSION_CACHE
    try:
        r = subprocess.run(["markitdown", "--version"], capture_output=True,
                           encoding="utf-8", errors="replace", timeout=10,
                           env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
        _MD_VERSION_CACHE = (r.stdout or r.stderr).strip() or "unknown"
    except Exception:
        _MD_VERSION_CACHE = "unknown"
    return _MD_VERSION_CACHE


# ---------- MinerU 在线分支（Task 6）----------
# spike 实测（mineru-spike.md）：Agent 轻量 API（免登录），4 步全异步（POST 申请→PUT 上传→轮询 GET→下载 GET md）。
_MINERU_ENDPOINT = "https://mineru.net/api/v1/agent/parse/file"  # POST 申请 task_id + 签名 PUT URL
_MINERU_POLL = "https://mineru.net/api/v1/agent/parse/{task_id}"  # GET 轮询 task 状态
_MINERU_POLL_INTERVAL = 3   # 轮询间隔（秒）
_MINERU_POLL_DEADLINE = 300  # 轮询总超时（与 markitdown 对齐）


def _sniff_kind(path: Path) -> str:
    """读文件头 12 字节判二进制实际类型（pdf/图片）；文本/Office ZIP 返 ''（无 magic 或共用 PK 头）。
    magic 护栏：防扩展名误命名（伪 PDF/图片）送 MinerU 浪费配额——扩展名 ≠ 文件头 → unsupported。"""
    try:
        with open(path, "rb") as f:
            head = f.read(12)
    except OSError:
        return ""
    if head.startswith(b"%PDF"):                                    return "pdf"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):                        return "png"
    if head.startswith(b"\xff\xd8\xff"):                            return "jpeg"
    if head.startswith(b"GIF8"):                                    return "gif"
    if head.startswith(b"BM"):                                      return "bmp"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":               return "webp"
    if head.startswith(b"II*\x00") or head.startswith(b"MM\x00*"):  return "tiff"
    return ""


def mineru_mode() -> bool:
    """INGEST_PDF_BACKEND=mineru（默认）→ True；=markitdown → False（关 MinerU，全本地）。"""
    return os.environ.get("INGEST_PDF_BACKEND", "mineru").lower() == "mineru"


def check_mineru_reachable(timeout: int = 5) -> bool:
    """ping MinerU 在线（mineru 模式才调）。无 health endpoint，实测可行：GET 主端点判响应——
    非「连接拒绝/超时」即视为可达（含 4xx/5xx 如 405 method not allowed 也算 TCP/HTTP 可达）。"""
    try:
        urllib.request.urlopen(_MINERU_ENDPOINT, timeout=timeout)
        return True
    except urllib.error.HTTPError:
        return True  # 有 HTTP 响应（405/4xx/5xx）也算可达
    except Exception:
        return False  # URLError（连接拒绝/DNS/超时）→ 不可达


def convert_mineru(file: Path):
    """MinerU Agent 轻量 API（免登录，异步 4 步）：申请→PUT 上传→轮询→下载 md。
    返回 (md|None, status, err|None)。status ∈ {ok, failed, rate_limited, low_text}。
    spike 实测真相源：mineru-spike.md（plan brief 的同步 multipart 假设错误，已弃用）。"""
    try:
        # Step 1：申请 task_id + OSS 签名上传 URL
        body = json.dumps({"file_name": file.name, "language": "ch",
                           "enable_table": True, "is_ocr": False,
                           "enable_formula": True}).encode("utf-8")
        req = urllib.request.Request(_MINERU_ENDPOINT, data=body,
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=60) as resp:
            d = json.loads(resp.read().decode("utf-8"))
        if d.get("code") != 0:
            return None, "failed", f"MinerU 提交失败: {d.get('msg')}"
        task_id = d["data"]["task_id"]; file_url = d["data"]["file_url"]
        # Step 2：PUT 上传文件原始字节到 OSS 签名 URL（不设 Content-Type）
        with open(file, "rb") as fh: data = fh.read()
        # 空 Content-type 阻止 urllib 默认 form-urlencoded——OSS 签名假设 PUT 无 CT（API 文档 requests.put(data=f) 行为）；urllib 自动加 form-urlencoded 会致 403 SignatureDoesNotMatch（二次 spike 实测，见 mineru-spike.md「二次 spike 补充」）
        up = urllib.request.Request(file_url, data=data, method="PUT", headers={"Content-type": ""})
        urllib.request.urlopen(up, timeout=120).read()
        # Step 3：轮询任务状态（state ∈ {done, failed} 退出，否则 sleep 继续轮询）
        deadline = time.monotonic() + _MINERU_POLL_DEADLINE
        md_url = None
        while time.monotonic() < deadline:
            pr = urllib.request.Request(_MINERU_POLL.format(task_id=task_id), method="GET")
            with urllib.request.urlopen(pr, timeout=60) as resp:
                st = json.loads(resp.read().decode("utf-8"))["data"]
            if st["state"] == "done":
                md_url = st["markdown_url"]; break
            if st["state"] == "failed":
                return None, "failed", f"MinerU 解析失败: {st.get('err_msg')}"
            time.sleep(_MINERU_POLL_INTERVAL)
        if md_url is None:
            return None, "failed", "MinerU 轮询超时"
        # Step 4：下载 markdown（CDN，返回 md 纯文本，非 JSON）
        # urllib(OpenSSL) 被 cdn-mineru CDN anti-bot 拒（WinError 10053），用 curl_cffi 模拟浏览器 TLS 指纹（三次 spike 实测，见 mineru-spike.md「三次 spike 补充」段）
        from curl_cffi import requests as _cffi
        r = _cffi.get(md_url, timeout=60, impersonate="chrome")
        md = r.text
        if not md.strip():
            return None, "low_text", "MinerU 返回空文本"
        return md, "ok", None
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return None, "rate_limited", "MinerU 限流（IP 频率撞顶）"
        return None, "failed", f"MinerU HTTP {e.code}"
    except ModuleNotFoundError:
        return None, "failed", "CDN 下载需 curl_cffi：pip install curl_cffi（urllib 被 cdn-mineru anti-bot 拒）"
    except Exception as e:
        return None, "failed", f"MinerU 异常: {e}"


def main(argv) -> int:
    if sys.version_info < (3, 10):
        sys.stderr.write("ingest_front 需 Python ≥3.10（对齐 markitdown）\n")
        return 1
    if len(argv) != 2:
        sys.stderr.write("用法: ingest_front.py <input-path> <vault>\n")
        return 1
    input_path, vault = argv
    if not Path(input_path).exists():
        sys.stderr.write(f"输入不存在: {input_path}\n")
        return 1

    ingest_dir = clear_ingest_dir(vault)
    # 启动自检：markitdown 未装警告 + MinerU ping（mineru 模式才 ping；不可达则 PDF/图片分支整支跳过）
    if not check_markitdown():
        sys.stderr.write("warning: markitdown 未装（Office/文本将 failed）。pip install 'markitdown[all]'\n")
    mineru_ping_ok = mineru_mode() and check_mineru_reachable()
    if mineru_mode() and not mineru_ping_ok:
        sys.stderr.write("warning: MinerU 在线不可达（PDF/图片分支整支跳过，逐份标 failed）\n")

    entries = []
    for f in scan(input_path):
        ext = f.suffix.lower()
        if ext in _EXT_MD:
            stem = _unique_stem(ingest_dir, f.stem)
            (ingest_dir / f"{stem}.md").write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
            entries.append(_entry(f, "ok", "copy", stem=stem, version="copy"))
        elif ext in _EXT_MARKITDOWN:
            if not check_markitdown():
                e = _entry(f, "failed", "markitdown-local")
                e["quality_note"] = "markitdown 未安装"
                entries.append(e)
                continue
            md, status, err = convert_markitdown(f)
            if status != "ok":
                e = _entry(f, status, "markitdown-local")
                e["quality_note"] = err or ""
                entries.append(e)
                continue
            stem = _unique_stem(ingest_dir, f.stem)
            (ingest_dir / f"{stem}.md").write_text(md, encoding="utf-8")
            entries.append(_entry(f, "ok", "markitdown-local", stem=stem, version=_markitdown_version()))
        elif ext in _EXT_MINERU:
            actual = _sniff_kind(f)
            if actual == "" or actual != _EXT_TO_KIND.get(ext):
                # magic 护栏：扩展名与文件头不符（伪 PDF/图片）→ unsupported，不送 MinerU 省配额
                e = _entry(f, "unsupported", converter="")
                e["quality_note"] = f"扩展名 {ext} 与文件头（{actual or '非二进制'}）不符，跳过 MinerU"
                entries.append(e); continue
            if not mineru_mode():
                # 开关关：PDF/图片走本地 markitdown 回退
                if not check_markitdown():
                    e = _entry(f, "failed", "markitdown-local"); e["quality_note"] = "markitdown 未安装"
                    entries.append(e); continue
                md, status, err = convert_markitdown(f)
                if status != "ok":
                    e = _entry(f, status, "markitdown-local"); e["quality_note"] = err or ""
                    entries.append(e); continue
                stem = _unique_stem(ingest_dir, f.stem)
                (ingest_dir / f"{stem}.md").write_text(md, encoding="utf-8")
                e = _entry(f, "ok", "markitdown-local", stem=stem, version=_markitdown_version())
                if ext in {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tiff", ".webp"}:
                    e["quality_note"] = "图片走 markitdown 本地（INGEST_PDF_BACKEND=markitdown）；可改 agent 视觉"
                entries.append(e)
            elif not mineru_ping_ok:
                # 启动 ping 不可达 → 整支跳过（spec §5：仅中止 pdf/图片分支），不逐份重试网络
                e = _entry(f, "failed", "mineru-online"); e["quality_note"] = "MinerU 启动 ping 不可达（整支跳过）"
                entries.append(e); continue
            else:
                md, status, err = convert_mineru(f)
                if status != "ok":
                    e = _entry(f, status, "mineru-online"); e["quality_note"] = err or ""
                    entries.append(e); continue
                stem = _unique_stem(ingest_dir, f.stem)
                (ingest_dir / f"{stem}.md").write_text(md, encoding="utf-8")
                entries.append(_entry(f, "ok", "mineru-online", stem=stem, version="online-free"))
        else:
            entries.append(_entry(f, "unsupported"))

    (ingest_dir / "_index.json").write_text(
        json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = sum(1 for e in entries if e["status"] == "ok")
    print(f"ingest_front: {ok}/{len(entries)} ok → {ingest_dir}/_index.json")
    if ok == 0 and entries:
        sys.stderr.write("error: 0 ok（全 failed/unsupported）——检查 markitdown/MinerU 环境\n")
        return 2  # silent 全失败保护；部分 failed 仍 rc=0（单份失败不阻塞）
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
