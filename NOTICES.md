# Credits & licenses

**Noncommercial use only.** This distribution includes the head-unit kits and Android companions. Do not sell them or include them with anything sold. Preserve these notices and the license texts in [packages/licenses](packages/licenses) with any copy.

Required Notice: Copyright (c) 2026 nanaisu - NBT-AAD (https://github.com/Sq00ky/Supra-iDrive6-Android-Auto)

Required Notice: Copyright (c) 2026 DeathWalkeR - iDrive Plus (https://github.com/deathwalker80/idrive-plus)

Required Notice: Copyright (c) 2026 Jiraiya43 - EntryNav2 (EntryEvo) Android Auto

The desktop adapts the USB input lookup for the tile and iDrive Plus scripts when staging. The distributed Android APKs are the original release files. The package index records versions and digests.

## Bundled / integrated tools

| Component | Author | License | Source |
|---|---|---|---|
| NBT Evo Gauges (gauge engine) | upstream | MIT, see `packages/licenses/ID6-Apps.txt` | source/ |
| iDriveDeck menus, compact layouts and EntryNav2 ports | ID6 Apps contributors and CallMeLewis | MIT and bundled notices in `packages/licenses/` and the individual ZIPs | github.com/inotbarnacle/iDriveDeck |
| NBT-Evo SSH Unlocker | Xayanix | see repo | github.com/Xayanix/nbt-evo-ssh-unlocker |
| BMW HU Info (identify concept) | Viaszx | see repo | github.com/Viaszx/BMW_HU_Info |

## myNBT for original NBT

Based on myNBT-iD4-Apps by Kamil Bugla (Kammelleon), https://github.com/Kammelleon

The separate native pages, previews and readers come from [myNBT-iD4-Apps v1.3.3](https://github.com/Kammelleon/myNBT-iD4-Apps/tree/v1.3.3). Their binaries are unchanged. The Toolbox adds its own catalog, compatibility checks and installation workflow. See [the upstream notices](packages/mynbt/NOTICE.md) for required credits and GPL section 7 permissions, [component terms](packages/mynbt/LICENSE.md), [GPLv3](packages/mynbt/LICENSE-GPL-3.0.txt), [PolyForm Noncommercial](packages/mynbt/LICENSE-PolyForm-Noncommercial-1.0.0.md) and the [corresponding source archive](packages/mynbt/source.zip) with the font license. Keep these files together. The bundled readers include noncommercial components. The page libraries retain their individual licenses.

## iPhone Screen Mirroring

The Toolbox integrates the native Airplay plugin from [CalgonDD / Custom-ID6-Apps v2.0.2](https://github.com/CalgonDD/Custom-ID6-Apps/tree/v2.0.2) under its [MIT terms at that release](packages/licenses/airplay/LICENSE.txt). The app and receiver files are unmodified. Subsequent releases have separate restrictions.

The standalone receiver executable is a separate GPLv3 program built with UxPlay. Its [source archive](packages/licenses/airplay/AirPlay-receiver-source.zip), [GPL text](packages/licenses/airplay/AirPlay-receiver-UxPlay-GPL-3.0-LICENSE) and [component notices](packages/licenses/airplay/) accompany this bundle. The source is also available in the mirroring panel. The noncommercial terms of other bundled kits do not change the receiver’s own license.

The iDriveDeck components are pinned to [the MIT baseline](https://github.com/inotbarnacle/iDriveDeck/tree/06931b40211482b0e99132efbc12626d4975e34a). We add missing fallback images from the same release and use its layout code to generate the EntryNav2 panel variants.

## Bundled add-ons

### Android Auto — NBT-AAD
Sq00ky / nanaisu. **PolyForm Noncommercial 1.0.0.**
> Copyright (c) 2026 nanaisu — NBT-AAD (https://github.com/Sq00ky/Supra-iDrive6-Android-Auto)

### Android Auto main-menu tile — nbt-aa-tile
deathwalker80; mechanism by RRudkinp; derived from NBT-AAD. **PolyForm Noncommercial 1.0.0.**
> Copyright (c) 2026 nanaisu — NBT-AAD. Noncommercial use only.

Also: g31-nbt-aad-tile (Keukenrol123522) — the same tile built into NBT-AAD. **PolyForm Noncommercial 1.0.0.**

### iDrive Plus — info pages
deathwalker80. **PolyForm Noncommercial 1.0.0.**
> Copyright (c) 2026 DeathWalkeR — iDrive Plus (https://github.com/deathwalker80/idrive-plus)

Data sources: open-meteo.com · MET Norway (CC BY 4.0) · ANSA · MIMIT Osservaprezzi ·
Autostrade per l'Italia · Dipartimento della Protezione Civile (CC BY-SA 4.0). News/fuel/
traffic are Italy-only as shipped.

### Alternative project, reference only — entrynav2-idrive6-android-auto
kizapp. **GPL-3.0** (keep its LICENSE and offer source with any distribution of that component).
> github.com/kizapp/entrynav2-idrive6-android-auto

### Wireless Android Auto (EntryNav2) — entry-aad
Jiraiya43 (port of Sq00ky's NBT-AAD). **PolyForm Noncommercial 1.0.0.**
> © 2026 Jiraiya43 — entry-aad (https://github.com/Jiraiya43/EntryNav2-Android-Auto)

### NBT EVO Toolkit — coding & FSC engine
vandelayautollc. **MIT License.** Vendored under `third_party/nbt-evo-toolkit/`
(commit in `.vendored-commit`); its LICENSE is kept with it. Provides the coding
(read/sign/write) and FSC (blobB trust-anchor mint/verify/apply) engines the toolbox
uses for CarPlay and other coding/FSC work. Ships no BMW data or keys — you supply your
own PSdZData, and it enforces an owner-VIN consent gate.
> MIT © vandelayautollc — nbt-evo-toolkit (https://github.com/vandelayautollc/nbt-evo-toolkit)

### Remote-start FSC generator
BimmerWest. **No license file (all rights reserved).** Integrated **by reference only** — not
copied into this repo. Treat generated `.fsc` files as vehicle-specific data. Ask the author
for explicit terms before redistributing the generator. Experimental POC (acceptance/activation
on a real car is not demonstrated by the author).
> github.com/BimmerWest/bmw-remote-start-fsc-generator

### SSH opener
Bavarian SSH Client — https://ssh.bavarian-aa.uk/ (alternative to the bundled flasher).

---

Not affiliated with or endorsed by BMW, MINI, Toyota, Apple, Google, or any add-on author.
Brand names indicate compatibility only. Install only on vehicles you own or are authorized
to modify.
