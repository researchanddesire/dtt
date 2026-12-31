# DTT firmware

Repository-wide rules (branches, Supabase projects, releases, secrets,
documentation) are in `../../AGENTS.md`.

## Build

- Run `pio` from this directory. Release environments are `staging-v1`,
  `staging-v2`, `production-v1`, and `production-v2`; `migration-staging` and
  `migration-production` build the legacy-layout bridge. `community`,
  `community-v1` and `community-v2` are for people's own Trainers.
- Staging firmware reports the `staging` track and checks
  `https://staging.researchanddesire.com`. Main firmware reports `main` and
  checks `https://dashboard.researchanddesire.com`.
- Environments marked `custom_rad_public_key = environment` take
  `RAD_PUBLIC_KEY` from the build environment (`pre_build_script.py`); all
  others, and builds without it, use the `DEV_KEY_123` default. Publishing jobs
  (`release_workflow.py configure` sets `FIRMWARE_RELEASE_BUILD=1`) refuse a
  production image without it, and `provision`/`provision-repair` always do.
  Never write the credential into `platformio.ini`.
- Development builds read their dashboard origin from the ignored
  `../dev/local.settings.json` (see `../dev/local.settings.example.json`).
  Outside CI, a loopback origin is rewritten to this machine's current LAN IP.
- Build hooks import helpers from `../scripts/` and `../dev/`; keep those
  helpers there rather than copying them into the project.

## Community builds

- `pio run -e community -t upload` is the one command the README, `../../developer-docs/docs/build-your-own.md` and the assembly guide give to people who build their own firmware. It has to work from a fresh clone on an ordinary laptop: no secret, no internal server, no file from outside this repository.
- `community` builds nothing itself. `../scripts/detect_board.py` reads the flash size of the connected Trainer and starts `community-v1` or `community-v2`. It needs exactly one USB serial port or `--upload-port`, and refuses when it is not certain.
- A community build is the production profile with these differences and no others: it never asks for a release (`NO_UPDATE`), shows "Community build" above the Trainer ID at the start, names its build `community`, never carries `RAD_PUBLIC_KEY` even when it is in the environment, and forgets the signed origin of the release it replaced (`forgetReplacedRelease`). `pre_build_script.py` applies the rules of a release build to it. Never publish one.
- `community-v1` has to fit the V1 slot like `production-v1`; the PlatformIO CI checks the size of both.
- The icons on the screen come from `../scripts/fonts/status_icons.py`, which draws them for this project, and from GNU Unifont and Streamline (see `../../LICENSE`). Never copy glyphs from a font under the GPL into the firmware.

## Development Safety

- Keep stable `hashId`, physical flash size, partition layout, migration hops, checksum, reboot, and rollback behavior covered by native and hardware tests.
- Never commit credentials, local build products, or generated secrets.

## Device security

