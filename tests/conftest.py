"""conftest.py — 把 engine 目录加入 sys.path，使 tests/ 里 `from compile import` /
`from lint import` 可用（engine 现住 .claude/skills/llm-wiki/engine/，与 tests/ 不同目录）。"""
import sys
from pathlib import Path

_ENGINE = (Path(__file__).resolve().parent.parent
           / ".claude" / "skills" / "llm-wiki" / "engine")
if str(_ENGINE) not in sys.path:
    sys.path.insert(0, str(_ENGINE))
