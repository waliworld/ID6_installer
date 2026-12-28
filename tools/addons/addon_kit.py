#!/usr/bin/env python3
"""Install the versioned community kits included with the Toolbox."""
from __future__ import annotations
import argparse
import hashlib
import tempfile
import zipfile
import json
import re
import secrets
import shlex
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import bundle

MANIFEST = HERE / "addons.json"
MARK_DIR = "/var/opt/tbw-addons"  # on-device: install markers + backup pointers


def _load() -> dict:
    try:
        return json.loads(MANIFEST.read_text())
    except (OSError, ValueError):
        return {}


def _ssh(head, key, remote, timeout=40, *, binary=False):
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=accept-new",
           "-o", "ConnectTimeout=12"]
    if key:
        cmd += ["-i", key]
    cmd += [f"root@{head}", remote]
    try:
        p = subprocess.run(cmd, capture_output=True, text=not binary, timeout=timeout)
        if binary:
            return p.returncode, p.stdout, p.stderr.decode(errors="replace").strip()
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"
    except OSError as e:
        return 127, "", str(e)


def _put(head, key, local: Path, remote: str, timeout=240) -> int:
    """Stream a local file to the HU over the SSH shell ('cat > remote').
    Works even when the head unit has no scp (NBT Evo ships without it)."""
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=accept-new"]
    if key:
        cmd += ["-i", key]
    cmd += [f"root@{head}", f"cat > {shlex.quote(remote)}"]
    try:
        with open(local, "rb") as f:
            p = subprocess.run(cmd, stdin=f, capture_output=True, timeout=timeout)
        return p.returncode
    except (OSError, subprocess.TimeoutExpired):
        return 127


def _upload_tree(head, key, kit: Path, dest: str) -> tuple[bool, str]:
    """Upload a whole kit folder to dest/payload, creating dirs, via _put."""
    base = f"{dest}/payload"
    if _ssh(head, key, f"mkdir {shlex.quote(base)}")[0] != 0:
        return False, kit.name
    for p in sorted(kit.rglob("*")):
        rel = p.relative_to(kit).as_posix()
        rpath = f"{base}/{rel}"
        if p.is_symlink():
            return False, rel
        if p.is_dir():
            if _ssh(head, key, f"mkdir -p {shlex.quote(rpath)}")[0] != 0:
                return False, rel
        else:
            parent = rpath.rsplit("/", 1)[0]
            if (not p.is_file() or _ssh(head, key, f"mkdir -p {shlex.quote(parent)}")[0] != 0
                    or _put(head, key, p, rpath) != 0):
                return False, rel
            rc, digest, _ = _ssh(head, key, "sha256sum " + shlex.quote(rpath))
            if rc or digest.split()[:1] != [hashlib.sha256(p.read_bytes()).hexdigest()]:
                return False, rel
    return True, base


def _reach(head, key) -> bool:
    if not head:
        return False
    rc, out, _ = _ssh(head, key, "echo ok")
    return rc == 0 and out == "ok"


def _hu_platform(head, key) -> tuple[str, str]:
    """Identify the CONNECTED unit from the car itself, so an add-on can't be
    installed to the wrong head unit. Returns (platform, firmware_string)."""
    rc, fw, _ = _ssh(head, key, "cat /opt/sys/etc/nbt_version.txt 2>/dev/null")
    if rc != 0 or not fw:
        rc, fw, _ = _ssh(head, key, "uname -a")
        if rc != 0:
            return "unknown", ""
    f = (fw or "").upper()
    if "NBTEVO_" in f or "NBT EVO" in f:
        return "nbt_evo", fw
    if "ENTRYEVO" in f or "ENTRYNAV" in f or "HU_ENTRY" in f:
        return "entrynav2", fw
    if "LINUX" in f and "ARM" in f:
        rc, _, _ = _ssh(head, key, "test -d /opt/hmi/data/ro/Plugins && test -f /opt/hmi/lib/libAppFramework.A.so")
        if rc == 0:
            return "entrynav2", fw
    return "unknown", fw


