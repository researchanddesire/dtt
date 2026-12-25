# Firmware Updates and Flashing

For what a person using the Trainer sees during an update, read the [Firmware Updates guide](https://docs.researchanddesire.com/dtt/technical/firmware-updates/).

## Over WiFi

An official build asks the dashboard for a newer release at every start and installs it. The dashboard decides which release a Trainer is offered. A release goes through these channels, one after the other:

| Channel | Who gets it |
|---------|-------------|
| **Internal** | Trainers at Research and Desire |
| **Alpha** | Early testers |
| **Beta** | Wider testing |
| **Production** | Everyone |

A [community build](../build-your-own.md) does not ask, so it is not replaced.

## Over USB

Trainers bought before July 1, 2025 do not have the USB interface for this. Newer ones and boards you built yourself take firmware in two ways:

- **The official firmware, from a browser.** Open the [web flasher](https://docs.researchanddesire.com/dtt/tools/web-flasher) in Chrome or Edge on a computer. Connect the Trainer with a USB-C cable that carries data, keep **Production (Stable)**, press **Connect & Flash** and choose the Trainer from the list. The page finds out by itself whether it is a V1 or a V2. No account is needed.
- **Your own firmware, from the source.** See [Build your own firmware](../build-your-own.md).

Both keep the Trainer ID, the WiFi settings, the calibration and the link to the account.

After flashing, restart the Trainer. If it then shows **E-DTT-1**, the firmware works and the network blocks it: follow the [E-DTT-1 guide](https://docs.researchanddesire.com/dtt/errors/e-dtt-1/).

## Erased flash

Erasing the flash (`pio run -t erase`) removes everything the Trainer has stored: WiFi settings, last session, results that were not sent yet, Trainer ID and device key.

After it, the Trainer starts without WiFi. Once it is online it asks the dashboard for its identity, saves it and restarts. It gets the same Trainer ID as before, because the dashboard knows it by the address of its chip.

A Trainer that is linked to an account shows **Re-link Trainer** instead. Its owner presses **Re-link** next to the Trainer under **My Devices** in the [dashboard](https://dashboard.researchanddesire.com/app/my-devices) and then the button on the Trainer, within ten minutes. This keeps somebody else from taking over the account's Trainer.

[Error Catalog](error-catalog.md#getting-an-identity) lists what can go wrong on the way.
