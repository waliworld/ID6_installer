# Platform support

The wizard checks the connected unit before offering installations. A successful reading of a firmware label alone cannot establish app compatibility.

| Capability | NBT Evo | EntryNav2 |
|---|---|---|
| Menus | Twelve standard or full-screen menus | Twelve native beta menus |
| Displays | 800 × 480, 960 × 480, 1280 × 480, 1440 × 540 and 1920 × 720 | Select 800 × 480 or 1280 × 480 |
| Compatibility | Exact firmware and both approved framework hashes in [profiles.json](../packages/profiles.json) | ARM Linux and one of three exact framework pairs in the bundled beta archive |
| Android Auto | NBT-AAD with optional tile and info pages | EntryNav2 Android Auto |
| Coding and CarPlay plans | Available separately | Unavailable |

- The standard Road Jet and BEAMer menus require 1280 × 480. Use only while parked.
- Legacy HUD Gauges requires the reference N18032I 340i with factory HUD, a 1280 × 480 panel and its reference gateway. Upstream retired this menu.
- The three EntryNav2 profiles correspond to W2408C1R, Q2051B1R and C1643D1R. The Toolbox checks the hashes and the kit’s compatibility report. Unknown profiles stay blocked.
- NBT Evo app compatibility and the separate firmware access tools have independent requirements. See the [safety notes](SSH_STYLES.md). Use an authorized OpenSSH connection directly to the HMI node. The application does not open SSH on EntryNav2.
- Dashboard readings and controls also depend on vehicle hardware, calibration and available data. The offline checks cannot validate these.
