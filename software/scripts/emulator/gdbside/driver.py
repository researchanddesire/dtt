"""gdb -batch -x driver.py: boot the Trainer in QEMU inside the modelled world.

Started by dtt_emu.py, which launches QEMU halted with a GDB port and passes
a JSON configuration file in DTT_EMU_CONFIG:

  elf, out_dir, gdb_port, stubs [[function, return value or null]],
  scenario (an rad-scenario/1 object or null), end_tick (firmware ms, 0 = no
  limit), wall_s, recorder {"stacks": bool, "heap": bool},
  live {"host", "port"} or null

Writes world.jsonl (and tasks.jsonl, symbols.json) into out_dir and, at the
end, result.json with how the run ended.
"""
import json
import os
import sys
import time

import gdb

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fake_hci    # noqa: E402
import scenario    # noqa: E402
import world       # noqa: E402

CFG = json.load(open(os.environ["DTT_EMU_CONFIG"]))
OUT = CFG["out_dir"]


def log(msg):
    print(f"[gdb] {msg}", flush=True)


gdb.execute("set pagination off")
gdb.execute("set confirm off")
gdb.execute("set trust-readonly-sections on")     # flash code is not mapped at reset
gdb.execute(f"file {CFG['elf']}")
gdb.execute("set breakpoint always-inserted on")  # otherwise breakpoints are missed on the second core
for attempt in range(40):                         # QEMU may still be opening its GDB port
    try:
        gdb.execute(f"target remote 127.0.0.1:{CFG['gdb_port']}")
        break
    except gdb.error:
        if attempt == 39:
            raise
        time.sleep(0.5)

# For looking into the tooling itself: extra GDB commands, e.g. DTT_EMU_GDB_EXTRA="set debug remote 1"
# writes every packet between GDB and QEMU to gdb.log.
for command in filter(None, (c.strip() for c in os.environ.get("DTT_EMU_GDB_EXTRA", "").split(";"))):
    gdb.execute(command)

bridge = None
if CFG.get("live"):
    import live
    bridge = live.Bridge(CFG["live"]["host"], CFG["live"]["port"])

player = scenario.Player(CFG.get("scenario"), live=bridge)
W, stubs, missing = world.install(OUT, player, int(CFG.get("end_tick") or 0),
                                  [(s, r) for s, r in CFG["stubs"]], float(CFG.get("wall_s") or 0),
                                  sink=bridge.sink if bridge else None)
if missing:
    log(f"milestones not in this build: {missing}")
try:
    fake_hci.install()
except gdb.error as e:      # a build without Bluetooth (the 4 MB hardware's staging-v1)
    log(f"no Bluetooth host in this build: {e}")
REC = None
recorder = CFG.get("recorder") or {}
if recorder.get("stacks") or recorder.get("heap"):
    import taskrec
    REC = taskrec.install(OUT, heap=bool(recorder.get("heap")))

panic = {"hit": False, "bt": []}


class Panic(gdb.Breakpoint):
    def stop(self):
        log("panic handler reached")
        panic["hit"] = True
        try:
            f = gdb.newest_frame()
            while f is not None and len(panic["bt"]) < 12:
                panic["bt"].append(f.name() or hex(f.pc()))
                f = f.older()
        except gdb.error:
            pass
        log("panic backtrace: " + " <- ".join(panic["bt"]))
        W.end("firmware panic")
        return True


try:
    Panic("esp_panic_handler", internal=True)
except gdb.error as e:
    log(f"no panic breakpoint: {e}")

t0 = time.time()
lost = None
try:
    gdb.execute("continue")
except gdb.error as e:
    lost = str(e)
    log(f"continue ended: {e}")

try:
    tick = W.tick()
except gdb.error:
    tick = W.last_now
if lost and not W.outcome:
    W.outcome = "the emulator stopped"
result = {
    "outcome": W.outcome or "stopped",
    "finished": player.finished,
    "phase": player.phase(),
    "panic": panic["hit"],
    "panic_bt": panic["bt"],
    "restarts": W.restarts,
    "tick": tick,
    "wall_s": round(time.time() - t0, 1),
    "state": W.state,
    "missing_milestones": missing,
    "hooks": {f"{b.name} {b.location}": b.hits for b in world.HOOKS},
    "stubs": {s.spec: s.hits for s in stubs},
}
try:
    # What the firmware's log clock read when the scheduler started: a log line's
    # "(ms)" minus this is the tick it was printed at.
    result["log_base_ms"] = int(gdb.parse_and_eval("esp_log_timestamp::base")) & 0xFFFFFFFF
except gdb.error:
    pass
W.emit("e", tick, msg="end of run", outcome=result["outcome"])
W.out.close()
if REC:
    REC.out.close()
    with open(f"{OUT}/symbols.json", "w") as f:
        json.dump(REC.symbols(), f, separators=(",", ":"))
    result["task_records"] = REC.counts
    log(f"task records {REC.counts}, live tasks {len(REC.live)}")
with open(f"{OUT}/result.json", "w") as f:
    json.dump(result, f, indent=1)
if bridge:
    bridge.close(result["outcome"])
log(f"wall {result['wall_s']:.0f}s, virtual tick {tick}, {result['phase']}, outcome {result['outcome']}, "
    f"state {W.state}")
for name, hits in list(result["stubs"].items()) + list(result["hooks"].items()):
    log(f"{name}: {hits} hits")
try:
    gdb.execute("kill")
except gdb.error:
    pass
