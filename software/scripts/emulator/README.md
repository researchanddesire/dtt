# Trainer emulator runs

Boots an unchanged Deepthroat Trainer firmware build in Espressif's QEMU, puts a modelled Trainer
around it (button, distance sensor with a toy moving in front of it, battery and USB power, vibrator,
the three LEDs and the 128x64 display) and records what the firmware does. Nothing is added to the
firmware: the hardware QEMU does not emulate is replaced from the debugger (GDB breakpoints), so the
image that runs is the image `pio run -e staging-v2` built.

What it is for:

- **Recorded runs.** A scenario file (power on, skip the welcome page, calibrate a toy, start the
  session, follow the target window, ...) is played against any commit and leaves a run file
  (`*.radrun.json`): screen frames, the state machine's states, the sensor's distance, vibrator power,
  LED colours, inputs, log lines, free RAM, largest free block, every task with its stack use and CPU
  share, failed allocations, and a summary with a verdict. `compare` puts two runs side by side.
- **Every pull request.** The `Emulator runs` workflow builds the pull request's commit, plays the
  scenarios and uploads `emulator-runs-<sha>` (run files and `index.json`) with a summary table. It
  fails when a run finds a panic, a restart the scenario does not expect, a failed allocation or a
  scenario that does not get where it should.
- **Live runs.** `serve` boots the firmware and takes button, sensor and power input over WebSocket
  while it streams the same records.

Emulator figures compare builds and show who holds what. They are not what a real Trainer reports:
with no radio traffic, no TLS and no BLE connection, free RAM runs above hardware (see "Known
limits"). Confirm a number on hardware before quoting it.

The emulated Trainer has no network. Wi-Fi never connects and QEMU is started without a network
card, so a run cannot reach the dashboard, the broker or anything else.

## Install

Linux x86_64, Python 3.9 or newer, Git, and PlatformIO 6.2.0 to build (`pip install platformio==6.2.0`).

```bash
bash software/scripts/emulator/setup.sh        # QEMU esp_develop_9.2.2_20260417 and xtensa-esp-elf-gdb 17.1
python3 software/scripts/emulator/dtt_emu.py doctor
```

`setup.sh` downloads Espressif's two release archives (GitHub, or Espressif's mirror of the same
files), refuses one whose sha256 differs, and unpacks them under `~/.cache/dtt-emulator/tools` (or
the prefix you pass). With apt it also installs the libraries the two need when they are missing
(`libslirp0`, `libsdl2-2.0-0`, `libatomic1`). The tooling itself uses the Python standard library only.

Everything the tooling writes lives outside the repository, under `~/.cache/dtt-emulator`
(`DTT_EMU_HOME` moves it): `tools/`, `src/<sha>/` (a Git worktree per built commit),
`builds/<sha>-<env>/` (ELF, flash images, `build.json`) and `runs/` (raw records and logs).

| Variable | Default | Meaning |
| --- | --- | --- |
| `DTT_EMU_HOME` | `~/.cache/dtt-emulator` | builds, worktrees, raw runs, tools |
| `DTT_EMU_TOOLS` | `$DTT_EMU_HOME/tools` | where `setup.sh` installed QEMU and GDB |
| `QEMU_BIN`, `XTENSA_GDB`, `PIO` | found on `PATH` or under the tools folder | the three programs |

### In a container

The `Dockerfile` in this folder holds PlatformIO, QEMU, the Xtensa GDB and nothing of the firmware:
the checkout is mounted at `/repo`, and builds, worktrees and raw runs go to a volume.

```bash
docker build -t dtt-emulator -f software/scripts/emulator/Dockerfile software/scripts/emulator
emu() { docker run --rm -v "$PWD:/repo" -v dtt-emu-home:/home/emu/.cache/dtt-emulator "$@"; }
emu dtt-emulator doctor
emu dtt-emulator run --ref staging --scenario training-session --out /repo/emulator-runs
emu -p 127.0.0.1:8765:8765 dtt-emulator serve --ref staging --host 0.0.0.0      # live mode
```

The container writes into the mounted checkout: a Git worktree entry for every commit it builds, and
the run files when `--out` points there. It runs as uid 1000. On Linux, when the checkout belongs to
another user, add `--user "$(id -u):$(id -g)"` after `docker run`. The image is not built by a
workflow; build it where you use it.

