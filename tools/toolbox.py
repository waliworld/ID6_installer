#!/usr/bin/env python3
"""
toolbox.py - iDrive Toolbox backend (self-reliant).

Single entry point the app calls for the stages the Go gauge engine doesn't own.
Reads a JSON body on stdin, writes a JSON result on stdout:

    python -I toolbox.py <op>  < body.json

Ops:
  selfcheck         - environment + tool self-test (no car needed)
  unlock            - enable/revert SSH via the vendored OPT_DEBUG flasher
                      body: {selftest|commit|revert: true, Gateway, Head}
  carplay           - full-screen CarPlay aspect patch (gated by verified profile)
  carplay-activate  - enable CarPlay on a unit that has none (FSC, gated)

All logic is stdlib-only and runs locally. The flasher and CarPlay steps are
gated: they do nothing destructive without a passing self-test / verified profile.
"""
from __future__ import annotations
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FLASHER = HERE / "ssh-unlock" / "nbt_optdebug_flash.py"
RECOVER = HERE / "ssh-unlock" / "nbt_recover.py"
HU_INFO = HERE / "hu-info" / "hu_info.py"
PY = sys.executable or "python3"

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "addons"))
sys.path.insert(0, str(HERE / "coding"))
sys.path.insert(0, str(HERE / "apps"))
import carplay_fsc
import mynbt
try:
    import addon_kit
except ImportError:
    addon_kit = None
try:
    import toolkit_bridge
except ImportError:
    toolkit_bridge = None
try:
    import app_installer
except ImportError:
    app_installer = None
import hu_platform
try:
    import enet
except ImportError:
    enet = None
try:
    import ssh_gate
except ImportError:
    ssh_gate = None

from types import SimpleNamespace


def discover(_body: dict):
    if enet is None:
        return {"Result": "Discovery unavailable; type both ENET IPs manually."}
    return enet.discover(_body)


def inspect(body: dict) -> dict:
    """Identify the connected unit for the wizard (adapts the apps compat read)."""
    if app_installer is None:
        return {"Result": "Identify backend unavailable."}
    c = app_installer.compat(body)
    return {
        "Connected": c.get("Connected", False),
        "Version": c.get("Firmware"),
        "Display": c.get("Display"),
        "Ready": bool(c.get("Ok")),
        "MirrorReady": app_installer.mirror_eligible(c),
        "Platform": c.get("Platform"),
        "Result": c.get("Result", ""),
    }


def _py(script: Path, args: list[str], timeout: int):
    """Run a bundled python tool. Returns (rc, stdout, stderr). In a frozen
    (PyInstaller) build there is no python interpreter, so re-invoke the app
    itself with --run-tool; otherwise run the script with the real python."""
    if getattr(sys, "frozen", False):
        cmd = [sys.executable, "--run-tool", "path", str(script), *args]
    else:
        cmd = [PY, "-I", str(script), *args]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "timed out"
    except OSError as e:
        return 127, "", str(e)


# ----------------------------------------------------------------- selfcheck
def _enet_link() -> str | None:
    """Best-effort: find a 169.254.x.x link-local address (the ENET link)."""
    return next(iter(enet.local_link_addrs()), None) if enet is not None else None


def selfcheck(_body: dict) -> dict:
    checks: dict = {}
    warn: list[str] = []

    checks["python"] = sys.version.split()[0]
    checks["ssh"] = bool(shutil.which("ssh"))
    if not checks["ssh"]:
        warn.append("OpenSSH 'ssh' not found. On Windows: Settings > Apps > Optional features > OpenSSH Client.")

    checks["tools_present"] = {
        "flasher": FLASHER.exists(),
        "hu_info": HU_INFO.exists(),
        "carplay_fsc": (HERE / "carplay_fsc.py").exists(),
    }
    for name, ok in checks["tools_present"].items():
        if not ok:
            warn.append(f"Bundled tool missing: {name}.")

    link = _enet_link()
    checks["enet_link"] = link
    if not link:
        warn.append("No 169.254.x.x adapter found. Plug in the ENET cable and wait for a link-local address.")

    # Offline flasher self-test: proves the unlock engine + key + blobs are intact.
    if FLASHER.exists():
        rc, out, err = _py(FLASHER, ["--selftest"], timeout=30)
        passed = rc == 0 and "ALL PASS" in (out + err)
        checks["flasher_selftest"] = passed
        if not passed:
            warn.append("SSH flasher self-test did not pass - do not attempt to enable SSH.")
    else:
        checks["flasher_selftest"] = False

    ok = checks["ssh"] and all(checks["tools_present"].values()) and checks["flasher_selftest"]
    return {"Ok": bool(ok), "Checks": checks, "Warnings": warn,
            "Result": "Ready." if ok else "Self-check found items to resolve (see Warnings)."}


