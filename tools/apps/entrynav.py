"""EntryNav2 beta. Only use a matching ARM Linux profile and its checksum-verified kit."""
from hashlib import sha256
import json
from pathlib import Path
import re
import secrets
import tempfile
from zipfile import BadZipFile

import addon_kit as ak
import bundle
import menus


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


def change(body, chosen, profile, remote_hash, removing=False):
    head, key = body.get("Head") or body.get("head"), body.get("Key") or body.get("key")
    result = {"Ok": False, "Completed": []}
    if not profile.get("Ok") or profile.get("Platform") != "entrynav2":
        return {**result, "Blocked": True, "Result": "A verified EntryNav2 framework pair is required."}
    nonce = secrets.token_hex(12)
    tmp = "/tmp/tbw-entry-" + nonce
    backup = "/var/local/data/EntryNavApps/tbw-" + nonce
    root = "/opt/hmi/data/ro/Plugins"
    lock = "/tmp/tbw-entry.lock"

    def run(cmd, action):
        rc, stdout, stderr = ak._ssh(head, key, cmd)
        if rc:
            raise ValueError(f"{action} failed. {(stderr or stdout)[-350:]}")

    try:
        data = list(payloads(chosen, profile["Release"], body.get("display")))
        run(f"umask 077 && mkdir {lock}", "Acquire EntryNav2 lock")
        try:
            run(f"umask 077 && mkdir {tmp}", "Create staging directory")
            with tempfile.TemporaryDirectory() as local:
                for name, directory, file, raw, digest in data:
                    path = Path(local) / file
                    path.write_bytes(raw)
                    target = f"{tmp}/{file}"
                    if ak._put(head, key, path, target) or remote_hash(head, key, target) != digest:
                        raise ValueError(f"Could not verify staged {name}.")
                    run(f"cd {tmp} && tar -xf {file} && cd {directory} && sh setup.sh check",
                        f"{name} compatibility check")
            run(f"umask 077 && mkdir -p {backup}", "Create backup")
            result["Backup"] = backup
            for name, *_ in data:
                live = root + "/" + ("Bm3Maps" if name == "Bootmod3Suite" else name)
                guard = f"test ! -L {live} && test -f {live}/.installed-by-entrynav-apps"
                if removing:
                    run(guard, f"Check ownership of {name}")
                run(f"if test -e {live} || test -L {live}; then {guard} && cp -R {live} {backup}/; fi",
                    f"Back up {name}")
            operation = "uninstall" if removing else "install"
            for name, directory, *_ in data:
                run(f"cd {tmp}/{directory} && sh setup.sh {operation}", f"{name} {operation}")
                result["Completed"].append(name)
            result["Ok"] = True
            result["Result"] = "EntryNav2 " + operation + " complete. Restart iDrive while parked."
        finally:
            ak._ssh(head, key, f"rm -rf {tmp} && rmdir {lock}")
    except (BadZipFile, KeyError, OSError, ValueError) as exc:
        result["Result"] = f"EntryNav2 stopped. {exc} Completed: {', '.join(result['Completed']) or 'none'}."
    if "Backup" in result:
        result["Result"] += " Backup directory: " + backup
    return result
