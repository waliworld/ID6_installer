"""Menu IDs, dependencies and display resources shared by the Toolbox installers."""
from __future__ import annotations
import json
import re
from xml.etree import ElementTree as ET

import bundle

# Native directory, user-facing name, standard ZIP, connector, EntryNav2 archive ID.
MENUS = {
    "BoostDeck": ("BoostDeck", "dashboard", 100, "boostdeck"),
    "ShiftDeck": ("ShiftDeck", "dashboard", 104, "shiftdeck"),
    "WarmDeck": ("WarmDeck", "warmdeck", 115, "warmdeck"),
    "LaunchDeck": ("LaunchDeck", "launchdeck", 120, "launchdeck"),
    "HybridDeck": ("HybridDeck", "hybriddeck", 117, "hybriddeck"),
    "EngineCodes": ("Engine Fault Codes", "dashboard", 102, "engine-codes"),
    "MhdMaps": ("MHD+ Suite", "dashboard", 103, "mhd-maps"),
    "Bootmod3Suite": ("Bootmod3 Suite", "bootmod3", 111, "bm3-maps"),
    "MgFlasher": ("MG Flasher", "mgflasher", 116, "mgflasher"),
    "XDriveControl": ("xDrive Control", "xdrive", 112, "xdrive-control"),
    "RoadJet": ("Road Jet", "road-jet", 217, "road-jet"),
    "BEAMer": ("BEAMer", "beamer", 218, "beamer"),
    "DeckAppearance": ("iDrive Appearance", "appearance", 243, None),
    "SportDeck": ("SportDeck", "sportdeck", 244, None),
    "DPFDeck": ("DPFDeck", "dpfdeck", 123, None),
    "Airplay": ("iPhone Screen Mirroring", "airplay", 248, None),
    "HudTest": ("HUD Gauges", "hud-gauges", 107, None),
}
NOTES = {
    "BoostDeck": "Live engine gauges and alerts",
    "ShiftDeck": "Tachometer, speed and shift lights",
    "WarmDeck": "Fluid temperatures and warm-up progress",
    "LaunchDeck": "Acceleration timing and recent results",
    "HybridDeck": "Battery telemetry for compatible plug-in hybrids",
    "EngineCodes": "Read engine faults and descriptions",
    "MhdMaps": "MHD+ tunes, Exhaust Flap and Max Cooling",
    "Bootmod3Suite": "Compatible CustomROM tunes only",
    "MgFlasher": "Compatible MG Flasher tunes only",
    "XDriveControl": "Experimental. Requires compatible hardware and HSFZ.",
    "RoadJet": "Use only while parked.",
    "BEAMer": "Lighting patterns for supported modules. Use only while parked.",
    "DeckAppearance": "Themes, colors and weather effects. Full-screen conflicts with iPhone mirroring.",
    "SportDeck": "Performance data and G-force display",
    "DPFDeck": "Diesel particulate filter readings on supported engines",
    "Airplay": "Native AirPlay receiver for parked use with wireless CarPlay on V20153I",
    "HudTest": "Retired upstream. Reference N18032I 340i with factory HUD only.",
}
TUNING = {"MhdMaps", "Bootmod3Suite", "MgFlasher"}
WIDE_ONLY = {"RoadJet", "BEAMer", "HudTest", "Airplay"}
FULL = "variants/fullscreen.zip"
LIBRARY = "ID6LibraryLab"
ENTRY = "variants/entrynav.zip"
COMPACT = "variants/compact.zip"
DISPLAYS = ["800x480", "960x480", "1280x480", "1440x540", "1920x720"]
ENTRY_DISPLAYS = ["800x480", "1280x480", "1440x540"]


def profiles():
    rows = json.loads(bundle.read("profiles.json"))
    return {version.removeprefix("NBTevo_"): (r["app"], r["core"])
            for version, r in rows.items() if not r.get("capture_only")}


