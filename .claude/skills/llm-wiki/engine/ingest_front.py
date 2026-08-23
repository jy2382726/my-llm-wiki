#!/usr/bin/env python3
"""ingest_front: 异构文档 → 标准 raw 归一化前端（BL-3）。

依赖：markitdown 走 subprocess（不 import）；MinerU 精准解析 API 4 步主 curl_cffi
（impersonate=chrome 解 cdn-mineru TLS 指纹；Step 2 PUT 例外用 urllib 空 CT——curl_cffi PUT
强制 octet-stream 破坏 OSS 空 CT 签名；2026-07-18 起授权局部放宽零依赖）。
职责：递归扫描输入 → 按扩展名分流（md 拷 / Office+文本 markitdown / pdf+图片 MinerU /
未识别 unsupported）→ 产 .ingest-in/<id>.md + _index.json。止步于此；
type 识别 + 去 chrome + 落 raw/<type>/ 由 agent 编排（语义）。
"""
import sys, os, json, shutil, subprocess, datetime, time, re
from pathlib import Path

_SKILL_DIR = Path(__file__).resolve().parent.parent  # engine/ 父 = skill 根（.claude/skills/llm-wiki/，对齐 compile _ENGINE_DIR）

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


# BL-24 D6：图片链接改写正则（据 Task 7 spike 定稿：alt 空、无 title、无 ./、扁平 64-hex.jpg）
_IMG_LINK_RE = re.compile(r'!\[([^\]]*)\]\(images/([^)\s]+)(?:\s+"[^"]*")?\)')


def _rewrite_image_links(md: str, new_dir: str) -> str:
    """BL-24 D6：md 内 ![](images/xxx) → ![](new_dir/xxx)（仅图片语法，保留 alt + 可选 title）。
    正则据 Task 7 spike 验证 MinerU full.md 实际格式定稿：alt 全空、无 title、无 ./、扁平。"""
    return _IMG_LINK_RE.sub(lambda m: f'![{m.group(1)}]({new_dir}/{m.group(2)})', md)


# BL-24 扩展（Task 11）：raw 图链规整正则——任意 …images/<file> 前缀 → 裸 images/<file>。
# 与 _IMG_LINK_RE / _rewrite_image_links 反向（它给 .ingest-in 扁平 images/→<stem>.images/）；
# 本正则规整 .ingest-in 带过来的 <stem>.images/、遗留裸 images/、./images/、foo/images/ 等任一
# 前缀 → 统一裸 images/<file>（B2 目录式 index.md + 同目录 images/，相对引用天然成立）。
# BL-34：前缀段用 (?:(?!]\().)*? 非贪婪到 images/——放行 stem 含空格/`)`（如 Agent Skill...(4)），
# 同时用负向前瞻 ]( 防止 re.sub 跨链静默删除（.*? 会在多链接同行时跨 ) 和 ]( 吞掉前一链）。
_RAW_IMG_RE = re.compile(r'!\[([^\]]*)\]\((?:(?!]\().)*?images/([^)\s]+)(?:\s+"[^"]*")?\)')


def place_raw_images(vault, stem, raw_type, raw_id) -> int:
    """BL-24 扩展（Task 11）：agent 建 raw md 后调，把 `.ingest-in/<stem>.images/` 的图落到
    `raw/<raw_type>/<raw_id>/images/`（B2 目录式），并把 `raw/<raw_type>/<raw_id>/` 内唯一 md
    里的图链（任意 `<prefix>images/<file>` 前缀——.ingest-in 带过来的 `<stem>.images/` 或遗留裸
    `images/`）规整成裸 `images/<file>`（md + 同目录 images/，相对引用天然成立，零 stem 前缀）。

    前提：agent 已按 `images_count` 决定布局——有图则写 `raw/<raw_type>/<raw_id>/<标题>.md`
    （B2 目录式，文件名=标题）；无图则写 `raw/<raw_type>/<raw_id>.md`（扁平）。本 helper 只在有图时激活。

    无图（`.ingest-in/<stem>.images/` 不存在或无文件）→ no-op，返回 0（agent 已写扁平 md）。
    返回落盘图数。"""
    src = Path(vault) / INGEST_DIR / f"{stem}.images"
    if not src.is_dir():
        return 0
    files = [p for p in src.iterdir() if p.is_file()]
    if not files:
        return 0  # 空目录（无图）→ no-op
    dst = Path(vault) / "raw" / raw_type / str(raw_id) / "images"
    dst.mkdir(parents=True, exist_ok=True)
    for f in files:
        (dst / f.name).write_bytes(f.read_bytes())
    # 定位目录内唯一 md（与文件名解耦——文件名已标题化，不再硬编码 index.md）规整图链
    # （任意前缀 → 裸 images/）。byte-preserving（read_bytes/write_bytes）：只改图链子串，
    # 不翻转行尾（BL-26 归一 + .gitattributes 兜底之外，helper 自身干净）。
    mds = [p for p in dst.parent.glob("*.md") if p.is_file()]
    if not mds:
        raise ValueError(f"raw 目录缺 md（agent 应先写 md 再调 helper）: {dst.parent}")
    if len(mds) > 1:
        raise ValueError(f"raw 目录多 md（须唯一）: {[p.name for p in mds]}")
    md_text = mds[0].read_bytes().decode("utf-8")
    md_text = _RAW_IMG_RE.sub(r'![\1](images/\2)', md_text)
    mds[0].write_bytes(md_text.encode("utf-8"))
    return len(files)


