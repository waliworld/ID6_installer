"""Simulated head units, local POSIX files only. Never execute vehicle kits."""
import hashlib
import io
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import test_app_installer as fixture
import toolbox
import entrynav
import menus
import snapshots
import toolkit_bridge

apps = fixture.apps


def tree(root):
    return {f.relative_to(root): (stat.S_IMODE(f.stat().st_mode),
                                  hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else None)
            for f in root.rglob("*")}


@unittest.skipUnless(os.name == "posix", "Local POSIX shell tests")
class Snapshots(unittest.TestCase):
    def setUp(self):
        self.hu = fixture.AppInstallerTest()
        self.addCleanup(self.hu.doCleanups)
        self.hu.setUp()
        self.live, self.saved = self.hu.plugins, self.hu.backups
        self.body = dict(self.hu.body, platform="nbt_evo", mode="standard", confirmed=True, parked=True)
        self.hu.firmware = "V20153I"

    def call(self, action, **args):
        return toolbox.OPS["backup-" + action]({**self.body, **args})

    def choose(self, path):
        row = next(row for row in self.call("list")["Items"] if row["path"] == path)
        self.body.update(id=row["id"], digest=row["digest"])

    def capture(self):
        self.assertTrue(apps.install(self.body)["Ok"])
        data = self.live / "BoostDeck/settings"
        data.mkdir()
        (data / ".saved").write_bytes(b"original")
        result = self.call("create")
        self.assertTrue(result["Ok"], result)
        self.choose(result["Backup"])
        return Path(result["Backup"])

    def test_manual_restore_export_and_undo_preserve_nested_settings(self):
        path = self.capture()
        original = tree(self.live)
        (self.live / "BoostDeck/settings/.saved").write_bytes(b"later")
        subsequent = tree(self.live)
        self.assertTrue(self.call("check")["Verified"])
        with ZipFile(io.BytesIO(self.call("export")["Archive"])) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(archive.read("BoostDeck/settings/.saved"), b"original")
            self.assertEqual(hashlib.sha256(archive.read("inventory.txt")).hexdigest(), self.body["digest"])
        result = self.call("restore")
        self.assertTrue(result["Ok"], result)
        self.assertEqual(tree(self.live), original)
        self.assertEqual((path / "BoostDeck/settings/.saved").read_bytes(), b"original")
        self.choose(result["Backup"])
        self.assertTrue(self.call("restore")["Ok"])
        self.assertEqual(tree(self.live), subsequent)

    def test_before_removal_backups_for_all_formats(self):
        for mode in ("standard", "fullscreen", "mirror"):
            self.body["mode"] = mode
            if mode == "mirror":
                self.body.update(apps=["Airplay"], wirelessCarPlay=True)
            self.assertTrue(apps.install(self.body)["Ok"])
            before = tree(self.live)
            remove = dict(self.body)
            if mode == "fullscreen":
                remove["apps"] = [a["app"] for a in menus.items(mode)]
            result = apps.uninstall(remove)
            self.choose(result["Backup"])
            if mode == "mirror":
                self.assertFalse(self.call("restore", wirelessCarPlay=False)["Ok"])
            self.assertTrue(self.call("restore")["Ok"])
            self.assertEqual(tree(self.live), before)
            self.assertTrue(apps.uninstall(remove)["Ok"])

    def test_partial_fullscreen_restore_requires_matching_runtime(self):
        self.assertTrue(apps.uninstall(self.body)["Ok"])
        self.body.update(mode="fullscreen")
        self.assertTrue(apps.install(self.body)["Ok"])
        self.choose(apps.uninstall(self.body)["Backup"])
        self.assertTrue(self.call("check")["Ok"])
        (self.live / menus.LIBRARY / "id6-library-fullscreen-qnx").write_bytes(b"other runtime")
        self.assertFalse(self.call("restore")["Ok"])

    def test_damaged_before_capture_cannot_replace_healthy_release_files(self):
        self.assertTrue(apps.install(self.body)["Ok"])
        for filename in ("libBoostDeck.so", "BoostDeck.xml", "boostdeck-collector-qnx"):
            with self.subTest(file=filename):
                path = self.live / "BoostDeck" / filename
                original = path.read_bytes()
                path.write_bytes(b"")
                saved = self.call("create")
                self.assertTrue(saved["Ok"], saved)
                self.choose(saved["Backup"])
                path.write_bytes(original)
                before = tree(self.live)
                for action in ("check", "restore"):
                    result = self.call(action)
                    self.assertFalse(result["Ok"], result)
                    self.assertIn(filename, result["Result"])
                self.assertEqual(tree(self.live), before)

    def test_partial_restore_checks_all_shared_files_before_and_under_lock(self):
        self.assertTrue(apps.uninstall(self.body)["Ok"])
        self.body.update(mode="fullscreen")
        self.assertTrue(apps.install(self.body)["Ok"])
        self.choose(apps.uninstall(self.body)["Backup"])
        library = self.live / menus.LIBRARY / ("lib" + menus.LIBRARY + ".so")
        original = library.read_bytes()
        library.unlink()
        for action in ("check", "restore"):
            result = self.call(action)
            self.assertFalse(result["Ok"], result)
            self.assertIn(library.name, result["Result"])
        library.write_bytes(original)
        self.assertTrue(self.call("check")["Ok"])
        workspace = apps._workspace

        def change_after_check(*args):
            library.write_bytes(b"changed")
            return workspace(*args)

        with patch.object(apps, "_workspace", change_after_check):
            result = self.call("restore")
        self.assertFalse(result["Ok"], result)
        self.assertIn("shared runtime changed", result["Result"])
        self.assertFalse((self.live / "ID6FullBoostDeck").exists())
        self.assertFalse((self.saved / ".tbw-lock").exists())

    def test_changed_file_blocks_even_after_successful_check(self):
        path = self.capture()
        self.assertTrue(self.call("check")["Ok"])
        before = tree(self.live)
        (path / "BoostDeck/settings/.saved").write_bytes(b"altered")
        for op in ("restore", "check", "export"):
            self.assertFalse(self.call(op)["Ok"])
        self.assertEqual(before, tree(self.live))

    def test_no_restore_with_link_unknown_unit_wrong_vin_or_unconfirmed_request(self):
        self.body["Vin"] = "A" * 17
        path = self.capture()
        before = tree(self.live)
        for change in (dict(Vin="B" * 17), dict(Vin=""), dict(parked=False), dict(confirmed=False),
                       dict(platform="entrynav2"), dict(id="../other"), dict(digest="0" * 64)):
            self.assertFalse(self.call("restore", **change)["Ok"])
        self.hu.firmware = "N18032I"
        self.assertFalse(self.call("restore")["Ok"])
        self.hu.firmware = "V20153I"
        (path / "BoostDeck/.unsafe").symlink_to(self.live)
        self.assertFalse(self.call("restore")["Ok"])
        (path / "BoostDeck/.unsafe").unlink()
        (self.saved / ".unit-id").write_text("b" * 32 + "\n")
        self.assertFalse(self.call("restore")["Ok"])
        self.assertEqual(before, tree(self.live))

    def test_legacy_history_is_inspection_only_and_empty_backups_not_advertised(self):
        self.assertTrue(apps.uninstall(self.body)["Ok"])
        result = apps.install(self.body)
        self.assertTrue(result["Ok"])
        self.assertIsNone(result["Backup"])
        (self.saved / ("apps." + "a" * 16) / "BoostDeck").mkdir(parents=True)
        rows = self.call("list")["Items"]
        self.assertEqual(len(rows), 2)
        old = next(r for r in rows if r.get("legacy"))
        self.assertFalse(self.call("restore", id=old["id"], digest="0"*64)["Ok"])

    def test_rollback_after_failed_restore_preserves_newer_tree(self):
        self.capture()
        (self.live / "ShiftDeck/personal").write_bytes(b"newer")
        before = tree(self.live)
        with patch.object(apps.secrets, "token_hex", return_value="fixed"):
            self.hu.fail_rename_from(self.saved / "apps-restore.fixed/.staged/ShiftDeck")
            result = self.call("restore")
        self.assertFalse(result["Ok"])
        self.assertIn("verified after rollback", result["Result"])
        self.assertEqual(tree(self.live), before)
        self.assertFalse((self.saved / ".tbw-lock").exists())

    def test_failed_post_restore_readback_reverses_changes(self):
        source = self.capture()
        (self.live / "ShiftDeck/after-save").write_bytes(b"newer")
        before = tree(self.live)
        tools = self.hu.root / "bin"
        tools.mkdir()
        cmd = tools / "mv"
        cmd.write_text('#!/bin/sh\n' + f'"{shutil.which("mv")}" "$@" || exit 1\n'
                       'case "$1" in */.staged/ShiftDeck) echo altered > "$2/ShiftDeck.xml";; esac\n')
        cmd.chmod(0o755)
        self.hu.env["PATH"] = str(tools) + ":" + self.hu.env["PATH"]
        result = self.call("restore")
        self.assertFalse(result["Ok"])
        self.assertIn("verified after rollback", result["Result"])
        self.assertEqual(tree(self.live), before)
        self.assertTrue((source / "ShiftDeck/ShiftDeck.xml").is_file())

    def test_missing_cleanup_command_stops_before_lock_and_publication(self):
        before = tree(self.live)
        tools = self.hu.root / "bin"
        tools.mkdir()
        cmd = tools / "rmdir"
        cmd.write_text("#!/bin/sh\nexit 126\n")
        cmd.chmod(0o755)
        self.hu.env["PATH"] = str(tools) + ":" + self.hu.env["PATH"]
        self.assertFalse(apps.install(self.body)["Ok"])
        self.assertFalse((self.saved / ".tbw-lock").exists())
        self.assertEqual(before, tree(self.live))

    def test_existing_lock_is_never_cleared(self):
        self.capture()
        lock = self.saved / ".tbw-lock"
        lock.mkdir()
        self.assertTrue(self.call("list")["Locked"])
        self.assertFalse(self.call("restore")["Ok"])
        self.assertTrue(lock.exists())