## Build a commit

```bash
python3 software/scripts/emulator/dtt_emu.py build --ref staging          # or a tag, a branch, a sha
```

This adds a detached worktree of the commit, runs `pio run -e staging-v2 -j 2` in its firmware
folder, merges bootloader, partition table, OTA data and firmware into a 16 MB flash image, and boots
that image once for 9 firmware seconds ("priming"), keeping the flash afterwards. The first start of
a blank flash is different from every later one (the firmware formats its SPIFFS partition and
writes its first NVS entries, which takes about 4 firmware seconds more), so scenarios boot the
primed image unless they ask for a first start. `--no-prime` skips it; `run --first-start` boots the
unprimed image.

`--env staging-v1` builds the 4 MB hardware's image (no Bluetooth) into a 4 MB flash image; its run
files are named `<scenario>-v1.radrun.json` and carry `"variant": "v1"`. The workflow runs
`staging-v2` only.

The build is made without `RAD_PUBLIC_KEY`: `build` removes it from PlatformIO's environment, so the
image holds the development default and no dashboard credential. `--source <checkout>` builds a
checkout in place (CI does this). `--elf`, `--flash` and `--sha` register an image built elsewhere.
A run file says which start it recorded (`emulator.start`: `"normal"` or `"first"`): compare runs of
the same kind. A build is found again by its commit, so `run --ref` and `serve --ref` build only what
is not there.

The ELF and the flash images hold the build's settings. They stay in the build folder: never commit
or upload them.

`build` also checks the build folder's copy of the ELF for one thing the debugger trips over. The
Xtensa toolchain at times gives an inlined call that holds no code a length of -1 in the debug info
(`DW_AT_high_pc` 0xffffffff). GDB then takes every address above its start, in any source file, for a
part of that call: a look-up of a name from there takes about a minute and call sites get the wrong
names (the Lockbox's runs crawled this way, 65 firmware seconds in 25 minutes). `build` sets such a
length to zero (`debuginfo.py`) and writes how many it found to `build.json` (`debug_info_repairs`),
with a `debug info:` line in its output; a folder from before is checked at its next run. The image
that is flashed holds no debug info, so nothing about the firmware changes.

## Run a scenario

```bash
python3 software/scripts/emulator/dtt_emu.py run --ref staging --scenario training-session --out emulator-runs
python3 software/scripts/emulator/dtt_emu.py check emulator-runs
```

`run` writes `emulator-runs/training-session.radrun.json` (`--gzip` for `.json.gz`) and
`emulator-runs/index.json`, prints the summary, and exits 0 for a pass, 1 for a fail, 2 for an
incomplete run. Raw records and logs (`world.jsonl`, `tasks.jsonl`, `serial.log`, `gdb.log`,
`result.json`) go to `--raw` or under the emulator home; `serial.log` is the firmware's own log, so
treat it like any device log.

| Option | Records | Cost |
| --- | --- | --- |
| (default) | world + `stacks`: screen, states, sensor, vibrator, LEDs, inputs, free RAM at 4 Hz and the heap's low-water mark, every task's life, state, stack depth and high water, CPU share, failed allocations, a heap walk at 1 Hz (largest block) | see "Speed" |
| `--tasks` | adds `heap`: every allocation, reallocation and free with its owning task and call site (RAM by task) | more time |
| `--no-stacks` | world only | no faster |

Built-in scenarios (`scenarios/*.scenario.json`):

| Id | What happens | Firmware time |
| --- | --- | --- |
| `boot-home` | power on with no Wi-Fi saved, skip the welcome page, load the built-in session, calibrate a toy (tip at 16 cm, deepest at 4 cm), rest on the session page until the firmware reports `ready` | about 26 s |
| `training-session` | the same, then a long press starts the built-in session: countdown, five repetitions with a toy that follows the target window, the grade page, the final page | about 69 s |
| `wifi-setup` | hold the button on the welcome page, save a network from a phone with a wrong password (the Trainer says so and the setup page stays open), then with the right one: the Trainer restarts by itself | about 30 s |
| `wifi-setup-unused` | open the setup page and leave it alone: the setup network closes after five minutes, the page says so, and a press of the button starts the Trainer again | about 5 min 20 s |
| `stored-session` | power on with a session of 100 segments in the cache (the largest page the dashboard sends), load it, end on the first calibration page | about 20 s |
| `on-charger` | plugged in with a hands-free session and a calibrated toy in the cache: nobody touches the Trainer for 45 s and it stays on the welcome page, then a press starts the session and hands-free goes on to the exercise | about 1 min 15 s |
| `session-soak` | a stored session of one segment played four times without a restart; free RAM is read on the session page of every round | about 3 min 50 s |

With no Wi-Fi the firmware plays its built-in recovery session (five repetitions, target window of
3 cm moving at 2 cm/s), which is why `boot-home` and `training-session` work without a dashboard. The session
page is the Trainer's resting page before play: `RAD_HEALTH` reports `ready` there.

### Stored sessions

The recovery session is built into the image: loading it parses nothing. A Trainer that has been
online loads the page it last fetched from its cache instead (`/session.json` in SPIFFS), and that
is the path that costs RAM: the parsed page and the session made from it are in memory together.
`"boot": {"stored_session": {"segments": 10}}` puts such a page into the flash image before the
boot: 1 to 100 segments of the four kinds, with the fields and sizes of a `get-settings` answer and
made-up texts (`sessions.py`). The first segment is the recovery session's own, so the strokes of
`training-session` play it. The toy is not calibrated, so the first round asks for a calibration;
later rounds of the same boot keep it and go from the load to the session page. The page's segments
carry the positions the dashboard sends for a toy without a calibration (the toy's 18 cm, and 8 cm
less), which are placeholders: every round trains on the range calibrated on the Trainer, and the
strokes of `session-soak` only count while a page loaded again keeps that range. `"hands_free": true`
beside the count switches hands-free mode on, and `"calibrated": true` gives the toy a calibration
(16 to 4 cm), so nothing is asked before the first exercise.

The firmware is not touched: the file is one a Trainer writes itself, in a SPIFFS image made with
ESP-IDF's `spiffsgen.py` (installed with the `staging-v2` build's framework; `SPIFFSGEN` names
another copy). `build` makes the images of the built-in scenarios and keeps them in the build folder
(`stored-session-<n>-<digest>.spiffs.bin`), so a machine that only runs scenarios needs no PlatformIO; `run`
makes any other size on first use. A run boots a temporary copy of the flash image with the session
in it.

