"""EntryNav2 beta. Only use a matching ARM Linux profile and its checksum-verified kit."""
from hashlib import sha256
import io
import json
import shlex
import tarfile
from pathlib import Path
import re
import secrets
import tempfile
from zipfile import BadZipFile

import addon_kit as ak
import bundle
import menus
import snapshots


def identify(head, key, remote_hash):
    rc, kernel, _ = ak._ssh(head, key, "uname -sm")
    if rc or not re.match(r"Linux arm", kernel, re.I):
        return None
    hashes = [remote_hash(head, key, "/opt/hmi/lib/lib" + name + "Framework.A.so")
              for name in ("App", "Core")]
    with bundle.archive(menus.ENTRY) as z:
        for p in json.loads(z.read("profiles.json")):
            if hashes == [p["AppSHA256"], p["CoreSHA256"]]:
                return p["Version"]
    return None


def payloads(chosen, version, display):
    if display not in menus.ENTRY_DISPLAYS:
        raise ValueError("Select the confirmed EntryNav2 panel size.")
    if not re.fullmatch(r"[0-9.]+-test\.[0-9]+", version):
        raise ValueError("Unrecognized EntryNav2 profile.")
    folder = "" if display == "1280x480" else display + "/"
    with bundle.archive(menus.ENTRY) as z:
        checks = json.loads(z.read(folder + "SHA256.json"))
        for app in chosen:
            name = app["app"]
            directory = menus.MENUS[name][3] + "-" + version
            file = directory + "-armhf.tar"
            data = z.read(folder + file)
            digest = sha256(data).hexdigest()
            if digest != checks.get(file):
                raise ValueError(f"Invalid EntryNav2 archive for {name}.")
            yield name, directory, file, data, digest


def _expected(name, directory, raw):
    """Files produced by the release's own setup.sh, including its ownership marker."""
    target = snapshots.entry_name(name)
    prefix = directory + "/opt/hmi/data/ro/Plugins/" + target + "/"
    rows = {f"D {target}", f"F {sha256(b'').hexdigest()} 0 {target}/.installed-by-entrynav-apps"}
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        for f in archive:
            if not f.isfile():
                continue
            if f.name.startswith(prefix):
                dest = f.name[len(prefix):]
            elif f.name in (directory + "/MD5SUMS", directory + "/frameworks.md5"):
                dest = f.name.split("/")[-1]
            else:
                continue
            digest = sha256(archive.extractfile(f).read()).hexdigest()
            rows.add(f"F {digest} {int(bool(f.mode & 0o111))} {target}/{dest}")
    return rows


def restore_plan(body, item):
    ids = {snapshots.entry_name(m["app"]): m["app"] for m in menus.items("entrynav")}
    chosen = menus.plan({"mode": "entrynav", "apps": [ids[n] for n in item["apps"]]})
    kits = {snapshots.entry_name(name): _expected(name, directory, raw)
            for name, directory, _, raw, _ in payloads(chosen, item["version"], item["display"])}
    if set().union(*kits.values()) != set(item["entries"]):
        raise ValueError("EntryNav2 requires an exact copy of the bundled release for this display.")
    # Check the current installation too. change() repeats this under the
    # operation lock before running the first kit.
    for name, expected in kits.items():
        _check_previous(name, _state(body, name), expected)
    return chosen


def _check_previous(name, previous, expected):
    if previous and previous != expected:
        raise ValueError(f"{name} differs from the bundled kit. Cannot verify rollback for this selection.")


LOCK = "/tmp/tbw-entry.lock"


def _capture(body, profile, names, operation, backup):
    """Run while holding LOCK. Save all managed folders before the first kit runs."""
    cmd = snapshots.COMMON + snapshots.metadata(body, profile, operation, "entrynav", backup)
    cmd += "set -- " + shlex.join([snapshots.ENTRY_ROOT, snapshots.ENTRY_PLUGINS, backup, *names])
    cmd += r"""
root=$1 live=$2 backup=$3
shift 3
umask 077
[ ! -L "$root" ] && [ ! -L "$live" ] && mkdir -p "$root" && mkdir "$backup" && unit_id || exit 1
saved=
for name in "$@"; do
    dir=$live/$name
    [ ! -L "$dir" ] || exit 1
    [ -e "$dir" ] || continue
    mark=$dir/.installed-by-entrynav-apps
    [ -d "$dir" ] && [ -f "$mark" ] && [ ! -L "$mark" ] || exit 1
    saved="$saved $name"
done
before=$(inventory "$live" $saved) || exit 1
for name in $saved; do cp -Rp "$live/$name" "$backup/" || exit 1; done
after=$(inventory "$backup" $saved) || exit 1
[ "$before" = "$after" ] && seal $saved || exit 1
echo "$before"
"""
    return set(snapshots.remote(body, cmd).splitlines())


