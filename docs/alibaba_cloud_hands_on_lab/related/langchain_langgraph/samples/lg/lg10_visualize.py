"""lg10 - Visualize every graph from lg01..lg11 as Mermaid (`graph.get_graph().draw_mermaid()`), no network needed.

Concepts
  * `compiled.get_graph(xray=True)` returns a drawable graph; `xray=True` also expands subgraphs (lg07) one level in.
  * `.draw_mermaid()` returns Mermaid text -> save as `.mmd` -> paste into a deck / README / mermaid.live.
  * Dotted edges = conditional (they appear when the router has a `Literal[...]` return annotation, a path map, or `destinations=`).
  * PNG: `draw_mermaid_png()` defaults to the mermaid.ink web API (needs network, sends the diagram to a 3rd party) and the only
    offline method (`pyppeteer`) is not installed -> PNG is SKIPPED here. Render the `.mmd` files with mermaid-cli or mermaid.live.
  * Functional-API entrypoints (lg09) are drawn as a single node: they have no static topology.

Run:      cd samples && . .venv/bin/activate && python lg/lg10_visualize.py
Expected: one `lg/diagrams/<name>.mmd` per graph (29 files) and a printed table: name, nodes, edges.
Status:   deterministic, imports each module's `graphs()` (scripted fake model, no LLM, no network) -> Mock-tested.
"""

import importlib
import sys
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "diagrams"
MODULES = [
    "lg01_hello_graph", "lg02_reducers_edges", "lg03_parallel_send", "lg04_tool_agent_from_scratch", "lg05_persistence_hitl",
    "lg06_streaming", "lg07_subgraphs_multiagent", "lg08_workflow_patterns", "lg09_functional_api", "lg11_runtime_context_durability",
]


def collect() -> dict:
    """Merge the `graphs()` dict of every sample module (all use fake models -> safe offline)."""
    sys.path.insert(0, str(HERE))  # so the sample modules (and _fakes) import by name
    found: dict = {}
    for name in MODULES:
        found.update(importlib.import_module(name).graphs())
    return found


def render(graphs: dict, out_dir: Path = OUT) -> dict[str, Path]:
    """Write one .mmd file per graph; returns {name: path}."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, g in graphs.items():
        drawable = g.get_graph(xray=True)  # xray: expand subgraphs
        paths[name] = out_dir / f"{name}.mmd"
        paths[name].write_text(drawable.draw_mermaid(), encoding="utf-8")
    return paths


if __name__ == "__main__":
    graphs = collect()
    paths = render(graphs)
    print(f"{'graph':28} {'nodes':>5} {'edges':>5}  file")
    for name, p in paths.items():
        d = graphs[name].get_graph(xray=True)
        print(f"{name:28} {len(d.nodes):>5} {len(d.edges):>5}  {p.relative_to(HERE.parent)}")
    print(f"\n{len(paths)} diagrams written to {OUT.relative_to(HERE.parent)}/ (PNG skipped: needs mermaid.ink or pyppeteer)")
    print("\n--- sample: lg08_routing ---\n" + paths["lg08_routing"].read_text(encoding="utf-8"))
