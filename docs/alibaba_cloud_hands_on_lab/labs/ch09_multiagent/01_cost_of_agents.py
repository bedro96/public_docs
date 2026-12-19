"""When does multi-agent cost more than it is worth? Pure arithmetic (no model call), prices from research/R2_facts.json."""
from usage_trace import PRICES, cost_usd


def single_agent(task_in: int = 1_000, task_out: int = 500, model: str = "qwen3.7-plus") -> float:
    return cost_usd(model, task_in, task_out)


def supervisor_team(hops: int, task_in: int = 1_000, out_per_hop: int = 300, route_out: int = 40,
                    supervisor: str = "qwen3.7-plus", worker: str = "qwen3.8-flash") -> float:
    """Every hop re-sends the whole shared transcript to the supervisor and to the worker it picks.
    The transcript grows by the worker's answer each hop, so input tokens grow roughly with hops squared."""
    total, transcript = 0.0, task_in
    for _ in range(hops):
        total += cost_usd(supervisor, transcript, route_out)  # supervisor reads everything, writes a tiny routing decision
        total += cost_usd(worker, transcript, out_per_hop)  # the chosen worker reads everything too
        transcript += out_per_hop
    return total


def main() -> None:
    print("USD per 1M tokens (in/out):", {m: p for m, p in PRICES.items()})
    base = single_agent()
    print(f"single agent, 1,000 in + 500 out on qwen3.7-plus: ${base:.6f}")
    for model in ("qwen4-max", "qwen3.8-flash"):
        print(f"  same task on {model}: ${single_agent(model=model):.6f}")
    print(f"{'hops':>5}{'team cost':>14}{'x single':>10}")
    for hops in (2, 4, 6, 10):
        cost = supervisor_team(hops)
        print(f"{hops:>5}{cost:>14.6f}{cost / base:>9.1f}x")
    all_plus = supervisor_team(6, worker="qwen3.7-plus")
    print(f"6 hops, workers on qwen3.7-plus instead of qwen3.8-flash: ${all_plus:.6f} ({all_plus / supervisor_team(6):.1f}x)")


if __name__ == "__main__":
    main()
