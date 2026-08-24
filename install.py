#!/usr/bin/env python
"""install.py — my-llm-wiki 一键安装 + 自检（repo 根；纯 stdlib）。

用法：
  python install.py           # 安装模式：检测 + 建 .venv + 装 dev 依赖 + .env 骨架 + 自检报告
  python install.py --check   # 体检模式：只检查 + 报告，不安装、不改任何文件

退出码：0 = 就绪（⚠️ 警告不影响核心使用，如未配 token）；1 = 硬失败（Python 版本 / venv / pip）。
"""
import os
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
    """在 .venv 内装 tests/requirements-dev.txt（pytest / markitdown / curl_cffi …）。
    子进程强制 PYTHONUTF8=1——中文 Windows locale=GBK 下 pip 解析含中文注释的
    requirements 文件会 UnicodeDecodeError（BL-58 匿名 clone smoke 实证）。"""
    env = {**os.environ, "PYTHONUTF8": "1"}
    r = subprocess.run([str(venv_python()), "-m", "pip", "install", "-r", str(DEV_REQS)],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    if r.returncode != 0 and r.stderr:
        print("   pip 输出尾（排障）：")
        for line in r.stderr.strip().splitlines()[-6:]:
            print(f"   {line}")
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
    print("== 自检报告 ==")
    ok = True
    py_ok, py_ver = check_python()
    print(f"{'✅' if py_ok else '❌'} Python {py_ver}（门槛 ≥{'.'.join(map(str, MIN_PY))}，实测基线 3.11）")
    ok = ok and py_ok
    vpy = venv_python()
    print(f"{'✅' if vpy.exists() else '❌'} .venv{'（已就绪）' if vpy.exists() else '（不存在——跑 python install.py 安装）'}")
    ok = ok and vpy.exists()
    deps = deps_ok()
    print("✅ curl_cffi" if deps["curl_cffi"] else "❌ curl_cffi（缺 → PDF/图片解析不可用）")
    print("✅ markitdown" if deps["markitdown"] else "❌ markitdown（缺 → Office/文本归一化不可用）")
    ok = ok and all(deps.values())
    print("✅ MinerU token" if token_filled() else "⚠️ MinerU token（.env 的 MINERU_API_KEY 未填 → PDF/图片分支跳过，库可用）")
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
    known = {"--check"}
    if any(a in ("-h", "--help") for a in argv) or any(a.startswith("-") and a not in known for a in argv):
        print("用法：python install.py [--check]   # 无参=安装模式（venv+依赖+.env 骨架+自检）；--check=只体检")
        return 0 if any(a in ("-h", "--help") for a in argv) else 1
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
    print()
    ok = run_check()
    print_next_steps()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
