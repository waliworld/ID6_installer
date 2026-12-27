# Backup & Restore

Open **Backup & Restore** in the desktop header. **Head unit** shows menu backups on the connected unit. **Coding files** checks local NBT Evo coding files and works offline. These tools do not restore firmware, feature certificates, engine settings or a full factory image.

## Save and restore menus

1. Park, keep iDrive powered and connect via wired ENET with your existing authorized access. Choose **Identify unit**. On EntryNav2, select the confirmed screen size in **Apps**. On NBT Evo, **Coding & FSC → Identify & read VIN** can link the session to a VIN. Confirm it belongs to this vehicle.
2. Open **Backup & Restore → Head unit**. Choose the menu group and select **Back up now**. This saves installed folders for that group. Updates, removals and restores also preserve the affected existing folders. A first install with no previous folders has nothing to save.
3. Select the desired entry by date, operation and folder names. To undo an update, choose **Before update**. A later **Before removal** entry contains the version removed. The menu group dropdown affects the new backup, not which history item is selected.
4. Select **Verify**. Check the target, firmware, display and names. Restore rechecks the source and compatibility. If a VIN was linked when the backup was created, identify that VIN again. Never continue on a different unit.
5. Select **Restore** and review the confirmation. Keep power and ENET connected. After success, restart iDrive while parked. Open the restored menus and verify the other apps. **Before restore** holds the previous folders if any were replaced. Restoring folders does not delete unrelated menus or undo vehicle settings.

**Export ZIP** downloads a verified archive for safekeeping on your computer or USB drive. Select the destination in your browser. Export needs the head unit's `base64` and `wc` tools and supports up to 64 MiB of files. Keep the original on the unit. The app cannot import ZIPs or restore from arbitrary paths. Treat exported settings as private.

## What can be restored

| Type | Behavior |
|---|---|
| NBT Evo standard menus | Every required program file must match the bundled release for the detected display and firmware. Saved gateway addresses and extra settings are preserved. |
| NBT Evo full-screen | Checks the complete shared runtime and panel. Keep a complete manual backup before changing formats. A partial set requires its matching runtime. |
| iPhone mirroring | Requires the supported NBT Evo configuration and working wireless CarPlay. |
| EntryNav2 | Restores only a saved menu set that matches the bundled kit byte for byte. Verify also checks any existing copies of the selected menus before enabling Restore. It runs the matching verified installer and checks the resulting folders. External settings and system state are outside this check. |
| Legacy or incomplete folders | Shown for manual review if recognizable. The Toolbox cannot establish their original checksums. |
| Community add-ons | Use the kit's own removal or recovery instructions. These kits manage files outside the menu area. |
| Coding files | Local read-only history with S-record length and checksum checks. New backups have a separate SHA-256 record. These checks cannot establish coding authenticity, vehicle compatibility or a valid signature. No coding restore or ECU write is included. |

## Where the data lives

The NBT Evo root is `/var/opt/hmi/data/ID5/PluginBackups/`. EntryNav2 uses `/var/local/data/EntryNavApps/`. A random marker identifies the backup root on that unit. The inventory records the release, display, operation, app names, file hashes and executable flags. A linked VIN is stored as a digest. The marker and checksums help prevent accidental mix-ups. They cannot authenticate a maliciously altered filesystem. Only use backups from your own trusted unit.

Local coding history reads `~/iDrive Toolbox/Backups/coding-*/coding-backup.ncd`. New records include the file hash and the final four VIN characters when available. Custom paths and older backup locations remain untouched. Keep a separate copy of the original files.

## If an operation stops

Record the status and backup directory. Check the current folders and any active operations before retrying or restarting. Never delete an installation lock to force a retry. NBT Evo checks file operations before taking the lock. A failed move or failed restore verification triggers a rollback attempt. A failed rollback retains the lock for inspection. A disconnected session or power loss can interrupt cleanup.

EntryNav2 checks all selected kits and copies existing managed folders before changing them. If a later step fails, the app works backward through attempted menus using verified release kits and checks the resulting plugin folders. It blocks multi-app changes when an existing folder cannot be reconstructed. A different previous release may require manual recovery after a single-app update. Keep the backup and seek qualified help if the reported rollback is incomplete.

The separate dark-screen recovery scan and SSH settings do not restore saved menu folders. No physical head-unit testing is represented by the automated tests.
