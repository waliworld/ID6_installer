# PyInstaller spec for iDrive Toolbox.
#   pyinstaller packaging/toolbox.spec
# Produces one standalone executable (dist/iDrive-Toolbox[.exe]) that
# bundles Python + the UI + the whole backend + the app packages + the toolkit.
# End users need no Python. Built by build_windows.bat and by CI.
import os
import runpy

ROOT = os.path.abspath(os.path.join(SPECPATH, os.pardir))
TOOLS = os.path.join(ROOT, "tools")
TOOLKIT = os.path.join(ROOT, "third_party", "nbt-evo-toolkit")
builder = runpy.run_path(os.path.join(ROOT, "build.py"))
builder["bundle"].verify()
packaged_files = builder["packaged_files"]

# Everything the running app reads from disk, kept at the same relative paths.
datas = [(str(path), os.path.relpath(path.parent, ROOT)) for path in
         packaged_files(["source/index.html", "source/dme-inspector.js", "tools", "packages", "NOTICES.md", TOOLKIT])]

# Our backend modules are imported at runtime after sys.path is extended; list
# them so PyInstaller also freezes them as real modules (belt and suspenders -
# they're in datas too, so either path works). The nbt-evo-toolkit is run as a
# subprocess (--run-tool) against its files in datas, so it needs no import here.
hidden = ["toolbox", "enet", "hu_platform", "carplay_fsc", "ssh_gate", "addon_kit",
          "toolkit_bridge", "app_installer", "bundle", "menus", "entrynav", "snapshots", "mynbt"]

a = Analysis(
    [os.path.join(ROOT, "app.py")],
    pathex=[
        ROOT, TOOLS,
        os.path.join(TOOLS, "addons"),
        os.path.join(TOOLS, "coding"),
        os.path.join(TOOLS, "apps"),
    ],
    binaries=[],
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "pytest", "numpy", "PIL", "pandas", "matplotlib"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="iDrive-Toolbox",
    console=True,            # small status window; closing it stops the toolbox
    icon=None,
    onefile=True,
)
