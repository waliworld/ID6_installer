# Change notes

## iDrive Toolbox v0.8.0

- Adds an original NBT iDrive 4 tab with ten myNBT v1.3.3 pages, 33 offline previews, per-layout export, sources and license notices.
- Adds checks for original NBT, x86 page libraries, framework functions, matching files and connector conflicts. Supports first installation and removal of Toolbox copies of Performance, Acceleration Timer and Trip and Fuel.
- Keeps the seven other pages available for inspection and export. Excludes the separate Android Auto and CarPlay project and the Windows Manager. No physical iDrive 4 testing has been performed.

## iDrive Toolbox v0.7.1

- Checks required NBT Evo release files against the bundled package, including damage that predates a backup. Older or modified program files can still be exported for review.
- Checks every required file in the shared full-screen runtime before a partial restore. Checks again under the installation lock.
- Checks existing EntryNav2 app versions during Verify and again before making changes.

## iDrive Toolbox v0.7.0

- Adds on-unit backup history, manual menu snapshots, SHA-256 verification, ZIP export and confirmed restore. Preserves the replaced folders and verifies the restored files.
- Checks NBT Evo file operations before taking the lock. Removes the inactive legacy lock action from the desktop workflow and reports locks for review.
- Adds EntryNav2 rollback across supported menu selections and exact-kit restore. Rejects automatic restore for unverified or incompatible snapshots.
- Validates local coding file structure, records a checksum and shows read-only coding history. See the [backup guide](docs/BACKUPS.md).

## iDrive Toolbox v0.6.1

- Renames the desktop app and downloads to iDrive Toolbox. New coding backups default to `~/iDrive Toolbox/Backups`. Previous backups and installation markers stay in their original locations.
- Adds **DME files** on both tabs for read-only inspection of existing files. It shows readable labels and a SHA-256 fingerprint and can save a JSON report. Results come from text found in the file and may be incomplete.

## Toolbox v0.6.0

- Adds NBT Evo and EntryNav2 tabs, keyboard navigation and filtered offline catalogs. Changing tabs clears the previous connection, selections and confirmations.
- Integrates the native Airplay iPhone receiver from CalgonDD v2.0.2 on the reference ID6 setup. Includes source and notices for the separate GPL receiver. Blocks the connector conflict with full-screen iDrive Appearance.
- Updates iDriveDeck to v0.8.1, including iDrive Appearance, DPFDeck, SportDeck and the 1440 × 540 EntryNav2 layout. Excludes withdrawn HUD-Deck. Restores five missing sets of fallback images and checks the shared runtime before partial updates.
- Updates NBT-AAD to v1.9.134, EntryNav2 Android Auto to v1.1.0 and iDrive Plus companions to v2.43.1. The USB v28 kit and v5 tile are unchanged.

## Toolbox v0.5.0

- Bundles all twelve current iDriveDeck menus with standard and full-screen NBT Evo formats, native EntryNav2 beta kits and a separate legacy HUD option.
- Includes four community kits and the three iDrive Plus Android companions. Adds offline verification, package source pins and an upstream drift check.
- Adds hardware and menu conflict checks, per-app gateway handling, target-change resets and persistent coding backups.
- Ships one Python-based desktop interface for portable, Windows and macOS builds.

## Earlier upstream notes

- **MOST fallback** covers Bootmod3 map switching, Exhaust Flap and Active Sound, plus the dedicated Exhaust Flap submenu in MHD+ Suite. Bootmod3 burble presets and xDrive still require HSFZ.
- **Desktop installers v0.7.1 beta** embed both rebuilt workers.

- **BoostDeck** has faster gauge updates, a new layout, an Active Ethanol gauge, and metric measurements under OPTIONS.
- **ShiftDeck** performance improvements.
- **MHD+ Suite** groups map switching, exhaust flap control, and Max Cooling. The new Max Cooling tiles show the last request accepted by the DME.
- **Bootmod3 Suite** adds a new control menu for compatible CustomROM tunes. Beta.
- **xDrive Control (experimental)** adds an xDelete-style menu for temporary rear-wheel drive on supported DSC variants.
- **Engine Fault Codes** reads engine codes and shows their descriptions when available. It can read codes even when the DME refuses to clear them.
- **HUD Gauges** adds a curved windshield tachometer and numeric boost in PSI, with a persistent on/off checkbox. The packaged build targets the reference 340i with its factory HUD.
- **Dashboard diagnostics** uses the MOST fallback from PR #9 in the packaged workers. A per-app gateway address can be set in gateway-ip.txt.
- **Exhaust Flap** moves under MHD+ Suite → Options, alongside Max Cooling.
- **Desktop installers** add a read-only compatibility check and recognize matching N18092I and P18362I framework captures.
- **xDrive Control (experimental)** distinguishes missing DSC replies, negative replies, and detected DSC indices outside the write allowlist.
