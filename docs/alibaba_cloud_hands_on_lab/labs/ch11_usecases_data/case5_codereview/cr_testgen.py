"""Test generation: model proposes pytest code, an isolated worker runs it, failures are fed back at most twice.

Isolation = empty environment + new session + closed fds + rlimits + (Linux) Landlock file/TCP allow-list from cr_isolate.
Still NOT a real sandbox. See the chapter for what a real one needs (container/gVisor/Firecracker, seccomp, network namespace)."""
from __future__ import annotations

import os
import resource
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).parent))
from cr_isolate import build_ruleset, enforce, landlock_abi, parent_undumpable

MAX_FIXES = 2

NO_NETWORK_CONFTEST = '''import socket

def _blocked(*a, **k):
    raise RuntimeError("network disabled in test runner")

socket.socket.connect = _blocked
socket.create_connection = _blocked
socket.getaddrinfo = _blocked
'''

SYSTEM = """당신은 파이썬 테스트 작성자입니다. 주어진 함수의 docstring 과 코드만 근거로 pytest 테스트를 씁니다.
- 대상 모듈은 `from {module} import {func}` 로 가져옵니다.
- 경계값, 예외(pytest.raises), 대표 입력을 포함하고 5~8개의 테스트 함수로 제한합니다.
- 기대값은 코드를 따라 계산하지 말고 docstring 이 말하는 규칙에서 직접 계산합니다."""


class GeneratedTests(BaseModel):
    """생성된 pytest 파일 전체."""
    code: str = Field(description="`import pytest` 와 대상 import 를 포함한 pytest 파일 전체 내용")


class RunResult(BaseModel):
    passed: bool
    timed_out: bool = False
    output: str = ""
    isolation: str = "landlock"   # "landlock" or "env-only" (no kernel allow-list, see run_pytest_restricted)


def _limits(ruleset_fd: int | None) -> None:
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    if ruleset_fd is not None:
        enforce(ruleset_fd)


def run_pytest_restricted(module_name: str, module_source: str, test_code: str, timeout_s: float = 10.0, *, require_isolation: bool = True) -> RunResult:
    """Fails closed (never runs the code) when the kernel allow-list is unavailable, unless require_isolation=False."""
    if not landlock_abi() and require_isolation:
        return RunResult(passed=False, isolation="none", output="커널 격리(Landlock)를 쓸 수 없어 생성 코드를 실행하지 않았습니다. 컨테이너/VM 에서 실행하거나 require_isolation=False 로 위험을 감수하세요.")
    with tempfile.TemporaryDirectory(prefix="gen-tests-") as tmp:
        work = Path(tmp)
        (work / f"{module_name}.py").write_text(module_source, encoding="utf-8")
        (work / "test_generated.py").write_text(test_code, encoding="utf-8")
        (work / "conftest.py").write_text(NO_NETWORK_CONFTEST, encoding="utf-8")
        env = {"PATH": "/usr/bin:/bin", "HOME": tmp, "TMPDIR": tmp, "PYTHONDONTWRITEBYTECODE": "1", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}   # no API keys or cloud credentials inherited
        ruleset = build_ruleset([sys.prefix, sys.base_prefix, "/usr", "/lib", "/lib64", "/bin", "/etc/ld.so.cache", "/dev/urandom"], [tmp, "/dev/null"]) if landlock_abi() else None
        cmd = [sys.executable, "-I", "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "--tb=short", "--rootdir", tmp, "test_generated.py"]
        isolation = "landlock" if ruleset is not None else "env-only"
        try:
            with parent_undumpable():   # hides this process's /proc/<pid>/environ from the worker even without Landlock
                proc = subprocess.run(cmd, cwd=tmp, env=env, capture_output=True, text=True, timeout=timeout_s, preexec_fn=lambda: _limits(ruleset),
                                      stdin=subprocess.DEVNULL, close_fds=True, start_new_session=True)
        except subprocess.TimeoutExpired as exc:
            return RunResult(passed=False, timed_out=True, isolation=isolation, output=f"시간 초과({timeout_s}초): {(exc.stdout or b'')[-300:]!r}")
        except subprocess.SubprocessError as exc:   # the kernel refused to apply the allow-list: never run unconfined
            return RunResult(passed=False, isolation="none", output=f"격리 적용 실패로 실행하지 않았습니다: {exc}")
        finally:
            if ruleset is not None:
                os.close(ruleset)
        if proc.returncode in (-signal.SIGXCPU, -signal.SIGKILL):   # CPU rlimit (soft == hard sends SIGKILL) fired before the wall-clock timeout
            return RunResult(passed=False, timed_out=True, isolation=isolation, output="CPU 시간 제한(5초) 초과")
        return RunResult(passed=proc.returncode == 0, isolation=isolation, output=(proc.stdout + proc.stderr)[-1500:])


def generate_and_verify(writer, module_name: str, func: str, source: str, max_fixes: int = MAX_FIXES, timeout_s: float = 10.0, *, require_isolation: bool = True) -> dict:
    """`writer` is a structured runnable returning GeneratedTests. Returns the final suite, last run and every attempt."""
    messages = [SystemMessage(SYSTEM.format(module=module_name, func=func)), HumanMessage(source)]
    attempts: list[RunResult] = []
    suite = writer.invoke(messages)
    for fix in range(max_fixes + 1):
        run = run_pytest_restricted(module_name, source, suite.code, timeout_s, require_isolation=require_isolation)
        attempts.append(run)
        if run.passed or run.timed_out or run.isolation == "none" or fix == max_fixes:
            break
        messages += [AIMessage(suite.code), HumanMessage(f"방금 테스트가 실패했습니다. 실패 로그:\n{run.output}\n\n테스트의 기대값이 틀렸는지 코드 버그인지 판단하고, "
                                  "테스트가 틀렸다면 고친 테스트 파일 전체를 돌려주세요. 코드 버그라고 확신하면 그 테스트는 그대로 두세요.")]
        suite = writer.invoke(messages)
    verdict = "통과" if attempts[-1].passed else "실패: 코드 버그이거나 테스트가 틀렸을 수 있습니다. 사람이 확인하세요"
    if attempts[-1].isolation == "none":
        verdict = "실행 안 함: " + attempts[-1].output
    elif attempts[-1].isolation == "env-only":
        verdict += " (경고: 커널 격리 없이 환경 변수 정리만 적용됨)"
    return {"suite": suite, "attempts": attempts, "verdict": verdict}
