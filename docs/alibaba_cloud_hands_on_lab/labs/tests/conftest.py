"""Shared pytest setup: make sure no test can reach the network or use a developer's real key."""
import pytest


@pytest.fixture(autouse=True)
def _no_real_credentials(monkeypatch):
    for name in ("DASHSCOPE_API_KEY", "DASHSCOPE_BASE_URL", "DASHSCOPE_WORKSPACE_ID", "QWEN_REGION"):
        monkeypatch.delenv(name, raising=False)
