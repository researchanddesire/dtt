# DT Trainer

<p align="center">
  <a href="https://www.researchanddesire.com/products/deepthroat-trainer">
    <img src=".github/readme/deepthroat-trainer.jpg" alt="The Deepthroat Trainer held in one hand, its screen reading Welcome to Deepthroat Trainer" width="420">
  </a>
</p>

<p align="center">
  <a href="https://www.researchanddesire.com/products/deepthroat-trainer"><b>Get the Deepthroat Trainer</b></a>
</p>

ESP32 firmware for the V1 (4 MiB) and V2 (16 MiB) DT Trainer, and the DTT v2
hardware.
Firmware: MPL-2.0. Hardware: CERN-OHL-S v2. User guides:
[CC BY-SA 4.0](https://github.com/researchanddesire/simple-docs/blob/main/LICENSE).

## Hardware

- [Case](mech/): FreeCAD assembly, printable parts, parts list and build steps
- [KiCad PCB](boards/dtt_v2/) (rev 5)
- [PCB production files](boards/dtt_v2/production/)
- [Assembly guide](assembly-docs/assembly-guide.mdx) for the sold units; the DTT v2
  build steps are in the [case README](mech/README.md)

## Documentation

[User guides](docs/) mirror [Simple Docs](https://github.com/researchanddesire/simple-docs/tree/main/content/dtt).
The daily sync can also run with `python software/scripts/sync_user_docs.py`.
[Firmware and engineering docs](developer-docs/docs/) are maintained here.

The [changelog](CHANGELOG.md) lists what changed in each firmware version.

## Build

Software lives in [`software/`](software/): the PlatformIO firmware project in
[`software/firmware/`](software/firmware/), development and CI tooling in
[`software/scripts/`](software/scripts/), and local development settings in
[`software/dev/`](software/dev/). Use Python 3.12 and PlatformIO Core 6.2.0:

```sh
python -m pip install platformio==6.2.0
cd software/firmware
pio run -e staging-v1 -e staging-v2 -e production-v1 -e production-v2
```

Select the environment matching the board. Builds do not flash a device.
Development builds (`development`, `development-v1`, `development-v2`) target a
local dashboard on port 3000 (or the origin in the ignored
`software/dev/local.settings.json`). Release builds read the dashboard API credential
from the `RAD_PUBLIC_KEY` environment variable; without it they use the
`DEV_KEY_123` placeholder. Never commit the credential. Flash explicitly:

```sh
pio run -e development-v1 -t upload
```

Keep deployed partition offsets and stored device identity intact.
See [AGENTS.md](AGENTS.md), [software/firmware/README.md](software/firmware/README.md), and
[CI](.github/workflows/) for checks.