def _flat_fm_keys(text: str):
    """极简 frontmatter 键值提取（顶层 `key: scalar`；遇缩进续行返回 None = 复杂形态）。
    仅供 normalize_md 的 diff 校验用（不 import compile，ingest_front 保持独立）。"""
    lines = text.split("\n")
    start = 0
    while start < len(lines) and lines[start].strip() == "":
        start += 1
    if start >= len(lines) or lines[start].strip() != "---":
        return {}
    result = {}
    for ln in lines[start + 1:]:
        if ln.strip() == "---":
            return result
        if ln.startswith((" ", "\t")):
            return None                    # 续行 → 复杂形态
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)$", ln)
        if m:
            result[m.group(1)] = m.group(2).strip()
    return None                            # 无闭合 --- → 异常


_FILENAME_ILLEGAL = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WIN_RESERVED = {"con", "prn", "aux", "nul",
                 "com1", "com2", "com3", "com4", "com5", "com6", "com7", "com8", "com9",
                 "lpt1", "lpt2", "lpt3", "lpt4", "lpt5", "lpt6", "lpt7", "lpt8", "lpt9"}


def sanitize_filename(name: str) -> str:
    """raw 文件名 sanitize：空格/全角空格→`_`；Windows 非法字符→`_`（替换保长度，全角冒号
    合法保留——与 tag 段 sanitize 同族不同则，文件名只受文件系统约束）；去首尾空格与结尾
    `.`；>80 截断（截后复剥结尾 `.`/空格）；保留设备名追加 `_`；结果空 → ValueError
    （调用方降级下一取值级）。"""
    out = name.replace(" ", "_").replace("　", "_")
    out = _FILENAME_ILLEGAL.sub("_", out)
    out = out.strip().rstrip(". ")
    if len(out) > 80:
        out = out[:80].rstrip(". ")
    if not out:
        raise ValueError(f"文件名 sanitize 后为空: {name!r}")
    if out.lower() in _WIN_RESERVED:
        out += "_"
    return out


def derive_raw_title(md_path) -> str:
    """三级取值链（存量迁移与未来入库同一条链）：fm `title` → 正文首个 h1 → 所在目录名。
    每级先 sanitize_filename，空/失败降级下一级；全空返回 ""（调用方兜底保留 index.md，
    由 lint raw_index_filename 点名）。fm 用 _flat_fm_keys（复杂形态 None → 安全降级 h1）。"""
    p = Path(md_path)
    text = p.read_bytes().decode("utf-8")
    lines = text.split("\n")
    cand = ""
    fm_keys = _flat_fm_keys(text)
    if fm_keys:
        cand = str(fm_keys.get("title", "")).strip()
    if not cand:                                   # h1：跳过 frontmatter 区后的首个 "# " 行
        start = 0
        while start < len(lines) and lines[start].strip() == "":
            start += 1
        body = lines
        if start < len(lines) and lines[start].strip() == "---":
            for i in range(start + 1, len(lines)):
                if lines[i].strip() == "---":
                    body = lines[i + 1:]
                    break
        for ln in body:
            if ln.strip().startswith("# "):
                cand = ln.strip()[2:].strip()
                break
    if not cand:
        cand = p.parent.name
    if not cand:
        return ""
    try:
        return sanitize_filename(cand)
    except ValueError:
        return ""