# ---------------------------------------------------------------- list/status
def do_list(_a) -> dict:
    items = []
    versions = bundle.manifest()["releases"]
    for aid, m in _load().get("addons", {}).items():
        items.append({
            "id": aid, "name": m.get("name", aid), "desc": m.get("desc", ""),
            "license": m.get("license", "?"), "credit": m.get("credit", ""),
            "requires": m.get("requires", []), "needs_kit": False, "version": versions[aid],
            "platform": m.get("platform", "nbt_evo"),
            "source": m.get("source", ""), "ready": bool(m.get("steps")),
        })
    return {"Ok": True, "Addons": items}


def do_status(a) -> dict:
    m = _load().get("addons", {}).get(a.id)
    if not m:
        return {"Ok": False, "Result": f"Unknown add-on '{a.id}'."}
    if not _reach(a.head, a.key):
        return {"Ok": False, "Result": f"Could not reach root@{a.head}. Enable SSH first."}
    rc, out, _ = _ssh(a.head, a.key, f"cat {MARK_DIR}/{shlex.quote(a.id)}.installed 2>/dev/null")
    if rc not in (0, 1):
        return {"Ok": False, "Result": f"Could not read the install marker for {a.id}."}
    installed = rc == 0 and bool(out)
    return {"Ok": True, "Installed": installed, "Backup": out if installed else None,
            "Result": f"{m.get('name', a.id)}: " + ("installed" if installed else "not installed")
            + (f" (backup: {out})" if out else "")}


# -------------------------------------------------------------------- install
def unpack_kit(aid, folder):
    """Verify the whole release before writing any kit files to the private temp folder."""
    with bundle.archive(f"community/{aid}.zip") as z:
        for name in z.namelist():
            if not all(re.fullmatch(r"[a-zA-Z0-9_.-]+", part) and part not in (".", "..")
                       for part in name.split("/")):
                raise ValueError(f"Unexpected path in {aid}.")
            dest = folder / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as f:
                f.write(z.read(name))
    # These two upstream USB recipes locate their input using /mnt/umass*.
    # Redirect only that lookup to the directory staged by the toolbox.
    if aid in ("aa-menu-tile", "idrive-plus-plugins"):
        tile = aid == "aa-menu-tile"
        script = folder / ("install-boot.sh" if tile else "00-installa.sh")
        text = script.read_text(encoding="utf-8")
        start = text.index('U=""\nfor d in /mnt/umass*')
        end = text.index("W=/opt/conn/" if tile else "P=/opt/hmi/", start)
        text = text[:start] + ('S=.\n' if tile else 'U=.\n') + text[end:]
        if not tile:
            text = text.replace('/mnt/$U/', './')
        script.write_bytes(text.encode())


def do_install(a) -> dict:
    if not _load().get("addons", {}).get(a.id):
        return {"Ok": False, "Result": "Unknown add-on."}
    if a.kit:
        return _install(a, Path(a.kit))
    try:
        with tempfile.TemporaryDirectory() as folder:
            kit = Path(folder)
            unpack_kit(a.id, kit)
            return _install(a, kit)
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as exc:
        return {"Ok": False, "Result": f"Cannot prepare the bundled add-on. {exc}"}


def _run_steps(a, m, stage, backup, removing=False):
    log = []
    brand = getattr(a, "brand", "bmw")
    if brand not in ("bmw", "mini", "supra"):
        return False, ["Unknown iDrive Plus companion."]
    rc, _, err = _ssh(a.head, a.key, m["remount"])
    if rc:
        return False, [err or "Could not mount the installation volume."]
    ok = True
    nonce = secrets.token_hex(8)
    try:
        for raw in m["remove_steps" if removing else "steps"]:
            remote = raw.format(stage=shlex.quote(stage), backup=shlex.quote(backup),
                                mark=MARK_DIR, id=a.id, nonce=nonce, brand=brand)
            rc, out, err = _ssh(a.head, a.key, remote, timeout=60)
            log.append((out or err or f"Step returned {rc}")[-600:])
            if rc:
                ok = False
                break
    finally:
        if _ssh(a.head, a.key, m["restore_mount"])[0]:
            ok = False
            log.append("Could not confirm read-only mount. Inspect the unit before restarting.")
    return ok, log


