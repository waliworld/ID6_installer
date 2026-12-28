"""Exercise the pinned ID4 files and a simulated device. Never run a vehicle program."""
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import toolbox
import mynbt as pages


def framework(exports):
    """Minimal ELF32 fixture with a public symbol table and no executable code."""
    names = bytearray(b"\0")
    table = bytearray(16)
    for name in sorted(exports):
        table += struct.pack("<IIIBBH", len(names), 0, 0, 16, 0, 1)
        names.extend(name.encode() + b"\0")
    image = bytearray(52 + 120)
    image[:7] = b"\x7fELF\1\1\1"
    struct.pack_into("<HH", image, 16, 3, 3)
    struct.pack_into("<I", image, 32, 52)
    struct.pack_into("<HH", image, 46, 40, 3)
    struct.pack_into("<10I", image, 92, 0, 11, 0, 0, len(image), len(table), 2, 0, 0, 16)
    struct.pack_into("<10I", image, 132, 0, 3, 0, 0, len(image) + len(table), len(names), 0, 0, 0, 1)
    return bytes(image + table + names)


class ID4Bundle(unittest.TestCase):
    def test_pages_previews_and_symbols(self):
        catalog = pages.catalog()
        self.assertEqual(len(catalog), 10)
        self.assertEqual(sum(len(a["styles"]) for a in catalog), 33)
        self.assertEqual({a["id"] for a in catalog if a["direct"]}, set(pages.DIRECT))
        connectors = set()
        for app in catalog:
            ids = set()
            for item in app["styles"]:
                files, connector = pages.payload(app, item["id"])
                ids.add(connector)
                self.assertTrue(pages.requirements(app["plugin"], files))
                data, kind = pages.resource("mynbt/" + app["id"] + "/" + item["id"] + ".png")
                self.assertEqual(kind, "image/png")
                self.assertTrue(data.startswith(b"\x89PNG"))
            self.assertEqual(len(ids), 1)
            self.assertFalse(ids & connectors)
            connectors |= ids

    def test_export_and_allowlist(self):
        data, kind = pages.resource("mynbt/boost-sport/classic.zip")
        self.assertEqual(kind, "application/zip")
        with ZipFile(BytesIO(data)) as z:
            self.assertIsNone(z.testzip())
            self.assertIn(pages.CREDIT.encode(), z.read("README.txt"))
            self.assertIn(pages.CREDIT.encode(), z.read("NOTICE.md"))
            for line in z.read("SHA256SUMS").decode().splitlines():
                digest, name = line.split()
                self.assertEqual(digest, sha256(z.read(name)).hexdigest())
            with ZipFile(BytesIO(z.read("source.zip"))) as source:
                self.assertIn("apps/boost-sport/page/entry.cpp", source.namelist())
                self.assertIn("platform/sport-page/panel/fonts/OFL.txt", source.namelist())
                self.assertFalse(any(n.startswith("manager/") for n in source.namelist()))
        for path in ("mynbt/../basic.zip", "mynbt/g-force/bars.png", "mynbt/unknown/classic.zip"):
            with self.assertRaises(ValueError):
                pages.resource(path)

    def test_invalid_inputs_never_contact_device(self):
        with patch.object(pages.ak, "_ssh") as ssh:
            for slug, style in (("fault-codes", "default"), ("xdrive", "default"), ("g-force", "classic"),
                                ("boost-sport", "../other"), ("boost-sport", "basic")):
                result = pages.action(dict(platform="nbt_id4", Head="test", app=slug, style=style,
                                           operation="install"), True)
                self.assertFalse(result["Ok"])
            ssh.assert_not_called()
        for data in (b"", bytes(52), framework({"a"})[:-1]):
            with self.assertRaises(ValueError):
                pages.symbols(data)


