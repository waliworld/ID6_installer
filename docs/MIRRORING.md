# iPhone Screen Mirroring on iDrive 6

The NBT Evo tab installs a native **Airplay** app under **My Vehicle**. It uses the iPhone’s built-in Screen Mirroring and the car’s existing wireless CarPlay network. The installer computer is only needed for installation and removal.

**Park before use and stop mirroring before moving.** This receiver has no automatic speed lockout. Notifications and private information can appear on the vehicle display. Use only a trusted network.

## Check compatibility

- The Toolbox checks for NBT Evo V20153I, both approved framework hashes and a detected 1280 × 480 screen. A manual display override cannot substitute for detection.
- Confirm that this is an iDrive 6 unit and wireless Apple CarPlay already works. The receiver does not enable CarPlay. EntryNav2 is unsupported.
- Airplay and full-screen iDrive Appearance use connector 248. Remove the conflicting menu first. The installer will leave it in place if a conflict is detected.
- [CalgonDD’s v2.0.2 release](https://github.com/CalgonDD/Custom-ID6-Apps/tree/v2.0.2#airplay-iphone-screen-mirroring) reports testing on one car with one iPhone. This Toolbox integration has only been tested offline.

## Install and connect

1. With the car parked and iDrive awake, connect the authorized installer and select **NBT Evo**. Choose **Identify unit**.
2. Open **iPhone mirroring**, confirm the requirements, choose **Install mirroring** and verify the target. Save the reported backup location. If verification fails, stop and check the report before restarting.
3. After success, restart iDrive while parked. Connect the iPhone to wireless CarPlay. Open **My Vehicle → Airplay** and wait for the receiver.
4. On the iPhone open **Control Center → Screen Mirroring → BMW iDrive**. Rotate the phone for landscape. To end the session, choose **Stop Mirroring** on the phone and leave the Airplay page.
5. To remove it, reconnect and identify the unit. Select **Remove mirroring** and save the backup location. This moves the plugin out of the active folder and leaves receiver logs and state outside Plugins.

## Known limits

The receiver is discoverable while its page is open. If it does not appear, check wireless CarPlay and reopen the page. Audio can lag. Protected video may be blank. Upstream reports that the first return to CarPlay can show a black screen. If the normal display does not recover, stop using mirroring and remove it while parked. Keep the [source and notices](../packages/licenses/airplay/) with the package.
