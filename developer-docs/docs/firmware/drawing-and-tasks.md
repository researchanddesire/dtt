# Drawing and Tasks

How a page reaches the OLED, which task does what, and how to measure both.

## From a page to the panel

The display is a 128x64 SSD1306 on I2C at 400 kHz, the fastest it is specified for. A byte takes 22.5 µs, so a full screen takes about 25 ms and a play frame has 8 ms.

1. A page takes `displayMutex` and draws its **whole** picture into U8g2's 1 KB buffer: `setHeader`, `setFooter`, `clearPage`, then its own drawing.
2. It calls `flushDisplay()` (`services/display.cpp`). The header bar's overlay adds the status icons and the timeout icon where the page cleared them or they changed.
3. The flush compares the buffer with a 1 KB copy of what the panel shows and sends only the 8x8 tiles that differ (`services/display_diff.h`, the same file as in the OSSM firmware).
4. Each run of tiles travels as one I2C transaction, straight from the buffer (`services/panelBus.cpp`).

Rules that follow from this:

- A page never decides what to send. It draws everything, and the comparison finds the difference.
- The buffer is a whole picture whenever `displayMutex` is free. The header bar's flush, the panel refresh and the [screen capture](development-screen-capture.md) rely on it.
- Nothing blanks the screen between two pages. The next page replaces the last one.
- Draw when something changed, not on a timer.
- No heap work inside a play frame.
- A transfer the panel does not acknowledge marks its row as unknown, and the next flush sends that row again. The header bar also sends half a row again on each of its passes, so a disturbed panel is whole again within two seconds.

## Tasks

| Task | Core | Priority | Runs |
|------|------|----------|------|
| `drawPlayModeTask` | 1 | 2 | During play, 120 passes a second: training maths, light, vibrator, and a frame when a pixel moved |
| `distanceTask` | 0 | 2 | During play, 120 sensor samples a second |
| `ledsTask` | 1 | 2 | Sleeps until the light changes, then plays the fade at 100 steps a second |
| `drawButtonTask` | 0 | 1 | Every 10 ms |
| Network and storage tasks (preflight, settings, results, `notifyTrainingTask`) | 1 | 1 | One job, then they end |
| `drawBatteryTask` (the header bar) | 0 | 0 | Every 100 ms: page timeouts, the countdown before a game, status icons, panel refresh, and Bluetooth that has stopped advertising without a client |
| `stateMonitor` | 1 | 0 | Every 500 ms, and at once when `play.preflight` is entered |

Play stands above the network and storage tasks because the first segment starts while the dashboard is being told about it. A TLS handshake keeps a core busy for a second or more, and at equal priority it takes every other tick from the play loop.

Both play loops take `trainingMutex` on every pass, so whoever holds it holds play. Copy what is needed and let it go: never read the battery, the charger or the sensor with it, or talk to the network or the flash. A power reading takes over 100 ms.

A task that owns memory does its work in a function that returns, and only then calls `vTaskDelete(nullptr)`, which never returns and so destroys nothing.

A state machine action draws and returns. It runs with the state machine's lock, on the task that sent the event, so a wait in it holds up every other event and that task's own work: Bluetooth, the button or the page timeouts. A page that changes by itself, such as the countdown before a game (`state/countdown.h`), is moved on by the header bar instead.

## The button

A press acts when the button is let go. A second press within 400 ms counts as the same one, so it does not skip the page that has just appeared. Builds with Bluetooth pairing listen for a double press on the welcome screen, and only there does a press wait 400 ms for a second one.

## The light

The three LEDs always show one colour. `setLed()` asks for it as a hue and a brightness, with the length of the fade, and `ledsTask` plays the fade.

- `services/ledFade.h` works out the light at each step.
- `services/ledColour.h` turns a light into the LEDs' bytes and pulses. The colours are the ones FastLED gave before the firmware drove the LEDs itself; `test_led_fade` compares every hue at every brightness.
- `services/leds.cpp` writes the whole frame (72 pulses and an end mark) into the RMT peripheral's memory and starts it. That takes two of its memory blocks, those of channels 0 and 1. No interrupt feeds the frame, so nothing can hold it up halfway, and no task waits for it.

## Measuring

Development builds print a line a second during play:

```
PLAY_RATE loop=121 draw=86 sensor=122 draw_us_avg=3299 draw_us_max=6242 wait_us_max=921 i2c=400000 frames=86 tiles_avg=7 flush_us_avg=2554
```

`loop` and `sensor` should stay near 120. `draw` depends on how often a pixel moves. `draw_us` is the whole frame, `flush_us_avg` the part spent sending `tiles_avg` tiles, and `wait_us_max` the longest wait for the display. The [emulator](https://github.com/researchanddesire/dtt/blob/main/software/scripts/emulator/README.md) has no bus timing, so frame times come from hardware only. Use it for memory and page flow.

`AUTOPLAY_FOR_VIDEO` plays the stored session over and over without a person, which makes it useful for frame rates and long memory runs.
