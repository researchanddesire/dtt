# Error Catalog (Internal)

This reference documents internal, engineering, and validation error codes emitted by the firmware. For user-facing error explanations and recovery steps, see the [user Error Codes guide](https://docs.researchanddesire.com/dtt/technical/error-codes/).

## Internal status codes

### "69 0" (and similar numeric codes)

Internal status codes surfaced when the device attempts to upload calibration or session data but can't reach the server. Codes like **"69 0"** are internal status codes — when offline, they don't prevent training; they simply indicate that data couldn't be uploaded at that moment.

## Segment validation errors

### "Invalid Range"

**Cause:** The segment parameters resolve to an invalid training range.

**Notes:**
- Typically indicates a configuration issue in the template.
- Verify start and end positions are valid and within the sensor's clamped range.

### "Small window"

**Cause:** The target window is too small for reliable tracking.

**Notes:**
- The minimum effective window depends on sensor resolution.
- Increase the target window size in the template.

## System errors

### "Segment is nullptr" / "ERROR"

**Cause:** Internal error — the firmware couldn't load segment data (null segment pointer).

**Recovery:**
1. Press the button to reset.
2. Power cycle the device.
3. Verify the template has valid segments.
4. Re-download settings from the dashboard.

!!! warning
    If this error persists, capture the Trainer ID and reproduction steps for support.

## Getting an identity

A Trainer without a stored Trainer ID (a new board, or one whose flash was erased) asks the dashboard for it as soon as it is online. The page **Provision Failed** says why that did not work. Pressing the button tries again.

| Text | Cause |
|------|-------|
| `WiFi failed after 10 retries`, `WiFi disconnected` | No connection to the saved network |
| `Network error: ...`, `Timed out` | The dashboard could not be reached |
| `HTTP ...` | The dashboard refused the request or had an error of its own |
| `Bad response from server`, `Server returned empty trainer ID` | The answer had no usable Trainer ID |
| `Save failed` | The Trainer ID could not be written to flash |

The same page has the header **Re-link Trainer** and the text `Press Re-link in the dashboard, then Retry` when the dashboard knows the Trainer with a device key that it no longer has. See [Erased flash](flashing.md#erased-flash).

## Related references

- [Firmware Updates and Flashing](flashing.md) — erased flash and how a Trainer gets its identity back.
- [Device States](device-states.md) — error state screens.
