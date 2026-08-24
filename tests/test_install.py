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


def test_main_help_guard(monkeypatch, capsys):
    """--help 打印用法 rc=0；未知 flag 打印用法 rc=1；两者都不触安装动作。"""
    calls = []
    monkeypatch.setattr(install, "create_venv", lambda: calls.append("venv") or True)
    monkeypatch.setattr(install, "pip_install", lambda: calls.append("pip") or True)
    assert install.main(["--help"]) == 0
    assert "用法" in capsys.readouterr().out
    assert install.main(["--bogus"]) == 1
    assert "用法" in capsys.readouterr().out
    assert calls == []


def test_pip_install_forces_utf8(monkeypatch):
    """pip 子进程强制 PYTHONUTF8=1——中文 Windows locale=GBK 下 pip 解析含中文注释的
    requirements 文件会 UnicodeDecodeError（BL-58 匿名 clone smoke 实证）。"""
    recorded = {}

    class _R:
        returncode = 0
        stderr = ""

    def fake_run(cmd, **kwargs):
        recorded["cmd"] = cmd
        recorded["env"] = kwargs.get("env")
        return _R()

    monkeypatch.setattr(install.subprocess, "run", fake_run)
    assert install.pip_install() is True
    assert recorded["env"].get("PYTHONUTF8") == "1"
    assert "-r" in recorded["cmd"]
