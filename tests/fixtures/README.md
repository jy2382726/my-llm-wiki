# tests/fixtures/

L2 集成测试样本（`pytest -m integration` 真跑用）。**一次性合成产物**，由 `make_pdfs.py`
生成后 commit 入仓——新机器无需重跑脚本即可直接跑 L2。

## 样本清单

| 文件 | 类型 | 合成方式 | 来源 |
|---|---|---|---|
| `text_type.pdf` | 文字型 PDF（单栏纯文字） | reportlab `Paragraph` | 本脚本合成（公有内容） |
| `table_type.pdf` | 文字型 PDF（含 3 列 `Table`） | reportlab `Table` | 本脚本合成（公有内容） |
| `scan_type.pdf` | 图片型 PDF（像素文字，验 OCR） | Pillow `ImageDraw` | 本脚本合成（公有内容） |
| `sample.xlsx` | Office xlsx（含 `=SUM` 计算单元格） | openpyxl | 本脚本合成（公有内容） |
| `sample.docx` | Office docx（标题 + 段落 + 表格） | python-docx | 本脚本合成（公有内容） |

## 合成 / 重生成

```bash
.venv/Scripts/python.exe tests/fixtures/make_pdfs.py
```

依赖（`tests/requirements-dev.txt`，仅测试期，**不进 engine runtime**）：
`reportlab` / `Pillow` / `openpyxl` / `python-docx`。engine 自身零第三方 import（Path A 红线）。

## scan_type.pdf 图片型 PDF 说明（OCR 验证）

`scan_type.pdf` 由 Pillow 合成为**图片型 PDF**（文字是像素，非可选文本）——MinerU
必须走 OCR 才能提取正文，`test_mineru_real_pdf_scan` 据此验证真实 OCR 能力
（断言 OCR 输出含 `fox` / `quick` 等词，非平凡通过）。

- 用 `PIL.ImageDraw` + `ImageFont.load_default(size=80)`（Pillow ≥10.1 支持 size 参数）
  渲染英文短句到位图，再 `img.save(out, "PDF", resolution=150)` 存单页图片型 PDF。
- **英文避 CJK 字体跨平台依赖**；`load_default(size=)` 是纯库位图字体，零系统字体依赖
  （`truetype(arial.ttf)` 在 Linux CI 会 `FileNotFoundError`，故弃用）。
- 替代了早期「ImageMagick 渲染文字 PDF 为扫描件」的方案——Pillow 纯 pip 库，无需
  系统级 IM 安装，跨平台可移植。

## ⚠ pytest 全绿 ≠ ingest_front 可用

> **pytest 全绿 ≠ ingest_front 可用**。L1（mock）全绿只验分流逻辑；新机器须手跑
> `pytest -m integration`（L2 真跑 markitdown + MinerU）验真实转换质量，否则
> markitdown 未装 / MinerU endpoint 失效 / xlsx 取公式串等质量问题不可见。

L1（`test_ingest_front.py`）默认 `pytest tests/` 全绿只覆盖**分流逻辑**（mock
markitdown / MinerU），不验证真实转换质量。L2（`test_ingest_front_integration.py`，
`@pytest.mark.integration`）真跑：

1. **markitdown 真转 docx / xlsx**——验证 Office 结构归一化非空。
2. **MinerU 真调在线 API 转 PDF**——验证表格语法（`|`）保留 + 扫描 OCR 非空。

新机器首次部署或依赖升级后**必须**手跑 L2：

```bash
# markitdown 必须在 PATH（或用 .venv/Scripts/markitdown.exe 的目录扩充 PATH）
.venv/Scripts/python.exe -m pytest tests/test_ingest_front_integration.py -m integration -v
```

## 许可

所有样本由 `make_pdfs.py` 合成的纯公有 / 占位内容（英文字母句、占位姓名年龄、水果
单价等），无版权问题，可自由 commit / 分发。
