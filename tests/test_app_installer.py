"""Run installer failure paths against a temporary plugin directory."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "apps"))
import app_installer as apps


@unittest.skipUnless(os.name == "posix", "Exercises the remote POSIX shell locally")
class AppInstallerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.plugins = self.root / "Plugins"
        self.plugins.mkdir()
        self.backups = self.root / "PluginBackups"
        self.env = os.environ.copy()
        self.commands = []
        self.body = {"Head": "test", "apps": ["BoostDeck", "ShiftDeck"]}
        self.writes = []
        self.firmware = "N18032I"
        for target, value in (
            ("PLUGINS", str(self.plugins)),
            ("BACKUPS", str(self.backups)),
            ("ak._ssh", self.ssh),
            ("ak._put", self.put),
            ("ak._reach", lambda *_: True),
            ("ak._hu_platform", lambda *_: ("nbt_evo", "NBTevo_" + self.firmware)),
        ):
            self.enterContext(patch.object(apps.ak if target.startswith("ak.") else apps,
                                           target.split(".")[-1], value))
        for name in self.body["apps"]:
            live = self.plugins / name
            live.mkdir()
            (live / "prior").write_text(name)
            with apps.bundle.archive("dashboard.zip") as z:
                (live / f"{name}.manifest").write_bytes(z.read(f"{name}/{name}.manifest"))

    def ssh(self, _head, _key, command, timeout=40):
        self.commands.append(command)
        if command == apps.LM_SCREEN:
            return 0, "resolution: x = 1280, y = 480", ""
        for name, digest in zip((apps.APP_FW, apps.CORE_FW), apps.PROFILES[self.firmware]):
            if command.startswith(f"sha256sum {name} "):
                return 0, f"{digest}  {name}", ""
        proc = subprocess.run(command, shell=True, text=True, capture_output=True,
                              env=self.env, timeout=timeout)
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()

    def put(self, _head, _key, local, name):
        self.writes.append(name)
        shutil.copyfile(local, name)
        return 0

    def assert_old_apps(self):
        for name in self.body["apps"]:
            self.assertEqual((self.plugins / name / "prior").read_text(), name)

    def fail_rename_from(self, filename):
        tools = self.root / "bin"
        tools.mkdir()
        mv = tools / "mv"
        mv.write_text('#!/bin/sh\nif [ "$1" = "$FAIL_FROM" ]; then exit 1; fi\n'
                      f'exec "{shutil.which("mv")}" "$@"\n')
        mv.chmod(0o755)
        self.env["PATH"] = str(tools) + os.pathsep + self.env["PATH"]
        self.env["FAIL_FROM"] = str(filename)

    def test_compatibility_is_read_only(self):
        self.assertTrue(apps.compat(self.body)["Ok"])
        self.assertFalse(self.backups.exists())
        self.assertFalse(self.writes)
        self.assertFalse(any("touch " in cmd for cmd in self.commands))
        self.assert_old_apps()

    def test_install_preserves_worker_modes_and_backup(self):
        self.body["apps"].append("BoostDeck")
        result = apps.install(self.body)
        self.assertTrue(result["Ok"], result)
        self.assertEqual(result["Installed"], ["BoostDeck", "ShiftDeck"])
        worker = self.plugins / "BoostDeck" / "boostdeck-collector-qnx"
        self.assertEqual(worker.stat().st_mode & 0o777, 0o755)
        self.assertEqual(worker.with_name("BoostDeck.xml").stat().st_mode & 0o777, 0o644)
        self.assertEqual((Path(result["Backup"]) / "BoostDeck" / "prior").read_text(), "BoostDeck")
        self.assertFalse(any("appreset" in cmd for cmd in self.commands))

    def test_hash_failure_leaves_both_live_apps(self):
        def corrupt(_head, _key, local, remote):
            self.put(_head, _key, local, remote)
            if local.name == "ShiftDeck.xml":
                Path(remote).write_bytes(b"corrupted")
            return 0

        with patch.object(apps.ak, "_put", corrupt):
            self.assertFalse(apps.install(self.body)["Ok"])
        self.assert_old_apps()

    def test_publication_failure_restores_both_apps(self):
        with patch.object(apps.secrets, "token_hex", return_value="fixed"):
            self.fail_rename_from(self.backups / "apps.fixed" / ".staged" / "ShiftDeck")
            self.assertFalse(apps.install(self.body)["Ok"])
        self.assert_old_apps()
        self.assertFalse((self.backups / ".tbw-lock").exists())

    def test_removal_failure_restores_already_moved_app(self):
        self.fail_rename_from(self.plugins / "ShiftDeck")
        self.assertFalse(apps.uninstall(self.body)["Ok"])
        self.assert_old_apps()

    def test_uninstall_retains_app_directories(self):
        result = apps.uninstall(self.body)
        self.assertTrue(result["Ok"], result)
        self.assertEqual(result["Removed"], self.body["apps"])
        for name in self.body["apps"]:
            self.assertFalse((self.plugins / name).exists())
            self.assertEqual((Path(result["Backup"]) / name / "prior").read_text(), name)

    def test_rejects_invalid_selection_before_contacting_head(self):
        self.body["apps"].append("Unknown")
        self.assertFalse(apps.install(self.body)["Ok"])
        self.assertFalse(self.commands)

    def test_rejects_resolution_that_conflicts_with_detected_panel(self):
        self.body["display"] = "800x480"
        self.assertFalse(apps.install(self.body)["Ok"])
        self.assertFalse(self.backups.exists())
        self.assert_old_apps()

    def test_incomplete_bundle_never_replaces_apps(self):
        import zipfile
        folder = self.root / "partial"
        folder.mkdir()
        shutil.copyfile(apps.PACKAGES / "bundle.json", folder / "bundle.json")
        with zipfile.ZipFile(apps.PACKAGES / "dashboard.zip") as src, \
                zipfile.ZipFile(folder / "dashboard.zip", "w") as dst:
            for entry in src.infolist():
                if not entry.filename.endswith("/boostdeck-collector-qnx"):
                    dst.writestr(entry, src.read(entry))
        with patch.object(apps, "PACKAGES", folder):
            self.assertFalse(apps.install(self.body)["Ok"])
            self.assertFalse(self.writes)
            self.assert_old_apps()
            self.assertTrue(apps.uninstall(self.body)["Ok"])

    def test_gateway_is_staged_and_preserved(self):
        gateway = self.plugins / "BoostDeck/gateway-ip.txt"
        self.assertTrue(apps.install(dict(self.body, Gateway="169.254.42.3"))["Ok"])
        self.assertEqual(gateway.read_text().strip(), "169.254.42.3")
        self.assertTrue(apps.install(self.body)["Ok"])
        self.assertEqual(gateway.read_text().strip(), "169.254.42.3")

    def test_unsupported_selections_do_not_write(self):
        for body in ({"apps": ["MhdMaps", "MgFlasher"]}, {"apps": ["HudTest"]},
                     {"mode": "entrynav"}, {"mode": "fullscreen"}, {"Gateway": "invalid"}):
            self.assertFalse(apps.install({**self.body, **body})["Ok"], body)
        self.assertFalse(self.writes)

    def test_fullscreen_installs_runtime_and_rejects_standard_overlap(self):
        self.assertTrue(apps.uninstall(self.body)["Ok"])
        selection = dict(self.body, mode="fullscreen")
        result = apps.install(selection)
        self.assertTrue(result["Ok"], result)
        self.assertEqual((self.plugins / "ID6LibraryLab/panel.txt").read_text().strip(), "1280x480")
        self.assertFalse(apps.install(self.body)["Ok"])
        self.assertTrue(apps.uninstall(selection)["Ok"])
        self.assertTrue((self.plugins / "ID6LibraryLab").exists())
        all_names = [app["app"] for app in apps.menus.items("fullscreen")]
        self.assertTrue(apps.uninstall(dict(selection, apps=all_names))["Ok"])
        self.assertFalse((self.plugins / "ID6LibraryLab").exists())

    def test_mirror_install_verify_and_remove(self):
        self.firmware = "V20153I"
        body = dict(self.body, mode="mirror", apps=["Airplay"], wirelessCarPlay=True, parked=True)
        self.assertTrue(apps.mirror_eligible(apps.compat(body)))
        result = apps.install(body)
        self.assertTrue(result["Ok"], result)
        live = self.plugins / "Airplay"
        with apps.bundle.archive("airplay.zip") as z:
            expected = apps.menus.native_files(z, "Airplay")
        self.assertEqual({p.name: p.read_bytes() for p in live.iterdir()}, expected)
        self.assertEqual((live / "airplay-receiver-qnx").stat().st_mode & 0o777, 0o755)
        result = apps.uninstall(body)
        self.assertTrue(result["Ok"], result)
        self.assertFalse(live.exists())
        self.assertTrue((Path(result["Backup"]) / "Airplay/libAirplay.so").is_file())
        self.assert_old_apps()

    def test_mirror_requires_reference_unit_and_both_confirmations(self):
        body = dict(self.body, mode="mirror", apps=["Airplay"], wirelessCarPlay=True, parked=True)
        self.assertFalse(apps.install(body)["Ok"])  # Other supported firmware
        self.firmware = "V20153I"
        for override in ({"parked": 1}, {"wirelessCarPlay": "yes"}, {"mode": "standard"},
                         {"mode": "entrynav"}, {"apps": ["Airplay", "BoostDeck"]}):
            self.assertFalse(apps.install({**body, **override})["Ok"], override)
        profile = apps.compat(body)
        for override in ({"Platform": "entrynav2"}, {"Display": None}, {"Display": "800x480"}, {"Ok": False}):
            with patch.object(apps, "compat", return_value={**profile, **override}):
                self.assertFalse(apps.install(dict(body, display="1280x480"))["Ok"])
        self.assertFalse(self.writes)
        self.assertFalse(self.backups.exists())

    def test_airplay_and_fullscreen_appearance_conflict_both_ways(self):
        self.firmware = "V20153I"
        self.assertTrue(apps.uninstall(self.body)["Ok"])
        mirror = dict(self.body, mode="mirror", apps=["Airplay"], wirelessCarPlay=True, parked=True)
        appearance = dict(self.body, mode="fullscreen", apps=["DeckAppearance"])
        self.assertTrue(apps.install(mirror)["Ok"])
        self.assertIn("248", apps.install(appearance)["Result"])
        self.assertTrue(apps.install(dict(self.body, mode="fullscreen"))["Ok"])
        self.assertTrue(apps.uninstall(mirror)["Ok"])
        self.assertTrue(apps.install(appearance)["Ok"])
        self.assertIn("248", apps.install(mirror)["Result"])

    def test_runtime_upgrade_does_not_leave_old_menus(self):
        self.assertTrue(apps.uninstall(self.body)["Ok"])
        full = dict(self.body, mode="fullscreen")
        self.assertTrue(apps.install(full)["Ok"])
        renderer = self.plugins / "ID6LibraryLab/id6-library-fullscreen-qnx"
        renderer.write_bytes(b"older release")
        self.assertIn("runtime", apps.install(dict(full, apps=["BoostDeck"]))["Result"])
        self.assertEqual(renderer.read_bytes(), b"older release")
        self.assertTrue(apps.install(full)["Ok"])

    def test_conflicting_connector_is_detected(self):
        directory = self.plugins / "Earlier"
        directory.mkdir()
        manifest = (self.plugins / "BoostDeck/BoostDeck.manifest").read_text()
        (directory / "Earlier.manifest").write_text(manifest.replace("BoostDeck", "Earlier"))
        self.assertFalse(apps.install(self.body)["Ok"])
        self.assertFalse(self.writes)

    def test_existing_lock_blocks_removal(self):
        lock = self.backups / ".tbw-lock"
        lock.mkdir(parents=True)
        self.assertFalse(apps.uninstall(self.body)["Ok"])
        self.assertTrue(lock.is_dir())
        self.assert_old_apps()
