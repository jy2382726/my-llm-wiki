# MinerU 精准解析 API + curl_cffi 全栈统一（BL-3 后续重构）

> 版本 v1 · 2026-07-19 · 基础 commit `ec6a2b3`
> 真相源：https://mineru.net/apiManage/docs （web-reader 全文读出，2026-07-19）
> 前置：BL-3 入库前端（2026-07-18 完成）；`ingest_front.convert_mineru` 现用 Agent 轻量 API（免登录）

## 0. 背景与动机

BL-3 完成时，`convert_mineru` 选用 **Agent 轻量解析 API**（`/api/v1/agent/parse/file`）——免登录、IP 限频、≤10MB/20页、直接返回 markdown 文本。spec §1.1.1 当初选它的理由是「免费免登录层」。

两个痛点浮出：

1. **没用用户的 api_key**：用户在 MinerU API 管理页面创建了 token，对应另一套「精准解析 API」（Bearer 鉴权、≤200MB/200页、可选 `vlm` 模型、每账号每天 1000 页最高优先级额度、不受 IP 限频），但代码没接。轻量 API 的 10MB/20页 + IP 限频对大 PDF / 批量入库是实际瓶颈。
2. **调用栈混乱**：轻量 API 4 步里，Step1-3（POST 申请 / PUT 上传 / GET 轮询，打 `mineru.net` api 域）用 `urllib`（PUT 还带个 `Content-type:""` hack 绕 OSS 签名坑，见 LEARNINGS L19），Step4（GET markdown_url 下载，打 `cdn-mineru` CDN 域）用 `curl_cffi`（绕 TLS 指纹 anti-bot，见 LEARNINGS L20）。**两个 HTTP 库混用**，是「混乱调用包」的根源。

## 0.1 调研证据（2026-07-19 实测 + SDK 源码核实）

针对「官方都用 requests，为何本机要 curl_cffi」的质疑，做了两路核实（非推断，对齐 LEARNINGS L21「spike 要真跑」）：

**① 本机实测**（`.superpowers/sdd/probe_requests.py`，requests 2.34.2 / OpenSSL 3.0.16 / Win11）：

- `mineru.net` API 域 → **HTTP 200** ✅（POST 申请 / PUT 上传 / GET 轮询所在域，requests 完全可用）
- `cdn-mineru` CDN 域 → **`WinError 10053`** ❌（下载 `full_zip_url` zip 所在域，重现 L20）

→ requests 在本机**仅 CDN 下载这步不通**，API 域完全可用。原 spec「全 curl_cffi」把 API 域也算进去是过度表述，但最终方案不变（见下）。

**② 官方 SDK 源码核实**（`opendatalab/MinerU-Ecosystem` `sdk/python/src/mineru/_api.py`）：

```python
def download(self, url):       resp = httpx.get(url, ...)          # 下载 zip = httpx（OpenSSL 栈）
def put_file(self, url, data): httpx.put(url, content=data, ...)   # PUT 上传 = httpx，无 Content-Type
```

官方 `mineru-open-sdk` 下载 zip 用 `httpx.get`——**与 requests 同 OpenSSL 栈，本机 cdn-mineru 同撞墙**；且 `download()` 直接调 `httpx.get(url)`，未暴露 transport 注入入口，**无法 hook 成 curl_cffi**。故 SDK 在本机跑不通 zip 下载，这解释了「官方/第三方能用、本机不行」的纯环境差异（非代码问题）。

**结论**：本机唯一能过 cdn-mineru CDN 的是 curl_cffi（L20 实测）。curl_cffi 的 API 仿 requests（`curl_cffi.requests.post/get/put`，参数一致），代码与官方示例/SDK 逻辑逐行对应——**全 curl_cffi 既统一一个库、又保持 requests 风格，且是本机唯一能贯通 API 域 + CDN 域的全流程方案**。官方 SDK 因 httpx 撞墙出局。

