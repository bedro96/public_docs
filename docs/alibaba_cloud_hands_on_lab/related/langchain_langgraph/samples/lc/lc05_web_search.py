"""lc05 - Web search for a Foundry model: every common way (LangChain 1.5.2, langchain-openai 1.8.5).

Run   : cd samples && . .venv/bin/activate && export FOUNDRY_OPENAI_BASE_URL=https://<res>.openai.azure.com/openai/v1/
        python lc/lc05_web_search.py            (optional: TAVILY_API_KEY=... enables (c) live)
Output: (a)-(e) lines below; real run captured in lc/OUTPUTS_b.md.
Status:
 (a) Responses built-in tool  Live-tested (gpt-6-astra, gpt-5.4). v1 endpoint accepts BOTH {"type":"web_search"} (recommended, Web IQ)
     and "web_search_preview" (Learn: supported, not recommended). Citations: msg.content_blocks -> text block ->
     annotations[type="citation", url, title, start/end_index] (raw: output_text.annotations url_citation). Extra:
     include=["web_search_call.action.sources"] adds every consulted URL to the raw web_search_call blocks.
 (b) ddgs @tool               Live-tested (free, no key; flaky -> must catch DDGSException and sponsored links appear).
 (c) Tavily TavilySearch      Mock-tested (tests/lc/test_lc_tools_offline.py, local stub server: it uses `requests`, not httpx).
 (d) Grounding with Bing / Foundry Toolbox  Signature-only: needs a Foundry *project* (not the plain /openai/v1 resource) -
     Learn "web-search": direct Responses `web_search` = Web IQ; Bing grounding only via toolbox (MCP) or Agent-Service
     `bing_grounding` tool + project connection. For LangChain: langchain_azure_ai.tools.AzureAIProjectToolbox (MCP).
 (e) create_agent wiring      Live-tested: built-in dict tool and the ddgs tool both work inside create_agent.
"""

from __future__ import annotations

import os
import sys
import time
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make samples/common.py importable

from langchain.agents import create_agent
from langchain_core.messages import AIMessage
from langchain_core.tools import tool

from common import astra

warnings.filterwarnings("ignore", message=".*WebSearchTool.*")  # langchain_azure_ai preview warning
QUESTION = "What is the newest stable Python release and when was it released? Cite sources."
INCLUDE_SOURCES = ["web_search_call.action.sources"]


def citations(msg: AIMessage) -> list[tuple[str, str]]:
    """(title, url) of every citation annotation, de-duplicated (standard content_blocks use type 'citation')."""
    out: dict[str, str] = {}
    for block in msg.content_blocks:
        if block["type"] == "text":
            for ann in block.get("annotations", []):
                if ann.get("url"):
                    out.setdefault(ann["url"], ann.get("title", ""))
    return [(title, url) for url, title in out.items()]


def searched_sources(msg: AIMessage) -> list[str]:
    """URLs the model *consulted* (raw web_search_call blocks; needs include=INCLUDE_SOURCES)."""
    blocks = msg.content if isinstance(msg.content, list) else []
    return [s["url"] for b in blocks if isinstance(b, dict) and b.get("type") == "web_search_call"
            for s in (b.get("action") or {}).get("sources", [])]


def builtin_search_model(model: str, tool_type: str = "web_search", **tool_opts):
    """(a) Server-side search: just declare the tool; tool_opts e.g. search_context_size, filters={'allowed_domains': [...]}."""
    return astra(model=model, include=INCLUDE_SOURCES).bind_tools([{"type": tool_type, **tool_opts}])


@tool
def web_search_ddgs(query: str, max_results: int = 4) -> str:
    """Search the public web (DuckDuckGo). Returns lines '- title | url | snippet'."""
    from ddgs import DDGS

    for attempt in range(3):  # scraped backends rate-limit datacenter IPs: retry with backoff
        try:
            hits = DDGS().text(query, max_results=max_results + 3)
            break
        except Exception as exc:  # DDGSException("No results found.") / network: never crash the agent loop
            hits, err = [], exc
            time.sleep(1.5 * (attempt + 1))
    else:
        return f"SEARCH_ERROR {type(err).__name__}: {err}. Retry with a shorter keyword query."
    hits = [h for h in hits if "bing.com/aclick" not in h["href"]][:max_results]  # drop sponsored links
    return "\n".join(f"- {h['title']} | {h['href']} | {h['body'][:160]}" for h in hits) or "NO_RESULTS"


def tavily_tool(**kwargs):
    """(c) Tavily: needs TAVILY_API_KEY (or tavily_api_key=); api_base_url= lets tests point at a stub server."""
    from langchain_tavily import TavilySearch

    return TavilySearch(max_results=3, **kwargs)


async def foundry_toolbox_tools(toolbox_name: str = "web-search-toolbox"):
    """(d) Signature-only: toolbox (Grounding with Bing) via MCP. Needs FOUNDRY_PROJECT_ENDPOINT + `az login`."""
    from langchain_azure_ai.tools import AzureAIProjectToolbox

    return await AzureAIProjectToolbox(toolbox_name=toolbox_name).get_tools()


def research_agent(tools: list):
    """(e) One agent, any search flavour: built-in dict tools and @tool functions mix freely in `tools`."""
    return create_agent(astra(), tools=tools, system_prompt="Answer in <=3 sentences and cite the source URLs.")


def main() -> None:
    for model in ("gpt-6-astra", "gpt-5.4"):  # (a) which built-in tool type does the v1 endpoint accept?
        for tool_type in ("web_search", "web_search_preview"):
            try:
                msg = builtin_search_model(model, tool_type).invoke(QUESTION)
                print(f"(a) {model:11} {tool_type:18} OK citations={len(citations(msg))} sources={len(searched_sources(msg))}"
                      f" :: {msg.text[:80]!r}")
            except Exception as exc:
                print(f"(a) {model:11} {tool_type:18} REJECTED {type(exc).__name__}: {str(exc)[:120]}")
    msg = builtin_search_model("gpt-6-astra", search_context_size="low", filters={"allowed_domains": ["python.org"]}).invoke(QUESTION)
    print("(a) allowed_domains=python.org ->", [url for _, url in citations(msg)])

    print("(b) ddgs:", web_search_ddgs.invoke({"query": "Foundry Responses API web_search tool"}).splitlines()[:2])
    if os.getenv("TAVILY_API_KEY"):
        print("(c) tavily:", str(tavily_tool().invoke({"query": QUESTION}))[:200])
    else:
        print("(c) skipped: TAVILY_API_KEY not set (Mock-tested in tests/lc)")
    print(foundry_toolbox_tools.__doc__)  # (d) prints its own Signature-only label

    out = research_agent([{"type": "web_search"}]).invoke({"messages": [("user", QUESTION)]})  # (e) built-in tool
    final = out["messages"][-1]
    print("(e) agent+built-in:", final.text[:200].replace("\n", " "))
    for title, url in citations(final):
        print(f"      [{title[:50]}]({url})")
    out = research_agent([web_search_ddgs]).invoke({"messages": [("user", "Latest Python release? Use the tool, cite URLs.")]})  # (e) local tool
    print("(e) agent+ddgs:", out["messages"][-1].text[:200].replace("\n", " "))


if __name__ == "__main__":
    main()