### The summary

| Key | Meaning |
| --- | --- |
| `ram_free_min` | lowest free internal RAM of the run: the heap's own low-water mark. It falls lowest while the firmware starts |
| `ram_free_min_after_boot` | lowest 4 Hz sample from the welcome page on: what the pages and a session cost |
| `ram_largest_min` | smallest "largest free block" of the 1 Hz heap walks (a short dip between two walks is not in it) |
| `ram_free_end` | free RAM in the last second of the run (the median of the 4 Hz samples): what the scenario's last page holds |
| `ram_free_marks`, `ram_free_drift` | for a scenario with a `drift` section: free RAM at every visit of its milestone, and how many bytes fewer there were at the last visit than at the first counted one. RAM that a round does not give back adds up here |
| `ram_left_by_ended_tasks` | with `--tasks`: bytes that tasks allocated and did not free before they ended, the two start-up tasks left out. Not zero in a good build (the session a load task makes outlives it); compare two builds |
| `failed_allocs`, `restarts`, `panics` | counted from the records |
| `milestones` | every milestone the run reached, in order |
| `ready`, `heartbeats` | whether a `RAD_HEALTH` heartbeat said `ready: true`, and how many heartbeats there were |
| `stack_peaks` | per task: deepest stack use and stack size, in bytes |
| `verdict`, `notes` | below |

`ram_min_since_boot`, `endstop_contacts` and `homing` are in the summary because the run file shares
its shape with the other products' emulators; the Trainer has nothing to put in them.

### Verdict

- `pass`: the scenario reached its end and nothing below was seen.
- `fail`: a finding.
  - the debugger stopped in the firmware's panic handler (an exception, an abort, a failed assert,
    a stack overflow), or the serial log shows one;
  - a watchdog or brownout reset in the serial log;
  - a restart the scenario does not ask for with `"expect": {"restarts": 1}`: a call of `esp_restart`,
    a second boot banner, or the tick counter going back;
  - a failed internal allocation (`heap_caps_alloc_failed`) or a task that could not be created;
  - the staging observer's own alarm lines (`RAD_HEALTH log allocation failed`, `task creation failed`);
  - an `expect` of the scenario that was not met: a milestone not reached, no `ready` heartbeat, a
    number of the summary beyond its bound.
