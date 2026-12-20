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
from src.safety import quota as safety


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
    ch = sub.add_parser("chat")
    ch.add_argument("message")
    sub.add_parser("endpoints")
    rc = sub.add_parser("route-chat")
    rc.add_argument("message")
    args = p.parse_args()
    {"status": cmd_status, "submit": cmd_submit, "list": cmd_list,
     "recover": cmd_recover, "router": cmd_router, "tools": cmd_tools,
     "chat": cmd_chat, "endpoints": cmd_endpoints, "route-chat": cmd_route_chat}[args.cmd](args)


if __name__ == "__main__":
    main()
