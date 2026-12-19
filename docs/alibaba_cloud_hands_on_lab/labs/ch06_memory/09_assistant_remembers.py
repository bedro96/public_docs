"""Chapter 06, step 8: an assistant that remembers. Checkpointer (this conversation) + Store (everything about the user),
both on SQLite files, so a restart loses nothing. Commands: /memories, /forget <key>|all, /new, /quit."""
from __future__ import annotations

import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TextIO
from uuid import uuid4

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.store.sqlite import SqliteStore

from memory_core import Facts, forget, list_memories
from memory_graph import build_graph, say
from qwenlab.config import MissingApiKeyError, load_settings
from qwenlab.models import get_chat_model, get_embeddings, get_structured_model

HELP = "명령: /memories 저장된 기억 보기 · /forget <key>|all 지우기 · /new 새 대화 · /quit 종료"


@contextmanager
def open_assistant(folder: Path, llm, extractor, embed, dims: int) -> Iterator[tuple]:
    folder.mkdir(parents=True, exist_ok=True)
    index = {"embed": embed, "dims": dims, "fields": ["text"]}
    with SqliteSaver.from_conn_string(str(folder / "threads.sqlite")) as saver, \
            SqliteStore.from_conn_string(str(folder / "memories.sqlite"), index=index) as store:
        store.setup()
        yield build_graph(llm, extractor, store=store, checkpointer=saver), store


def new_thread(user_id: str) -> str:
    """Thread ids carry the user id and a random part: a counter would restart at 1 and reopen an old conversation."""
    return f"{user_id}-{uuid4().hex}"


def run(graph, store, user_id: str, read: Callable[[str], str] = input, out: TextIO = sys.stdout) -> list[str]:
    """Returns the ids of the conversations that were opened."""
    threads = [thread := new_thread(user_id)]
    out.write(HELP + "\n")
    while True:
        try:
            line = read("나> ").strip()
        except (EOFError, KeyboardInterrupt):
            return threads
        cmd, _, arg = line.partition(" ")
        if not line:
            continue
        if cmd == "/quit":
            return threads
        if cmd == "/new":
            threads.append(thread := new_thread(user_id))
            out.write("새 대화를 시작합니다. 기억은 그대로 남아 있습니다.\n")
        elif cmd == "/memories":
            items = list_memories(store, user_id)
            out.write("".join(f"- {i.key}: {i.value['text']}\n" for i in items) or "저장된 기억이 없습니다.\n")
        elif cmd == "/forget" and arg.strip():
            count = forget(store, user_id, None if arg.strip() == "all" else arg.strip())
            out.write(f"{count}개를 지웠습니다.\n")
        elif cmd.startswith("/"):
            out.write(HELP + "\n")
        else:
            out.write("단비> " + say(graph, user_id, thread, line) + "\n")


def main(user_id: str = "minsu", folder: str = "assistant_data") -> None:
    try:
        settings = load_settings()
        llm, extractor, embed = get_chat_model("chat"), get_structured_model(Facts, "cheap"), get_embeddings()
    except MissingApiKeyError as exc:
        print(exc)
        return
    with open_assistant(Path(folder), llm, extractor, embed, settings.embed_dimensions) as (graph, store):
        run(graph, store, user_id)


if __name__ == "__main__":
    main()
