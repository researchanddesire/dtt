# Open-Source Deepthroat Trainer (DTT)

Firmware/software uses MPL-2.0 and hardware uses CERN-OHL-S v2; retain LICENSE,
LICENSES, and third-party notices. `researchanddesire/dtt` (formerly
`Open-Source-Deepthroat-Trainer_DTT`; GitHub redirects the old name) is the
canonical DTT repository; `__legacy_DT_Trainer` and `__legacy_DT_Trainer-OSS`
are retired and read-only.

It is public. Keep internal details out of it: host and network names, device
identifiers, support tickets and customer cases. Internal issues go to
`researchanddesire/rad-app`.

## Layout

- `software/` holds all software. `software/firmware/` is the PlatformIO
  firmware project: run `pio` there and follow `software/firmware/AGENTS.md`
  for firmware rules. `software/scripts/` holds development, release and rig
  tooling; `software/dev/` holds local development settings and services.
- `hardware/` holds the CAD assembly, PCB source, and manufacturing outputs.
- `assembly-docs/` (build guide, published by the docs hub), `docs/` (user
  guides), and `developer-docs/` (engineering, read on GitHub) document the
  device.
- `.github/` holds CI for the whole repository, with its scripts in
  `.github/scripts/`.

## Branches and history

These rules are the same in every R+D repository (rad-app, OSSM, LKBX, DTT, RADR and RadBLE) and apply to everyone who changes this one, people and coding agents alike. The repository's own details follow them.

### What `main` and `staging` mean

- **`main` is production.** What is on `main` is what customers get: the live dashboard, the published documentation and the firmware release line. Treat every merge into `main` as a release. Firmware has one more manual step after `main`; see "Firmware releases after `main`" below.
- **`staging` is release-candidate work.** It holds finished, reviewed work that is waiting to go to production. `staging` is promoted to `main` as a whole, in one same-repository `staging` → `main` pull request, so everything merged into `staging` reaches production at the next promotion. Nothing is left out at promotion time: keep `staging` ready to ship.

### Which pull request your work needs

1. **A hotfix opens a pull request into `main`.** A hotfix is an urgent fix for a problem in production. Branch from `origin/main`, keep the change to the fix itself, and open a ready-for-review pull request into `main`. After it merges, `main` is carried back into `staging`.
2. **A feature opens a pull request into `staging`.** Features, improvements, non-urgent repairs, refactors and tooling are feature work. Branch from `origin/staging` and open a ready-for-review pull request into `staging` once the work is complete, tested and meant to ship. It is checked and tested before it is merged into `staging`. `staging` is merged into `main` when a release is due; do not open or merge a `staging` → `main` promotion unless AJ asks for one.
3. **Experimental or unfinished work opens a draft pull request into `staging`.** Prototypes, concepts, spikes, hardware concepts, work that still needs design or testing, and anything nobody has agreed to ship stay in a **draft** pull request into `staging`. A draft is never merged. Mark it ready for review only when the work is finished and meant to ship; from then on it is feature work. If you are not sure whether work is ready, leave it as a draft.

Never merge a draft, and never merge experimental work into `staging` just to keep it somewhere: the next promotion takes it to production. A promotion has already carried experimental work into `main` this way.

### Firmware releases after `main`

A firmware merge into `main` does not reach customer devices by itself. It allocates the next version, then builds, signs and publishes an immutable `validating` candidate. Once the candidate passes validation it becomes the latest build, on the Internal channel that only R+D devices follow. A person then checks it and promotes it by hand on the admin firmware page: Alpha (early testers), then Beta (wider testing), then Production (all customers). Never skip, automate or work around that step.

### In this repository

- Never force-push, rewrite, or delete `staging` or `main`; the docs hub orders
  files by commit date.
