# BL-58 公开分发地基 · 实施 plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 新用户从 `git clone` 到「Obsidian 里看到自己的 wiki」一条龙走通，repo 具备公开分发的门面与合规件（LICENSE/README/install.py/升级指南/CHANGELOG），批末转公开 + 匿名 smoke。

**Architecture:** 三层——① engine bootstrap 扩展（种 `.obsidian/` 四件套 + gitignore 白名单补丁，TDD）；② repo 根新增 `install.py`（纯 stdlib 一键安装/自检，函数级可测 + `--check` 模式）；③ 文档与运维件（README 重写 / upgrade 指南 / CHANGELOG / LICENSE / 敏感终查 / 转公开）。spec：[2026-08-24-distribution-foundation-design.md](../specs/2026-08-24-distribution-foundation-design.md) v1.0。

**Tech Stack:** Python 3.11（实测基线，门槛 ≥3.9）· 纯 stdlib（install.py 与 engine 同守零依赖红线）· pytest。

## Global Constraints

- cwd 恒 `E:\AIProject\my-llm-wiki`；bash 路径一律正斜杠（LEARNINGS L10）；shell 变量不跨 Bash 调用持久。
- pytest 一律 `.venv/Scripts/python.exe -m pytest -q`；**所有测试计数预期标「待实测」，以实测为准，不符即停批排查**（LEARNINGS L27）。
- 现基线 **297 passed + 5 skipped**；engine 零第三方 import 红线不破（install.py 同守）。
- **不触 pv**：本批只改 `engine/compile.py` 的 bootstrap 函数与 `templates/` 新增 CSS——`compute_protocol_version` 只扫 `protocol/` 下文档字节，二者不在扫描面；**两 vault 零 migrate、零回填**。
- **Skill 自闭环铁律**：`templates/` 属 Skill 说明文档域，**禁含 BL-#/LEARNINGS 等项目 docs 出处标注**——故 CSS 模板文件名与内容去 BL 记号（`raw-tag-whitelist.css`，非主 vault 实例名 `bl54-tag-whitelist.css`）；engine 脚本注释例外不受此限。
- 字节核对一律 `read_bytes()` 对比（LEARNINGS L22）。
- 每 task 一个 commit；**Task 6–9 为 controller 亲自执行，不派 implementer**（运维编排 + 用户检查点，BL-57 T9/T10 先例）。
- LICENSE 版权行署名已拍板：`jy2382726`。

---

### Task 1: bootstrap 种 `.obsidian/` 四件套 + gitignore 白名单补丁（TDD）

**Files:**
- Create: `.claude/skills/llm-wiki/templates/raw-tag-whitelist.css`（从主 vault 实例拷贝 + 去 BL 记号）
- Modify: `.claude/skills/llm-wiki/engine/compile.py`（`bootstrap_vault` 函数，现约 1885–1920 行；文件头部常量区加 `_OBSIDIAN_GRAPH_JSON`）
- Test: `tests/test_compile.py`（文件末追加 2 测；既有 `test_bootstrap_creates_skeleton` 在 1884 行附近）

**Interfaces:**
- Consumes: `TEMPLATES_DIR`（compile.py 既有常量，1905 行已用于 config seed）。
- Produces: bootstrap 产物新增 `<vault>/.obsidian/{snippets/raw-tag-whitelist.css, appearance.json, graph.json, community-plugins.json}`；vault `.gitignore` 白名单新增 2 行。后续 task（README/upgrade 指南）引用这些文件名。

- [ ] **Step 1: 拷贝 CSS 模板并去 BL 记号**

```bash
cp vault/.obsidian/snippets/bl54-tag-whitelist.css .claude/skills/llm-wiki/templates/raw-tag-whitelist.css
```

然后用 Edit 工具改拷贝件的**首行注释**（去掉 `BL-54：` 前缀，其余字节不动）：

- old_string: `/* BL-54：tag 面板假 tag 压制 v3（DOM 实证 2026-08-23：无 data-tag；条目结构 =`
- new_string: `/* tag 面板假 tag 压制 v3（DOM 实证 2026-08-23：无 data-tag；条目结构 =`

- [ ] **Step 2: 自闭环验收（Skill 域零 docs 引用）**

```bash
grep -nE 'BL-[0-9]|LEARNINGS|specs/|plans/|backlog' .claude/skills/llm-wiki/templates/raw-tag-whitelist.css
```

Expected: 0 命中（exit code 1）。

- [ ] **Step 3: 写失败测试（tests/test_compile.py 末追加）**

