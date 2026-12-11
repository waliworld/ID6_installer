#!/usr/bin/env python3
"""
app_installer.py - the single ID6Apps installer for the TBW toolbox.

One installer for every app, taken straight from the packages vendored in this
repo (packages/*.zip) - nothing to download or stage. Covers what the upstream
desktop installer does:

  * app catalog discovered from the packages (9 apps today, new ones auto-appear)
  * firmware profile matching (framework SHA-256 pairs, COMPATIBILITY.md)
  * display-aware layout generation for 800x480, 960x480, 1280x480, 1440x540,
    1920x720 and validated custom sizes (layout logic ported from display.go)
  * select any subset to INSTALL or UNINSTALL
  * on-device backup, upload verified by hash read-back, and a parked restart

Safety: reuses the toolbox's platform guard (an NBT Evo package can't land on an
EntryNav2) and refuses unless the ID5 Plugins directory is writable.
"""
from __future__ import annotations
import hashlib
import json
import re
import secrets
import shlex
import stat
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PACKAGES = REPO / "packages"
PLUGINS = "/var/opt/hmi/data/ID5/Plugins"
BACKUPS = PLUGINS.rsplit("/", 1)[0] + "/PluginBackups"

sys.path.insert(0, str(HERE.parent / "addons"))
import addon_kit as ak  # shared ssh/put/platform helpers - one implementation

# ---- firmware profiles: installer-eligible pairs (source/docs/COMPATIBILITY.md)
PROFILES = {
    "N18032I": ("93f4c7ab7e59c0adf7923b9b491de06165ba9d97bbe7412292e7ddc418ca2123",
                "64ba154c68c772f9ca779fc18507f5b34715be58ded4a198b8a62b90d16c3ee0"),
    "N18092I": ("93f4c7ab7e59c0adf7923b9b491de06165ba9d97bbe7412292e7ddc418ca2123",
                "64ba154c68c772f9ca779fc18507f5b34715be58ded4a198b8a62b90d16c3ee0"),
    "P18362I": ("d9c674c210272e8f07473e73e59ed8f23d984d4d30162971bedb56d21c682b28",
                "896d9de22fa85f7f5aa4fc2a0e62003c63c41c47186b06f39a2fd4fee06fa5d5"),
    "V20153I": ("085b7f2a9f96734be51621a70a04c24d01525eb5e9852f45c845a7d2f4ae4c67",
                "56705e56c349d9ae57a7782bd39b795cfc01391ba8ff155046f32fbe8ffad2cb"),
    "Y24073J": ("ef2488b007d592301d8f21d9aa60771ad552d06b5e97c29e7813e3946644d820",
                "cb0e488d1ebe2e30de87bb56f0e93d6a2d76b44309b0b47fef5b0b7cec048973"),
}
APP_FW = "/opt/hmi/ID5/lib/libAppFramework.A.so"
CORE_FW = "/opt/hmi/ID5/lib/libCoreFramework.A.so"
LM_SCREEN = "/opt/sys/bin/LayerManagerControl get screen 0"

PRESET_DISPLAYS = ["800x480", "960x480", "1280x480", "1440x540", "1920x720"]
# Apps whose packaged layout is 1280x480-only (bitmap canvas, no reflow).
WIDE_ONLY = {"RoadJet", "BEAMer"}
NOTES = {
    "Bootmod3Suite": "beta - CustomROM tunes; burble presets need HSFZ",
    "XDriveControl": "experimental - DSC-dependent, needs HSFZ",
    "HudTest": "targets the reference 340i factory HUD",
    "RoadJet": "requires a 1280x480 display",
    "BEAMer": "requires a 1280x480 display",
}

_PROP = re.compile(rb'<property id="(9|10|20|21)" value="([0-9]+)"')
_COMPONENT = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")


# ------------------------------------------------------------------ catalog
def catalog(_body=None) -> dict:
    """Discover every installable app from the vendored packages."""
    apps = []
    errors = []
    seen = set()
    for z in sorted(PACKAGES.glob("*.zip")):
        try:
            with zipfile.ZipFile(z) as zf:
                names = zf.namelist()
        except (OSError, zipfile.BadZipFile):
            errors.append(f"{z.name} could not be read.")
            continue
        names_set = set(names)
        tops = {n.split("/")[0] for n in names if "/" in n}
        for d in sorted(tops):
            if f"{d}/{d}.manifest" not in names_set:
                continue  # not an app folder (source/, docs, ...)
            files = [n for n in names if n.startswith(d + "/") and not n.endswith("/")]
            if (not _COMPONENT.fullmatch(d) or d in seen or len(set(files)) != len(files)
                    or any(not _COMPONENT.fullmatch(n.split("/", 1)[1]) for n in files)):
                errors.append(f"{z.name} has an invalid or duplicate app directory: {d}.")
                continue
            seen.add(d)
            apps.append({
                "app": d, "package": z.name, "files": sorted(files),
                "wide_only": d in WIDE_ONLY, "note": NOTES.get(d, ""),
            })
    summary = f"{len(apps)} apps available from {len(set(a['package'] for a in apps))} packages."
    return {"Ok": bool(apps) and not errors, "Apps": apps, "Displays": PRESET_DISPLAYS,
            "Result": " ".join([summary, *errors])}