@unittest.skipUnless(os.name == "posix", "Local POSIX shell tests")
class EntrySnapshots(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.live = self.root / "Plugins"
        self.live.mkdir()
        self.enterContext(patch.object(snapshots, "ENTRY_ROOT", str(self.root / "backups")))
        self.enterContext(patch.object(snapshots, "ENTRY_PLUGINS", str(self.live)))
        self.enterContext(patch.object(entrynav, "LOCK", str(self.root / "lock")))
        self.enterContext(patch.object(apps.ak, "_ssh", self.shell))
        self.enterContext(patch.object(apps.ak, "_put", self.put))
        self.enterContext(patch.object(apps, "_remote_hash", lambda h,k,p: self.uploads[p]))
        self.profile = dict(Ok=True, Platform="entrynav2", Release="0.1.3-test.1")
        self.enterContext(patch.object(apps, "compat", return_value=self.profile))
        self.body = dict(Head="mock", platform="entrynav2", mode="entrynav",
                         apps=["BoostDeck", "ShiftDeck"], display="1280x480", parked=True, confirmed=True)
        self.uploads = {}
        self.fail = None

    def put(self, head, key, local, dest):
        self.uploads[dest] = hashlib.sha256(local.read_bytes()).hexdigest()
        return 0

    def shell(self, head, key, cmd):
        # Replace all kit actions with file fixture operations, never execute setup.sh.
        if "sh setup.sh check" in cmd:
            return 0, "", ""
        if "sh setup.sh " in cmd:
            op = cmd.split()[-1]
            for name, directory, _, raw, _ in entrynav.payloads(menus.plan(self.body), self.profile["Release"], self.body["display"]):
                if directory not in cmd:
                    continue
                if (op, name) == self.fail:
                    return 1, "", "injected failure"
                folder = self.live / name
                if folder.exists():
                    shutil.rmtree(folder)
                if op == "install":
                    folder.mkdir()
                    (folder / ".installed-by-entrynav-apps").touch()
                    with tarfile.open(fileobj=io.BytesIO(raw)) as kit:
                        for member in kit:
                            if member.isfile() and ("/Plugins/" in member.name or member.name.endswith(("/MD5SUMS", "/frameworks.md5"))):
                                p = folder / Path(member.name).name
                                p.write_bytes(kit.extractfile(member).read())
                                p.chmod(member.mode)
                return 0, "", ""
            self.failTest("Unexpected staged kit")
        if cmd.startswith("umask 077 && mkdir /tmp/tbw-entry-"):
            return 0, "", ""
        if cmd.startswith("rm -rf /tmp/tbw-entry-"):
            cmd = cmd.split(" && ")[1]
        self.assertIn(str(self.root), cmd)
        p = subprocess.run(["sh","-c",cmd], text=True, capture_output=True, timeout=60)
        return p.returncode, p.stdout.strip(), p.stderr.strip()

    def test_reinstall_exact_saved_release_and_refuse_different_panel(self):
        self.assertTrue(apps.install(self.body)["Ok"])
        original = tree(self.live)
        self.assertTrue(apps.backups(self.body, "create")["Ok"])
        r = apps.uninstall(self.body)
        self.assertTrue(r["Ok"], r)
        item = next(i for i in apps.backups(self.body, "list")["Items"] if i["path"] == r["Backup"])
        self.body.update(id=item["id"], digest=item["digest"])
        self.assertFalse(apps.backups(dict(self.body, display="800x480"), "restore")["Ok"])
        restored = apps.backups(self.body, "restore")
        self.assertTrue(restored["Ok"], restored)
        self.assertEqual(tree(self.live), original)

    def test_verify_detects_newer_live_release_before_staging(self):
        self.assertTrue(apps.install(self.body)["Ok"])
        saved = apps.backups(self.body, "create")
        item = next(i for i in apps.backups(self.body, "list")["Items"] if i["path"] == saved["Backup"])
        self.body.update(id=item["id"], digest=item["digest"])
        (self.live / "ShiftDeck/VERSION").write_text("other release")
        before = tree(self.root)
        for action in ("check", "restore"):
            result = apps.backups(self.body, action)
            self.assertFalse(result["Ok"], result)
            self.assertIn("ShiftDeck differs", result["Result"])
            self.assertEqual(tree(self.root), before)

    def test_unknown_existing_version_stops_batch_and_disables_restore(self):
        self.assertTrue(apps.install(self.body)["Ok"])
        (self.live / "ShiftDeck/VERSION").write_text("different")
        before = tree(self.live)
        result = apps.uninstall(self.body)
        self.assertFalse(result["Ok"])
        self.assertIn("differs", result["Result"])
        self.assertEqual(result["Completed"], [])
        self.assertEqual(tree(self.live), before)
        item = next(i for i in apps.backups(self.body, "list")["Items"] if i["path"] == result["Backup"])
        check = apps.backups(dict(self.body, id=item["id"], digest=item["digest"]), "check")
        self.assertTrue(check["Verified"])
        self.assertFalse(check["Ok"])

    def test_failure_reverses_completed_install_and_removal(self):
        self.fail = ("install", "ShiftDeck")
        r = apps.install(self.body)
        self.assertFalse(r["Ok"])
        self.assertTrue(r["RollbackVerified"], r)
        self.assertEqual(tree(self.live), {})
        self.fail = None
        self.assertTrue(apps.install(self.body)["Ok"])
        before = tree(self.live)
        self.fail = ("uninstall", "ShiftDeck")
        r = apps.uninstall(self.body)
        self.assertFalse(r["Ok"])
        self.assertTrue(r["RollbackVerified"], r)
        self.assertEqual(tree(self.live), before)


class CodingChecks(unittest.TestCase):
    def test_history_detects_replacement_and_bad_s_records(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(Path, "home", return_value=Path(tmp)):
            def fake(mod, body):
                Path(body["out"]).write_bytes(self.data)
                return {"Ok": True}
            with patch.object(toolkit_bridge, "_toolkit_mod", fake):
                self.data = b"S20530000001C9\n"
                result = toolkit_bridge.coding_backup({"Head":"test"})
                self.assertTrue(result["Ok"], result)
                path = Path(result["Backup"])
                self.assertEqual(toolkit_bridge.coding_history({})["Items"][0]["state"], "Checksum matched")
                path.write_bytes(b"S20530000002C8\n")
                self.assertEqual(toolkit_bridge.coding_history({})["Items"][0]["state"], "Checksum changed")
                for self.data in (b"nonempty", b"", b"S20530000002C9\n", b"S20630000001C9\n"):
                    self.assertFalse(toolkit_bridge.coding_backup({"Head":"test"})["Ok"])


if __name__ == "__main__":
    unittest.main()
