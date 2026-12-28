# Building and refreshing the Toolbox

The production entry point is `app.py`. It serves `source/index.html` on a random local session path and dispatches to `tools/toolbox.py`. Both the portable ZIP and PyInstaller executable include the same package index. The archived three-menu Go preview under `source/` is independent of the production build.

| Component | Responsibility |
|---|---|
| `source/dme-inspector.js` | Inspect user-selected files in a browser worker with network access disabled |
| `tools/bundle.py` | Check local resources against `packages/bundle.json` and expose the Toolbox version |
| `tools/apps/mynbt.py` | Check original NBT, serve release resources and stage supported iDrive 4 pages |
| `tools/apps/menus.py` | Define the selectable menus, formats, display rules and dependencies |
| `tools/apps/app_installer.py` | Identify the unit, validate the NBT Evo selection, stage, back up and publish folders |
| `tools/apps/snapshots.py` | Record per-unit inventories, verify saved files and export menu archives |
| `tools/apps/entrynav.py` | Match ARM Linux framework pairs and validate the appropriate beta archives |
| `tools/addons/addon_kit.py` | Prepare included kits, check prerequisites and record results |
| `scripts/bundle-sources.json` | Pin the standard menu revision and release assets with SHA-256 hashes |

## Verify and package

Run these checks from the repository root on Python 3.11 or newer.

```sh
python -m unittest discover -s tests
python tests/smoke_app.py
python build.py portable
python build.py exe
```

Run `node --test tests/dme-inspector.test.cjs` with Node 22 or newer for the synthetic DME file tests. With Playwright and Chromium installed, run `node tests/wizard.cjs` to exercise all three tabs, backup history, verification, restore, ZIP export, local file handling, report exports and the iPhone controls using simulated vehicle replies. Set `CHROMIUM` to use a specific browser executable.

The last build step requires PyInstaller installed on the target OS. The [workflow](../.github/workflows/release.yml) builds Windows and macOS artifacts for the main branch, manual runs and version tags. Only a version tag publishes a GitHub release. Exercise the built executable with `python tests/smoke_app.py PATH_TO_EXECUTABLE`. The smoke test uses localhost and checks the package inventory, Android companion exports, session protections and shutdown.

## Review upstream updates

Run `python scripts/sync_bundle.py --check` to compare the last reviewed main branch, installer prerelease, community releases, iDrive Plus USB kit and Airplay and myNBT assets. The command reports changes without modifying the bundle. The Toolbox stays offline during a vehicle session.

1. Check licenses, asset hashes, release notes and compatibility before updating `scripts/bundle-sources.json`. The iDriveDeck v0.8.1 release is the MIT baseline. A subsequent licensing-only commit is recorded as `reviewed_main`. The mirror is pinned to the MIT v2.0.2 plugin release. Review later licenses separately. Keep the corresponding receiver source with each build.
2. Use a clean [iDriveDeck](https://github.com/inotbarnacle/iDriveDeck) checkout at the pinned `commit`. Run `python scripts/sync_bundle.py --upstream /path/to/iDriveDeck`. An optional `--cache PATH` supplies original downloads. Missing files are fetched and checked against the pins.
3. The importer reads standard packages from the checkout and panel artwork from the paired release. It fills missing full-screen image references from that release’s matching native assets. For EntryNav2, the build uses Go 1.21+ and the checkout’s `layout.go` with `scripts/entry_layouts.go` to generate the two extra panel sizes. Go is only needed for a refresh. The Trio Collector, CarPlayDeck, withdrawn HUD-Deck and separate USB update packs are outside the desktop menu catalog.
4. Update `tools/apps/menus.py`, tests and documentation if menus change. Run the checks above. Review `packages/bundle.json` and commit the verified package set and portable ZIP together.

The packaged framework profile list comes from upstream. Capture-only rows are excluded. The old Go and native development files target earlier menus.


## Refreshing myNBT

The full import also needs 7-Zip (`7zz`, `7z` or `7za`) on PATH. End users do not need it. The importer verifies the Windows release checksum, the tagged source ZIP and its commit, then extracts only the ten reviewed dashboard directories without executing the Manager. For a cached refresh supply the original Manager filename and `mynbt-v1.3.3-source.zip` from the tagged GitHub source archive. Review new app IDs, styles, source, attribution and licensing before changing pins. Run `python -m unittest discover -s tests -p test_mynbt.py` and the browser test. The original NBT installer uses existing authorized access and has a separate direct installation allowlist.
