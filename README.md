# TunedByWali NBT Evo Toolbox

**[Download the v0.5.0 portable Toolbox](https://github.com/waliworld/ID6_installer/raw/refs/heads/main/dist/TBW-NBT-Toolbox-v0.5.0-portable.zip)** · [Quick start](Quick%20Start.md) · [Standalone builds](https://github.com/waliworld/ID6_installer/actions/workflows/release.yml)

One desktop app includes the native menus, community kits, Android companions, compatibility checks and recovery tools. Open the included apps list before connecting a vehicle to see the installed bundle version. The installer reads local packages and never fetches code during a vehicle session.

For **noncommercial use only**. Keep the included licenses and [required notices](NOTICES.md). Use only on a parked vehicle you own or are authorized to work on. These are preview builds. Offline tests cannot establish compatibility with your car.

## What’s inside

| Group | Included menus |
|---|---|
| Instruments | BoostDeck, ShiftDeck, WarmDeck, LaunchDeck, HybridDeck |
| Diagnostics | Engine Fault Codes |
| Tuning | Choose at most one of MHD+ Suite, Bootmod3 Suite or MG Flasher |
| Optional | xDrive Control (experimental), Road Jet and BEAMer |
| Legacy | HUD Gauges for the matching reference 340i factory HUD only |

The twelve current menus are available in standard NBT Evo, full-screen NBT Evo preview and EntryNav2 beta formats. The legacy HUD is a thirteenth option in standard mode only. Full-screen menus use a shared runtime. Some features require specific vehicle modules or compatible tunes.

The [community add-ons](docs/ADDONS.md) include Android Auto for NBT Evo, its home-screen tile, iDrive Plus info pages and EntryNav2 Android Auto. The BMW Plus, MINI Plus and Supra Plus Android companions can be saved from the offline app list. Each companion runs separately on its phone.

## Getting started

- **Standalone** — one executable per platform, built by [GitHub Actions](https://github.com/waliworld/ID6_installer/actions/workflows/release.yml). Extract the artifact before opening it. Python is included.
- **Portable ZIP** — extract the whole folder and open the Windows or Mac launcher. Use Python 3.11 or newer. From source, run `python app.py`.
- The local browser interface needs OpenSSH for vehicle operations. Use a wired connection and an already authorized SSH key or agent. Do not assume app compatibility implies firmware modification support. Read the [safety notes](docs/SSH_STYLES.md) before considering any SSH changes.
- Open **Identify unit** to check the connected platform and framework fingerprints. Confirm the correct panel and selections in **Apps**. Save the backup path before restarting. The [platform guide](docs/PLATFORMS.md) explains the differences.
- Coding backup and CarPlay planning are separate from menu installation. The CarPlay buttons prepare plans. They do not complete vehicle activation or a signed write. Proprietary vehicle data and owner credentials are outside the bundle.

## Where the packages come from

Standard menus come from [iDriveDeck at 9ded391](https://github.com/inotbarnacle/iDriveDeck/tree/9ded3910ca77d628ebe381e95cbb7adb0c78738d/packages). Full-screen and EntryNav2 resources come from its [v0.7.19 prerelease](https://github.com/inotbarnacle/iDriveDeck/releases/tag/installer-v0.7.19). HUD Gauges was retired upstream and is retained from the previous Toolbox. The older Go preview and native sources in `source/` are development references. The current desktop distribution is built from `app.py`, `tools/`, `source/index.html` and the verified packages.

[Bundle hashes](packages/bundle.json) · [Pinned upstream sources](scripts/bundle-sources.json) · [Build and sync instructions](docs/INTEGRATION.md) · [Change notes](CHANGELOG.md)
