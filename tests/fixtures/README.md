# tests/fixtures/

L2 集成测试样本（`pytest -m integration` 真跑用）。**一次性合成产物**，由 `make_pdfs.py`
生成后 commit 入仓——新机器无需重跑脚本即可直接跑 L2。

## 样本清单

| 文件 | 类型 | 合成方式 | 来源 |
|---|---|---|---|
| `text_type.pdf` | 文字型 PDF（单栏纯文字） | reportlab `Paragraph` | 本脚本合成（公有内容） |
| `table_type.pdf` | 文字型 PDF（含 3 列 `Table`） | reportlab `Table` | 本脚本合成（公有内容） |
| `scan_type.pdf` | **降级为文字型 PDF 占位** | reportlab `Paragraph` | 本脚本合成（公有内容） |
| `sample.xlsx` | Office xlsx（含 `=SUM` 计算单元格） | openpyxl | 本脚本合成（公有内容） |
| `sample.docx` | Office docx（标题 + 段落 + 表格） | python-docx | 本脚本合成（公有内容） |

## 合成 / 重生成

```bash
.venv/Scripts/python.exe tests/fixtures/make_pdfs.py
```

依赖（`tests/requirements-dev.txt`，仅测试期，**不进 engine runtime**）：
`reportlab` / `openpyxl` / `python-docx`。engine 自身零第三方 import（Path A 红线）。

## scan_type.pdf 降级说明（重要）

**plan Task 9 Step 2 原方案**：用 ImageMagick 把 `text_type.pdf` 渲染成图片型扫描 PDF——

```bash
magick convert -density 150 text_type.pdf -compress JPEG scan_type.pdf
```

**本机约束**：本机无 ImageMagick（`magick` 不在 PATH；`/c/WINDOWS/system32/convert` 是
Windows 文件系统工具**非** IM 图像 convert），且无现成可用的公开扫描 PDF（版权 / 来源
不可控）。故走 controller 预判的**方案 A**：降级为**文字型 PDF 占位**。

- `test_mineru_real_pdf_scan` 接受文字型 PDF——MinerU 解析后 `state=ok`，断言
  `len(md.strip()) > 20` 仍满足（OCR 不被触发但 pipeline 走通）。
- **真扫描 PDF 的 OCR 质量验证待 IM 环境**：在有 ImageMagick 的机器上 `magick convert`
  合成真扫描 PDF 替换本文件后重跑 `test_mineru_real_pdf_scan`，确认 OCR 输出非空白。

这是 plan Task 9 Step 2「无 IM 则从公开扫描 PDF 取，记来源」精神的本地化降级：本机既无
IM 也无可用公开扫描 PDF，降级为文字型 + 明记。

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
