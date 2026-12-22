# DT Trainer

<p align="center">
  <a href="https://www.researchanddesire.com/products/deepthroat-trainer">
    <img src=".github/readme/deepthroat-trainer.jpg" alt="The Deepthroat Trainer held in one hand, its screen reading Welcome to Deepthroat Trainer" width="420">
  </a>
</p>

<p align="center">
  <a href="https://www.researchanddesire.com/products/deepthroat-trainer"><b>Get the Deepthroat Trainer</b></a>
</p>

Measures your depth with a distance sensor and coaches you with a small screen, a light and a port for vibrating accessories, built around an ESP32. This repository has everything it is made of: the firmware (MPL 2.0) and the hardware designs (CERN-OHL-S v2).

| You want to | Go to |
| ----------- | ----- |
| Use your Trainer | [User guide](https://docs.researchanddesire.com/dtt/) |
| See what changed in the firmware | [CHANGELOG.md](CHANGELOG.md) |
| Build a Trainer yourself | [Build your own](#build-your-own) |
| Run your own firmware on the Trainer you have | [Your own firmware](#your-own-firmware) |
| Find or share a variant or an add-on | [Project hub](https://github.com/researchanddesire/community-mods) |
| Report a bug or suggest something | [GitHub issues](https://github.com/researchanddesire/dtt/issues). For help with an order or an account, write to support@researchanddesire.com |
| Report a security problem | [SECURITY.md](SECURITY.md) |
| Understand the firmware | [Developer docs](developer-docs/docs/index.md), and the [reference](https://dev.researchanddesire.com/dtt) of states, sensors and limits |
| Send a change | [CONTRIBUTING.md](CONTRIBUTING.md) |

## Build your own

1. **Parts.** The [parts list](hardware/bom.csv) names every part.
2. **Print the housing.** [`hardware/cad/`](hardware/cad/) has the print files for the housing with its light diffuser, and for a closed case with suction cups.
3. **Order the circuit board.** [`hardware/pcb/production/`](hardware/pcb/production/) has the Gerber files, parts list and part positions for a board maker that also places the parts. The KiCad source is in [`hardware/pcb/`](hardware/pcb/).
4. **Make the cable.** [`hardware/cables/`](hardware/cables/) has its drawing and parts.
5. **Flash the firmware.** Connect the board to a computer by USB and use the [web flasher](https://docs.researchanddesire.com/dtt/tools/web-flasher) for the official firmware, or build your own.
6. **Put it together.** Follow the [assembly guide](https://ohai.researchanddesire.com/dtt).

## Your own firmware

With [Git](https://git-scm.com/downloads) and [PlatformIO](https://platformio.org/install) installed and the Trainer connected by USB:

```bash
git clone https://github.com/researchanddesire/dtt.git
cd dtt/software/firmware
pio run -e community -t upload
```

This finds out which Trainer you have, builds the firmware and flashes it. It works with your account like the official firmware does, and it stays on the Trainer until you put the official firmware back with the web flasher. Trainers bought before July 1, 2025 cannot be flashed over USB. [Build your own firmware](developer-docs/docs/build-your-own.md) has the details and what to do when something does not work.

## What is where

| Folder | Contents |
| ------ | -------- |
| [`software/firmware/`](software/firmware/) | The firmware, a PlatformIO project |
| [`software/scripts/`](software/scripts/) | Tools for building, testing and releasing, and an [emulator](software/scripts/emulator/README.md) that runs the firmware without a Trainer |
| [`software/dev/`](software/dev/) | Settings for development builds |
| [`hardware/`](hardware/) | Parts list, housing, circuit board and cable |
| [`assembly-docs/`](assembly-docs/) | Source of the assembly guide |
| [`developer-docs/`](developer-docs/) | How the firmware works |
| [`docs/`](docs/) | A copy of the user guide, which is kept in [Simple Docs](https://github.com/researchanddesire/simple-docs/tree/main/content/dtt) |

## Branches and releases

`staging` collects finished changes, and `main` is what ships. A firmware change that reaches `main` gets the next version number and is built, signed and tested as a release candidate. After that it is offered to Trainers step by step through the [R+D dashboard](https://dashboard.researchanddesire.com).

## License

See [LICENSE](LICENSE).