# -------------------------------------------------------------------- unlock
def unlock(body: dict) -> dict:
    gateway = (body.get("Gateway") or "").strip()
    if body.get("selftest"):
        rc, out, err = _py(FLASHER, ["--selftest"], timeout=30)
        text = (out + err).strip()
        return {"Pass": rc == 0 and "ALL PASS" in text, "Result": text[-800:] or "self-test produced no output"}

    args: list[str] = []
    if body.get("commit"):
        args = ["--commit"]
    elif body.get("revert"):
        args = ["--revert"]
    else:
        return {"Ok": False, "Result": "unlock needs selftest, commit, or revert."}

    # ---- pre-flight gate -------------------------------------------------
    # Both commit AND revert go through the same flash-mode entry, so both are
    # gated. Refuse before the flasher is even launched; the flasher re-checks
    # independently (defence in depth).
    firmware = (body.get("Firmware") or "").strip() or None
    line = (body.get("Line") or "").strip() or None
    if ssh_gate is None:
        return {"Ok": False, "Blocked": True, "Code": "GATE_UNAVAILABLE",
                "Result": "Pre-flight gate (tools/ssh_gate.py) is missing. Refusing to flash "
                          "without a version check."}
    verdict = ssh_gate.check("nbt_optdebug", firmware=firmware, line=line,
                             platform=(body.get("Platform") or None))
    if not verdict["Allowed"]:
        return {"Ok": False, "Blocked": True, "Gate": verdict, "Code": verdict["Code"],
                "Result": "REFUSED BY PRE-FLIGHT GATE - nothing transmitted, HU untouched.\n\n"
                          + verdict["Reason"] + "\n\n-> " + verdict["NextStep"]}
    if firmware:
        args += ["--firmware", firmware]
    if line:
        args += ["--line", line]
    # ----------------------------------------------------------------------

    if gateway:
        args += ["--host", gateway, "--no-discover"]
    # Keep under the Go server's 4-minute write timeout.
    rc, out, err = _py(FLASHER, args, timeout=200)
    text = (out + "\n" + err).strip()
    vin = re.search(r"\b([A-HJ-NPR-Z0-9]{17})\b", text)
    ok = rc == 0 and "aborted" not in text.lower() and "fail" not in text.lower()
    res = {"Ok": bool(ok), "Result": text[-1200:] or ("done" if ok else "no output")}
    if vin:
        res["Vin"] = vin.group(1)
    return res


# ------------------------------------------------------------------- carplay
def carplay(body: dict) -> dict:
    return carplay_fsc.fullscreen(body)


def carplay_activate(body: dict) -> dict:
    # Prefer the MIT nbt-evo-toolkit (real FSC/coding engine) when present.
    if toolkit_bridge is not None and toolkit_bridge.present():
        return toolkit_bridge.carplay_activate(body)
    return carplay_fsc.activate(body)


# --------------------------------------------------------- coding / FSC (toolkit)
def _tk(fn_name: str, body: dict) -> dict:
    if toolkit_bridge is None:
        return {"Ok": False, "Result": "Coding/FSC backend (nbt-evo-toolkit) not available."}
    return getattr(toolkit_bridge, fn_name)(body)


# -------------------------------------------------------------------- add-ons
def _addon_args(body: dict) -> SimpleNamespace:
    return SimpleNamespace(
        id=body.get("id"), kit=body.get("kit"), brand=body.get("brand", "bmw"),
        head=body.get("Head") or body.get("head"),
        key=body.get("Key") or body.get("key"))


def _addon(fn_name: str, body: dict) -> dict:
    if addon_kit is None:
        return {"Ok": False, "Result": "Add-on framework not available (tools/addons missing)."}
    return getattr(addon_kit, fn_name)(_addon_args(body))


def addons_list(body: dict) -> dict:
    return _addon("do_list", body)


def addon_install(body: dict) -> dict:
    return _addon("do_install", body)


def addon_remove(body: dict) -> dict:
    return _addon("do_remove", body)


def addon_status(body: dict) -> dict:
    return _addon("do_status", body)


# ---------------------------------------------------------------- gate + recovery
def gate_check(body: dict) -> dict:
    """Which rooting / install styles are valid for THIS unit?

    body: {Firmware: 'NBTevo_Y24073J', Line: '007_051_002', Platform, Style}
    With no Style, returns the full matrix - the 'what can I safely run here'
    answer a tech needs before touching the car.
    """
    if ssh_gate is None:
        return {"Ok": False, "Result": "tools/ssh_gate.py is missing."}
    fw = (body.get("Firmware") or "").strip() or None
    line = (body.get("Line") or "").strip() or None
    plat = (body.get("Platform") or "").strip() or None
    style = (body.get("Style") or "").strip() or None
    if style:
        return {"Ok": True, "Verdict": ssh_gate.check(style, fw, line, plat)}
    m = ssh_gate.matrix(fw, line, plat)
    return {
        "Ok": True,
        "Firmware": fw,
        "Line": m["nbt_optdebug"]["Line"],
        "Matrix": m,
        "Summary": [
            {"Style": k, "Label": v["StyleLabel"], "Allowed": v["Allowed"],
             "WritesFlash": v["WritesFlash"], "Code": v["Code"],
             "Reason": v["Reason"], "NextStep": v["NextStep"]}
            for k, v in m.items()
        ],
    }