def _state(body, name):
    path = snapshots.ENTRY_PLUGINS + "/" + name
    cmd = snapshots.COMMON + f"""
[ ! -L {path} ] || exit 1
if [ -e {path} ]; then inventory {snapshots.ENTRY_PLUGINS} {name} || exit 1; fi
"""
    return set(snapshots.remote(body, cmd).splitlines())


def save(body, profile):
    return change(body, list(menus.items("entrynav")), profile, None, saving=True)


def change(body, chosen, profile, remote_hash, removing=False, *, restore=None, saving=False):
    head, key = body.get("Head") or body.get("head"), body.get("Key") or body.get("key")
    body = dict(body, Head=head, Key=key)
    result = {"Ok": False, "Completed": []}
    if not profile.get("Ok") or profile.get("Platform") != "entrynav2":
        return {**result, "Blocked": True, "Result": "A verified EntryNav2 framework pair is required."}
    nonce = secrets.token_hex(12)
    tmp = "/tmp/tbw-entry-" + nonce
    backup = snapshots.ENTRY_ROOT + "/tbw-" + nonce
    operation = "save" if saving else "restore" if restore else "remove" if removing else "install"
    locked = staged = False
    attempted = []
    prior, expected, kits = {}, {}, {}

    def run(cmd, action):
        rc, stdout, stderr = ak._ssh(head, key, cmd)
        if rc:
            raise ValueError(f"{action} failed. {(stderr or stdout)[-350:]}")

    def apply(name, uninstall):
        action = "uninstall" if uninstall else "install"
        run(f"cd {tmp}/{kits[name]} && sh setup.sh {action}", f"{name} {action}")
        if _state(body, name) != (set() if uninstall else expected[name]):
            raise ValueError(f"Could not verify {name} after {action}.")

    try:
        if body.get("display") not in menus.ENTRY_DISPLAYS:
            raise ValueError("Confirm the EntryNav2 display size.")
        data = [] if saving else list(payloads(chosen, profile["Release"], body["display"]))
        names = [snapshots.entry_name(app["app"]) for app in chosen]
        run(f"umask 077 && command -v rmdir >/dev/null && mkdir {LOCK}", "Acquire EntryNav2 lock")
        locked = True
        if restore:
            current = snapshots.read_snapshot(body, snapshots.ENTRY_ROOT)
            if current["digest"] != restore["digest"]:
                raise ValueError("Backup changed. Identify the unit again.")
        if data:
            run(f"umask 077 && mkdir {tmp}", "Create staging directory")
            staged = True
            with tempfile.TemporaryDirectory() as local:
                for app, directory, file, raw, digest in data:
                    name = snapshots.entry_name(app)
                    expected[name] = _expected(app, directory, raw)
                    kits[name] = directory
                    path = Path(local) / file
                    path.write_bytes(raw)
                    target = f"{tmp}/{file}"
                    if ak._put(head, key, path, target) or remote_hash(head, key, target) != digest:
                        raise ValueError(f"Could not verify staged {name}.")
                    run(f"cd {tmp} && tar -xf {file} && cd {directory} && sh setup.sh check",
                        f"{name} compatibility check")
        saved = _capture(body, profile, names, operation, backup)
        if saved:
            result["Backup"] = backup
        if saving and not saved:
            raise ValueError("No managed EntryNav2 folders were found.")
        for name in kits:
            prior[name] = {line for line in saved if line.split()[-1].split("/")[0] == name}
            if removing and not prior[name]:
                raise ValueError(f"{name} is missing. Check the installed selection.")
            if restore or len(kits) > 1:
                _check_previous(name, prior[name], expected[name])
        for name in kits:
            if _state(body, name) != prior[name]:
                raise ValueError(f"{name} changed during staging.")
            attempted.append(name)
            apply(name, removing)
            result["Completed"].append(name)
        result["Ok"] = True
        result["Result"] = ("EntryNav2 backup verified." if saving else
                            f"EntryNav2 {operation} verified. Restart iDrive while parked.")
    except (BadZipFile, KeyError, OSError, ValueError, tarfile.TarError) as exc:
        result["Result"] = f"EntryNav2 stopped. {exc}"
        if attempted:
            # Only run the verified kit. Never execute setup code from a saved folder.
            pending = []
            for name in reversed(attempted):
                try:
                    current = _state(body, name)
                    if current != prior[name]:
                        if prior[name] and prior[name] != expected[name]:
                            raise ValueError("Different original release")
                        apply(name, not prior[name])
                except (OSError, ValueError):
                    pending.append(name)
            result["RollbackVerified"] = not pending
            result["Result"] += (" Inspect before restarting: " + ", ".join(pending) + "."
                                 if pending else " Original plugin folders verified after rollback.")
    finally:
        if locked:
            cleanup = (f"rm -rf {tmp} && " if staged else "") + f"rmdir {LOCK}"
            if ak._ssh(head, key, cleanup)[0]:
                result["Ok"] = False
                result["Result"] += " Cleanup failed. Inspect the lock before retrying."
    if "Backup" in result:
        result["Result"] += " Backup directory: " + backup
    return result
