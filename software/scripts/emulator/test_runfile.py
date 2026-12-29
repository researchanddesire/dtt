"""Tests of the run file helpers: summary and verdict, credential scan, index, check.

    python3 -m unittest discover -s software/scripts/emulator -p 'test_*.py'
"""
import base64
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import runfile  # noqa: E402

PAGE = base64.b64encode(bytes(1024)).decode()


def packed(**over):
    """The smallest packed run: welcome page, calibrated, on the session page, one task."""
    d = {
        "motion": {"t": [], "x": [], "cur": [], "knob": []}, "frames": [[0, 0]], "uniq": [PAGE], "settings": [],
        "log": [],
        "events": [{"t": 2400, "msg": "welcome"}, {"t": 6100, "msg": "state play.loadSettings"},
                   {"t": 9000, "msg": "state play.calibration.min"}, {"t": 11000, "msg": "state play.calibration.max"},
                   {"t": 13500, "msg": "state play.details.session"}, {"t": 13500, "msg": "button released"}],
        "health": [[5000, 150000, 110000, None], [10000, 148000, 109000, None]],
        "enc": [[0, 0]], "button": [], "grid": [], "chapters": [["Welcome", 2400]],
        "tasks": [{"name": "radHil", "hwm": 3300, "stack": 5120}, {"name": "loopTask", "hwm": 2000, "stack": 8192}],
        "heap": [[1000, 147000, 108000], [2000, 146000, 107500]], "heap_total": 300000, "failures": [],
        "ram": [[250, 147500], [500, 145900], [13000, 146200], [14000, 146100]], "start": 0, "end": 20000,
        "sensor": {"t": [0], "cm": [22.0], "raw": [96]}, "vibrator": [], "led": [], "states": [], "inputs": [],
    }
    d["screen"] = {"w": 128, "h": 64, "format": "mono1", "uniq": d["uniq"], "frames": d["frames"]}
    d.update(over)
    if "uniq" in over:
        d["screen"] = dict(d["screen"], uniq=over["uniq"])
    return d


def run_of(d=None, result=None, scenario=None, facts=None):
    d = d or packed()
    scenario = scenario or {"id": "boot-home", "name": "Boot to the session page"}
    summary = runfile.summarize(d, facts or {"tasks_recorded": True, "boots": 1, "ram_low": 139000, "ready": True,
                                             "heartbeats": 3},
                                result if result is not None else {"finished": True, "outcome": "scenario finished"},
                                scenario)
    source = {"repo": "researchanddesire/dtt", "sha": "c3226e23a083" + "0" * 28, "ref": "staging", "dirty": False,
              "env": "staging-v2"}
    emulator = {"recorder": ["world", "stacks"], "icount": "shift=3,align=off,sleep=off"}
    return runfile.envelope(d, source, scenario, json.dumps(scenario), emulator, "recorded", summary)


