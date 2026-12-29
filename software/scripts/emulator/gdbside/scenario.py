"""Scenario engine: plays a `rad-scenario/1` file against the world, and
applies live input. Pure Python (no gdb import), so it is unit-tested on the
host with a fake world (test_scenario.py).

A scenario is a list of steps played in order. Each step waits for a
milestone (a label the world reports when the firmware reaches a function or
a state of its state machine), then runs its timed actions. See README.md for
the file format.
"""

# Firmware function -> the label reported when it is entered. A function that
# a build does not have is skipped; steps that wait for its label never fire.
DEFAULT_MILESTONES = [
    ("drawWelcomeTask", "welcome"),
    ("startTrainingTasks", "training started"),
    ("stopTrainingRun", "training stopped"),
    ("startSaveResultsTask", "result"),
    ("'(anonymous namespace)::emitHealth'", "_health"),
]
# Reported by the world itself: the end of the attempt to join the network a phone saved,
# and a restart of the firmware (the run ends there).
WORLD_MILESTONES = ("wifi joined", "wifi refused", "restart")
# The state machine's states are milestones too: `state <name>`, as the staging
# image prints them (RAD_STATE), for example `state play.details.session`.
STATE_PREFIX = "state "

SCHEMA = "rad-scenario/1"
ARM_LEAD_MS = 150         # the button pin is always hooked here; arm_button is a no-op the engine still calls
DISARM_LAG_MS = 600
RETRY_MS = 3000
RETRIES = 4
RETRY_HELD_MS = 200
RETRY_LABEL = "button pressed again: the click before was not registered"
PRESS_MS = 150            # live "press": the button task reads the pin every 50 ms
LONG_MS = 1300            # live "long"
PRESS_GAP_MS = 150        # between the presses of a double press
ACTION_KEYS = {"at", "label", "chapter", "press", "times", "gap_ms", "button", "sensor", "sensor_ramp",
               "strokes", "power", "battery", "wifi_save", "end", "retry_until", "retry_ms", "retries"}
STEP_KEYS = {"after", "nth", "once", "label", "chapter", "timeout_ms", "do"}
BOOT_KEYS = {"primed", "stored_session"}
STORED_SESSION_MAX = 100  # segments: the dashboard's page size (sessions.MAX_SEGMENTS)
STORED_SESSION_KEYS = {"segments", "hands_free", "calibrated"}
DRIFT_KEYS = {"at", "settle_ms", "skip"}


class ScenarioError(ValueError):
    pass