**顺证 PUT 签名（设计时推断 → R1 实测证伪）**：SDK `put_file` 用 `httpx.put(url, content=data)` 不加 CT 过签名，**设计时据此推断 curl_cffi 仿 requests 同理**。**但 R1 实测（2026-07-19 L2 真跑 + diag_put.py 4 组合）证伪**：curl_cffi 基于 **curl**（非 requests/httpx），PUT+data 强制发 `Content-Type: application/octet-stream`，`headers={"Content-Type":""}` 无法覆盖 → OSS 空 CT 签名 403。**Step 2 PUT 改 urllib 空 CT**（L19 证通 200），curl_cffi 唯一例外。详见 §6 R1 落地 + LEARNINGS L23。**教训（L21 再现）**：写本节时未回查 `mineru-spike.md:183`（BL-3 三次 spike 已记 curl_cffi.put 破坏签名），从 SDK httpx.put 错误延伸到 curl_cffi.put。

## 1. 目标 / 非目标

**目标**：

- 切到**精准解析 API**（Bearer token），能力升 200MB/200页 + `vlm` 模型 + 不受 IP 限频
- **全 curl_cffi 统一**调用栈，移除 `urllib`（mineru 分支不再用；PUT 签名若 curl_cffi 过不了则保留 urllib 作唯一例外 + 注释）
- `api_key` 以**环境变量** `MINERU_API_KEY` 配置（对齐现有 `INGEST_PDF_BACKEND` 风格，不入 git）

**非目标（YAGNI）**：

- 不改 ingest_front 其他分支（md 拷 / Office·文本 markitdown / URL→web-reader MCP）
- 不改后端四阶段编译（compile/lint/protocol 不碰）
- **不做双模式**——轻量 API 代码退役删除，无 token→精准 的自动降级（token 必需；保持单一路径最统一）
- 不做批量并行 / 断点续传（单文件串行够 v1；BL-4 规模再上）
- 不接精准解析的 URL 解析接口（`/api/v4/extract/task`）——URL 分支走 web-reader MCP（agent 编排），不进 ingest_front

## 2. 关键设计决策

| # | 决策点 | 选择 | 理由 |
|---|---|---|---|
| D1 | **API 选型** | 精准解析（token 必需，轻量退役） | 单一路径最统一；用户已有 token；能力升级 |
| D2 | **调用栈** | **全 curl_cffi** | 一库一风格；api 域 + CDN 域 TLS 指纹统一解；PUT 签名实测，不过则 PUT 例外 |
| D3 | **api_key 配置** | env var `MINERU_API_KEY` | 对齐 `INGEST_PDF_BACKEND`；不入 git；缺失→分支跳过 |
| D4 | **模型** | `MINERU_MODEL` 默认 `vlm`，env 可覆盖（`pipeline`） | 文档推荐 vlm 质量最高；env 灵活 |
| D5 | **token 缺失行为** | PDF/图片分支**整支跳过** + stderr 提示 | 对齐现有「ping 不可达整支跳过」模式；不阻塞 Office/文本/md 分支 |
| D6 | **本地文件上传路径** | `/api/v4/file-urls/batch`（单文件申请 1 链接） | `/api/v4/extract/task` 文档明说「不支持文件直接上传」只接 URL；本地文件必走 batch 上传 |
| D7 | **结果取回** | 下载 `full_zip_url`（zip）+ `zipfile` 解压取 `full.md` | 精准解析返 zip 包非 md 文本（与轻量 API 的 markdown_url 不同） |
| D8 | **不用官方 SDK** | 手写 curl_cffi，不引入 `mineru-open-sdk` | SDK 下载 zip 用 `httpx.get`（OpenSSL 栈），本机 cdn-mineru 同撞墙；`download()` 硬编码 httpx 不可 hook（见 §0.1 ②） |

## 3. convert_mineru 重构（精准解析 4 步：curl_cffi 3 步 + Step 2 PUT urllib 空 CT——R1 实测后定稿）

