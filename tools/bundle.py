"""Read only reviewed, digest-pinned resources from the local toolbox."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1] / "packages"
VERSION = "v0.5.0"


def manifest(root=ROOT):
    return json.loads((root / "bundle.json").read_bytes())


def read(name, root=ROOT):
    expected = manifest(root)["sha256"].get(name)
    if not expected:
        raise ValueError(f"Unlisted bundle file {name}.")
    data = (root / name).read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Bundle checksum failed for {name}. Restore the complete Toolbox download.")
    return data


def archive(name, root=ROOT):
    return ZipFile(BytesIO(read(name, root)))


def verify(root=ROOT):
    index = manifest(root)
    if len({name.casefold() for name in index["sha256"]}) != len(index["sha256"]):
        raise ValueError("Bundle contains conflicting names on case-insensitive filesystems.")
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*")
              if p.is_file() and p.name not in (".DS_Store", "Thumbs.db", "desktop.ini")}
    if actual != set(index["sha256"]) | {"bundle.json"}:
        raise ValueError("Bundle files and package index differ. Check the packages directory.")
    for name in index["sha256"]:
        read(name, root)
    return index
