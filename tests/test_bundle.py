"""Exercise all shipped formats offline. Never run vehicle executables or kit scripts."""
import io
import json
from pathlib import Path
import re
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import toolbox
import bundle
import menus
import entrynav
import addon_kit
import toolkit_bridge


class BundleTests(unittest.TestCase):
    def test_complete_versions(self):
        info = toolbox.bundle_info({})
        self.assertTrue(info["Ok"], info)
        self.assertEqual(len(info["Apps"]), 16)
        self.assertEqual(len(info["Addons"]), 4)
        self.assertEqual(len(info["EntryApps"]), 12)
        self.assertEqual(info["Mirror"]["app"], "Airplay")
        self.assertEqual(info["MirrorVersion"], "v2.0.2")
        self.assertIn(info["Version"], (ROOT / "source/index.html").read_text())
        pins = json.loads((ROOT / "scripts/bundle-sources.json").read_bytes())
        index = bundle.verify()
        self.assertEqual(pins["commit"], index["commit"])
        for key, release in pins["releases"].items():
            self.assertEqual(release["tag"], index["releases"][key])
        self.assertNotIn("J16383I", menus.profiles())

    def test_case_collisions_block_packaging(self):
        with patch.object(bundle, "manifest", return_value={"sha256": {"A.txt": "", "a.txt": ""}}):
            with self.assertRaisesRegex(ValueError, "case-insensitive"):
                bundle.verify()

    def test_native_variants(self):
        for mode in ("standard", "fullscreen"):
            for panel in menus.DISPLAYS:
                selected = [a for a in menus.items(mode) if not a["wide_only"] or panel == "1280x480"]
                folders = menus.prepare(selected, mode, panel, "169.254.42.3", bundle.ROOT)
                self.assertEqual(len(folders), 16 if mode == "fullscreen" or panel == "1280x480" else 13)
                connectors = set()
                for name, files in folders.items():
                    self.assertEqual(files["gateway-ip.txt"], b"169.254.42.3\n")
                    config = ET.fromstring(files[name + ".manifest"])
                    connector = config.findtext("config/dependencies/pluginAppConnector/id")
                    self.assertNotIn(connector, connectors)
                    connectors.add(connector)
                    self.assertEqual(files["lib" + name + ".so"][:4], b"\x7fELF")
                    if name + "_ALL_Images.zip" in files:
                        xml = ET.fromstring(files[name + ".xml"])
                        with zipfile.ZipFile(io.BytesIO(files[name + "_ALL_Images.zip"])) as z:
                            self.assertIsNone(z.testzip())
                            for ref in xml.iter("imageIdModel"):
                                self.assertIn(ref.attrib["imageId"] + ".png", z.namelist())
                if mode == "fullscreen":
                    self.assertEqual(folders[menus.LIBRARY]["panel.txt"].decode().strip(), panel)
                else:
                    self.assertIn("exhaust-flap-worker-qnx", folders["MhdMaps"])

    def test_mirror_is_native_and_has_redistribution_files(self):
        with bundle.archive("airplay.zip") as z:
            payload = menus.native_files(z, "Airplay")
        self.assertEqual(len(payload), 7)
        for f in ("libAirplay.so", "airplay-receiver-qnx"):
            self.assertEqual(payload[f][:6], b"\x7fELF\x01\x01")
            self.assertEqual(int.from_bytes(payload[f][18:20], "little"), 40)  # ARM
        with bundle.archive("licenses/airplay/AirPlay-receiver-source.zip") as z:
            self.assertIsNone(z.testzip())
        self.assertIn(b"MIT License", bundle.read("licenses/airplay/LICENSE.txt"))
        self.assertIn(b"GNU GENERAL PUBLIC LICENSE", bundle.read(
            "licenses/airplay/AirPlay-receiver-UxPlay-GPL-3.0-LICENSE"))

    def test_bootmod3_menu_matches_binary(self):
        with bundle.archive("bootmod3.zip") as z:
            xml = ET.fromstring(z.read("Bootmod3Suite/Bootmod3Suite.xml"))
            library = z.read("Bootmod3Suite/libBootmod3Suite.so")
            callbacks = set(re.findall(rb"selectMapILj([0-9]ELj[0-9])", library))
            self.assertEqual(len(callbacks), 13)
            self.assertEqual(len(xml.findall(".//raAction")), len(callbacks))

    def test_entrynav_archives(self):
        with bundle.archive(menus.ENTRY) as z:
            profiles = json.loads(z.read("profiles.json"))
        self.assertEqual(len(profiles), 3)
        for profile in profiles:
            for panel in menus.ENTRY_DISPLAYS:
                kits = list(entrynav.payloads(menus.items("entrynav"), profile["Version"], panel))
                self.assertEqual(len(kits), 12)
                for name, directory, _, raw, _ in kits:
                    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
                        self.assertTrue(tar.getmember(directory + "/setup.sh").isfile())
                        for entry in tar:
                            self.assertTrue(entry.isfile() or entry.isdir())
                            self.assertEqual(entry.name.split("/")[0], directory)
                            self.assertNotIn("..", entry.name.split("/"))

    def test_nonmatching_profiles_do_not_install(self):
        with patch.object(addon_kit, "_ssh") as remote:
            result = entrynav.change({"Head": "test"}, [], {"Ok": False}, None)
            self.assertFalse(result["Ok"])
            remote.assert_not_called()

    def test_community_kits(self):
        for aid, recipe in addon_kit._load()["addons"].items():
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp)
                addon_kit.unpack_kit(aid, path)
                for file in recipe["files"]:
                    self.assertGreater((path / file).stat().st_size, 0)
                for name in ("install-boot.sh", "00-installa.sh"):
                    if (path / name).exists():
                        self.assertNotIn("for d in /mnt/umass", (path / name).read_text())
        self.assertTrue(all(not row["needs_kit"] for row in toolbox.addons_list({})["Addons"]))

    def test_community_preflight_blocks_before_remount(self):
        commands = []

        def remote(head, key, cmd, **kw):
            commands.append(cmd)
            return 0, "@block|wrong unit" if "--compat" in cmd else "", ""

        with patch.object(addon_kit, "_reach", return_value=True), \
                patch.object(addon_kit, "_hu_platform", return_value=("entrynav2", "")), \
                patch.object(addon_kit, "_ssh", remote), \
                patch.object(addon_kit, "_upload_tree", return_value=(True, "/tmp/mock")):
            result = toolbox.addon_install({"id": "entry-aad", "Head": "test"})
        self.assertTrue(result["Blocked"])
        self.assertTrue(any("--compat" in c for c in commands))
        self.assertFalse(any("remount" in c for c in commands))

    def test_backup_cannot_claim_failure_as_success(self):
        with patch.object(toolkit_bridge, "coding_backup", return_value={"Ok": False, "Result": "mock failure"}):
            result = toolkit_bridge.coding_set({"Head": "test"})
        self.assertFalse(result["Ok"])
        self.assertNotIn("Plan", result)
        self.assertNotIn("Backup", result)
        self.assertIn("mock failure", result["Result"])

    def test_backups_survive_repeated_operations(self):
        def fake_read(_, body):
            Path(body["out"]).write_bytes(b"S20530000001C9\n")
            return {"Ok": True, "Result": "mock"}

        with tempfile.TemporaryDirectory() as folder, patch.object(Path, "home", return_value=Path(folder)), \
                patch.object(toolkit_bridge, "_toolkit_mod", fake_read):
            paths = [Path(toolkit_bridge.coding_backup({"Head": "test"})["Backup"]) for _ in range(2)]
            self.assertEqual(len(set(paths)), 2)
            for path in paths:
                self.assertEqual(path.parent.parent, Path(folder) / "iDrive Toolbox" / "Backups")
                self.assertEqual(path.read_bytes(), b"S20530000001C9\n")
