# Toolbox quick start

**For an existing DME file**, open the Toolbox as described in step 1 and select **DME files** on any tab. Choose or drop one `.bin`, `.ori` or `.irom` file up to 32 MiB. Review the text matches and optionally save a JSON report. **Clear** or close the inspector to discard the results. Skip the vehicle steps below for this offline check.

**For original NBT (iDrive 4)**, follow step 1 and open the **NBT** tab. Use the [myNBT instructions](docs/MYNBT.md) for the 10 pages and 33 layouts. Steps 2–7 below cover NBT Evo and EntryNav2.

1. Extract your download. Open the standalone executable or the portable launcher for your operating system. The portable version needs Python 3.11 or newer. The Toolbox opens in a local browser tab.
2. Select **NBT Evo** or **EntryNav2** at the top. Switching tabs manually clears the current target and confirmations. Expand **Included apps** to see the exact versions before connecting. The three iDrive Plus companion links save a local ZIP for your Android phone. Installation on the phone is separate.
3. Park, keep iDrive awake and connect wired ENET. Confirm the correct head unit and gateway. Use an existing authorized OpenSSH connection. Never attempt firmware changes to resolve an app compatibility error.
4. Choose **Identify unit**. Confirm the platform and panel. The Toolbox selects the appropriate menus. EntryNav2 requires an explicit panel size.
5. Open **Backup & Restore** to save installed menus before a change. See the [restore guide](docs/BACKUPS.md) for restoring or exporting a verified backup. Pick standard or full-screen menus for NBT Evo. Choose at most one tuning suite, and only if it matches the vehicle. For community options, install the Android Auto base before its dependents. The phone companion and vehicle choice should match.
6. Review the target address and selected apps before confirming. Keep the cable connected until the operation finishes. Save the backup location. If anything fails, stop and inspect the report before restarting or retrying.
7. After a successful install, restart iDrive while parked and check the menus. A successful copy cannot verify live vehicle functions.

**Switching formats** requires removing the previous menu format first. Select all fifteen full-screen entries on removal to include their shared runtime. Removing individual entries preserves that runtime. Removing a menu does not reverse vehicle settings.

**Updating full-screen menus** requires selecting all installed full-screen apps together if the renderer or panel has changed. Check that every selected tuning suite and menu still applies to this car.

**iPhone mirroring** has its own [setup and removal guide](docs/MIRRORING.md). Use only while parked.

Full-screen apps and EntryNav2 are previews. Standard HUD Gauges is a retired reference configuration. Phone apps, compatible vehicle hardware, authorized credentials and any proprietary data have their own requirements. See [platforms](docs/PLATFORMS.md) and [notices](NOTICES.md).
