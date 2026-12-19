"""Every runnable lab script must exit 0 with no API key and no traceback (the promise made in chapter 00)."""
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

LABS = Path(__file__).resolve().parents[1]
SCRIPTS = sorted(
    p for p in LABS.glob("ch*_*/**/*.py")
    if "__pycache__" not in p.parts and "deploy" not in p.parts
    and re.search(r'if __name__ == ["\']__main__["\']', p.read_text(encoding="utf-8"))
)


def _run(path: Path) -> tuple[Path, int, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DASHSCOPE_", "QWEN_"))}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = str(LABS) + os.pathsep + env.get("PYTHONPATH", "")
    try:
        r = subprocess.run([sys.executable, str(path)], cwd=LABS.parent, env=env, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return path, -1, "timeout"
    return path, r.returncode, (r.stdout + r.stderr)


def test_scripts_found():
    assert len(SCRIPTS) >= 80


def test_every_script_runs_without_a_key():
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(_run, SCRIPTS))
    bad = [(p.relative_to(LABS), rc, out[-300:]) for p, rc, out in results if rc != 0 or "Traceback" in out]
    assert not bad, "\n".join(f"{p}: rc={rc}\n{tail}" for p, rc, tail in bad)
