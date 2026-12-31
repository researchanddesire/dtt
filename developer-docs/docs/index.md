# Deepthroat Trainer — Developer Documentation

The Deepthroat Trainer (DTT) is built around an ESP32 with a distance sensor, a 128×64 display, three lights, one button and a port for vibrating accessories. It fetches its sessions from the dashboard, plays them without a connection as well, and sends the results back.

**[Build your own firmware](build-your-own.md)** takes you from a fresh copy of the source to your own firmware on a Trainer.

States, sensors and limits, as a person using the Trainer meets them, are in the reference at [dev.researchanddesire.com/dtt](https://dev.researchanddesire.com/dtt). The [user guide](https://docs.researchanddesire.com/dtt/) explains the Trainer itself.

## Tech stack

| Component | Detail |
|-----------|--------|
| MCU | ESP32 with 4 MB of flash (V1) or 16 MB (V2), no PSRAM |
| Framework | Arduino 2.0.17 on ESP-IDF 4.4.7, FreeRTOS |
| C++ | gnu++17 |
| State machine | Boost.SML (`include/boost/sml.hpp`) |
| Display | 128×64 OLED (SSD1306), U8g2 |
| Distance sensor | Sharp GP2Y0A51SK0F, infrared |
| Lights | Three addressable RGB LEDs, driven over RMT (`src/services/leds.cpp`) |
| Comms | HTTPS to the dashboard, WiFi (WiFiManager). Bluetooth (NimBLE) only in the V2 development and staging builds |

## Build

```bash
cd software/firmware
pio run -e community -t upload   # your own firmware on the connected Trainer
pio test -e test_native          # unit tests, no Trainer needed
```

[Architecture](architecture.md) lists the other build profiles.

## Repository layout

- `software/firmware/`: the PlatformIO project (`src/`, `lib/`, `test/`, `platformio.ini`, partition tables).
- `software/scripts/`: build, release, screen capture and rig tooling, and the [emulator](https://github.com/researchanddesire/dtt/blob/main/software/scripts/emulator/README.md).
- `software/dev/`: settings for development builds.
- `hardware/`: parts list, housing, circuit board and cable.
- `assembly-docs/`: the assembly guide.

The working rules of the repository are in [`AGENTS.md`](https://github.com/researchanddesire/dtt/blob/main/AGENTS.md) and [`software/firmware/AGENTS.md`](https://github.com/researchanddesire/dtt/blob/main/software/firmware/AGENTS.md).
