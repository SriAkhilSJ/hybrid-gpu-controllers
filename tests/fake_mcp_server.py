"""Tiny stdio MCP server used by tests (no desktop access)."""
from __future__ import annotations

import base64
import sys

import anyio
from mcp.server.fastmcp import FastMCP, Image

mcp = FastMCP("hgc-fake-mcp")

# 1x1 transparent PNG
_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


@mcp.tool()
def echo_text(text: str) -> str:
    """Echo the given text back."""
    return f"echo:{text}"


@mcp.tool()
def add_numbers(a: int, b: int) -> int:
    """Add two integers."""
    return a + b


@mcp.tool()
def make_image() -> Image:
    """Return a small PNG image."""
    return Image(data=_PNG, format="png")


@mcp.tool()
def fail_tool(message: str = "boom") -> str:
    """Always raise an error."""
    raise ValueError(message)


@mcp.tool()
async def slow_tool(seconds: float = 1.0) -> str:
    """Sleep, then reply."""
    await anyio.sleep(seconds)
    return "done"


if __name__ == "__main__":
    transport = sys.argv[1] if len(sys.argv) > 1 else "stdio"
    mcp.run(transport=transport)
