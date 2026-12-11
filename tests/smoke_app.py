"""Exercise a Python or standalone toolbox with local HTTP only."""
import json
import queue
import subprocess
import sys
import threading
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener


def check(command):
    with subprocess.Popen(
        [*command, "--no-browser"], stdout=subprocess.PIPE, text=True, encoding="utf-8"
    ) as child:
        urls = queue.Queue()

        def read_url():
            for line in child.stdout:
                if line.strip().startswith("Open: "):
                    urls.put(line.strip().removeprefix("Open: "))
                    return
            urls.put(None)

        threading.Thread(target=read_url, daemon=True).start()
        try:
            base = urls.get(timeout=45)
            assert base, "Toolbox exited before announcing its URL"
            url = urlsplit(base)
            origin = f"{url.scheme}://{url.netloc}"
            http = build_opener(ProxyHandler({}))

            def call(path="", data=None, *, headers=None, status=200):
                req = Request(base + path, data=data, headers=headers or {})
                try:
                    response = http.open(req, timeout=5)
                except HTTPError as exc:
                    response = exc
                with response:
                    assert response.code == status, (path, response.code, status)
                    return response.read(), response.headers

            page, headers = call()
            assert b'data-backend="python"' in page
            assert headers["X-Frame-Options"] == "DENY"
            assert headers["Referrer-Policy"] == "no-referrer"
            same_origin = {"Origin": origin, "Content-Type": "application/json"}
            call("apps-catalog", b"{}", status=403)
            call("apps-catalog", b"{}", headers={**same_origin, "Origin": "https://example.com"}, status=403)
            call("apps-catalog", b"{}", headers={**same_origin, "Host": "example.com"}, status=403)
            call("apps-catalog", b"{}", headers={**same_origin, "Content-Type": "text/plain"}, status=415)
            call("apps-catalog", b"[]", headers=same_origin, status=400)
            call("apps-catalog", b"{" + b" " * 65536, headers=same_origin, status=413)
            with http.open(base, timeout=5) as response:
                assert response.status == 200
            try:
                http.open(origin + "/", timeout=5)
            except HTTPError as exc:
                assert exc.code == 404, exc
                exc.close()
            else:
                raise AssertionError("Toolbox served the page without its session path")
            data, _ = call("apps-catalog", b"{}", headers=same_origin)
            catalog = json.loads(data)
            assert catalog["Ok"] and len(catalog["Apps"]) >= 9, catalog
            call("quit", b"{}", headers=same_origin)
            assert child.wait(timeout=10) == 0
        finally:
            if child.poll() is None:
                child.kill()
    print("Toolbox launch, catalog, HTTP request guards and shutdown passed.")


if __name__ == "__main__":
    check(sys.argv[1:] or [sys.executable, "app.py"])
