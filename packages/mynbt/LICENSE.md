# Licenses

This repository consists of parts under different licenses. [NOTICE.md](NOTICE.md) says which file is under which.

| Part | License |
|---|---|
| The MOST and DSI client in `platform/most-dsi/`, from NBT-AAD by nanaisu | [PolyForm Noncommercial License 1.0.0](LICENSE-PolyForm-Noncommercial-1.0.0.md) |
| The bridge board for wireless CarPlay in `apps/android-auto-and-carplay/tools/wireless-bridge/`: Valentin Radu's relay and the Raspberry Pi 3 A+ setup | [GNU General Public License version 3](LICENSE-GPL-3.0.txt) (`GPL-3.0-only`), with the additional permission in NOTICE.md |
| Kamil Bugla's myNBT-iD4-Apps parts: the Apps Manager in `manager/`, the apps in `apps/boost-and-torque/`, `apps/boost-sport/`, `apps/acceleration-timer/`, `apps/trip-and-fuel/` and `apps/g-force/`, `platform/idrive/`, `platform/sport-page/`, `platform/sport-reader/` and their tools, listed in NOTICE.md | GNU General Public License version 3 (`GPL-3.0-only`) with an author attribution term and the additional permission in NOTICE.md; both diagnostic readers contain the PolyForm NBT-AAD client |
| Saira Condensed Bold and Medium | [SIL Open Font License 1.1](platform/sport-page/panel/fonts/OFL.txt) |

**Android Auto and CarPlay** are not in this repository or its releases. The Apps Manager downloads them from
[valinet/nbt-aacp](https://github.com/valinet/nbt-aacp), under that project's licenses, for noncommercial use.

**Binary releases** of the Apps Manager: the Manager and the apps' page libraries under the GNU General Public License
version 3; the readers `nbt_boost` and `nbt_sport` contain the PolyForm client, so a release as a whole may only be used
for noncommercial purposes. Details: [NOTICE.md](NOTICE.md#binary-releases).
