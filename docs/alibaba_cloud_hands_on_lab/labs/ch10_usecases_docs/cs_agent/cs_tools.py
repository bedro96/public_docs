"""Case 1 · the 'tools': a fake in-memory order DB, a ticket store and the FAQ retriever.
In production these are your order API, helpdesk API and vector store; the graph only needs these three methods."""
from __future__ import annotations

import hmac
import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore

DATA = Path(__file__).resolve().parents[2] / "data" / "ch10"
REFUND_WINDOW_DAYS = 7
PUBLIC_FIELDS = ("order_no", "status", "delivered_on", "items", "amount", "carrier", "tracking_no")


class OrderDb:
    def __init__(self, orders: list[dict]):
        self._by_no = {o["order_no"]: o for o in orders}

    @classmethod
    def load(cls, path: Path = DATA / "orders.json") -> OrderDb:
        return cls(json.loads(path.read_text(encoding="utf-8")))

    def verify(self, order_no: str | None, phone_last4: str | None) -> dict | None:
        """Order number + phone last 4. Returns the public view only: no name, phone or address ever reaches the model."""
        order = self._by_no.get(order_no or "")
        if order is None or not phone_last4:
            return None
        if not hmac.compare_digest(order["phone"][-4:], phone_last4):
            return None
        return self.public(order_no)

    def public(self, order_no: str) -> dict:
        order = self._by_no[order_no]
        return {k: order[k] for k in PUBLIC_FIELDS}


def refund_blocker(order: dict, today: date) -> str | None:
    """Policy in code. Returns a template key when the order is not refundable, else None."""
    if order["status"] != "배송완료":
        return "not_delivered"
    if (today - date.fromisoformat(order["delivered_on"])).days > REFUND_WINDOW_DAYS:
        return "window_passed"
    return None


@dataclass
class Ticket:
    id: str
    order_no: str
    kind: str
    amount: int
    reason: str
    status: str


class TicketStore:
    def __init__(self) -> None:
        self.tickets: dict[str, Ticket] = {}

    def create(self, order_no: str, kind: str, amount: int, reason: str, status: str = "접수") -> Ticket:
        """Idempotent per (order, kind): a retried request returns the existing ticket instead of a duplicate."""
        for t in self.tickets.values():
            if (t.order_no, t.kind) == (order_no, kind):
                return t
        ticket = Ticket(f"T-{len(self.tickets) + 1:04d}", order_no, kind, amount, reason, status)
        self.tickets[ticket.id] = ticket
        return ticket


def load_faq(path: Path = DATA / "faq.md") -> list[Document]:
    docs = []
    for block in re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.M)[1:]:
        question, _, answer = block.partition("\n")
        docs.append(Document(page_content=f"{question.strip()}\n{answer.strip()}", metadata={"question": question.strip()}))
    return docs


def build_faq_retriever(embeddings, path: Path = DATA / "faq.md", k: int = 2):
    store = InMemoryVectorStore(embeddings)
    store.add_documents(load_faq(path))
    return store.as_retriever(search_kwargs={"k": k})
