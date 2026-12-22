# Trainer firmware

The PlatformIO project of the Deepthroat Trainer. Run `pio` in this folder.

```bash
pio run -e community -t upload   # your own firmware on the connected Trainer
pio test -e test_native          # unit tests, no Trainer needed
```

- [Build your own firmware](../../developer-docs/docs/build-your-own.md): from a fresh copy of the source to a Trainer that runs it
- [Architecture](../../developer-docs/docs/architecture.md): how the firmware is put together, and what every build profile is for
- [Testing](../../developer-docs/docs/testing.md): the tests, the emulator, and how to read a crash
- [Contributing](../../CONTRIBUTING.md): how to send a change
- [`AGENTS.md`](AGENTS.md): the rules this code follows

## Two names that mislead

- `RAD_PUBLIC_KEY` is not a public key. It is the credential that official builds send to the dashboard, and it is not in this repository. Other builds have `DEV_KEY_123` in its place.
- `EEPROM` is an area in the flash. The ESP32 has no EEPROM.

Releases are signed with a separate key. The firmware checks that signature before it installs an update.
