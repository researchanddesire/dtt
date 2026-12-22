# Offline Cache

How the firmware trains without a connection and what it keeps until it is online again. For what a person using the Trainer sees, read the [Offline Mode guide](https://docs.researchanddesire.com/dtt/technical/offline-mode/).

Both files below are in the SPIFFS partition. New firmware leaves them alone; erasing the flash removes them.

## The session

When the Trainer fetches its settings, it checks the session (`lib/TrainingTypes/src/SessionValidation.h`), saves it as `/session.json` and only then uses it. The new file replaces the old one in steps, so a loss of power in between leaves one of the two readable.

- One session is kept: the last one from the dashboard.
- The dashboard sends a session in pages of up to 100 segments. Only the last page that was fetched is kept, and only the first page can start a session.
- A session that fails the check is refused, and the Trainer goes on with the saved one.
- Without a connection the Trainer shows "Using your last session. Grades save once online." Without a saved session it plays one that is built into the firmware.
- A session that an app sends over Bluetooth is not saved.

## The results

A finished segment is written to its own file, `/q_<number>.json`, before the first attempt to send it (`src/services/upload_queue.cpp`). A lost connection, a crash or an empty battery therefore does not lose it.

- The queue is sent at every start with a connection, after the settings were fetched, and after every segment.
- A file is removed once the dashboard confirms it (HTTP 200) or refuses its contents (other 4xx answers). It stays after a lost connection, a server error and the answers 401, 403, 408 and 429.
- Sending the same result twice is harmless: the dashboard stores one result per session and segment.
- The queue holds up to 50 results and leaves 24 KB of the partition free. Beyond that the oldest result makes room for the new one.

## Related references

- [Device States](device-states.md) — the "Load Settings" offline screen.
- [Error Catalog](error-catalog.md) — internal error codes.
