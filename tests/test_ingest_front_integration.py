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
    md, status, err, _images = ingest_front.convert_mineru(pdf, token, model)
    assert status == "ok", f"MinerU 转 PDF 失败: {status} {err}"
    assert "|" in md, "MinerU 输出无表格语法（|）"
    assert len(md.strip()) > 50


@pytest.mark.integration
def test_mineru_real_pdf_scan(tmp_path):
    """L2: 图片型扫描 PDF → MinerU 精准解析 OCR → 含正文（验真 OCR 识别，非空白非平凡通过）。

    scan_type.pdf 由 Pillow 合成为图片型（文字是像素，无可选文本）→ MinerU 必须 OCR。
    宽松断言：OCR 输出含 `fox` 或 `quick` 任一即过（避死 assert 字符串在 OCR 漏字符时 flaky）。
    """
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
    md, status, err, _images = ingest_front.convert_mineru(pdf, token, model)
    assert status in ("ok", "low_text"), f"MinerU 转 scan PDF: {status} {err}"
    assert len(md.strip()) > 20, "扫描 PDF OCR 输出过短"
    assert "fox" in md.lower() or "quick" in md.lower(), f"OCR 未识别出预期词（fox/quick）: {md[:80]!r}"
