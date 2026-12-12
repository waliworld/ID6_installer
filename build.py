#!/usr/bin/env python3
"""
build.py - produce distributables of the NBT Evo Toolbox.

    python build.py portable     # a zip that runs with Python (no build tools)
    python build.py exe          # a standalone .exe/.app (needs PyInstaller)
    python build.py all

'portable' works anywhere and is what dist/ ships. 'exe' needs PyInstaller and
runs on the target OS (build the Windows .exe on Windows, the Mac app on macOS);
CI (.github/workflows/release.yml) does this automatically on a version tag.
"""
from __future__ import annotations
import argparse
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
import bundle

VERSION = bundle.VERSION
DIST = ROOT / "dist"

# What the running app needs on disk (the Go sources are not used by app.py).
INCLUDE = [
    "app.py", "source/index.html", "source/docs/COMPATIBILITY.md", "tools", "packages", "third_party",
    "Start Toolbox (Windows).bat", "Start Toolbox (Mac).command",
    "HOW_TO_RUN.md", "README.md", "NOTICES.md", "Quick Start.md", "docs",
]
PRUNE_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini", ".git", ".venv", "__pycache__", "go.mod", "go.sum", "fsc-keys", "owner_key.json"}
PRUNE_SUFFIXES = {".go", ".pyc", ".fsc", ".pem", ".key"}


def packaged_files(entries):
    for entry in entries:
        src = ROOT / entry
        if src.is_symlink():
            raise FileNotFoundError(f"Package input must be a local file or directory: {src}")
        if src.is_dir():
            for directory, dirs, files in os.walk(src):
                folder = Path(directory)
                dirs[:] = sorted(name for name in dirs
                                 if name not in PRUNE_NAMES and not (folder / name).is_symlink())
                for name in sorted(files):
                    path = folder / name
                    if name not in PRUNE_NAMES and path.suffix.lower() not in PRUNE_SUFFIXES and not path.is_symlink():
                        yield path
        else:
            if not src.is_file():
                raise FileNotFoundError(f"Missing required package input: {src}")
            yield src


def portable() -> Path:
    bundle.verify()
    DIST.mkdir(exist_ok=True)
    out = DIST / f"TBW-NBT-Toolbox-{VERSION}-portable.zip"
    with tempfile.TemporaryDirectory(dir=DIST) as tmp:
        work = Path(tmp)
        prefix = Path(f"TBW-NBT-Toolbox-{VERSION}")
        pending = work / out.name
        with zipfile.ZipFile(pending, "w", zipfile.ZIP_DEFLATED) as z:
            for f in packaged_files(INCLUDE):
                z.write(f, prefix / f.relative_to(ROOT))
        pending.replace(out)
    print(f"portable: {out} ({out.stat().st_size} bytes)")
    return out


def exe() -> int:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("PyInstaller is not installed. Run: python -m pip install pyinstaller",
              file=sys.stderr)
        return 2
    rc = subprocess.call([sys.executable, "-m", "PyInstaller", "--noconfirm",
                          str(ROOT / "packaging" / "toolbox.spec")], cwd=str(ROOT))
    if rc == 0:
        built = ROOT / "dist" / ("TunedByWali-NBT-Toolbox.exe" if os.name == "nt"
                                 else "TunedByWali-NBT-Toolbox")
        print(f"exe: {built}")
    return rc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("target", choices=("portable", "exe", "all"), nargs="?", default="portable")
    what = parser.parse_args().target
    if what in ("portable", "all"):
        portable()
    if what in ("exe", "all"):
        sys.exit(exe())
