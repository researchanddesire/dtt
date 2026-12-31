# Device States and Screens

This reference documents the Deepthroat Trainer firmware state flow, screen timeouts, and button action matrix. For the end-user "what each screen means" explanation, see the [user Device States guide](https://docs.researchanddesire.com/dtt/technical/device-states/).

## State diagram overview

```
Power On → Welcome → Preflight → [Update if available]
                              → [Pairing if needed]
                              → Play Preflight → Fetch/Load Settings
                                              → Calibration (if needed)
                                              → Session Details
                                              → Countdown → Training
                                              → Grade → [Next Segment or Final]
```

## Screen timeouts

| State / Screen | Timeout | Behavior on timeout |
|----------------|---------|---------------------|
| **Welcome** | 15 s | Auto-advances to preflight. Stays when the Trainer is [left to charge](#left-to-charge) |
| **Wi-Fi Setup portal** | 5 min | Setup network closes and the page says "Setup closed". A press of the button restarts the Trainer |
| **Session Details** | 10 s | Advances to next screen |
| **Toy Details** | 10 s | Advances to next screen |
| **Segment Details** | 10 s | Goes back to Session Details |
| **Grade** | 30 s | Advances to next segment / final |
| **Three Strikes** | 5 s | Session restarts |
| **Final Page** | 10 s | Starts again with the settings from the dashboard |

### Left to charge

USB power switches the Trainer on, whatever the position of its switch. From the moment it is plugged in, nothing starts by itself until somebody presses the button:

- **On the welcome page** it stays there. No countdown runs, the light goes off, and the timeout icon is the plain button ring. When the cable is pulled out, the 15 seconds start from the beginning.
- **On any later page**, a hands-free session goes back and forth between its details pages and starts no exercise. An exercise that is already running goes on to its end.

One press is enough: from then on the Trainer behaves as it does on battery, until it is plugged in again. A Bluetooth app that takes the Trainer to a page or gives it a session counts as a press.

The 5 V pin says that there is USB power, not that the battery is filling, so a full battery changes nothing. `services/chargerWatch.h` holds the rule, and `test/security_training_lifecycle` runs the state table through it. Trainers on the Test Rig are on USB power: they rest on the welcome page and report themselves ready there.

## Play flow screens

### Pre-session screens

| Screen | Description |
|--------|-------------|
| **Preflight** | "Getting ready..." — shown while the connectivity checks from boot are still running |
| **Fetch Settings** | "I'm getting your settings from the dashboard." |
| **Load Settings** | "Using your last session. Grades save once online." (offline mode) |
| **Bad Health Check** | Error E-DTT-1 — see the [E-DTT-1 user guide](https://docs.researchanddesire.com/dtt/errors/e-dtt-1/) |

### Calibration screens

| Screen | Description |
|--------|-------------|
| **Calibration Min** | Capture minimum (closest) position — press button when ready |
| **Calibration Max** | Capture maximum (rest) position — press button when ready |

!!! note
    Each position is the average of 100 ms of readings.

### Session detail screens

| Screen | Content | Timeout |
|--------|---------|---------|
| **Session Details** | Session name, total segments | 10 s |
| **Toy Details** | Assigned toy name and settings | 10 s |
| **Segment Details** | Current segment name and parameters | 10 s |

!!! tip
    In Hands-Free Mode (Ultra), these screens take 5 s each and training starts by itself, unless the Trainer is [left to charge](#left-to-charge). Without that mode, training waits for a press of the button.

### Training screens

| Screen | Description |
|--------|-------------|
| **Countdown** | "Starting in 3... 2... 1... Good Luck!" |
| **Active Training** | Real-time display showing position, target, and progress |
| **Grade** | Score and performance feedback (timeout: 30 s) |

### Pass/Fail screens (if enabled)

| Screen | Description | Timeout |
|--------|-------------|---------|
| **Failed** | Shows "Failed" with attempt count (e.g., "Attempt 1/3") | Press to retry |
| **Three Strikes** | "YOU FAIL - 3 failed attempts" — session restarts | 5 s |

### Session complete

| Screen | Description |
|--------|-------------|
| **Final Page** | "Well done! You finished the session." (timeout: 10 s) |

The LED turns magenta on the final page to celebrate completion.

## Error states

| Error | Screen Content |
|-------|----------------|
| **E-DTT-1** | "No internet. Check firewall and router." |
| **Segment Error** | "ERROR" header with reset option |

See the [Error Catalog](error-catalog.md) for engineering/internal error details.

## Button actions by state

| State | Short Press | Long Press |
|-------|-------------|------------|
| Welcome | Start preflight | Enter Wi-Fi setup |
| Session Details | Next screen | Skip to training |
| Segment Details | Start segment | Skip to training |
| Grade | Next segment | — |
| Failed | Retry segment | — |
| Final | Play again | — |

## Related references

- [Error Catalog](error-catalog.md) — internal/engineering error codes.
- [Button Controls (user guide)](https://docs.researchanddesire.com/dtt/technical/button-controls/) — end-user button interactions.