**接口契约不变**：`convert_mineru(file) -> (md|None, status, err|None)`，`status ∈ {ok, failed, rate_limited, low_text}`。main 分支的 `if status != "ok"` 统一逻辑不动。

**4 步流程**（伪代码）：

```python
from curl_cffi import requests as _cffi  # 函数内 import（隔离依赖，沿用现状）

def convert_mineru(file, token, model="vlm"):
    # Step 1：申请上传 URL（精准解析 batch 接口，单文件申请 1 链接）
    r1 = _cffi.post("https://mineru.net/api/v4/file-urls/batch",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json={"files": [{"name": file.name, "is_ocr": False,
                         "enable_table": True, "enable_formula": True, "language": "ch"}],
              "model_version": model}, timeout=60)
    d = r1.json()
    if d.get("code") != 0:
        return None, "failed", _map_mineru_err(d)  # A0202/A0211 token / -60018 额度 等
    batch_id = d["data"]["batch_id"]; file_url = d["data"]["file_urls"][0]

    # Step 2：PUT 上传到 OSS 签名 URL（R1 实测定稿：curl_cffi.put 强制 octet-stream 破坏空 CT 签名，
    #        diag_put.py 4 组合全 403；改 urllib 空 CT 200 L19 证通。PUT 是 curl_cffi 唯一例外）
    import urllib.request, urllib.error
    with open(file, "rb") as fh: data = fh.read()
    up = urllib.request.Request(file_url, data=data, method="PUT", headers={"Content-type": ""})
    try:
        urllib.request.urlopen(up, timeout=120).read()
    except urllib.error.HTTPError as e:
        return None, "failed", f"上传失败 HTTP {e.code}"

    # Step 3：轮询 batch 结果（state 含 converting，比轻量 API 多一态）
    deadline = time.monotonic() + 300
    zip_url = None
    while time.monotonic() < deadline:
        r3 = _cffi.get(f"https://mineru.net/api/v4/extract-results/batch/{batch_id}",
            headers={"Authorization": f"Bearer {token}"}, timeout=60).json()
        item = r3["data"]["extract_result"][0]
        if item["state"] == "done":  zip_url = item["full_zip_url"]; break
        if item["state"] == "failed": return None, "failed", f"解析失败: {item.get('err_msg')}"
        time.sleep(3)  # waiting-file/pending/running/converting 继续
    if zip_url is None: return None, "failed", "轮询超时"

    # Step 4：下载 zip（cdn-mineru CDN，curl_cffi 解 TLS 指纹）+ 解压取 full.md
    import io, zipfile
    zbytes = _cffi.get(zip_url, timeout=120, impersonate="chrome").content
    with zipfile.ZipFile(io.BytesIO(zbytes)) as zf:
        names = zf.namelist()
        md_name = "full.md" if "full.md" in names else next(
            (n for n in names if n.endswith("full.md")), None)
        if md_name is None: return None, "failed", "zip 内无 full.md"
        md = zf.read(md_name).decode("utf-8", "replace")
    if not md.strip(): return None, "low_text", "MinerU 返回空文本"
    return md, "ok", None
```

**异常映射**：

- HTTP 429 → `rate_limited`
- `code` ∈ {A0202, A0211}（token 错/过期）→ `failed` + 「token 无效，检查 MINERU_API_KEY」
- `code` = -60018（每日额度上限）→ `failed` + 「MinerU 每日额度已用尽」
- `code` = -60005/-60006（超 200MB/200页）→ `failed` + 具体提示
- `ModuleNotFoundError(curl_cffi)` → `failed` + 「装 curl_cffi」
- 其他 → `failed` + 异常信息

## 4. 配置参数

| 变量 | 必需 | 默认 | 作用 |
|---|---|---|---|
| `MINERU_API_KEY` | ✅ | — | MinerU token（API 管理页面创建）。缺失→PDF/图片分支整支跳过 |
| `MINERU_MODEL` | ❌ | `vlm` | `pipeline` / `vlm`，覆盖模型 |
| `INGEST_PDF_BACKEND` | 保留 | `mineru` | 不变（`mineru`/`markitdown` 全本地开关） |