def normalize_md(src_dir, dest_dir, strip_keys=("html_blocks", "images")) -> dict:
    """--normalize-md 核心（BL-44①）：飞书型 md 归一化 src/{index.md,images/} → dest/<标题>.md（源侧 index.md 是飞书导出格式，不改）。
    - 行级删 frontmatter 噪音键（不重序列化，raw 保真）；
    - 防御（diff 校验）：删键前后 _flat_fm_keys 均非 None 且 diff == 仅少指定键，
      否则 ValueError 不落盘（多行折叠值删不干净等）；
    - images/ 全量拷（含 orphan）；byte-preserving（read_bytes/write_bytes）；先拷图后写 md（中途失败不落半成品 md）；
    - 报告 missing_h1（首行非 `# `——检测不自动加）。"""
    src = Path(src_dir); dest = Path(dest_dir)
    md_path = src / "index.md"
    if not md_path.exists():
        raise ValueError(f"源缺 index.md: {src}")
    raw = md_path.read_bytes()
    text = raw.decode("utf-8")
    lines = text.split("\n")
    # 定位 frontmatter 区
    start = 0
    while start < len(lines) and lines[start].strip() == "":
        start += 1
    fm_end = None
    if start < len(lines) and lines[start].strip() == "---":
        for i in range(start + 1, len(lines)):
            if lines[i].strip() == "---":
                fm_end = i; break
    stripped = []
    if fm_end is not None:
        fm_lines = lines[start + 1:fm_end]
        new_fm = [ln for ln in fm_lines
                  if not any(ln.startswith(k + ":") for k in strip_keys)]
        before, after = _flat_fm_keys(text), None
        cand_text = "\n".join(lines[:start + 1] + new_fm + lines[fm_end:])
        after = _flat_fm_keys(cand_text)
        if before is None or after is None:
            raise ValueError("frontmatter 含多行/折叠值（行级删除不安全），请人工处理")
        expected = {k: v for k, v in before.items() if k not in strip_keys}
        if after != expected:
            raise ValueError(f"删键 diff 校验失败: 期望仅移除 {strip_keys}")
        stripped = [k for k in strip_keys if k in before]
        lines = lines[:start + 1] + new_fm + lines[fm_end:]
        text = "\n".join(lines)
    dest.mkdir(parents=True, exist_ok=True)
    # images 全量拷（先拷图后写 md——拷图中途 OSError 时 dest 只余 images/、无半成品 md，重跑覆盖自愈）
    img_count = 0
    src_img = src / "images"
    if src_img.exists():
        for f in sorted(src_img.iterdir()):
            if f.is_file():
                (dest / "images").mkdir(exist_ok=True)
                shutil.copyfile(f, dest / "images" / f.name)
                img_count += 1
    # missing_h1（原逻辑前移）：用**替换后**的闭合索引（删键使 fm 缩短，原 fm_end 过期）
    close = start + 1 + len(new_fm) if fm_end is not None else None
    body_first = next((ln for ln in lines[close + 1:] if ln.strip() != "") if close is not None
                      else (ln for ln in lines if ln.strip() != ""), "")
    missing_h1 = not body_first.startswith("# ")
    # 目标侧文件名 = 标题（三级链 fm title → h1（= body_first 删键后口径）→ dest 目录名；
    # sanitize 后空降级下一级，全空保留 index.md 由 lint raw_index_filename 点名）
    title = ""
    fm_keys = _flat_fm_keys(text)
    if fm_keys:
        title = str(fm_keys.get("title", "")).strip()
    if not title and body_first.startswith("# "):
        title = body_first.strip()[2:].strip()
    out_name = "index.md"
    for cand in (title, dest.name):
        if not cand:
            continue
        try:
            out_name = sanitize_filename(cand) + ".md"
            break
        except ValueError:
            continue
    (dest / out_name).write_bytes(text.encode("utf-8"))
    return {"stripped": stripped, "images": img_count, "missing_h1": missing_h1,
            "filename": out_name}


def _entry(file: Path, status: str, converter: str = "", stem: str = None,
           version: str = "", images_count: int = 0) -> dict:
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
        "images_count": images_count,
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


