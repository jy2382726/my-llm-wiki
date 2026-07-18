import json, shutil
from pathlib import Path
import pytest

# engine sys.path 由 tests/conftest.py 统一处理（不在此重复 insert）。
FIX = Path("tests/fixtures")


@pytest.mark.integration
def test_fixtures_exist():
    """fixture 存在性 gate（#18/#20）：-m integration 跑时若 fixture 缺 → fail（非 skip）。
    防 L2 全 SKIP 被误读为「已覆盖」。区别于 markitdown 未装的环境 skip（各测试内）。"""
    _REQUIRED = ["text_type.pdf", "table_type.pdf", "scan_type.pdf", "sample.xlsx", "sample.docx"]
    _missing = [f for f in _REQUIRED if not (FIX / f).exists()]
    if _missing:
        pytest.fail(f"tests/fixtures 缺 {_missing}——先跑 tests/fixtures/make_pdfs.py（见 README）")


@pytest.mark.integration
def test_markitdown_real_docx(tmp_path):
    """L2: 真跑 markitdown 转 docx。需 markitdown 装机。"""
    import ingest_front
    if not ingest_front.check_markitdown():
        pytest.skip("markitdown 未装")
    # 需一份真 docx fixture（或用 text.pdf 改名占位时 skip）
    docx = FIX / "sample.docx"
    if not docx.exists():
        pytest.skip("无 sample.docx fixture")
    md, status, err = ingest_front.convert_markitdown(docx)
    assert status == "ok" and md is not None and len(md.strip()) > 0, f"markitdown 转 docx 空: {status} {err}"


@pytest.mark.integration
def test_markitdown_real_xlsx(tmp_path):
    """L2: 真跑 markitdown 转 xlsx。需 markitdown 装机 + sample.xlsx fixture。
    spec §9：取计算值口径——若输出公式串（=SUM...）而非计算值，warn 记已知降级（非 fail）。"""
    import ingest_front
    if not ingest_front.check_markitdown():
        pytest.skip("markitdown 未装")
    xlsx = FIX / "sample.xlsx"
    if not xlsx.exists():
        pytest.skip("无 sample.xlsx fixture")
    md, status, err = ingest_front.convert_markitdown(xlsx)
    assert status == "ok" and md is not None and len(md.strip()) > 0, f"markitdown 转 xlsx 空: {status} {err}"
    if "=SUM" in md or "=A" in md:
        pytest.skip(f"xlsx markitdown 输出公式串（spec §9 已知降级，接受）：{md[:60]!r}")  # #11：降级在报告可见，非埋 stdout


@pytest.mark.integration
def test_mineru_real_pdf_table(tmp_path):
    """L2: 真调 MinerU 在线转含表格 PDF。需网络 + INGEST_PDF_BACKEND=mineru。"""
    import ingest_front
    pdf = FIX / "table_type.pdf"
    if not pdf.exists():
        pytest.skip("无 table_type.pdf fixture")
    if not ingest_front.mineru_mode():
        pytest.skip("INGEST_PDF_BACKEND!=mineru")
    md, status, err = ingest_front.convert_mineru(pdf)
    assert status == "ok", f"MinerU 转 PDF 失败: {status} {err}"
    assert "|" in md, "MinerU 输出无表格语法（|）"
    assert len(md.strip()) > 50


@pytest.mark.integration
def test_mineru_real_pdf_scan(tmp_path):
    """L2: 扫描 PDF → MinerU OCR → 含正文（非空白）。"""
    import ingest_front
    pdf = FIX / "scan_type.pdf"
    if not pdf.exists():
        pytest.skip("无 scan_type.pdf fixture")
    if not ingest_front.mineru_mode():
        pytest.skip("INGEST_PDF_BACKEND!=mineru")
    md, status, err = ingest_front.convert_mineru(pdf)
    assert status in ("ok", "low_text"), f"MinerU 转 scan PDF: {status} {err}"
    assert len(md.strip()) > 20, "扫描 PDF OCR 输出过短"
