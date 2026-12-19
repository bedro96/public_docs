"""Factories for the real Qwen objects. Scripts call these; tests pass `http_client=` to swap the network out.

Why these choices (research/R3_langchain_qwen.md, verified against langchain-qwq 0.4.0 with a mock server):
* Chat + thinking: `langchain_qwq.ChatQwen`. It keeps `reasoning_content` (ChatOpenAI drops it) and takes
  `enable_thinking` / `thinking_budget` as constructor fields.
* Thinking is always passed explicitly. Newer hybrid models default to thinking ON on the server, `qwen-plus`
  and `qwen-flash` default to OFF, so relying on the default makes behaviour depend on the model id.
* Thinking models are streamed (`streaming=True`): the workspace domain does not contain "dashscope", and
  ChatQwen only switches to streaming by itself when the URL does, while some thinking models reject non-streaming calls.
* Structured output uses a SEPARATE instance: `with_structured_output()` flips enable_thinking to False on the instance
  it is called on, which would silently break a shared model.
* Embeddings: `OpenAIEmbeddings` with `check_embedding_ctx_length=False` (otherwise it sends token ids and DashScope
  answers 400) and `chunk_size=10` (DashScope's batch limit).
"""
from __future__ import annotations

from typing import Any

import httpx
from langchain_openai import OpenAIEmbeddings
from langchain_qwq import ChatQwen
from pydantic import BaseModel

from qwenlab.config import Settings, load_settings
from qwenlab.rerank import QwenReranker

__all__ = ["get_chat_model", "get_structured_model", "get_embeddings", "get_reranker"]


def get_chat_model(
    role: str = "chat",
    *,
    thinking: bool = False,
    thinking_budget: int | None = None,
    temperature: float = 0.3,
    settings: Settings | None = None,
    model: str | None = None,
    http_client: httpx.Client | None = None,
    http_async_client: httpx.AsyncClient | None = None,
    **kwargs: Any,
) -> ChatQwen:
    """`role` is chat | cheap | reasoning | coder | vision | ocr (see qwenlab.config). `model=` overrides the id."""
    s = settings or load_settings()
    params: dict[str, Any] = dict(
        model=model or s.model_for(role),
        api_key=s.require_api_key() if http_client is None else (s.api_key or "test-key"),
        base_url=s.base_url,
        temperature=temperature,
        enable_thinking=thinking,
        max_retries=2,
        timeout=120 if thinking else 60,
        http_client=http_client,
        http_async_client=http_async_client,
    )
    if thinking:
        params["streaming"] = True
        if thinking_budget is not None:
            params["thinking_budget"] = thinking_budget
    params.update(kwargs)
    return ChatQwen(**params)


def get_structured_model(schema: type[BaseModel] | dict, role: str = "chat", **kwargs: Any):
    """A runnable that returns `schema` instances. Built from its own ChatQwen so the caller's model is untouched.
    Uses tool calling (`function_calling`); `json_schema` is not accepted by every model id (chapter 03)."""
    llm = get_chat_model(role, thinking=False, temperature=kwargs.pop("temperature", 0.0), **kwargs)
    return llm.with_structured_output(schema, method="function_calling")


def get_embeddings(
    settings: Settings | None = None,
    *,
    http_client: httpx.Client | None = None,
    http_async_client: httpx.AsyncClient | None = None,
) -> OpenAIEmbeddings:
    s = settings or load_settings()
    return OpenAIEmbeddings(
        model=s.embed_model,
        api_key=s.require_api_key() if http_client is None else (s.api_key or "test-key"),
        base_url=s.base_url,
        dimensions=s.embed_dimensions,
        check_embedding_ctx_length=False,
        chunk_size=s.embed_chunk_size,
        http_client=http_client,
        http_async_client=http_async_client,
    )


def get_reranker(
    settings: Settings | None = None, *, top_n: int = 3, http_client: httpx.Client | None = None, **kwargs: Any
) -> QwenReranker:
    s = settings or load_settings()
    return QwenReranker(
        api_key=s.require_api_key() if http_client is None else (s.api_key or "test-key"),
        base_url=s.rerank_base_url,
        model=s.rerank_model,
        top_n=top_n,
        http_client=http_client,
        **kwargs,
    )