class Summary(unittest.TestCase):
    def test_a_finished_run_without_findings_passes(self):
        run = run_of()
        s = run["summary"]
        self.assertEqual((run["product"], run["variant"]), ("dtt", "v2"))
        self.assertEqual(s["verdict"], "pass")
        self.assertEqual(s["ram_free_min"], 139000)         # the low-water mark, not the lowest 4 Hz sample
        self.assertEqual(s["ram_free_min_after_boot"], 146100)
        self.assertEqual(s["ram_largest_min"], 107500)      # from the heap walk
        self.assertEqual(s["stack_peaks"]["radHil"], [3300, 5120])
        self.assertEqual((s["failed_allocs"], s["panics"], s["restarts"]), (0, 0, 0))
        self.assertEqual(s["milestones"], ["welcome", "state play.loadSettings", "state play.calibration.min",
                                           "state play.calibration.max", "state play.details.session"])
        self.assertEqual((s["homing"], s["endstop_contacts"]), ("none", 0))     # OSSM's keys stay, empty

    def test_an_unfinished_run_is_incomplete_not_failed(self):
        s = run_of(result={"finished": False, "outcome": "gave up", "phase": "step 2/5"})["summary"]
        self.assertEqual(s["verdict"], "incomplete")
        self.assertTrue(any("did not reach its end" in n for n in s["notes"]))

    def test_a_panic_a_restart_and_a_failed_allocation_fail(self):
        s = run_of(result={"finished": False, "panic": True, "panic_bt": ["abort"]})["summary"]
        self.assertEqual((s["verdict"], s["panics"]), ("fail", 1))
        self.assertEqual(run_of(facts={"tasks_recorded": True, "boots": 2})["summary"]["verdict"], "fail")
        s = run_of(packed(failures=[{"t": 9000, "task": "wifi", "size": 4096}]))["summary"]
        self.assertEqual((s["verdict"], s["failed_allocs"]), ("fail", 1))

    def test_a_restart_a_scenario_asks_for_passes_and_a_missing_one_fails(self):
        wants = {"id": "x", "name": "X", "expect": {"restarts": 1}}
        restarted = {"finished": True, "outcome": "firmware restarted", "restarts": 1}
        self.assertEqual(run_of(scenario=wants, result=restarted)["summary"]["verdict"], "pass")
        s = run_of(scenario=wants)["summary"]
        self.assertEqual(s["verdict"], "fail")
        self.assertIn("the firmware restarted 0 time(s), the scenario expects 1", s["notes"])

    def test_what_the_firmware_prints_when_it_dies_fails_a_finished_run(self):
        for kind in ("panic", "assert", "watchdog", "brownout", "heap corruption", "log allocation"):
            with self.subTest(kind=kind):
                facts = {"tasks_recorded": True, "boots": 1, "serial_findings": {kind: 1, "panic" if kind != "panic" else "assert": 0}}
                s = run_of(facts=facts)["summary"]
                self.assertEqual(s["verdict"], "fail")
                self.assertTrue(any(kind in n for n in s["notes"]))

    def test_expectations_are_checked(self):
        tight = {"id": "x", "name": "X", "expect": {"ram_free_min_at_least": 140000, "stack_peak_pct_at_most": 90}}
        s = run_of(scenario=tight)["summary"]
        self.assertEqual(s["verdict"], "fail")
        self.assertTrue(any("ram_free_min is 139000" in n for n in s["notes"]))
        loose = {"id": "x", "name": "X", "expect": {"ram_free_min_at_least": 138000, "stack_peak_pct_at_most": 90,
                                                   "ram_free_min_after_boot_at_least": 146000, "ready": True,
                                                   "milestones": ["welcome", "state play.details.session"]}}
        self.assertEqual(run_of(scenario=loose)["summary"]["verdict"], "pass")
        self.assertEqual(run_of(facts={"tasks_recorded": True, "boots": 1, "ram_low": 137000, "ready": True},
                                scenario=loose)["summary"]["verdict"], "fail")

    def test_a_milestone_that_was_not_reached_fails(self):
        wants = {"id": "x", "name": "X", "expect": {"milestones": ["welcome", "state play.final"]}}
        s = run_of(scenario=wants)["summary"]
        self.assertEqual(s["verdict"], "fail")
        self.assertIn("milestones not reached: state play.final", s["notes"])

    def test_a_milestone_that_came_too_early_fails(self):
        for name, ms, verdict in (("state play.loadSettings", 6000, "pass"), ("state play.loadSettings", 7000, "fail"),
                                  ("training started", 7000, "pass")):       # never reached: not too early
            with self.subTest(name=name, ms=ms):
                wants = {"id": "x", "name": "X", "expect": {"not_before": {name: ms}}}
                self.assertEqual(run_of(scenario=wants)["summary"]["verdict"], verdict)

    def test_ready_is_expected_from_the_heartbeat(self):
        wants = {"id": "x", "name": "X", "expect": {"ready": True}}
        s = run_of(scenario=wants, facts={"tasks_recorded": True, "boots": 1, "ready": False})["summary"]
        self.assertEqual(s["verdict"], "fail")

    def test_without_the_task_recorder_stacks_and_failures_are_unknown(self):
        s = run_of(packed(tasks=[], heap=[]), facts={"tasks_recorded": False, "boots": 1})["summary"]
        self.assertIsNone(s["failed_allocs"])
        self.assertIsNone(s["stack_peaks"])
        self.assertEqual(s["ram_largest_min"], 109000)      # falls back to the firmware's RAD_DIAG lines
        self.assertEqual(s["verdict"], "pass")


def soak(frees, at="state play.details.session", gap=60000):
    """A packed run that visits `at` once per figure in `frees`: free RAM dips while a session
    plays and is at the figure from one second after the visit."""
    events, ram = [{"t": 2400, "msg": "welcome"}], [[250, 147500]]
    for i, free in enumerate(frees):
        t = 10000 + i * gap
        events.append({"t": t, "msg": at})
        ram += [[t - 250, free - 9000], [t, free - 400]]                 # still drawing: not counted
        ram += [[t + 1000 + k * 250, free + (0, 48, -48, 0)[k]] for k in range(4)]
        ram += [[t + 30000, free - 12000]]
    return packed(events=events, ram=ram, end=10000 + len(frees) * gap)