```python
def test_bootstrap_seeds_obsidian(tmp_path):
    """BL-58：bootstrap 种 .obsidian/ 四件套——假 tag 压制 CSS（与模板字节一致）+
    启用清单 + 图谱隐 raw + Dataview 启用预置。"""
    import compile
    new_vault = tmp_path / "ov"
    compile.bootstrap_vault(str(new_vault))
    snip = new_vault / ".obsidian" / "snippets" / "raw-tag-whitelist.css"
    assert snip.exists()
    tpl = compile.TEMPLATES_DIR / "raw-tag-whitelist.css"
    assert tpl.exists()
    assert snip.read_bytes() == tpl.read_bytes()
    import json
    ap = json.loads((new_vault / ".obsidian" / "appearance.json").read_text(encoding="utf-8"))
    assert ap == {"enabledCssSnippets": ["raw-tag-whitelist"]}
    g = json.loads((new_vault / ".obsidian" / "graph.json").read_text(encoding="utf-8"))
    assert g["search"] == "-path:raw/"
    cp = json.loads((new_vault / ".obsidian" / "community-plugins.json").read_text(encoding="utf-8"))
    assert cp == ["dataview"]


def test_bootstrap_gitignore_whitelists_obsidian(tmp_path):
    """BL-58：vault gitignore 白名单含 appearance/community-plugins（Obsidian 设置随
    vault git 分发，修换机器 clone 丢启用状态的既有缺口）。"""
    import compile
    new_vault = tmp_path / "ov2"
    compile.bootstrap_vault(str(new_vault))
    gi = (new_vault / ".gitignore").read_text(encoding="utf-8")
    for line in ("!.obsidian/graph.json", "!.obsidian/snippets/",
                 "!.obsidian/appearance.json", "!.obsidian/community-plugins.json"):
        assert line in gi
```

- [ ] **Step 4: 跑测确认 RED**

```bash
.venv/Scripts/python.exe -m pytest tests/test_compile.py::test_bootstrap_seeds_obsidian tests/test_compile.py::test_bootstrap_gitignore_whitelists_obsidian -q
```

Expected: **2 FAIL**（前者 `assert snip.exists()` 挂；后者 `assert "!.obsidian/appearance.json" in gi` 挂——判别性，LEARNINGS L30）。

- [ ] **Step 5: 实现——compile.py 两处修改**

**5a.** 文件头部常量区（`_BOOTSTRAP_RAW_TYPES` 附近）加图谱字面量（与主 vault `graph.json` 字节一致）：

```python
# bootstrap 种的 .obsidian/ 图谱配置：隐 raw（search=-path:raw/，主 vault 先例沿用）。
_OBSIDIAN_GRAPH_JSON = """{
  "collapse-filter": true,
  "search": "-path:raw/",
  "showTags": false,
  "showAttachments": false,
  "hideUnresolved": false,
  "showOrphans": true,
  "collapse-color-groups": true,
  "colorGroups": [],
  "collapse-display": false,
  "showArrow": false,
  "textFadeMultiplier": 0,
  "nodeSizeMultiplier": 1,
  "lineSizeMultiplier": 1,
  "collapse-forces": true,
  "centerStrength": 0.518713248970312,
  "repelStrength": 10,
  "linkStrength": 1,
  "linkDistance": 250,
  "scale": 5.41643554428904,
  "close": true
}
"""
```

**5b.** `bootstrap_vault` 内，`.gitignore` 写入（现 1909–1911 行）改为：

```python
    (root / ".gitignore").write_text(
        ".session/\n.staging/\n.ingest-in/\n.cache/\n.search/\n"
        ".obsidian/*\n!.obsidian/graph.json\n!.obsidian/snippets/\n"
        "!.obsidian/appearance.json\n!.obsidian/community-plugins.json\n", encoding="utf-8")
```

紧接其后（git init 之前）插 seed 块：

```python
    # .obsidian seed（BL-58 分发地基）：新库开箱即带假 tag 压制 / 图谱隐 raw / Dataview
    # 启用清单。幂等由函数头「目标非空中止」前置保证（bootstrap 只在空目录落文件，
    # 不加逐文件存在守卫——避免不可达分支）。CSS 模板缺失则跳过 CSS 仍种其余三件
    # （对齐上方 config seed 的容错风格）。
    obsidian = root / ".obsidian"
    (obsidian / "snippets").mkdir(parents=True, exist_ok=True)
    css_src = TEMPLATES_DIR / "raw-tag-whitelist.css"
    if css_src.exists():
        (obsidian / "snippets" / "raw-tag-whitelist.css").write_text(
            css_src.read_text(encoding="utf-8"), encoding="utf-8")
    (obsidian / "appearance.json").write_text(
        '{"enabledCssSnippets": ["raw-tag-whitelist"]}', encoding="utf-8")
    (obsidian / "graph.json").write_text(_OBSIDIAN_GRAPH_JSON, encoding="utf-8")
    (obsidian / "community-plugins.json").write_text('["dataview"]', encoding="utf-8")
```

同步改函数 docstring 第二行（`从 templates seed 的 config` → `从 templates seed 的 config + .obsidian 基础配置`）。

- [ ] **Step 6: 跑测确认 GREEN + 全量回归**

```bash
.venv/Scripts/python.exe -m pytest tests/test_compile.py::test_bootstrap_seeds_obsidian tests/test_compile.py::test_bootstrap_gitignore_whitelists_obsidian -q
.venv/Scripts/python.exe -m pytest -q
```

Expected: 2 PASS；全量 **307± passed + 5 skipped**（297 + 本 task 2 + Task 2 的 8；待实测，不符即停）。

- [ ] **Step 7: Commit**

```bash
git add .claude/skills/llm-wiki/templates/raw-tag-whitelist.css .claude/skills/llm-wiki/engine/compile.py tests/test_compile.py
git commit -m "feat(engine): BL-58 T1 bootstrap 种 .obsidian 四件套 + gitignore 白名单补 appearance/community-plugins"
```

---

### Task 2: repo 根 `install.py`（纯 stdlib 安装/自检，TDD）

**Files:**
- Create: `install.py`（repo 根）
- Test: `tests/test_install.py`（新建）

