# Changelog

What changed in the Deepthroat Trainer firmware, written for the person using the Trainer. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), newest version first.

- Each entry is a firmware version built from the `main` branch of this repository. The date is the day the version was built.
- **Unreleased** lists what the next version brings.
- Versions are rolled out through the [R+D dashboard](https://dashboard.researchanddesire.com), which offers your Trainer the newest version available to it, so a version listed here may reach your Trainer some days later, or not at all if a newer one replaces it first.
- Version numbers missing from the list were never built from `main`.
- Changes to the hardware files, assembly guide and build tooling are not listed here; see the [commit history](https://github.com/researchanddesire/dtt/commits/main).

For help using the Trainer, see the [user guide](https://docs.researchanddesire.com/dtt/).

## Unreleased

### Added

- **Build your own firmware.** One command builds the firmware from this repository and puts it on your own Trainer. It shows "Community build" above the Trainer ID when it starts, and no release replaces it. The web flasher brings the official firmware back. See [Build your own firmware](developer-docs/docs/build-your-own.md).
- **A key of its own.** Each Trainer gets its own key from the dashboard and proves with it who it is. When the dashboard no longer accepts the key, the Trainer shows Re-link Trainer until you approve it under My Devices.

### Changed

- **Smoother play.** A segment keeps its pace while the Trainer talks to the dashboard, pages follow each other without a dark screen, and a press counts when you let the button go.
- The Trainer connects to the dashboard in a little over half the time.
- **Wi-Fi setup says how it went.** Your phone and the Trainer show when it is connecting, and if it can't, whether the password is wrong or the network was not found. You can try again at once, and the network it had before stays until the new one works. Then the Trainer restarts by itself.
- A freeform segment shows its length and pace, such as "20 s @ 30 RPM".
- Texts and long names fit on the screen, and the QR code pages show what the button does.
- The built-in session says "1 segment, 5 reps" and ends with "Good Job".
- The Wi-Fi and battery icons are redrawn.

### Fixed

- Phones could not read the pairing QR code, and on some Trainers the Trainer ID covered part of it.
- A Trainer that had been on for some hours could refuse to start a segment and lose its calibration.
- The Trainer keeps the calibration you made when it loads the next session.
- A Trainer that is only plugged in to charge no longer starts an exercise by itself. It stays on the welcome page until you press the button, and an update waits for that press too.

### Security

- An update over Wi-Fi is installed only when it is signed by R+D for that Trainer.
- The Wi-Fi setup page takes settings only from the page the Trainer itself has opened.

## 2.0.109 - 2026-12-19

### Fixed

- The Trainer lost a little memory with every session it loaded, until it was restarted.

## 2.0.108 - 2026-11-25

### Fixed

- Calibration no longer fails when it starts with the toy's tip beyond the sensor's reach.
- Each calibration problem shows its own message. Before, every rejected calibration read "Sensor error. Try again".

## 2.0.107 - 2026-11-24

- No change to how the Trainer behaves. Adds a status line on the USB serial console that R+D uses to test releases.

## 2.0.106 - 2026-11-18

### Fixed

- Older Trainers move to the current firmware through a one-time update step. If that step cannot finish, the Trainer now returns to the firmware it was running instead of stopping part-way. It checks the device and downloads the final firmware before it changes anything, so the rest of the step needs neither Wi-Fi nor the dashboard.

## 2.0.105 - 2026-10-28

### Changed

- Smoother play screen. Only the parts of the screen that changed are redrawn, so endurance and repetition segments update 120 times a second instead of about 60.
- The light follows zone changes straight away.

## 2.0.104 - 2026-10-28

### Added

- The Trainer checks a new calibration before it uses it: both positions must be 1.5 to 21.5 cm from the sensor, the tip must be farther away than the deepest position, and the two must be at least 2 cm apart. A rejected calibration shows why, with Retry, or hold to keep your previous calibration.

### Changed

- A calibration saved in the dashboard that fails the same check is ignored, and the Trainer asks for a new one instead of training on it.
- A new tip reading no longer replaces a working calibration until the deepest reading has passed too.

### Fixed

- Play reads the sensor 120 times a second again. It had dropped to about 20.
- The freeform needle moves smoothly between pace steps, and countdown text updates as it changes.
- The charging icon no longer flickers, and play no longer stalls about once a second while the battery is read.

## 2.0.103 - 2026-10-28

- No change to how the Trainer behaves. The source code was reorganized inside the `software/` folder.

## 2.0.102 - 2026-10-28

### Fixed

- Training results stay with the session they came from.
- Saved sessions and queued results are checked before they replace the copy already on the Trainer.

## 2.0.101 - 2026-10-20

### Security

- The Trainer verifies the dashboard's identity on every connection.
- Sessions are checked before they are saved to the Trainer.
- The Wi-Fi setup network is protected by a password, joined with the QR code on the screen, and closes after 5 minutes.

## 2.0.100 - 2026-10-20

### Fixed

- A Trainer whose stored ID is blank or erased sets itself up again when it starts.

## 2.0.99 - 2026-10-20

### Changed

- Firmware updates are delivered through the dashboard's update service.

## 2.0.97 - 2026-10-20

- The first version in this repository.

## Earlier versions

Earlier versions were released before this repository was published. Notes for some of them are in the [user guide changelog](https://docs.researchanddesire.com/dtt/changelog).
