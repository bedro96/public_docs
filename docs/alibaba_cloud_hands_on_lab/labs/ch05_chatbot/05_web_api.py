"""Chapter 05, step 6: a FastAPI backend on top of the graph. POST /chat (JSON) and POST /chat/stream (SSE).

No `from __future__ import annotations` here: FastAPI must see the real request-model class.
A valid session id is a bearer secret for that conversation: a real service must bind it to an authenticated user.
"""
import base64
import hashlib
import hmac
import json
import logging
import secrets
import time
from collections import defaultdict, deque
from collections.abc import Callable, Iterator
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi import Path as PathParam
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel, Field

from chat_core import build_graph, live_picker, stream_reply
from qwenlab.config import MissingApiKeyError

log = logging.getLogger("chatbot")
PAGE = Path(__file__).parent / "static" / "chat.html"
SESSION_ID = r"^[A-Za-z0-9_-]{16,64}$"  # the shape only; whether the server issued it is checked by SessionSigner
TOKEN_CHARS = 22  # token_urlsafe(16) is always 22 characters; the signature (also 22) follows it
BUSY = "요청이 너무 잦습니다. 잠시 후 다시 시도해 주세요."
FAILED = "답변을 만들지 못했습니다. 잠시 후 다시 시도해 주세요."
UNKNOWN_SESSION = "알 수 없거나 만료된 세션입니다. 세션 없이 새로 시작해 주세요."
TOO_BIG = "요청 본문이 너무 큽니다."


class RateLimiter:
    """Sliding window, single process: at most `limit` hits per `window` seconds for each key."""

    def __init__(self, limit: int, window: float, clock: Callable[[], float] = time.monotonic):
        self.limit, self.window, self.clock = limit, window, clock
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now, q = self.clock(), self.hits[key]
        while q and now - q[0] >= self.window:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True


class SessionSigner:
    """Session ids are `random token + HMAC(secret, token)`. Only the server can mint one, so a client cannot pick
    (or guess) the id of somebody else's thread. A restart with a new secret invalidates old ids, like InMemorySaver."""

    def __init__(self, secret: bytes | None = None):
        self.secret = secret or secrets.token_bytes(32)

    def _sig(self, token: str) -> str:
        mac = hmac.new(self.secret, token.encode(), hashlib.sha256).digest()[:16]
        return base64.urlsafe_b64encode(mac).decode().rstrip("=")

    def issue(self) -> str:
        token = secrets.token_urlsafe(16)
        return token + self._sig(token)

    def valid(self, sid: str) -> bool:
        token, sig = sid[:TOKEN_CHARS], sid[TOKEN_CHARS:]
        return len(sid) == 2 * TOKEN_CHARS and hmac.compare_digest(sig.encode(), self._sig(token).encode())


class BodyLimit:
    """ASGI middleware: refuse a request body above `max_bytes` (413), by Content-Length and again while streaming."""

    def __init__(self, app, max_bytes: int):
        self.app, self.max_bytes = app, max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        declared = dict(scope["headers"]).get(b"content-length", b"0")
        if declared.isdigit() and int(declared) > self.max_bytes:
            return await JSONResponse({"detail": TOO_BIG}, status_code=413)(scope, receive, send)
        seen = 0

        async def counting_receive():
            nonlocal seen
            message = await receive()
            seen += len(message.get("body", b""))
            if seen > self.max_bytes:  # chunked uploads have no honest Content-Length
                raise HTTPException(413, TOO_BIG)
            return message

        await self.app(scope, counting_receive, send)


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def create_app(graph, *, max_chars: int = 500, session_limit: tuple[int, float] = (10, 60.0),
               ip_limit: tuple[int, float] = (30, 60.0), allow_origins: list[str] | None = None,
               clock: Callable[[], float] = time.monotonic, secret: bytes | None = None,
               max_body_bytes: int | None = None) -> FastAPI:
    app = FastAPI(title="한빛이 챗봇")
    signer = SessionSigner(secret)
    # 12 bytes per character covers a message made only of \uXXXX\uXXXX escapes, plus room for the other fields
    app.add_middleware(BodyLimit, max_bytes=max_body_bytes or max_chars * 12 + 1024)
    if allow_origins:  # only needed when the page is served from another origin
        app.add_middleware(CORSMiddleware, allow_origins=allow_origins,
                           allow_methods=["POST", "DELETE"], allow_headers=["content-type"])
    per_session, per_ip = RateLimiter(*session_limit, clock), RateLimiter(*ip_limit, clock)

    class ChatIn(BaseModel):
        message: str = Field(min_length=1, max_length=max_chars)
        session_id: str | None = Field(default=None, pattern=SESSION_ID)
        thinking: bool = False

    def admit(request: Request, body: ChatIn) -> tuple[str, dict]:
        if body.session_id is not None and not signer.valid(body.session_id):
            raise HTTPException(404, UNKNOWN_SESSION)  # an id the server never issued: do not adopt it
        sid = body.session_id or signer.issue()
        ip = request.client.host if request.client else "unknown"
        if not (per_ip.allow(ip) and per_session.allow(sid)):  # ip first: unissued or rotated ids never grow the table
            raise HTTPException(429, BUSY, headers={"Retry-After": str(int(session_limit[1]))})
        log.info("chat sid=%s chars=%d", sid[:6], len(body.message))  # never log the message text itself
        return sid, {"configurable": {"thread_id": sid, "thinking": body.thinking}}

    @app.post("/chat")
    def chat(request: Request, body: ChatIn) -> dict:
        sid, config = admit(request, body)
        try:
            out = graph.invoke({"messages": [("user", body.message)]}, config)
        except Exception as exc:
            log.error("model call failed sid=%s err=%s", sid[:6], type(exc).__name__)
            raise HTTPException(502, FAILED) from None
        return {"session_id": sid, "reply": out["messages"][-1].text}

    @app.post("/chat/stream")
    def chat_stream(request: Request, body: ChatIn) -> StreamingResponse:
        sid, config = admit(request, body)

        def events() -> Iterator[str]:
            yield sse("session", {"session_id": sid})
            try:
                for kind, piece in stream_reply(graph, body.message, config):
                    yield sse("token" if kind == "answer" else "reasoning", {"text": piece})
            except Exception as exc:
                log.error("stream failed sid=%s err=%s", sid[:6], type(exc).__name__)
                yield sse("error", {"message": FAILED})
                return
            yield sse("done", {})

        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.delete("/chat/{session_id}", status_code=204)
    def delete_session(session_id: str = PathParam(pattern=SESSION_ID)) -> None:
        if not signer.valid(session_id):
            raise HTTPException(404, UNKNOWN_SESSION)
        graph.checkpointer.delete_thread(session_id)

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(PAGE, media_type="text/html; charset=utf-8")

    return app


def main() -> None:
    try:
        pick = live_picker()
    except MissingApiKeyError as exc:
        print(exc)
        return
    import uvicorn

    app = create_app(build_graph(pick, checkpointer=InMemorySaver()))
    uvicorn.run(app, host="127.0.0.1", port=8000)  # open http://127.0.0.1:8000/


if __name__ == "__main__":
    main()
