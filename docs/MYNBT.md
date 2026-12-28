# Original NBT · iDrive 4

Based on myNBT-iD4-Apps by Kamil Bugla (Kammelleon), https://github.com/Kammelleon

The Toolbox includes the native pages and previews from [myNBT v1.3.3](https://github.com/Kammelleon/myNBT-iD4-Apps/tree/v1.3.3). The **NBT → iDrive 4** tab is for original NBT running QNX 6.5 on x86. This excludes NBT Evo even when it displays an iDrive 4 interface. CIC, EntryNav and EntryNav2 are also outside the supported target.

**Experimental.** Host tests simulate the filesystem and SSH connection. No physical head unit has been tested with this integration. Installing a plugin can interrupt the display, camera or parking assistance. Use only on a parked vehicle with authorization and stable power.

## What's included

| Page | Layouts | Toolbox support |
|---|---|---|
| Performance | Basic, M Gauges, M Bars, Classic | First install and removal |
| Acceleration Timer | Basic, M Gauges, M Bars, Classic | First install and removal |
| Trip and Fuel | Basic, M Gauges, M Bars, Classic | First install and removal |
| G-Force | Basic, M Gauges, Classic | Check and export |
| Temperatures, Tuning Health, Particulate Filter, Boost and torque | Four each | Check and export |
| Fault memory, xDrive | Original | Check and export |

All ten pages have offline previews and layout ZIPs. **Save layout ZIP** includes the upstream files for one layout, file hashes, corresponding sources and license notices. These are review archives. They omit installer state and vehicle-specific settings. Do not copy them directly onto the car.

Seven pages require additional vehicle profiles, diagnostic configuration or controls. The Toolbox can check their page libraries and compare existing files with the selected release. It does not determine engine compatibility, clear faults or change the drivetrain through this tab. The separate original-NBT Android Auto and CarPlay software is absent from the myNBT release. The NBT Evo add-ons cannot substitute for it.

## Check and install a supported page

1. Open **NBT → iDrive 4**, choose the page, layout and preferred units. The default follows iDrive. You can preview the page offline.
2. Use wired ENET and your existing authorized OpenSSH key or agent. Confirm that the unit already has REMOTE_HMI enabled. Leave TERMINAL_UI unchanged. The Toolbox does not change coding or open SSH on original NBT.
3. Enter the head-unit IP and select **Identify unit**. Return to **Apps** and select **Check selected page**. The Toolbox checks the QNX platform, original plugin path, framework functions, connector and existing page files. It reads the two HMI libraries into memory only. Matching names alone cannot establish hardware compatibility.
4. Confirm the vehicle is parked, the unit and setting are correct, and power can be maintained. Review the target address and layout before selecting **Install page**. The Toolbox stages one complete page, compares uploaded bytes and publishes it only into a vacant directory. It checks the final files again.
5. After success, restart iDrive while parked. Keep NBT powered for at least two minutes after first startup so the upstream startup guard can complete. Check **Vehicle information**. If the display behaves abnormally, stop and obtain qualified assistance.

## Removal and interrupted operations

To remove a matching Toolbox installation, select its original layout and run **Check selected page** again. Choose **Remove page** after confirmation. The entire folder, including settings, moves to a separate directory under `/var/opt/hmi/data/rw/ToolboxID4/`. Save the reported location for manual recovery. Reinstall a different layout only after a successful removal and restart.

Existing foreign or modified pages are left in place. Automatic restore from the NBT Evo and EntryNav2 backup dialog is unavailable for original NBT. On a failed or interrupted operation, preserve the status and paths. Check the live directory, retained files and any active operation before restarting. Never force a retry by clearing a lock.

## Source and notices

The release files remain separate programs. [Page sources](../packages/mynbt/source.zip), [license summary](../packages/mynbt/LICENSE.md) and [notices](../packages/mynbt/NOTICE.md) accompany the bundle. The Windows Apps Manager, its access routines and vehicle reset tools are excluded. Noncommercial use only.