`MINERU_API_KEY` 缺失**不中止整个脚本**（Office/文本/md 分支照跑），只跳过 PDF/图片分支——与现有「ping 不可达整支跳过」处理一致。

## 5. 辅助改造

- **错误码特别提示**：`_map_mineru_err` 把精准解析错误码（A0202/A0211 token、-60018 额度、-60005/-60006 超限等）映射成明确中文 `quality_note`，而非笼统 failed。
- **version 标记**：`_index.json` 的 `converter` 保持 `mineru-online`，`converter_version` 从 `"online-free"` 改记模型版本（`vlm`/`pipeline`）——可追溯用了哪个模型。
- **check_mineru_reachable**：改用 curl_cffi ping（统一栈），ping 端点从轻量 `/api/v1/agent/parse/file` 换成 `mineru.net` 主域 GET；判网络可达性（任何 HTTP 响应都算可达）。token 有效性不靠 ping，靠实际调用的错误码判。curl_cffi 未装 → ping 直接 False → mineru 分支整支跳过（早失败，更干净）。
- **main 分支启动自检**：mineru 模式下检测 `MINERU_API_KEY`，缺失→stderr 写「PDF/图片分支需 MINERU_API_KEY（MinerU 精准解析 token），整支跳过」，与 markitdown 未装 / ping 不可达 并列 warning。
- **删除轻量 API 残留**：`_MINERU_ENDPOINT` / `_MINERU_POLL`（轻量端点）常量、轻量 4 步逻辑、相关 spike 注释。顶部 `import urllib.request, urllib.error` 若 mineru 分支不再需要则移除（zip 用 `io`/`zipfile` stdlib）。
- **compile/lint 不受影响**：仍零第三方依赖（curl_cffi 仅 ingest_front 函数级 import）。

## 6. 风险点与对策

| 风险 | 对策 |
|---|---|
| **R1 curl_cffi.put 是否破坏 OSS 签名** | **证据已大幅降低风险**：官方 SDK 源码 `_api.py:put_file` 用 `httpx.put(url, content=data)` 不加 Content-Type 即过签名（见 §0.1 ②），正面印证「正确 PUT 无 CT」；curl_cffi 仿 requests 同理默认不加 CT，**大概率直过**。L2 拿到 token 后真验确认；万一 curl_cffi.put 仍异常，按 L19 对策显式控 CT 或 PUT 保留 urllib 作唯一例外 + 注释 |
| **R2 zip 内 full.md 路径不确定** | `zipfile.namelist()` 精确匹配 `"full.md"`，回退 `endswith("full.md")`；都没有→failed 明确报「zip 内无 full.md」 |
| **R3 vlm 速度/额度** | vlm 可能慢、耗每日 1000 页额度；`MINERU_MODEL=pipeline` env 可回退更快模型 |
| **R4 token 安全** | env var 不入 git；提醒用户勿硬编码、勿 commit `.env` |
| **R5 curl_cffi 未装** | check_mineru_reachable 直接 False → mineru 分支整支跳过 + 提示装 curl_cffi（早失败） |

## 7. 测试

- **L1（mock，CI 必跑）**：mock `curl_cffi` 的 4 步响应序列 + zip 解压（`io.BytesIO` 构造含 `full.md` 的 zip 字节 fixture）。验证：
  - 分流（pdf→精准解析 4 步、docx→markitdown、md→拷、未识别→unsupported）
  - `MINERU_API_KEY` 缺失 → PDF/图片分支整支跳过 + warning
  - 状态机含 `converting`（轮询不误退出）
  - zip 解压正确取 full.md（含 full.md 在子目录的回退）
  - 错误码映射（A0202 token 错 / -60018 额度 / -60005 超大 → 对应中文提示）
  - `MINERU_MODEL` 读取（请求体 model_version 字段）