- `incomplete`: the scenario did not reach its end (a click the firmware never took, a limit, the
  emulator stopped) and there is no finding. Run it again before reading anything into it. The
  workflow treats it as a failure.

The emulated timer-group watchdogs are switched off (QEMU's timing would trip them), so a task
watchdog cannot fire in a run; a firmware that hangs shows as milestones not reached.

`check` also verifies the schema and size of each run file and counts occurrences of the
`RAD_PUBLIC_KEY` value of the environment and of `platformio.ini` build flags that carry
credentials (the values are compared, never shown), private keys, URLs with credentials and embedded
ELF data. `run` removes such values from log lines before it writes. `check --strict` also fails on a
verdict other than pass.

`boot-home`, `training-session` and `session-soak` expect at least 65,000 B of free internal RAM, a
largest block of at least 60,000 B and no stack more than 90 % used. Measured in the emulator on staging (2026-12-18, five
runs of `boot-home` and `training-session`): 85,652 to 93,964 B lowest free, 84,572 to 92,812 B smallest largest block, fullest stack 66 %
(`serialIdentity`). The soak's lows on staging cefe9bb are 83,812 B free and a largest block of
81,568 B. The floors are emulator floors: they catch a build that takes 20 KB more, not a
build that is short of RAM on hardware.

The two stored-session scenarios look at RAM that does not come back, which a floor cannot see:

- `stored-session` expects at least 45,000 B free while the 100-segment page is loaded and at least
  80,000 B on the page after it. Measured: staging 31ec1d3 (2026-12-18) kept the parsed page, with
  55,864 B at the end (a fail) and a low of 40,848 B. Staging cefe9bb (2026-12-19) releases the
  page when the load task ends and sizes the segment list to the page: 93,764 B at the end and a
  low of 52,476 B.
- `session-soak` reads free RAM one second after each arrival on the session page and expects the
  fourth round to be within 1,024 B of the second. Measured: staging 31ec1d3 lost 4,564 B from round
  two to round four (109,080, 104,180, 101,692 and 99,616 B over the four rounds, a fail), staging
  cefe9bb 440 B (111,104, 108,316, 107,872 and 107,876 B). The first round is not counted: the
  first play allocates what later rounds use again (about 2.8 KB).

### Compare two runs

```bash
python3 software/scripts/emulator/dtt_emu.py compare base/training-session.radrun.json.gz \
    mine/training-session.radrun.json.gz --name-a staging --name-b "my branch"
python3 software/scripts/emulator/dtt_emu.py summary mine --base base      # the CI table, with differences
```

Runs of one image with the same seed are close, not identical (see "Determinism"). Record a build
twice before reading a small difference between two builds as real.

## Write a scenario

A scenario is a JSON file with steps that are played in order. Each step waits for a milestone, then
runs its actions at the given milliseconds after the milestone.

```json
{
  "schema": "rad-scenario/1",
  "id": "my-scenario",
  "name": "My scenario",
  "boot": {"primed": true},
  "limits": {"firmware_ms": 60000, "wall_s": 2400},
  "expect": {"ready": true, "milestones": ["state play.details.session"], "ram_largest_min_at_least": 60000},
  "steps": [
    {"after": "welcome", "chapter": "Welcome", "timeout_ms": 30000, "do": [
      {"at": 3000, "press": 150, "label": "button pressed", "retry_until": "state play.loadSettings"}
    ]},
    {"after": "state play.loadSettings", "do": [
      {"at": 300, "sensor": 16, "label": "toy at 16 cm"},
      {"at": 2000, "press": 150, "retry_until": "state play.calibration.min"}
    ]},
    {"after": "state play.calibration.min", "do": [{"at": 4000, "end": true}]}
  ]
}
```

- Milestones are of two kinds. A state of the firmware's state machine is `state <name>`, as the
  staging image prints it (`RAD_STATE`, checked every 500 ms): `state init.idle`,
  `state play.loadSettings`, `state play.calibration.min`, `state play.details.session`,
  `state play.idle`, `state play.grade`, `state play.final`, and every other state of `Trainer.h`. A
  function the firmware enters is a label: `welcome` (`drawWelcomeTask`), `training started`
  (`startTrainingTasks`), `training stopped` (`stopTrainingRun`), `result` (`startSaveResultsTask`).
  Add your own with `"milestones": [{"symbol": "<C++ function>", "label": "<name>"}]`. A function
  the build does not have is skipped and named in the run's notes.
- Step keys: `after`, `nth` (wait for the nth time), `label`, `chapter` (a mark on a viewer's
  chapter bar), `timeout_ms` (give up when the next step has not started this long after this one).
- Actions: `press` (held milliseconds: 150 is a click, 1300 a long press), `button` (`"down"`,
  `"up"`), `sensor` (the toy's distance in cm, held), `sensor_ramp` (`{"to": cm, "ms": n}`),
  `strokes` (`{"count", "tip_cm", "deep_cm", "period_ms"}` and optionally `in_ms`, `hold_ms`,
  `out_ms`: in from the tip to the deepest point, held, out, at rest for the remainder of the
  period), `power` (`"usb"` or `"battery"`), `battery` (cell voltage), `wifi_save` (`"joins"` or
  `"fails"`: a phone saves a network on the setup page and the Trainer can or cannot join it, reported
  as milestone `wifi joined` or `wifi refused`), `end`. `"times": 2` (with
  `gap_ms`) makes a press a double press. `retry_until` repeats a click the firmware did not take, up
  to four times, 3 s apart (`retry_ms`).
- Give every page change its own step, with `retry_until` on the press before it. A page that never
  opens then ends the run as `incomplete` instead of passing on another path.
- A click is taken about 400 ms after the button is released (the firmware waits for a possible
  second click), and the state shows up to 500 ms later. Leave a second between a press and the next.
- Calibration needs the tip at least 2 cm further out than the deepest point, and the deepest point
  between 1.5 and 21.5 cm. The sensor reads 22 cm with nothing in front of it.
- `expect` turns the run into a verdict: `milestones` (each must be reached), `ready`, and any number
  of the summary with `_at_least` or `_at_most` (`ram_free_min_at_least`, `stack_peak_pct_at_most`,
  `ram_free_end_at_least`, `ram_free_drift_at_most`). `"not_before": {"<milestone>": ms}` fails a run
  that reaches a milestone earlier than that firmware time.
- `boot`: `"primed": false` records the first start of a new image; `"stored_session": {"segments": n}`
  boots with a session in the cache ("Stored sessions" above).
- `drift` finds RAM that does not come back in a scenario that does the same thing several times:
  `{"at": "state play.details.session", "settle_ms": 1000, "skip": 1}` reads free RAM `settle_ms`
  after every visit of the milestone (the median of one second of samples). The readings are the
  summary's `ram_free_marks`; `ram_free_drift` is the reading after `skip` visits minus the last one,
  so the first round, which allocates what the firmware then keeps, is not counted. The run needs
  `skip + 2` visits. Pick a page the Trainer rests on, and bound the result with
  `expect.ram_free_drift_at_most`.
- The engine has unit tests against a fake world: `python -m unittest discover -s software/scripts/emulator -p 'test_*.py'`.
  A new built-in scenario is validated by them automatically; add it to the workflow's default list
  (two places in `emulator-runs.yml`) to run it on every pull request.

## Live mode

```bash
python3 software/scripts/emulator/dtt_emu.py serve --ref staging            # ws://127.0.0.1:8765/live
python3 software/scripts/emulator/dtt_emu.py client --demo --save /tmp/live.radrun.json
```

`serve` boots the image in the same world and speaks `rad-live/1`: JSON text messages over
WebSocket. The first client drives, later clients watch.

- Server to client: `hello`; `rec` with one entry for `sensor`, `vibrator`, `led`, `states`,
  `inputs`, `events`, `button`, `ram`, `chapters`, `health` or `log`; `frame` (the 1024-byte display
  page, base64, in `oled`); `tasks` (the task table so far, every 5 s); `speed` (firmware
  milliseconds per wall second); `paused`; `status`; `error`; `saved`; `end` (with the whole session
  as a run file, `mode: "live"`).
- Client to server: `{"type":"input","button":"down"|"up"|"press"|"long"}`,
  `{"type":"input","sensor":<cm>}` (0.5 to 30; with `"ms"` the toy moves there over that time),
  `{"type":"input","power":"usb"|"battery"}`,
  `{"type":"control","op":"pause"|"resume"|"stop"|"save"}`.
- `ws://host:8765/live?ref=<branch|tag|sha>` restarts the session on another commit, building it
  first if needed. `--token` requires `?token=`; `--origin` limits browser clients.
- `--scenario` plays a scenario while live input stays possible.
- A session does not run at the wall clock's pace (see "Speed"): draw time from the stream's `t`.
- `serve` ends its session, QEMU and GDB on Ctrl-C and on SIGTERM.

`client` is the test client: it prints the stream, sends scripted input (`--demo`: skip the welcome
page, calibrate, stop on the session page; or `--script` with `[[seconds, message], ...]`), and
reports the measured speed and how long an input took to show up. Measured with `--demo` on a shared
4-CPU machine: 23.6 firmware seconds in 77 s, an input in the stream 70 to 150 ms after it was sent.
Nothing is hosted; `serve` listens on 127.0.0.1 unless told otherwise.

## Speed

Figures are firmware milliseconds per wall second; 1000 would be real time. Measured on a shared
4-CPU machine with the default recorders; the workflow's times are in "What a run costs".

| Phase | Speed |
| --- | ---: |
| Starting (boot ROM to the welcome page, 3.5 firmware seconds) | about 100: 31 s |
| A page at rest (welcome, session page) | 650 to 930 |
| Loading the session, calibration pages | 60 to 200 |
| Play (the sensor task reads the ADC about 470 times a second) | about 110 |
| `boot-home`, whole run | 25.9 s in 84 s |
| `training-session`, whole run | 69.1 s in 317 s |

The time goes into debugger stops, not into the firmware's instructions: QEMU's GDB stub discards its
translated code at every stop, so each stop costs milliseconds. The stops that remain are the ADC
reads, the button read every 50 ms and the page updates. Sending a page over I2C byte by byte cost
65 stops per page and two thirds of a session's wall time, which is why the two U8g2 calls that send
a page return once the world has it.

`--no-icount` runs on QEMU's wall clock instead of the instruction-counted clock. It is for
experiments only: the firmware's clock then outruns its processor.

A run that crawls instead, with stalls of about a minute or a short scenario that runs into its wall
time limit, is the debugger and not the firmware: look for a `debug info:` line in the build's output
("Build a commit").

## The workflow

`.github/workflows/emulator-runs.yml` (`Emulator runs`) runs

- for pull requests into `staging` or `main`, and pushes to them, that touch `software/firmware/**`,
  this folder or the workflow;
- by hand, for any branch, tag or commit (below).

It is not a required check and needs no secrets. A pull request that changes only this folder starts
no Test Rig run: the folder is outside the firmware directory (`FIRMWARE_IGNORE` in
`pr-firmware.yml` and `pr-target-policy.yml`, the push paths of `publish_firmware.yml`).

1. **Build the staging-v2 image**: tests of this tooling, PlatformIO build of `staging-v2` at the
   commit (a pull request's own head commit), flash image, priming boot. The build passes to the next
   jobs through the Actions cache, never as an artifact.
2. **Run `<scenario>`** (one job per scenario, in parallel): `run --gzip`, `check`, upload of the run
   file. The job fails on a verdict other than pass.
3. **Emulator runs**: `index.json`, a second `check`, the summary table on the run's page (with
   differences from the base branch's newest run files when there are any), and the artifact
   `emulator-runs-<sha>`: `index.json` and `<scenario>.radrun.json.gz`, kept 90 days. It fails if a
   scenario did not pass or left no run file.

Every job has two checkouts: the tooling at the workspace root and the firmware to run in
`firmware-source/`. For a pull request and a push both are the same commit. A manual run takes the
tooling (and the scenarios) from the branch it is started from and the firmware from its `ref`, so a
commit from before the tooling existed, or another branch, can be recorded too. The artifact and the
run files are named after the firmware's commit; `emulator.tools` in a run file is the tooling's.

### Run it by hand for any ref

```bash
gh workflow run emulator-runs.yml --repo researchanddesire/dtt --ref staging \
    -f ref=<branch|tag|sha> -f scenarios="boot-home training-session stored-session on-charger session-soak" -f tasks=false
```

or Actions, `Emulator runs`, "Run workflow". `--ref` is the branch whose tooling is used; `ref` is
the firmware (empty: the same branch). GitHub offers a manual run only for a workflow file that is on
the default branch (`main`): until this workflow has been promoted there, record another commit
locally with `run --ref`.

### What a run costs

Measured on a shared 4-CPU machine with PlatformIO's packages already there: the `staging-v2`
build 4 minutes, the priming boot 0.8, `boot-home` 1.4, `training-session` 5.3, `stored-session`
0.9, `session-soak` 14.5. A hosted runner adds its set-up and, on a cold cache, the download of
PlatformIO's packages; each workflow run's page has its own times. A run file is 90 to 700 KB as
JSON and 8 to 70 KB gzipped; the soak's is 2.1 MB and 80 KB gzipped, over the 1 MB aim that `check`
reports as a warning.

To read a run from CI: download `emulator-runs-<sha>` from the workflow run's page (or
`gh run download <run id> -n emulator-runs-<sha>`), then use `check`, `summary` and `compare` on the
folder. `fetch-base --branch staging --out base` downloads the newest artifact of a branch with a
token in `GITHUB_TOKEN`.

## The run file

`rad-run/1`, the shape the R+D emulators share: `schema`, `product` (`"dtt"`), `variant` (`"v2"` or
`"v1"`), `source`, `scenario`, `emulator`, `mode`, `created`, `summary`, then the records.

| Key | Content |
| --- | --- |
| `screen` | `{"w": 128, "h": 64, "format": "mono1", "uniq": [base64 pages], "frames": [[t, index]]}`. A page is 1024 bytes: 8 rows of 128 column bytes, bit 0 at the top, as the user sees it (the panel is mounted upside down; the page is turned back). Recorded frames are thinned to five a second. `frames` and `uniq` at the top level are the same lists |
| `states` | `[[t, "play.idle"], ...]`: the state machine, from `RAD_STATE` |
| `sensor` | `{"t": [], "cm": [], "raw": []}`: the modelled toy's distance and the ADC reading it gives |
| `vibrator` | `[[t, percent], ...]`: `vibratorInstance.currentPercentagePower` when it changes |
| `led` | `[[t, "rrggbb" x 3], ...]`: the three LEDs when they change |
| `inputs` | what the scenario or a live client did to the world |
| `button`, `events`, `chapters`, `log`, `ram` | as in the other products' run files. A log line of the firmware carries the tick it was printed at; the observer's `RAD_*` lines carry the time of the heartbeat before them |
| `health` | `[[t, free heap, largest block, null], ...]` from the staging observer's `RAD_DIAG` line |
| `tasks`, `grid`, `heap`, `heap_total`, `failures` | the task and heap recorders |
| `motion`, `settings`, `enc` | empty: the Trainer has no motor, settings list or encoder |

## Files

| File | Role |
| --- | --- |
| `dtt_emu.py` | the command line |
| `build.py` | worktree, PlatformIO build, flash image, priming |
| `debuginfo.py` | sets a block with a negative length in the build folder's ELF debug info to zero |
| `emulator.py` | finds the tools, starts QEMU halted and the GDB driver, collects the run folder |
| `pack.py` | raw records to the run file's keys |
| `runfile.py` | `rad-run/1` envelope, summary and verdict, index, check, compare |
| `serve.py`, `wsproto.py` | live mode server and test client; WebSocket framing |
| `gdbside/driver.py` | runs inside GDB: connects to QEMU, installs everything, runs, writes `result.json` |
| `gdbside/world.py` | the Trainer around the firmware and the world records |
| `gdbside/model.py` | the sensor's curve, the battery divider, the toy's movement, the panel (no GDB needed: unit-tested) |
| `gdbside/scenario.py` | scenario engine and live input (no GDB needed: unit-tested) |
| `gdbside/taskrec.py` | the `stacks` and `heap` recorders |
| `gdbside/stubs.py`, `stubs-dtt.json` | functions that return at once because QEMU lacks the hardware |
| `gdbside/fake_hci.py` | answers NimBLE's HCI commands so the Bluetooth host starts and advertises |
| `gdbside/live.py` | the link between the world and `serve` |
| `scenarios/` | the built-in scenarios |
| `setup.sh`, `Dockerfile`, `requirements.txt` | installation |

## Known limits

**What is not emulated, and what stands in for it.**

| Missing in QEMU | Stand-in |
| --- | --- |
| ADC (distance sensor on GPIO32, battery on GPIO34) | `adc1_get_raw` returns the reading the firmware's own formulas turn back into the modelled distance (with 2 counts of noise) and the battery voltage (3.9 V unless a scenario says otherwise) |
| The button (GPIO35) and the 5 V probe (GPIO14) | `__digitalRead` returns the modelled level |
| SSD1306 display on I2C | `u8g2_SendBuffer` and `u8g2_UpdateDisplayArea` hand the drawn tiles to the world; the I2C transfers behind them (`u8x8_byte_arduino_hw_i2c` for the set-up, `i2c_master_cmd_begin` for the pictures) go to stubs that report success. No I2C timing: a page costs the firmware no time |
| RMT (the three LEDs) | `rmt_fill_tx_items` (`CFastLED::show` in builds that still have FastLED) returns at once; the world reads the `leds` array |
| LEDC (vibrator PWM) | QEMU accepts the writes; the world reads the power the firmware asked for |
| Bluetooth controller | `fake_hci.py` answers HCI commands: the NimBLE host and the RAD BLE service start and advertise; no connections |
| Wi-Fi radio | `esp_wifi_start` returns success; the station never connects, so there is no dashboard request, MQTT session, TLS handshake or pairing. Only the logins of the setup page get an answer (`wifi_save`): `esp_wifi_connect` and `esp_wifi_disconnect` then return success, and the end of a login is written where the core and WiFiManager keep it (`WiFi.status()`, `wm._lostReason`) |
| Coprocessor state at start | the firmware copies floats in a static constructor before the scheduler runs; QEMU's CPU starts with its coprocessors off where the chip has them on, so the debugger enables the FPU at `start_cpu0` |
| Timer-group watchdogs | switched off |
| eFuse | blank: the device id is `000000000000`, no device key |

So BLE commands, a Wi-Fi connection, the dashboard's sessions, results upload, OTA and pairing cannot be
scripted yet, and the RAM they take is not in a run. A session's result is saved to the offline queue
(`UPQ`) and never sent.

**No Trainer ID.** With blank eFuses and no network the firmware has no Trainer ID and no dashboard
session, so only the built-in recovery session can be played.

**How memory is charged** (`--tasks`). A task's stack and control block are charged to the new task,
memory stays charged to a deleted task until somebody frees it, and only internal 8-bit heaps count.

**Determinism.** `-icount shift=3,align=off,sleep=off` runs the firmware on an instruction-counted
clock, so firmware time does not stretch when recording slows the emulator, and `-seed 1` fixes the
emulated random number generator. Runs of one image are then close but not identical: the lowest free
RAM, a short dip while the firmware starts, differed by up to 8 KB between runs of `boot-home`
(85,652 to 93,964 B) while the lowest after the welcome page stayed within 100 B, and a scripted click is sometimes
not taken (which is why clicks can be retried).

**A restart ends the run.** The timeline cannot continue across a reboot, so a panic or restart stops
the run. Its verdict is `fail`, unless the scenario waits for the restart (milestone `restart`) and
expects it.

**The setup page has no phone.** The access point is not on the air, so `wifi_save` writes what the
page's save handler would leave (`wm._ssid`, `wm._pass`, and `wm._join` as `WifiJoin::ask()` leaves
it) and answers each login 2.5 s after `esp_wifi_connect`. The driver's settings and its storage in
flash are its own. The form, its token, the page a phone sees meanwhile and the web server are covered
by `test/native_wifi_portal`.

**Names come from the ELF.** A firmware change that renames `u8g2_UpdateDisplayArea` (or
`u8g2_SendBuffer`, in builds that have it), `leds`, `vibratorInstance`, the functions in `stubs-dtt.json` and
`gdbside/scenario.py`, or drops the `RAD_STATE` line of staging builds, needs the same change here;
the run stops with the missing name in `gdb.log`, or its milestones are not reached.
