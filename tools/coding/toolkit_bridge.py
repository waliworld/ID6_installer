#!/usr/bin/env python3
"""
toolkit_bridge.py - bridge from iDrive Toolbox to the vendored MIT
nbt-evo-toolkit (third_party/nbt-evo-toolkit), which provides the real
CODING and FSC engines.

This replaces the earlier 'gated placeholder' CarPlay path with the toolkit's
honest mechanism:
  - full-screen / feature coding: the toolkit signs coding so it survives reboot
    (capabilities/coding) - 1481 mapped params incl. the CarPlay coding bit.
  - CarPlay (and other) FSC: the toolkit's blobB trust-anchor model
    (capabilities/fsc) - mint/verify run locally; the car-write (blobB patch +
    storeFSC apply) are the toolkit's documented runbooks.

HONEST BOUNDARY
  - Minting / verifying / self-test / catalog run offline here (no car).
  - Coding/FSC *writes* need the operator's own PSdZData and the toolkit's
    owner-VIN consent gate (NBTEVO_OWN_VIN == connected car's VIN), and a car.
    The bridge passes those through; it never bypasses the gate.
See docs/CODING_FSC.md. Credits/license: NOTICES.md (toolkit is MIT).
"""
from __future__ import annotations
import os
import hashlib
import json
import re
import subprocess
import tempfile
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOLKIT = Path(os.environ.get("NBTEVO_TOOLKIT", REPO / "third_party" / "nbt-evo-toolkit"))
FSC_TOOL = TOOLKIT / "capabilities" / "fsc" / "tools" / "fsc.py"
CATALOG = TOOLKIT / "capabilities" / "fsc" / "catalog.md"


def present() -> bool:
    return FSC_TOOL.exists()


def _env(body: dict | None = None) -> dict:
    e = dict(os.environ)
    e["PYTHONPATH"] = str(TOOLKIT) + os.pathsep + e.get("PYTHONPATH", "")
    # Owner-consent: set NBTEVO_OWN_VIN only when the operator confirmed authorization
    # for this VIN (the toolkit still re-checks it against the connected car on writes).
    if body and body.get("Authorized") and body.get("OwnVin"):
        e["NBTEVO_OWN_VIN"] = str(body["OwnVin"]).strip().upper()
    return e


