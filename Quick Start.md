# TunedByWali · NBT Evo Toolbox — Quick Start

One app, one procedure for BMW **NBT Evo (iDrive 5/6)** head units:

**1 Connect → 2 Enable SSH → 3 Identify → 4 Install gauges → 5 Full-screen CarPlay → 6 Secure**

> Runs on **NBT Evo `007.xxx`** units. **Do not** run the SSH step on a `001_05x` unit.
> The Identify step checks the head unit against the [supported firmware and framework pairs](source/docs/COMPATIBILITY.md).

---

## What you need

- Car **parked**, ignition on, iDrive awake the whole time.
- A wired **ENET (OBD-to-Ethernet) cable**; your adapter should show a `169.254.x.x` address.
- 15–20 quiet minutes.

## The steps

1. **Open the toolbox and connect.** Run the app (a window opens in your browser; leave the
   app running). Plug in the ENET cable and press **Find my car** — the IPs fill in.

2. **Enable SSH.** This flashes a debug config so the head unit allows root SSH after a
   reboot. ⚠️ **It writes to the unit and can disable it if it's the wrong type — only run on
   an NBT Evo 007.xxx unit.** Press **Run offline self-test** (expect a pass), tick the
   confirmation, type `UNLOCK`, then **Enable SSH**. Wait ~50 seconds for the reboot. Keep the
   cable connected.

3. **Identify the unit.** If you already have SSH access, you can start here once the
   head-unit address is entered. The desktop toolbox uses an OpenSSH key or agent.
   Press **Identify unit** to see the firmware, display and app eligibility.

4. **Install apps.** Under **Apps**, press **Load app list**, select the apps you want
   and choose **Install selected**. Confirm the display if detection is unavailable.
   Save the backup path shown in Status before restarting.

5. **Full-screen CarPlay.** The toolbox shows what your firmware needs:
   - **Coding firmware (newer):** set it in your coding tool (E-Sys / BimmerCode) — no patch needed.
   - **Earlier firmware:** press **Enable full-screen CarPlay** (uses the SSH you enabled).
   - *If the unit has no CarPlay at all,* its CarPlay FSC must be activated first (separate step).

6. **Secure & finish.** Restart iDrive (hold the volume/power knob ~30s while parked), then
   check the gauges, map switching and CarPlay. Finally press **Close SSH (restore factory)**
   so the unit isn't left open as root.

---

## If something goes wrong

- **SSH flash won't complete:** save the Status message and check whether iDrive responds
  before attempting another write.
- **Unit won't boot after enabling SSH:** start with the read-only scan in the Recovery panel.
- **A gauge or CarPlay misbehaves:** re-enable SSH and restore the backup shown during install.
- Install only on a vehicle **you own or are authorized to modify.**

**Support:** **b58devkev** on Instagram, or your TunedByWali / TBW Performance contact.
