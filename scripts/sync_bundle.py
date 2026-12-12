"""Maintainer-only import of reviewed upstream packages. No network at app runtime."""
import argparse
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
from urllib.request import urlopen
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
    if current != PINS["commit"]:
        changes.append(f'{PINS["upstream"]} main is now {current}')
    for key, release in PINS["releases"].items():
        repo = release["repo"]
        # The iDriveDeck installer releases are prereleases.
        if key == "variants":
            latest = next(r for r in api(repo, "releases") if r["tag_name"].startswith("installer-v"))
        else:
            latest = api(repo, "releases/latest")
        digests = {a["name"]: a.get("digest") for a in latest["assets"]}
        if latest["tag_name"] != release["tag"] or any(
                digests.get(f) != "sha256:" + h for f, h in release["files"].items()):
            changes.append(f'{repo} review {latest["tag_name"]} and its asset hashes')
    if changes:
        raise SystemExit("\n".join(changes))
    print("Upstream main and all five release pins match.")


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


def stage(repo, cache, out):
    from compact import GROUPS, COMPACT, COMPACT_PANELS, compact_images, compact_xml, content_width, check_bounds

    if subprocess.check_output(["git", "-C", repo, "rev-parse", "HEAD"], text=True).strip() != PINS["commit"]:
        raise ValueError("Checkout does not match the pinned upstream commit")
    if subprocess.check_output(["git", "-C", repo, "status", "--porcelain"]):
        raise ValueError("Use an unmodified upstream checkout")
    for sub in ("licenses", "community", "variants", "phone"):
        (out / sub).mkdir()
    shutil.copyfile(repo / "source/LICENSE", out / "licenses/ID6-Apps.txt")
    shutil.copyfile(repo / "source/docs/installer-profiles.json", out / "profiles.json")
    for p in (repo / "source/tools/desktop-installer/Licenses").iterdir():
        # The community kit also includes nbt-aad-LICENSE.md. Keep the two
        # upstream paths distinct on case-insensitive APFS and NTFS volumes.
        name = "iDriveDeck-" + p.name if p.name == "NBT-AAD-LICENSE.md" else p.name
        shutil.copyfile(p, out / "licenses" / name)
    shutil.copyfile(TARGET / "hud-gauges.zip", out / "hud-gauges.zip")
    compact = {}
    for group, apps in GROUPS.items():
        path = repo / "packages" / (group + ".zip")
        shutil.copyfile(path, out / path.name)
        with ZipFile(path) as z:
            for line in z.read("SHA256SUMS").decode().splitlines():
                digest, name = line.split("  ", 1)
                if sha256(z.read(name)).hexdigest() != digest:
                    raise ValueError(f"Checksum mismatch for {name}")
            for app in set(apps) & COMPACT:
                for w, h in COMPACT_PANELS:
                    width = content_width(w, h)
                    factor = Fraction(width, content_width(1440, 540))
                    xml = compact_xml(z.read(f"{app}/{app}.xml"), factor)
                    check_bounds(xml, width, app)
                    compact[f"{w}x{h}/{app}.xml"] = xml
                    images = f"{app}_ALL_Images.zip"
                    if f"{app}/{images}" not in z.namelist():
                        continue
                    compact[f"{w}x{h}/{images}"] = compact_images(z.read(f"{app}/{images}"), factor)
    archive(out / "variants/compact.zip", compact)

    for key, r in PINS["releases"].items():
        project, tag = r["repo"], r["tag"]
        url = f"https://github.com/{project}/releases/download/{tag}"
        files = {n: asset(cache, n, f"{url}/{n}", h) for n, h in r["files"].items()}
        if key == "variants":
            with ZipFile(BytesIO(next(iter(files.values())))) as z:
                full, entry = {}, {}
                for n in z.namelist():
                    if n.endswith("/"):
                        continue
                    if n.startswith("payload/entrynav/") and "-0.1.2-" not in n:
                        entry[n.removeprefix("payload/entrynav/")] = z.read(n)
                    elif n.startswith("payload/ID6") or (n.startswith("payload/layouts/")
                                                       and Path(n).name.startswith("ID6")):
                        full[n.removeprefix("payload/")] = z.read(n)
                archive(out / "variants/fullscreen.zip", full)
                archive(out / "variants/entrynav.zip", entry)
            continue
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
            shutil.copytree(staged, TARGET, dirs_exist_ok=True)
        print("Imported pinned packages. Run the bundle tests and rebuild the portable ZIP.")
    else:
        parser.error("Choose --check or --upstream PATH")
