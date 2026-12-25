# Contributing to the Deepthroat Trainer

Bug reports, ideas and changes are welcome, for the firmware, the hardware and the documentation.

- **Something is wrong, or you have an idea:** open an [issue](https://github.com/researchanddesire/dtt/issues). Leave out Wi-Fi passwords, your Trainer ID and pairing codes.
- **A security problem:** follow [SECURITY.md](SECURITY.md) instead of opening an issue.
- **A bigger change:** open an issue first, so nobody works on it twice.

## Send a change

1. Fork the repository and create a branch from **`staging`**.
2. Make the change and test it. [Build your own firmware](developer-docs/docs/build-your-own.md) explains how to try it on your Trainer.
3. Open a pull request into **`staging`**. Say what changes for the person using the Trainer, and what you tested it on.

What happens then:

- Automatic checks build the firmware and run the tests.
- Firmware also has to pass on real Trainers on our test bench. A pull request from a fork cannot start that by itself, so its **Hardware validation** check stays red. After reviewing the change, a maintainer copies your branch into this repository, with your commits, and the test runs there.
- `staging` goes to `main` as a whole when a release is due. The firmware gets its version number then, so leave `Version.h` and `version.json` alone.

### Which branch

| Change | Pull request into |
| ------ | ----------------- |
| Features, improvements, repairs, tooling | `staging` |
| Something unfinished that you want to show | `staging`, as a draft |
| An urgent repair of what is already on people's Trainers | `main`, from a branch named `fix/<issue>` in this repository |
| Corrections to the documentation, parts lists or hardware files of the current Trainer | `main` |

## Before you open it

- Firmware: `pio test -e test_native` from `software/firmware/`, and a build of the Trainer you have. New behavior needs a test. [Testing](developer-docs/docs/testing.md) lists the other checks.
- V1 has little room left: its firmware has to fit 1,294,336 bytes. A check compares the size.
- Code style: `software/.clang-format`.
- If the firmware behaves differently, update [`developer-docs/`](developer-docs/) in the same pull request.
- If people will notice the change on the Trainer, add a line under **Unreleased** in [`CHANGELOG.md`](CHANGELOG.md).
- Keep the flash size, the partition tables and the stored identity of existing Trainers as they are.
- Never commit passwords, keys, `local.settings.json` or compiled firmware.

## Hardware

- **Circuit board:** edit the KiCad source in `hardware/pcb/kicad-rev4/217A_dttrainer_rev4/`, then run its `export_production.py`. It writes `hardware/pcb/production/` and the board viewer of the assembly guide again. Read `DESIGN.md` before you change pads, mask or zones. `export_production.py --check` tells you whether the files are up to date.
- **Housing:** `hardware/cad/DTT.FCStd` is the assembly in FreeCAD 1.1 or later. Update `DTT.step` and the pictures with it.
- **Parts list:** `hardware/bom.csv` follows the [BOM standard](https://dev.researchanddesire.com/meta/bom-standard/): fixed columns, a fixed list of category codes, `–` in empty cells. The circuit board is one row; its components belong in [`hardware/pcb/production/pcb-bom.csv`](hardware/pcb/production/pcb-bom.csv). The assembly guide shows `assembly-docs/_bom/bom.csv` and `bom.json`: change them in the same commit, or say in the pull request that you could not.
- Store every file as a plain Git file, not with Git LFS: a ZIP download from GitHub has only a pointer in place of an LFS file. A check looks for them.
- Add the source of a design next to its export: a STEP or STL file alone cannot be changed.

## Documentation

- Assembly guide: [`assembly-docs/`](assembly-docs/), published at [ohai.researchanddesire.com/dtt](https://ohai.researchanddesire.com/dtt).
- How the firmware works: [`developer-docs/`](developer-docs/).
- User guide: [`simple-docs`](https://github.com/researchanddesire/simple-docs/tree/main/content/dtt). A daily job copies it to [`docs/`](docs/), so a change made there is lost.

## Licenses

By sending a change you agree that it is published under the license of the part it belongs to: **MPL 2.0** for firmware and software, **CERN-OHL-S v2** for hardware. See [LICENSE](LICENSE).
