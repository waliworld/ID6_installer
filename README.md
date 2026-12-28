# iDrive Toolbox

**[Download the v0.8.0 portable Toolbox](https://github.com/waliworld/ID6_installer/raw/refs/heads/main/dist/iDrive-Toolbox-v0.8.0-portable.zip)** · [Quick start](Quick%20Start.md) · [Standalone builds](https://github.com/waliworld/ID6_installer/actions/workflows/release.yml)

One desktop app includes the native menus, community kits, Android companions, compatibility checks and recovery tools. Choose **NBT Evo**, **EntryNav2** or **NBT (iDrive 4)** at the top to browse the included apps offline. Identification checks the connected unit independently and switches to the matching tab. The installer reads local packages and never fetches code during a vehicle session.

For **noncommercial use only**. Keep the included licenses and [required notices](NOTICES.md). Use only on a parked vehicle you own or are authorized to work on. These are preview builds. Offline tests cannot establish compatibility with your car.

## Original NBT · iDrive 4

Based on myNBT-iD4-Apps by Kamil Bugla (Kammelleon), https://github.com/Kammelleon

The [myNBT integration](docs/MYNBT.md) includes ten native pages and 33 layouts from v1.3.3. Browse previews, save release archives and check the selected page against the original NBT frameworks. Performance, Acceleration Timer and Trip and Fuel support first installation and removal of matching Toolbox copies. Seven additional pages are available for inspection and export. This release excludes the separate original-NBT phone projection package and the Windows Manager.

Use existing authorized OpenSSH access and confirm REMOTE_HMI is enabled. The iDrive 4 tab is exclusive to original NBT on QNX 6.5 x86. This integration has only been tested in simulation.

## Backup & Restore

For NBT Evo and EntryNav2, choose **Identify unit**, then **Backup & Restore** in the header. Save installed menus, review backup history, verify a selection and restore supported sets. Export a ZIP to keep an offline copy. For EntryNav2, confirm the display in **Apps** first. **Coding files** provides read-only local history. See the [restore guide](docs/BACKUPS.md) for compatibility, limits and interrupted operations.

## Offline DME file inspection

Choose **DME files** in the header on any tab. Open an existing `.bin`, `.ori` or `.irom` file up to 32 MiB. The inspector looks for readable program and calibration IDs, engine and chassis codes, generation and controller names. It marks missing fields **Unknown**. Text matches alone cannot establish compatibility or authenticity.

The file stays in your browser. **Save JSON report** exports the detected labels, file size and SHA-256 fingerprint. The inspector has no vehicle connection and cannot modify files, unlock a DME or flash firmware.

## iPhone Screen Mirroring

Open **NBT Evo → iPhone mirroring** for the native Airplay receiver. This preview requires NBT Evo ID6 firmware V20153I, matching frameworks, a detected 1280 × 480 display and working wireless Apple CarPlay. Use it only while parked. The receiver has no automatic speed lockout. Read the [setup guide and limitations](docs/MIRRORING.md) before installing.

## What’s inside

| Group | Included menus |
|---|---|
| Instruments | BoostDeck, ShiftDeck, WarmDeck, LaunchDeck, HybridDeck |
| Diagnostics | Engine Fault Codes |
| Tuning | Choose at most one of MHD+ Suite, Bootmod3 Suite or MG Flasher |
| Optional | xDrive Control (experimental), Road Jet and BEAMer |
| Additional NBT Evo apps | iDrive Appearance, SportDeck, DPFDeck |
| Native iPhone receiver | Airplay for the reference NBT Evo ID6 setup |
| Legacy | HUD Gauges for the matching reference 340i factory HUD only |

NBT Evo offers 15 iDriveDeck menus in standard and full-screen formats. Full-screen menus include the shared runtime and ID6 App Updates. Legacy HUD Gauges is standard-only. Airplay installs separately and conflicts with full-screen iDrive Appearance. EntryNav2 offers the original 12 menus in its native beta format. Some features require specific vehicle modules or compatible tunes.

The [community add-ons](docs/ADDONS.md) include Android Auto for NBT Evo, its home-screen tile, iDrive Plus info pages and EntryNav2 Android Auto. The BMW Plus, MINI Plus and Supra Plus Android companions can be saved from the offline app list. Each companion runs separately on its phone.

## Getting started

- **Standalone** — one executable per platform, built by [GitHub Actions](https://github.com/waliworld/ID6_installer/actions/workflows/release.yml). Extract the artifact before opening it. Python is included.
- **Portable ZIP** — extract the whole folder and open the Windows or Mac launcher. Use Python 3.11 or newer. From source, run `python app.py`.
- The local browser interface needs OpenSSH for vehicle operations. Use a wired connection and an already authorized SSH key or agent. Do not assume app compatibility implies firmware modification support. Read the [safety notes](docs/SSH_STYLES.md) before considering any SSH changes.
- Open **Identify unit** to check the connected platform and framework fingerprints. Confirm the correct panel and selections in **Apps**. Save the backup path before restarting. The [platform guide](docs/PLATFORMS.md) explains the differences.
- Coding backup and CarPlay planning are separate from menu installation. The CarPlay buttons prepare plans. They do not complete vehicle activation or a signed write. Proprietary vehicle data and owner credentials are outside the bundle.

## Where the packages come from

Standard menus come from [iDriveDeck at 06931b4](https://github.com/inotbarnacle/iDriveDeck/tree/06931b40211482b0e99132efbc12626d4975e34a/packages). Full-screen and EntryNav2 resources come from its [v0.8.1 prerelease](https://github.com/inotbarnacle/iDriveDeck/releases/tag/installer-v0.8.1). This build excludes HUD-Deck from the withdrawn v0.8.0 release. HUD Gauges was retired upstream and is retained from the previous Toolbox. The older Go preview and native sources in `source/` are development references. The current desktop distribution is built from `app.py`, `tools/`, `source/index.html`, `source/dme-inspector.js` and the verified packages.

[Bundle hashes](packages/bundle.json) · [Pinned upstream sources](scripts/bundle-sources.json) · [Build and sync instructions](docs/INTEGRATION.md) · [Change notes](CHANGELOG.md)
