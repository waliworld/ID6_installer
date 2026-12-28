"""Exercise a Python or standalone toolbox with local HTTP only."""
import io
import zipfile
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
            assert b'iDrive Toolbox' in page and b'id="dme-open"' in page
            assert "worker-src 'self'" in headers["Content-Security-Policy"]
            worker, policy = call("dme-inspector.js")
            assert policy.get_content_type() == "text/javascript" and b"self.onmessage" in worker
            assert "connect-src 'none'" in policy["Content-Security-Policy"]
            same_origin = {"Origin": origin, "Content-Type": "application/json"}
            assert b'id="backup-open"' in page
            for op in ("mynbt-check", "mynbt-change", "backup-list", "backup-check", "backup-create", "backup-export", "backup-restore"):
                call(op, b"{}", status=403)
                data, _ = call(op, b"{}", headers=same_origin)
                assert json.loads(data)["Ok"] is False, op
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
            assert catalog["Ok"] and len(catalog["Apps"]) == 16, catalog
            for mode, count in (("fullscreen", 15), ("entrynav", 12), ("mirror", 1)):
                data, _ = call("apps-catalog", json.dumps({"mode": mode}).encode(), headers=same_origin)
                variants = json.loads(data)
                assert variants["Ok"] and len(variants["Apps"]) == count, variants
            data, _ = call("bundle-info", b"{}", headers=same_origin)
            info = json.loads(data)
            assert info["Ok"] and info["Apps"] == catalog["Apps"], info
            assert len(info["Addons"]) == 4 and all(a["version"] and not a["needs_kit"]
                                                  for a in info["Addons"]), info
            assert info["Version"].encode() in page
            assert len(info["ID4Apps"]) == 10 and info["ID4Version"] == "v1.3.3"
            data, headers = call("mynbt/boost-sport/basic.png")
            assert headers.get_content_type() == "image/png" and data.startswith(b"\x89PNG")
            data, _ = call("mynbt/boost-sport/classic.zip")
            with zipfile.ZipFile(io.BytesIO(data)) as layout:
                assert layout.testzip() is None
                assert "payload/libBoostSport.so" in layout.namelist() and "source.zip" in layout.namelist()
            call("mynbt/g-force/bars.zip", status=404)
            call("mynbt/invalid.exe", status=404)
            for brand in ("BMW", "MINI", "Supra"):
                data, _ = call(f"phone/{brand}Plus.zip")
                with zipfile.ZipFile(io.BytesIO(data)) as phone:
                    assert phone.testzip() is None
                    assert "NOTICE.txt" in phone.namelist() and "LICENSE.md" in phone.namelist()
                    assert any(f.startswith(brand) and f.endswith(".apk") for f in phone.namelist())
            data, _ = call("licenses/AirPlay-receiver-source.zip")
            with zipfile.ZipFile(io.BytesIO(data)) as source:
                assert source.testzip() is None
            call("licenses/other.zip", status=404)
            call("phone/other.zip", status=404)
            call("quit", b"{}", headers=same_origin)
            assert child.wait(timeout=10) == 0
        finally:
            if child.poll() is None:
                child.kill()
    print("Toolbox launch, catalog, HTTP request guards and shutdown passed.")


if __name__ == "__main__":
    check(sys.argv[1:] or [sys.executable, "app.py"])
