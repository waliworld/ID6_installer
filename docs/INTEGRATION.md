# Building and refreshing the Toolbox

The production entry point is `app.py`. It serves `source/index.html` on a random local session path and dispatches to `tools/toolbox.py`. Both the portable ZIP and PyInstaller executable include the same package index. The archived three-menu Go preview under `source/` is independent of the production build.

| Component | Responsibility |
|---|---|
| `tools/bundle.py` | Check local resources against `packages/bundle.json` and expose the Toolbox version |
| `tools/apps/menus.py` | Define the selectable menus, formats, display rules and dependencies |
| `tools/apps/app_installer.py` | Identify the unit, validate the NBT Evo selection, stage, back up and publish folders |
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

The last step requires PyInstaller installed on the target OS. The [workflow](../.github/workflows/release.yml) builds Windows and macOS artifacts for the main branch, manual runs and version tags. Only a version tag publishes a GitHub release. Exercise the built executable with `python tests/smoke_app.py PATH_TO_EXECUTABLE`. The smoke test uses localhost and checks the package inventory, Android companion exports, session protections and shutdown.

## Review upstream updates

Run `python scripts/sync_bundle.py --check` to compare the standard revision, latest installer prerelease and four community releases against their pins. The command reports drift without modifying files. Release assets and the standard branch can change independently.

1. Review upstream changes, release hashes, licenses, compatibility and required notices. Update `scripts/bundle-sources.json` only for reviewed versions. If menus change, update the tables in `scripts/compact.py` and `tools/apps/menus.py`, the tests and documentation.
2. Use a clean [iDriveDeck](https://github.com/inotbarnacle/iDriveDeck) checkout at the pinned revision. Install Pillow on the build machine for compact artwork. Run `python scripts/sync_bundle.py --upstream /path/to/iDriveDeck`. An optional `--cache PATH` supplies already downloaded release files and licenses. Missing inputs are fetched and checked against the pins.
3. The importer uses the standard packages from that checkout. It generates compact artwork for 800 × 480 and 960 × 480 and takes the other formats from the installer payload release. It retains the previous HUD archive. The external Trio Collector utilities are desktop diagnostics, outside the menu catalog.
4. Run the checks above. Compare `packages/bundle.json` to the reviewed inputs and commit the updated packages and portable ZIP together. The installer never retrieves or activates unreviewed updates on a connected vehicle.

The packaged framework profile list comes from upstream. Capture-only rows are excluded. Do not rely on the old Go and native development files to reconstruct these release payloads. Their generators target older menus.