def _recover(body: dict, clear: bool) -> dict:
    if not RECOVER.exists():
        return {"Ok": False, "Result": "tools/ssh-unlock/nbt_recover.py is missing."}
    args: list[str] = []
    gateway = (body.get("Gateway") or "").strip()
    if gateway:
        args += ["--host", gateway]
    if clear:
        args.append("--clear")
    rc, out, err = _py(RECOVER, args, timeout=220 if clear else 90)
    text = (out + "\n" + err).strip()
    low = text.lower()
    return {
        "Ok": rc in (0, 1),
        "Latched": "latched flash state found" in low,
        "Clean": "registers read clean" in low,
        "NotAnswering": "not answering diagnostics" in low,
        "Cleared": bool(clear and "registers are clean and the hu is in its application" in low),
        "Result": text[-4000:] or "no output",
    }


def recover_scan(body: dict) -> dict:
    """READ-ONLY diagnostic of a dark HU after an aborted flash. Writes nothing."""
    return _recover(body, clear=False)


def recover_clear(body: dict) -> dict:
    """Read, then run the tested teardown to clear a latched flash state + reset."""
    return _recover(body, clear=True)


def bundle_info(body):
    import bundle
    try:
        bundle.verify()
        result = _apps("catalog", {})
        extras = addons_list({})
        if not extras["Ok"]:
            return extras
        entry = _apps("catalog", {"mode": "entrynav"})
        mirror = _apps("catalog", {"mode": "mirror"})
        for catalog in (result, entry, mirror):
            if not catalog["Ok"]:
                return catalog
        return {**result, "Addons": extras["Addons"], "EntryApps": entry["Apps"],
                "ID4Apps": mynbt.catalog(), "ID4Version": bundle.manifest()["releases"]["mynbt"],
                "Mirror": mirror["Apps"][0], "MirrorVersion": bundle.manifest()["releases"]["airplay"]}
    except (ValueError, KeyError, OSError) as error:
        return {"Ok": False, "Result": f"Bundle check failed. {error}"}


OPS = {
    "bundle-info": bundle_info,
    "mynbt-check": mynbt.action,
    "mynbt-change": lambda body: mynbt.action(body, change=True),
    "selfcheck": selfcheck,
    "discover": discover,
    "inspect": inspect,
    "quit": lambda b: {"Result": "closing"},
    "unlock": unlock,
    "carplay": carplay,
    "carplay-activate": carplay_activate,
    "addons-list": addons_list,
    "addon-install": addon_install,
    "addon-remove": addon_remove,
    "addon-status": addon_status,
    "fsc-selftest": lambda b: _tk("fsc_selftest", b),
    "fsc-catalog": lambda b: _tk("fsc_catalog", b),
    "fsc-keygen": lambda b: _tk("fsc_keygen", b),
    "fsc-mint": lambda b: _tk("fsc_mint", b),
    "coding-identify": lambda b: _tk("coding_identify", b),
    "coding-history": lambda b: _tk("coding_history", b),
    "coding-backup": lambda b: _tk("coding_backup", b),
    "coding-set": lambda b: _tk("coding_set", b),
    "gate-check": gate_check,
    "recover-scan": recover_scan,
    "recover-clear": recover_clear,
    "platform-detect": hu_platform.detect,
    "psdzdata-locate": hu_platform.psdzdata_locate,
    **{"backup-" + action: (lambda b, op=action: _apps("backups", b, op))
       for action in ("list", "create", "check", "restore", "export")},
    "apps-catalog": lambda b: _apps("catalog", b),
    "apps-compat": lambda b: _apps("compat", b),
    "apps-install": lambda b: _apps("install", b),
    "apps-uninstall": lambda b: _apps("uninstall", b),
}


def _apps(fn: str, body: dict, *args) -> dict:
    if app_installer is None:
        return {"Ok": False, "Result": "App installer unavailable (tools/apps missing)."}
    return getattr(app_installer, fn)(body, *args)


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in OPS:
        print(json.dumps({"Result": f"unknown op; expected one of {sorted(OPS)}"}))
        return 2
    raw = sys.stdin.read().strip()
    try:
        body = json.loads(raw) if raw else {}
    except ValueError:
        print(json.dumps({"Result": "invalid JSON body"}))
        return 2
    try:
        result = OPS[sys.argv[1]](body)
        if sys.argv[1] == "backup-export" and result.get("Ok"):
            import base64
            result["Archive"] = base64.b64encode(result["Archive"]).decode("ascii")
        print(json.dumps(result))
    except Exception as e:  # never crash the caller; report as a result
        print(json.dumps({"Ok": False, "Result": f"backend error: {e}"}))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
