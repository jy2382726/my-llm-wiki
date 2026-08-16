# BL-50/51 微批设计（adapter_stale rule + append-related staging 自动并入）

> 日期：2026-08-16　状态：批准（设计方向经登记册登记 + 对话两轮呈现，用户拍板修复）
> 触发：BL-50（2026-08-15 登记，lint 0 ≠ plan 0 盲区）+ BL-51（2026-08-16 AI_入门批次实测，append-related 多实体批量 staging-occupied 7/7 主路径化）。

## 1. BL-50：lint `adapter_stale` rule（22→23）

**问题**：manifest 各条目 `adapter_version`（编卡时 `adapters/<raw_type>.md` 指纹）与 protocol `adapters/` 当前字节无 lint 比对——adapter 文档改动后存量卡潜伏「待重编」信号，lint 全绿不报；唯 `--plan` 双比对可见。

**修法**（登记册 rule 形态建议，对齐 `_check_raw_hashes_stale` + plan 双比对口径 compile.py:930-940）：

- 新 `_check_adapter_stale(manifest, vault_root, findings)`：
  - 遍历 manifest 条目；archived 跳过；无 raw 锚定（`raw_hashes` 空 **且** origin 无/manual）跳过（manual 卡不涉及，与 raw_hashes_stale 同边界）；
  - 锚定 raw 集合 = `raw_hashes` 键 ∪ origin（非 manual）；每 raw 取 type（路径 `raw/<type>/...` 第二段，manifest key 已 `/` 规范化 → `split("/")[1]`）；
  - 对每 type 算当前指纹 `compute_adapter_version(PROTOCOL_DIR/adapters, type)`，**任一 ≠ entry `adapter_version`** → warning `adapter_stale`，msg 含陈旧 type 与重编指引（对齐 plan 判据：逐 raw type 比对，与 plan to_compile 检测面闭合）；
  - adapter 文件不存在（cur=""==recorded ""）天然不报。
- `run_lint` 接线（`_check_raw_hashes_stale` 之后）；lint.py docstring rule 清单 + `22 类`→`23 类`。
- import：`from compile import` 加 `compute_adapter_version`（PROTOCOL_DIR 已有）。

**测试**（test_lint.py，helpers `_setup_lint_vault/_write_card/_fm/_write_manifest` + monkeypatch PROTOCOL_DIR 先例 L564-567）：① av 陈旧报 warning ② av=当前指纹不报 ③ manual 卡不报 ④ archived 不报 ⑤ adapter 文件缺失（av=""）不报 ⑥ 端到端——拷协议到 tmp + 改 `adapters/web.md` 字节 → lint 报存量卡。

## 2. BL-51：append-related staging-occupied 自动并入（修法①）

**问题**：`append_related` 遇目标卡已有 staging → `skipped_staging` 跳过（compile.py:1149-1150）；多实体批量反链实测 7/7 全占用，处置全靠 agent 手工「Edit staging + journal updated」——机械化目标在主战场落空。

**修法①（engine 自动并入）**：occupied 分支从「skip」改为「直接改既有 staging 文件追加行 + journal updated」：

- 语义与 agent 手工处置**完全等价**（BL-48 文档化路径的 engine 化）：staging 是本批安全半成品（前一命令写入时已过乐观锁）；追加行不碰 wiki 卡；journal updated（baseline=manifest 现值、new=staging 追加后 hash、tokens=0/model=engine）；commit last-wins + 提交校验双重兜底不变。
- **幂等**：并入前查 staging 文本已含 `[[link_slug]]` → 归 `skipped_idempotent`（不重复加行、无 journal 行）。
- result key：`skipped_staging` → **`merged_staging`**（语义改名，CLI 汇总行「staging 占用 N」→「staging 并入 N」；无外部消费者除协议文档）。
- 历史残留 staging 同样并入（与手工处置等价；流程层防护不变——plan `journal_residue`/staging 残留检测开工前报）。**（2026-08-16 review 订正：本括注论证有误——「plan staging 残留检测」当时并不存在（journal 为空的 .staging/*.md 对 plan/lint 双不可见），reviewer 实验证伪；当日已补：merge 前乐观锁复查 + plan `staging_residue` 字段，见产品 `5d64bdc`。）**

**修法②（多 link-slug CLI）不做**——YAGNI：①落地后逐条调用即全自动，②失去必要性。

**测试**（test_compile.py）：① occupied → staging 追加行 + journal updated + result `merged_staging` ② staging 已含 link → 幂等跳过 ③ 既有 `test_append_related_staging_exists_skips_silently` 改语义（skip → merge）。

## 3. 协议联动（触 pv，三处一次变更）

| 文档 | 改动 |
|---|---|
| SCHEMA §8.5 | rule 清单加 `adapter_stale` 行（对齐 `raw_hashes_stale` 行风格） |
| SCHEMA §8.1 | manifest `adapter_version` 字段说明补「落后于当前 `adapters/<type>.md` 指纹 → lint `adapter_stale`（§8.5）」（对齐 `protocol_version` 行写法） |
| AGENTS §1① | 「lint 现报」rule 枚举加 `adapter_stale`（manifest `adapter_version` ≠ 当前 adapters 指纹） |
| AGENTS §1②d | staging 占用处置段改写：`--append-related` 遇占用**自动并入既有 staging**（追加行 + journal updated，commit last-wins），agent 无需手工；result key `merged_staging` |
| refs/ingest.md | 第 3 步 staging-occupied 处置三步改「engine 自动并入」（原手工三步退役） |

Skill 自闭环铁律：AGENTS/SCHEMA/refs 改动内容内联，不引入 docs 引用。

## 4. 回填与验证

- **两 vault force migrate**（pv 变更后 protocol_stale 清零）。
- **真实验证 BL-50**：临时改真 `adapters/web.md` 一字节 → `lint vault` 应报全部 web 型卡 `adapter_stale`（当前 42 张 web raw 锚定卡）→ 还原字节 → lint 复 0。
- **pytest 全量**：266 + 预期 +9±2（BL-50 六测 + BL-51 两新测一改）→ 基线更新。
- **CLAUDE.md**：事实变化两处单行更新——「22 rule」→「23 rule」、pytest 基线数字（新纪律允许：事实变化改行，不加批次段）。
- 登记册：BL-50/51 ✅ + 维护日志收口条（不进 CLAUDE.md）。

## 5. 不做（scope 外）

- 不做多源卡 `adapter_version` 单字段记多 type 的结构改造（现行 plan/lint 同判据闭合即达成本批目标；多源异 type 的 av 精确化是 SCHEMA §8.1 结构议题，另议）。
- 不动 find-related 信号权重（tag 撞宽是已知边界，BL-40 声明过，非本批）。
- 不动其余 21 rule。