**Interfaces:**
- Consumes: `tests/requirements-dev.txt`、`.claude/skills/llm-wiki/.env.example`（既有文件）。
- Produces: CLI `python install.py [--check]` → 退出码 0/1；模块级函数 `check_python/create_venv/pip_install/setup_env_file/token_filled/deps_ok/git_describe/run_check/main`（Task 5 README 引用其用法文案）。

- [ ] **Step 1: 写失败测试（tests/test_install.py 全量新建）**

```python
"""test_install.py — repo 根 install.py（BL-58 分发地基）单测。
install.py 不在 engine 目录，自行把 repo 根加入 sys.path（对齐 conftest 对 engine 的做法）。"""
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import install


def test_check_python_gate(monkeypatch):
    monkeypatch.setattr(install, "MIN_PY", (99, 0))
    ok, _ = install.check_python()
    assert ok is False
    monkeypatch.setattr(install, "MIN_PY", (3, 9))
    ok, ver = install.check_python()
    assert ok is True and ver.count(".") == 2


def test_venv_python_platform_layout(tmp_path, monkeypatch):
    monkeypatch.setattr(install, "VENV_DIR", tmp_path / "v1")
    win = tmp_path / "v1" / "Scripts" / "python.exe"
    win.parent.mkdir(parents=True)
    win.write_bytes(b"")
    assert install.venv_python() == win          # Windows 布局优先
    monkeypatch.setattr(install, "VENV_DIR", tmp_path / "v2")
    assert install.venv_python() == tmp_path / "v2" / "bin" / "python"  # 回落 POSIX


def test_setup_env_file_creates_then_skips(tmp_path, monkeypatch):
    example = tmp_path / ".env.example"
    example.write_text("MINERU_API_KEY=<your-token>\n", encoding="utf-8")
    target = tmp_path / ".env"
    monkeypatch.setattr(install, "ENV_EXAMPLE", example)
    monkeypatch.setattr(install, "ENV_FILE", target)
    assert install.setup_env_file() == "created"
    assert target.read_text(encoding="utf-8").startswith("MINERU_API_KEY=")
    assert install.setup_env_file() == "exists"          # 幂等：已存在不覆盖
    target.write_text("MINERU_API_KEY=real\n", encoding="utf-8")
    install.setup_env_file()
    assert "real" in target.read_text(encoding="utf-8")  # 未被骨架覆盖


def test_setup_env_file_missing_example(tmp_path, monkeypatch):
    monkeypatch.setattr(install, "ENV_EXAMPLE", tmp_path / "nope")
    monkeypatch.setattr(install, "ENV_FILE", tmp_path / ".env")
    assert install.setup_env_file() == "missing_example"


def test_token_filled_states(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    monkeypatch.setattr(install, "ENV_FILE", f)
    assert install.token_filled() is False                    # 不存在
    f.write_text("MINERU_API_KEY=<your-token>\n", encoding="utf-8")
    assert install.token_filled() is False                    # 占位值
    f.write_text("MINERU_API_KEY=\n", encoding="utf-8")
    assert install.token_filled() is False                    # 空
    f.write_text("MINERU_API_KEY=mk-123456\n", encoding="utf-8")
    assert install.token_filled() is True                     # 真值


def test_deps_ok_without_venv(tmp_path, monkeypatch):
    monkeypatch.setattr(install, "VENV_DIR", tmp_path / ".venv")
    assert install.deps_ok() == {"curl_cffi": False, "markitdown": False}


def test_git_describe_nonempty():
    desc = install.git_describe()
    assert isinstance(desc, str) and desc  # 本 repo 必非空（无 tag 时为 short hash；无 git 时 "unknown"）


def test_main_check_mode_zero_side_effects(monkeypatch, capsys):
    """--check：只体检——不触 create_venv / pip_install / setup_env_file。"""
    calls = []
    monkeypatch.setattr(install, "create_venv", lambda: calls.append("venv") or True)
    monkeypatch.setattr(install, "pip_install", lambda: calls.append("pip") or True)
    monkeypatch.setattr(install, "setup_env_file", lambda: calls.append("env") or "exists")
    rc = install.main(["--check"])
    out = capsys.readouterr().out
    assert calls == []                       # 零安装动作
    assert "自检报告" in out
    assert rc in (0, 1)                      # 取决于本机 .venv/依赖状态，不断言具体值
```

- [ ] **Step 2: 跑测确认 RED**

```bash
.venv/Scripts/python.exe -m pytest tests/test_install.py -q
```

Expected: collection error（`ModuleNotFoundError: No module named 'install'`）。

- [ ] **Step 3: 实现（install.py 全量）**