def items(mode):
    if mode not in ("standard", "fullscreen", "entrynav", "mirror"):
        raise ValueError("Unknown menu format.")
    for name, (title, package, connector, entry) in MENUS.items():
        if (name == "Airplay") != (mode == "mirror"):
            continue
        if (mode == "entrynav" and not entry) or (name == "HudTest" and mode != "standard"):
            continue
        wide = mode in ("standard", "mirror") and name in WIDE_ONLY
        yield {"app": name, "name": title, "package": {"entrynav": ENTRY, "fullscreen": FULL}.get(
            mode, package + ".zip"), "wide_only": wide, "tuning": name in TUNING,
            "note": NOTES[name] + (" Requires 1280 × 480." if wide else "")}


def plan(body, removing=False):
    mode = body.get("mode", "standard")
    known = {i["app"]: i for i in items(mode)}
    want = body.get("apps") or body.get("Apps") or []
    if isinstance(want, str):
        want = [w.strip() for w in want.split(",") if w.strip()]
    if not isinstance(want, list) or not want or any(not isinstance(w, str) for w in want):
        raise ValueError("Select at least one app.")
    if set(want) - known.keys():
        raise ValueError("Unknown app for this platform or menu format.")
    if not removing and len(set(want) & TUNING) > 1:
        raise ValueError("Select only one tuning suite.")
    return [known[w] for w in dict.fromkeys(want)]


def native_dirs(chosen, mode, removing=False):
    if mode == "fullscreen":
        names = ["ID6Full" + a["app"] for a in chosen]
        # Only remove the shared runtime when explicitly removing all possible menus.
        if not removing or len(names) == sum(1 for _ in items("fullscreen")):
            names.insert(0, LIBRARY)
        return names
    return [a["app"] for a in chosen]


def native_files(z, name):
    names = [n for n in z.namelist() if n.startswith(name + "/") and not n.endswith("/")]
    if (len(set(names)) != len(names) or any(not re.fullmatch(r"[\w.-]+", n.split("/", 1)[1])
                                            or n.endswith(("/.", "/..")) for n in names)):
        raise ValueError(f"Invalid file list for {name}.")
    files = {n.split("/", 1)[1]: z.read(n) for n in names}
    required = {name + ".manifest", name + ".xml", f"lib{name}.so"}
    if not name.startswith("ID6") and not any(n.endswith("-qnx") for n in files):
        raise ValueError(f"Missing worker for {name}.")
    if not required <= files.keys():
        raise ValueError(f"Incomplete plugin {name}.")
    config = ET.fromstring(files[name + ".manifest"])
    connector = config.findtext("config/dependencies/pluginAppConnector/id")
    if (config.findtext("name") != name or not connector or not connector.isdigit()
            or (name in MENUS and int(connector) != MENUS[name][2])):
        raise ValueError(f"Invalid manifest for {name}.")
    if config.findtext("config/parameters/ImageDBFile") and name + "_ALL_Images.zip" not in files:
        raise ValueError(f"Missing artwork for {name}.")
    if name == "Airplay":
        required = {"Airplay_ALL_Texts.zip", "Airplay_screen.pak", "airplay-receiver-qnx"}
        if not required <= files.keys():
            raise ValueError("Incomplete Airplay receiver.")
    return files


def prepare(chosen, mode, display, gateway, root):
    """Verify all input bytes and use the artwork paired with this menu version."""
    from contextlib import ExitStack
    with ExitStack() as stack:
        loaded = {}

        def get(path):
            if path not in loaded:
                loaded[path] = stack.enter_context(bundle.archive(path, root))
            return loaded[path]

        result = {}
        for name in native_dirs(chosen, mode):
            z = get(FULL if mode == "fullscreen" else MENUS[name][1] + ".zip")
            files = native_files(z, name)
            if display in DISPLAYS[:2]:
                layouts = get(COMPACT) if mode == "standard" else z
                prefix = "" if mode == "standard" else "layouts/"
                for f in list(files):
                    if f.endswith((".xml", "_ALL_Images.zip")):
                        files[f] = layouts.read(prefix + display + "/" + f)
            ET.fromstring(files[name + ".xml"])
            if name == LIBRARY:
                files["screen-size.txt"] = (display.replace("x", " ") + "\n").encode()
                files["panel.txt"] = (display + "\n").encode()
            if gateway and name != "Airplay":
                files["gateway-ip.txt"] = (gateway + "\n").encode()
            result[name] = files
        return result