- **L2（真跑，CI 跳过、本地必跑，`-m integration`）**：真调精准解析。**需用户配置 `MINERU_API_KEY`——实现到这步喊用户填**。复用现有 fixtures（`table_type.pdf` 验表格语法、`text_type.pdf` 验文字），验 vlm 真实输出。
- **删除轻量 API 测试**：现有 `test_convert_mineru_returns_md`（mock 轻量 4 步 urlopen）等改为 mock curl_cffi 精准解析 4 步 + zip。

## 8. 文档同步

- **LEARNINGS L20**：curl_cffi 段从「仅 Step4 CDN GET」→「精准解析全栈统一」；补 PUT 签名 curl_cffi 实测结论。
- **spec `2026-07-18-bl3-ingest-front-design.md` §9**：MinerU 行更新——从「轻量 API 4 步 + markdown_url」改为「精准解析 4 步 + file-urls/batch + zip + token」。
- **`.superpowers/sdd/mineru-spike.md`**：加「四次 spike：精准解析 + curl_cffi 全栈」段（含 PUT 签名 curl_cffi 验证结果 + zip 结构实测）。
- **CLAUDE.md**：BL-3 状态段补「精准解析 API 重构（2026-07-19）」；curl_cffi 脚注从「Step4 局部」→「精准解析全栈」。
- **backlog**：登记此重构（或归 BL-3 收尾子项）。

## 9. 验收标准

1. **curl_cffi 3 步 + Step 2 PUT urllib 例外（R1 实测后定稿）**：convert_mineru Step 1 POST / Step 3 GET 轮询 / Step 4 CDN zip + check_mineru_reachable 全 curl_cffi；**Step 2 PUT 用 urllib 空 CT**（curl_cffi.put 强制 octet-stream 破坏 OSS 空 CT 签名，R1 实测 4 组合全 403；urllib 函数内 import，顶部 urllib import 移除）。✅ L2 真跑 PASS（table vlm `|` + scan OCR，2026-07-19）。
2. **精准解析跑通（L2）**：`MINERU_API_KEY` 配置后，PDF/图片 → 精准解析 4 步 → 非空 md（含表格语法），真跑 PASS。
3. **token 缺失跳过（L1）**：无 `MINERU_API_KEY` → PDF/图片分支整支跳过 + warning，Office/文本/md 分支照常。
4. **模型可配（L1）**：默认 vlm；`MINERU_MODEL=pipeline` 覆盖（验请求体 model_version 字段）。
5. **错误码提示（L1）**：A0202/-60018 等给对应中文 quality_note。
6. **测试全绿**：L1 全绿（curl_cffi mock + zip fixture）；pytest 总数维持或略增；compile/lint 测试不受影响。
7. **依赖隔离**：curl_cffi 仅 ingest_front 函数级 import；compile/lint 仍零依赖。

## 10. 参考

- 官方 API 文档：https://mineru.net/apiManage/docs （精准解析 `/api/v4/extract/task`、`/api/v4/file-urls/batch`、`/api/v4/extract-results/batch/{batch_id}`）
- 现有 convert_mineru（轻量）：`ingest_front.py:162-212`
- spike 笔记：`.superpowers/sdd/mineru-spike.md`（轻量 API 三次 spike）
- LEARNINGS：L19（urllib PUT 自动 CT 破签名）、L20（OpenSSL TLS 指纹 curl_cffi）、L21（spike 读文档≠真跑）
- BL-3 原始 spec：`docs/superpowers/specs/2026-07-18-bl3-ingest-front-design.md` §1.1.1 / §9
- 官方 SDK 源码（证实 httpx 撞墙、PUT 无 CT）：`opendatalab/MinerU-Ecosystem` `sdk/python/src/mineru/_api.py`
- 本机实测脚本：`.superpowers/sdd/probe_requests.py`（mineru.net ✅ / cdn-mineru ❌）