def validate(sc):
    """Raise ScenarioError for a file the engine would not play as written."""
    if not isinstance(sc, dict) or sc.get("schema") != SCHEMA:
        raise ScenarioError(f"schema must be {SCHEMA!r}")
    for key in ("id", "name"):
        if not isinstance(sc.get(key), str) or not sc[key]:
            raise ScenarioError(f"{key!r} must be a non-empty string")
    if not all(c.isalnum() or c in "-_" for c in sc["id"]):
        raise ScenarioError("'id' may hold letters, digits, '-' and '_' only")
    labels = {label for _, label in DEFAULT_MILESTONES} | set(WORLD_MILESTONES)
    for m in sc.get("milestones", []):
        if not isinstance(m, dict) or not isinstance(m.get("symbol"), str) or not isinstance(m.get("label"), str):
            raise ScenarioError("each milestone needs a 'symbol' and a 'label'")
        labels.add(m["label"])
    known = lambda label: isinstance(label, str) and (
        label in labels or (label.startswith(STATE_PREFIX) and len(label) > len(STATE_PREFIX)))
    steps = sc.get("steps", [])
    if not isinstance(steps, list):
        raise ScenarioError("'steps' must be a list")
    for i, step in enumerate(steps):
        where = f"steps[{i}]"
        if not isinstance(step, dict) or not known(step.get("after")):
            raise ScenarioError(f"{where}: 'after' must be 'state <name>' or one of {sorted(labels - {'_health'})}")
        unknown = set(step) - STEP_KEYS
        if unknown:
            raise ScenarioError(f"{where}: unknown keys {sorted(unknown)}")
        for j, act in enumerate(step.get("do", [])):
            here = f"{where}.do[{j}]"
            if not isinstance(act, dict) or not isinstance(act.get("at"), (int, float)) or act["at"] < 0:
                raise ScenarioError(f"{here}: 'at' (ms after the step began) is required")
            unknown = set(act) - ACTION_KEYS
            if unknown:
                raise ScenarioError(f"{here}: unknown keys {sorted(unknown)}")
            if "sensor" in act and not isinstance(act["sensor"], (int, float)):
                raise ScenarioError(f"{here}: sensor is a distance in cm")
            if "sensor_ramp" in act and not (isinstance(act["sensor_ramp"], dict)
                                             and {"to", "ms"} <= set(act["sensor_ramp"])):
                raise ScenarioError(f"{here}: sensor_ramp needs to (cm) and ms")
            if "strokes" in act and not (isinstance(act["strokes"], dict) and
                                         {"count", "tip_cm", "deep_cm", "period_ms"} <= set(act["strokes"])):
                raise ScenarioError(f"{here}: strokes needs count, tip_cm, deep_cm and period_ms")
            if "power" in act and act["power"] not in ("usb", "battery"):
                raise ScenarioError(f"{here}: power is 'usb' or 'battery'")
            if "battery" in act and not isinstance(act["battery"], (int, float)):
                raise ScenarioError(f"{here}: battery is a cell voltage")
            if "wifi_save" in act and act["wifi_save"] not in ("joins", "fails"):
                raise ScenarioError(f"{here}: wifi_save is 'joins' or 'fails'")
            if "button" in act and act["button"] not in ("down", "up"):
                raise ScenarioError(f"{here}: button is 'down' or 'up'")
            if "retry_until" in act and ("press" not in act or not known(act["retry_until"])):
                raise ScenarioError(f"{here}: retry_until goes with press and names a milestone")
            if ("times" in act or "gap_ms" in act) and "press" not in act:
                raise ScenarioError(f"{here}: times and gap_ms go with press")
            if act.get("times", 1) not in (1, 2, 3):
                raise ScenarioError(f"{here}: times is 1, 2 or 3")
    boot = sc.get("boot", {})
    if not isinstance(boot, dict) or set(boot) - BOOT_KEYS:
        raise ScenarioError(f"boot may hold {sorted(BOOT_KEYS)} only")
    if "stored_session" in boot:
        stored = boot["stored_session"]
        if isinstance(stored, dict) and set(stored) <= STORED_SESSION_KEYS and all(
                isinstance(stored.get(key, False), bool) for key in STORED_SESSION_KEYS - {"segments"}):
            count = stored.get("segments")
        else:
            count = None
        if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= STORED_SESSION_MAX:
            raise ScenarioError(f"boot.stored_session needs 'segments', 1 to {STORED_SESSION_MAX}, and may "
                                "hold 'hands_free' and 'calibrated', true or false")
    if "drift" in sc:
        drift = sc["drift"]
        if not isinstance(drift, dict) or set(drift) - DRIFT_KEYS or not known(drift.get("at")):
            raise ScenarioError("drift needs 'at' (a milestone) and may hold 'settle_ms' and 'skip'")
        if not isinstance(drift.get("settle_ms", 0), (int, float)) or drift.get("settle_ms", 0) < 0:
            raise ScenarioError("drift.settle_ms is a time in ms")
        skip = drift.get("skip", 1)
        if not isinstance(skip, int) or isinstance(skip, bool) or skip < 0:
            raise ScenarioError("drift.skip is the number of first visits to leave out")
    early = sc.get("expect", {}).get("not_before", {})
    if not isinstance(early, dict) or not all(known(label) and isinstance(ms, (int, float)) and ms > 0
                                              for label, ms in early.items()):
        raise ScenarioError("expect.not_before names milestones, each with a firmware time in ms")
    limits = sc.get("limits", {})
    for key in ("firmware_ms", "wall_s"):
        if key in limits and (not isinstance(limits[key], (int, float)) or limits[key] <= 0):
            raise ScenarioError(f"limits.{key} must be a positive number")
    return sc


