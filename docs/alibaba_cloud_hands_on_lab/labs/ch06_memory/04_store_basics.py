"""Chapter 06, step 4: the LangGraph Store. Per-user namespaces, put / get / semantic search / delete."""
from __future__ import annotations

from memory_core import make_store, user_ns
from qwenlab.config import MissingApiKeyError, load_settings
from qwenlab.models import get_embeddings

SEED = {
    "minsu": {"diet": "사용자는 채식을 합니다.", "city": "사용자는 부산에 삽니다.", "pet": "사용자는 고양이를 키웁니다."},
    "jieun": {"diet": "사용자는 고기를 좋아합니다.", "city": "사용자는 대구에 삽니다."},
}


def demo(store) -> list[str]:
    lines = []
    for user, facts in SEED.items():
        for key, text in facts.items():
            store.put(user_ns(user), key, {"text": text})  # `fields=["text"]` in the index decides what is embedded
    item = store.get(user_ns("minsu"), "city")
    lines.append(f"get      minsu/city  -> {item.value['text']}")
    for user in SEED:
        hits = store.search(user_ns(user), query="무슨 음식을 먹나요?", limit=1)
        lines.append(f"search   {user:6s} -> {hits[0].value['text']} (score {hits[0].score:.2f})")
    store.delete(user_ns("minsu"), "pet")
    lines.append(f"delete   minsu/pet   -> {store.get(user_ns('minsu'), 'pet')}")
    lines.append(f"namespaces: {sorted(store.list_namespaces(prefix=('memories',)))}")
    return lines


def main() -> None:
    try:
        embed = get_embeddings()
    except MissingApiKeyError as exc:
        print(exc)
        return
    print("\n".join(demo(make_store(embed, load_settings().embed_dimensions))))


if __name__ == "__main__":
    main()
