"""Batch runner: bounded concurrency, per-ticket error isolation, quality metrics and a cost report from usage_metadata."""
from __future__ import annotations

import asyncio
from collections import Counter
from statistics import mean

PRICES = {"chat": (0.4, 1.6), "cheap": (0.15, 0.47)}   # USD per 1M tokens (in, out): qwen3.7-plus / qwen3.8-flash, Singapore, R2 2026-12-19


async def run_batch(app, tickets: list[dict], concurrency: int = 5) -> list[dict]:
    """The semaphore, not the number of tasks, decides how hard we hit the API's rate limit."""
    sem = asyncio.Semaphore(concurrency)

    async def one(ticket: dict) -> dict:
        async with sem:
            try:
                out = await app.ainvoke({"ticket": ticket})
            except Exception as exc:   # one bad ticket must not sink the other 29
                return {"id": ticket["id"], "status": "failed", "error": f"{type(exc).__name__}: {exc}"[:200], "usage": {}}
            return {"id": ticket["id"], "lang": out["lang"], "status": out["status"], "usage": out.get("usage", {}),
                    "metrics": out.get("metrics", {}), "notes": out.get("notes", []), "reply": out["reply"]}

    return await asyncio.gather(*(one(t) for t in tickets))


def cost_report(results: list[dict], prices: dict[str, tuple[float, float]] = PRICES) -> dict:
    tokens = {role: {"in": 0, "out": 0, "calls": 0} for role in prices}
    for r in results:
        for role, u in r.get("usage", {}).items():
            for k in ("in", "out", "calls"):
                tokens[role][k] += u[k]
    usd = {role: (t["in"] * prices[role][0] + t["out"] * prices[role][1]) / 1e6 for role, t in tokens.items()}
    total, n = sum(usd.values()), max(1, len(results))
    foreign = [r for r in results if r.get("metrics", {}).get("similarity") is not None]
    return {
        "tickets": len(results), "by_status": dict(Counter(r["status"] for r in results)), "by_lang": dict(Counter(r.get("lang", "?") for r in results)),
        "tokens": tokens, "usd": {k: round(v, 6) for k, v in usd.items()}, "usd_total": round(total, 6), "usd_per_1000_tickets": round(total / n * 1000, 2),
        "mean_similarity": round(mean(r["metrics"]["similarity"] for r in foreign), 3) if foreign else None,
        "glossary_retries": sum(1 for r in results if any(x.startswith("glossary-retry") for x in r.get("notes", []))),
        "review_rate": round(sum(r["status"] != "ok" for r in results) / n, 3),
    }