@unittest.skipUnless(os.name == "posix", "Simulates QNX shell operations in a temporary folder")
class ID4Install(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.live = self.root / "Plugins"
        self.live.mkdir()
        self.storage = self.root / "storage"
        self.version = "NBT_TEST"
        self.arch = "x86"
        self.corrupt = False
        self.puts = []
        self.body = dict(Head="169.254.10.4", Key="", platform="nbt_id4", app="boost-sport", style="basic",
                         parked=True, confirmed=True, remoteHmi=True, units="metric")
        self.enterContext(patch.object(pages, "PLUGINS", str(self.live)))
        self.enterContext(patch.object(pages, "STORAGE", str(self.storage)))
        self.enterContext(patch.object(pages.ak, "_ssh", self.shell))
        self.enterContext(patch.object(pages.ak, "_put", self.put))
        self.enterContext(patch.object(pages.ak, "_hu_platform", lambda *_: ("unknown", self.version)))
        exports = set()
        for slug in pages.DIRECT:
            app = pages.select(slug, "basic")
            for style in app["styles"]:
                files, _ = pages.payload(app, style["id"])
                exports.update(pages.requirements(app["plugin"], files))
        for lib in pages.FRAMEWORKS:
            (self.root / lib).write_bytes(framework(exports))

    def shell(self, head, key, command, timeout=40, binary=False):
        if command == "echo ok":
            return 0, "ok", ""
        command = command.replace("/opt/hmi/lib/", str(self.root) + "/").replace("/opt/hmi/ID5", str(self.root / "ID5"))
        self.assertIn(str(self.root), command)
        command = command.replace("$(uname -s)", "QNX").replace("$(uname -r)", "6.5.0")
        command = command.replace("$(uname -m)", self.arch)
        out = subprocess.run(["sh", "-c", command], capture_output=True, timeout=10)
        return out.returncode, out.stdout if binary else out.stdout.decode().strip(), out.stderr.decode()

    def put(self, head, key, local, remote):
        self.assertTrue(Path(remote).is_relative_to(self.storage / ".lock"))
        self.puts.append(remote)
        shutil.copyfile(local, remote)
        if self.corrupt:
            Path(remote).write_bytes(b"partial")
        return 0

    def change(self, operation):
        result = pages.action(self.body)
        self.assertTrue(result["Ok"], result)
        self.assertEqual(result["Operation"], operation)
        return pages.action(dict(self.body, operation=operation, Check=result["Check"]), True)

    def test_identification_and_wrong_units(self):
        self.assertEqual(toolbox.inspect(self.body)["Platform"], "nbt_id4")
        for self.version, self.arch in (("NBTevo_V20153I", "x86"), ("HU_ENTRY", "x86"), ("NBT", "arm")):
            self.assertFalse(pages.action(self.body)["Ok"])
        self.arch = "x86"
        (self.root / "ID5").mkdir()
        self.assertFalse(pages.action(self.body)["Ok"])
        self.assertFalse(self.storage.exists())

    def test_install_remove_and_preserve_all_direct_layouts(self):
        for app in pages.catalog():
            if not app["direct"]:
                continue
            for style in app["styles"]:
                self.body.update(app=app["id"], style=style["id"])
                changed = self.change("install")
                self.assertTrue(changed["Ok"], changed)
                live = self.live / app["plugin"]
                self.assertEqual((live / "units").read_bytes(), b"metric\n")
                self.assertEqual((live / "armed").read_bytes(), b"1\n")
                self.assertFalse((live / "symbols.txt").exists())
                (live / "settings").write_text("local")
                removed = self.change("remove")
                self.assertTrue(removed["Ok"], removed)
                self.assertFalse(live.exists())
                self.assertEqual((Path(removed["Backup"]) / live.name / "settings").read_text(), "local")
                self.assertFalse((self.storage / ".lock").exists())

    def test_reject_wrong_framework_and_changed_target(self):
        good = pages.action(self.body)
        self.assertTrue(good["Ok"], good)
        self.version = "NBT_OTHER"
        result = pages.action(dict(self.body, operation="install", Check=good["Check"]), True)
        self.assertFalse(result["Ok"])
        for lib in pages.FRAMEWORKS:
            (self.root / lib).write_bytes(framework({"unrelated"}))
        self.assertFalse(pages.action(self.body)["Ok"])
        self.assertFalse(self.storage.exists())

    def test_partial_upload_and_foreign_lock(self):
        self.corrupt = True
        self.assertFalse(self.change("install")["Ok"])
        self.assertEqual(list(self.live.iterdir()), [])
        lock = self.storage / ".lock"
        lock.mkdir()
        self.assertFalse(pages.action(self.body)["Ok"])
        self.assertTrue(lock.exists())

    def test_connector_added_while_staging(self):
        put = self.put

        def concurrent_install(*args):
            result = put(*args)
            other = self.live / "Other"
            other.mkdir(exist_ok=True)
            (other / "Other.manifest").write_text("<plugin><name>Other</name><config><dependencies>"
                "<pluginAppConnector><id>216</id></pluginAppConnector></dependencies></config></plugin>")
            return result

        with patch.object(pages.ak, "_put", concurrent_install):
            self.assertFalse(self.change("install")["Ok"])
        self.assertTrue((self.live / "Other").exists())
        self.assertFalse((self.live / "BoostSport").exists())

    def test_failed_final_readback_withdraws_only_new_page(self):
        original = pages._same

        def readback(head, key, folder, data):
            if folder == str(self.live / "BoostSport"):
                (Path(folder) / "BoostSport.xml").write_bytes(b"")
            return original(head, key, folder, data)

        with patch.object(pages, "_same", readback):
            result = self.change("install")
        self.assertFalse(result["Ok"])
        self.assertIn("Readback failed", result["Result"])
        self.assertFalse((self.live / "BoostSport").exists())
        self.assertTrue(list(self.storage.glob("incomplete-*/BoostSport/BoostSport.xml")))

    def test_existing_install_or_connector_is_never_overwritten(self):
        other = self.live / "Other"
        other.mkdir()
        (other / "Other.manifest").write_text("<plugin><name>Other</name><config><dependencies>"
            "<pluginAppConnector><id>216</id></pluginAppConnector></dependencies></config></plugin>")
        self.assertFalse(pages.action(self.body)["Ok"])
        (other / "Other.manifest").unlink()
        (self.live / "BoostSport").mkdir()
        self.assertFalse(pages.action(self.body)["Ok"])
        self.assertEqual(self.puts, [])
