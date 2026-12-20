"""Desktop launcher for the Hybrid AI automation.

Clicking the desktop shortcut runs this file with pythonw.exe:
  1. If the gateway is already running, open its dashboard.
  2. Otherwise start `pythonw src/main.py automation` detached, wait for the
     gateway to answer /health, then open the dashboard in the browser.
  3. On failure, show a native message box and write to data/launcher.log.

The launcher starts the laptop side (gateway + health monitor). It does not
start a paid resource or bypass free-tier limits; if no upstream engine is
awake, the dashboard says so and the gateway returns a clean 503.
"""
from __future__ import annotations
import json
import os
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from typing import Callable, Optional
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from config import settings  # noqa: E402

DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200


def _data_dir() -> Path:
    d = Path(settings.DATA_DIR)
    if not d.is_absolute():
        d = ROOT / d
    d.mkdir(parents=True, exist_ok=True)
    return d


def _append_log(message: str, log_path: Optional[Path] = None) -> None:
    path = Path(log_path) if log_path else _data_dir() / "launcher.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    try:
        with path.open("a", encoding="utf-8") as f:
            f.write(f"[{stamp}] {message}\n")
    except Exception:
        pass


def gateway_base(host: Optional[str] = None, port: Optional[int] = None) -> str:
    h = host or os.getenv("HGC_GATEWAY_HOST", settings.GATEWAY_HOST)
    if h in ("0.0.0.0", "::", "[::]"):
        h = "127.0.0.1"
    p = int(port if port is not None else os.getenv("HGC_GATEWAY_PORT", settings.GATEWAY_PORT))
    return f"http://{h}:{p}"


def _opener():
    # Ignore system proxies: the gateway is local.
    return build_opener(ProxyHandler({}))


def is_running(base: str, timeout: float = 1.5) -> bool:
    try:
        with _opener().open(base.rstrip("/") + "/health", timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        return getattr(r, "status", 200) == 200 and data.get("gateway") == "hgc"
    except Exception:
        return False


def pythonw_executable() -> str:
    exe = Path(sys.executable)
    candidate = exe.with_name("pythonw.exe")
    return str(candidate if candidate.is_file() else exe)


def spawn_automation(host: str, port: int, log_path: Path) -> subprocess.Popen:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log = log_path.open("ab")
    creationflags = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    try:
        proc = subprocess.Popen(
            [pythonw_executable(), "src/main.py", "automation",
             "--host", host, "--port", str(port)],
            cwd=str(ROOT),
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            close_fds=True,
            creationflags=creationflags,
        )
    finally:
        log.close()
    pid_file = _data_dir() / "automation.pid"
    try:
        pid_file.write_text(json.dumps({"pid": proc.pid, "started_at": time.time(),
                                        "host": host, "port": port}), encoding="utf-8")
    except Exception:
        pass
    return proc


def wait_until_up(base: str, proc: Optional[subprocess.Popen] = None,
                  timeout: float = 25.0, poll: float = 0.3,
                  health_fn: Callable[[str], bool] = is_running) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if health_fn(base):
            return True
        if proc is not None and proc.poll() is not None:
            return False
        time.sleep(poll)
    return False


def _message_box(text: str, title: str = "Hybrid AI") -> None:
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, text, title, 0x10)
            return
        except Exception:
            pass
    sys.stderr.write(text + "\n")


def launch(*, host: Optional[str] = None, port: Optional[int] = None,
           open_browser: bool = True,
           health_fn: Callable[[str], bool] = is_running,
           spawn_fn: Optional[Callable[[], subprocess.Popen]] = None,
           wait_fn: Callable[[str, Optional[subprocess.Popen], float], bool] = wait_until_up,
           open_fn: Callable[[str], bool] = webbrowser.open,
           timeout: float = 25.0) -> dict:
    base = gateway_base(host, port)
    h = host or os.getenv("HGC_GATEWAY_HOST", settings.GATEWAY_HOST)
    p = int(port if port is not None else os.getenv("HGC_GATEWAY_PORT", settings.GATEWAY_PORT))
    log_path = _data_dir() / "automation.log"

    if health_fn(base):
        _append_log(f"already running at {base}; opening dashboard")
        if open_browser:
            open_fn(base + "/")
        return {"ok": True, "started": False, "base": base, "reason": "already running"}

    _append_log(f"starting automation on {base}")
    try:
        proc = spawn_fn() if spawn_fn else spawn_automation(h, p, log_path)
    except Exception as e:
        _append_log(f"spawn failed: {type(e).__name__}: {e}")
        return {"ok": False, "started": False, "base": base,
                "reason": f"spawn failed: {type(e).__name__}"}

    if wait_fn(base, proc, timeout):
        _append_log(f"automation is up at {base}")
        if open_browser:
            open_fn(base + "/")
        return {"ok": True, "started": True, "base": base, "reason": "started"}

    _append_log(f"automation did not answer at {base} within {timeout}s")
    return {"ok": False, "started": False, "base": base,
            "reason": "gateway did not answer in time"}


def main() -> int:
    result = launch()
    if not result["ok"]:
        _message_box(
            "Hybrid AI could not start.\n\n"
            f"Reason: {result['reason']}\n"
            f"Log: {_data_dir() / 'automation.log'}\n\n"
            "If port 8787 is already used by another app, set HGC_GATEWAY_PORT."
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
