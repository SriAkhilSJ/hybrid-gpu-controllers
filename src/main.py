"""CLI entry point."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import settings
from src.state import store
from src.controller.job_queue import JobQueue
from src.controller.controller import Controller
from src.router.cloud_router import CloudRouter
from src.adapter.colibri import ColibriAdapter
from src.mcp.tool_layer import default_tool_layer
from src.mcp.bridge import StdioMcpClient, McpBridgeError
from src.safety import quota as safety
from src.gateway.server import GatewayApp, make_server
from src.automation import supervisor


def cmd_status(args):
    store.init_db()
    print("DB:", settings.DB_PATH)
    print("OpenAI base:", settings.OPENAI_BASE_URL)
    print("Fixed model:", settings.FIXED_MODEL)
    print("Tasks:", len(store.list_tasks()))
    a = ColibriAdapter()
    print("Adapter health:", a.health())
    a.close()


def cmd_submit(args):
    ctrl = Controller()
    t = ctrl.submit(args.description)
    print(json.dumps(t, indent=2, default=str))


def cmd_list(args):
    store.init_db()
    for t in store.list_tasks():
        print(f"{t['id']}  {t['status']:12}  retries={t['retry_count']}/{t['max_retries']}  {t['description'][:60]}")


def cmd_recover(args):
    ctrl = Controller()
    r = ctrl.recover()
    print("recovered:", len(r))


def cmd_router(args):
    cr = CloudRouter()
    print(json.dumps(cr.monitor(), indent=2, default=str))


def cmd_tools(args):
    tl = default_tool_layer()
    print(tl.list_tools())


def cmd_mcp_list(args):
    client = StdioMcpClient(call_timeout=args.timeout)
    with client:
        tools = client.tools
    if args.json:
        print(json.dumps(tools, indent=2, ensure_ascii=False))
        return
    if not tools:
        print("(no tools exposed by MCP server)")
        return
    for t in tools:
        schema = t.get("input_schema") or {}
        props = schema.get("properties") or {}
        required = set(schema.get("required") or [])
        params = ", ".join(f"{k}{'*' if k in required else ''}" for k in props)
        desc = (t.get("description") or "").strip().splitlines()
        first = desc[0][:110] if desc else ""
        print(f"{t['name']}({params})")
        if first:
            print(f"    {first}")


def cmd_mcp_call(args):
    try:
        arguments = json.loads(args.args) if args.args else {}
    except json.JSONDecodeError as e:
        raise SystemExit(f"--args is not valid JSON: {e}")
    if not isinstance(arguments, dict):
        raise SystemExit("--args must be a JSON object, e.g. '{\"loc\": [100, 200]}'")
    client = StdioMcpClient(call_timeout=args.timeout)
    with client:
        result = client.call_tool(args.tool, arguments, timeout=args.timeout)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if not result.get("ok"):
        raise SystemExit(1)


def cmd_chat(args):
    a = ColibriAdapter()
    print("endpoint:", a.base_url, "| model:", a.model)
    try:
        out = a.chat([{"role": "user", "content": args.message}])
        msg = out.get("choices", [{}])[0].get("message", {}).get("content")
        print("reply:", msg)
        print("usage:", out.get("usage"))
    finally:
        a.close()


def cmd_endpoints(args):
    cr = CloudRouter()
    print(json.dumps(cr.probe_endpoints(), indent=2, default=str))


def cmd_route_chat(args):
    cr = CloudRouter()
    res = cr.route_chat([{"role": "user", "content": args.message}])
    print(json.dumps(res, indent=2, default=str))


def cmd_health(args):
    status = supervisor.check_endpoints()
    supervisor.write_status(status)
    print(json.dumps(status, indent=2, default=str))


def _serve(server, banner: str):
    host, port = server.server_address[:2]
    print(banner.format(host=host, port=port), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopping...", flush=True)
    finally:
        server.server_close()


def cmd_gateway(args):
    app = GatewayApp()
    print("fixed model:", app.model, flush=True)
    server = make_server(app, host=args.host, port=args.port)
    _serve(server, "OpenAI-compatible gateway: http://{host}:{port}/v1")


def cmd_automation(args):
    monitor = supervisor.HealthMonitor(interval=args.interval)
    app = GatewayApp(last_status_fn=lambda: monitor.latest)
    server = make_server(app, host=args.host, port=args.port)
    monitor.start()
    try:
        _serve(server, "Automation running. Gateway: http://{host}:{port}/v1 | model: " + app.model)
    finally:
        monitor.stop()


def main():
    p = argparse.ArgumentParser(prog="hgc")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    s = sub.add_parser("submit")
    s.add_argument("description")
    sub.add_parser("list")
    sub.add_parser("recover")
    sub.add_parser("router")
    sub.add_parser("tools")
    ml = sub.add_parser("mcp-list")
    ml.add_argument("--json", action="store_true")
    ml.add_argument("--timeout", type=float, default=None)
    mc = sub.add_parser("mcp-call")
    mc.add_argument("tool")
    mc.add_argument("--args", default="{}")
    mc.add_argument("--timeout", type=float, default=None)
    ch = sub.add_parser("chat")
    ch.add_argument("message")
    sub.add_parser("endpoints")
    sub.add_parser("health")
    rc = sub.add_parser("route-chat")
    rc.add_argument("message")
    gw = sub.add_parser("gateway")
    gw.add_argument("--host", default=None)
    gw.add_argument("--port", type=int, default=None)
    au = sub.add_parser("automation")
    au.add_argument("--host", default=None)
    au.add_argument("--port", type=int, default=None)
    au.add_argument("--interval", type=int, default=None)
    args = p.parse_args()
    {"status": cmd_status, "submit": cmd_submit, "list": cmd_list,
     "recover": cmd_recover, "router": cmd_router, "tools": cmd_tools,
     "mcp-list": cmd_mcp_list, "mcp-call": cmd_mcp_call,
     "chat": cmd_chat, "endpoints": cmd_endpoints, "route-chat": cmd_route_chat,
     "health": cmd_health, "gateway": cmd_gateway,
     "automation": cmd_automation}[args.cmd](args)


if __name__ == "__main__":
    main()
