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
