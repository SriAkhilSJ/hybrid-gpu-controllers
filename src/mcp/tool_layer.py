"""MCP Tool Layer: registry of callable tools. MCP servers are invoked via OpenCode/host; here we provide a local registry + shell bridge."""
from __future__ import annotations
import subprocess
import shlex
from typing import Any, Callable, Dict


class ToolLayer:
    def __init__(self):
        self._tools: Dict[str, Callable[..., Any]] = {}

    def register(self, name: str, fn: Callable[..., Any]) -> None:
        self._tools[name] = fn

    def has(self, name: str) -> bool:
        return name in self._tools

    def call(self, name: str, **kwargs: Any) -> Any:
        if name not in self._tools:
            raise KeyError(f"unknown tool: {name}")
        return self._tools[name](**kwargs)

    def shell(self, command: str, timeout: int = 120) -> dict:
        """Run a fixed shell command (non-destructive by default caller's responsibility)."""
        try:
            r = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=timeout)
            return {"rc": r.returncode, "stdout": r.stdout[:4000], "stderr": r.stderr[:2000]}
        except subprocess.TimeoutExpired:
            return {"rc": -1, "stdout": "", "stderr": "timeout"}

    def list_tools(self) -> list[str]:
        return sorted(self._tools.keys())


def default_tool_layer() -> ToolLayer:
    tl = ToolLayer()
    # A safe example tool: echo
    tl.register("echo", lambda text="": text)
    return tl