# ------------------------------------------------------- layout generation
def parse_display(value: str) -> tuple[int, int] | None:
    if not isinstance(value, str):
        return None
    m = re.fullmatch(r"\s*(\d{3,4})\s*[xX×]\s*(\d{3,4})\s*", value)
    if not m:
        return None
    w, h = int(m.group(1)), int(m.group(2))
    # same envelope the engine enforces: 800-1920 wide, 480-720 high, 5:3..3:1
    if not (800 <= w <= 1920 and 480 <= h <= 720 and w * 3 >= h * 5 and w <= h * 3):
        return None
    return w, h


def scale_layout(xml: bytes, app: str, w: int, h: int) -> bytes:
    """Port of display.go scaleLayout: the packaged XML uses a 1280x480 canvas.
    Scale only explicit geometry (property ids 9/10 = size, 20/21 = position)."""
    if (w, h) == (1280, 480):
        return xml
    x_scale, y_scale = w, h
    if app in ("ShiftDeck", "MhdMaps"):
        # fit the bitmap canvas inside the panel without stretching it
        x_scale = min(x_scale, h * 1280 // 480)
        y_scale = min(y_scale, w * 480 // 1280)

    def repl(mo):
        pid = mo.group(1).decode()
        val = int(mo.group(2))
        if pid in ("9", "20"):
            val = (val * x_scale + 640) // 1280
            if pid == "20":
                val += (w - x_scale) // 2
        else:
            val = (val * y_scale + 240) // 480
            if pid == "21":
                val += (h - y_scale) // 2
        return b'<property id="%s" value="%d"' % (pid.encode(), val)

    return _PROP.sub(repl, xml)


# -------------------------------------------------------------- compat read
def compat(body: dict) -> dict:
    head, key = body.get("Head") or body.get("head"), body.get("Key") or body.get("key")
    if not head:
        return {"Ok": False, "Result": "Head unit IP required (enable SSH first)."}
    if not ak._reach(head, key):
        return {"Ok": False, "Result": f"Could not authenticate to root@{head} with OpenSSH. "
                                        "Check the address and your SSH key or agent."}
    plat, fw = ak._hu_platform(head, key)
    if plat != "nbt_evo":
        return {"Ok": False, "Connected": True, "Platform": plat, "Firmware": fw or None,
                "Result": f"Connected over SSH. App installation requires NBT Evo (detected: {plat})."}
    rc, disp, _ = ak._ssh(head, key, LM_SCREEN)
    hashes = {}
    for label, path in (("app", APP_FW), ("core", CORE_FW)):
        hashes[label] = _remote_hash(head, key, path)
    name = None
    m = re.search(r"NBTevo_([A-Za-z][0-9]{5}[A-Za-z])", fw or "")
    if m:
        name = m.group(1).upper()
    matched = bool(name and PROFILES.get(name) == (hashes["app"], hashes["core"]))
    panel = None
    dm = re.search(r"resolution:\s*x\s*=\s*(\d{2,4}),\s*y\s*=\s*(\d{2,4})\b", disp, re.I) if rc == 0 else None
    if dm:
        panel = f"{dm.group(1)}x{dm.group(2)}"
    writable = ak._ssh(head, key, f"test -d {PLUGINS} && test -w {PLUGINS}")[0] == 0
    ok = matched and writable
    return {"Ok": ok, "Connected": True, "Platform": plat, "Firmware": name or fw, "Display": panel,
            "FrameworkHashes": hashes, "ProfileMatched": matched, "PluginsWritable": writable,
            "Result": ("Ready: " + (name or "?") + " matched, display " + (panel or "unknown") + ".")
            if ok else ("Not eligible — " + ("firmware/framework pair is not a known-good profile. " if not matched else "")
                        + ("ID5 Plugins directory is not writable. " if not writable else ""))}


# ----------------------------------------------------------- install/remove
def _remote_hash(head, key, path: str) -> str | None:
    quoted = shlex.quote(path)
    rc, out, _ = ak._ssh(head, key, f"sha256sum {quoted} 2>/dev/null || shasum -a 256 {quoted}")
    return out.split()[0].lower() if rc == 0 and out else None


def _extract(app: dict, dest: Path) -> list[tuple[Path, bool]]:
    out = []
    with zipfile.ZipFile(PACKAGES / app["package"]) as zf:
        for n in app["files"]:
            info = zf.getinfo(n)
            mode = info.external_attr >> 16
            if stat.S_IFMT(mode) not in (0, stat.S_IFREG):
                raise ValueError(f"Invalid file type in {app['package']}: {n}.")
            t = dest / n.split("/", 1)[1]
            t.write_bytes(zf.read(info))
            out.append((t, bool(mode & 0o111)))
    return out


def _selected(body: dict) -> list[dict]:
    want = body.get("apps") or body.get("Apps") or []
    if isinstance(want, str):
        want = [w.strip() for w in want.split(",") if w.strip()]
    if not isinstance(want, list) or not want or any(not isinstance(w, str) for w in want):
        raise ValueError("Select at least one app.")
    available = catalog()
    if not available["Ok"]:
        raise ValueError(available["Result"])
    known = {a["app"]: a for a in available["Apps"]}
    unknown = set(want) - known.keys()
    if unknown:
        raise ValueError(f"Unknown apps: {', '.join(sorted(unknown))}.")
    return [known[w] for w in dict.fromkeys(want)]


def _workspace(head, key, backup: str) -> bool:
    return ak._ssh(head, key, f"mkdir -p {shlex.quote(BACKUPS)} && mkdir {shlex.quote(backup)}")[0] == 0


def _publish(head, key, backup: str, names: list[str], *, installing: bool) -> tuple[int, str, str]:
    # Stage and backup live beside Plugins so publication can use directory renames.
    # The lock covers both publication and rollback, including across desktop instances.
    args = shlex.join([PLUGINS, BACKUPS + "/.tbw-lock", backup, "install" if installing else "remove", *names])
    script = r"""
plugins=$1 lock=$2 backup=$3 operation=$4
shift 4
if ! mkdir "$lock"; then
    echo "Could not acquire the plugin lock at $lock." >&2
    exit 1
fi
staged=$backup/.staged
changed=
committed=no
cleanup() {
    rc=$?
    trap - 0
    trap '' HUP INT TERM
    if [ "$committed" = no ]; then
        for name in "$@"; do
            live=$plugins/$name
            saved=$backup/$name
            if [ "$operation" = install ] && [ ! -e "$staged/$name" ] && [ -d "$live" ]; then
                mv "$live" "$staged/$name" || exit 2
            fi
            if [ -d "$saved" ]; then
                if [ -e "$live" ] || [ -L "$live" ]; then
                    exit 2
                fi
                mv "$saved" "$live" || exit 2
            fi
        done
    fi
    rmdir "$lock" || exit 2
    exit "$rc"
}
# Validate all paths before enabling rollback, so untouched paths cannot be mistaken
# for published files.
for name in "$@"; do
    live=$plugins/$name
    if [ -L "$live" ] || { [ -e "$live" ] && [ ! -d "$live" ]; }; then
        echo "Unexpected plugin path: $live" >&2
        rmdir "$lock"
        exit 1
    fi
    if [ "$operation" = install ] && [ ! -d "$staged/$name" ]; then
        echo "Missing staging directory for $name." >&2
        rmdir "$lock"
        exit 1
    fi
done
trap 'cleanup "$@"' 0
trap 'exit 1' HUP INT TERM
for name in "$@"; do
    live=$plugins/$name
    if [ -d "$live" ]; then
        mv "$live" "$backup/$name" || exit 1
    elif [ "$operation" = remove ]; then
        continue
    fi
    if [ "$operation" = install ]; then
        mv "$staged/$name" "$live" || exit 1
    fi
    changed="$changed $name"
done
committed=yes
if [ "$operation" = install ]; then
    rmdir "$staged" || exit 2
fi
echo "$changed"
"""
    return ak._ssh(head, key, f"sh -c {shlex.quote(script)} tbw {args}")


def _publication_error(backup: str, rc: int, error: str) -> dict:
    detail = f" {error}" if error else ""
    return {"Ok": False, "Backup": backup,
            "Result": f"Could not complete the app operation (status {rc}).{detail} "
                      f"Inspect the plugin folders and backups at {backup} before restarting iDrive."}


def install(body: dict) -> dict:
    head, key = body.get("Head") or body.get("head"), body.get("Key") or body.get("key")
    try:
        chosen = _selected(body)
    except ValueError as e:
        return {"Ok": False, "Result": str(e)}

    c = compat(body)
    if not c["Ok"]:
        return {"Ok": False, "Blocked": True, "Compat": c, "Result": c["Result"]}

    disp = body.get("display") or c.get("Display")
    wh = parse_display(disp)
    if not wh:
        return {"Ok": False, "Result": "Select the head unit's display size. Supported sizes: "
                                        + ", ".join(PRESET_DISPLAYS) + ", or a valid custom resolution."}
    w, h = wh
    if c.get("Display") and parse_display(c["Display"]) != wh:
        return {"Ok": False, "Result": f"The selected display {w}x{h} does not match the detected {c['Display']}."}
    bad = [a["app"] for a in chosen if a["wide_only"] and (w, h) != (1280, 480)]
    if bad:
        return {"Ok": False, "Result": f"{', '.join(bad)} require a 1280x480 display. Deselect them to continue."}

    names = [app["app"] for app in chosen]
    backup = f"{BACKUPS}/apps.{secrets.token_hex(8)}"
    staging = f"{backup}/.staged"
    log = []
    with tempfile.TemporaryDirectory() as tmp:
        prepared = {}
        try:
            for app in chosen:
                name = app["app"]
                folder = Path(tmp) / name
                folder.mkdir()
                prepared[name] = _extract(app, folder)
                xml = folder / f"{name}.xml"
                if xml.exists():
                    xml.write_bytes(scale_layout(xml.read_bytes(), name, w, h))
        except (OSError, ValueError, KeyError, RuntimeError, zipfile.BadZipFile) as e:
            return {"Ok": False, "Result": f"Could not prepare the bundled packages: {e}"}
        if not _workspace(head, key, backup):
            return {"Ok": False, "Result": "Could not create a backup directory. No apps were changed."}
        for name, files in prepared.items():
            target = f"{staging}/{name}"
            if ak._ssh(head, key, f"mkdir -p {shlex.quote(target)}")[0] != 0:
                return {"Ok": False, "Backup": backup, "Result": f"Could not stage {name}. No apps were changed."}
            for f, executable in files:
                remote = f"{target}/{f.name}"
                digest = hashlib.sha256(f.read_bytes()).hexdigest()
                mode = "755" if executable else "644"
                if (ak._put(head, key, f, remote) != 0
                        or _remote_hash(head, key, remote) != digest
                        or ak._ssh(head, key, f"chmod {mode} {shlex.quote(remote)}")[0] != 0):
                    return {"Ok": False, "Backup": backup,
                            "Result": f"Could not upload and verify {name}/{f.name}. No apps were changed."}
            log.append(f"{name}: {len(files)} files, layout {w}x{h}")
    rc, out, err = _publish(head, key, backup, names, installing=True)
    if rc != 0:
        return _publication_error(backup, rc, err)
    if out.split() != names:
        return _publication_error(backup, rc, "Unexpected publication result.")
    return {"Ok": True, "Installed": names, "Backup": backup, "Display": f"{w}x{h}", "Log": log,
            "Result": f"Installed {', '.join(names)} at {w}x{h}. Backup: {backup}. "
                      "Restart iDrive while parked, then check My Vehicle."}


def uninstall(body: dict) -> dict:
    head, key = body.get("Head") or body.get("head"), body.get("Key") or body.get("key")
    try:
        chosen = _selected(body)
    except ValueError as e:
        return {"Ok": False, "Result": str(e)}
    if not head or not ak._reach(head, key):
        return {"Ok": False, "Result": "Could not authenticate to the head unit with OpenSSH."}
    platform, _ = ak._hu_platform(head, key)
    if platform != "nbt_evo":
        return {"Ok": False, "Blocked": True, "Result": f"App removal requires NBT Evo (detected: {platform})."}
    backup = f"{BACKUPS}/apps-removed.{secrets.token_hex(8)}"
    if not _workspace(head, key, backup):
        return {"Ok": False, "Result": "Could not create a backup directory. No apps were changed."}
    names = [app["app"] for app in chosen]
    rc, out, err = _publish(head, key, backup, names, installing=False)
    if rc != 0:
        return _publication_error(backup, rc, err)
    removed = out.split()
    if any(name not in names for name in removed):
        return _publication_error(backup, rc, "Unexpected removal result.")
    if not removed:
        ak._ssh(head, key, f"rmdir {shlex.quote(backup)}")
        return {"Ok": False, "Removed": [], "Result": "None of the selected apps were installed."}
    return {"Ok": True, "Removed": removed, "Backup": backup,
            "Result": f"Removed {', '.join(removed)}. Backup: {backup}. Restart iDrive while parked."}


if __name__ == "__main__":
    op = sys.argv[1] if len(sys.argv) > 1 else "catalog"
    raw = sys.stdin.read().strip() if not sys.stdin.isatty() else ""
    b = json.loads(raw) if raw else {}
    print(json.dumps({"catalog": catalog, "compat": compat,
                      "install": install, "uninstall": uninstall}[op](b), indent=2))
