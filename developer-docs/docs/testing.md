# Testing

## On your computer

The unit tests use Unity and need no Trainer. Run them from `software/firmware/`:

```bash
pio test -e test_native                    # all suites
pio test -e test_native -f test_qr_link    # one suite
```

`pio check` looks for mistakes in the source with clang-tidy, the way the pull request check does:

```bash
pio check --skip-packages --fail-on-defect high -e development -f src
```

Further host tests are Python and shell scripts: the setup portal, certificate dates, the queue of results, the session cache and the lifetime of a session. [`pull_request_action.yml`](https://github.com/researchanddesire/dtt/blob/main/.github/workflows/pull_request_action.yml) lists every command in the order the pull request check runs them. They need Python 3.12 and a C++ compiler, and run after `pio test -e test_native`, which downloads the libraries they use.

## In the emulator

The [emulator](https://github.com/researchanddesire/dtt/blob/main/software/scripts/emulator/README.md) starts the whole firmware on a Linux computer with a modelled button, sensor and display, plays a session and records the screen, memory and tasks. It runs on every pull request that changes the firmware.

## On a Trainer

`test/test_integration/` starts the full firmware on a Trainer and walks through a session: start, pairing, settings, calibration, training, results and a lost connection. It asks over the serial console for a press of the button or a movement in front of the sensor. `test/test_training_types/` has the exercises' rules.

```bash
pio test -e development -f test_training_types
pio test -e development -f test_integration -v
```

The integration tests need a dashboard to talk to, whose source is not public. With a Trainer and the [community build](build-your-own.md) you can walk through the same steps by hand.

Firmware in a pull request also runs on both kinds of Trainer on the test bench before it is merged. [CONTRIBUTING.md](https://github.com/researchanddesire/dtt/blob/main/CONTRIBUTING.md) explains how that works for a fork.

## After a crash

The serial console shows `Guru Meditation Error` and a line that starts with `Backtrace:`. Turn its addresses into places in the source with the ELF file of the same build:

```bash
~/.platformio/packages/toolchain-xtensa-esp32/bin/xtensa-esp32-elf-addr2line \
  -e .pio/build/community-v2/firmware.elf -f -C <address> <address>
```

`pio device monitor -e community-v2` does this by itself while it shows the console.
