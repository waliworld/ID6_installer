#!/usr/bin/env python3
"""
iDrive Toolbox - the app.

Run this and it opens the toolbox in your browser. No Go, no build step, no
command line needed once packaged. Everything runs locally on this computer.

    python app.py                 # opens the toolbox
    python app.py --no-browser    # just print the URL
    python app.py --port 8730      # fixed port

When frozen with PyInstaller (the double-click .exe/.app), data files live next
to the bundle; otherwise next to this script.
"""
from __future__ import annotations
import argparse
import json
import secrets
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def base_dir() -> Path:
    if getattr(sys, "frozen", False):           # PyInstaller onefile/onedir
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent


BASE = base_dir()
TOOLS = BASE / "tools"
INDEX = BASE / "source" / "index.html"
INSPECTOR = BASE / "source" / "dme-inspector.js"

# Make the backend importable and load its op table in-process.
sys.path.insert(0, str(TOOLS))
for sub in ("addons", "coding", "apps"):
    sys.path.insert(0, str(TOOLS / sub))
import bundle
import mynbt
import toolbox  # noqa: E402  (the shared OPS live here)

MAX_REQUEST_BYTES = 64 * 1024


class LocalServer(ThreadingHTTPServer):
    def __init__(self, port):
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = f"http://{self.host}"
        self.prefix = f"/{secrets.token_hex(24)}/"
        self.operations = threading.Lock()
        self.closing = threading.Event()


class Handler(BaseHTTPRequestHandler):
    server_version = "iDrive-Toolbox"
    timeout = 6

    def log_message(self, *_a):           # keep the console quiet
        pass

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        if ctype.startswith("text/javascript"):
            # The inspector worker may read File objects, but cannot use the network.
            self.send_header("Content-Security-Policy", "default-src 'none'; connect-src 'none'")
        else:
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; script-src 'unsafe-inline'; worker-src 'self'; img-src 'self'; "
                "style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; "
                "frame-ancestors 'none'; form-action 'none'",
            )
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        if self.headers.get("Host") != self.server.host:
            self._reply(403, "Invalid host.")
        elif self.path == self.server.prefix:
            try:
                page = INDEX.read_bytes().replace(b'<html lang="en">', b'<html lang="en" data-backend="python">')
                self._send(200, page, "text/html; charset=utf-8")
            except OSError:
                self._send(500, b"index.html not found next to the app", "text/plain")
        elif self.path == self.server.prefix + "dme-inspector.js":
            try:
                self._send(200, INSPECTOR.read_bytes(), "text/javascript; charset=utf-8")
            except OSError:
                self._reply(500, "The local DME file inspector is missing.")
        elif self.path.startswith(self.server.prefix + "mynbt/"):
            try:
                data, kind = mynbt.resource(self.path.removeprefix(self.server.prefix))
            except (KeyError, OSError, ValueError):
                self._reply(404, "Unavailable myNBT resource. Verify the Toolbox bundle.")
            else:
                self._send(200, data, kind)
        elif self.path == self.server.prefix + "licenses/AirPlay-receiver-source.zip":
            try:
                data = bundle.read("licenses/airplay/AirPlay-receiver-source.zip")
                self._send(200, data, "application/zip")
            except (KeyError, OSError, ValueError):
                self._reply(500, "Receiver source failed verification.")
        elif self.path in {self.server.prefix + "phone/" + brand + "Plus.zip"
                           for brand in ("BMW", "MINI", "Supra")}:
            try:
                data = bundle.read(self.path.removeprefix(self.server.prefix))
                self._send(200, data, "application/zip")
            except (KeyError, OSError, ValueError):
                self._reply(500, "The bundled companion failed verification.")
        else:
            self._reply(404, "Not found.")

    def _reply(self, code, message):
        self._send(code, json.dumps({"Ok": False, "Result": message}).encode(), "application/json")

    def do_POST(self):
        if (self.headers.get("Host") != self.server.host
                or self.headers.get("Origin") != self.server.origin):
            self._reply(403, "Invalid local app request.")
            return
        if not self.path.startswith(self.server.prefix):
            self._reply(404, "Not found.")
            return
        op = self.path.removeprefix(self.server.prefix)
        fn = toolbox.OPS.get(op)
        if fn is None:
            self._reply(404, "Unknown operation.")
            return
        if self.headers.get_content_type() != "application/json":
            self._reply(415, "Expected application/json.")
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
            if length <= 0 or len(self.headers.get_all("Content-Length", [])) != 1 or self.headers.get("Transfer-Encoding"):
                raise ValueError
        except ValueError:
            self._reply(400, "Invalid Content-Length.")
            return
        if length > MAX_REQUEST_BYTES:
            self._reply(413, "Request too large.")
            return
        try:
            raw = self.rfile.read(length)
            body = json.loads(raw)
            if len(raw) != length or not isinstance(body, dict):
                raise ValueError
        except (ValueError, RecursionError):
            self._reply(400, "Expected a JSON object.")
            return
        except TimeoutError:
            self._reply(408, "Request timed out.")
            return
        if not self.server.operations.acquire(blocking=False):
            self._reply(409, "Another operation is running.")
            return
        try:
            if self.server.closing.is_set():
                self._reply(409, "Toolbox is closing.")
                return
            if op == "quit":
                self.server.closing.set()
            response = fn(body)
            if op == "backup-export" and response.get("Ok"):
                self._send(200, response["Archive"], "application/zip")
                return
            result = json.dumps(response).encode()
        except Exception as e:  # operation errors are reported to the wizard
            self._reply(200, f"Backend error: {e}")
        else:
            self._send(200, result, "application/json")
        finally:
            self.server.operations.release()


def main() -> int:
    ap = argparse.ArgumentParser(description="iDrive Toolbox")
    ap.add_argument("--port", type=int, default=0, help="fixed port (default: auto)")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()

    if not INDEX.exists():
        print(f"ERROR: cannot find the interface at {INDEX}. Keep the app together with its "
              "source/ and tools/ folders.", file=sys.stderr)
        return 1

    try:
        httpd = LocalServer(args.port)
    except (OSError, OverflowError) as e:
        print(f"Could not start the toolbox: {e}", file=sys.stderr)
        return 1
    with httpd:
        url = httpd.origin + httpd.prefix
        print("iDrive Toolbox is running.")
        print(f"  Open: {url}", flush=True)
        print("  Close this window (or press Ctrl+C) to stop.", flush=True)
        server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        server_thread.start()
        if not args.no_browser:
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        try:
            httpd.closing.wait()
        except KeyboardInterrupt:
            pass
        httpd.shutdown()
        # Finish sending the quit response before the daemon request thread exits.
        if httpd.closing.is_set():
            with httpd.operations:
                pass
    return 0


def _run_tool() -> int:
    """Frozen self-reinvocation: `app --run-tool path|module <target> [args]`.
    Lets the packaged binary stand in for a python interpreter when the backend
    shells out to a bundled script/module."""
    import os
    import runpy
    kind, target, rest = sys.argv[2], sys.argv[3], sys.argv[4:]
    for p in os.environ.get("PYTHONPATH", "").split(os.pathsep):
        if p and p not in sys.path:
            sys.path.insert(0, p)
    sys.argv = [target] + rest
    if kind == "module":
        runpy.run_module(target, run_name="__main__", alter_sys=True)
    else:
        runpy.run_path(target, run_name="__main__")
    return 0


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "--run-tool":
        sys.exit(_run_tool())
    sys.exit(main())
