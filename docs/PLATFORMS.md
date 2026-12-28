# Platform support

The wizard checks the connected unit before offering installations. A successful reading of a firmware label alone cannot establish app compatibility.

**Original NBT (iDrive 4)** has its own [myNBT page catalog and checks](MYNBT.md). It uses QNX 6.5 x86 and a separate plugin directory. The table below applies to the other two platforms.

| Capability | NBT Evo | EntryNav2 |
|---|---|---|
| Menus | Fifteen standard or full-screen iDriveDeck menus plus separate legacy HUD and mirroring options | Twelve native beta menus |
| Displays | 800 × 480, 960 × 480, 1280 × 480, 1440 × 540 and 1920 × 720 | Select 800 × 480, 1280 × 480 or 1440 × 540 |
| Compatibility | Exact firmware and both approved framework hashes in [profiles.json](../packages/profiles.json) | ARM Linux and one of three exact framework pairs in the bundled beta archive |
| Android Auto | NBT-AAD with optional tile and info pages | EntryNav2 Android Auto |
| [iPhone Screen Mirroring](MIRRORING.md) | ID6 V20153I, 1280 × 480 and working wireless CarPlay | Unavailable |
| Coding and CarPlay plans | Available separately | Unavailable |

- Full-screen iDrive Appearance and Airplay both register connector 248. Use one at a time. Standard iDrive Appearance uses a different connector.
- The standard Road Jet and BEAMer menus require 1280 × 480. Use only while parked.
- Legacy HUD Gauges requires the reference N18032I 340i with factory HUD, a 1280 × 480 panel and its reference gateway. Upstream retired this menu.
- The three EntryNav2 profiles correspond to W2408C1R, Q2051B1R and C1643D1R. The Toolbox checks the hashes and the kit’s compatibility report. Unknown profiles stay blocked.
- NBT Evo app compatibility and the separate firmware access tools have independent requirements. See the [safety notes](SSH_STYLES.md). Use an authorized OpenSSH connection directly to the HMI node. The application does not open SSH on EntryNav2.
- Dashboard readings and controls also depend on vehicle hardware, calibration and available data. The offline checks cannot validate these.
