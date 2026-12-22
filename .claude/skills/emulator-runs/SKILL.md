---
name: emulator-runs
description: Build any Trainer (DTT) commit, play a scenario against it under Espressif QEMU, and read, compare or add emulator run files (the `Emulator runs` workflow and software/scripts/emulator). Use when asked to check a firmware change's RAM, stacks, pages or session flow without hardware, to record a run for a branch or commit, to reproduce or compare a pull request's emulator run, to add a scenario, or to start a live emulator session.
---

# Emulator runs

The Trainer firmware runs unchanged under Espressif's QEMU with a modelled button, distance sensor
(a toy moving in front of it), battery, vibrator, LEDs and display around it. A scenario file drives
it and leaves a run file (`*.radrun.json`) with screen frames, states, sensor, vibrator, RAM, task
stacks, CPU share, failed allocations and a verdict. `software/scripts/emulator/README.md` is the
full reference; this is the working order.

## Rules

- Never edit `software/firmware/` to make an emulator run work. The stand-ins live in
  `software/scripts/emulator/gdbside/`; if the firmware needs a change, say so instead.
- Never commit or upload an ELF, a flash image, `serial.log` or any other raw run file. They stay
  under `~/.cache/dtt-emulator` (`DTT_EMU_HOME`). Run files are safe to share only after
  `dtt_emu.py check` passes.
- Build without `RAD_PUBLIC_KEY` (`build` removes it from PlatformIO's environment). Never print,
  copy or quote a credential; `check` counts occurrences without showing a value.
- The emulated Trainer has no network. Do not add one: a run must never reach the dashboard or the
  broker.
- Emulator numbers compare two builds. They are not hardware numbers (no radio traffic, TLS or BLE
  connection): say "emulator" next to every figure and confirm on the Test Rig before quoting one.
- One QEMU run at a time on a shared machine; build with `-j 2`.
- Changes here are tooling: branch from `origin/staging`, pull request into `staging`. A pull
  request that changes only `software/scripts/emulator/` starts no Test Rig run; one that also
  touches `pr-firmware.yml` or the firmware does, on every push.

## 1. Install (once per machine)

```bash
pip install platformio==6.2.0                      # if `pio` is missing
bash software/scripts/emulator/setup.sh            # QEMU + Xtensa GDB, sha256-checked
python3 software/scripts/emulator/dtt_emu.py doctor
```

Or build the container (`software/scripts/emulator/Dockerfile`; the README's "In a container" has
the commands) and put `docker run ... dtt-emulator` in front of the same subcommands.

## 2. Build a commit

```bash
python3 software/scripts/emulator/dtt_emu.py build --ref <branch|tag|sha>
```

Four to ten minutes the first time (PlatformIO build of `staging-v2` in a worktree, 16 MB image, one
priming boot). Built commits are reused. Fetch first if the ref is not local. `--env staging-v1`
builds the 4 MB hardware's image.

## 3. Run a scenario and check it

```bash
python3 software/scripts/emulator/dtt_emu.py run --ref <ref> --scenario training-session --out /tmp/runs/mine
python3 software/scripts/emulator/dtt_emu.py check /tmp/runs/mine
```

- Scenarios: `boot-home` (to the session page, about 1.5 minutes), `training-session` (a whole
  built-in session to the final page, about 5 minutes), `stored-session` (loads a cached session of
  100 segments, about 1 minute), `session-soak` (a cached session played four times, about 15
  minutes); or a path to a `*.scenario.json`.
- Memory questions: `stored-session` shows what a session load costs and leaves (`ram_free_end`);
  `session-soak` shows RAM that a session does not give back (`ram_free_drift`, bounded at 1 KB).
  A scenario boots with a cached session through `"boot": {"stored_session": {"segments": n}}`.
- Add `--tasks` only when RAM by owning task is the question; it takes longer.
- Exit code 0 is pass, 1 fail (panic, restart, failed allocation, unmet `expect`), 2 incomplete (the
  scenario did not reach its end: run it again before concluding anything).
- When a run stops early, read `gdb.log` in the raw folder the command printed.
- When a run crawls (stalls of about a minute, a short scenario that runs into its wall time
  limit), suspect what the debugger reads before the firmware: `build` repairs a block with a negative
  length in the ELF's debug info (`debuginfo.py`, "Build a commit" in the README) and logs it when it does.

## 4. Compare two builds

```bash
python3 software/scripts/emulator/dtt_emu.py run --ref origin/staging --scenario training-session --out /tmp/runs/base
python3 software/scripts/emulator/dtt_emu.py compare /tmp/runs/base/training-session.radrun.json \
    /tmp/runs/mine/training-session.radrun.json --name-a staging --name-b mine
python3 software/scripts/emulator/dtt_emu.py summary /tmp/runs/mine --base /tmp/runs/base
```

Two runs of the same image differ by up to 8 KB in lowest free RAM (a short dip while the firmware
starts) and by about 100 B in the lowest after the welcome page. Run each side twice before calling
a difference of that size real.

## 5. Read a pull request's run

The `Emulator runs` workflow uploads `emulator-runs-<sha>` (`index.json` and one
`<scenario>.radrun.json.gz` per scenario) and writes the summary table on the workflow run's page.

```bash
gh run download <run id> -n emulator-runs-<sha> -D /tmp/runs/pr
python3 software/scripts/emulator/dtt_emu.py summary /tmp/runs/pr
python3 software/scripts/emulator/dtt_emu.py check /tmp/runs/pr
```

A failed `Run <scenario>` job prints the end of the driver's log; the summary's notes say why a run
is `fail` or `incomplete`. The workflow is not a required check. A failure is a finding about the
firmware or the scenario: read it, do not raise a limit to make it pass.

To record a branch, tag or commit that has no run yet, start the workflow by hand (possible once the
workflow file is on `main`; until then use step 3 locally):

```bash
gh workflow run emulator-runs.yml --repo researchanddesire/dtt --ref staging -f ref=<branch|tag|sha>
```

## 6. Add a scenario

1. Copy a file in `software/scripts/emulator/scenarios/`, give it a new `id` (the file is
   `<id>.scenario.json`) and edit the steps. The format is in the README ("Write a scenario").
   Steps wait for `state <name>` (the state machine, as staging prints `RAD_STATE`) or a function
   label (`welcome`, `training started`, `training stopped`, `result`).
2. `python -m unittest discover -s software/scripts/emulator -p 'test_*.py'` validates every built-in
   scenario file.
3. Run it locally and look at the events in the output: every `label` appears with its firmware time.
4. To run it on every pull request, add its id to the default `scenarios` in
   `.github/workflows/emulator-runs.yml` (two places).

A scenario that needs something the emulator does not model (BLE commands, Wi-Fi, a dashboard
session, OTA, pairing) is not possible yet; the README lists what stands in for what.

## 7. Live session

```bash
python3 software/scripts/emulator/dtt_emu.py serve --ref <ref>          # ws://127.0.0.1:8765/live
python3 software/scripts/emulator/dtt_emu.py client --demo              # test client
```

Inputs are the button, the toy's distance and the power source. Draw time from the stream's `t`, not
the wall clock. A live session can be saved as a run file (`client --save`).