- Persistent branches are lowercase `staging` and `main`. Fetch before branching.
- The firmware directory is `software/` (`firmware/`, `scripts/` and `dev/`, except the harness copy in `software/scripts/hil/` and the emulator tooling in `software/scripts/emulator/`). `FIRMWARE_PATHS` in `pr-firmware.yml` and `pr-target-policy.yml` and the `publish_firmware.yml` push paths define it; keep them in sync.
- Firmware feature work enters `staging` first: branch from `origin/staging` and open the PR into `staging`. Promote with a same-repository `staging` → `main` PR.
- A firmware hotfix goes to `main` directly from a `fix/<issue>` branch (an owner prefix such as `AJ/fix/<issue>` also works) started from `origin/main`. `PR target policy` refuses firmware changes into `main` from any other branch except the `staging` promotion, and counts both only from branches of this repository, never from a fork.
- `PR target policy` lets changes outside the firmware directory (documentation, hardware, BOMs, workflows) into either branch, and they need no build or hardware checks. The check does not choose the target for you; the rules above do. Documentation and BOM corrections for what already ships go to `main`, because the documentation site publishes from `main` only (see "Documentation" below); documentation for work that has not reached `main` waits until it has. A workflow or tool that is broken on `main` gets a hotfix. New hardware, workflow and tooling work is feature work for `staging`, and hardware concepts are experimental: keep them as drafts.
- Drafts are validated like ready pull requests: `pr-firmware.yml` runs when a pull request opens and on every push, not when it is marked ready. Each push to a firmware draft takes a turn on the shared Test Rig, so push a draft when you want it validated.
- On every push to `main` and once a day, `hotfix-sync.yml` merges `main` back into `staging` directly as `rad-version-control[bot]` (main wins documentation and the firmware version). It opens a non-draft `main` → `staging` PR only when staging changed the same code.
- Firmware versions are allocated only for merges into `main`: `publish_firmware.yml` runs `.github/scripts/allocate_version.sh` (identical in every firmware repository), commits `AUTO: Version bump main <version>` to `Version.h` and `version.json` as `rad-version-control[bot]`, then builds, signs and publishes the candidate. Staging merges allocate nothing. Never hand-edit the version.
- `CHANGELOG.md` tells the person using the Trainer what changed. A change they notice adds its line under **Unreleased** in the same pull request. Before a promotion, rename that heading on `staging` to the version `main` gets next and the date.
- `rad-version-control[bot]` bypasses every branch ruleset so version bumps and syncs push directly.
- Squash feature and fix PRs into one focused commit with a concise, imperative title. Merge `staging` → `main` promotions and `main` → `staging` sync PRs with a merge commit; never squash or rebase them.
- Documentation is the exception: see Documentation below.

## Supabase

- The only Supabase project agents and workflows address is `acjajruwevyyatztbkdf`. Name it explicitly in every remote operation; never infer a project from a URL, environment variable, cached CLI link, neighboring repository or prior conversation.
- Workflows never read the organization secret `SUPABASE_ACCESS_TOKEN` (a Supabase management token) or any other Supabase key that is not bound to a protected environment; `.github/scripts/test_hil_evidence.py` fails if a workflow reads one.
- The legacy alias workflows (`release_alpha.yml`, `release_production.yml`) are the only ones that hold a Supabase credential: `FIRMWARE_ALIAS_SUPABASE_TOKEN`, a secret of the `firmware-staging` and `firmware-production` environments only. Never make it a repository or organization secret.
- Firmware releases reach it only through the dashboard firmware API. PR hardware evidence videos go to its private `hil-evidence` bucket through the dashboard: `/api/internal/firmware/v1/pr-evidence` signs uploads and links for the PR workflow attempt's GitHub OIDC identity, inside that attempt's own folder.
- `release_alpha.yml` and `release_production.yml` copy verified releases into
  its `dtt-firmware` aliases (`alpha`, `production`, `v/latest`).

## Firmware releases (Supabase only)

- Releases live only in Supabase. Never publish firmware through GitHub Pages,
  S3, or committed binaries.
