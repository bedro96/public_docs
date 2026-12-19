"""Environment -> Settings. One place that knows how to find the Qwen (Model Studio) endpoint.

Resolution order for the OpenAI-compatible base URL:
  1. DASHSCOPE_BASE_URL            full URL, wins (use this for a workspace domain or a test server)
  2. DASHSCOPE_WORKSPACE_ID        -> https://{id}.{region}.maas.aliyuncs.com/compatible-mode/v1
  3. QWEN_REGION (default singapore) -> the legacy shared domain of that region (singapore, beijing only)

The default is the Singapore legacy domain because it needs no workspace id and still works
(Alibaba stopped adding features to it on 2026-09-30; see chapter 02). Keys are region specific:
a Singapore key against the Beijing URL returns 401 InvalidApiKey.

QWEN_REGION=us (Virginia) has no legacy shared domain here: the regions page (checked 2026-12-19)
lists the DashScope domain for US (Virginia) as "Not supported" and only documents the workspace host
{WorkspaceId}.us-east-1.maas.aliyuncs.com, so `us` needs DASHSCOPE_WORKSPACE_ID or DASHSCOPE_BASE_URL.
"""
from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

# region -> (region id used in the workspace domain, legacy shared OpenAI-compatible URL or None)
REGIONS: dict[str, tuple[str, str | None]] = {
    "singapore": ("ap-southeast-1", "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"),
    "us": ("us-east-1", None),  # Virginia is documented only with a workspace host
    "beijing": ("cn-beijing", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
}
# Model ids checked on 2026-12-19 (research/R2_facts.json). Override with env vars when a model is retired.
DEFAULT_MODELS = {
    "chat": "qwen3.7-plus",
    "cheap": "qwen3.8-flash",
    "reasoning": "qwen4-max",
    "coder": "qwen3-coder-flash",
    "vision": "qwen3.7-plus",
    "ocr": "qwen-vl-ocr",
}
ENV_FOR_ROLE = {
    "chat": "QWEN_CHAT_MODEL", "cheap": "QWEN_CHEAP_MODEL", "reasoning": "QWEN_REASONING_MODEL",
    "coder": "QWEN_CODER_MODEL", "vision": "QWEN_VISION_MODEL", "ocr": "QWEN_OCR_MODEL",
}


class MissingApiKeyError(RuntimeError):
    """Raised when a live call is attempted without DASHSCOPE_API_KEY (tests never need a key)."""


@dataclass(frozen=True)
class Settings:
    api_key: str | None
    base_url: str
    models: Mapping[str, str]
    embed_model: str = "text-embedding-v4"
    embed_dimensions: int = 1024
    embed_chunk_size: int = 10      # DashScope accepts at most 10 inputs per embeddings request for v4
    rerank_model: str = "qwen3-rerank"

    def model_for(self, role: str) -> str:
        try:
            return self.models[role]
        except KeyError:
            raise ValueError(f"unknown model role {role!r}; use one of {sorted(self.models)}") from None

    @property
    def rerank_base_url(self) -> str:
        # Rerank lives under compatible-API, not compatible-MODE (same host).
        return self.base_url.replace("/compatible-mode/", "/compatible-api/")

    def require_api_key(self) -> str:
        if not self.api_key:
            raise MissingApiKeyError(
                "DASHSCOPE_API_KEY 가 없습니다. Model Studio 에서 API 키를 만든 뒤 "
                "`export DASHSCOPE_API_KEY=sk-...` 로 설정하세요 (챕터 02 참고). "
                "DASHSCOPE_API_KEY is not set; create a Model Studio key and export it."
            )
        return self.api_key


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Build Settings from `env` (defaults to os.environ). A .env file is loaded only if python-dotenv exists
    and `env` is None, so tests that pass an explicit mapping never touch the developer's real environment."""
    if env is None:
        try:
            from dotenv import load_dotenv

            load_dotenv()
        except ImportError:  # python-dotenv is optional
            pass
        env = os.environ
    region = env.get("QWEN_REGION", "singapore").lower()
    if region not in REGIONS:
        raise ValueError(f"QWEN_REGION={region!r} is not one of {sorted(REGIONS)}")
    region_id, legacy_url = REGIONS[region]
    if env.get("DASHSCOPE_BASE_URL"):
        base_url = env["DASHSCOPE_BASE_URL"].rstrip("/")
    elif env.get("DASHSCOPE_WORKSPACE_ID"):
        base_url = f"https://{env['DASHSCOPE_WORKSPACE_ID']}.{region_id}.maas.aliyuncs.com/compatible-mode/v1"
    elif legacy_url is None:
        raise ValueError(
            f"QWEN_REGION={region!r} 는 공유 도메인이 문서화되어 있지 않아 DASHSCOPE_WORKSPACE_ID "
            "(워크스페이스 ID) 또는 DASHSCOPE_BASE_URL (전체 주소) 이 필요합니다 (챕터 02 참고). "
            f"QWEN_REGION={region!r} has no documented shared domain; set DASHSCOPE_WORKSPACE_ID "
            "or DASHSCOPE_BASE_URL."
        )
    else:
        base_url = legacy_url
    models = {role: env.get(ENV_FOR_ROLE[role], default) for role, default in DEFAULT_MODELS.items()}
    return Settings(
        api_key=env.get("DASHSCOPE_API_KEY") or None,
        base_url=base_url,
        models=models,
        embed_model=env.get("QWEN_EMBED_MODEL", "text-embedding-v4"),
        embed_dimensions=int(env.get("QWEN_EMBED_DIMENSIONS", "1024")),
        embed_chunk_size=int(env.get("QWEN_EMBED_CHUNK_SIZE", "10")),
        rerank_model=env.get("QWEN_RERANK_MODEL", "qwen3-rerank"),
    )
