#!/usr/bin/env python3
"""Install reviewed standard, full-screen and EntryNav2 menus from the offline Toolbox."""
from __future__ import annotations
import hashlib
import json
import re
import secrets
import shlex
import ipaddress
from xml.etree import ElementTree as ET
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
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import bundle
import menus
import entrynav
import addon_kit as ak  # shared ssh/put/platform helpers - one implementation

PROFILES = menus.profiles()
APP_FW = "/opt/hmi/ID5/lib/libAppFramework.A.so"
CORE_FW = "/opt/hmi/ID5/lib/libCoreFramework.A.so"
LM_SCREEN = "/opt/sys/bin/LayerManagerControl get screen 0"

PRESET_DISPLAYS = menus.DISPLAYS


def catalog(body=None) -> dict:
    mode = (body or {}).get("mode", "standard")
    try:
        apps = list(menus.items(mode))
        index = bundle.manifest(PACKAGES)
        for file in {a["package"] for a in apps}:
            bundle.read(file, PACKAGES)
        displays = menus.ENTRY_DISPLAYS if mode == "entrynav" else PRESET_DISPLAYS
        if mode == "mirror":
            displays = ["1280x480"]
        return {"Ok": True, "Apps": apps, "Displays": displays, "Mode": mode,
                "Version": bundle.VERSION, "Upstream": index["commit"],
                "Release": index["releases"]["variants"],
                "Result": f"{len(apps)} menus bundled for this format."}
    except (KeyError, OSError, ValueError) as e:
        return {"Ok": False, "Apps": [], "Result": str(e)}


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


# -------------------------------------------------------------- compat read
def compat(body: dict) -> dict:
    head, key = body.get("Head") or body.get("head"), body.get("Key") or body.get("key")
    if not head:
        return {"Ok": False, "Result": "Head unit IP required (enable SSH first)."}
    if not ak._reach(head, key):
        return {"Ok": False, "Result": f"Could not authenticate to root@{head} with OpenSSH. "
                                        "Check the address and your SSH key or agent."}
    plat, fw = ak._hu_platform(head, key)
    if plat in ("unknown", "entrynav2"):
        release = entrynav.identify(head, key, _remote_hash)
        if plat == "entrynav2" or release:
            return {"Ok": bool(release), "Connected": True, "Platform": "entrynav2",
                    "Firmware": fw or "EntryNav2", "Release": release,
                    "Result": f"EntryNav2 beta {release}. Select the exact display size." if release
                    else "EntryNav2 connected. These native menus require a matching framework pair."}
    if plat != "nbt_evo":
        return {"Ok": False, "Connected": True, "Platform": plat, "Firmware": fw or None,
                "Result": f"Connected over SSH. App installation requires NBT Evo (detected: {plat})."}
    rc, disp, _ = ak._ssh(head, key, LM_SCREEN)
    hashes = {}
    for label, path in (("app", APP_FW), ("core", CORE_FW)):
        hashes[label] = _remote_hash(head, key, path)
    name = None
    m = re.search(r"NBTevo_([A-Za-z][0-9]{5}[A-Za-z])\b", fw or "", re.I)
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


def mirror_eligible(profile):
    return (profile.get("Ok") is True and profile.get("Platform") == "nbt_evo"
            and profile.get("Firmware") == "V20153I" and profile.get("Display") == "1280x480")


