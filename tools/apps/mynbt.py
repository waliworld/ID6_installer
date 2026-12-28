"""Original NBT (iDrive 4) resources. Never pass these to the Evo or EntryNav installers."""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from ipaddress import IPv4Address
import json
from pathlib import Path
import re
import secrets
import shlex
import struct
import tempfile
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED

import addon_kit as ak
import bundle

PLUGINS = "/var/opt/hmi/data/rw/Plugins"
STORAGE = "/var/opt/hmi/data/rw/ToolboxID4"
FRAMEWORKS = ("libAppFramework.A.so", "libCoreFramework.A.so")
# Only these pages need neither a vehicle-specific channel table nor vehicle controls.
DIRECT = {"boost-sport": "BoostSport", "acceleration-timer": "AccelerationTimer",
          "trip-and-fuel": "TripAndFuel"}
STYLES = {"basic", "gauges", "bars", "classic", "default"}
CREDIT = "Based on myNBT-iD4-Apps by Kamil Bugla (Kammelleon), https://github.com/Kammelleon"


def catalog():
    rows = json.loads(bundle.read("mynbt/catalog.json"))
    for app in rows:
        if (not re.fullmatch(r"[a-z-]+", app["id"]) or not re.fullmatch(r"[A-Za-z]+", app["plugin"])
                or not app["styles"] or any(s["id"] not in STYLES for s in app["styles"])):
            raise ValueError("Invalid iDrive 4 catalog.")
        app["direct"] = DIRECT.get(app["id"]) == app["plugin"]
    return rows


def select(slug, style):
    for app in catalog():
        if app["id"] == slug and any(item["id"] == style for item in app["styles"]):
            return app
    raise ValueError("Select a bundled myNBT app and one of its available styles.")


