"""The scenario engine against a fake world (no QEMU, no GDB).

Run: python -m unittest discover -s software/scripts/emulator -p 'test_*.py'
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "gdbside"))

import scenario  # noqa: E402


class FakeWorld:
    def __init__(self):
        self.now = 0
        self.button = 0
        self.sensor = None         # the last sensor order: ("hold", cm) | ("ramp", cm, ms) | ("strokes", ...)
        self.usb = True
        self.battery = None
        self.log = []              # (t, kind, what)
        self.ended = False
        self.outcome = None

    def tick(self):
        return self.now

    def emit(self, kind, t, **kw):
        self.log.append((t, kind, kw))

    def event(self, msg, **kw):
        self.log.append((self.now, "e", msg))

    def chapter(self, name):
        self.log.append((self.now, "c", name))

    def end(self, outcome):
        if not self.ended:
            self.ended, self.outcome = True, outcome

    def set_button(self, level):
        self.button = level
        self.log.append((self.now, "b", level))

    def arm_button(self, on):
        pass

    def set_sensor(self, cm):
        self.sensor = ("hold", float(cm))
        self.log.append((self.now, "s", self.sensor))

    def ramp_sensor(self, cm, ms):
        self.sensor = ("ramp", float(cm), int(ms))
        self.log.append((self.now, "s", self.sensor))

    def stroke_sensor(self, count, tip_cm, deep_cm, period_ms, in_ms=None, hold_ms=None, out_ms=None):
        self.sensor = ("strokes", count, tip_cm, deep_cm, period_ms, in_ms, hold_ms, out_ms)
        self.log.append((self.now, "s", self.sensor))

    def wifi_save(self, joins):
        self.log.append((self.now, "w", joins))

    def set_power(self, usb=None, battery_v=None):
        if usb is not None:
            self.usb = usb
        if battery_v is not None:
            self.battery = battery_v

    def menu_option(self):
        return "page"

    def events(self):
        return [(t, what) for t, kind, what in self.log if kind == "e"]

    def presses(self):
        return [(t, what) for t, kind, what in self.log if kind == "b"]


def load(name):
    with open(os.path.join(HERE, "scenarios", f"{name}.scenario.json")) as f:
        return scenario.validate(json.load(f))


def play(player, world, milestones, until, tick_ms=50):
    """Advance the fake world; milestones is {time: label or [labels]}."""
    while world.now <= until and not world.ended:
        labels = milestones.get(world.now, [])
        for label in [labels] if isinstance(labels, str) else labels:
            player.milestone(world, label)
        player.step(world, world.now)
        world.now += tick_ms
    return world


# The pages as a healthy boot reaches them (firmware ms).
BOOT = {1000: "welcome", 4500: "state play.loadSettings", 7000: "state play.calibration.min",
        9000: "state play.calibration.max", 11500: "state play.details.session"}


class BuiltInScenarios(unittest.TestCase):
    def test_every_scenario_file_is_valid(self):
        names = [f for f in os.listdir(os.path.join(HERE, "scenarios")) if f.endswith(".scenario.json")]
        self.assertGreaterEqual(len(names), 2)
        for name in names:
            with self.subTest(name=name):
                sc = load(name[:-len(".scenario.json")])
                self.assertEqual(name, f"{sc['id']}.scenario.json")
                self.assertIn("milestones", sc["expect"])

    def test_boot_home_calibrates_and_rests_on_the_session_page(self):
        w = FakeWorld()
        p = scenario.Player(load("boot-home"))
        play(p, w, BOOT, 60000)
        self.assertTrue(p.finished)
        self.assertEqual(w.outcome, "scenario finished")
        self.assertEqual(w.now - 50, 18500)                     # seven seconds on the session page
        # one press per page, each 150 ms long
        self.assertEqual(w.presses(), [(4000, 1), (4150, 0), (6500, 1), (6650, 0), (8500, 1), (8650, 0),
                                       (11000, 1), (11150, 0)])
        moves = [(t, what) for t, kind, what in w.log if kind == "s"]
        self.assertEqual(moves, [(4800, ("hold", 16.0)), (9300, ("ramp", 4.0, 800)), (11800, ("ramp", 16.0, 800))])
        self.assertNotIn(scenario.RETRY_LABEL, [what for _, what in w.events()])
        self.assertEqual([name for _, kind, name in w.log if kind == "c"],
                         ["Welcome", "Offline session", "Calibration", "Session page"])

    def test_wifi_setup_tries_a_wrong_password_then_the_right_one(self):
        w = FakeWorld()
        p = scenario.Player(load("wifi-setup"))
        # two logins with the wrong password, 1.5 s after it was saved and a second apart
        play(p, w, {1000: "welcome", 5500: "state wifiSettings", 18000: "wifi refused", 27000: "wifi joined",
                    28500: "restart"}, 60000)
        self.assertTrue(p.finished)
        self.assertEqual(w.presses(), [(4000, 1), (5300, 0)])
        self.assertEqual([(t, what) for t, kind, what in w.log if kind == "w"], [(10500, False), (23000, True)])

    def test_wifi_setup_does_not_wait_forever_for_the_restart(self):
        w = FakeWorld()
        p = scenario.Player(load("wifi-setup"))
        play(p, w, {1000: "welcome", 5500: "state wifiSettings", 18000: "wifi refused", 27000: "wifi joined"}, 60000)
        self.assertFalse(p.finished)
        self.assertEqual(w.outcome, "gave up")
        self.assertIn((42050, "gave up waiting for restart"), w.events())

    def test_training_session_follows_the_pages_to_the_final_one(self):
        w = FakeWorld()
        p = scenario.Player(load("training-session"))
        marks = dict(BOOT)
        marks.update({15400: "state play", 19500: ["training started", "state play.idle"],
                      60000: ["training stopped", "result", "state play.grade"], 64600: "state play.final"})
        play(p, w, marks, 150000)
        self.assertTrue(p.finished)
        self.assertEqual(w.now - 50, 68600)
        self.assertIn((14000, 1), w.presses())                  # the long press that starts play
        self.assertIn((15300, 0), w.presses())
        strokes = [(t, what) for t, kind, what in w.log if kind == "s" and what[0] == "strokes"]
        self.assertEqual(strokes, [(20000, ("strokes", 7, 14.5, 5, 7500, 4750, 800, 1000))])
        self.assertEqual(w.presses()[-2:], [(64000, 1), (64150, 0)])
        self.assertEqual(w.sensor, ("hold", 14.5))

    def test_a_click_that_is_not_taken_is_repeated_then_given_up(self):
        w = FakeWorld()
        p = scenario.Player(load("boot-home"))
        play(p, w, {1000: "welcome"}, 60000)
        again = [t for t, what in w.events() if what == scenario.RETRY_LABEL]
        # first click at 4000; a retry is decided every 3 s and pressed 200 ms later
        self.assertEqual(again, [7200, 10200, 13200, 16200])
        self.assertEqual(w.outcome, "gave up")
        self.assertFalse(p.finished)
        self.assertEqual(w.button, 0)

    def test_a_retried_click_that_works_carries_on(self):
        w = FakeWorld()
        p = scenario.Player(load("boot-home"))
        marks = {1000: "welcome", 7700: "state play.loadSettings", 10200: "state play.calibration.min",
                 12200: "state play.calibration.max", 14700: "state play.details.session"}
        play(p, w, marks, 60000)
        self.assertTrue(p.finished)
        self.assertEqual(len([1 for _, what in w.events() if what == scenario.RETRY_LABEL]), 1)

    def test_a_session_that_never_starts_gives_up(self):
        w = FakeWorld()
        p = scenario.Player(load("training-session"))
        play(p, w, BOOT, 150000)
        self.assertFalse(p.finished)
        self.assertEqual(w.outcome, "gave up")
        self.assertIn("gave up waiting for training started", [what for _, what in w.events()])

    def test_health_heartbeats_are_recorded_not_logged_as_events(self):
        w = FakeWorld()
        p = scenario.Player(load("boot-home"))
        play(p, w, {500: "_health", 1000: "welcome"}, 1200)
        self.assertEqual([t for t, kind, _ in w.log if kind == "h"], [500])
        self.assertNotIn("_health", [what for _, what in w.events()])


class Validation(unittest.TestCase):
    def base(self, **kw):
        sc = {"schema": "rad-scenario/1", "id": "x", "name": "X", "steps": []}
        sc.update(kw)
        return sc

    def test_rejects_what_the_engine_would_not_play(self):
        bad = [
            self.base(schema="rad-scenario/2"),
            self.base(id="has space"),
            self.base(steps=[{"after": "no such milestone"}]),
            self.base(steps=[{"after": "state "}]),
            self.base(steps=[{"after": "welcome", "do": [{"press": 150}]}]),
            self.base(steps=[{"after": "welcome", "do": [{"at": 0, "typo": 1}]}]),
            self.base(steps=[{"after": "welcome", "do": [{"at": 0, "sensor": "near"}]}]),
            self.base(steps=[{"after": "welcome", "do": [{"at": 0, "sensor_ramp": {"to": 4}}]}]),
            self.base(steps=[{"after": "welcome", "do": [{"at": 0, "strokes": {"count": 5}}]}]),
            self.base(steps=[{"after": "welcome", "do": [{"at": 0, "power": "mains"}]}]),
            self.base(steps=[{"after": "welcome", "do": [{"at": 0, "retry_until": "welcome"}]}]),
            self.base(steps=[{"after": "welcome", "do": [{"at": 0, "press": 100, "times": 4}]}]),
            self.base(limits={"firmware_ms": 0}),
            self.base(expect={"not_before": {"nowhere": 1000}}),
            self.base(expect={"not_before": ["welcome"]}),
        ]
        for sc in bad:
            with self.subTest(sc=sc):
                with self.assertRaises(scenario.ScenarioError):
                    scenario.validate(sc)

    def test_a_stored_session_has_1_to_100_segments(self):
        ok = self.base(boot={"primed": True, "stored_session": {"segments": 100}})
        self.assertIs(scenario.validate(ok), ok)
        for bad in ({"segments": 0}, {"segments": 101}, {"segments": 2.5}, {"segments": True}, {}, 3,
                    {"segments": 3, "name": "x"}, {"segments": 3, "hands_free": 1}, {"hands_free": True}):
            with self.subTest(bad=bad), self.assertRaises(scenario.ScenarioError):
                scenario.validate(self.base(boot={"stored_session": bad}))
        with self.assertRaises(scenario.ScenarioError):
            scenario.validate(self.base(boot={"primed": True, "flash": "other.bin"}))

    def test_drift_names_a_milestone(self):
        ok = self.base(drift={"at": "state play.details.session", "settle_ms": 1500, "skip": 2})
        self.assertIs(scenario.validate(ok), ok)
        self.assertIs(scenario.validate(self.base(drift={"at": "result"}))["drift"]["at"], "result")
        for bad in ({}, {"at": "nowhere"}, {"at": "result", "skip": -1}, {"at": "result", "skip": 1.5},
                    {"at": "result", "settle_ms": -5}, {"at": "result", "every": 2}, "result"):
            with self.subTest(bad=bad), self.assertRaises(scenario.ScenarioError):
                scenario.validate(self.base(drift=bad))

    def test_any_state_of_the_state_machine_is_a_milestone(self):
        sc = self.base(steps=[{"after": "state play.threeStrikes", "do": [{"at": 0, "end": True}]}])
        scenario.validate(sc)

    def test_a_scenario_may_add_its_own_milestone(self):
        sc = self.base(milestones=[{"symbol": "drawError", "label": "error page"}],
                       steps=[{"after": "error page", "do": [{"at": 0, "end": True}]}])
        p = scenario.Player(scenario.validate(sc))
        self.assertIn(("drawError", "error page"), p.milestones)


class LiveInput(unittest.TestCase):
    def test_inputs_reach_the_world(self):
        w = FakeWorld()
        p = scenario.Player()
        self.assertIsNone(p.live_input(w, 0, {"type": "input", "sensor": 8}))
        self.assertEqual(w.sensor, ("hold", 8.0))
        self.assertIsNone(p.live_input(w, 0, {"type": "input", "sensor": 4, "ms": 500}))
        self.assertEqual(w.sensor, ("ramp", 4.0, 500))
        self.assertIsNone(p.live_input(w, 0, {"type": "input", "power": "battery"}))
        self.assertFalse(w.usb)
        self.assertIsNone(p.live_input(w, 0, {"type": "input", "button": "press"}))
        play(p, w, {}, 1000, tick_ms=10)
        self.assertEqual(w.presses(), [(20, 1), (170, 0)])
        self.assertIsNone(p.live_input(w, w.now, {"type": "input", "button": "long"}))
        play(p, w, {}, 3000, tick_ms=10)
        self.assertEqual(w.presses()[-2:], [(1030, 1), (2330, 0)])
        self.assertIsNone(p.live_input(w, w.now, {"type": "input", "button": "down"}))
        self.assertEqual(w.button, 1)
        self.assertIsNone(p.live_input(w, w.now, {"type": "input", "button": "up"}))
        self.assertEqual(w.button, 0)

    def test_bad_input_is_refused_not_applied(self):
        w = FakeWorld()
        p = scenario.Player()
        self.assertIsNotNone(p.live_input(w, 0, {"type": "input", "sensor": 500}))
        self.assertIsNotNone(p.live_input(w, 0, {"type": "input", "sensor": "near"}))
        self.assertIsNotNone(p.live_input(w, 0, {"type": "input", "button": "smash"}))
        self.assertIsNotNone(p.live_input(w, 0, {"type": "input", "power": "mains"}))
        self.assertEqual((w.sensor, w.button, w.usb), (None, 0, True))


if __name__ == "__main__":
    unittest.main()