def _conflicts(head, key, payloads):
    connectors = {ET.fromstring(files[name + ".manifest"]).findtext(
        "config/dependencies/pluginAppConnector/id"): name for name, files in payloads.items()}
    if len(connectors) != len(payloads):
        return "Two selected apps use the same connector."
    rc, out, _ = ak._ssh(head, key,
        f'for f in {shlex.quote(PLUGINS)}/*/*.manifest; do '
        'test -f "$f" || continue; echo "TBW-MANIFEST"; cat "$f" || exit 1; echo; done')
    if rc:
        return "Could not check for existing plugin conflicts."
    runtime_checked = False
    for raw in out.split("TBW-MANIFEST"):
        if not raw.strip():
            continue
        try:
            config = ET.fromstring(raw.strip())
        except ET.ParseError:
            return "An installed manifest is unreadable. Review the existing apps first."
        name = config.findtext("name") or ""
        connector = config.findtext("config/dependencies/pluginAppConnector/id")
        if name in {"HUDDeck", "ID6FullHUDDeck"}:
            return "Withdrawn HUD-Deck found. Use iDriveDeck's recovery utility before installing menus."
        if name in payloads:
            if connectors.get(connector) != name:
                return f"Unexpected connector for {name}. Check the existing installation."
            continue
        if connector in connectors:
            return f"{name} already uses connector {connector}. Remove the conflict first."
        # Mirroring is a separate native app. The full-screen Appearance
        # connector collision (248) is still caught above in either direction.
        if name == "Airplay" or "Airplay" in payloads:
            continue
        if name.startswith("ID6Full") and menus.LIBRARY in payloads and not runtime_checked:
            # An old menu and a replacement renderer can disagree on their IPC format.
            runtime = payloads[menus.LIBRARY]
            for filename in ("id6-library-fullscreen-qnx", "panel.txt"):
                current = _remote_hash(head, key, f"{PLUGINS}/{menus.LIBRARY}/{filename}")
                if current != hashlib.sha256(runtime[filename]).hexdigest():
                    return ("Full-screen runtime or panel changed. Select all installed full-screen "
                            "menus together or remove the previous set first.")
            runtime_checked = True
        if ((name.startswith("ID6Full") or name == menus.LIBRARY) and menus.LIBRARY not in payloads
                or name in menus.MENUS and menus.LIBRARY in payloads):
            return "Remove the other menu format before switching between standard and full-screen."
        selected = {n.removeprefix("ID6Full") for n in payloads}
        if name.removeprefix("ID6Full") in menus.TUNING and selected & menus.TUNING:
            return f"Remove {name} before switching tuning suites."
    return ""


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
    if [ -d "$live" ] && { [ ! -f "$live/$name.manifest" ] || [ -L "$live/$name.manifest" ]; }; then
        echo "Unrecognized app directory: $live" >&2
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
        if [ -f "$backup/$name/gateway-ip.txt" ] && [ ! -L "$backup/$name/gateway-ip.txt" ] &&
           [ ! -e "$staged/$name/gateway-ip.txt" ]; then
            cp "$backup/$name/gateway-ip.txt" "$staged/$name/" || exit 1
        fi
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
        chosen = menus.plan(body)
    except ValueError as e:
        return {"Ok": False, "Result": str(e)}

    c = compat(body)
    if not c["Ok"]:
        return {"Ok": False, "Blocked": True, "Compat": c, "Result": c["Result"]}

    mode = body.get("mode", "standard")
    if mode == "entrynav":
        return entrynav.change(body, chosen, c, _remote_hash)
    if c.get("Platform") != "nbt_evo":
        return {"Ok": False, "Result": "This format requires NBT Evo."}
    if mode == "mirror":
        if not mirror_eligible(c):
            return {"Ok": False, "Blocked": True,
                    "Result": "Mirroring needs the verified V20153I framework pair and detected 1280x480 panel."}
        if body.get("parked") is not True or body.get("wirelessCarPlay") is not True:
            return {"Ok": False, "Blocked": True,
                    "Result": "Confirm the car is parked and wireless CarPlay already works."}
    disp = body.get("display") or c.get("Display")
    wh = parse_display(disp)
    if not wh or f"{wh[0]}x{wh[1]}" not in PRESET_DISPLAYS:
        return {"Ok": False, "Result": "Select the head unit's display size. Supported sizes: "
                                        + ", ".join(PRESET_DISPLAYS) + "."}
    w, h = wh
    if c.get("Display") and parse_display(c["Display"]) != wh:
        return {"Ok": False, "Result": f"The selected display {w}x{h} does not match the detected {c['Display']}."}
    bad = [a["app"] for a in chosen if a["wide_only"] and (w, h) != (1280, 480)]
    if bad:
        return {"Ok": False, "Result": f"{', '.join(bad)} require a 1280x480 display. Deselect them to continue."}

    names = menus.native_dirs(chosen, mode)
    gateway = str(body.get("Gateway") or body.get("gateway") or "").strip()
    if gateway:
        try:
            address = ipaddress.IPv4Address(gateway)
            if (not address.is_private or address.is_loopback or address.is_multicast
                    or address.is_unspecified or address.is_reserved or gateway == head):
                raise ValueError
        except ValueError:
            return {"Ok": False, "Result": "Enter a separate local IPv4 diagnostic gateway address."}
    if "HudTest" in names and (c.get("Firmware") != "N18032I" or c.get("Display") != "1280x480"
                              or gateway != "169.254.21.3" or body.get("factoryHud") is not True):
        return {"Ok": False, "Result": "HUD Gauges requires the confirmed reference 340i factory HUD, "
                                        "N18032I, 1280x480 and reference gateway."}
    backup = f"{BACKUPS}/apps.{secrets.token_hex(8)}"
    staging = f"{backup}/.staged"
    log = []
    with tempfile.TemporaryDirectory() as tmp:
        prepared = {}
        try:
            payloads = menus.prepare(chosen, mode, f"{w}x{h}", gateway, PACKAGES)
            for name, contents in payloads.items():
                folder = Path(tmp) / name
                folder.mkdir()
                prepared[name] = []
                for filename, data in contents.items():
                    path = folder / filename
                    path.write_bytes(data)
                    prepared[name].append((path, filename.endswith("-qnx")))
        except (OSError, ValueError, KeyError, RuntimeError, ET.ParseError, zipfile.BadZipFile) as e:
            return {"Ok": False, "Result": f"Could not prepare the bundled packages: {e}"}
        conflict = _conflicts(head, key, payloads)
        if conflict:
            return {"Ok": False, "Blocked": True, "Result": conflict}
        if not _workspace(head, key, backup):
            return {"Ok": False, "Result": "Could not create a backup directory. No apps were changed."}
        for name, files in prepared.items():
            target = f"{staging}/{name}"
            if ak._ssh(head, key, f"mkdir -p {shlex.quote(target)}")[0] != 0:
                return {"Ok": False, "Backup": backup, "Result": f"Could not stage {name}. No apps were changed."}
            for f, executable in files:
                remote = f"{target}/{f.name}"
                digest = hashlib.sha256(f.read_bytes()).hexdigest()
                permissions = "755" if executable else "644"
                if (ak._put(head, key, f, remote) != 0
                        or _remote_hash(head, key, remote) != digest
                        or ak._ssh(head, key, f"chmod {permissions} {shlex.quote(remote)}")[0] != 0):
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
        chosen = menus.plan(body, removing=True)
    except ValueError as e:
        return {"Ok": False, "Result": str(e)}
    mode = body.get("mode", "standard")
    if mode == "entrynav":
        return entrynav.change(body, chosen, compat(body), _remote_hash, removing=True)
    if not head or not ak._reach(head, key):
        return {"Ok": False, "Result": "Could not authenticate to the head unit with OpenSSH."}
    platform, _ = ak._hu_platform(head, key)
    if platform != "nbt_evo":
        return {"Ok": False, "Blocked": True, "Result": f"App removal requires NBT Evo (detected: {platform})."}
    backup = f"{BACKUPS}/apps-removed.{secrets.token_hex(8)}"
    if not _workspace(head, key, backup):
        return {"Ok": False, "Result": "Could not create a backup directory. No apps were changed."}
    names = menus.native_dirs(chosen, mode, removing=True)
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
