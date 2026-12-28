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
import snapshots
import entrynav
import mynbt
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
    if plat == "unknown" and mynbt.original(head, key, fw):
        return {"Ok": True, "Connected": True, "Platform": "nbt_id4", "Firmware": fw,
                "Result": "Original NBT detected. Choose a myNBT page and check its framework requirements."}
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
    root, path = shlex.quote(BACKUPS), shlex.quote(backup)
    # Exercise real moves and cleanup before acquiring the lock. Some QNX
    # images have command stubs that fail even though command -v succeeds.
    cmd = (f"umask 077 && test ! -L {root} && mkdir -p {root} && mkdir {path} && "
           f"cd {path} && mkdir .probe && mv .probe .tested && rmdir .tested")
    return ak._ssh(head, key, cmd)[0] == 0


def _publish(head, key, backup, names, *, operation, body, profile, source=None):
    mode = source["mode"] if source else body.get("mode", "standard")
    script = snapshots.COMMON + snapshots.metadata(body, profile, operation, mode, backup)
    args = shlex.join([PLUGINS, BACKUPS, backup, operation, mode, *names])
    script += r"""
plugins=$1 root=$2 backup=$3 operation=$4 mode=$5
shift 5
lock=$root/.tbw-lock
staged=$backup/.staged
umask 077
[ ! -L "$plugins" ] && [ -d "$plugins" ] && [ ! -L "$root" ] && [ ! -L "$backup" ] || exit 1
if ! mkdir "$lock"; then
    echo "Plugin lock present. Check for another operation or an interrupted change." >&2
    exit 1
fi
changed=
saved_names=
started=no
committed=no
cleanup() {
    rc=$?
    trap - 0
    trap '' HUP INT TERM
    failed=0
    if [ "$started" = yes ] && [ "$committed" = no ]; then
        for name in "$@"; do
            live=$plugins/$name
            saved=$backup/$name
            if [ "$operation" != remove ] && [ ! -e "$staged/$name" ] && [ -d "$live" ]; then
                mv "$live" "$staged/$name" || failed=1
            fi
            if [ -d "$saved" ]; then
                if [ -e "$live" ] || [ -L "$live" ]; then
                    failed=1
                else
                    mv "$saved" "$live" || failed=1
                fi
            fi
        done
        actual=$(inventory "$plugins" $saved_names) || failed=1
        [ "$actual" = "$before" ] || failed=1
        if [ "$failed" = 1 ]; then
            echo "Rollback incomplete. Kept the lock and backup for inspection." >&2
            exit 2
        fi
        echo "Original folders verified after rollback." >&2
    fi
    rmdir "$lock" || { echo "Lock cleanup failed. Inspect before retrying." >&2; exit 2; }
    exit "$rc"
}
trap 'cleanup "$@"' 0
trap 'exit 1' HUP INT TERM
unit_id || exit 1
if [ "$mode" = fullscreen ] && [ -f "$plugins/ID6LibraryLab/id6-library-fullscreen-qnx" ]; then
    renderer=$(digest "$plugins/ID6LibraryLab/id6-library-fullscreen-qnx") || exit 1
fi
"""
    if source:
        if mode == "fullscreen" and menus.LIBRARY not in names:
            # A partial restore uses the installed library. Check that the
            # complete inventory is still the one approved before the lock.
            script += "runtime_digest=" + shlex.quote(source["runtime_digest"]) + "\n"
            script += r"""
inventory "$plugins" ID6LibraryLab > "$backup/.runtime-check" || exit 1
[ "$(digest "$backup/.runtime-check")" = "$runtime_digest" ] || {
    echo "The shared runtime changed. Check the installed menus again." >&2
    exit 1
}
"""
        # Verify the very same unit and receipt inside the publication lock.
        script += "source=" + shlex.quote(source["path"]) + "\n"
        script += "expected=" + shlex.quote(source["digest"]) + "\n"
        script += '[ "$unit" = ' + shlex.quote(source["unit"]) + ' ] || exit 1\n'
        script += r"""
[ -d "$source" ] && [ ! -L "$source" ] && [ ! -L "$source/.snapshot" ] || exit 1
[ "$(digest "$source/.snapshot")" = "$expected" ] || exit 1
read -r header < "$source/.snapshot" || exit 1
verify() {
    echo "$header" > "$backup/.check" &&
        inventory "$@" >> "$backup/.check" &&
        [ "$(digest "$backup/.check")" = "$expected" ]
}
verify "$source" "$@" || exit 1
mkdir "$staged" || exit 1
for name in "$@"; do
    cp -Rp "$source/$name" "$staged/" || exit 1
done
verify "$staged" "$@" || exit 1
"""
    script += r"""
for name in "$@"; do
    live=$plugins/$name
    if [ -L "$live" ] || { [ -e "$live" ] && [ ! -d "$live" ]; }; then
        echo "Unexpected plugin path: $live" >&2
        exit 1
    fi
    if [ -d "$live" ]; then
        if [ ! -f "$live/$name.manifest" ] || [ -L "$live/$name.manifest" ]; then
            echo "Unrecognized app directory: $live" >&2
            exit 1
        fi
        saved_names="$saved_names $name"
    fi
    case "$operation" in install|restore)
        [ -d "$staged/$name" ] && [ ! -L "$staged/$name" ] || exit 1;;
    esac
done
before=$(inventory "$plugins" $saved_names) || exit 1
if [ "$operation" = save ]; then
    for name in $saved_names; do cp -Rp "$plugins/$name" "$backup/" || exit 1; done
    changed=$saved_names
else
    started=yes
    for name in "$@"; do
        live=$plugins/$name
        if [ -d "$live" ]; then
            mv "$live" "$backup/$name" || exit 1
        elif [ "$operation" = remove ]; then
            continue
        fi
        if [ "$operation" != remove ]; then
            if [ "$operation" = install ] && [ -f "$backup/$name/gateway-ip.txt" ] &&
               [ ! -e "$staged/$name/gateway-ip.txt" ]; then
                cp "$backup/$name/gateway-ip.txt" "$staged/$name/" || exit 1
            fi
            mv "$staged/$name" "$live" || exit 1
        fi
        changed="$changed $name"
    done
    if [ "$operation" = restore ]; then verify "$plugins" "$@" || exit 1; fi
fi
after=$(inventory "$backup" $saved_names) || exit 1
[ "$before" = "$after" ] || exit 1
seal $saved_names || exit 1
committed=yes
echo "saved$saved_names"
echo "changed$changed"
"""
    return ak._ssh(head, key, f"sh -c {shlex.quote(script)} idrive {args}", timeout=180)


