"""On-unit menu snapshots. Only the connected unit supplies backup contents."""
from __future__ import annotations

import base64
import hashlib
import io
import re
import shlex
import time
import uuid
import zipfile
from pathlib import PurePosixPath

import addon_kit as ak
import menus

ENTRY_ROOT = "/var/local/data/EntryNavApps"
ENTRY_PLUGINS = "/opt/hmi/data/ro/Plugins"
ID = re.compile(r"(?:apps(?:-removed|-restore|-saved)?\.[a-f0-9]{16}|tbw-[a-f0-9]{24})")
SHA = re.compile(r"[0-9a-f]{64}")
MAX_EXPORT = 64 * 1024 * 1024

# A reproducible inventory includes empty directories, dotfiles and executability.
# Reject special files and links, including inside settings directories. Never
# interpolate a path from a browser or an unvalidated receipt into shell code.
COMMON = r"""
LC_ALL=C
export LC_ALL
digest() {
    if command -v sha256sum >/dev/null 2>&1; then
        sum=$(sha256sum < "$1") || return 1
    else
        sum=$(shasum -a 256 < "$1") || return 1
    fi
    sum=${sum%% *}
    [ "${#sum}" = 64 ] || return 1
    echo "$sum"
}
walk() (
    [ "$3" -lt 12 ] && [ ! -L "$1/$2" ] && [ -d "$1/$2" ] || exit 1
    echo "D $2" || exit 1
    for p in "$1/$2"/* "$1/$2"/.[!.]* "$1/$2"/..?*; do
        [ ! -L "$p" ] || exit 1
        [ -e "$p" ] || continue
        leaf=${p##*/}
        case "$leaf" in *[!a-zA-Z0-9._-]*) exit 1;; esac
        if [ -d "$p" ]; then
            walk "$1" "$2/$leaf" "$(($3 + 1))" || exit 1
        else
            [ -f "$p" ] || exit 1
            hash=$(digest "$p") || exit 1
            x=0
            if [ -x "$p" ]; then x=1; fi
            echo "F $hash $x $2/$leaf" || exit 1
        fi
    done
)
inventory() (
    base=$1
    shift
    for app in "$@"; do
        walk "$base" "$app" 0 || exit 1
    done
)
unit_id() {
    [ ! -L "$root/.unit-id" ] || return 1
    if [ ! -e "$root/.unit-id" ]; then
        (set -C; echo "$seed" > "$root/.unit-id") || return 1
    fi
    [ -f "$root/.unit-id" ] && read -r unit < "$root/.unit-id" || return 1
    case "$unit" in *[!0-9a-f]*) return 1;; esac
    [ "${#unit}" = 32 ]
}
seal() {
    # Arguments are trusted app folder names selected by the installer.
    [ "$#" -gt 0 ] || return 0
    echo "v1 $unit $meta $renderer $*" > "$backup/.pending" || return 1
    inventory "$backup" "$@" >> "$backup/.pending" || return 1
    digest "$backup/.pending" > "$backup/.sha256" || return 1
    mv "$backup/.pending" "$backup/.snapshot" || return 1
}
"""


def vin_tag(body):
    vin = str(body.get("Vin") or "").strip().upper()
    if not vin:
        return "-"
    if not re.fullmatch("[A-HJ-NPR-Z0-9]{17}", vin):
        raise ValueError("Identify the VIN again before continuing.")
    return hashlib.sha256(vin.encode()).hexdigest()


def metadata(body, profile, operation, mode, backup):
    version = profile.get("Release") or profile.get("Firmware") or "unknown"
    if not re.fullmatch(r"[A-Za-z0-9.-]{1,40}", version):
        version = "unknown"
    panel = profile.get("Display") or body.get("display") or "unknown"
    if panel not in menus.DISPLAYS:
        panel = "unknown"
    fields = [PurePosixPath(backup).name, str(int(time.time())), operation,
              mode, version, panel, vin_tag(body)]
    return "seed=" + uuid.uuid4().hex + "\nmeta=" + shlex.quote(" ".join(fields)) + "\nrenderer=-\n"


def entry_name(name):
    return "Bm3Maps" if name == "Bootmod3Suite" else name


def allowed(mode):
    if mode == "entrynav":
        return [entry_name(a["app"]) for a in menus.items(mode)]
    return menus.native_dirs(list(menus.items(mode)), mode)


def parse_header(header, unit, folder, digest):
    fields = header.split()
    if len(fields) < 11:
        raise ValueError("Incomplete backup record.")
    schema, token, name, stamp, action, mode, version, panel, vin, renderer, *names = fields
    if (schema != "v1" or unit != token or not re.fullmatch("[0-9a-f]{32}", token)
            or name != folder or not ID.fullmatch(name) or not SHA.fullmatch(digest)
            or not re.fullmatch("[0-9]{10}", stamp)
            or action not in ("install", "remove", "save", "restore")
            or mode not in ("standard", "fullscreen", "mirror", "entrynav")
            or (mode == "entrynav") != name.startswith("tbw-")
            or not re.fullmatch("[A-Za-z0-9.-]{1,40}", version)
            or panel not in [*menus.DISPLAYS, "unknown"]
            or any(value != "-" and not SHA.fullmatch(value) for value in (vin, renderer))
            or len(names) != len(set(names)) or not set(names) <= set(allowed(mode))):
        raise ValueError("Unrecognized backup, unit or app selection.")
    return dict(id=name, created=int(stamp), operation=action, mode=mode, version=version,
                display=panel, vin=vin, renderer=renderer, apps=names, digest=digest)


