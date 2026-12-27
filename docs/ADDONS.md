# Built-in community add-ons

All four head-unit kits are included under `packages/community/`. The wizard verifies each archive before extracting it locally. No kit folder, separate release download or USB stick is required by the wizard. Releases are pinned in [bundle sources](../scripts/bundle-sources.json). See [NOTICES.md](../NOTICES.md) for noncommercial terms and attribution.

| Add-on | Version | Requirements |
|---|---|---|
| Android Auto for NBT Evo | v1.9.134 | Compatible NBT Evo hardware and active CarPlay Wi-Fi |
| Android Auto home-screen tile | v5 | NBT-AAD installed |
| iDrive Plus info pages | v2.43.1 companions, USB v28 from v2.37 | NBT-AAD and matching Android companion |
| EntryNav2 Android Auto | v1.1.0 | Compatible EntryNav2, successful kit preflight |

On the NBT Evo tab, expand the included app list at the top of the Toolbox to save **BMW Plus**, **MINI Plus** or **Supra Plus**. The ZIP includes the original Android APK and license. Install it separately on your phone. Pick the matching brand in the iDrive Plus card. News, fuel and traffic coverage is Italy-specific. Live content requires phone connectivity.

The desktop installer stages the selected kit locally, redirects the tile and info-page scripts’ USB source lookup to that staged folder and verifies file transfers. It records the backup location and installation marker on the head unit. Removing NBT-AAD requires removing its dependent add-ons first. An interrupted community installation can require manual restoration. Review the reported backup before restarting or retrying.

The native menus use a separate staged installation within the same app. See [platforms](PLATFORMS.md).
