"""Collect the native iDrive 4 pages without running or redistributing the Windows Manager."""
import json
from io import BytesIO
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile

# Explicit allowlist. New native apps and package layouts require review.
PAGES = {
    "boost-sport": "BoostSport", "acceleration-timer": "AccelerationTimer",
    "trip-and-fuel": "TripAndFuel", "g-force": "GForce", "engine-temperatures": "Temperatures",
    "particulate-filter": "ParticulateFilter", "tuning-health": "TuningHealth",
    "boost-and-torque": "BoostAndTorque", "fault-codes": "FaultCodes", "xdrive": "XDrive",
}
LICENSES = ("LICENSE.md", "NOTICE.md", "LICENSE-GPL-3.0.txt", "LICENSE-PolyForm-Noncommercial-1.0.0.md")


def unpack(exe, folder):
    tool = shutil.which("7zz") or shutil.which("7z") or shutil.which("7za")
    if not tool:
        raise ValueError("7-Zip is required to import the pinned myNBT release.")
    # The pinned portable EXE wraps an ordinary 7z resource archive.
    start = exe.index(b"7z\xbc\xaf\x27\x1c")
    offset, length = struct.unpack_from("<QQ", exe, start + 12)
    archive = folder / "pages.7z"
    archive.write_bytes(exe[start:start + 32 + offset + length])
    subprocess.run([tool, "x", "-bd", "-y", str(archive), "-o" + str(folder),
                    *("resources/payload/" + app + "/*" for app in PAGES)], check=True)
    return folder / "resources" / "payload"


def stage(exe, source, pin, out, archive):
    dest = out / "mynbt"
    dest.mkdir()
    catalog, previews = [], {}
    with tempfile.TemporaryDirectory() as work, ZipFile(BytesIO(source)) as src:
        if src.comment.decode() != pin["commit"]:
            raise ValueError("Unexpected myNBT source revision")
        prefix = src.namelist()[0]
        pages = unpack(exe, Path(work))
        # Ship the corresponding sources, resources, build tools and notices for
        # the individual apps. The Manager and its access code are separate.
        includes = ("platform/", "tools/build/", "tools/test/", *(f"apps/{s}/" for s in PAGES))
        sources = {}
        for entry in src.infolist():
            name = entry.filename.removeprefix(prefix)
            if not entry.is_dir() and (name.startswith(includes) or name in LICENSES):
                sources[name] = src.read(entry)
        for name in LICENSES:
            (dest / name).write_bytes(sources[name])
        for slug, plugin in PAGES.items():
            info = json.loads(sources[f"apps/{slug}/app.json"])
            styles = []
            files = {}
            for index, style in enumerate(info.get("styles", [dict(id="default", name="Original", image=info["image"])])):
                key = style["id"]
                if key not in ("default", "basic", "gauges", "bars", "classic"):
                    raise ValueError(f"Unreviewed style for {slug}")
                folder = pages / slug
                if index:
                    folder /= key
                data = {p.name: p.read_bytes() for p in folder.iterdir() if p.is_file()}
                if any(not re.fullmatch(r"[A-Za-z0-9_.-]+", name) or not raw for name, raw in data.items()):
                    raise ValueError(f"Bad file in {slug}/{key}")
                manifest = ET.fromstring(data[plugin + ".manifest"])
                if manifest.findtext("name") != plugin:
                    raise ValueError(f"Wrong page in {slug}/{key}")
                for name, raw in data.items():
                    files[f"{key}/{name}"] = raw
                image = src.read(prefix + style["image"])
                if not image.startswith(b"\x89PNG\r\n\x1a\n"):
                    raise ValueError("Invalid preview")
                previews[f"{slug}/{key}.png"] = image
                styles.append({"id": key, "name": style["name"]})
            archive(dest / (slug + ".zip"), files)
            catalog.append({"id": slug, "plugin": plugin, "name": info["name"],
                            "note": info["description"], "styles": styles})
    archive(dest / "source.zip", sources)
    archive(dest / "previews.zip", previews)
    (dest / "catalog.json").write_bytes((json.dumps(catalog, indent=2) + "\n").encode())
