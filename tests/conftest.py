"""conftest.py — 把 engine 目录加入 sys.path，使 tests/ 里 `from compile import` /
`from lint import` 可用（engine 现住 .claude/skills/llm-wiki/engine/，与 tests/ 不同目录）。"""
import sys
from pathlib import Path
import pytest

_ENGINE = (Path(__file__).resolve().parent.parent
           / ".claude" / "skills" / "llm-wiki" / "engine")
if str(_ENGINE) not in sys.path:
    sys.path.insert(0, str(_ENGINE))


def pytest_configure(config):
    config.addinivalue_line("markers", "integration: L2 真跑测试（需 markitdown 装机 + MinerU 网络），CI 跳过、本地必跑")


def pytest_collection_modifyitems(config, items):
    # 默认不选 integration，需 -m integration 显式跑
    skip_int = pytest.mark.skip(reason="integration 测试，需 -m integration 显式跑")
    for item in items:
        if "integration" in item.keywords and not config.getoption("-m"):
            item.add_marker(skip_int)