def _run(args: list[str], timeout=60, body: dict | None = None):
    # Frozen build: re-invoke the app with --run-tool (no python interpreter present).
    # Resolve `-m a.b.c` to the toolkit file and run it by path (more robust than
    # run_module inside a frozen app).
    if getattr(sys, "frozen", False):
        if args and args[0] == "-m":
            modfile = str(TOOLKIT / (args[1].replace(".", "/") + ".py"))
            cmd = [sys.executable, "--run-tool", "path", modfile, *args[2:]]
        else:
            cmd = [sys.executable, "--run-tool", "path", *args]
    else:
        cmd = [sys.executable, *args]
    try:
        p = subprocess.run(cmd, cwd=str(TOOLKIT), env=_env(body),
                           capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except subprocess.TimeoutExpired:
        return 124, "", "timed out"
    except OSError as e:
        return 127, "", str(e)


def _missing() -> dict:
    return {"Ok": False, "Result": "nbt-evo-toolkit not found. Expected at third_party/nbt-evo-toolkit "
            "or $NBTEVO_TOOLKIT. It's MIT-licensed; vendored with this toolbox."}


# ------------------------------------------------------------- local (no car)
def fsc_selftest(_body=None) -> dict:
    if not present():
        return _missing()
    rc, out, err = _run(["-m", "capabilities.fsc.validate.check_fsc"], timeout=60)
    text = (out + "\n" + err).strip()
    return {"Ok": rc == 0, "Result": ("FSC engine self-test passed (mint/verify/modulus-recovery)."
            if rc == 0 else "FSC self-test failed.") + ("\n" + text[-600:] if text else "")}


def fsc_catalog(_body=None) -> dict:
    if not CATALOG.exists():
        return _missing()
    feats = []
    for line in CATALOG.read_text(errors="ignore").splitlines():
        m = re.match(r"\|\s*`?(0x[0-9A-Fa-f]+)`?\s*\|\s*([0-9]+)?\s*\|\s*\**([^|*]+?)\**\s*\|\s*([^|]*)\|", line)
        if m:
            feats.append({"appno": m.group(1), "swid": (m.group(2) or "").strip(),
                          "name": m.group(3).strip(), "note": m.group(4).strip()})
    return {"Ok": bool(feats), "Features": feats}


def fsc_keygen(body: dict) -> dict:
    if not present():
        return _missing()
    outdir = Path(body.get("dir") or (REPO / "fsc-keys"))
    outdir.mkdir(parents=True, exist_ok=True)
    key, blob = outdir / "owner_key.json", outdir / "owner_blobB.bin"
    rc, out, err = _run([str(FSC_TOOL), "keygen", "-o", str(key), "--blobb", str(blob)])
    return {"Ok": rc == 0, "Key": str(key), "Blobb": str(blob),
            "Result": (out or "owner trust anchor generated") if rc == 0 else (err or "keygen failed")}


def fsc_mint(body: dict) -> dict:
    if not present():
        return _missing()
    appno = body.get("appno", "0x0143")
    key = body.get("key") or str(REPO / "fsc-keys" / "owner_key.json")
    if not Path(key).exists():
        return {"Ok": False, "Result": f"No owner key at {key}. Run fsc-keygen first (your root of trust)."}
    out = body.get("out") or str(REPO / "fsc-keys" / f"feature_{appno}.fsc")
    rc, so, se = _run([str(FSC_TOOL), "mint", "--key", key, "--appno", appno, "-o", out])
    return {"Ok": rc == 0, "Fsc": out if rc == 0 else None,
            "Result": (so or f"minted {appno}") if rc == 0 else (se or "mint failed")}


# ------------------------------------------------------------- car (gated)
def _toolkit_mod(mod: str, body: dict) -> dict:
    """Run a car-touching coding tool; surfaces the toolkit's own gate messages."""
    if not present():
        return _missing()
    head = body.get("Head") or body.get("head")
    if not head:
        return {"Ok": False, "Result": "Head unit IP required."}
    args = ["-m", mod, "--host", head]
    if body.get("out"):
        args += ["-o", body["out"]]
    rc, out, err = _run(args, timeout=90, body=body)
    text = (out + "\n" + err).strip()
    if "NBTEVO_OWN_VIN" in text or "consent" in text.lower():
        return {"Ok": False, "Gated": True,
                "Result": "Blocked by the toolkit's owner-consent gate: set NBTEVO_OWN_VIN to the VIN of "
                          "the car you own/are authorized to modify (must match the connected car). " + text[-300:]}
    if rc != 0 and ("Traceback" in text or "Error" in text or "refused" in text.lower() or "timed out" in text):
        last = next((ln for ln in reversed(text.splitlines()) if ln.strip()), "")
        return {"Ok": False,
                "Result": "Coding read needs a reachable car over ENET (and, for key recovery, your PSdZData "
                          "and NBTEVO_OWN_VIN). Toolkit reported: " + last[-200:]}
    return {"Ok": rc == 0, "Result": text[-900:] or ("done" if rc == 0 else "no output")}


def coding_identify(body: dict) -> dict:
    return _toolkit_mod("capabilities.coding.tools.identify_btld", body)


def _check_ncd(path):
    """Check the S-record container only. This does not validate a vehicle signature."""
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 8 * 1024 * 1024:
        raise ValueError("Missing, empty or oversized coding file.")
    data = path.read_bytes()
    count = 0
    for line in data.decode("ascii").splitlines():
        line = line.strip()
        if not line:
            continue
        if not re.fullmatch(r"S[012356789](?:[A-Fa-f0-9]{2})+", line):
            raise ValueError("Invalid S-record format.")
        record = bytes.fromhex(line[2:])
        minimum = {"0": 3, "1": 3, "2": 4, "3": 5, "5": 3, "6": 4, "7": 5, "8": 4, "9": 3}[line[1]]
        if record[0] < minimum or len(record) != record[0] + 1 or sum(record) % 256 != 255:
            raise ValueError("Invalid S-record length or checksum.")
        if line[1] in "123":
            count += record[0] - minimum
    if not count:
        raise ValueError("No coding data records found.")
    return hashlib.sha256(data).hexdigest()


def coding_history(body):
    items = []
    root = Path.home() / "iDrive Toolbox" / "Backups"
    if root.is_symlink():
        return {"Ok": False, "Result": "Check the local backup directory."}
    for path in root.glob("coding-*/coding-backup.ncd"):
        if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
            continue
        item = {"path": str(path), "state": "Unreadable"}
        try:
            item["created"] = int(path.stat().st_mtime)
            digest = _check_ncd(path)
            item["sha256"] = digest
            record = path.with_suffix(".json")
            if not record.exists():
                item["state"] = "Structure checked · Original checksum unavailable"
            elif not record.is_symlink() and record.stat().st_size < 2048:
                info = json.loads(record.read_bytes())
                if isinstance(info, dict):
                    item["state"] = "Checksum matched" if info.get("sha256") == digest else "Checksum changed"
                    if re.fullmatch("[A-HJ-NPR-Z0-9]{4}", str(info.get("vinSuffix", ""))):
                        item["vinSuffix"] = info["vinSuffix"]
        except (OSError, ValueError):
            item["state"] = "File or checksum record failed validation"
        items.append(item)
    return {"Ok": True, "Items": sorted(items, key=lambda i: i.get("created", 0), reverse=True)}


def coding_backup(body: dict) -> dict:
    body = dict(body)
    if not (body.get("Head") or body.get("head")):
        return {"Ok": False, "Result": "Head unit IP required."}
    try:
        default_location = not body.get("out")
        if not default_location:
            path = Path(body["out"]).expanduser().resolve()
            if path.exists():
                return {"Ok": False, "Result": "Choose a new backup path. The existing file was preserved."}
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        else:
            root = Path.home() / "iDrive Toolbox" / "Backups"
            root.mkdir(mode=0o700, parents=True, exist_ok=True)
            path = Path(tempfile.mkdtemp(prefix="coding-", dir=root)) / "coding-backup.ncd"
        body["out"] = str(path)
        result = _toolkit_mod("capabilities.coding.tools.read_coding", body)
        if not result["Ok"]:
            return result
        digest = _check_ncd(path)
        if default_location:
            vin = str(body.get("OwnVin", "")).upper()
            info = {"sha256": digest}
            if re.fullmatch("[A-HJ-NPR-Z0-9]{17}", vin):
                info["vinSuffix"] = vin[-4:]
            with path.with_suffix(".json").open("x", encoding="utf-8") as index:
                json.dump(info, index)
        return {**result, "Backup": str(path), "SHA256": digest}
    except (OSError, ValueError) as exc:
        return {"Ok": False, "Result": f"Cannot save or verify the coding backup. {exc}"}


DEFS = TOOLKIT / "capabilities" / "coding" / "definitions" / "cafd_00001ef6_definitions.json"
import json as _json


def resolve_token(token: str) -> dict | None:
    """Map a coding token (e.g. CARPLAY_FULLSCREEN) to its coordinate from the toolkit
    definitions. Reference CAFD 00001EF6 — RE-VERIFY for a unit whose CAFD differs."""
    if not DEFS.exists():
        return None
    try:
        for o in _json.loads(DEFS.read_text()):
            if str(o.get("token", "")).upper() == token.upper():
                mask = str(o.get("mask", "0"))
                mval = int(mask[:-1], 2) if mask.endswith("b") else int(mask, 0)
                field = str(o.get("field", ""))
                shift = int(re.sub(r"\D", "", field) or 0) if field.startswith("bit") else 0
                return {"token": o["token"], "name": o.get("name"), "dg": str(o.get("dg")),
                        "byte": o.get("byte"), "mask": hex(mval), "shift": shift,
                        "values": o.get("values", {}), "confidence": o.get("confidence"),
                        "fa_gate": o.get("fa_gate")}
    except (ValueError, OSError, KeyError):
        return None
    return None


def coding_set(body: dict) -> dict:
    """Resolve a coding token to its coordinate, enforce a backup, and return the exact
    verified write sequence. Does NOT auto-commit: coding writes need your PSdZData, the
    recovered signing key, your L3 key, and the owner-VIN consent gate (the toolkit enforces
    all of these on the actual write). Full-screen CarPlay = CARPLAY_FULLSCREEN; CarPlay
    enable bit = CARPLAY_SWT."""
    if not present():
        return _missing()
    token = body.get("token", "CARPLAY_FULLSCREEN")
    value = int(body.get("value", 1))
    head = body.get("Head") or body.get("head")
    r = resolve_token(token)
    if not r:
        return {"Ok": False, "Result": f"Coding token '{token}' not found in the reference definitions."}
    setarg = f"0x{r['dg']},{r['byte']},{value},{r['mask']},{r['shift']}"

    # Enforce read/backup first (write-proofing).
    backup = None
    if head:
        b = coding_backup(dict(body, Head=head))
        if not b.get("Ok") or not b.get("Backup"):
            return {"Ok": False, "Result": "Coding backup failed. " + b.get("Result", "")}
        backup = b["Backup"]

    plan = [
        "python -m capabilities.coding.tools.recover_key --btld <BTLD> -o key.json   # from YOUR PSdZData, once",
        "python -m capabilities.coding.tools.read_coding --host <HU> -o backup.ncd    # backup (done if car reachable)",
        f"python -m capabilities.coding.tools.sign_ncd backup.ncd modified.ncd --key key.json --set {setarg}",
        "python -m capabilities.coding.tools.write_coding --host <HU> --ncd modified.ncd --key key.json --l3-key <L3>  # rehearse",
        "python -m capabilities.coding.tools.write_coding --host <HU> --ncd modified.ncd --key key.json --l3-key <L3> --commit",
        "python -m capabilities.coding.tools.read_coding --host <HU> -o after.ncd     # read back + diff to verify",
    ]
    return {"Ok": False, "Pending": True, "Token": r["token"], "Name": r["name"],
            "Coord": f"dg{r['dg']}/byte{r['byte']}/{r['mask']} <- {value}", "SetArg": setarg,
            "Backup": backup, "Plan": plan, "Confidence": r.get("confidence"),
            "Result": f"Resolved {r['token']} ({r['name']}) to {setarg}. "
                      + (f"Coding backed up: {backup}. " if backup else "Connect the car to auto-backup first. ")
                      + "The signed write needs your PSdZData + recovered key + L3 key + owner-VIN consent "
                      "(toolkit-enforced). Coordinates are from CAFD 00001EF6 — re-verify if your CAFD differs. "
                      "See docs/CODING_FSC.md."}


def carplay_activate(body: dict) -> dict:
    """Ordered, honest CarPlay activation plan via the toolkit (examples/carplay.md).
    Runs the local FSC mint now; the car-write steps are the toolkit's runbooks."""
    if not present():
        return _missing()
    steps = [
        "1. Back up coding (coding-backup) and current FSCs - always first.",
        "2. Mint the CarPlay FSC 0x0143 under YOUR trust anchor (fsc-keygen + fsc-mint) - runs locally now.",
        "3. Install your blobB trust anchor into NBTCarHU (flash_and_patching runbook).",
        "4. Apply the minted FSC over the Swt service (storeFSC runbook).",
        "5. Set the CARPLAY_SWT coding bit via signed coding write (capabilities/coding) - needs your PSdZData + consent VIN.",
        "6. Reboot; confirm CarPlay appears. Revert from the backup if the HMI doesn't come up.",
    ]
    mint = fsc_mint({"appno": "0x0143", **({"key": body["key"]} if body.get("key") else {})})
    return {"Ok": False, "Pending": True, "Plan": steps, "Mint": mint,
            "Result": "CarPlay activation is a real, ordered procedure now (FSC 0x0143 + CARPLAY_SWT coding). "
                      "Local FSC mint " + ("succeeded. " if mint.get("Ok") else "needs an owner key (fsc-keygen). ")
                      + "The two car-write steps (blobB patch, storeFSC apply) follow the toolkit runbooks; "
                      "coding + FSC writes need your PSdZData and the owner-VIN consent gate. See docs/CODING_FSC.md."}
