# Architecture

The firmware is one state machine that decides which page is shown, a few FreeRTOS tasks that draw, measure and talk to the dashboard, and a library with the rules of the exercises. Source paths below are relative to the PlatformIO project in `software/firmware/`.

## Build profiles

Profiles in `platformio.ini`:

| Profile | For |
|---------|-----|
| `community` | Your own firmware: finds out which Trainer is connected, V1 or V2, and starts `community-v1` or `community-v2`. See [Build your own firmware](build-your-own.md) |
| `development-v1`, `development-v2` | Work on the firmware with a dashboard on the same computer. Extra logging and the USB `screen` command |
| `staging-v1`, `staging-v2` | What the test bench runs, against the staging dashboard |
| `production-v1`, `production-v2` | What Trainers are sold with |
| `migration-*`, `provision*`, `lab-ota-*` | Moving older Trainers to the V2 flash layout, factory setup and tests of updates |
| `test_native` | Unit tests on the computer |

V1 and V2 are the two sizes of flash, 4 MB and 16 MB, with their own partition tables `partition-v1.csv` and `partition-v2.csv`. V1's application slot has room for 1,310,720 bytes and the firmware nearly fills it.

## Start

`setup()` in `src/main.cpp` brings up the parts in this order: serial identity, pins, stored identity and device key, lights, display and header bar, the queue of results that still have to be sent, WiFi, button, accessory port, state machine. The Arduino `loop()` task ends itself: from then on everything runs in tasks.

An update that was just installed is confirmed at the end of `setup()`. If the new firmware does not get that far, the bootloader goes back to the one before.

## State machine

Core logic is a [Boost.SML](https://boost-ext.github.io/sml/) table in `src/state/machine.h`. Each line reads "in this state, on this event, if this guard holds, do this and go there":

```cpp
"play.calibration.max"_s + event<button_pressed> = "play.calibration.check"_s,
```

- `state/events.hpp`: events such as `button_pressed`, `timeout_expired`, `done` and `fail`
- `state/guards.hpp`: conditions such as `isOnline`, `isPaired` and `hasNext`
- `state/actions.hpp`: what happens on a transition, mostly drawing a page or starting a task
- `state/state.h`, `state/state.cpp`: the machine itself and the session that is being played

`src/pages/` draws the pages. A page with a timeout fires `timeout_expired` when it runs out. [Device States](firmware/device-states.md) lists the states with their timeouts.

## Tasks

The display, sensor, light, network and Bluetooth work each run in their own task. [Drawing and Tasks](firmware/drawing-and-tasks.md) has their priorities, the locks between them and how a page gets to the screen.

## Hardware

| Part | Code | Pins |
|------|------|------|
| Button | `services/button.cpp` (OneButton) | 35 |
| Distance sensor | `input.cpp`, `pages/play/page.cpp` | 32 (analog) |
| Display | `services/display.cpp`, `services/panelBus.cpp` | I2C: SDA 21, SCL 22 |
| Lights | `services/leds.cpp` | 17 |
| Accessory port | `services/vibrator.cpp` | 26 (reward), 25 (punishment) |
| Battery | `input.cpp` | 34 (analog) |
| USB power | `input.cpp` | 14 |

The pins are defined in `services/board.hpp`, `services/leds.h` and `services/display.cpp`.

## Dashboard

All calls are `POST` requests with JSON to `{RAD_SERVER}/api/dtt/v2/` (`src/wifiSettings.cpp`). Each profile sets `RAD_SERVER` in `platformio.ini`.

| Call | When |
|------|------|
| `health-check` | At start, to see whether the dashboard can be reached |
| `provision` | A Trainer without a stored Trainer ID asks for its own |
| `device-key` | A Trainer without its device key asks for it, once |
| `is-paired` | At start, and while the pairing page waits |
| `get-settings` | Before a session, for its segments and the calibration of the toy |
| `training-started`, `training-completed` | At the start and end of a segment |
| `calibrate-toy` | After a calibration |

Every connection checks the server's certificate, its name and its dates. Results are written to flash before they are sent: [Offline Cache](firmware/offline-cache.md).

## What is stored

| Where | What |
|-------|------|
| EEPROM area (in NVS) | Trainer ID and serial number |
| NVS | WiFi settings, the device key |
| SPIFFS | The last session, `/session.json`, and results that still have to be sent |

None of it is lost when new firmware is flashed. Erasing the flash removes all of it: [Firmware Flashing](firmware/flashing.md).

## WiFi setup

Holding the button on the start page opens the WiFi network `Trainer Setup`. Its password is new every time and is in the QR code on the screen. The setup page at `192.168.4.1` tries the network that is typed in there, for 30 seconds at most (`lib/WifiJoin`). Once the Trainer is on it, it stores the network and restarts. If it cannot connect, the phone and the screen say why, the setup page stays open for another try, and the network stored before is kept. The setup network closes after five minutes.

## Updates

At every start an official build asks `{RAD_SERVER}/api/firmware/v1/check` for a newer release and installs it. It accepts only an image that a signature made by Research and Desire covers, for this product, this size of flash and this version, and never an older one. A community build does not ask.

## Exercises

`lib/TrainingTypes/` has the kinds of segments (repetition, endurance, bounce, freeform) with their targets, scoring and end conditions. `test/test_training_types/` checks these rules on a Trainer (see [Testing](testing.md)); `test/security_training_lifecycle/` checks on the computer how a session starts, stops and ends.
