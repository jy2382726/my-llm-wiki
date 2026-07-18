"""make_pdfs.py — tests/fixtures/ 测试样本合成脚本（一次性运行产物）。

生成 5 份 fixture：
  - text_type.pdf   reportlab 合成（纯文字单栏）
  - table_type.pdf  reportlab 合成（含 Table，验 MinerU 输出含 `|` 表格语法）
  - scan_type.pdf   **本机无 ImageMagick 降级为文字型 PDF 占位**（真扫描 PDF OCR 验证待 IM 环境）
  - sample.xlsx     openpyxl 合成（含 =SUM 计算单元格，验 spec §9 取计算值口径）
  - sample.docx     python-docx 合成（标题 + 段落 + 表格，验 Office 结构转换）

依赖（tests/requirements-dev.txt，仅测试期，不进 engine）：reportlab / openpyxl / python-docx。

运行：.venv/Scripts/python.exe tests/fixtures/make_pdfs.py
"""
import sys
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table

from openpyxl import Workbook
from docx import Document


FIX = Path(__file__).resolve().parent


def make_text_pdf() -> Path:
    out = FIX / "text_type.pdf"
    doc = SimpleDocTemplate(str(out), pagesize=A4,
                            leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("Text-Type PDF Sample", styles["Title"]),
        Paragraph("This is a pure-text single-column PDF used as an L2 integration fixture.",
                  styles["Normal"]),
        Paragraph("It contains multiple short paragraphs of plain English text so that "
                  "markitdown / MinerU have non-empty content to extract.", styles["Normal"]),
        Paragraph("中文段落样本：编译时 RAG 知识库项目的 L2 真跑测试需要文字型 PDF 作为输入。",
                  styles["Normal"]),
        Paragraph("第三段：The quick brown fox jumps over the lazy dog. "
                  "Pack my box with five dozen liquor jugs.", styles["Normal"]),
    ]
    doc.build(story)
    return out


def make_table_pdf() -> Path:
    out = FIX / "table_type.pdf"
    doc = SimpleDocTemplate(str(out), pagesize=A4,
                            leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    data = [
        ["Name",    "Age", "Role"],
        ["Alice",   "30",  "Engineer"],
        ["Bob",     "25",  "Designer"],
        ["Charlie", "35",  "Manager"],
    ]
    story = [
        Paragraph("Table-Type PDF Sample", styles["Title"]),
        Paragraph("Below is a 3-column table that should round-trip through MinerU "
                  "as Markdown pipe-table syntax.", styles["Normal"]),
        Table(data, hAlign="LEFT"),
        Paragraph("Table ends. The presence of `|` in MinerU output is asserted by "
                  "test_mineru_real_pdf_table.", styles["Normal"]),
    ]
    doc.build(story)
    return out


def make_scan_pdf() -> Path:
    """本机无 ImageMagick → 降级为文字型 PDF 占位（README 明记）。

    plan Task 9 Step 2 备选：无 IM 时从公开扫描 PDF 取（记来源）——本机也无现成可用的
    公开扫描 PDF（版权 / 来源不可控），故选 controller 预判的方案 A：文字型 PDF 占位。
    test_mineru_real_pdf_scan 接受文字型 PDF（MinerU 仍解析 state=ok），README 明记
    「真扫描 PDF 的 OCR 质量验证待 IM 环境」。
    """
    out = FIX / "scan_type.pdf"
    doc = SimpleDocTemplate(str(out), pagesize=A4,
                            leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("Scan-Type PDF (DEGRADED: text-type placeholder)", styles["Title"]),
        Paragraph("本文件应为扫描版图片型 PDF（验 OCR），但本机无 ImageMagick 无法合成。"
                  "降级为文字型 PDF 占位——MinerU 解析后 state=ok，test_mineru_real_pdf_scan "
                  "断言 len(md.strip()) > 20 仍可满足。", styles["Normal"]),
        Paragraph("Real scanned-PDF OCR quality validation is deferred to an environment "
                  "with ImageMagick installed (magick convert -density 150 text.pdf "
                  "-compress JPEG scan.pdf).", styles["Normal"]),
    ]
    doc.build(story)
    return out


def make_xlsx() -> Path:
    """openpyxl 合成 xlsx，含 =SUM 计算单元格。

    spec §9：markitdown 取计算值口径——若输出公式串（=SUM/A1+B1）而非计算值，
    test_markitdown_real_xlsx 走 pytest.skip（spec §9 已知降级，报告可见）。
    """
    out = FIX / "sample.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws["A1"] = "Item";   ws["B1"] = "Qty";  ws["C1"] = "Price";  ws["D1"] = "Subtotal"
    ws["A2"] = "Apple";  ws["B2"] = 3;       ws["C2"] = 2.5;       ws["D2"] = "=B2*C2"
    ws["A3"] = "Banana"; ws["B3"] = 5;       ws["C3"] = 1.2;       ws["D3"] = "=B3*C3"
    ws["A4"] = "Cherry"; ws["B4"] = 2;       ws["C4"] = 6.0;       ws["D4"] = "=B4*C4"
    ws["A5"] = "Total";  ws["B5"] = "=SUM(B2:B4)"; ws["C5"] = ""; ws["D5"] = "=SUM(D2:D4)"
    wb.save(str(out))
    return out


def make_docx() -> Path:
    """python-docx 合成 docx：标题 + 段落 + 表格。"""
    out = FIX / "sample.docx"
    doc = Document()
    doc.add_heading("Sample DOCX for L2 Integration", level=1)
    doc.add_paragraph("This document contains a heading, plain paragraphs, and a small table. "
                      "It is consumed by test_markitdown_real_docx to verify markitdown "
                      "converts Office structure to Markdown.")
    doc.add_heading("Section A", level=2)
    doc.add_paragraph("中文段落：编译时 RAG 知识库项目使用 markitdown 把 Office 文档归一化为 Markdown。")
    table = doc.add_table(rows=3, cols=2)
    table.style = "Table Grid"
    table.cell(0, 0).text = "Key"
    table.cell(0, 1).text = "Value"
    table.cell(1, 0).text = "Project"
    table.cell(1, 1).text = "my-llm-wiki"
    table.cell(2, 0).text = "Phase"
    table.cell(2, 1).text = "BL-3"
    doc.save(str(out))
    return out


def main() -> int:
    print("synthesizing fixtures →", FIX)
    for fn in (make_text_pdf, make_table_pdf, make_scan_pdf, make_xlsx, make_docx):
        out = fn()
        print(f"  [OK] {out.name}  ({out.stat().st_size} bytes)")
    print("done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