```python
#!/usr/bin/env python
"""install.py — my-llm-wiki 一键安装 + 自检（repo 根；纯 stdlib）。

用法：
  python install.py           # 安装模式：检测 + 建 .venv + 装 dev 依赖 + .env 骨架 + 自检报告
  python install.py --check   # 体检模式：只检查 + 报告，不安装、不改任何文件

退出码：0 = 就绪（⚠️ 警告不影响核心使用，如未配 token）；1 = 硬失败（Python 版本 / venv / pip）。
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
VENV_DIR = REPO_ROOT / ".venv"
DEV_REQS = REPO_ROOT / "tests" / "requirements-dev.txt"
ENV_EXAMPLE = REPO_ROOT / ".claude" / "skills" / "llm-wiki" / ".env.example"
ENV_FILE = REPO_ROOT / ".claude" / "skills" / "llm-wiki" / ".env"
MIN_PY = (3, 9)


def _ensure_utf8_stdio():
    """Windows 控制台 GBK 乱码兜底（engine 三脚本同款，不判断平台；此处不 import engine
    ——repo 根工具保持独立可运行，接受这份小重复）。"""
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError, OSError):
        pass


def venv_python() -> Path:
    """定位 .venv 解释器：Windows Scripts/python.exe，回落 POSIX bin/python。"""
    win = VENV_DIR / "Scripts" / "python.exe"
    if win.exists():
        return win
    return VENV_DIR / "bin" / "python"


def check_python():
    """返回 (是否达标, 当前版本串)。门槛 MIN_PY；实测基线 3.11。"""
    return sys.version_info >= MIN_PY, ".".join(map(str, sys.version_info[:3]))


def create_venv() -> bool:
    """建 .venv（已存在则复用）。返回 .venv 解释器是否可用。"""
    if not VENV_DIR.exists():
        r = subprocess.run([sys.executable, "-m", "venv", str(VENV_DIR)],
                           capture_output=True)
        if r.returncode != 0:
            return False
    return venv_python().exists()


def pip_install() -> bool:
    """在 .venv 内装 tests/requirements-dev.txt（pytest / markitdown / curl_cffi …）。"""
    r = subprocess.run([str(venv_python()), "-m", "pip", "install", "-r", str(DEV_REQS)],
                       capture_output=True)
    return r.returncode == 0


def setup_env_file() -> str:
    """复制 .env.example → .env（已存在跳过）。返回 created / exists / missing_example。"""
    if ENV_FILE.exists():
        return "exists"
    if not ENV_EXAMPLE.exists():
        return "missing_example"
    shutil.copyfile(ENV_EXAMPLE, ENV_FILE)
    return "created"


def token_filled() -> bool:
    """.env 的 MINERU_API_KEY 是否已填真值（存在、非空、非 <> 占位）。"""
    if not ENV_FILE.exists():
        return False
    m = re.search(r"^MINERU_API_KEY=(.+)$", ENV_FILE.read_text(encoding="utf-8"), re.M)
    return bool(m and m.group(1).strip() and "<" not in m.group(1))


def deps_ok() -> dict:
    """对 .venv 解释器跑 import 检测：curl_cffi（PDF/图片解析）/ markitdown（Office/文本）。"""
    out = {"curl_cffi": False, "markitdown": False}
    vpy = venv_python()
    if not vpy.exists():
        return out
    for mod in out:
        r = subprocess.run([str(vpy), "-c", f"import {mod}"], capture_output=True)
        out[mod] = r.returncode == 0
    return out


def git_describe() -> str:
    """版本可见性：git describe --tags --always；非 git 环境回落 unknown。"""
    try:
        r = subprocess.run(["git", "-C", str(REPO_ROOT), "describe", "--tags", "--always"],
                           capture_output=True, text=True)
        if r.returncode == 0:
            return r.stdout.strip()
    except OSError:
        pass
    return "unknown"


def run_check() -> bool:
    """打印自检报告（✅/⚠️/❌）。返回是否就绪：python + .venv + 依赖 三项全过（token/
    Obsidian 人工项为 ⚠️ 不影响）。"""
    ok = True
    py_ok, py_ver = check_python()
    print(f"{'✅' if py_ok else '❌'} Python {py_ver}（门槛 ≥{'.'.join(map(str, MIN_PY))}，实测基线 3.11）")
    ok = ok and py_ok
    vpy = venv_python()
    print(f"{'✅' if vpy.exists() else '❌'} .venv{'（已就绪）' if vpy.exists() else '（不存在——跑 python install.py 安装）'}")
    ok = ok and vpy.exists()
    deps = deps_ok()
    print(f"{'✅' if deps['curl_cffi'] else '❌'} curl_cffi（缺 → PDF/图片解析不可用）")
    print(f"{'✅' if deps['markitdown'] else '❌'} markitdown（缺 → Office/文本归一化不可用）")
    ok = ok and all(deps.values())
    print(f"{'✅' if token_filled() else '⚠️'} MinerU token（.env 的 MINERU_API_KEY；未填 → PDF/图片分支跳过，库可用）")
    print(f"ℹ️  版本：{git_describe()}")
    print("⚠️ 人工项（程序不可检测/不可靠）：")
    print("   1. Obsidian（https://obsidian.md）安装 + 用它打开 vault 目录")
    print("   2. Dataview 插件：Obsidian 设置 → 第三方插件 → 社区市场搜 Dataview 安装（启用清单已预置）")
    print("   3. tag 面板右上 … → 打开「显示嵌套标签」（假 tag 压制依赖嵌套展示形态）")
    return ok


def print_next_steps():
    print("\n== 下一步 ==")
    print("新用户建库：python .claude/skills/llm-wiki/engine/compile.py --bootstrap <新vault路径>")
    print("  （建议放在本 repo 内如 my-vault/，并把该路径加进根 .gitignore——双仓约定，见 README）")
    print("已有 vault：在产品 repo 根旁 clone 你的 vault repo（两步 clone，见 README）")
    vpy = venv_python()
    pytest_cmd = f"{vpy} -m pytest -q" if vpy.exists() else "（先跑安装模式得到 .venv）"
    print(f"环境验证：{pytest_cmd}")
    print("入库第一份源：在本 repo 根启动 Claude Code，说「用 llm-wiki skill ingest <vault>」")


def main(argv=None) -> int:
    _ensure_utf8_stdio()
    argv = sys.argv[1:] if argv is None else argv
    if "--check" in argv:
        return 0 if run_check() else 1
    py_ok, py_ver = check_python()
    if not py_ok:
        print(f"❌ Python {py_ver} 低于门槛 {'.'.join(map(str, MIN_PY))}，请升级后重试。")
        return 1
    if not create_venv():
        print("❌ .venv 创建失败（检查 python -m venv 可用性）。")
        return 1
    print("== 安装依赖（tests/requirements-dev.txt：pytest / markitdown / curl_cffi …）==")
    if not pip_install():
        print("❌ pip 安装失败。国内网络可试镜像：")
        print("   .venv/Scripts/python.exe -m pip install -r tests/requirements-dev.txt -i https://pypi.tuna.tsinghua.edu.cn/simple")
        print("   （POSIX 布局：.venv/bin/python -m pip install …）")
        return 1
    st = setup_env_file()
    if st == "created":
        print("== 已生成 .claude/skills/llm-wiki/.env（骨架）==")
        print("   PDF/图片解析需 MinerU token：mineru.net → 头像 → API 管理 → 创建（免费，每天 1000 页）")
        print("   填入 .env 的 MINERU_API_KEY=<token>（不填也能用库，只是吃不了 PDF）")
    elif st == "missing_example":
        print("⚠️ 未找到 .env.example（模板缺失，跳过 .env 生成）")
    print("\n== 自检报告 ==")
    ok = run_check()
    print_next_steps()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: 跑测确认 GREEN + 全量回归**

```bash
.venv/Scripts/python.exe -m pytest tests/test_install.py -q
.venv/Scripts/python.exe -m pytest -q
```

Expected: 8 PASS；全量 **307± passed + 5 skipped**（待实测）。

- [ ] **Step 5: 手动真验两种模式（本机 dev 环境）**

```bash
python install.py --check; echo "rc=$?"
python install.py; echo "rc=$?"
```

Expected: `--check` 报告 4 ✅ + token 行 + 人工项 + `rc=0`；安装模式幂等重跑（.venv 已存在复用、pip already satisfied、.env exists 跳过）后同样 `rc=0`。

- [ ] **Step 6: Commit**

```bash
git add install.py tests/test_install.py
git commit -m "feat: BL-58 T2 repo 根 install.py 一键安装/自检（纯 stdlib，--check 零副作用）+ 8 单测"
```

---

### Task 3: LICENSE（MIT）+ CHANGELOG.md 骨架

**Files:**
- Create: `LICENSE`（repo 根）
- Create: `CHANGELOG.md`（repo 根）

**Interfaces:** 无代码接口；Task 5 README 链接这两个文件名。

- [ ] **Step 1: 写 LICENSE（全文 verbatim）**

```text
MIT License