- `publish_firmware.yml` runs on firmware pushes to `main`, and only from
  `main`, in three jobs, so that no runner that installed packages or ran the
  build ever signs, publishes or pushes. `version`: the control plane allocates
  the version and the rad-version-control app commits the bump. `build` tests
  and builds V1, V2, and the migration bridge from that commit and hands on the
  images with a list of their SHA-256. `publish` installs nothing, checks the
  images against the hash the build reported, signs them and publishes immutable
  `validating` releases. Started again after it broke off ("Re-run failed
  jobs"), it completes the three releases with the files that are already
  stored; a release the dashboard has marked as failed needs a new version.
- A release becomes update-eligible only after its artifacts and every
  required validation record verify. Never bypass a gate.
- `publish_immutable_firmware.py` publishes every release with its signed
  provenance and fails when the control plane will not take it: Trainers
  refuse a Wi-Fi update without it. It sends the publish token only to the
  fixed dashboard host of the track (`control_plane_urls`).
- `release_alpha.yml` and `release_production.yml` (manual, by release ID) copy
  a verified V1 release into the `dtt-firmware` aliases that legacy update
  checks read. `finalize_release.yml` adds the numeric tag and a
  metadata-only GitHub release.
- Release secrets live in the `firmware-staging` (branch `staging`) and
  `firmware-production` (branch `main`) environments: `FIRMWARE_PUBLISH_TOKEN`,
  `FIRMWARE_PROVENANCE_SIGNING_KEY_PEM`, and `RAD_PUBLIC_KEY`.
  `publish_firmware.yml` deploys only `firmware-production`, which also holds
  `RAD_VERSION_CONTROL_PRIVATE_KEY` for the version bump; `firmware-staging`
  serves `release_alpha.yml`. `version-control` (branch `main`) holds
  `RAD_VERSION_CONTROL_PRIVATE_KEY` for `hotfix-sync.yml`,
  `trigger-assembly-docs.yml` and `sync-user-docs.yml`, with `deployment: false`
  so it records no deployments. A job that reads the App key runs only from
  `main`, declares one of these environments and mints its token with named
  `permission-*` inputs; pull-request workflows never read it. Each step gets
  only the secrets it uses. A job that installs packages or runs PlatformIO
  refers to `RAD_PUBLIC_KEY` alone, in the step that builds; every published
  image contains it.
  Org-level: `RAD_VERSION_CONTROL_APP_ID`, `RAD_VERSION_CONTROL_PRIVATE_KEY`
  (until it moves to these environments), and `SUPABASE_ACCESS_TOKEN`.

## Public repository safety

- `RAD_PUBLIC_KEY` is the shared dashboard API bearer credential, not a key.
  Release builds read it from the environment. Never commit it, local
  settings, test result dumps, or compiled images.
- CI scans source and history with gitleaks; keep the credential rule in
  `.gitleaks.toml`. Allowlist only verified false positives, with a comment.
- Pin every workflow action by full commit SHA with its version in a comment,
  and tools by exact version. Every workflow installs PlatformIO and its
  dependencies from `.github/requirements/platformio.txt`, by version and hash;
  change the version in `platformio.in` and make the list again with the command
  in its first lines. Pass inputs and step outputs to scripts through `env:`,
  never `${{ }}` inside `run:`.
  `public-checks.yml` runs actionlint, zizmor (`.github/zizmor.yml`) and
  `.github/scripts/test_workflow_secrets.py`; Dependabot proposes new pins
  into `staging`.
- Keep every pin in `software/firmware/platformio.ini` exact: a registry
  version or a full commit hash. `dependency-pins.yml` compares them with the
  latest upstream releases every Monday. It fails when a pin is behind a newer
  release of its own line (same major version), and when Espressif has
  published a security advisory for ESP-IDF after the day the workflow names
  (`--advisories-read`). Read a new advisory against the pinned SDK and this
  firmware's settings, backport what applies, then move the day; the result of
  the reading belongs in the private issue, not here.
- `.github/scripts/firmware_provenance_test_vector.json` is signed by a
  throwaway key (kid `rd-fw-test-vector-2026-11-04`, private half destroyed),
  never a release key, and is identical to the LKBX copy. Tests trust its
  `publicKeyPem` explicitly; the release trust maps in the scripts and
  `FirmwareProvenance.h` must never list it. Never sign test data with a
  release key.
- Do not change physical flash sizes or partition offsets for deployed hardware.
- `software/scripts/test_public_tree.py` checks what someone outside R+D runs
  into first: files stored with Git LFS, links to files that do not exist, and
  build commands that name a profile that is not in `platformio.ini`.
- A file from someone else goes into the table in `LICENSE` with its origin and
  license, in the same change that adds it.

## QR codes on the screen

- The 128x64 display fits a version 3 QR code and no larger one. `software/firmware/src/pages/qrLink.h` holds its capacity, 53 bytes at level L, and `drawQRCodePage` draws no code for longer text: the encoder does not check, and a code past capacity cannot be scanned (researchanddesire/rad-app#3157).
- The pairing link is `RAD_SERVER` + `/dtt/` + the six-character short Trainer ID. The dashboard route `apps/web/src/app/dtt/[code]` in rad-app forwards it to `/app/settings?dtt=<id>`. A `static_assert` in `constants/strings.h` fails the build when a profile's link no longer fits; keep `test/test_qr_link` in step with any new QR text.

## Hardware validation

- PRs into `staging` or `main` that change the firmware directory, or the validation tooling (`software/scripts/hil/`, `pr-firmware.yml`, `hardware-run.yml`, `.github/scripts/hil_evidence.py`, and `.github/requirements/` with the versions and hashes of the build tools), build every hardware variant and run the exact staging bundle for the PR merge SHA on the shared Test Rig. Other PRs skip both; `Build validation` and `Hardware validation` then pass without work.
- `PR target policy`, `Build validation` and `Hardware validation` are required on `staging` and `main`.
- A PR from a fork never reaches the rig; its `Hardware validation` stays red with a message that says so. After reviewing it, a maintainer brings it in with the contributor's own commits: `git fetch https://github.com/<user>/dtt.git <branch>`, push that commit to a branch of this repository, and open the PR from there. Read the build hooks, scripts and workflows it changes before you push: they run on our machines.
- The rig records the product's camera for the whole run; `Hardware evidence` comments on the PR with each device's video and result, pass or fail, and the result of every named step of the run, so a failure says which part failed. A picture decides one thing only: an OSSM run fails when nothing ever appeared on its controller's screen, unless the rig's host-only camera settings waive that for a screen that is out of order.
- When dashboard admission is enabled, PRs and merged firmware candidates share one priority queue. The rig finishes the active run before starting the next. Hold fixtures through `rig_lock`. A reviewed PR can still preempt a manual bench session. Its OSSM guard checks, including latch recovery before flashing, still apply.
- Merging a firmware change into `main` allocates the next version and publishes a signed candidate through `publish_firmware.yml`; staging merges do not.
- `pr-firmware.yml` calls the reviewed wrapper
  `.github/workflows/hardware-run.yml` pinned by commit SHA. The org runner
  group `rad-firmware-validation` allows only that exact ref, and
  `software/scripts/hil/reviewed-workflows.json` must match it.
- Install the reviewed PR harness from the LKBX repository. Mirror the shared PR harness files in `software/scripts/hil/` across LKBX, DTT, OSSM and RADR. Install the dedicated release queue worker from LKBX with `install-release-queue.ps1`.
- Changing `hardware-run.yml` needs a new pin in all three places.

## Emulator runs

- `software/scripts/emulator/` builds any commit, boots its unchanged `staging-v2` image under Espressif's QEMU with a modelled button, distance sensor, battery, vibrator, LEDs and display, plays a scenario file and writes a replayable run file (`*.radrun.json`) with a verdict. Follow `software/scripts/emulator/README.md`; the `emulator-runs` skill (`.agents/skills/emulator-runs/SKILL.md`, mirrored in `.claude/skills/`) has the working order: build, run, check, compare, add a scenario, read a pull request's artifact, live session.
- The `Emulator runs` workflow (`emulator-runs.yml`) runs the built-in scenarios on pull requests and pushes that touch the firmware directory or the tooling, and uploads `emulator-runs-<sha>` (`index.json` and gzipped run files, 90 days). It fails on a panic, a restart the scenario does not expect (`wifi-setup` ends with one), a failed allocation or task creation, a scenario that does not reach its milestones, or a run file that fails `dtt_emu.py check`. Started by hand it records any branch, tag or commit (`gh workflow run emulator-runs.yml --ref staging -f ref=<ref>`): the tooling comes from `--ref`, the firmware from `ref`. It is not a required check and needs no secrets.
- `software/scripts/emulator/` is outside the firmware directory, like `software/scripts/hil/`: `FIRMWARE_IGNORE` in `pr-firmware.yml` and `pr-target-policy.yml` and the `publish_firmware.yml` push paths exclude both. Keep the three in sync. A change to the tooling alone starts no Test Rig run and publishes nothing.
- Everything stays debugger-side: never change firmware to suit the emulator. A firmware rename of something the tooling hooks (the functions in `stubs-dtt.json` and `gdbside/scenario.py`, `u8g2_SendBuffer`, `u8g2_UpdateDisplayArea`, `leds`, `vibratorInstance`, the `RAD_STATE` and `RAD_HEALTH` lines of staging builds) needs the matching change in the tooling in the same pull request.
- The emulated Trainer has no network: Wi-Fi never connects, so no run contacts the dashboard or the broker. Builds for the emulator are made without `RAD_PUBLIC_KEY`. Run files and CI artifacts never hold an ELF, a flash image, raw serial logs or credentials; `dtt_emu.py check` enforces it. Builds and raw records live outside the repository (`~/.cache/dtt-emulator`).
- Two scenarios watch RAM that does not come back: `stored-session` boots with a 100-segment page in the session cache (`"boot": {"stored_session": ...}`, made by `sessions.py`; the firmware is not touched) and checks what is free after the load, and `session-soak` plays four sessions in a row and compares free RAM between rounds. Run them for any change to session loading, task lifetimes or what a round allocates.
- Emulator figures compare builds. They are not hardware figures (no radio traffic, TLS or BLE connection): confirm on the Test Rig before quoting one.

## Documentation

- Docs sync runs `main` to `main` only, and `main` always wins. Commit
  documentation directly to `main`; never sync docs into or out of `staging`.
- The rad-app docs hub imports `assembly-docs/**` from `main`. Every change
  there, deletions included, reaches the live assembly site within minutes
  without review. Ask AJ before deleting or moving written docs.
- Keep `.github/workflows/trigger-assembly-docs.yml` on `main`; it notifies the
  hub.
- `assembly-docs/_bom/source.json` stays `{"repo":
  "Open-Source-Deepthroat-Trainer_DTT", "commit": "main"}`. Regenerate
  `bom.json` in the same commit as any `_bom/bom.csv` change, or the hub
  import fails.
- `docs/` mirrors `simple-docs/content/dtt`; edit user-guide content upstream.
  `sync-user-docs.yml` (via `software/scripts/sync_user_docs.py`) refreshes it and never
  writes `assembly-docs/`. It copies regular documentation files only (no
  links, expected file types, at most 10 MiB each). It pushes to `main` with the
  rad-version-control app token, minted after the copy for the push alone; the
  default token cannot pass main's rulesets. Engineering pages belong
  in `developer-docs/docs/`.
- Write concise descriptions of the design as it is. Omit change narratives
  and confidence/status properties from CAD models and product documentation.

## PCB source and manufacturing

- Edit `hardware/pcb/kicad-rev4/217A_dttrainer_rev4/` as the rev4 KiCad source.
- Run its `export_production.py` to regenerate `hardware/pcb/production/`.
  The exporter also updates the assembly-docs KiCanvas board asset.
- Read `DESIGN.md` before pad, mask, or zone changes. Zones contain saved fills;
  mask openings are explicit graphics, including a board-level opening under U1.
- Keep the seven documented clearance findings visible; do not suppress them.
- OSHW lettering uses editable 1.2 mm text with 0.20 mm strokes.
- Keep device BOM assemblies separate from generated PCB component BOM rows.

## CAD

- Keep the OLED ribbon clear of the battery and its insulation outside the cell.
  Update STEP and preview images with native CAD changes.
- Preserve hardware source assets unless an intentional reviewed change is
  required. Store them as plain Git files: in a ZIP download from GitHub a Git
  LFS file is only a pointer.