def payload(app, style):
    prefix = style + "/"
    plugin = app["plugin"]
    with bundle.archive("mynbt/" + app["id"] + ".zip") as z:
        names = [n for n in z.namelist() if n.startswith(prefix)]
        files = {n[len(prefix):]: z.read(n) for n in names}
    required = {plugin + ".manifest", plugin + ".xml", "lib" + plugin + ".so", "symbols.txt",
                plugin + "_ALL_Texts.zip", plugin + "_ALL_Images.zip", "nbt_log"}
    if app["id"] == "boost-sport":
        required.add("scales.cfg")
    if app["id"] == "trip-and-fuel":
        required.add("nbt_trip")
    if (len(files) != len(names) or not required <= files.keys() or app["direct"] and files.keys() != required
            or any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", n) or not raw for n, raw in files.items())):
        raise ValueError("Unexpected myNBT package contents.")
    manifest = ET.fromstring(files[plugin + ".manifest"])
    connector = manifest.findtext("config/dependencies/pluginAppConnector/id", "")
    if manifest.findtext("name") != plugin or not connector.isdecimal():
        raise ValueError("Wrong myNBT page identity.")
    return files, connector


def resource(path):
    """Only session-local URLs constructed from the reviewed catalog can be read."""
    if path == "mynbt/source.zip":
        return bundle.read(path), "application/zip"
    match = re.fullmatch(r"mynbt/([a-z-]+)/([a-z]+)\.(png|zip)", path)
    if not match:
        raise ValueError("Unknown iDrive 4 resource.")
    slug, style, kind = match.groups()
    app = select(slug, style)
    if kind == "png":
        with bundle.archive("mynbt/previews.zip") as z:
            return z.read(slug + "/" + style + ".png"), "image/png"
    files, _ = payload(app, style)
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr("payload/" + name, data)
        for name in ("LICENSE.md", "NOTICE.md", "LICENSE-GPL-3.0.txt", "LICENSE-PolyForm-Noncommercial-1.0.0.md",
                     "source.zip"):
            z.writestr(name, bundle.read("mynbt/" + name))
        z.writestr("SHA256SUMS", "".join(sha256(data).hexdigest() + "  payload/" + name + "\n"
                                       for name, data in sorted(files.items())))
        z.writestr("README.txt", f"{CREDIT}\nhttps://github.com/Kammelleon/myNBT-iD4-Apps\n"
                   f"{bundle.manifest()['releases']['mynbt']} / {app['name']} / {style}\n"
                   "For noncommercial review on original NBT only. Raw release files, no car-specific settings.\n"
                   "This archive is neither an installer nor a backup. Do not copy it to a head unit.\n"
                   "See NOTICE.md and the corresponding page sources in source.zip.\n")
    return output.getvalue(), "application/zip"


def original(head, key, firmware):
    """A label or user-selected tab is never sufficient to select this target."""
    if re.search(r"evo|entry|\bcic\b|ID[56]", firmware, re.I):
        return False
    cmd = ('test "$(uname -s)" = QNX && case "$(uname -m)" in x86|x86pc) true;; *) false;; esac && '
           'case "$(uname -r)" in 6.5|6.5.*) true;; *) false;; esac && '
           f'test -d {PLUGINS} && test ! -L {PLUGINS} && test ! -d /opt/hmi/ID5 && '
           + " && ".join(f"test -f /opt/hmi/lib/{name}" for name in FRAMEWORKS)
           + " && echo original-nbt")
    rc, out, _ = ak._ssh(head, key, cmd)
    return rc == 0 and out == "original-nbt"


def symbols(data):
    """Read the public ELF32 dynamic symbol table for the QNX page ABI check."""
    error = ValueError("Expected a complete 32-bit x86 NBT shared library.")
    if len(data) < 52 or data[:7] != b"\x7fELF\1\1\1" or struct.unpack_from("<HH", data, 16) != (3, 3):
        raise error
    offset, = struct.unpack_from("<I", data, 32)
    width, count = struct.unpack_from("<HH", data, 46)
    if not offset or width != 40 or offset + count * width > len(data):
        raise error
    sections = [struct.unpack_from("<10I", data, offset + i * width) for i in range(count)]
    tables = [s for s in sections if s[1] == 11]
    if len(tables) != 1:
        raise error
    table = tables[0]
    start, size, link = table[4:7]
    if table[9] != 16 or size % 16 or start + size > len(data) or link >= count:
        raise error
    strings = sections[link]
    if strings[1] != 3 or sum(strings[4:6]) > len(data):
        raise error
    names = data[strings[4]:sum(strings[4:6])]
    imports, exports = set(), set()
    for pos in range(start, start + size, 16):
        name, _, _, info, flags, section = struct.unpack_from("<IIIBBH", data, pos)
        if not name or info >> 4 not in (1, 2):
            continue
        end = names.find(b"\0", name)
        if end <= name or section == 0xffff:
            raise error
        symbol = names[name:end].decode("ascii")
        if section == 0:
            imports.add(symbol)
        elif flags & 3 in (0, 3):
            exports.add(symbol)
    return imports, exports


def requirements(plugin, files):
    imports, exports = symbols(files["lib" + plugin + ".so"])
    pairs = [line.split() for line in files["symbols.txt"].decode("ascii").splitlines()]
    if (any(len(p) != 2 or p[0] not in (*FRAMEWORKS, "libc.so.3", "libcpp-ne.so.4") for p in pairs)
            or {p[1] for p in pairs} != imports or len(pairs) != len(imports) or "pluginAppInfo" not in exports):
        raise ValueError("The myNBT release library and its import list disagree.")
    return {name for library, name in pairs if library in FRAMEWORKS}


def _read(head, key, path, limit):
    # QNX 6.5 has dd and cksum, but often lacks base64 and sha256sum.
    # Bound the transfer, check its complete length and never store framework files.
    quoted = shlex.quote(path)
    rc, out, _ = ak._ssh(head, key, f"test -f {quoted} && cksum < {quoted}")
    parts = out.split()
    if rc or len(parts) != 2 or not parts[1].isdecimal() or not 0 < int(parts[1]) <= limit:
        raise ValueError(f"Cannot verify size of {Path(path).name}.")
    size = int(parts[1])
    rc, data, _ = ak._ssh(head, key, f"dd if={quoted} bs=32768 count={size // 32768 + 1}",
                         timeout=120, binary=True)
    if rc or len(data) != size:
        raise ValueError(f"Incomplete transfer of {Path(path).name}.")
    return data


def _run(head, key, command, failure):
    rc, out, _ = ak._ssh(head, key, command)
    if rc:
        raise ValueError(failure)
    return out


def _inventory(head, key, plugin, connector):
    live = PLUGINS + "/" + plugin
    receipt = STORAGE + "/" + plugin + ".receipt"
    # Separate the directory status from the manifests so an empty or broken
    # install is never mistaken for a vacant slot.
    out = _run(head, key, f"""
test ! -L {STORAGE} && test ! -L {live} && test ! -L {receipt} || exit 1
if test -e {live}; then test -d {live} || exit 1; echo present; else echo empty; fi
if test -e {receipt}; then test -f {receipt} && cat {receipt} || exit 1; else echo -; fi
for f in {PLUGINS}/*/*.manifest; do
    test -f "$f" || continue
    test ! -L "$f" || exit 1
    echo TOOLBOX-PAGE
    cat "$f" || exit 1
    echo
done
""", "Cannot check iDrive 4 plugin directories.")
    status, *manifests = out.split("TOOLBOX-PAGE")
    lines = status.strip().splitlines()
    if len(lines) != 2 or lines[0] not in ("present", "empty"):
        raise ValueError("Unexpected myNBT inventory.")
    for raw in manifests:
        node = ET.fromstring(raw.strip())
        name = node.findtext("name")
        if node.findtext("config/dependencies/pluginAppConnector/id") == connector and name != plugin:
            raise ValueError(f"Connector {connector} is already used by {name}.")
        if name == plugin and lines[0] == "empty":
            raise ValueError(f"{plugin} is already registered in another directory.")
    return lines


def _same(head, key, directory, files):
    for name, data in files.items():
        path = directory + "/" + name
        executable = name.startswith("nbt_") or name.endswith(".so")
        _run(head, key, f"test ! -L {path}" + (f" && test -x {path}" if executable else ""),
             f"Unexpected file or permissions for {name}.")
        if _read(head, key, path, len(data)) != data:
            raise ValueError(f"{name} differs from the bundled release.")


def _check(head, key, app, style, units, files, connector):
    platform, firmware = ak._hu_platform(head, key)
    if platform != "unknown" or not original(head, key, firmware):
        raise ValueError("Original NBT iDrive 4 on QNX 6.5 x86 required. Identify the head unit again.")
    plugin = app["plugin"]
    required = requirements(plugin, files)
    signature = sha256(json.dumps([head, key, firmware, plugin, style, units, connector]).encode())
    for name, raw in sorted(files.items()):
        signature.update(name.encode() + sha256(raw).digest())
    for library in FRAMEWORKS:
        data = _read(head, key, "/opt/hmi/lib/" + library, 64 * 1024 * 1024)
        required -= symbols(data)[1]
        signature.update(sha256(data).digest())
    if required:
        raise ValueError("The installed iDrive 4 frameworks lack required page functions.")
    state, receipt = _inventory(head, key, plugin, connector)
    if state == "present":
        _same(head, key, PLUGINS + "/" + plugin, _page_files(files))
        operation = "remove" if receipt == style and app["direct"] else None
        note = "Installed files match this layout." + ("" if operation else " This copy is outside Toolbox management.")
    elif receipt != "-":
        raise ValueError("A previous myNBT operation needs inspection. No changes made.")
    else:
        operation = "install" if app["direct"] else None
        note = "Page absent. Framework functions and connector checked."
    if operation:
        _run(head, key, f"test -w {PLUGINS} && test ! -e {STORAGE}/.lock && test ! -L {STORAGE}/.lock",
             "Check the plugin directory and installation lock before continuing.")
    signature.update(str(operation).encode())
    return {"Ok": True, "Result": note, "Operation": operation, "Check": signature.hexdigest()}


def _page_files(files):
    # symbols.txt is host-side compatibility metadata.
    return {name: data for name, data in files.items() if name != "symbols.txt"}


def _change(head, key, app, style, units, files, connector, operation):
    plugin = app["plugin"]
    live = PLUGINS + "/" + plugin
    lock = STORAGE + "/.lock"
    stage = lock + "/" + plugin
    receipt = STORAGE + "/" + plugin + ".receipt"
    # Only the owner of a newly created lock can stage files or clean up.
    _run(head, key, f"umask 077 && test ! -L {STORAGE} && mkdir -p {STORAGE} && mkdir {lock}",
         "Cannot acquire the iDrive 4 installation lock.")
    try:
        if operation == "remove":
            saved = STORAGE + "/removed-" + secrets.token_hex(10)
            _same(head, key, live, files)
            _run(head, key,
                 f'test ! -L {live} && test ! -L {receipt} && test "$(cat {receipt})" = {style} && '
                 f"umask 077 && mkdir {saved} && mv {live} {saved}/ && mv {receipt} {saved}/ && test ! -e {live}",
                 f"Removal interrupted. Inspect {saved} and the live directory before restarting.")
            try:
                _same(head, key, saved + "/" + plugin, files)
            except ValueError as exc:
                raise ValueError(f"Could not verify removed files. Inspect {saved} before restarting.") from exc
            return {"Ok": True, "Result": f"Removed {app['name']}. Original files retained at {saved}. "
                    "Restart iDrive while parked. These files are for manual recovery.", "Backup": saved}

        files = {**files, "style": (style + "\n").encode(), "units": (units + "\n").encode(), "armed": b"1\n"}
        _run(head, key, f"mkdir {stage} && chmod 0755 {stage}", "Cannot stage the selected dashboard.")
        with tempfile.TemporaryDirectory() as folder:
            for name, raw in files.items():
                local = Path(folder) / name
                local.write_bytes(raw)
                if ak._put(head, key, local, stage + "/" + name):
                    raise ValueError(f"Could not stage {name}. Installation stopped before publication.")
        modes = ["chmod " + ("0755" if n.startswith("nbt_") or n.endswith(".so") else "0644")
                 + " " + stage + "/" + n for n in files]
        _run(head, key, " && ".join(modes), "Could not set myNBT page permissions.")
        _same(head, key, stage, files)
        if _inventory(head, key, plugin, connector) != ["empty", "-"]:
            raise ValueError("The installation changed during upload. No page published.")
        # Install a complete page in one move. Never merge into an existing page.
        _run(head, key, f"test ! -e {live} && test ! -L {live} && test ! -e {receipt} && test ! -L {receipt} && "
             f"(set -C; echo {style} > {receipt}) && mv {stage} {live} && test -f {live}/armed",
             f"Publication not confirmed. Inspect {live} and {receipt} before restarting.")
        try:
            _same(head, key, live, files)
        except ValueError as exc:
            held = STORAGE + "/incomplete-" + secrets.token_hex(10)
            _run(head, key, f"umask 077 && mkdir {held} && test ! -L {live} && mv {live} {held}/ && mv {receipt} {held}/",
                 f"Verification and rollback incomplete. Inspect {live} and {held} before restarting.")
            raise ValueError(f"Readback failed. Removed the new page and retained it at {held}.") from exc
        return {"Ok": True, "Result": f"Installed {app['name']}. Restart iDrive while parked. "
                "After first startup keep the unit powered for at least two minutes."}
    finally:
        # Original QNX images do not provide rmdir. Never clean a pre-existing lock.
        _run(head, key, f"test -d {lock} && test ! -L {lock} && rm -R {lock}",
             f"Check the installation outcome and lock at {lock} before retrying.")


def action(body, change=False):
    try:
        app = select(body.get("app"), body.get("style"))
        style = body["style"]
        head, key = body.get("Head"), body.get("Key")
        if not head or body.get("platform") != "nbt_id4":
            raise ValueError("Identify an original NBT first.")
        if not isinstance(head, str) or (key is not None and not isinstance(key, str)):
            raise ValueError("Check the SSH address and key path.")
        address = IPv4Address(head)
        if not address.is_private or address.is_loopback or address.is_multicast or address.is_unspecified or address.is_reserved:
            raise ValueError("Select the original NBT on the local ENET connection.")
        units = body.get("units", "automatic")
        if units not in ("automatic", "metric", "imperial"):
            raise ValueError("Choose a supported units setting.")
        if change:
            if not app["direct"] or body.get("operation") not in ("install", "remove"):
                raise ValueError("This page is available for inspection and export only.")
            if body.get("parked") is not True or body.get("confirmed") is not True or body.get("remoteHmi") is not True:
                raise ValueError("Confirm original NBT, parking and REMOTE_HMI first.")
        files, connector = payload(app, style)
        check = _check(head, key, app, style, units, files, connector)
        if not change:
            return check
        if body.get("Check") != check["Check"] or body["operation"] != check["Operation"]:
            raise ValueError("Target or selection changed. Run the page check again.")
        return _change(head, key, app, style, units, _page_files(files), connector, body["operation"])
    except (ValueError, KeyError, OSError, BadZipFile, ET.ParseError) as exc:
        return {"Ok": False, "Result": str(exc)}
