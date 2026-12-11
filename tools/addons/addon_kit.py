#!/usr/bin/env python3
"""
addon_kit.py - TunedByWali reusable add-on installer for NBT-Evo / EntryNav2.

Installs community HU add-ons (Android Auto, the AA main-menu tile, iDrive Plus
plugins, EntryNav2 AA) over the root SSH the toolbox enables - deploy, back up,
boot-hook, verify, and cleanly remove. It adapts each project's USB install flow
to a direct SSH push (no USB stick needed).

NO third-party binaries are redistributed here. Each add-on is installed from a
*kit* directory you stage from that project's own release (see addons.json
`source`). The manifest encodes the known, published install steps; the files
come from the author. Credits and licenses: ../../NOTICES.md.

CLI (also importable by toolbox.py):
    python -I addon_kit.py list
    python -I addon_kit.py status  --id <id> --head <ip> [--key K]
    python -I addon_kit.py install --id <id> --kit <dir> --head <ip> [--key K]
    python -I addon_kit.py remove  --id <id> --head <ip> [--key K]

Safety: install always backs up every target path first (timestamped, on-device),
writes a removal marker, and refuses to proceed if the kit is incomplete or SSH
is unreachable. Nothing is written without a complete kit and a reachable unit.
"""
from __future__ import annotations
import argparse
import json
import re
import secrets
import shlex
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "addons.json"
MARK_DIR = "/var/opt/tbw-addons"  # on-device: install markers + backup pointers


def _load() -> dict:
    try:
        return json.loads(MANIFEST.read_text())
    except (OSError, ValueError):
        return {}


def _ssh(head, key, remote, timeout=40):
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=accept-new",
           "-o", "ConnectTimeout=12"]
    if key:
        cmd += ["-i", key]
    cmd += [f"root@{head}", remote]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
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
    return "unknown", fw


# ---------------------------------------------------------------- list/status
def do_list(_a) -> dict:
    items = []
    for aid, m in _load().get("addons", {}).items():
        items.append({
            "id": aid, "name": m.get("name", aid), "desc": m.get("desc", ""),
            "license": m.get("license", "?"), "credit": m.get("credit", ""),
            "requires": m.get("requires", []), "needs_kit": True,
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
def do_install(a) -> dict:
    data = _load().get("addons", {})
    m = data.get(a.id)
    if not m:
        return {"Ok": False, "Result": f"Unknown add-on '{a.id}'."}
    if not m.get("steps"):
        return {"Ok": False, "Pending": True,
                "Result": f"'{a.id}' has no verified install steps yet. Add them to addons.json "
                          "after confirming on a reference car. Nothing was written."}

    kit = Path(a.kit) if a.kit else None
    files = m.get("files", [])
    if not kit or not kit.is_dir():
        return {"Ok": False, "Result": f"Stage this add-on's release into a kit folder and pass --kit. "
                                        f"Expected files: {', '.join(files) or '(see addons.json source)'}"}
    missing = [f for f in files if not (kit / f).exists() or (kit / f).is_symlink()]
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
    _ssh(a.head, a.key, m.get("remount", "mount -o remount rw /net/hu-omap/fs/sda0 2>/dev/null; true"))
    rc, _, _ = _ssh(a.head, a.key, f"mkdir -p {MARK_DIR} && mkdir {bdir} && mkdir {stage}")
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

    # 3) run verified install steps
    ok, log = True, []
    for raw in m["steps"]:
        remote = raw.format(stage=shlex.quote(stage), backup=shlex.quote(bdir))
        rc, out, err = _ssh(a.head, a.key, remote, timeout=60)
        log.append(f"$ {remote}\n{out or err}".strip())
        if rc != 0:
            ok = False
            log.append(f"! step failed rc={rc}")
            break

    # 4) record install marker
    if ok:
        ok = _ssh(a.head, a.key, f"printf %s {shlex.quote(bdir)} > {MARK_DIR}/{shlex.quote(a.id)}.installed")[0] == 0

    return {"Ok": ok, "Backup": bdir, "Warnings": warnings,
            "Result": (f"{m.get('name', a.id)} installed. Restart iDrive (hold power ~30s) and verify on the car."
                       if ok else f"Install step failed; restore from the backup at {bdir}."),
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
    _ssh(a.head, a.key, m.get("remount", "mount -o remount rw /net/hu-omap/fs/sda0 2>/dev/null; true"))
    ok, log = True, []
    for raw in steps:
        rc, out, err = _ssh(a.head, a.key, raw.format(mark=MARK_DIR, stage=stage), timeout=60)
        log.append(f"$ {raw}\n{out or err}".strip())
        if rc != 0:
            ok = False
            break
    if ok:
        ok = _ssh(a.head, a.key, f"rm -f {MARK_DIR}/{shlex.quote(a.id)}.installed")[0] == 0
    return {"Ok": ok, "Result": (f"{m.get('name', a.id)} removed; restart iDrive to finish."
                                  if ok else "Remove step failed; see Log."),
            "Log": log}


def main() -> int:
    ap = argparse.ArgumentParser(description="TunedByWali add-on installer")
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
