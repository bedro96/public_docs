"""Deploy files (parsed, not built: there is no Docker daemon here) and the SIGTERM drain order of the real uvicorn process."""
from __future__ import annotations

import contextlib
import json
import os
import re
import shlex
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
import yaml

from ch12_helpers import SCRIPTS

DEPLOY = SCRIPTS / "deploy"
LABS = SCRIPTS.parent
SECRET_NAME = re.compile(r"KEY|SECRET|PASSWORD|TOKEN|CREDENTIAL", re.I)


def dockerfile_lines() -> list[str]:
    text = (DEPLOY / "Dockerfile").read_text("utf-8").replace("\\\n", " ")
    return [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]


def dockerfile_env() -> dict[str, str]:
    env: dict[str, str] = {}
    for ln in dockerfile_lines():
        if ln.startswith("ENV "):
            for pair in shlex.split(ln[4:]):
                k, _, v = pair.partition("=")
                env[k] = v
    return env


def dockerfile_cmd() -> list[str]:
    return json.loads(next(ln for ln in dockerfile_lines() if ln.startswith("CMD "))[4:])


COMPOSE = yaml.safe_load((DEPLOY / "compose.yaml").read_text("utf-8"))


def seconds(value: str) -> float:
    return float(value.rstrip("s"))


def test_images_are_pinned_to_a_patch_release_not_latest():
    images = [ln.split()[1] for ln in dockerfile_lines() if ln.startswith("FROM ")] + [s["image"] for s in COMPOSE["services"].values() if "image" in s]
    assert len(images) >= 3
    for image in images:
        assert ":" in image and not image.endswith(":latest"), f"{image}: untagged or latest"
        assert re.search(r":\d+\.\d+(\.\d+)?(-|$)", image) and not re.search(r":\d+(-|$)", image), f"{image}: pin at least major.minor"


def test_container_runs_as_a_non_root_user_and_is_locked_down():
    users = [ln.split()[1] for ln in dockerfile_lines() if ln.startswith("USER ")]
    assert users and users[-1] not in ("root", "0") and not users[-1].startswith("0:"), "the last USER decides who runs the process"
    api = COMPOSE["services"]["api"]
    assert api["read_only"] is True and api["cap_drop"] == ["ALL"] and "no-new-privileges:true" in api["security_opt"] and not api.get("privileged")
    assert all(p.startswith("127.0.0.1:") for p in api["ports"]), "never publish plain HTTP on every interface"


def test_no_secrets_in_the_image_or_in_compose():
    for key, value in dockerfile_env().items():
        assert not (SECRET_NAME.search(key) and value), f"ENV {key} bakes a secret-looking value into the image"
    assert not any(ln.startswith("ARG ") and SECRET_NAME.search(ln) for ln in dockerfile_lines()), "build args end up in the image history"
    for name, service in COMPOSE["services"].items():
        env = service.get("environment") or {}
        for key, value in (env.items() if isinstance(env, dict) else (e.split("=", 1) for e in env)):
            if SECRET_NAME.search(key) or "://" in str(value) and "@" in str(value):
                assert str(value).startswith("${") or re.fullmatch(r".*:\$\{\w+\}@.*", str(value)), f"{name}.{key} must come from the environment, not be written here"
    assert not (DEPLOY / ".env").exists(), "a real .env must never sit next to the compose file in the repo"
    example = (DEPLOY / ".env.example").read_text("utf-8")
    for line in example.splitlines():
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            assert re.search(r"x{4,}|change-me", value), f"{key}: .env.example must hold placeholders only"


def test_no_debug_or_reload_flags_and_an_exec_form_cmd_with_a_healthcheck():
    cmd = dockerfile_cmd()
    joined = " ".join(cmd + [f"{k}={v}" for k, v in dockerfile_env().items()]).lower()
    assert cmd[0] == "uvicorn"
    assert not re.search(r"--(reload|debug)|log-level[ =]debug|\bdebug=(1|true)", joined)
    assert any(ln.startswith("HEALTHCHECK ") and "/healthz" in ln for ln in dockerfile_lines()), "liveness probe on /healthz"
    assert "/readyz" in " ".join(COMPOSE["services"]["api"]["healthcheck"]["test"])
    assert "--host" in cmd and cmd[cmd.index("--host") + 1] == "0.0.0.0", "inside a container the app must listen on all interfaces; the compose port mapping restricts the host side"