# ---------- MinerU 在线分支（精准解析 API，全 curl_cffi）----------
# 本机实测 mineru.net ✅ / cdn-mineru 仅 curl_cffi 通（OpenSSL 被拒）。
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


def _read_mineru_token() -> str:
    """MINERU_API_KEY env（MinerU 精准解析 token，mineru.net API 管理页创建）。空串=未配。"""
    return os.environ.get("MINERU_API_KEY", "").strip()


def _read_mineru_model() -> str:
    """MINERU_MODEL env（默认 vlm；可选 pipeline）。"""
    return os.environ.get("MINERU_MODEL", "vlm").strip() or "vlm"


def _load_dotenv(dotenv_path=None):
    """读 .env（默认 _SKILL_DIR/.env）注入 os.environ——shell env 优先（不覆盖已设），
    跳过注释/空行/无等号行，去引号；无文件不崩。dotenv_path 测试注入用。"""
    p = Path(dotenv_path) if dotenv_path else _SKILL_DIR / ".env"
    if not p.is_file():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:  # shell env 优先（用户 shell export 不被 .env 覆盖）
            os.environ[k] = v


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
    """ping MinerU 在线（curl_cffi，统一栈）。GET 精准解析域判网络可达——
    非「连接拒绝/超时」即视为可达（含 4xx/5xx 也算 TCP/HTTP 可达）。
    curl_cffi 未装 → False（早失败，mineru 分支整支跳过，对齐 token 缺失处理）。"""
    try:
        from curl_cffi import requests as _cffi
        _cffi.get(_MINERU_PRECISION_BASE, timeout=timeout, impersonate="chrome")
        return True  # 任何 HTTP 响应都算可达
    except Exception:
        return False  # 网络拒绝/DNS/超时/curl_cffi 缺 → 不可达