class Player:
    """Drives the world: scenario steps, their timed actions and live input.

    The world calls milestone() when the firmware reaches a milestone function
    and step() every 50 firmware milliseconds (the button task's poll).
    """

    def __init__(self, scenario=None, live=None):
        self.sc = scenario or {"steps": []}
        self.live = live                      # object with poll(player, world, now), or None
        self.milestones = list(DEFAULT_MILESTONES)
        for m in self.sc.get("milestones", []):
            self.milestones.append((m["symbol"], m["label"]))
        self.steps = self.sc.get("steps", [])
        self.cursor = 0                       # the step being waited for
        self.seen = 0                         # times its milestone came up since it was armed
        self.fired_at = None                  # when the last step fired
        self.timeout_ms = None                # of the last step fired
        self.actions = []                     # [due_ms, fn, label, chapter, keep]
        self.retry = None                     # {"until", "at", "left", "ms"}
        self.finished = False                 # the scenario reached an "end" action

    # -- helpers ---------------------------------------------------------------
    def phase(self):
        if self.cursor == 0:
            return "boot"
        return f"step {self.cursor}/{len(self.steps)} ({self.steps[self.cursor - 1]['after']})"

    def _add(self, due, fn, label=None, chapter=None, keep=False):
        self.actions.append([due, fn, label, chapter, keep])

    def press(self, w, at, held_ms, label=None, chapter=None, times=1, gap_ms=PRESS_GAP_MS):
        """Button down at `at` for held_ms, `times` in a row. The GPIO hook is armed around it."""
        self._add(at - ARM_LEAD_MS, lambda: w.arm_button(True), keep=True)
        for i in range(times):
            down = at + i * (held_ms + gap_ms)
            self._add(down, lambda: w.set_button(1), label if i == 0 else None, chapter if i == 0 else None)
            self._add(down + held_ms, lambda: w.set_button(0), "button released", keep=True)
        self._add(at + (times - 1) * (held_ms + gap_ms) + held_ms + DISARM_LAG_MS,
                  lambda: w.arm_button(False), keep=True)

    def _schedule(self, w, now, act):
        at = now + act["at"]
        label, chapter = act.get("label"), act.get("chapter")
        if "press" in act:
            times, gap = int(act.get("times", 1)), act.get("gap_ms", PRESS_GAP_MS)
            self.press(w, at, act["press"], label, chapter, times, gap)
            if "retry_until" in act:
                ms = act.get("retry_ms", RETRY_MS)
                # A single click is repeated a little longer; a double press as it was written.
                self.retry = {"until": act["retry_until"], "at": at + ms, "ms": ms,
                              "left": act.get("retries", RETRIES), "times": times, "gap": gap,
                              "held": RETRY_HELD_MS if times == 1 else act["press"]}
            return
        if "sensor" in act:
            fn = (lambda v: lambda: w.set_sensor(v))(act["sensor"])
        elif "sensor_ramp" in act:
            fn = (lambda r: lambda: w.ramp_sensor(r["to"], r["ms"]))(act["sensor_ramp"])
        elif "strokes" in act:
            fn = (lambda r: lambda: w.stroke_sensor(r["count"], r["tip_cm"], r["deep_cm"], r["period_ms"],
                                                    r.get("in_ms"), r.get("hold_ms"), r.get("out_ms")))(act["strokes"])
        elif "power" in act or "battery" in act:
            fn = (lambda a: lambda: w.set_power(usb=(a["power"] == "usb") if "power" in a else None,
                                                battery_v=a.get("battery")))(act)
        elif "wifi_save" in act:
            fn = lambda: w.wifi_save(act["wifi_save"] == "joins")
        elif "button" in act:
            if act["button"] == "down":
                self._add(at - ARM_LEAD_MS, lambda: w.arm_button(True), keep=True)
                fn = lambda: w.set_button(1)
            else:
                self._add(at + DISARM_LAG_MS, lambda: w.arm_button(False), keep=True)
                fn = lambda: w.set_button(0)
        elif act.get("end"):
            fn = lambda: self._finish(w)
        else:
            fn = lambda: None
        self._add(at, fn, label, chapter)

    def _finish(self, w):
        self.finished = True
        w.end("scenario finished")

    def _fire(self, w, now, step):
        """The awaited milestone arrived: start the step's actions. Releases
        and re-arming left over from the step before still happen."""
        self.actions = [a for a in self.actions if a[4]]
        self.retry = None
        self.fired_at = now
        self.timeout_ms = step.get("timeout_ms")
        self.cursor += 1
        self.seen = 0
        if step.get("label"):
            w.event(step["label"])
        if step.get("chapter"):
            w.chapter(step["chapter"])
        for act in step.get("do", []):
            self._schedule(w, now, act)
        self.actions.sort(key=lambda a: a[0])

    # -- called by the world ---------------------------------------------------
    def milestone(self, w, label):
        now = w.tick()
        if label == "_health":
            w.emit("h", now)
            return
        w.event(label)
        if self.retry and label == self.retry["until"]:
            self.retry = None
        if self.cursor < len(self.steps) and self.steps[self.cursor]["after"] == label:
            self.seen += 1
            if self.seen >= self.steps[self.cursor].get("nth", 1):
                self._fire(w, now, self.steps[self.cursor])
                if label == "restart":
                    self.step(w, now)         # the firmware is gone: what is due now is all that can run

    def step(self, w, now):
        if self.live is not None:
            self.live.poll(self, w, now)
        due = [a for a in self.actions if a[0] <= now]
        if due:
            self.actions = [a for a in self.actions if a[0] > now]
            for _, fn, label, chapter, _ in due:
                fn()
                if label:
                    w.event(label, state=w.menu_option())
                if chapter:
                    w.chapter(chapter)
        if self.retry and now >= self.retry["at"]:
            if self.retry["left"] <= 0:
                w.event(f"gave up: the click was not registered ({self.retry['until']} did not start)")
                w.end("gave up")
            else:
                self.retry["left"] -= 1
                self.retry["at"] = now + self.retry["ms"]
                self.press(w, now + 200, self.retry["held"], RETRY_LABEL, times=self.retry["times"],
                           gap_ms=self.retry["gap"])
                self.actions.sort(key=lambda a: a[0])
        if (self.timeout_ms and self.fired_at is not None and self.cursor < len(self.steps)
                and now - self.fired_at > self.timeout_ms):
            w.event(f"gave up waiting for {self.steps[self.cursor]['after']}")
            w.end("gave up")

    # -- live input (messages of the rad-live/1 protocol) -----------------------
    def live_input(self, w, now, msg):
        """Apply one {"type": "input", ...} message. Returns an error text or None."""
        try:
            if "sensor" in msg:
                cm = float(msg["sensor"])
                if not 0.5 <= cm <= 30:
                    return "sensor distance out of range (0.5 to 30 cm)"
                if msg.get("ms"):
                    w.ramp_sensor(cm, int(msg["ms"]))
                else:
                    w.set_sensor(cm)
            if "power" in msg:
                if msg["power"] not in ("usb", "battery"):
                    return "power is usb or battery"
                w.set_power(usb=msg["power"] == "usb")
            if "button" in msg:
                b = msg["button"]
                if b == "down":
                    w.arm_button(True)
                    w.set_button(1)
                elif b == "up":
                    w.set_button(0)
                    self._add(now + DISARM_LAG_MS, lambda: w.arm_button(False), keep=True)
                elif b in ("press", "long"):
                    w.arm_button(True)
                    self.press(w, now + 20, LONG_MS if b == "long" else int(msg.get("ms", PRESS_MS)))
                else:
                    return "button is down, up, press or long"
                self.actions.sort(key=lambda a: a[0])
        except (TypeError, ValueError) as e:
            return f"bad input: {e}"
        return None