- Dashboard and update HTTPS verify the CA bundle, hostname and certificate dates through `firmware::CertificateDateClient`; never use `setInsecure()`. Profiles whose SDK lacks `MBEDTLS_HAVE_TIME_DATE` must keep `MBEDTLS_SSL_KEEP_PEER_CERTIFICATE`. The load in parts (below) goes through `esp_http_client` with the same bundle and host name check and leaves the dates to the SDK; a `static_assert` keeps it out of a profile whose SDK does not check them.
- Every build offers P-256 first in the TLS key exchange: `src/services/tlsGroups.cpp`, linked over mbedTLS by the `--wrap` flag in `platformio.ini`. mbedTLS alone offers P-521 first and the dashboard takes the first group offered, which costs half a second more of processor time per connection. Keep every other group on offer behind it, and keep the file in the source filter of the migration builds.
- Every task that opens a secure connection gets `taskStacks::secure`, and the checks at the start `taskStacks::startChecks` (`src/services/TaskStackSizes.h`). How deep the check of a server's certificates goes depends on the certificates, and their provider can replace them any day: a chain that ends at an elliptic-curve root needs up to 2 KB more than the dashboard's does today. With the 6,624 bytes of before, such a chain restarted the Trainer during an update (researchanddesire/rad-app#3767). Measure a new task with such a chain too, for example with `good.gtsr4.demosite.pki.goog`. Don't raise the size for all of them without need: each takes it from the memory that the build with Bluetooth is short of. `test/security_dashboard_transport` holds the list of tasks.
- The build with Bluetooth loads an update in parts over one connection (`firmware::installInParts` in `ArtifactInstall.h`, `firmware::parts::load` in `ArtifactParts.h`; native tests `test_artifact_install` and `test_artifact_parts`), never as one answer again (researchanddesire/rad-app#4103). Its TLS holds each piece of an answer in one block, up to 16,749 bytes, before it gives out the first byte, and that block is not always there: with 18 KB less than the 75 KB that are free at rest one answer broke off, and parts went through down to 30 KB less. A part is no larger than the memory that is free right before it is asked for allows (`room()`): 16 KB down to 1 KB. `KEEP_FREE` stays for the tasks that run meanwhile, and `WAITING` for the packets that wait in the Wi-Fi's buffers beside that block; without `WAITING` the whole firmware was down to 2.9 KB. 16 KB is the most because every part costs a round trip beside Bluetooth: 1.3 MB took 35 to 43 s in parts of 16 KB and 67 to 99 s in parts of 4 KB. Read every answer to its end, or `esp_http_client` can't use the connection for the next one. After a break it goes on behind the last byte, over a new connection: six tries in a row without a new byte, 15 minutes in all. Size and SHA-256 cover the whole file. The builds without Bluetooth hold 16 KB for as long as a connection is open, whatever the size of an answer, and load the file in one. `ArtifactParts.h` is the OSSM firmware's file; change both together.
- A Trainer installs a Wi-Fi update only when the release's signed provenance verifies and covers exactly what the dashboard offers (`provenance::stageUpdate` and `checkSignedOffer` in `lib/FirmwareUpdateProtocol`): a token from a trusted release key for the offered track, device type, hardware variant (`DTT_HARDWARE_VARIANT`; a `migration` offer must be the V2 bridge and only V1-layout firmware takes it), version, build, kind and application image, for a version no older than the one running. An offer that requires any image besides that application (a filesystem included) is refused, and the download is checked against the signed hash (`installSignedApplication`). The migration bridge applies the same checks to the final firmware before it stages or installs it. A refusal is logged as `Refusing firmware update release=... version=...: <reason>` and the Trainer carries on without the update. Because older versions are refused, a rollback set on the admin firmware page does not reach Trainers on this firmware: release the old code again under a new version instead. Never add an install path that skips these checks.
- Artifacts are downloaded only from the dashboard's own Storage hosts, `acjajruwevyyatztbkdf.supabase.co` (production) and `meuaxbjzqrszxdvmacug.supabase.co` (staging), on every build track (`TRUSTED_ARTIFACT_HOSTS`). Moving firmware Storage to another host needs a firmware release that trusts it first.
- `src/services/dhcp_server_patch.c` replaces the pinned ESP-IDF 4.4.7 SoftAP DHCP server, and every build fails unless the link map uses it. Re-review it before changing the SDK.
- `src/services/nimble_ble_hs_flow.c` is NimBLE-Arduino 2.6.0's `ble_hs_flow.c` with two fixes. In builds with Bluetooth it replaces the library's copy when the image is linked; in the others it is empty. The library also counts packets that never came from the air, so a burst of requests with long answers makes it reset its host and drop every connection. The build stops when the pinned NimBLE-Arduino changes: compare the library's file with this copy, and delete the copy once the library has both fixes (apache/mynewt-nimble#2480, espressif/esp-nimble#135). `test/test_ble_flow_control` covers it, and the OSSM's firmware has the same file.
- `../scripts/webserver_boundary.py` compiles the setup portal's Arduino 2.0.17 `WebServer` parser with the arduino-esp32 3.3.8 multipart boundary limit (1-70 characters). The build fails if the pinned source changes or the link map lacks the check; re-review it before changing the framework.
- Validate dashboard and BLE sessions with `SessionValidation.h` before parsing or persisting them. Keep its bounds in step with what rad-app's `get-settings` sends; a rejected page leaves the device on its cached session.
- Never log trainer IDs, request or response bodies, or Wi-Fi credentials. Release environments (staging, production and their migration bridges) reject embedded Wi-Fi and identity defines, `PROVISION`, and the plain-HTTP defines `VERSIONDEV`, `DTT_ALLOW_LOCAL_HTTP` and `DTT_MIGRATION_LAB_INSECURE_HTTP`; `provision`, `provision-repair` and `provision-staging` reject the plain-HTTP defines.
- The setup portal saves only a form posted with its per-session token, sends no cross-origin headers, and never takes static address settings.
- A network saved on the setup page is tried before it is stored (`lib/WifiJoin`, `WiFiManager::serviceJoin`). Until the Trainer is on it, the Wi-Fi driver holds it in RAM only; when it cannot join, the phone page and the screen say why and the network it had stays stored. `WifiJoin.h` is the same class as in the OSSM and RADR firmware: change all three together. `test_wifi_join` and `test/native_wifi_portal` hold these rules.

## PR hardware validation

- Every PR into staging or main builds all hardware variants, including docs-only changes.
- Install the exact staging bundle for the PR merge SHA; production still builds.
- Require Build validation and Hardware validation in addition to existing checks.
- Firmware bundles and hardware evidence are Actions artifacts, never tracked files.
- The reviewed harness and fixture inventory live outside the runner work directory.
- Never infer product identity or flash capacity from a COM port or advertising name.
- Follow ../scripts/hil/README.md for enrollment, shared-device locks, and rollout.
- Keep Wi-Fi credentials, fixture identities, and raw device logs outside the repository.
- A missing device or incomplete three-minute observation must fail validation.
- The rig's Trainers are on USB power, so they rest on the welcome page and must report ready there (`src/state/state.cpp`). Nothing may start an exercise by itself while a Trainer is left to charge (`src/services/chargerWatch.h`): a time limit that leads to one needs the `startsByItself` guard.

## Screen, light and play loop

- `../../developer-docs/docs/firmware/drawing-and-tasks.md` describes the display pipeline, the task priorities and how to measure frame times; keep it in step.
- A page draws its whole picture into the buffer and calls `flushDisplay()`. Never send tiles from a page, blank the panel between pages, or release `displayMutex` with half a picture in the buffer.
- Send pictures only through `services/panelBus.cpp`. `services/display_diff.h` is the OSSM firmware's file; change both together.
- Keep the play, sensor and light tasks above the network and storage tasks, and keep heap work out of a play frame.
- The LEDs need no library: `src/services/leds.cpp` sends them over RMT channel 0 with the memory of channels 0 and 1, which nothing else may use. FastLED 3.10.10 would have taken 19 KB more of the V1 image, whose slot is nearly full.
- Never read hardware (battery, charger, sensor), the flash or the network with `trainingMutex` held: both play loops take it on every pass.
- Measure a change to drawing or task priorities on hardware with a development build (`PLAY_RATE`): the emulator has no bus timing.

## Development display capture

- Development builds expose the read-only USB `screen` command; staging and production omit it.
- Follow ../../developer-docs/docs/firmware/development-screen-capture.md; use the display mutex for snapshots and keep serial transmission outside it.
- Preserve the capture mirror when adding TFT bulk drawing paths. Keep capture files outside Git.

## Serial identity

- All firmware tracks expose the read-only boot/`info` identity described in ../../developer-docs/docs/firmware/serial-identity.md.
- Keep one serial input reader; development screen commands register with it.
- Report target memory and measured memory separately; a label never authorizes flashing or motion.