def convert_mineru(file: Path, token: str = None, model: str = None):
    """MinerU 精准解析 API（Bearer token，异步 4 步，全 curl_cffi）：
    POST file-urls/batch 申请上传 URL → PUT 上传 → GET 轮询（state 含 converting）→
    下载 full_zip_url zip + zipfile 解压取 full.md。
    返回 (md|None, status, err|None, images)。images = {filename: bytes}（zip 内
    images/* 全提取）；status != 'ok' 时 images={}。status ∈ {ok, failed, rate_limited, low_text}。
    token/model 为 None 时从 env 读（_read_mineru_token/_read_mineru_model）——
    向后兼容旧 convert_mineru(f) 调用（Task 1 不改 main）。测试显式传避免依赖 env。
    Step 2 PUT 用 urllib 空 CT（curl_cffi PUT+data 强制 octet-stream 破坏 OSS 空 CT 签名，
    本机实测 curl_cffi 4 组合全 403）；Step 1 POST / Step 3 GET 轮询 / Step 4 CDN zip 仍
    curl_cffi（PUT 是唯一例外）。"""
    import io, zipfile
    images = {}  # 失败路径默认空，ok 路径在 zip 解析段填充
    token = token or _read_mineru_token()
    model = model or _read_mineru_model()
    auth = {"Authorization": f"Bearer {token}"}
    try:
        # BL-33：curl_cffi import 在 try 内——缺失时 except ModuleNotFoundError 返友好提示，
        # 不传播 ModuleNotFoundError 给调用方（旧 import 在 try 外致 except 是死代码）
        from curl_cffi import requests as _cffi
        from curl_cffi.requests.exceptions import Timeout as _CffiTimeout, ConnectionError as _CffiConnError
        # Step 1：申请上传 URL（精准解析 batch 接口，单文件申请 1 链接；extract/task 只接 URL 不能直传）
        r1 = _cffi.post(f"{_MINERU_PRECISION_BASE}/file-urls/batch",
            headers={**auth, "Content-Type": "application/json"}, impersonate="chrome", timeout=60,
            json={"files": [{"name": file.name, "is_ocr": False,
                             "enable_table": True, "enable_formula": True, "language": "ch"}],
                  "model_version": model})
        if r1.status_code == 429:
            return None, "rate_limited", "MinerU 限流（提交撞顶）", {}
        d1 = r1.json()
        if d1.get("code") != 0:
            return None, "failed", _map_mineru_err(d1), {}
        batch_id = d1["data"]["batch_id"]
        file_url = d1["data"]["file_urls"][0]
        # Step 2：PUT 上传文件字节到 OSS 签名 URL。curl_cffi（基于 curl）PUT+data 强制发
        # Content-Type: application/octet-stream 破坏 OSS 签名（签名假设空 CT；本机实测
        # curl_cffi 4 组合（默认/空CT/无impersonate/双header）全 403，headers={"Content-Type":""} 无法覆盖；urllib 空 CT PUT 通）。
        # PUT 是 curl_cffi 唯一例外，其余 POST/GET/CDN 仍 curl_cffi。
        import urllib.request, urllib.error
        with open(file, "rb") as fh: data = fh.read()
        up = urllib.request.Request(file_url, data=data, method="PUT", headers={"Content-type": ""})
        try:
            urllib.request.urlopen(up, timeout=120).read()
        except urllib.error.HTTPError as e:
            return None, "failed", f"MinerU 上传失败 HTTP {e.code}", {}
        # Step 3：轮询 batch 结果（state ∈ waiting-file/pending/running/converting/done/failed）
        deadline = time.monotonic() + _MINERU_POLL_DEADLINE
        zip_url = None
        while time.monotonic() < deadline:
            r3 = _cffi.get(f"{_MINERU_PRECISION_BASE}/extract-results/batch/{batch_id}",
                headers=auth, impersonate="chrome", timeout=60)
            if r3.status_code == 429:
                return None, "rate_limited", "MinerU 限流（轮询撞顶）", {}
            item = r3.json()["data"]["extract_result"][0]
            st = item.get("state")
            if st == "done":
                zip_url = item.get("full_zip_url"); break
            if st == "failed":
                return None, "failed", f"MinerU 解析失败: {item.get('err_msg')}", {}
            time.sleep(_MINERU_POLL_INTERVAL)  # waiting-file/pending/running/converting 继续
        if zip_url is None:
            return None, "failed", "MinerU 轮询超时", {}
        # Step 4：下载 zip（cdn-mineru CDN，curl_cffi impersonate 解 TLS 指纹）+ 解压取 full.md
        r4 = _cffi.get(zip_url, impersonate="chrome", timeout=120)
        if r4.status_code != 200:
            return None, "failed", f"MinerU zip 下载失败 HTTP {r4.status_code}", {}
        with zipfile.ZipFile(io.BytesIO(r4.content)) as zf:
            names = zf.namelist()
            md_name = "full.md" if "full.md" in names else next(
                (n for n in names if n.endswith("full.md")), None)
            if md_name is None:
                return None, "failed", "MinerU zip 内无 full.md", {}
            md = zf.read(md_name).decode("utf-8", "replace")
            # BL-24: 提取 images/* → {basename: bytes}（遍历全部条目，含 orphan）
            for n in names:
                if n.startswith("images/") and not n.endswith("/"):
                    images[Path(n).name] = zf.read(n)
        if not md.strip():
            return None, "low_text", "MinerU 返回空文本", {}
        return md, "ok", None, images
    except ModuleNotFoundError:
        return None, "failed", "MinerU 需 curl_cffi：pip install curl_cffi（urllib/requests 被 cdn-mineru anti-bot 拒）", {}
    except _CffiTimeout:
        return None, "failed", "MinerU 网络超时（POST/轮询/CDN 任一步超时），检查网络或文档过大", {}
    except _CffiConnError:
        return None, "failed", "MinerU 不可达（网络/DNS/拒绝连接），检查连接", {}
    except Exception as e:
        return None, "failed", f"MinerU 异常: {e}", {}


def _ensure_utf8_stdio():
    """跨平台强制 stdout/stderr UTF-8（BL-25）：不判断平台，统一 utf-8——
    Linux/Mac 本就 utf-8 则无变化，Windows GBK 则修正。reconfigure 不可用 /
    stream 已关闭 / 重定向到非 TextIOWrapper 时静默跳过，绝不阻塞脚本逻辑。"""
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


