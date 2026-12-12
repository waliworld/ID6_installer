"""iDriveDeck compact layout generation, adapted from stage-payload.py.

MIT, Copyright (c) 2026 ID6 Apps contributors. See packages/licenses/ID6-Apps.txt.
"""
from fractions import Fraction
from io import BytesIO
import re
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image

GROUPS = {
    "dashboard": ("BoostDeck", "ShiftDeck", "EngineCodes", "MhdMaps"),
    "bootmod3": ("Bootmod3Suite",),
    "mgflasher": ("MgFlasher",),
    "hybriddeck": ("HybridDeck",),
    "xdrive": ("XDriveControl",),
    "beamer": ("BEAMer",),
    "road-jet": ("RoadJet",),
    "launchdeck": ("LaunchDeck",),
    "warmdeck": ("WarmDeck",),
}
COMPACT = {"BoostDeck", "ShiftDeck", "EngineCodes", "MhdMaps", "Bootmod3Suite", "MgFlasher",
           "LaunchDeck", "WarmDeck", "HybridDeck", "XDriveControl"}
GEOMETRY = re.compile(rb'(<property id=")(9|10|20|21)(" value=")(-?\d+)(")')
COMPACT_PANELS = ((800, 480), (960, 480))


def content_width(width, height):
    # Measured by Andreas Boehm in idrive6-layout-preview and reported in ID6 issue #113.
    return 540 * width // height - 180


def compact_xml(data, factor, *, horizontal_only=False):
    def scale(match):
        if horizontal_only and match[2] in {b"10", b"21"}:
            return match[0]
        value = round(int(match[4]) * factor)
        if match[2] in {b"9", b"10"}:
            value = max(1, value)
        return match[1] + match[2] + match[3] + str(value).encode() + match[5]

    return GEOMETRY.sub(scale, data)


def check_bounds(data, right, app):
    root = ET.fromstring(data)
    for component in root.findall(".//hmiState/components/*"):
        values = {prop.get("id"): int(prop.get("value"))
                  for prop in component.findall("./properties/property")
                  if (prop.get("value") or "").lstrip("-").isdigit()}
        if "9" in values and values.get("20", 0) + values["9"] > right:
            raise ValueError(f"{app}: component {component.get('id')} exceeds {right} units")
        if "10" in values and values.get("21", 0) + values["10"] > 477:
            raise ValueError(f"{app}: component {component.get('id')} exceeds 477 units")


def compact_images(data, factor):
    output = BytesIO()
    with ZipFile(BytesIO(data)) as source, ZipFile(output, "w", ZIP_DEFLATED) as target:
        for name in source.namelist():
            raw = source.read(name)
            with Image.open(BytesIO(raw)) as image:
                size = tuple(max(1, round(length * factor)) for length in image.size)
                if size != image.size:
                    converted = BytesIO()
                    image.convert("RGBA").resize(size, Image.Resampling.LANCZOS).save(converted, format="PNG")
                    raw = converted.getvalue()
            target.writestr(ZipInfo(name), raw, compress_type=ZIP_DEFLATED)
    return output.getvalue()