def remote(body, command):
    rc, out, _ = ak._ssh(body["Head"], body.get("Key"), command)
    if rc:
        raise ValueError("Could not read or verify the backup. Check the connection and saved files.")
    return out


def history(body, root):
    result = remote(body, "root=" + shlex.quote(root) + "\n" + r"""
[ ! -L "$root" ] || exit 1
[ -d "$root" ] || exit 0
unit=-
if [ -f "$root/.unit-id" ] && [ ! -L "$root/.unit-id" ]; then read -r unit < "$root/.unit-id" || exit 1; fi
echo "$unit"
for d in "$root"/apps*.* "$root"/tbw-*; do
    [ -d "$d" ] && [ ! -L "$d" ] || continue
    id=${d##*/}
    case "$id" in *[!a-zA-Z0-9.-]*) continue;; esac
    if [ -f "$d/.snapshot" ] && [ ! -L "$d/.snapshot" ] &&
       [ -f "$d/.sha256" ] && [ ! -L "$d/.sha256" ] &&
       read -r header < "$d/.snapshot" && read -r hash < "$d/.sha256"; then
        echo "$id $hash $header"
    else
        for item in "$d"/*; do
            if [ -d "$item" ]; then echo "$id -"; break; fi
        done
    fi
done
""")
    if not result:
        return []
    unit, *rows = result.splitlines()
    items = []
    for row in rows:
        name, _, record = row.partition(" ")
        if not ID.fullmatch(name) or name.startswith("tbw-") != (root == ENTRY_ROOT):
            continue
        checksum, _, header = record.partition(" ")
        try:
            item = parse_header(header, unit, name, checksum)
            vin = item.pop("vin")
            item["vinBound"] = vin != "-"
            item["vinMatch"] = None if vin == "-" or not body.get("Vin") else vin == vin_tag(body)
            item.pop("renderer")
        except ValueError:
            item = {"id": name, "legacy": True}
        item["path"] = root + "/" + name
        items.append(item)
    return sorted(items, key=lambda x: x.get("created", 0), reverse=True)


def read_snapshot(body, root):
    name, expected = body.get("id"), body.get("digest")
    if (not isinstance(name, str) or not ID.fullmatch(name)
            or name.startswith("tbw-") != (root == ENTRY_ROOT)
            or not isinstance(expected, str) or not SHA.fullmatch(expected)):
        raise ValueError("Select a recorded backup from this head unit.")
    path = root + "/" + name
    command = COMMON + "\nroot=" + shlex.quote(root) + "\nd=" + shlex.quote(path) + "\n" + r"""
[ ! -L "$root" ] && [ ! -L "$d" ] && [ -d "$d" ] || exit 1
for f in "$root/.unit-id" "$d/.snapshot" "$d/.sha256"; do
    [ -f "$f" ] && [ ! -L "$f" ] || exit 1
done
cat "$root/.unit-id" "$d/.sha256" "$d/.snapshot" || exit 1
"""
    lines = remote(body, command).splitlines()
    if len(lines) < 4:
        raise ValueError("Missing backup record.")
    unit, checksum, header, *entries = lines
    computed = hashlib.sha256(("\n".join(lines[2:]) + "\n").encode()).hexdigest()
    if computed != expected or checksum != expected:
        raise ValueError("The backup record changed. Restore blocked.")
    item = parse_header(header, unit, name, checksum)
    live = remote(body, COMMON + "\ninventory " + shlex.join([path, *item["apps"]]))
    if live.splitlines() != entries:
        raise ValueError("Backup contents changed. Restore blocked.")
    item.update(path=path, entries=entries, unit=unit, header=header)
    return item


def export_zip(body, item):
    """Return a verified ZIP for local archival. No import of user-supplied archives."""
    output = io.BytesIO()
    total = 0
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as z:
        for line in item["entries"]:
            if line.startswith("D "):
                z.mkdir(line[2:] + "/")
                continue
            _, expected, executable, name = line.split()
            p = shlex.quote(item["path"] + "/" + name)
            size = int(remote(body, f"wc -c < {p}"))
            total += size
            if size < 0 or total > MAX_EXPORT:
                raise ValueError("This backup exceeds the 64 MiB export limit.")
            encoded = remote(body, f"base64 < {p}")
            raw = base64.b64decode("".join(encoded.split()), validate=True)
            if len(raw) != size or hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError("Export verification failed. No archive was saved.")
            info = zipfile.ZipInfo(name)
            info.external_attr = (0o100755 if executable == "1" else 0o100644) << 16
            z.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("inventory.txt", item["header"] + "\n" + "\n".join(item["entries"]) + "\n")
        z.writestr("SHA256.txt", item["digest"] + "  inventory.txt\n")
    return output.getvalue()