class Drift(unittest.TestCase):
    SOAK = {"id": "session-soak", "name": "Sessions in a row", "drift": {"at": "state play.details.session"},
            "expect": {"ram_free_drift_at_most": 1024}}

    def test_free_ram_is_read_a_second_after_each_visit(self):
        s = run_of(soak([111400, 108600, 108500, 108100]), scenario=self.SOAK)["summary"]
        self.assertEqual(s["ram_free_marks"], [[10000, 111400], [70000, 108600], [130000, 108500], [190000, 108100]])
        self.assertEqual(s["ram_free_drift"], 500)           # from the second visit: the first warms up
        self.assertEqual(s["verdict"], "pass")

    def test_ram_that_does_not_come_back_fails(self):
        s = run_of(soak([111400, 108600, 106500, 104400]), scenario=self.SOAK)["summary"]
        self.assertEqual((s["ram_free_drift"], s["verdict"]), (4200, "fail"))
        self.assertTrue(any("ram_free_drift is 4200" in n for n in s["notes"]))

    def test_ram_that_grows_back_is_a_negative_drift(self):
        s = run_of(soak([111400, 108600, 108900]), scenario=self.SOAK)["summary"]
        self.assertEqual((s["ram_free_drift"], s["verdict"]), (-300, "pass"))

    def test_the_visits_to_leave_out_and_the_wait_are_the_scenarios(self):
        every = dict(self.SOAK, drift={"at": "state play.details.session", "skip": 0, "settle_ms": 0})
        s = run_of(soak([111400, 108600, 108500]), scenario=every)["summary"]
        self.assertEqual([m[1] for m in s["ram_free_marks"]], [111000, 108200, 108100])    # at the visit itself
        self.assertEqual(s["ram_free_drift"], 2900)

    def test_too_few_visits_give_no_drift_and_a_note(self):
        s = run_of(soak([111400, 108600]), scenario=self.SOAK)["summary"]
        self.assertIsNone(s["ram_free_drift"])
        self.assertEqual(len(s["ram_free_marks"]), 2)
        self.assertTrue(any("drift" in n and "3 are needed" in n for n in s["notes"]))

    def test_without_a_drift_section_nothing_is_measured(self):
        s = run_of(soak([111400, 108600, 108500]))["summary"]
        self.assertIsNone(s["ram_free_marks"])
        self.assertIsNone(s["ram_free_drift"])

    def test_free_ram_at_the_end_is_the_last_second(self):
        d = packed(ram=[[250, 147500], [500, 145900], [13000, 146200], [18000, 90100], [18250, 90300],
                        [18500, 90200], [18750, 90200], [19000, 90250]])
        wants = {"id": "x", "name": "X", "expect": {"ram_free_end_at_least": 95000}}
        s = run_of(d, scenario=wants)["summary"]
        self.assertEqual(s["ram_free_end"], 90200)            # the median of its five samples
        self.assertEqual(s["verdict"], "fail")
        self.assertIsNone(run_of(packed(ram=[]))["summary"]["ram_free_end"])

    def test_what_ended_tasks_left_is_known_with_the_heap_recorder_only(self):
        facts = {"tasks_recorded": True, "boots": 1, "left_behind": 3432}
        self.assertEqual(run_of(facts=facts)["summary"]["ram_left_by_ended_tasks"], 3432)
        self.assertIsNone(run_of()["summary"]["ram_left_by_ended_tasks"])

    def test_the_job_summary_and_the_comparison_show_the_drift(self):
        a = run_of(soak([111400, 108600, 106500, 104400]), scenario=self.SOAK)
        b = run_of(soak([111400, 108600, 108500, 108100]), scenario=self.SOAK)
        text = runfile.compare_markdown(a, b, "staging", "branch").replace(",", "")
        self.assertIn("| Free RAM that did not come back (B) | 4200 | 500 | -3700 |", text)
        entries = [runfile.index_entry(b, "session-soak.radrun.json.gz")]
        base = [runfile.index_entry(a, "session-soak.radrun.json.gz")]
        text = runfile.summary_markdown(entries, base).replace(",", "")
        self.assertIn("free RAM at each of its 4 visits was 111400 108600 108500 108100 B", text)
        self.assertIn("500 (-3700) B did not come back", text)