Copyright (c) 2026 jy2382726

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

- [ ] **Step 2: 写 CHANGELOG.md（全文 verbatim）**

```markdown
# Changelog

本文件记录 my-llm-wiki 的显著变更。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)；
版本发布流程（tag / Release）见 [docs/guides/upgrade.md](docs/guides/upgrade.md)。

## [Unreleased]

### 新增
- `install.py`：一键安装 + 自检（建 `.venv`、装 dev 依赖、生成 `.env` 骨架、环境就绪报告；
  `--check` 只体检零副作用）。
- bootstrap 建库自动种 `.obsidian/` 四件套（假 tag 压制 CSS + 启用清单 + 图谱隐 raw +
  Dataview 启用预置）；vault `.gitignore` 白名单补 `appearance.json` / `community-plugins.json`
  （Obsidian 设置随 vault git 分发，修换机器丢启用状态的缺口）。
- 公开分发件：README 重写、升级与版本对齐指南（`docs/guides/upgrade.md`）、MIT LICENSE。

### 变更
- README 重写（旧版为 Phase V 解耦前描述，已过时）。
```

- [ ] **Step 3: 验证 + Commit**

```bash
head -3 LICENSE
```

Expected: `MIT License` / 空行 / `Copyright (c) 2026 jy2382726`。

```bash
git add LICENSE CHANGELOG.md
git commit -m "docs: BL-58 T3 MIT LICENSE（jy2382726）+ CHANGELOG 骨架（Unreleased）"
```

---

### Task 4: 升级与版本对齐指南 `docs/guides/upgrade.md`

**Files:**
- Create: `docs/guides/upgrade.md`（全文 verbatim 如下）

**Interfaces:** Task 5 README 的「升级」节与 CHANGELOG 头部均链接本文件路径。

- [ ] **Step 1: 写文件（全文 verbatim）**

