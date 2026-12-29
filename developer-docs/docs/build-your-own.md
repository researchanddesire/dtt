# Build your own firmware

From a copy of this repository to your own firmware on a Trainer. It works on a
Trainer you bought and on one you built from the
[hardware files](https://github.com/researchanddesire/dtt/tree/main/hardware).

You do not need this page to put the official firmware on a Trainer you built.
The [web flasher](https://docs.researchanddesire.com/dtt/tools/web-flasher) does
that from Chrome or Edge on a computer, without an account.

## What you need

- A computer with Windows, macOS or Linux, 8 GB of memory and 3 GB of free disk
  space.
- [Git](https://git-scm.com/downloads).
- [PlatformIO](https://platformio.org/install): either the extension for Visual
  Studio Code or the command line tool. We build with version 6.2.0.
- A USB-C cable that carries data. Some cables only charge.
- A Trainer that takes firmware over USB: one you built yourself, or one bought
  on or after July 1, 2025. Older ones do not have the USB interface.

On Windows, put the source in a short folder without spaces, such as `C:\dtt`.

## Build it and flash it

1. Get the source:

    ```bash
    git clone https://github.com/researchanddesire/dtt.git
    cd dtt/software/firmware
    ```

2. Connect the Trainer to the computer with the USB cable.

3. Build the firmware and flash it:

    ```bash
    pio run -e community -t upload
    ```

The build finds out by itself which Trainer is connected: V1 has 4 MB of flash,
V2 has 16 MB. The first build downloads the compiler and takes about ten
minutes. Later ones take one to three minutes.

The Trainer restarts when it is done and shows **Community build** above its
Trainer ID. While the USB cable is plugged in, it stays on this page until you
press the button. Your settings and the link to your account stay as they were.

A Trainer that never ran firmware before has no Wi-Fi yet. Hold the button on
the start page and scan the QR code to set it up. The Trainer then restarts.
After a press of the button it gets its Trainer ID from the dashboard and shows
the code that links it to your account. You can also train without Wi-Fi and
without an account.

Without a Trainer connected, name the one you have to check that your change
compiles: `pio run -e community-v1` or `pio run -e community-v2`. The board in
this repository is a V2.

## How it differs from the official firmware

| | Official firmware | Community build |
| --- | --- | --- |
| New releases | Looks for one at every start and installs it | Never looks for one |
| Line above the Trainer ID at the start | Empty | Community build |

Everything else is the same firmware, with the same dashboard functions. The
build settings are in the `community` sections of
[`platformio.ini`](https://github.com/researchanddesire/dtt/blob/main/software/firmware/platformio.ini).

## Go back to the official firmware

Use the [web flasher](https://docs.researchanddesire.com/dtt/tools/web-flasher)
and choose **Production (Stable)**. Your settings and the link to your account
stay as they are.

## Do not erase the flash

`pio run -t erase` also removes the Wi-Fi settings, the last session and what the
Trainer uses to sign in to the dashboard. The Trainer asks the dashboard for its
identity again as soon as it is online. If it is linked to an account it then
shows **Re-link Trainer**: press **Re-link** next to the Trainer under
**My Devices** in the
[dashboard](https://dashboard.researchanddesire.com/app/my-devices), and press
the button on the Trainer to retry within ten minutes.

## Change something

- [Architecture](architecture.md) explains how the firmware is put together.
- The texts on the screen are in `src/constants/strings.h`, the pages in
  `src/pages/`, and what leads from one to the next is the table in
  `src/state/machine.h`.
- `pio test -e test_native` runs the unit tests on your computer, without a
  Trainer.
- The [emulator](https://github.com/researchanddesire/dtt/blob/main/software/scripts/emulator/README.md)
  runs the whole firmware on a Linux computer and records the screen.
- The `development` builds talk to a dashboard on your own computer, whose
  source is not public. Use the community build instead.

To share a change, see
[CONTRIBUTING.md](https://github.com/researchanddesire/dtt/blob/main/CONTRIBUTING.md).

## If it does not work

| What you see | What to do |
| --- | --- |
| `no USB serial port found` | Try another cable and another USB port. On Windows, install the [driver for the USB chip](https://www.silabs.com/developers/usb-to-uart-bridge-vcp-drivers) (CP2102). A Trainer bought before July 1, 2025 does not show up. |
| `several USB serial ports found` | Unplug the other devices, or add `--upload-port` and the port of the Trainer to the command. |
| `could not read the ESP32` | Close other programs that use the port, such as a serial monitor or the web flasher, and try again. |
| `Permission denied` on Linux | Install PlatformIO's [udev rules](https://docs.platformio.org/en/latest/core/installation/udev-rules.html). |
| The upload stops partway | Connect the Trainer directly to the computer, without a hub, and start the command again. |
| `The program size ... is greater than maximum allowed` | V1 has room for 1,310,720 bytes, and the firmware nearly fills it. Leave something out of your version. |
| The Trainer does not start any more | Install the official firmware with the web flasher. |