def main(argv) -> int:
    _ensure_utf8_stdio()
    if sys.version_info < (3, 10):
        sys.stderr.write("ingest_front 需 Python ≥3.10（对齐 markitdown）\n")
        return 1
    # BL-24 扩展（Task 11）：--place-raw-images 子命令——agent 搬 .ingest-in/<stem>.images/
    # 到 raw/<type>/<id>/images/（B2 目录式）+ 规整图链。子命令短路在 _load_dotenv 前（不需 MinerU env）。
    if argv and argv[0] == "--place-raw-images":
        if len(argv) != 5:
            sys.stderr.write("用法: ingest_front.py --place-raw-images <vault> <stem> <raw_type> <raw_id>\n")
            return 1
        _, vault, stem, raw_type, raw_id = argv
        print(place_raw_images(vault, stem, raw_type, raw_id))
        return 0
    if argv and argv[0] == "--normalize-md":
        args = argv[1:]
        strip_keys = ("html_blocks", "images")
        if "--strip-keys" in args:
            i = args.index("--strip-keys")
            if i + 1 >= len(args):
                sys.stderr.write("用法: ingest_front.py --normalize-md <src_dir> <dest_dir> [--strip-keys k1,k2]\n")
                return 1
            strip_keys = tuple(s.strip() for s in args[i + 1].split(",") if s.strip())
            args = args[:i] + args[i + 2:]
        if len(args) != 2:
            sys.stderr.write("用法: ingest_front.py --normalize-md <src_dir> <dest_dir> [--strip-keys k1,k2]\n")
            return 1
        try:
            report = normalize_md(args[0], args[1], strip_keys)
        except (ValueError, OSError) as e:
            sys.stderr.write(f"normalize-md 失败: {e}\n")
            return 1
        print(f"normalize-md: 删键 {report['stripped']} / 拷图 {report['images']}"
              + (" / ⚠️ 缺 h1（agent 决定是否补）" if report["missing_h1"] else ""))
        return 0
    _load_dotenv()  # 加载 Skill 根 .env 注入 env（shell 优先），后续 _read_mineru_token/model 读到
    if len(argv) != 2:
        sys.stderr.write("用法: ingest_front.py <input-path> <vault>\n")
        return 1
    input_path, vault = argv
    if not Path(input_path).exists():
        sys.stderr.write(f"输入不存在: {input_path}\n")
        return 1

    ingest_dir = clear_ingest_dir(vault)
    # 启动自检：markitdown 未装警告 + MinerU token/reachable（mineru 模式才检测；缺 token 或不可达 → PDF/图片分支整支跳过）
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
            elif not mineru_reachable or not token:
                # 启动 ping 不可达 或 token 缺失 → 整支跳过（spec §5：仅中止 pdf/图片分支），不逐份重试
                e = _entry(f, "failed", "mineru-online")
                e["quality_note"] = "MinerU 不可用（网络不可达或缺 MINERU_API_KEY），整支跳过"
                entries.append(e); continue
            else:
                md, status, err, images = convert_mineru(f, token, model)
                if status != "ok":
                    e = _entry(f, status, "mineru-online"); e["quality_note"] = err or ""
                    entries.append(e); continue
                stem = _unique_stem(ingest_dir, f.stem)
                # BL-24: 图落 .ingest-in/<stem>.images/（D5 扁平 + 对齐飞书 B2）
                if images:
                    img_dir = ingest_dir / f"{stem}.images"
                    img_dir.mkdir(parents=True, exist_ok=True)
                    for name, data in images.items():
                        (img_dir / name).write_bytes(data)
                    md = _rewrite_image_links(md, f"{stem}.images")
                (ingest_dir / f"{stem}.md").write_text(md, encoding="utf-8")
                entries.append(_entry(f, "ok", "mineru-online", stem=stem,
                                      version=model, images_count=len(images)))
        else:
            entries.append(_entry(f, "unsupported"))

    (ingest_dir / "_index.json").write_text(
        json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = sum(1 for e in entries if e["status"] == "ok")
    failed = sum(1 for e in entries if e["status"] == "failed")
    unsupported = sum(1 for e in entries if e["status"] == "unsupported")
    print(f"ingest_front: {ok}/{len(entries)} ok → {ingest_dir}/_index.json")
    if failed > 0 and ok == 0:
        sys.stderr.write("error: 0 ok（全 failed）——检查 markitdown/MinerU 环境\n")
        return 2  # 真失败（环境问题）才 rc=2；全 unsupported（无 failed）不再误触发
    if unsupported > 0 and ok == 0:
        sys.stderr.write(f"warning: {unsupported} 份 unsupported（格式不可识别），无 failed\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
