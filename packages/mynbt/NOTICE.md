# Notices

## This project

myNBT-iD4-Apps (<https://github.com/Kammelleon/myNBT-iD4-Apps>) grew out of Valentin Radu's fork
(<https://github.com/valinet/nbt-aacp>) of JayJay3071's nbt-android-auto (<https://github.com/JayJay3071/nbt-android-auto>).
Android Auto and CarPlay themselves are no longer part of it: the Apps Manager downloads them from Valentin Radu's
releases. A few files from both projects remain and are listed below. Earlier versions of this repository keep the
licenses they were published under.

A file that carries an `SPDX-License-Identifier` line is under the license named there.

Required Notice: Copyright (c) 2026 the NBT Android Auto contributors

Required Notice: Copyright (c) 2026 Valentin Radu <valentin.radu@valinet.ro>

Required Notice: Copyright (c) 2026 JayJay3071 and the NBT Android Auto contributors

## Android Auto and CarPlay

The package the Apps Manager installs is a release of <https://github.com/valinet/nbt-aacp>. It is not part of this
repository or of its releases: the Manager downloads it from that project to the user's PC when the user asks for it.
It is under the licenses that project states in its own `LICENSE` and `NOTICE.md`; parts of it are under the PolyForm
Noncommercial License 1.0.0, so it may only be used for noncommercial purposes.

## Binary releases

A release of the Apps Manager carries the apps built from this repository as separate programs. Each is conveyed under
the license of the files it is built from: the Apps Manager and the apps' page libraries under the GNU General Public
License version 3 (see [myNBT-iD4-Apps parts](#mynbt-id4-apps-parts)). The programs `nbt_boost`, `nbt_sport`, `nbt_trip`, `nbt_faults` and `nbt_xdrive`
are built with a PolyForm part (see [NBT-AAD](#nbt-aad)), so a release as a whole may only be used for noncommercial purposes.

The source of every release is this repository, <https://github.com/Kammelleon/myNBT-iD4-Apps>, at the tag of the release.

Required Notice: Copyright (c) 2026 nanaisu - NBT-AAD (https://github.com/Sq00ky/Supra-iDrive6-Android-Auto)

## NBT-AAD

`platform/most-dsi/` (the MOST and DSI client) is taken from or based on NBT-AAD by nanaisu,
<https://github.com/Sq00ky/Supra-iDrive6-Android-Auto>, licensed under the
[PolyForm Noncommercial License 1.0.0](LICENSE-PolyForm-Noncommercial-1.0.0.md), and was reworked by Valentin Radu and
JayJay3071 under the same license.

Required Notice: Copyright (c) 2026 nanaisu - NBT-AAD (https://github.com/Sq00ky/Supra-iDrive6-Android-Auto)

## GPLv3 parts by Valentin Radu

The relay of the wireless CarPlay bridge board, `apps/android-auto-and-carplay/tools/wireless-bridge/common/`, is
licensed under the GNU General Public License version 3 (see [LICENSE-GPL-3.0.txt](LICENSE-GPL-3.0.txt),
`SPDX-License-Identifier: GPL-3.0-only`), with the additional permission below.

Copyright (C) 2026 Valentin Radu

Additional permission under GNU GPL version 3 section 7: If you modify this program, or any covered work, by linking
or combining it with the libraries of the NBT head unit (its operating system and its NVIDIA multimedia and
window libraries, such as `libnmsdk.so`, `libKD.so` and `libwal_nvidia.so`, and the libraries they use), containing
parts covered by the terms of their own licenses, the licensors of this program grant you additional permission to
convey the resulting work. Corresponding Source for a non-source form of such a combination shall not include the
source code for the parts of those libraries.

## GPLv3 parts by JayJay3071

Copyright (C) 2026 JayJay3071 and the NBT Android Auto contributors, GNU General Public License version 3 (see
[LICENSE-GPL-3.0.txt](LICENSE-GPL-3.0.txt), `SPDX-License-Identifier: GPL-3.0-only`):

- the Raspberry Pi 3 A+ variant of the bridge board, `apps/android-auto-and-carplay/tools/wireless-bridge/raspberry-pi-3a-plus/`
  (adapted from Valentin Radu's Radxa files; `nbt-gadget.sh` keeps his copyright line), and
  `apps/android-auto-and-carplay/tools/wireless-bridge/README.md`
- the installer `nbt_aa_installer.py` of his nbt-android-auto, of which `manager/src/nbt/phone/` and
  `manager/src/nbt/restart.js` are ports to JavaScript (see [myNBT-iD4-Apps parts](#mynbt-id4-apps-parts))

## myNBT-iD4-Apps parts

These files are from myNBT-iD4-Apps by Kamil Bugla (Kammelleon) and its further work in this repository:

- the Apps Manager, the Windows app that installs the apps: `manager/`, `package.json`, `package-lock.json`
- the app Boost and torque (`apps/boost-and-torque/`)
- the new Performance app (`apps/boost-sport/`) and its preview (`docs/images/performance-boost.png`)
- the Acceleration Timer app (`apps/acceleration-timer/`) and its preview
  (`docs/images/acceleration-timer.png`)
- the Trip and Fuel app (`apps/trip-and-fuel/`) and its preview (`docs/images/trip-and-fuel.png`)
- the G-Force app (`apps/g-force/`) and its preview (`docs/images/g-force.png`)
- the Temperatures app (`apps/engine-temperatures/`) and its preview
  (`docs/images/engine-temperatures.png`)
- the Tuning Health app (`apps/tuning-health/`) and its preview
  (`docs/images/tuning-health.png`)
- the Particulate filter app (`apps/particulate-filter/`), its filter picture and its preview
  (`docs/images/particulate-filter.png`)
- the Fault memory app (`apps/fault-codes/`) and its preview (`docs/images/fault-codes.png`)
- the xDrive app (`apps/xdrive/`) and its preview (`docs/images/xdrive.png`)
- the code every page app shares: `platform/idrive/` (iDrive framework declarations, startup guard, page log)
  and `tools/build/idrive_page.py`
- the code the Sport pages share: `platform/sport-page/` (page lifecycle, CDS plumbing, image sets, panel
  drawing) and `platform/sport-reader/` (the DME reader `nbt_sport` and its record format)
- `platform/picture/` (writing a PNG on the head unit)
- `tools/build/build_manager_payload.py`, `tools/build/elf_symbols.py`, `tools/build/qnx_toolchain.py`,
  `tools/ci/pack_toolchain.py`, `tools/test/run_host_tests.sh`, `.github/workflows/apps-manager.yml`
- `docs/images/apps-manager.png` and `docs/images/boost-and-torque.png`
- the Apps Manager's installer for Android Auto and CarPlay: `manager/src/nbt/phone/`,
  `apps/android-auto-and-carplay/installer/`, `apps/android-auto-and-carplay/app.json`, its `README.md` and
  `LICENSE.md`, and `manager/tools/app_cards.js`. `manager/src/nbt/phone/` is a port to JavaScript of the head-unit part of
  JayJay3071's installer `nbt_aa_installer.py` (GPL-3.0-only)
- `manager/src/nbt/restart.js`, a port to JavaScript of that installer's reboot (`ssh_reset` and `reset_from_laptop`)

Copyright (C) 2026 Kamil Bugla (Kammelleon, <https://github.com/Kammelleon>)

They are licensed under the GNU General Public License version 3 (see [LICENSE-GPL-3.0.txt](LICENSE-GPL-3.0.txt),
`SPDX-License-Identifier: GPL-3.0-only`) with the two terms below.

    This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public
    License as published by the Free Software Foundation, version 3.

    This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied
    warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for more
    details.

Author attribution (GNU GPL version 3 section 7(b)): any conveyed copy of these files or of a work based on them, in
source or object form, must preserve this attribution in the documentation that comes with the work (such as its
README or NOTICE file) and in the Appropriate Legal Notices that the work displays, if it displays any:

    Based on myNBT-iD4-Apps by Kamil Bugla (Kammelleon), https://github.com/Kammelleon

Additional permission under GNU GPL version 3 section 7: If you modify this program, or any covered work, by linking
or combining it with (a) the files of this repository that are under the PolyForm Noncommercial License 1.0.0, or
(b) the libraries of the NBT head unit (its operating system, its HMI framework and its multimedia and window
libraries, and the libraries they use), containing parts covered by the terms of their own licenses, the licensors of
this program grant you additional permission to convey the resulting work. Corresponding Source for a non-source form
of such a combination shall not include the source code for the parts of the head unit's libraries. The parts under
the PolyForm Noncommercial License keep that license, so a work that contains them may only be used and conveyed for
noncommercial purposes.

The programs `nbt_boost`, `nbt_sport`, `nbt_trip`, `nbt_faults` and `nbt_xdrive` are built with the MOST and DSI client of NBT-AAD
(`platform/most-dsi/`, see [NBT-AAD](#nbt-aad)), which is under the PolyForm Noncommercial License 1.0.0, so these
readers may only be used and conveyed for noncommercial purposes. The page libraries
use GPL version 3 sources. The Apps Manager carries the app files it installs as separate
programs that keep their own terms, and it bundles Electron and ssh2, both under the MIT License; a release of it therefore may only be
conveyed for noncommercial purposes as long as it carries the reader.

## Fault memory page

The Fault memory page adapts the focus callbacks and non-null delegate objects from
`src/idrive/car_panel_plugin.cpp:520–541,565–582`, and the native string-model navigation pattern from
`src/idrive/NbtCarPanel.xml:115–146` by Fotios (biofotis, <https://github.com/biofotis/nbt-android-auto>),
under the GNU General Public License version 3 (`GPL-3.0-only`).

The memory layout of the iDrive list table in `platform/idrive/data_table.hpp` (cell, column map and table) follows
`source/entrynav/sdk/bmw_list.h` of [iDriveDeck](https://github.com/inotbarnacle/iDriveDeck), Copyright (c) 2026
ID6 Apps contributors, under the MIT License. Only the layout facts are used; the code is written anew.

The [original entries][fault-dictionary] in `apps/fault-codes/texts/dtc-texts.txt` come from
biofotis's fork under GPL-3.0-only. Copyright JayJay3071 and the NBT Android Auto contributors, with the
additional permission in the [upstream notice][fault-notice]. The reader's HSFZ framing follows biofotis's
GPL-3.0-only [`src/idrive/dtc/nbt_dtc.c`][fault-hsfz], lines 36 and 60–134.

Additional descriptions come from PR #19 (`simex31/nbt-aacp`, branch `diag-faults`). Review their original source and licence before any public release.

[fault-dictionary]: https://github.com/biofotis/nbt-android-auto/blob/5c6fd0f/src/idrive/dtc/dtc-own-texts.txt
[fault-notice]: https://github.com/biofotis/nbt-android-auto/blob/5c6fd0f/NOTICE.md
[fault-hsfz]: https://github.com/biofotis/nbt-android-auto/blob/5c6fd0f/src/idrive/dtc/nbt_dtc.c

## Saira Condensed

Performance and Acceleration Timer render their instruments with Saira Condensed Bold and Medium by The Saira Project
Authors.
The font files use the [SIL Open Font License 1.1](platform/sport-page/panel/fonts/OFL.txt).
Saira is a reserved font name. The installed images contain rasterized glyphs.

## SSH access over ENET

The SSH unlock over ENET diagnostics (the HSFZ transport, the UDS sequence and the NBT security-access key)
follows the public specification and reference tool `nbt-tool` by mmsa-tech
(<https://github.com/mmsa-tech/nbt-tool>, GPL-3.0). The code here is an independent reimplementation; the embedded
NBT key pair and the UDS constants are taken from that specification.

Required Notice: Copyright (c) 2026 mmsa-tech, nbt-tool contributors

## Manager

The Apps Manager bundles Electron and ssh2 (MIT License). Their licenses ship inside the packaged app.

## Not included

No proprietary head-unit, Harman, NVIDIA, Cinemo or QNX software is included in this repository or its releases. The programs use the
libraries that are already installed on the head unit at run time. Building requires the QNX Software Development
Platform 6.5, which you have to obtain under its own license.

## Trademarks

The preview card `docs/images/android-auto-and-carplay.png` shows the Android Auto and CarPlay
logos kept in [docs/images/logos/](docs/images/logos/README.md) (from Wikimedia Commons, marked there as public
domain). The licenses above do not cover these logos.

iDrive, CarPlay, Android and Android Auto are trademarks of their respective owners. This project is not affiliated
with or endorsed by them.