def test_grace_period_covers_the_drain_delay_plus_uvicorns_graceful_timeout():
    cmd, env = dockerfile_cmd(), dockerfile_env()
    graceful = float(cmd[cmd.index("--timeout-graceful-shutdown") + 1])
    delay, drain = float(env["DRAIN_DELAY_SECONDS"]), float(env["DRAIN_SECONDS"])
    assert graceful >= drain, "uvicorn must wait at least as long as the in-flight budget"
    assert seconds(COMPOSE["services"]["api"]["stop_grace_period"]) >= delay + graceful + 5


def test_requirements_are_exact_pins():
    lines = [ln.split("#")[0].strip() for ln in (DEPLOY / "requirements-service.txt").read_text("utf-8").splitlines()]
    assert all("==" in ln for ln in lines if ln), [ln for ln in lines if ln and "==" not in ln]


# ---------------------------------------------------------------- drain order, with the real server
def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def get(port: int, path: str = "/readyz"):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=1) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read())


def wait_until(predicate, timeout: float):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if predicate():
                return True
        except (OSError, urllib.error.URLError):
            pass
        time.sleep(0.05)
    return False


@contextlib.contextmanager
def uvicorn_server(tmp_path, delay: float, *target: str):
    """The real uvicorn process serving `target` (module:app, or module:factory --factory); yields (port, process)."""
    port = free_port()
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(LABS), str(SCRIPTS), str(Path(__file__).parent)]), "PYTHONDONTWRITEBYTECODE": "1",
           "DASHSCOPE_API_KEY": "sk-" + "0" * 32, "DRAIN_DELAY_SECONDS": str(delay), "AUDIT_LOG_PATH": str(tmp_path / "audit.jsonl"), "AUDIT_HMAC_KEY": "k" * 32}
    with (tmp_path / "server.log").open("w") as log:
        proc = subprocess.Popen([sys.executable, "-m", "uvicorn", *target, "--app-dir", str(SCRIPTS), "--host", "127.0.0.1", "--port", str(port),
                                 "--timeout-graceful-shutdown", "5"], env=env, cwd=tmp_path, stdout=log, stderr=subprocess.STDOUT)
        try:
            assert wait_until(lambda: get(port)[0] == 200, 90), (tmp_path / "server.log").read_text()
            yield port, proc
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()


def post_chat(port: int, question: str = "반품 기간이 어떻게 되나요?"):
    request = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat", json.dumps({"question": question, "user_id": "u1"}).encode(),
                                     {"content-type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read())


def test_sigterm_flips_readiness_while_the_port_still_accepts_then_shuts_down_cleanly(tmp_path):
    """Uvicorn closes its sockets before the lifespan shutdown runs, so readiness has to flip on the signal itself."""
    delay = 2.0
    with uvicorn_server(tmp_path, delay, "17_service:app") as (port, proc):
        proc.send_signal(signal.SIGTERM)
        assert wait_until(lambda: get(port)[0] == 503, delay), "readiness must flip right after the signal"
        status, body = get(port)
        assert status == 503 and body["reason"] == "draining"
        assert get(port, "/healthz")[0] == 200, "still accepting connections and alive: only readiness changed"
        assert proc.poll() is None, "the process keeps serving during the drain delay"
        assert proc.wait(timeout=20) in (0, -signal.SIGTERM), "uvicorn re-raises the signal after a clean shutdown, so the status is 143 / -15, not a crash"
        assert "Application shutdown complete" in (tmp_path / "server.log").read_text()
    assert not wait_until(lambda: get(port)[0] == 200, 0.3), "and afterwards the port is closed"


def test_new_chat_requests_are_still_served_during_the_drain_delay_and_refused_afterwards(tmp_path):
    """Requests the load balancer routed before it noticed /readyz = 503 must succeed (they used to get 503 not_ready); only after the delay does the port close."""
    delay = 3.0
    with uvicorn_server(tmp_path, delay, "ch12_helpers:scripted_service_app", "--factory") as (port, proc):
        assert post_chat(port)[0] == 200
        proc.send_signal(signal.SIGTERM)
        assert wait_until(lambda: get(port)[0] == 503, delay), "readiness flipped"
        started = time.monotonic()
        served = []
        while time.monotonic() - started < delay - 1.2 and proc.poll() is None:
            served.append(post_chat(port))
            time.sleep(0.1)
        assert served and all(status == 200 and body["answer"] == "서버 응답" for status, body in served), served
        assert proc.wait(timeout=20) in (0, -signal.SIGTERM)
    assert not wait_until(lambda: get(port)[0] == 200, 0.3) and not wait_until(lambda: post_chat(port)[0] == 200, 0.3), "after the delay nothing is accepted"
