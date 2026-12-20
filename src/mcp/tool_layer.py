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

    def attach_mcp(self, client, prefix: str = "mcp", include=None, exclude=None) -> list[str]:
        """Register every tool exposed by an MCP client (e.g. Windows-MCP).

        Each registered callable is named ``<prefix>__<tool>`` and takes the MCP
        tool's arguments as keyword arguments, returning the normalized result
        dict from ``client.call_tool``.
        """
        registered: list[str] = []
        include_set = set(include) if include is not None else None
        exclude_set = set(exclude or ())
        for tool in client.tools:
            if isinstance(tool, dict):
                tname = tool.get("name", "")
            else:
                tname = getattr(tool, "name", "")
            if not tname or tname in exclude_set:
                continue
            if include_set is not None and tname not in include_set:
                continue
            local = f"{prefix}__{tname}"

            def _call(_mcp_tool=tname, **kwargs):
                return client.call_tool(_mcp_tool, kwargs)

            _call.__name__ = local
            _call.__doc__ = (tool.get("description") if isinstance(tool, dict)
                             else getattr(tool, "description", "")) or f"MCP tool {tname}"
            self.register(local, _call)
            registered.append(local)
        return registered


def default_tool_layer() -> ToolLayer:
    tl = ToolLayer()
    # A safe example tool: echo
    tl.register("echo", lambda text="": text)
    return tl