```markdown
# 升级与版本对齐指南

> 面向已在使用的读者：skill（产品 repo）升级后，如何让 vault 跟上、如何判断「要不要重编卡片」。

## 1. 版本怎么看

- **代码版本**：repo 根跑 `python install.py --check`（报告含 `git describe` 输出），或直接
  `git describe --tags --always`。tag 语义见根目录 `CHANGELOG.md`。
- **协议指纹**：`.claude/skills/llm-wiki/protocol/` 下 AGENTS.md / SCHEMA.md / adapters/*.md
  的内容哈希（engine 的 `compute_protocol_version`）。**它才是「skill 与 vault 是否对齐」的
  机制真相**——见 §4。

## 2. skill 侧升级（产品 repo）

```bash
git pull
python install.py     # 幂等：依赖刷新 + 自检（已存在一律复用，重复跑安全）
```

## 3. vault 侧对齐（protocol_version 闭环）

每张卡在 vault 的 `.compile-manifest.json` 里记了编卡时的协议指纹（`protocol_version`）。
skill 升级后对每个 vault 跑：

```bash
python .claude/skills/llm-wiki/engine/lint.py <vault>
```

看 `protocol_stale` 清单，按情形处理：

| 情形 | 判断 | 处理 |
|---|---|---|
| 清单为空 | 协议字节未变（或变更不影响编卡） | 无需动作 |
| 协议变更影响编卡规则（字段 / 结构 / tag 体系等） | 卡内容该重编 | 对受影响 raw 走 ingest 重编（`compile.py --plan` 会列出待编清单） |
| 协议变更仅措辞 / 文档化（不影响卡内容语义） | 盲重编浪费 | `python .claude/skills/llm-wiki/engine/compile.py --migrate-protocol-version <vault> --force` 刷指纹 |

> 判断依据与重编流程详见 `.claude/skills/llm-wiki/refs/ingest.md` 末「协议变更」。

## 4. 为什么不给 vault 记「skill 版本号」

skill 的「版本」最终只通过**协议指纹**作用于 vault：协议字节变 → lint 报 `protocol_stale` →
重编或刷指纹。同一协议指纹下可以有很多个 skill commit（纯 engine / 文档改动不影响协议字节），
再加一层「skill 版本号」状态既冗余又引入第二真相源。

## 5. 升级后例行检查

```bash
python .claude/skills/llm-wiki/engine/lint.py <vault>     # 结构基线（0 finding 为健康）
```

lint 新 rule 对存量 vault 是增量——若对新形态报 finding，按提示处理即可。
```

- [ ] **Step 2: 验证 + Commit**

```bash
grep -c "protocol_stale" docs/guides/upgrade.md
```

Expected: `2`（§3 两处）。

```bash
git add docs/guides/upgrade.md
git commit -m "docs(guides): BL-58 T4 升级与版本对齐指南（protocol_version 闭环 + migrate 决策表）"
```

---

### Task 5: README 重写（repo 根，中文为主 + 英文简介段）

**Files:**
- Modify: `README.md`（全文替换——先 Read 旧版确认现状，再整文覆写）

**Interfaces:** 链接 `install.py` / `docs/guides/upgrade.md` / `docs/project-overview.md` / `LICENSE` / `CHANGELOG.md`（Task 2–4 产物）。

- [ ] **Step 1: Read 现版 README（确认要被替换的旧内容，不保留）**

```bash
head -20 README.md
```

- [ ] **Step 2: 整文覆写（全文 verbatim）**

````markdown
# my-llm-wiki

> **English brief:** my-llm-wiki is a *compile-time RAG* knowledge base: an LLM acts as a
> one-shot "compiler" that turns your source documents into a small, structured,
> bidirectionally-linked Markdown wiki (openable in Obsidian). At query time you — or any
> coding agent — just read the wiki; no retrieval, no re-indexing. The project is
> documented in Chinese; start with 快速上手 below.

**「编译时 RAG」知识库**：把检索成本前置到编译期。LLM 当「编译器」，把原始文档（md / PDF /
Word / 网页存档…）一次性编译成结构化、双向链接的 Markdown 知识卡片；查询时只读 wiki、不重新
检索。

## 它长什么样

- **双仓结构**：本 repo（产品 repo——engine 脚本 + 编译协议 + 测试）+ 你自己的 vault repo
  （纯内容：raw 源档 + wiki 卡片，独立 git，Obsidian 直接打开）。
- **卡片**：8 种类型（concept / entity / source / topic / comparison / howto / decision /
  query），frontmatter 机器契约 + 正文人类可读，双向链接成网。
- **5 个动词**管全部运维：bootstrap 建库、ingest 喂养、lint 体检、curate 运维、query 查阅。

## 快速上手