def _install(a, kit) -> dict:
    data = _load().get("addons", {})
    m = data.get(a.id)
    if not m:
        return {"Ok": False, "Result": f"Unknown add-on '{a.id}'."}
    if not m.get("steps"):
        return {"Ok": False, "Pending": True,
                "Result": f"'{a.id}' has no verified install steps yet. Add them to addons.json "
                          "after confirming on a reference car. Nothing was written."}

    files = m.get("files", [])
    if not kit or not kit.is_dir():
        return {"Ok": False, "Result": f"Stage this add-on's release into a kit folder and pass --kit. "
                                        f"Expected files: {', '.join(files) or '(see addons.json source)'}"}
    missing = [f for f in files if not (kit / f).is_file() or (kit / f).is_symlink()]
    if missing:
        return {"Ok": False, "Result": f"Kit is incomplete; missing: {', '.join(missing)}. "
                                        f"Download them from {m.get('source','the project release')}."}

    if not _reach(a.head, a.key):
        return {"Ok": False, "Result": f"Could not reach root@{a.head}. Enable SSH first and confirm the IP."}

    # HARD GUARD: never install an add-on to the wrong head unit.
    want = m.get("platform", "nbt_evo")
    detected, fw = _hu_platform(a.head, a.key)
    if detected != want:
        return {"Ok": False, "Platform": detected, "Blocked": True,
                "Result": f"{m.get('name', a.id)} requires {want}. The connected unit was identified "
                          f"as {detected} ({fw or 'unknown firmware'})."}

    # Prerequisite check (e.g. Android Auto base must be present for the tile).
    if m.get("verify"):
        rc, _, _ = _ssh(a.head, a.key, m["verify"])
        if rc != 0:
            return {"Ok": False, "Blocked": True,
                    "Result": f"Prerequisite missing for '{m.get('name', a.id)}': "
                              + m.get("verify_hint", "a required component was not found") + ". Install "
                              + (", ".join(m.get("requires", [])) or "the prerequisite") + " first. Nothing was written."}

    warnings = [f"Platform confirmed: {detected}."]
    for req in m.get("requires", []):
        warnings.append(f"Requires '{req}'.")

    # 1) workspace + backup
    operation = f"{a.id}.{secrets.token_hex(8)}"
    bdir = f"{MARK_DIR}/{operation}"
    needs_stage_for_removal = any("{stage}" in step for step in m.get("remove_steps", []))
    stage = f"{bdir}/kit" if needs_stage_for_removal else f"/tmp/tbw-{operation}"
    rc, _, _ = _ssh(a.head, a.key, f"umask 077 && mkdir -p {MARK_DIR} && mkdir {bdir} && mkdir {stage}")
    if rc != 0:
        return {"Ok": False, "Result": "Could not create an on-device workspace/backup; aborted before writing."}
    for p in m.get("backup_paths", []):
        path = shlex.quote(p)
        rc, _, _ = _ssh(a.head, a.key, f"if [ -e {path} ] || [ -L {path} ]; then cp -a {path} {bdir}/; fi")
        if rc != 0:
            return {"Ok": False, "Backup": bdir, "Result": f"Could not back up {p}. Installation stopped."}

    # 2) push the kit over the SSH shell (no scp needed on the HU)
    if m.get("upload") == "dir":
        ok_u, info = _upload_tree(a.head, a.key, kit, stage)
        if not ok_u:
            return {"Ok": False, "Backup": bdir, "Result": f"Upload of {info} failed; nothing installed."}
        stage = info
    else:
        for f in files:
            if _put(a.head, a.key, kit / f, f"{stage}/{Path(f).name}") != 0:
                return {"Ok": False, "Backup": bdir, "Result": f"Upload of {f} failed; nothing installed."}

    if m.get("preflight"):
        rc, out, err = _ssh(a.head, a.key, m["preflight"].format(stage=shlex.quote(stage)), timeout=70)
        if rc or "@block|" in out + err or "@ok|" not in out + err:
            return {"Ok": False, "Blocked": True, "Result": "Compatibility not confirmed. " + (out + err)[-600:]}
    ok, log = _run_steps(a, m, stage, bdir)

    # 4) record install marker
    if ok:
        ok = _ssh(a.head, a.key, f"printf %s {shlex.quote(bdir)} > {MARK_DIR}/{shlex.quote(a.id)}.installed")[0] == 0

    return {"Ok": ok, "Backup": bdir, "Warnings": warnings,
            "Result": (f"{m.get('name', a.id)} installed. Restart iDrive (hold power ~30s) and verify on the car."
                       if ok else f"Install stopped. Check backup {bdir}. " + (log[-1] if log else "")),
            "Log": log}


