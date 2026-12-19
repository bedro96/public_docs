"""Tiny local MCP server (stdio) used by lc08. Run by the client, not by hand:

    python lc/mcp_demo_server.py        # speaks MCP JSON-RPC on stdin/stdout

Tools: add(a, b) and order_status(order_id) over a fake Contoso order table.
Status: Live-tested via lc08 (langchain-mcp-adapters) and tests/lc/test_lc_tools_offline.py.
"""

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("contoso-demo")  # server name shown to clients

ORDERS = {"A-1001": "shipped, arrives 2026-06-03", "A-1002": "processing", "A-1003": "returned"}


@mcp.tool()
def add(a: int, b: int) -> int:
    """Add two integers."""
    return a + b


@mcp.tool()
def order_status(order_id: str) -> str:
    """Look up the status of a Contoso order such as A-1001."""
    return ORDERS.get(order_id.upper(), f"order {order_id} not found")


if __name__ == "__main__":
    mcp.run(transport="stdio")  # stdout is the protocol channel: never print() here
