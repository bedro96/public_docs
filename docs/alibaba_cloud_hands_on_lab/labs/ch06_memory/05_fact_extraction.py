"""Chapter 06, step 5a: extract facts with structured output, then insert / update / skip them in the Store."""
from __future__ import annotations

from langchain_core.messages import AIMessage, HumanMessage

from memory_core import Facts, extract_facts, list_memories, make_store, upsert_fact
from qwenlab.config import MissingApiKeyError, load_settings
from qwenlab.models import get_embeddings, get_structured_model

CONVERSATIONS = [
    [HumanMessage("저는 채식을 해요. 부산에 살고요."), AIMessage("알겠습니다. 부산에서 채식을 하시는군요.")],
    [HumanMessage("올해 대구로 이사했어요. 오늘은 좀 피곤하네요."), AIMessage("이사하시느라 고생하셨습니다.")],
]


def ingest(store, extractor, user_id: str, messages) -> list[tuple[str, str]]:
    """One extraction call per conversation chunk; returns (action, key) for every fact that was proposed."""
    return [(upsert_fact(store, user_id, fact), fact.key) for fact in extract_facts(extractor, messages)]


def main() -> None:
    try:
        extractor = get_structured_model(Facts, "cheap")  # its own non-thinking instance, function calling
        store = make_store(get_embeddings(), load_settings().embed_dimensions)
    except MissingApiKeyError as exc:
        print(exc)
        return
    for messages in CONVERSATIONS:
        print(ingest(store, extractor, "minsu", messages))
    for item in list_memories(store, "minsu"):
        print(f"{item.key:10s} {item.value['text']}  (confidence {item.value['confidence']})")


if __name__ == "__main__":
    main()
