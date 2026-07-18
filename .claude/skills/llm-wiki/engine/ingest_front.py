#!/usr/bin/env python3
"""ingest_front: 异构文档 → 标准 raw 归一化前端（BL-3）。

零第三方 import（stdlib only）。markitdown 走 subprocess，MinerU 走 stdlib urllib。
职责：递归扫描输入 → 按扩展名分流（md 拷 / Office+文本 markitdown / pdf+图片 MinerU /
未识别 unsupported）→ 产 .ingest-in/<id>.md + _index.json。止步于此；
type 识别 + 去 chrome + 落 raw/<type>/ 由 agent 编排（语义）。spec v3。
"""
import sys, os, json, shutil, subprocess, datetime
from pathlib import Path

INGEST_DIR = ".ingest-in"  # vault 下瞬态暂存（gitignored）

_EXT_MARKITDOWN = {".docx", ".xlsx", ".pptx", ".html", ".htm", ".csv", ".json", ".txt"}
_EXT_MINERU = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tiff", ".webp"}
_EXT_MD = {".md", ".markdown"}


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


def _entry(file: Path, status: str, converter: str = "", stem: str = None) -> dict:
    return {
        "id": stem if stem is not None else file.stem,
        "source_path": str(file).replace("\\", "/"),
        "ext": file.suffix.lower(),
        "converter": converter,
        "converter_version": "",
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
    entries = []
    for f in scan(input_path):
        ext = f.suffix.lower()
        if ext in _EXT_MD:
            stem = _unique_stem(ingest_dir, f.stem)
            (ingest_dir / f"{stem}.md").write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
            entries.append(_entry(f, "ok", "copy", stem=stem))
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
            entries.append(_entry(f, "ok", "markitdown-local", stem=stem))
        elif ext in _EXT_MINERU:
            # Task 6 接入；骨架标 unsupported 占位
            entries.append(_entry(f, "unsupported", converter="todo"))
        else:
            entries.append(_entry(f, "unsupported"))

    (ingest_dir / "_index.json").write_text(
        json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = sum(1 for e in entries if e["status"] == "ok")
    print(f"ingest_front: {ok}/{len(entries)} ok → {ingest_dir}/_index.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