class Files(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.platformio = os.path.join(self.dir.name, "platformio.ini")
        with open(self.platformio, "w") as f:
            f.write("[env]\nbuild_flags =\n    -D WIFI_SSID=\\\"bench-net\\\"\n    -D RAD_PUBLIC_KEY=\\\"benchbench\\\"\n")
        self.needles = runfile.secret_needles(self.dir.name)

    def write(self, run, name="boot-home.radrun.json"):
        path = os.path.join(self.dir.name, name)
        runfile.write_run(run, path)
        return path

    def test_a_good_run_file_checks_clean_plain_and_gzipped(self):
        for name in ("a.radrun.json", "a.radrun.json.gz"):
            problems, _, facts = runfile.check_file(self.write(run_of(), name), self.needles)
            self.assertEqual(problems, [])
            self.assertEqual(facts["secrets"], {"WIFI_SSID": 0, "RAD_PUBLIC_KEY": 0})
        self.assertEqual(runfile.read_run(os.path.join(self.dir.name, "a.radrun.json.gz"))["schema"], "rad-run/1")

    def test_credentials_are_found_and_scrubbed(self):
        self.assertEqual(self.needles, {"WIFI_SSID": {"bench-net"}, "RAD_PUBLIC_KEY": {"benchbench"}})
        run = run_of(packed(log=[[900, "I", "mqtt", "join bench-net with benchbench"]]))
        problems, _, _ = runfile.check_file(self.write(run), self.needles)
        self.assertEqual(len(problems), 2)
        self.assertFalse(any("bench-" in p for p in problems))          # counted, never shown
        clean, replaced = runfile.scrub(run, self.needles)
        self.assertEqual(replaced, 2)
        self.assertEqual(runfile.check_file(self.write(clean), self.needles)[0], [])

    def test_a_build_from_another_checkout_is_scanned_for_that_checkouts_credentials(self):
        import dtt_emu
        # the firmware that was built: a checkout of another commit, with other credentials
        other = os.path.join(self.dir.name, "firmware-source")
        os.makedirs(os.path.join(other, "software", "firmware"))
        with open(os.path.join(other, "software", "firmware", "platformio.ini"), "w") as f:
            f.write("[env]\nbuild_flags =\n    -D WIFI_SSID=\\\"older-net\\\"\n")
        folders = dtt_emu.firmware_dirs_of({"sha": "0" * 40, "source_dir": other})
        self.assertEqual(folders[0], os.path.join(other, "software", "firmware"))
        needles = dtt_emu.needles_of(folders + [self.dir.name])
        self.assertEqual(needles["WIFI_SSID"] >= {"older-net", "bench-net"}, True)
        run = run_of(packed(log=[[900, "I", "wifi", "join older-net"]]))
        self.assertEqual(len(runfile.check_file(self.write(run), needles)[0]), 1)
        self.assertEqual(runfile.check_file(self.write(run), self.needles)[0], [])   # this checkout's alone miss it

    def test_keys_elf_data_and_bad_frames_are_refused(self):
        self.assertTrue(runfile.check_file(self.write(dict(run_of(), product="ossm")), self.needles)[0])
        key = "-----BEGIN " + "PRIVATE KEY-----"
        for d in (packed(log=[[1, "I", "x", key]]), packed(uniq=["AAAA"])):
            self.assertTrue(runfile.check_file(self.write(run_of(d)), self.needles)[0])
        run = run_of()
        del run["summary"]["verdict"]
        self.assertTrue(runfile.check_file(self.write(run), self.needles)[0])

    def test_the_index_names_each_run_once(self):
        self.write(run_of(), "boot-home.radrun.json")
        self.write(run_of(), "boot-home.radrun.json.gz")
        other = run_of(scenario={"id": "training-session", "name": "Training session"})
        self.write(other, "training-session.radrun.json.gz")
        index = runfile.write_index(self.dir.name)
        self.assertEqual(index["schema"], "rad-run-index/1")
        self.assertEqual([r["id"] for r in index["runs"]], ["c3226e2-boot-home", "c3226e2-training-session"])
        self.assertEqual(index["first"], "c3226e2-boot-home")
        self.assertEqual(index["runs"][0]["summary"]["verdict"], "pass")

    def test_compare_shows_the_difference(self):
        a, b = run_of(), run_of(packed(ram=[[250, 147500], [500, 145900], [13000, 145200]]))
        text = runfile.compare_markdown(a, b, "staging", "branch").replace(",", "")
        self.assertIn("staging", text)
        self.assertIn("| Free RAM lowest after the welcome page (B) | 146100 | 145200 | -900 |", text)
        self.assertIn("| Free RAM lowest (B) | 139000 | 139000 | 0 |", text)


if __name__ == "__main__":
    unittest.main()