# --------------------------------------------------------------------- remove
def do_remove(a) -> dict:
    m = _load().get("addons", {}).get(a.id)
    if not m:
        return {"Ok": False, "Result": f"Unknown add-on '{a.id}'."}
    if not _reach(a.head, a.key):
        return {"Ok": False, "Result": f"Could not reach root@{a.head}. Enable SSH first."}
    detected, _ = _hu_platform(a.head, a.key)
    if detected != m.get("platform", "nbt_evo"):
        return {"Ok": False, "Blocked": True, "Result": f"Removal blocked on platform {detected}."}
    steps = m.get("remove_steps", [])
    status = do_status(a)
    if not steps or not status.get("Installed"):
        return {"Ok": False, "Result": f"No recorded installation with removal steps for {a.id}."}
    stage = ""
    if any("{stage}" in step for step in steps):
        backup = status["Backup"]
        if not re.fullmatch(re.escape(f"{MARK_DIR}/{a.id}.") + r"[0-9a-f]{16}", backup):
            return {"Ok": False, "Backup": backup,
                    "Result": "This installation predates persistent removal kits. Use the add-on's removal instructions."}
        stage = f"{backup}/kit/payload"
        if _ssh(a.head, a.key, f"test -d {shlex.quote(stage)}")[0] != 0:
            return {"Ok": False, "Backup": backup, "Result": "The saved removal kit is missing."}
    if a.id == "nbt-aad":
        for dependency in ("aa-menu-tile", "idrive-plus-plugins"):
            rc, _, _ = _ssh(a.head, a.key, f"test ! -f {MARK_DIR}/{dependency}.installed")
            if rc:
                return {"Ok": False, "Result": f"Remove {dependency} before removing Android Auto."}
    ok, log = _run_steps(a, m, stage, status["Backup"], removing=True)
    if ok:
        ok = _ssh(a.head, a.key, f"rm -f {MARK_DIR}/{shlex.quote(a.id)}.installed")[0] == 0
    return {"Ok": ok, "Result": (f"{m.get('name', a.id)} removed; restart iDrive to finish."
                                  if ok else "Remove step failed; see Log."),
            "Log": log}


def main() -> int:
    ap = argparse.ArgumentParser(description="iDrive Toolbox add-on installer")
    ap.add_argument("cmd", choices=["list", "status", "install", "remove"])
    ap.add_argument("--id")
    ap.add_argument("--kit")
    ap.add_argument("--head")
    ap.add_argument("--key")
    a = ap.parse_args()
    fn = {"list": do_list, "status": do_status, "install": do_install, "remove": do_remove}[a.cmd]
    if a.cmd != "list" and (not a.id or not a.head):
        print(json.dumps({"Ok": False, "Result": "need --id and --head"}))
        return 2
    print(json.dumps(fn(a)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