def _commit(body, profile, backup, names, operation, source=None):
    head, key = body.get("Head") or body.get("head"), body.get("Key") or body.get("key")
    rc, out, err = _publish(head, key, backup, names, operation=operation, body=body,
                            profile=profile, source=source)
    lines = out.splitlines()
    if rc or len(lines) != 2 or not lines[0].startswith("saved") or not lines[1].startswith("changed"):
        return _publication_error(backup, rc, err)
    saved, changed = (line.split()[1:] for line in lines)
    if (not set(saved) <= set(names) or not set(changed) <= set(names)
            or (operation in ("install", "restore") and changed != names)):
        return _publication_error(backup, rc, "Unexpected publication result.")
    if not changed:
        return {"Ok": False, "Removed": [], "Result": "None of the selected apps were installed."}
    label = {"install": "Installed", "remove": "Removed", "restore": "Restored", "save": "Saved"}[operation]
    message = label + " " + ", ".join(changed) + ". "
    message += f"Backup: {backup}." if saved else "No previous folders existed."
    if operation != "save":
        message += " Restart iDrive while parked and verify the menus."
    return {"Ok": True, label: changed, "Backup": backup if saved else None, "Result": message}


def _publication_error(backup: str, rc: int, error: str) -> dict:
    detail = f" {error}" if error else ""
    return {"Ok": False, "Workspace": backup,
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
            return {"Ok": False, "Result": "Backup directory or file operation check failed. No apps were changed."}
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
    return {**_commit(body, c, backup, names, "install"), "Display": f"{w}x{h}", "Log": log}


def uninstall(body: dict) -> dict:
    head, key = body.get("Head") or body.get("head"), body.get("Key") or body.get("key")
    try:
        chosen = menus.plan(body, removing=True)
    except ValueError as e:
        return {"Ok": False, "Result": str(e)}
    mode = body.get("mode", "standard")
    if mode == "entrynav":
        return entrynav.change(body, chosen, compat(body), _remote_hash, removing=True)
    profile = compat(body)
    if profile.get("Platform") != "nbt_evo":
        return {"Ok": False, "Blocked": True, "Result": f"App removal requires NBT Evo (detected: {platform})."}
    backup = f"{BACKUPS}/apps-removed.{secrets.token_hex(8)}"
    if not _workspace(head, key, backup):
        return {"Ok": False, "Result": "Backup directory or file operation check failed. No apps were changed."}
    names = menus.native_dirs(chosen, mode, removing=True)
    return _commit(body, profile, backup, names, "remove")


def _restore_ready(body, profile, item):
    """Check again at restore time, independently of the UI's previous check."""
    mode = item["mode"]
    panel = profile.get("Display") or (body.get("display") if mode == "entrynav" else None)
    if not profile.get("Ok") or item["version"] != (profile.get("Release") or profile.get("Firmware")):
        raise ValueError("Firmware or framework mismatch. Restore requires the original profile.")
    if panel not in menus.DISPLAYS or item["display"] != panel:
        raise ValueError("Match the original display size before restoring.")
    if item["vin"] != "-" and item["vin"] != snapshots.vin_tag(body):
        raise ValueError("Re-identify the original VIN before restoring this backup.")
    if mode == "entrynav":
        return entrynav.restore_plan(body, item)
    if mode == "mirror" and not mirror_eligible(profile):
        raise ValueError("Mirroring requires the reference head unit.")
    if "HudTest" in item["apps"] and (profile["Firmware"] != "N18032I" or panel != "1280x480"):
        raise ValueError("HUD Gauges requires the original reference configuration.")
    head, key = body["Head"], body.get("Key")
    names = item["apps"]
    selected = [name.removeprefix("ID6Full") for name in names if name != menus.LIBRARY]
    if len(menus.TUNING.intersection(selected)) > 1:
        raise ValueError("This backup contains conflicting tuning suites.")
    if mode == "fullscreen" and not selected:
        raise ValueError("A shared runtime alone cannot restore a menu set.")
    chosen = menus.plan({"mode": mode, "apps": selected})
    if panel != "1280x480" and any(app["wide_only"] for app in chosen):
        raise ValueError("This menu requires the 1280 × 480 display.")
    expected = menus.prepare(chosen, mode, panel, "", PACKAGES)
    entries = list(item["entries"])
    if mode == "fullscreen":
        renderer = expected[menus.LIBRARY]["id6-library-fullscreen-qnx"]
        if hashlib.sha256(renderer).hexdigest() != item["renderer"]:
            raise ValueError("The saved renderer differs from this release. Export it for review.")
        if menus.LIBRARY not in names:
            live = snapshots.remote(body, snapshots.COMMON + "\ninventory " +
                                    shlex.join([PLUGINS, menus.LIBRARY]))
            item["runtime_digest"] = hashlib.sha256((live + "\n").encode()).hexdigest()
            entries.extend(live.splitlines())

    # The receipt proves the saved bytes are unchanged. Independently check
    # the release files against the appropriate panel's packaged resources.
    files = {}
    for line in entries:
        if line.startswith("F "):
            _, digest, executable, path = line.split()
            files[path] = (digest, executable)
    for name, payload in expected.items():
        for filename, data in payload.items():
            if filename == "gateway-ip.txt":
                continue  # A per-car setting, already covered by the saved inventory.
            path = f"{name}/{filename}"
            digest, executable = files.get(path, (None, None))
            if digest != hashlib.sha256(data).hexdigest():
                raise ValueError(f"Missing or different release file: {path}. Export the backup for review.")
            if filename.endswith("-qnx") and executable != "1":
                raise ValueError(f"The worker {path} is not executable.")
    conflict = _conflicts(head, key, expected)
    if conflict:
        raise ValueError(conflict)
    return chosen


def backups(body, action):
    """Authenticated, session-scoped backup API. Never accept a destination path."""
    try:
        head, key = body.get("Head"), body.get("Key")
        if not isinstance(head, str) or not head or not re.fullmatch(r"[a-zA-Z0-9_.:-]+", head):
            raise ValueError("Identify the connected head unit first.")
        c = compat(body)
        platform = c.get("Platform")
        if platform not in ("nbt_evo", "entrynav2") or platform != body.get("platform"):
            raise ValueError("Head unit changed or unavailable. Identify the unit again.")
        entry = platform == "entrynav2"
        root = snapshots.ENTRY_ROOT if entry else BACKUPS
        if action == "list":
            rows = snapshots.history(body, root)
            lock = entrynav.LOCK if entry else root + "/.tbw-lock"
            locked = snapshots.remote(body, f"if test -e {shlex.quote(lock)}; then echo locked; fi")
            return {"Ok": True, "Items": rows, "Locked": bool(locked),
                    "Result": (f"{len(rows)} backup folders on this unit." if rows else "No saved menus on this unit.")}
        if action == "create":
            mode = body.get("mode")
            if not c.get("Ok") or mode not in (("entrynav",) if entry else ("standard", "fullscreen", "mirror")):
                raise ValueError("Select a supported menu format on the matching unit.")
            snapshots.vin_tag(body)
            if entry:
                return entrynav.save(body, c)
            if c.get("Display") not in menus.DISPLAYS:
                raise ValueError("Could not confirm the display size.")
            backup = f"{root}/apps-saved.{secrets.token_hex(8)}"
            if not _workspace(head, key, backup):
                raise ValueError("Backup directory or file operation check failed.")
            return _commit(body, c, backup, snapshots.allowed(mode), "save")
        item = snapshots.read_snapshot(body, root)
        if action == "export":
            return {"Ok": True, "Archive": snapshots.export_zip(body, item)}
        try:
            chosen = _restore_ready(body, c, item)
        except (ValueError, KeyError, OSError, ET.ParseError, zipfile.BadZipFile) as exc:
            return {"Ok": False, "Verified": True, "Result": f"Saved checksums match. Restore blocked. {exc}"}
        if action == "check":
            return {"Ok": True, "Verified": True, "Apps": item["apps"],
                    "Result": "Checksums and compatibility verified. " + ", ".join(item["apps"])}
        if action != "restore" or body.get("parked") is not True or body.get("confirmed") is not True:
            raise ValueError("Confirm the selected backup while parked.")
        if item["mode"] == "mirror" and body.get("wirelessCarPlay") is not True:
            raise ValueError("Confirm wireless CarPlay first.")
        if "HudTest" in item["apps"] and body.get("factoryHud") is not True:
            raise ValueError("Confirm the reference 340i factory HUD first.")
        if entry:
            return entrynav.change(body, chosen, c, _remote_hash, restore=item)
        backup = f"{root}/apps-restore.{secrets.token_hex(8)}"
        if not _workspace(head, key, backup):
            raise ValueError("Backup directory or file operation check failed. No apps were changed.")
        return _commit(body, c, backup, item["apps"], "restore", item)
    except (ValueError, KeyError, OSError, TypeError, zipfile.BadZipFile) as exc:
        return {"Ok": False, "Result": str(exc)}
