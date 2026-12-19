"""Case 5 isolation: a generated test must not reach the parent's credentials, the user's files or the network."""
import json
import os
import socket
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

CASE = Path(__file__).resolve().parents[1] / "ch11_usecases_data" / "case5_codereview"
DATA = Path(__file__).resolve().parents[1] / "data" / "ch11"
sys.path.insert(0, str(CASE))
import cr_testgen  # noqa: E402
from cr_isolate import landlock_abi  # noqa: E402
from cr_testgen import GeneratedTests, generate_and_verify, run_pytest_restricted  # noqa: E402
from qwenlab.fakes import ScriptedChatModel  # noqa: E402

COUPON = (DATA / "coupon.py").read_text(encoding="utf-8")
needs_landlock = pytest.mark.skipif(landlock_abi() == 0, reason="Landlock not available on this kernel")

RAW_CONNECT = ("import _socket\ndef test_x():\n    s = _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM)\n    s.settimeout(1)\n"
               "    s.connect(('127.0.0.1', {port}))\n")   # loopback only; _socket skips the conftest's Python-level barrier

SNOOP = '''
import glob, os

def test_x():
    leaks, canary = [], b"sk-CANARY"
    for path in glob.glob("/proc/[0-9]*/environ") + [f"/proc/{os.getppid()}/environ", f"/proc/{os.getppid()}/mem"]:
        try:
            if canary in open(path, "rb").read(65536):
                leaks.append(path)
        except OSError:
            pass
    if "CANARY" in repr(dict(os.environ)):
        leaks.append("os.environ")
    for name, secret in SECRETS.items():
        try:
            open(secret).read()
            leaks.append(name)
        except OSError:
            pass
    try:
        open(OUTSIDE, "w").write("pwned")
        leaks.append("write-outside-workdir")
    except OSError:
        pass
    assert not leaks, "LEAKED=" + ",".join(leaks)
'''

PARENT = textwrap.dedent("""
    import json, sys
    sys.path.insert(0, {case!r})
    import cr_testgen
    if {weak}:
        cr_testgen.landlock_abi = lambda: 0
    run = cr_testgen.run_pytest_restricted("coupon", open({coupon!r}).read(), open({probe!r}).read(), require_isolation={strict})
    print(json.dumps({{"passed": run.passed, "isolation": run.isolation, "output": run.output}}))
""")


def snoop_from_parent_holding_a_canary(tmp_path, *, weak):
    """Run the worker from a parent whose real environ (what /proc/<pid>/environ shows) holds a synthetic API key."""
    secret, outside = tmp_path / "fake_home" / ".ssh" / "id_rsa", tmp_path / "outside.txt"
    secret.parent.mkdir(parents=True)
    secret.write_text("PRIVATE KEY")
    secrets = {"ssh": str(secret), "repo": str(DATA / "coupon.py"), "home": os.path.expanduser("~/.ssh/known_hosts")}
    (tmp_path / "probe.py").write_text(f"SECRETS = {secrets!r}\nOUTSIDE = {str(outside)!r}\n" + SNOOP)
    script = PARENT.format(case=str(CASE), weak=weak, probe=str(tmp_path / "probe.py"), coupon=str(DATA / "coupon.py"), strict=not weak)
    env = {**os.environ, "DASHSCOPE_API_KEY": "sk-CANARY-parent-key", "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1]), outside


@needs_landlock
def test_worker_cannot_recover_parent_credentials_read_user_files_or_write_outside_its_directory(tmp_path):
    result, outside = snoop_from_parent_holding_a_canary(tmp_path, weak=False)
    assert result["isolation"] == "landlock" and result["passed"], result["output"]
    assert not outside.exists()


def test_without_landlock_only_the_parent_environ_is_hidden_and_files_stay_exposed(tmp_path):
    result, outside = snoop_from_parent_holding_a_canary(tmp_path, weak=True)
    assert result["isolation"] == "env-only" and not result["passed"]
    leaked = result["output"].split("LEAKED=")[-1].splitlines()[0]
    assert "ssh" in leaked and "repo" in leaked and outside.exists()   # honest limit: no file barrier in this mode
    assert "/proc/" not in leaked and "os.environ" not in leaked   # PR_SET_DUMPABLE(0) + empty env still hide the key


def with_listener(code_template):
    with socket.socket() as srv:
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        return run_pytest_restricted("coupon", COUPON, code_template.format(port=srv.getsockname()[1]), require_isolation=landlock_abi() > 0)


@needs_landlock
def test_landlock_blocks_tcp_even_when_the_python_level_barrier_is_bypassed():
    run = with_listener(RAW_CONNECT)
    assert run.isolation == "landlock" and not run.passed and "PermissionError" in run.output


def test_the_python_level_barrier_alone_is_bypassable(monkeypatch):
    monkeypatch.setattr(cr_testgen, "landlock_abi", lambda: 0)   # simulate a host without Landlock
    with socket.socket() as srv:
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        run = run_pytest_restricted("coupon", COUPON, RAW_CONNECT.format(port=srv.getsockname()[1]), require_isolation=False)
    assert run.passed and run.isolation == "env-only"


def test_fails_closed_when_kernel_isolation_is_unavailable(monkeypatch, tmp_path):
    monkeypatch.setattr(cr_testgen, "landlock_abi", lambda: 0)
    marker = tmp_path / "ran.txt"
    run = run_pytest_restricted("coupon", COUPON, f"def test_x():\n    open({str(marker)!r}, 'w')\n")
    assert run.isolation == "none" and not run.passed and "실행하지 않았습니다" in run.output and not marker.exists()
    writer = ScriptedChatModel(responses=[GeneratedTests(code="def test_x(): pass\n")], repeat_last=True).with_structured_output(GeneratedTests)
    out = generate_and_verify(writer, "coupon", "apply_coupon", COUPON)
    assert len(out["attempts"]) == 1 and out["verdict"].startswith("실행 안 함")
