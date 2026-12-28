"""Maintainer-only import of reviewed upstream packages. No network at app runtime."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import re
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
from urllib.request import urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
PINS = json.loads(Path(__file__).with_name("bundle-sources.json").read_text())
TARGET = ROOT / "packages"


def check_upstream():
    def api(repo, suffix):
        with urlopen(f"https://api.github.com/repos/{repo}/{suffix}", timeout=30) as f:
            return json.load(f)

    current = api(PINS["upstream"], "commits/main")["sha"]
    changes = []
    if current != PINS["reviewed_main"]:
        changes.append(f'{PINS["upstream"]} main is now {current}')

    def compare(repo, release, upstream):
        digests = {a["name"]: a.get("digest") for a in upstream["assets"]}
        if upstream["tag_name"] != release["tag"] or any(
                digests.get(f) != "sha256:" + h for f, h in release["files"].items()):
            changes.append(f'{repo} review {upstream["tag_name"]} and its asset hashes')

    for key, release in PINS["releases"].items():
        repo = release["repo"]
        # The iDriveDeck installer releases are prereleases.
        if key == "variants":
            latest = next(r for r in api(repo, "releases") if r["tag_name"].startswith("installer-v"))
        else:
            latest = api(repo, "releases/latest")
        if key == "airplay":
            # Later releases no longer allow redistribution. Monitor both tags.
            if latest["tag_name"] != release["reviewed_latest"]:
                changes.append(f'{repo} review {latest["tag_name"]} and license terms')
            latest = api(repo, "releases/tags/" + release["tag"])
        compare(repo, release, latest)
        if "usb" in release:
            # iDrive Plus updates phone APKs independently of the head-unit kit.
            usb = next((r for r in api(repo, "releases?per_page=100") if not r["prerelease"]
                        and any(a["name"].startswith("USB_") for a in r["assets"])), None)
            if usb:
                compare(repo, release["usb"], usb)
            else:
                changes.append(f"{repo} could not locate the latest USB kit")
    if changes:
        raise SystemExit("\n".join(changes))
    print("Reviewed upstream main, release versions and pinned assets match.")
    print(f'Airplay stays at the MIT plugin release {PINS["releases"]["airplay"]["tag"]}. '
          'Later builds restrict redistribution.')


def asset(cache, filename, url, digest):
    path = cache / filename
    if not path.exists():
        with urlopen(url, timeout=90) as response:
            data = response.read()
    else:
        data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Wrong digest for {filename}")
    return data


def archive(path, files):
    with ZipFile(path, "w") as z:
        for name, data in sorted(files.items()):
            z.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)


def stage_variants(z, repo, out):
    # Take the paired layout and art straight from the checked desktop payload.
    full, compact, entry = {}, {}, {}
    for n in z.namelist():
        if n.endswith("/"):
            continue
        if n.startswith("payload/entrynav/") and "-0.1.2-" not in n:
            entry[n.removeprefix("payload/entrynav/")] = z.read(n)
        elif n.startswith("payload/ID6") or (n.startswith("payload/layouts/")
                                           and Path(n).name.startswith("ID6")):
            full[n.removeprefix("payload/")] = z.read(n)
        elif n.startswith("payload/layouts/"):
            compact[n.removeprefix("payload/layouts/")] = z.read(n)
    # Some companion plugins ship only the preview image despite referencing
    # the standard menu's other images. Keep the preview and add its matching
    # panel's native artwork for the fallback page, including dynamic models.
    for name, data in list(full.items()):
        if not name.endswith("_ALL_Images.zip"):
            continue
        xml = full[name.removesuffix("_ALL_Images.zip") + ".xml"]
        refs = {node.attrib["imageId"] + ".png" for node in ET.fromstring(xml).iter("imageIdModel")}
        with ZipFile(BytesIO(data)) as images:
            if refs.issubset(images.namelist()):
                continue
            art = {n: images.read(n) for n in images.namelist()}
        native = name.replace("ID6Full", "")
        with ZipFile(BytesIO(z.read("payload/" + native))) as fallback:
            for n in fallback.namelist():
                if n not in art:
                    art[n] = fallback.read(n)
        if not refs.issubset(art):
            raise ValueError(f"Missing layout artwork for {name}")
        fixed = BytesIO()
        archive(fixed, art)
        full[name] = fixed.getvalue()
    archive(out / "variants/fullscreen.zip", full)
    archive(out / "variants/compact.zip", compact)
    # v0.8.1 ships only the base tar. Use its MIT layout implementation unchanged.
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        checks = json.loads(entry["SHA256.json"])
        for name, data in entry.items():
            if name.endswith(".tar"):
                if not re.fullmatch(r"[a-z0-9.-]+-armhf\.tar", name) or checks.get(name) != sha256(data).hexdigest():
                    raise ValueError(f"Unrecognized EntryNav2 kit {name}")
                (work / name).write_bytes(data)
        shutil.copy(repo / "source/tools/desktop-installer/layout.go", work)
        shutil.copy(Path(__file__).with_name("entry_layouts.go"), work)
        subprocess.run(["go", "run", "layout.go", "entry_layouts.go"], cwd=work, check=True)
        for panel in ("800x480", "1440x540"):
            folder = work / panel
            if not folder.is_dir():
                raise ValueError(f"Missing generated EntryNav2 layout for {panel}")
            sums = {}
            for path in sorted(folder.glob("*.tar")):
                data = path.read_bytes()
                entry[folder.name + "/" + path.name] = data
                sums[path.name] = sha256(data).hexdigest()
            entry[folder.name + "/SHA256.json"] = json.dumps(sums, sort_keys=True).encode()
    archive(out / "variants/entrynav.zip", entry)


def stage_mirror(files, out, pin, cache):
    index = json.loads(files["ID6-App-Files.json"])
    raw = files["ID6-App-Files.zip"]
    if index["version"] != pin["tag"] or sha256(raw).hexdigest() != index["zip_sha256"]:
        raise ValueError("Airplay release and file index differ")
    source = f'https://raw.githubusercontent.com/{pin["repo"]}/{pin["tag"]}/source/LICENSE'
    license_dir = out / "licenses/airplay"
    license_dir.mkdir()
    (license_dir / "LICENSE.txt").write_bytes(asset(cache, "airplay-LICENSE.txt", source, pin["license"]))
    plugin = {}
    with ZipFile(BytesIO(raw)) as z:
        for n in z.namelist():
            if not n.startswith(("payload/Airplay/", "third-party/")) or n.endswith("/"):
                continue
            data = z.read(n)
            if sha256(data).hexdigest() != index["files"].get(n):
                raise ValueError(f"Airplay file mismatch for {n}")
            if n.startswith("payload/"):
                plugin[n.removeprefix("payload/")] = data
            else:
                if not n.endswith(".zip"):
                    data = b"\n".join(line.rstrip() for line in data.splitlines()).rstrip() + b"\n"
                (license_dir / Path(n).name).write_bytes(data)
    # Keep the GPL receiver's corresponding source with every distribution.
    if not (license_dir / "AirPlay-receiver-source.zip").is_file():
        raise ValueError("Missing receiver source")
    archive(out / "airplay.zip", plugin)


def stage(repo, cache, out):
    if subprocess.check_output(["git", "-C", repo, "rev-parse", "HEAD"], text=True).strip() != PINS["commit"]:
        raise ValueError("Checkout does not match the pinned upstream commit")
    if subprocess.check_output(["git", "-C", repo, "status", "--porcelain"]):
        raise ValueError("Use an unmodified upstream checkout")
    for sub in ("licenses", "community", "variants", "phone"):
        (out / sub).mkdir()
    shutil.copyfile(repo / "source/LICENSE", out / "licenses/ID6-Apps.txt")
    shutil.copyfile(repo / "source/docs/installer-profiles.json", out / "profiles.json")
    shutil.copyfile(repo / "source/tools/desktop-installer/Licenses/LICENSE-EntryNav-Apps",
                    out / "licenses/LICENSE-EntryNav-Apps")
    for path in (repo / "source/third-party").iterdir():
        if path.is_file():
            shutil.copyfile(path, out / "licenses" / path.name)
    legacy = (TARGET / "hud-gauges.zip").read_bytes()
    if sha256(legacy).hexdigest() != PINS["legacy_hud_sha256"]:
        raise ValueError("Unexpected legacy HUD package")
    (out / "hud-gauges.zip").write_bytes(legacy)
    for group in ("dashboard", "bootmod3", "mgflasher", "hybriddeck", "xdrive", "beamer",
                  "road-jet", "launchdeck", "warmdeck", "sportdeck", "appearance", "dpfdeck"):
        path = repo / "packages" / (group + ".zip")
        with ZipFile(path) as z:
            for line in z.read("SHA256SUMS").decode().splitlines():
                digest, name = line.split("  ", 1)
                if sha256(z.read(name)).hexdigest() != digest:
                    raise ValueError(f"Checksum mismatch for {name}")
        shutil.copyfile(path, out / path.name)

    for key, r in PINS["releases"].items():
        project, tag = r["repo"], r["tag"]
        url = f"https://github.com/{project}/releases/download/{tag}"
        files = {n: asset(cache, n, f"{url}/{n}", h) for n, h in r["files"].items()}
        if key == "mynbt":
            import sync_mynbt
            source = asset(cache, f"mynbt-{tag}-source.zip",
                           f"https://codeload.github.com/{project}/zip/refs/tags/{tag}", r["source_sha256"])
            sync_mynbt.stage(next(iter(files.values())), source, r, out, archive)
            continue
        if key == "airplay":
            stage_mirror(files, out, r, cache)
            continue
        if key == "variants":
            with ZipFile(BytesIO(next(iter(files.values())))) as z:
                stage_variants(z, repo, out)
            continue
        if "usb" in r:
            usb = r["usb"]
            base = f'https://github.com/{project}/releases/download/{usb["tag"]}'
            files.update({n: asset(cache, n, f"{base}/{n}", h) for n, h in usb["files"].items()})
        license_name = f"{key}-LICENSE.md"
        license_url = f"https://raw.githubusercontent.com/{project}/{tag}/LICENSE.md"
        (out / "licenses" / license_name).write_bytes(asset(cache, license_name, license_url, r["license"]))
        kit = {}
        for name, data in files.items():
            if name.endswith(".apk"):
                brand = name.split("-", 1)[0]
                archive(out / "phone" / f"{brand}.zip", {
                    name: data, "LICENSE.md": (out / "licenses" / license_name).read_bytes(),
                    "NOTICE.txt": b"Required Notice: Copyright (c) 2026 DeathWalkeR - iDrive Plus (https://github.com/deathwalker80/idrive-plus)\n",
                })
            elif name.endswith(".zip"):
                with ZipFile(BytesIO(data)) as z:
                    for n in z.namelist():
                        if not n.endswith("/"):
                            kit[n.removeprefix("nbt-aa-tile/")] = z.read(n)
            elif name.endswith(".tar"):
                with tarfile.open(fileobj=BytesIO(data)) as tar:
                    for m in tar.getmembers():
                        if m.isfile():
                            kit[m.name.split("/", 1)[1]] = tar.extractfile(m).read()
            else:
                kit[name] = data
        archive(out / "community" / f"{key}.zip", kit)
    bundle = {"upstream": PINS["upstream"], "commit": PINS["commit"],
              "releases": {k: v["tag"] for k, v in PINS["releases"].items()},
              "sha256": {p.relative_to(out).as_posix(): sha256(p.read_bytes()).hexdigest()
                         for p in sorted(out.rglob("*")) if p.is_file()}}
    (out / "bundle.json").write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--upstream", type=Path)
    parser.add_argument("--cache", type=Path, help="Optional folder of original release assets")
    args = parser.parse_args()
    if args.check:
        check_upstream()
    elif args.upstream:
        with tempfile.TemporaryDirectory() as d:
            staged = Path(d) / "packages"
            staged.mkdir()
            stage(args.upstream, args.cache or Path(d), staged)
            previous = json.loads((TARGET / "bundle.json").read_bytes())["sha256"]
            shutil.copytree(staged, TARGET, dirs_exist_ok=True)
            # Retire only files tracked by the previous index which still match it.
            for name, digest in previous.items():
                old = TARGET / name
                if (not (staged / name).exists() and old.resolve().is_relative_to(TARGET.resolve())
                        and old.is_file() and sha256(old.read_bytes()).hexdigest() == digest):
                    old.unlink()
        print("Imported pinned packages. Run the bundle tests and rebuild the portable ZIP.")
    else:
        parser.error("Choose --check or --upstream PATH")