前置：**Python ≥3.9**（开发与测试基线 3.11）、**git**；[Obsidian](https://obsidian.md)
（可选但强烈推荐——本项目的 wiki 就是为它设计的）。

```bash
# 1) clone + 一键安装（.venv + 依赖 + .env 骨架 + 自检报告）
git clone <product-remote> my-llm-wiki
cd my-llm-wiki
python install.py

# 2) 建你自己的空知识库（确定性，不调 LLM；会自动 git init + 种 Obsidian 基础配置）
python .claude/skills/llm-wiki/engine/compile.py --bootstrap my-vault
echo /my-vault/ >> .gitignore        # 双仓约定：vault 是独立 repo，对产品 repo 隐身

# 3) 吃第一份源：在本 repo 根启动 Claude Code，说
#    「用 llm-wiki skill ingest my-vault」
#    然后把一份文档（md / PDF / Word / 网页存档）交给它，走完四段编译

# 4) 体检（期望 0 finding）
python .claude/skills/llm-wiki/engine/lint.py my-vault
```

用 Obsidian 打开 `my-vault/` 浏览你的 wiki。两个一次性人工项：

1. **Dataview 插件**（topic 枢纽页的实时成员表需要）：Obsidian 设置 → 第三方插件 →
   社区市场搜 Dataview 安装（启用清单已为你预置）。
2. **tag 面板**：右上 `…` → 打开「显示嵌套标签」（raw 层假 tag 压制依赖嵌套展示形态）。

## 已有 vault 的用户（换机器 / 迁移）

双仓各自 clone（两步 clone），然后体检：

```bash
git clone <product-remote> my-llm-wiki && cd my-llm-wiki
git clone <vault-private-remote> my-vault
python install.py --check        # 只体检不安装
```

## 配置：MinerU token（PDF / 图片解析）

`python install.py` 已生成 `.claude/skills/llm-wiki/.env` 骨架。要吃 PDF 或扫描图片，去
[mineru.net](https://mineru.net) → 头像 → API 管理 → 创建 token（免费，每天 1000 页），填入
`.env` 的 `MINERU_API_KEY=<token>`。不填也能用库——只是 PDF/图片分支会跳过。

## 升级

见 [docs/guides/upgrade.md](docs/guides/upgrade.md)：`git pull` + 重跑 `install.py` + lint 看
`protocol_stale` 清单的决策表。

## 深入阅读

- [docs/project-overview.md](docs/project-overview.md) —— 项目总览（§8 起是人类使用手册）
- [CHANGELOG.md](CHANGELOG.md) —— 变更记录

## 已知边界

- Windows 为主开发环境；Linux 理论兼容、CI 验证在路上。
- vault 是你的私有内容，不进本 repo（clone 后本 repo 对它零感知）。
- 「编译器」是 Claude Code（读 `.claude/skills/llm-wiki/protocol/AGENTS.md` 的协议干活）；
  协议本身 agent 无关。

## 许可证

[MIT](LICENSE)。你 vault 里的内容归你。
````

- [ ] **Step 3: 验证 + Commit**

```bash
grep -c "install.py" README.md
```

Expected: ≥4（简介后各节多处）。

```bash
git add README.md
git commit -m "docs: BL-58 T5 README 重写（中文为主+英文简介；快速上手/两步clone/配置/升级/边界）"
```

---

### Task 6: 敏感终查（controller 亲自执行）

**Files:** 无文件产出；结果记录进 Task 8 登记册维护日志。

- [ ] **Step 1: 全历史曾 commit 过的文件清单（人工过目——应全部是产品 repo 文件）**

```bash
git log --all --name-only --pretty=format: | sort -u
```

Expected: 仅有 docs/ tests/ .claude/ 根文件类；**无** vault/、vault-test/、.env、.superpowers/ 路径。

- [ ] **Step 2: 密钥模式扫描（全历史 diff）**

```bash
git log --all -p | grep -inE 'sk-[A-Za-z0-9]{20,}|Bearer [A-Za-z0-9._-]{20,}|AKIA[0-9A-Z]{16}|BEGIN (RSA |EC )?PRIVATE KEY'
echo "rc=$?"
```

Expected: 0 命中（`rc=1`）。

- [ ] **Step 3: 高危键名扫描（排除模板/测试占位）**

```bash
git log --all -p | grep -inE '(api[_-]?key|password|secret)[^a-z]{0,3}[:=][^ ]{16,}' | grep -ivE 'your-token|example|placeholder|<|test_|fake|xxx' | head -30
```

Expected: 0 命中或仅显式 fake 测试值（人工判定后记录）。**任何真值命中 = 停批，先处理历史再谈转公开。**

---

### Task 7: 主 vault gitignore 白名单补两行 + 设置入册（controller 亲自执行）

**Files:**
- Modify: `vault/.gitignore`（Read 后 Edit）
- vault 侧一次 git commit（含新入册的 appearance.json / community-plugins.json）

- [ ] **Step 1: Read `vault/.gitignore`，在 `.obsidian` 白名单组末追加两行**

追加行（与既有白名单格式对齐）：

```text
!.obsidian/appearance.json
!.obsidian/community-plugins.json
```

- [ ] **Step 2: 白名单生效后把两文件入册并提交**

```bash
git -C vault status --short
```

Expected: `.gitignore` 修改 + `?? .obsidian/appearance.json` + `?? .obsidian/community-plugins.json` 两枚 untracked。

```bash
git -C vault add .gitignore .obsidian/appearance.json .obsidian/community-plugins.json
git -C vault commit -m "chore: BL-58 Obsidian 设置入册（appearance/community-plugins 白名单，修换机器丢启用状态）"
```

- [ ] **Step 3: 验证**

```bash
git -C vault status --short
```

Expected: 空（工作区干净）。

---

### Task 8: 登记册落账 + CLAUDE.md 状态行（controller 亲自执行）

**Files:**
- Modify: `docs/backlog/future-work-and-tech-debt.md`（BL-58 行 ✅ + BL-59 新行 + 维护日志条目）
- Modify: `CLAUDE.md`（「当前状态」段两处事实更新）

- [ ] **Step 1: 登记表追加 BL-59 行（BL-58 行尾追加 ✅ 记录）**

BL-58 行（简记版，完整实施记录进维护日志）：状态 ⬜→**✅ 已实施（2026-08-24，产品 T1-T5 commits + Task 6-7 运维 + 转公开 Task 9）**。

BL-59 新行（表格末追加）：

```text
| BL-59 | 🟢 | CI（GitHub Actions 跑 pytest 全量）+ 发布管理（git tag / GitHub Release / CHANGELOG 首版）+ Linux 兼容性实测——BL-58 分发地基的批 2 | BL-58 spec §8（2026-08-24 分批拍板） | 公开 repo 的质量信号 + 防回归（BL-8 吸收合并）；tag 语义化版本 + Release notes 流程化；CI ubuntu 首跑顺带验 Linux 行尾/路径假设（.gitattributes eol=lf 已锁）。L2 integration 测试 CI 无 MINERU_API_KEY 自然 skip（现 5 skipped 机制）。 | 中 | ⬜ |
```

- [ ] **Step 2: 维护日志追加本批条目（敏感终查结果 + Task 7 vault commit hash + pytest 实测数）**

- [ ] **Step 3: CLAUDE.md「当前状态」段两处事实更新**

- 测试基线行：`pytest 297+5` → 实测值（**以 Task 1/2 实跑为准**）；rule 数 28 不变。
- engine 描述行 bootstrap 能力补一句：`--bootstrap`（种 `.obsidian/` 基础配置）；新增一句 repo 根 `install.py`（一键安装/自检，公开分发地基，BL-58）。

- [ ] **Step 4: Commit**

```bash
git add docs/backlog/future-work-and-tech-debt.md CLAUDE.md
git commit -m "docs: BL-58 收口登记（登记册 ✅ + BL-59 登记 + 维护日志）+ CLAUDE.md 状态行"
```

---

### Task 9: 转公开 + 匿名 clone smoke（用户操作 + controller 验证）

**Files:** 无 repo 文件（GitHub 平台操作 + 临时目录 smoke）。

- [ ] **Step 1: 确认远端**

```bash
git remote -v
```

- 有 GitHub remote → Step 2。
- **无 remote** → 停下请用户操作（建议 `! gh repo create my-llm-wiki --private --source . --push` 先建私有远端并推送，再走 Step 2）。

- [ ] **Step 2: 用户亲自操作转公开（agent 不代办）**

提示用户：GitHub → 仓库 → Settings → General 拉到底 Danger Zone → Change repository visibility → **Public** → 按提示输入 repo 名确认。

- [ ] **Step 3: controller 验证可见性**

```bash
gh repo view --json visibility,url -q '.visibility + " " + .url'
```

Expected: `PUBLIC https://github.com/...`。

- [ ] **Step 4: 匿名 clone smoke（终极验收）**

```bash
rm -rf ../bl58-smoke && git clone "$(git remote get-url origin | sed 's#git@github.com:#https://github.com/#')" ../bl58-smoke && cd ../bl58-smoke
python install.py; echo "rc=$?"
python .claude/skills/llm-wiki/engine/compile.py --bootstrap smoke-vault
python .claude/skills/llm-wiki/engine/lint.py smoke-vault
ls smoke-vault/.obsidian/snippets/ LICENSE README.md CHANGELOG.md
cd - && rm -rf ../bl58-smoke
```

Expected: install `rc=0`（依赖已在全局 pip 缓存，分钟级）；bootstrap/lint 正常（lint 0 finding）；四文件清单齐。
注意：匿名语义 = 新目录零历史状态（本地网络仍带凭证不影响安装流程验证）；真正的无凭证验证由 Step 3 的 PUBLIC 判定承担。

- [ ] **Step 5: 维护日志补 smoke 结果一行 + commit**

```bash
git add docs/backlog/future-work-and-tech-debt.md
git commit -m "docs(backlog): BL-58 转公开 + 匿名 smoke 落账"
```

---

## Self-Review（写 plan 时已自查，执行中遇不符仍以停批排查为先）

1. **Spec 覆盖**：spec §2 install.py → Task 2；§3 bootstrap seed → Task 1（幂等以「目标非空中止」前置实现，spec §3.1 的逐文件守卫因此不加——bootstrap 结构上不可能在非空目录落文件，加守卫属不可达分支）；§4.1 README → Task 5；§4.2 upgrade → Task 4；§4.3 CHANGELOG → Task 3；§5 转公开清单 → Task 3（LICENSE）+ Task 6（敏感终查）+ Task 9（转公开 + smoke）；§3.4 主 vault 运维 → Task 7；§8 登记 → Task 8。**spec §6.2 验收判据 2（bootstrap 库在 Obsidian 里假 tag 不出现/图谱无 raw/Dataview 表格生效）**的兑现方式：Task 1 断言 seed 文件与**生产已验证字节等价**（CSS 与主 vault BL-54 实例仅首行注释差、appearance/graph 内容同构）——渲染行为由字节等价继承 BL-54 生产验证，不为每个新库重复人工开 Obsidian；用户首次开库即事实复验，异常按 BL-54 残留缺口条款处理。
2. **占位扫描**：全文无 TBD/TODO；README 首节 `<product-remote>` 为用户侧变量（非实现占位）。
3. **类型一致性**：`install.py` 函数名在 Task 2 测试与实现一致（`check_python/create_venv/pip_install/setup_env_file/token_filled/deps_ok/git_describe/run_check/print_next_steps/main`）；CSS 模板名 `raw-tag-whitelist.css` 在 Task 1 拷贝/Edit/实现/测试四处一致（主 vault 实例名 `bl54-tag-whitelist.css` 是另一个文件，不混用）。
4. **预期数字**：pytest 307±（297+2+8）标待实测（LEARNINGS L27）。
