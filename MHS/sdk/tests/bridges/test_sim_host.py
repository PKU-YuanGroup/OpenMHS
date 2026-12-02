"""The isolated simulator host (isolated_process_v1): real child processes running a synthetic environment.

Every case starts a child process with :mod:`tests.bridges.sim_host_fixture`; nothing here runs ROS, Gazebo or any
other simulator.
"""
from __future__ import annotations

import ast
import base64
import copy
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from mhs import canonical, signals
from mhs.bridge import sim_host
from mhs.bridge.gymnasium import GymnasiumBridge
from mhs.bridge.sim_host import (ChildCallError, HostAfterEffect, HostBusy, HostFenced, HostTimeout,
                                 HostUnavailable, ProcessHost, ProcessProfile, ProcessProfileError)
from mhs.client import MHSClient
from mhs.driver import GymnasiumDriver, build_server, close_server
from mhs.schema import validate
from tests.bridges.sim_host_fixture import ArrayWorld, PromptCameraWorld, SurrogateTextActionWorld, TextWorld

HERE = Path(__file__).resolve().parent
STEP, RESET = "cap.world.step.v1", "cap.world.reset.v1"
PROFILE = {
    "mode": "isolated_process_v1", "reset_kwargs": ["seed", "options"],
    "start_timeout_s": 20.0, "step_timeout_s": 2.0, "reset_timeout_s": 2.0, "close_timeout_s": 3.0,
    "stop": "conn.pause", "readback": {"path": "conn.properties", "field": "paused", "equals": True},
    "stop_timeout_s": 1.0, "settle_timeout_s": 2.0, "source_refs": ["synthetic.py:1"],
}
ARRAY_PROFILE = {**PROFILE, "step_timeout_s": 20.0, "reset_timeout_s": 20.0}
NUMPY = importlib.util.find_spec("numpy") is not None


def host(test, entry=".sim_host_fixture:make", profile=None, start=True, **options):
    created = ProcessHost(package_dir=HERE, entry=entry, options=options, profile=copy.deepcopy(profile or PROFILE),
                          label="test")
    test.addCleanup(created.close)
    if start:
        created.start()
    return created


def code(exc):
    return getattr(exc, "code", None)


def wait_for(predicate, timeout_s=5.0):
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


def _nested_list(levels):
    value = []
    for _ in range(levels):
        value = [value]
    return value


class ProfileTests(unittest.TestCase):
    def test_a_valid_profile_and_its_notes(self):
        profile = ProcessProfile.resolve(PROFILE)
        self.assertEqual((profile.stop, profile.readback_path, profile.readback_field), ("conn.pause",
                                                                                         "conn.properties", "paused"))
        self.assertTrue(profile.confirms(True))
        for value in (1, "True", None, [True], 1.0):
            self.assertFalse(profile.confirms(value), value)
        notes = " ".join(profile.notes())
        for text in ("isolated_process_v1", "conn.pause", "conn.properties().paused", "unreached"):
            self.assertIn(text, notes)

    def test_refused_declarations(self):
        bad = [
            {**PROFILE, "mode": "isolated_process"}, {**PROFILE, "extra": 1}, {**PROFILE, "reset_kwargs": ["render"]},
            {**PROFILE, "reset_kwargs": ["seed", "seed"]}, {**PROFILE, "step_timeout_s": 0},
            {**PROFILE, "step_timeout_s": True}, {**PROFILE, "close_timeout_s": float("inf")},
            {**PROFILE, "start_timeout_s": 0.01}, {**PROFILE, "stop": "conn.pause()"}, {**PROFILE, "stop": "_conn.x"},
            {**PROFILE, "stop": ""}, {**PROFILE, "readback": {"path": "conn.properties"}},
            {**PROFILE, "readback": {"path": "conn.properties", "equals": True, "other": 1}},
            {**PROFILE, "readback": {"path": "conn.pause", "equals": True}},
            {**PROFILE, "readback": {"path": "conn.properties", "field": "success", "equals": True}},
            {**PROFILE, "readback": {"path": "conn.properties", "field": "status_message", "equals": "ok"}},
            {**PROFILE, "readback": {"path": "conn.status", "equals": True}},
            {**PROFILE, "readback": {"path": "conn.properties", "field": "paused", "equals": 1.0}},
            {**PROFILE, "readback": {"path": "conn.properties", "field": "paused", "equals": None}},
            {**PROFILE, "readback": {"path": "conn.properties", "field": "paused", "equals": [True]}},
            {**PROFILE, "source_refs": "x.py:1"},
            {key: value for key, value in PROFILE.items() if key != "settle_timeout_s"},
            {key: value for key, value in PROFILE.items() if key != "stop"},
        ]
        for config in bad:
            with self.assertRaises(ProcessProfileError, msg=config):
                ProcessProfile.resolve(config)

    def test_reset_defaults_accept_json_values(self):
        defaults = {"shape_keys": ["cube"], "hand_orientation": {"yaw": 0.5, "axis": [1, True, None]}}
        profile = ProcessProfile.resolve({**PROFILE, "reset_defaults": defaults})
        self.assertEqual(profile.descriptor()["reset_defaults"], defaults)
        self.assertNotIn("reset_defaults", ProcessProfile.resolve(PROFILE).descriptor())

    def test_observation_space_accepts_from_reset(self):
        profile = ProcessProfile.resolve({**PROFILE, "observation_space": "from_reset"})
        self.assertEqual(profile.descriptor()["observation_space"], "from_reset")
        self.assertNotIn("observation_space", ProcessProfile.resolve(PROFILE).descriptor())

    def test_other_observation_space_declarations_are_refused(self):
        for value in (None, True, "reset", ["from_reset"]):
            with self.subTest(value=value), self.assertRaisesRegex(ProcessProfileError, "observation_space.*from_reset"):
                ProcessProfile.resolve({**PROFILE, "observation_space": value})

    def test_invalid_reset_defaults_are_refused_during_profile_validation(self):
        cyclic = []
        cyclic.append(cyclic)
        cases = (
            (PROFILE, None, "must be a mapping"),
            (PROFILE, {"shape-keys": []}, "identifier"),
            (PROFILE, {"class": []}, "identifier"),
            (PROFILE, {1: []}, "identifier"),
            ({**PROFILE, "reset_kwargs": []}, {"seed": 3}, "reserved"),
            ({**PROFILE, "reset_kwargs": []}, {"options": {}}, "reserved"),
            (PROFILE, {"seed": 3}, "overlap.*reset_kwargs"),
            (PROFILE, {"shape_keys": [object()]}, "JSON"),
            (PROFILE, {"shape_keys": ("cube",)}, "JSON"),
            (PROFILE, {"hand_orientation": {1: 1}}, "JSON"),
            (PROFILE, {"hand_orientation": float("nan")}, "JSON"),
            (PROFILE, {"shape_keys": cyclic}, "JSON"),
            (PROFILE, {f"arg_{index}": index for index in range(17)}, "16 keys"),
            (PROFILE, {"shape_keys": "x" * 4096}, "4096 bytes"),
            # Valid JSON nested beyond the limit is refused with its own message, not a recursion failure.
            (PROFILE, {"shape_keys": _nested_list(600)}, "deeper than 32"),
            # KELVIN SIGN: Python binds the keyword as the NFKC spelling "K", so the declared name would never bind.
            (PROFILE, {"\u212a": 22}, "NFKC"),
            # Lone surrogates re-pair on the JSON round trip and could merge two keys.
            (PROFILE, {"text": {"\ud83d\ude00": "first", "\U0001f600": "second"}}, "valid Unicode"),
            (PROFILE, {"text": "\ud83d"}, "valid Unicode"),
        )
        for config, defaults, message in cases:
            with self.subTest(defaults=defaults), self.assertRaisesRegex(ProcessProfileError, f"reset_defaults.*{message}"):
                ProcessProfile.resolve({**config, "reset_defaults": defaults})

    def test_the_entry_and_options_are_checked_before_any_process_starts(self):
        for entry in ("fixture:make", ".sim_host_fixture", "pkg.mod:make", ".a:b()"):
            with self.assertRaises(ProcessProfileError, msg=entry):
                ProcessHost(package_dir=HERE, entry=entry, profile=PROFILE)
        with self.assertRaises(ProcessProfileError):
            ProcessHost(package_dir=HERE, entry=".sim_host_fixture:make", options={"x": object()}, profile=PROFILE)
        with self.assertRaises(ProcessProfileError):
            ProcessHost(package_dir=HERE / "missing", entry=".sim_host_fixture:make", profile=PROFILE)

    def test_the_child_script_is_python_3_8_and_standard_library_only(self):
        source = sim_host.CHILD_SCRIPT.read_text(encoding="utf-8")
        tree = ast.parse(source, feature_version=(3, 8))
        imported = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)
                    for alias in node.names}
        imported |= {node.module.split(".")[0] for node in ast.walk(tree)
                     if isinstance(node, ast.ImportFrom) and node.module}
        self.assertNotIn("mhs", imported)
        self.assertLessEqual(imported, set(sys.stdlib_module_names))


class HostTests(unittest.TestCase):
    def test_start_spaces_reset_and_step(self):
        created = host(self)
        action, observation = created.action_space, created.observation_space
        self.assertEqual((type(action).__name__, action.low, action.high, action.shape), ("Box", [-1.0, -1.0],
                                                                                         [1.0, 1.0], (2,)))
        self.assertEqual(observation.low, [float("-inf")] * 3)
        obs, info = created.reset(seed=3)
        self.assertEqual((obs, info["seed"]), ([0.0, 0.0, 0.0], 3))
        self.assertEqual(info["mhs_modules"], [])        # the host process never imports the SDK
        self.assertFalse(info["sdk_bridge_dir_importable"])   # nor sees the SDK modules next to its script
        obs, reward, terminated, truncated, info = created.step([1.0, -1.0])
        self.assertEqual(obs, [0.1, -0.1, 1.0])
        self.assertEqual(info, {"steps": 1, "object": "<object>"})   # info is sent lossily, never fails the step
        self.assertEqual(created.describe()["state"], "ready")
        self.assertEqual(created.close(), "settled")
        self.assertEqual(created.state()["state"], "closed")

    def test_a_wrapped_environment_is_stopped_on_unwrapped(self):
        created = host(self, entry=".sim_host_fixture:make_wrapped")
        created.step([0.5, 0.5])
        self.assertEqual(created.stop(), {"world_active": False})
        self.assertIs(created.readback(), True)

    def test_a_constructor_that_raises_fails_the_start_and_leaves_no_process(self):
        created = host(self, start=False, construct="raise")
        with self.assertRaisesRegex(HostUnavailable, "could not be built in the simulator host.*ValueError"):
            created.start()
        self.assertEqual(created.state()["state"], "failed")
        self.assertIsNotNone(created._proc.poll())
        with self.assertRaises(HostUnavailable):
            created.step([0.0, 0.0])

    def test_a_constructor_that_exits_is_contained(self):
        created = host(self, start=False, construct="exit")
        with self.assertRaisesRegex(HostUnavailable, "SystemExit"):
            created.start()
        self.assertEqual(created.state()["state"], "failed")

    def test_a_constructor_that_does_not_return_is_terminated_at_its_bound(self):
        created = host(self, start=False, profile={**PROFILE, "start_timeout_s": 0.5}, construct="hang")
        started = time.monotonic()
        with self.assertRaisesRegex(HostUnavailable, "did not start"):
            created.start()
        self.assertLess(time.monotonic() - started, 10.0)
        self.assertTrue(wait_for(lambda: created._proc.poll() is not None))

    def test_a_step_that_exits_is_contained_and_only_close_is_accepted_afterwards(self):
        created = host(self, step="exit")
        created.reset()
        with self.assertRaises(ChildCallError) as caught:
            created.step([0.0, 0.0])
        self.assertTrue(caught.exception.exit_requested)
        self.assertEqual(created.state()["exit_requested"], "SystemExit(4)")
        with self.assertRaisesRegex(HostUnavailable, "only close"):
            created.step([0.0, 0.0])
        self.assertEqual(created.stop(), {"world_active": False})   # the safety path still answers
        self.assertTrue(created.readback())
        self.assertEqual(created.close(), "settled")

    def test_a_step_that_ends_the_process_is_an_unknown_outcome_and_a_dead_host(self):
        created = host(self, step="die")
        created.reset()
        with self.assertRaises(HostUnavailable) as caught:
            created.step([0.0, 0.0])
        self.assertTrue(caught.exception.sent)
        self.assertTrue(wait_for(lambda: created.state()["state"] == "dead"))
        self.assertEqual(created.state()["exit_code"], 9)
        with self.assertRaises(HostUnavailable):
            created.stop()
        self.assertTrue(created.close().startswith("unsettled: the simulator host exited (status 9)"))

    def test_a_step_past_its_bound_stays_owned_until_it_answers(self):
        created = host(self, profile={**PROFILE, "step_timeout_s": 0.2}, step_delay=0.8)
        created.reset()
        with self.assertRaises(HostTimeout) as caught:
            created.step([0.0, 0.0])
        self.assertTrue(caught.exception.sent)
        owned = created.world_owned()
        self.assertEqual((owned["op"], owned["abandoned"]), ("step", True))
        with self.assertRaises(HostBusy):
            created.step([0.0, 0.0])
        self.assertTrue(created.wait_world_idle(3.0))
        self.assertEqual([(item["op"], item["outcome"]) for item in created.late], [("step", "returned")])
        self.assertIsNone(created.world_owned())

    def test_the_stop_fences_both_sides_and_unfence_lifts_both(self):
        created = host(self)
        created.reset()
        self.assertEqual(created.stop(), {"world_active": False})
        with self.assertRaises(HostFenced) as endpoint_side:
            created.step([0.0, 0.0])
        self.assertEqual(endpoint_side.exception.where, "endpoint")
        created._fenced = False                       # white box: the child refuses on its own as well
        with self.assertRaises(HostFenced) as host_side:
            created.step([0.0, 0.0])
        self.assertEqual(host_side.exception.where, "host")
        created.stop()
        created.unfence()
        self.assertEqual(created.step([0.0, 0.0])[0][2], 1.0)
        self.assertEqual(created.ping()["fenced"], False)

    def test_the_stop_reports_a_world_call_that_was_running(self):
        created = host(self, step_delay=0.5)
        created.reset()
        worker = threading.Thread(target=lambda: created.step([0.0, 0.0]), daemon=True)
        worker.start()
        self.assertTrue(wait_for(lambda: created.ping().get("world_active") is True, 3.0))
        self.assertEqual(created.stop(), {"world_active": True})
        self.assertTrue(created.wait_world_idle(3.0))
        worker.join(3.0)

    def test_readback_fields_and_values(self):
        created = host(self, profile={**PROFILE, "readback": {"path": "conn.dictionary", "field": "nested.paused",
                                                              "equals": True}})
        created.stop()
        self.assertIs(created.readback(), True)
        vector = host(self, profile={**PROFILE, "readback": {"path": "conn.vector", "field": "paused",
                                                             "equals": True}})
        with self.assertRaisesRegex(ChildCallError, "not a scalar"):
            vector.readback()

    def test_output_of_the_environment_never_reaches_the_protocol(self):
        created = host(self, loud=True)
        created.reset()
        for _ in range(3):
            self.assertEqual(len(created.step([0.0, 0.0])), 5)

    def test_a_result_that_cannot_be_sent_has_taken_effect(self):
        created = host(self, step="bad_result")
        created.reset()
        with self.assertRaises(HostAfterEffect):
            created.step([0.0, 0.0])

    def test_close_of_a_host_that_does_not_close_terminates_it(self):
        created = host(self, profile={**PROFILE, "close_timeout_s": 0.3}, close="hang")
        started = time.monotonic()
        outcome = created.close()
        self.assertLess(time.monotonic() - started, 10.0)
        self.assertTrue(outcome.startswith("unsettled:"), outcome)
        self.assertIn("terminated", outcome)
        self.assertIsNotNone(created._proc.poll())

    def test_close_contains_the_exit_of_env_close(self):
        self.assertEqual(host(self, close="exit").close(), "settled")

    def test_close_stops_the_world_before_it_closes_the_environment(self):
        log = Path(tempfile.mkdtemp(prefix="mhs-sim-host-log-"))
        self.addCleanup(shutil.rmtree, log, True)
        created = host(self, log=str(log / "events"), unpause_at_end=True)
        created.reset()
        created.step([0.0, 0.0])
        self.assertEqual(created.close(), "settled")
        self.assertEqual((log / "events").read_text().split()[-3:], ["pause", "readback", "close"])

    def test_close_without_a_confirmed_stop_is_unsettled(self):
        created = host(self, ignore_stop=True, unpause_at_end=True)
        created.reset()
        created.step([0.0, 0.0])
        outcome = created.close()
        self.assertTrue(outcome.startswith("unsettled:"), outcome)
        self.assertIn("not the stopped value", outcome)

    def test_the_host_output_never_reaches_the_endpoint_streams(self):
        script = ("import sys\n"
                  "from mhs.bridge.sim_host import ProcessHost\n"
                  f"host = ProcessHost(package_dir={str(HERE)!r}, entry='.sim_host_fixture:make', "
                  "options={'loud': True}, profile=" + repr(PROFILE) + ")\n"
                  "host.start(); host.reset(); host.step([0.0, 0.0]); host.close()\n"
                  "sys.stdout.write('DONE\\n')\n")
        done = subprocess.run([sys.executable, "-c", script], capture_output=True, timeout=60,
                              env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        self.assertEqual(done.stdout, b"DONE\n")
        self.assertNotIn(b"yyyy", done.stderr)

    def test_an_orphaned_host_stops_and_closes_the_environment_then_exits(self):
        log = Path(tempfile.mkdtemp(prefix="mhs-sim-host-log-"))
        self.addCleanup(shutil.rmtree, log, True)
        created = host(self, log=str(log / "events"))
        created.reset()
        created._close_write_end()                    # the endpoint is gone: no close was sent
        self.assertTrue(wait_for(lambda: created._proc.poll() is not None, 10.0))
        events = (log / "events").read_text().split()
        self.assertEqual(events[-2:], ["pause", "close"])

    def test_the_gate_guard_reaches_the_host_process(self):
        previous = os.environ.get(sim_host.GUARDED_ENV)
        os.environ[sim_host.GUARDED_ENV] = "1"
        try:
            created = host(self, start=False, construct="network")
            with self.assertRaisesRegex(HostUnavailable, "disabled"):
                created.start()
        finally:
            if previous is None:
                os.environ.pop(sim_host.GUARDED_ENV, None)
            else:
                os.environ[sim_host.GUARDED_ENV] = previous

    def test_guard_process_marks_the_process_and_its_hosts(self):
        # guard_process() (the gate's child processes) sets MHS_PROCESS_GUARDED; a host started there applies the
        # same guard before it imports package code.
        script = ("from mhs.driver._repotests import guard_process\n"
                  "guard_process()\n"
                  "from mhs.bridge.sim_host import ProcessHost, HostUnavailable\n"
                  f"host = ProcessHost(package_dir={str(HERE)!r}, entry='.sim_host_fixture:make', "
                  "options={'construct': 'network'}, profile=" + repr(PROFILE) + ")\n"
                  "try:\n    host.start()\nexcept HostUnavailable as exc:\n    print('refused:', exc)\n"
                  "else:\n    print('started')\n")
        env = {key: value for key, value in os.environ.items() if key != sim_host.GUARDED_ENV}
        done = subprocess.run([sys.executable, "-c", script], capture_output=True, timeout=60,
                              env=dict(env, PYTHONDONTWRITEBYTECODE="1"))
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        self.assertIn(b"refused:", done.stdout)
        self.assertIn(b"disabled", done.stdout)

    def test_the_host_interpreter_is_selectable_and_must_be_absolute(self):
        previous = os.environ.get(sim_host.PYTHON_ENV)
        try:
            os.environ[sim_host.PYTHON_ENV] = "python3"
            with self.assertRaisesRegex(HostUnavailable, "absolute path"):
                host(self, start=False).start()
            other = shutil.which("python3", path="/usr/bin")
            if other is None:
                self.skipTest("no /usr/bin/python3 to run the host with another interpreter")
            os.environ[sim_host.PYTHON_ENV] = other
            created = host(self)
            self.assertEqual(created.reset()[0], [0.0, 0.0, 0.0])
            self.assertEqual(created.close(), "settled")
        finally:
            if previous is None:
                os.environ.pop(sim_host.PYTHON_ENV, None)
            else:
                os.environ[sim_host.PYTHON_ENV] = previous


@unittest.skipUnless(NUMPY, "numpy is not installed")
class ArrayHostTests(unittest.TestCase):
    def test_array_observations_round_trip_on_reset_and_step(self):
        import numpy as np

        created = host(self, entry=".sim_host_fixture:ArrayWorld", profile=ARRAY_PROFILE)
        native = ArrayWorld()
        first, _ = created.reset(seed=7)
        second, *_ = created.step(1)
        expected_first, _ = native.reset(seed=7)
        expected_second, *_ = native.step(1)
        for actual, expected in ((first, expected_first), (second, expected_second)):
            self.assertEqual(actual.keys(), expected.keys())
            for key in ("front", "depth", "flags", "index"):
                with self.subTest(key=key):
                    array, reference = actual[key], expected[key]
                    self.assertIs(type(array), np.ndarray)
                    self.assertEqual((array.dtype.str, array.shape), (reference.dtype.str, reference.shape))
                    self.assertTrue(array.flags.c_contiguous and array.flags.writeable)
                    self.assertEqual(array.tobytes(), reference.tobytes(order="C"))
            self.assertEqual(actual["small"], [0.25, 0.5, 0.75])
            self.assertIs(type(actual["small"]), list)

    def test_large_box_descriptions_keep_exact_bounds(self):
        created = host(self, entry=".sim_host_fixture:ArrayWorld", profile=ARRAY_PROFILE)
        expected = ArrayWorld().observation_space.spaces
        for key in ("front", "nonuniform", "index"):
            box = created.observation_space.spaces[key]
            reference = expected[key]
            self.assertEqual((box.shape, box.dtype), (reference.shape, str(reference.dtype)))
            for got, want in ((box.low, reference.low), (box.high, reference.high)):
                self.assertEqual((got.shape, got.dtype.str, got.tobytes()),
                                 (want.shape, want.dtype.str, want.tobytes()))

    def test_box_with_flat_numpy_bounds_keeps_its_declared_shape(self):
        created = host(self, entry=".sim_host_fixture:ArrayWorld", profile=ARRAY_PROFILE, flat_bounds=True)
        box = created.action_space
        self.assertEqual(box.shape, (64, 128))
        self.assertEqual(box.low, [0.0] * 8192)
        self.assertEqual(box.high, [1.0] * 8192)

    def test_masked_array_keeps_null_samples(self):
        created = host(self, entry=".sim_host_fixture:ArrayWorld", profile=ARRAY_PROFILE)
        observation, _ = created.reset(options={"invalid": "masked"})
        self.assertEqual(observation, [1, None] + [1] * 4094)

    def test_array_step_flag_leaves_the_published_world_unchanged(self):
        created = host(self, entry=".sim_host_fixture:ArrayWorld", profile=ARRAY_PROFILE, invalid="terminated")
        made = GymnasiumBridge(env=created, process=ARRAY_PROFILE, host=created)
        self.addCleanup(made.close)
        made.call(RESET, {"seed": 7})
        before = made.world_state()
        with self.assertRaises(Exception) as caught:
            made.call(STEP, {"ticks": 1, "action": {"index": 0}})
        self.assertEqual(code(caught.exception), "MHS.OUTCOME.UNKNOWN")
        self.assertEqual(made.world_state(), before)

    def test_child_refuses_object_values_and_reserved_keys(self):
        reserved = "TypeError: the mapping key .* is reserved"
        for invalid, message in (("object", "TypeError: object cannot be sent"), ("reserved", reserved),
                                 ("reserved_subclass", reserved)):
            with self.subTest(invalid=invalid):
                created = host(self, entry=".sim_host_fixture:ArrayWorld", profile=ARRAY_PROFILE, invalid=invalid)
                with self.assertRaisesRegex(HostAfterEffect, message):
                    created.reset(options={"invalid": invalid})
                with self.assertRaisesRegex(HostAfterEffect, message):
                    created.step(0)
                self.assertEqual(created.state()["state"], "ready")
                self.assertIsNone(created.world_owned())

    def test_a_reply_at_the_byte_budget_fits_and_a_combined_reply_over_it_is_refused(self):
        created = host(self, entry=".sim_host_fixture:ArrayWorld", profile=ARRAY_PROFILE, invalid="budget")
        observation, _ = created.reset(options={"invalid": "at_budget"})
        self.assertEqual(observation.nbytes, 64 * 1024 * 1024)
        self.assertFalse(observation.any())
        del observation
        with self.assertRaisesRegex(HostAfterEffect, "67108864 bytes of raw arrays"):
            created.reset(options={"invalid": "budget"})
        with self.assertRaisesRegex(HostAfterEffect, "67108864 bytes of raw arrays"):
            created.step(0)
        self.assertEqual(created.state()["state"], "ready")


class TextHostTests(unittest.TestCase):
    def test_malformed_text_descriptions_are_refused(self):
        valid = {"kind": "Text", "min_length": 0, "max_length": 15, "charset": " abé"}
        text = sim_host.space_from(valid)
        self.assertEqual((text.min_length, text.max_length, text.character_set), (0, 15, frozenset(" abé")))
        empty = sim_host.space_from({**valid, "max_length": 0, "charset": ""})
        self.assertEqual((empty.max_length, empty.character_set), (0, frozenset()))
        for change in ({"min_length": True}, {"max_length": 2.5}, {"min_length": -1},
                       {"max_length": -1}, {"min_length": 16}, {"min_length": None},
                       {"charset": ["a"]}, {"charset": "ba"}, {"charset": "aa"}, {"charset": "\ud800"},
                       {"shape": [1]}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "invalid Text description"):
                sim_host.space_from({**valid, **change})
        for missing in ("min_length", "max_length", "charset"):
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, "invalid Text description"):
                sim_host.space_from({key: value for key, value in valid.items() if key != missing})

    def test_child_refuses_noninteger_text_bounds(self):
        for options in ({"min_length": 1.5}, {"max_length": 2.0}, {"min_length": True}):
            with self.subTest(options=options):
                created = host(self, entry=".sim_host_fixture:TextWorld", start=False, **options)
                with self.assertRaisesRegex(HostUnavailable, "Text length bounds must be integers"):
                    created.start()

    def check_text_actions(self, *, native_spaces=False):
        class TextDriver(GymnasiumDriver):
            device_id = "text-world"
            backends = {"fake": TextWorld, "sim": ".sim_host_fixture:TextWorld"}
            process_by_backend = {"sim": PROFILE}
            safe_state = "The world does not advance without a step"

        for backend in ("fake", "sim"):
            for charset, minimum, accepted, rejected in (
                ("aé🧪-]", 1, ("é", "🧪", "🧪a", "-]"), ("", "a\n", "a🛰", "aaa")),
                ("", 0, ("",), ("a", "🧪")),
            ):
                with self.subTest(backend=backend, charset=charset):
                    options = dict(charset=charset, min_length=minimum, native_spaces=native_spaces)
                    driver = TextDriver(backend=backend, options=options)
                    server = build_server(driver)
                    try:
                        client = MHSClient(server)
                        device_id = client.hello()["devices"][0]["device_id"]
                        client.open_session([device_id], mode="simulated")
                        published = client.inspect(device_id)
                        step = next(cap for cap in published["capabilities"] if cap["capability_id"] == STEP)
                        schema = step["input_schema"]
                        value_schema = schema["properties"]["action"]["properties"]["value"]
                        self.assertEqual({k: value_schema[k] for k in ("type", "minLength", "maxLength")},
                                         {"type": "string", "minLength": minimum, "maxLength": 2})
                        for value in accepted:
                            payload = {"ticks": 1, "action": {"value": value}}
                            self.assertFalse(validate(payload, schema), value)
                            receipt = client.invoke(STEP, payload, device_id=device_id, wait=True)
                            self.assertEqual(receipt["status"], "completed", receipt)
                            self.assertEqual(receipt["output"]["observation"], {"value": value})
                        invalid_actions = [{"value": value} for value in rejected] + ["é", {}, {"value": 1}]
                        for action in invalid_actions:
                            payload = {"ticks": 1, "action": action}
                            self.assertTrue(validate(payload, schema), action)
                            receipt = client.invoke(STEP, payload, device_id=device_id, wait=True)
                            self.assertEqual(receipt["status"], "rejected", receipt)
                            self.assertEqual(receipt["error"]["mhs_code"], "MHS.CAPABILITY.INPUT_INVALID")
                    finally:
                        close_server(server)

    def test_served_text_actions_work_in_process_and_in_the_host(self):
        self.check_text_actions()

    def test_surrogate_text_action_publishes_a_canonical_device_document(self):
        class TextDriver(GymnasiumDriver):
            device_id = "text-world"
            backends = {"fake": SurrogateTextActionWorld, "sim": ".sim_host_fixture:SurrogateTextActionWorld"}
            process_by_backend = {"sim": PROFILE}
            safe_state = "The world does not advance without a step"

        for backend in ("fake", "sim"):
            with self.subTest(backend=backend):
                server = build_server(TextDriver(backend=backend))
                try:
                    client = MHSClient(server)
                    device = client.hello()["devices"][0]["device_id"]
                    client.open_session([device], mode="simulated")
                    published = json.loads(canonical.jcs(client.inspect(device)))
                    step = next(cap for cap in published["capabilities"] if cap["capability_id"] == STEP)
                    value_schema = step["input_schema"]["properties"]["action"]["properties"]["value"]
                    self.assertEqual(value_schema, {"type": "string", "minLength": 1, "maxLength": 2})
                    for value, status in (("a", "completed"), ("b", "failed")):
                        payload = {"ticks": 1, "action": {"value": value}}
                        self.assertFalse(validate(payload, step["input_schema"]))
                        receipt = client.invoke(STEP, payload, device_id=device, wait=True)
                        self.assertEqual(receipt["status"], status, receipt)
                finally:
                    close_server(server)

    @unittest.skipUnless(importlib.util.find_spec("gymnasium"), "gymnasium is required")
    def test_served_native_gymnasium_text_actions_work_in_process_and_in_the_host(self):
        self.check_text_actions(native_spaces=True)

    def compare_prompt_camera(self, native_spaces):
        created = host(self, entry=".sim_host_fixture:PromptCameraWorld", profile=ARRAY_PROFILE,
                       native_spaces=native_spaces)
        hosted = GymnasiumBridge(env=created, process=ARRAY_PROFILE, host=created, frame_min_samples=4096)
        local = GymnasiumBridge(env=PromptCameraWorld(native_spaces), frame_min_samples=4096)
        for bridge in (local, hosted):
            self.addCleanup(bridge.close)
        prompt = created.observation_space.spaces["prompt"]
        self.assertEqual((prompt.min_length, prompt.max_length, prompt.character_set),
                         (0, 15, frozenset("go stép-]")))
        for capability, args, value in ((RESET, {"seed": 7}, "go"),
                                        (STEP, {"ticks": 1, "action": {"index": 1}}, "stép")):
            result = hosted.call(capability, args)
            self.assertEqual(result, local.call(capability, args))
            self.assertEqual(result["observation"]["prompt"], {"value": value})
            self.assertEqual(result["observation"]["camera"]["frame"]["shape"], [64, 80, 3])
            self.assertEqual(hosted.world_state(), local.world_state())

    @unittest.skipUnless(NUMPY, "numpy is not installed")
    def test_hosted_text_and_camera_publish_the_same_documents_as_in_process(self):
        self.compare_prompt_camera(native_spaces=False)

    @unittest.skipUnless(NUMPY and importlib.util.find_spec("gymnasium"), "numpy and gymnasium are required")
    def test_hosted_native_gymnasium_text_publishes_the_same_documents_as_in_process(self):
        self.compare_prompt_camera(native_spaces=True)


@unittest.skipUnless(NUMPY, "numpy is not installed")
class ResetSpaceHostTests(unittest.TestCase):
    def world(self, *, infer=True, profile=ARRAY_PROFILE, **options):
        log = Path(self.enterContext(tempfile.TemporaryDirectory())) / "events"
        config = {**profile, "reset_defaults": {"camera": 23}}
        if infer:
            config["observation_space"] = "from_reset"
        created = host(self, entry=".sim_host_fixture:ResetSpaceWorld", profile=config, start=False,
                       log=str(log), **options)
        return created, config, log

    def test_derives_the_space_and_the_bridge_recognises_the_frame(self):
        halt = {"builtin": "halt"}
        for profile, options in ((ARRAY_PROFILE, {}),
                                 ({**ARRAY_PROFILE, "stop": halt, "readback": halt}, {"space": "none", "legacy": True})):
            with self.subTest(stop=profile["stop"]):
                created, config, log = self.world(profile=profile, **options)
                created.start()
                self.assertEqual(log.read_text().splitlines(), ["reset 23 {}"])
                self.assertEqual(type(created.action_space).__name__, "Discrete")
                spaces = created.observation_space.spaces
                self.assertEqual(list(spaces), ["vector", "image", "count", "arrays", "more"])
                vector, image, count = (spaces[name] for name in ("vector", "image", "count"))
                self.assertEqual((vector.shape, vector.dtype, vector.low, vector.high),
                                 ((3,), "float32", [float("-inf")], [float("inf")]))
                self.assertEqual((image.shape, image.dtype, image.low, image.high), ((64, 80, 3), "uint8", [0], [255]))
                self.assertEqual(count.shape, ())
                self.assertTrue(count.mhs_integer_values)
                self.assertEqual(type(spaces["arrays"]).__name__, "Tuple")
                self.assertEqual(type(spaces["more"]).__name__, "Tuple")
                flags, signed, unsigned = spaces["arrays"].spaces
                self.assertEqual((flags.dtype, flags.low, flags.high), ("bool", [0], [1]))
                self.assertEqual((signed.dtype, signed.low, signed.high), ("int16", [-32768], [32767]))
                self.assertEqual((unsigned.dtype, unsigned.low, unsigned.high), (">u8", [0], [2**64 - 1]))

                bridge = GymnasiumBridge(env=created, process=config, host=created, frame_min_samples=4096)
                self.addCleanup(bridge.close)
                self.assertEqual(log.read_text().splitlines(), ["reset 23 {}"])
                result = bridge.call(RESET, {"seed": 73})
                self.assertEqual(log.read_text().splitlines(), ["reset 23 {}", "reset 23 {'seed': 73}"])
                self.assertEqual(result["observation"]["count"], {"values": 2})
                self.assertEqual(result["observation"]["image"]["frame"]["shape"], [64, 80, 3])
                self.assertEqual(result["observation"]["image"]["frame"]["dtype"], "uint8")

    def test_bare_pair_of_arrays_is_one_tuple_observation(self):
        created, config, _ = self.world(legacy="arrays")
        bridge = GymnasiumBridge(env=created, process=config, host=created, frame_min_samples=4096)
        self.addCleanup(bridge.close)
        result = bridge.call(RESET, {})
        self.assertEqual(type(created.observation_space).__name__, "Tuple")
        vector, image = result["observation"]["items"]
        self.assertEqual(vector, {"values": [0.0, 0.0, 0.0]})
        self.assertEqual(image["frame"]["shape"], [64, 80, 3])

    def test_from_reset_refuses_an_ambiguous_tuple_reset_result(self):
        created, _, log = self.world(legacy="ambiguous")
        with self.assertRaisesRegex(HostUnavailable, r"tuple other than \(observation, info\)"):
            created.start()
        self.assertEqual(log.read_text().splitlines(), ["reset 23 {}"])

    def test_derivation_refuses_masked_and_extended_precision_arrays(self):
        import numpy as np
        from mhs.bridge.sim_host_child import describe_observation

        masked = np.ma.masked_array([1, 2], mask=[True, False])
        with self.assertRaisesRegex(ValueError, r"observation\['m'\]: a masked array"):
            describe_observation({"m": masked})
        if np.longdouble is not np.float64:
            with self.assertRaisesRegex(ValueError, r"observation\['x'\]: unsupported observation array dtype"):
                describe_observation({"x": np.zeros((), dtype=np.longdouble)})
        for dtype in ("float16", "float32", "float64"):
            self.assertEqual(describe_observation(np.zeros(2, dtype))["dtype"], dtype)

    def test_from_reset_refuses_an_existing_space_without_resetting(self):
        created, _, log = self.world(space="present")
        with self.assertRaisesRegex(HostUnavailable, "from_reset.*already defines observation_space"):
            created.start()
        self.assertFalse(log.exists())

    def test_missing_space_without_opt_in_keeps_the_startup_error(self):
        created, _, log = self.world(infer=False)
        with self.assertRaisesRegex(HostUnavailable, "AttributeError.*has no attribute 'observation_space'"):
            created.start()
        self.assertFalse(log.exists())

    def test_unsupported_observation_reports_its_path(self):
        created, _, log = self.world(unsupported=True)
        with self.assertRaisesRegex(HostUnavailable, r"observation\['extra'\]\['bad'\].*object"):
            created.start()
        self.assertEqual(log.read_text().splitlines(), ["reset 23 {}"])


class ArrayReplyValidationTests(unittest.TestCase):
    @staticmethod
    def marker(size=4096):
        return {"dtype": "|u1", "shape": [size], "data": base64.b64encode(bytes(size)).decode("ascii")}

    def test_bad_markers_break_the_reply_without_delivering_a_partial_result(self):
        valid = self.marker()
        rejected = [
            {**valid, "dtype": dtype} for dtype in ("|O", "|S1", "<U1", "|V1", "<c8", "<M8[ns]", "float32", [])
        ] + [
            {**valid, "shape": shape} for shape in ("1", [-4096], [True, 4096], [4096.0], [4096, "1"])
        ] + [
            {**valid, "data": data} for data in ("AAAA", "!" + valid["data"][1:], "é" + valid["data"][1:], 0)
        ] + [
            self.marker(8192), self.marker(4095),
            {"dtype": "|u1", "shape": [4096, 0], "data": ""},
            {**valid, "shape": [1] * 32 + [4096]},
            {"dtype": "|u1", "shape": [4096]}, None,
        ]
        for op in ("step", "reset"):
            for marker in rejected:
                with self.subTest(op=op, marker=str(marker)[:80]):
                    created = host(self, start=False)
                    request = sim_host._Request(1, op, "world")
                    created._pending[request.rid] = created._lanes["world"] = request
                    line = json.dumps({"id": request.rid, "ok": True,
                                       "result": {"good": [1, 2], "bad": {sim_host.ARRAY_MARKER: marker}}}).encode()
                    with patch.object(sim_host, "MAX_ARRAY_BYTES", 8191):
                        problem = created._on_line(line)
                    self.assertIn("invalid array reply", problem)
                    self.assertFalse(request.done)
                    self.assertIsNone(request.result)
                    created._on_eof(SimpleNamespace(wait=lambda timeout: None, returncode=1), problem)
                    self.assertTrue(request.done)
                    self.assertIsInstance(request.error, HostAfterEffect)
                    self.assertIsNone(request.result)
                    self.assertEqual(created.state()["state"], "broken")

    def test_parent_checks_all_metadata_and_the_combined_budget_before_decoding(self):
        created = host(self, start=False)
        marker = self.marker()
        good = {sim_host.ARRAY_MARKER: marker}
        for other, budget in ((good, 8191), ({sim_host.ARRAY_MARKER: {**marker, "dtype": "|O"}}, 8192)):
            with self.subTest(budget=budget), patch.object(sim_host, "MAX_ARRAY_BYTES", budget):
                request = sim_host._Request(1, "step", "world")
                created._pending[request.rid] = created._lanes["world"] = request
                line = json.dumps({"id": request.rid, "ok": True, "result": [good, {"other": other}]}).encode()
                with patch.object(sim_host, "_decode_array") as decode:
                    self.assertEqual(created._on_line(line), sim_host._INVALID_ARRAY_REPLY)
                    decode.assert_not_called()
                self.assertFalse(request.done)
                self.assertIsNone(request.result)

    @unittest.skipUnless(NUMPY, "numpy is not installed")
    def test_parent_decodes_valid_markers_in_bounded_chunks(self):
        created = host(self, start=False)
        marker = self.marker()
        marker["shape"] = [1] * 31 + [4096]
        request = sim_host._Request(1, "reset", "world")
        created._pending[request.rid] = created._lanes["world"] = request
        line = json.dumps({"id": request.rid, "ok": True, "result": {sim_host.ARRAY_MARKER: marker}}).encode()
        with patch.object(sim_host, "_BASE64_CHUNK", 1024), patch.object(
                sim_host.base64, "b64decode", wraps=base64.b64decode) as decode:
            self.assertIsNone(created._on_line(line))
        self.assertGreater(decode.call_count, 1)
        self.assertTrue(all(len(call.args[0]) <= 1024 for call in decode.call_args_list))
        self.assertEqual(request.result.shape, tuple(marker["shape"]))
        self.assertEqual(request.result.tobytes(), bytes(4096))
        request.result.flat[0] = 42
        self.assertEqual(request.result.flat[0], 42)


# -- the Gymnasium bridge over a host ------------------------------------------------------------------------------
def bridge(test, profile=None, **options):
    created = host(test, profile=profile, start=False, **options)
    made = GymnasiumBridge(env=created, process=copy.deepcopy(profile or PROFILE), host=created,
                           device_id="sim/hosted")
    test.addCleanup(made.close)
    return made, created


class BridgeTests(unittest.TestCase):
    def test_reset_defaults_reach_implicit_explicit_and_automatic_resets(self):
        defaults = {"shape_keys": ["cube"], "hand_orientation": {"yaw": 0.5}}
        halt = {"builtin": "halt"}
        step_args = {"ticks": 1, "action": {"values": [0.0, 0.0]}}
        for config in (PROFILE, {**PROFILE, "stop": halt, "readback": halt}):
            with self.subTest(stop=config["stop"]):
                profile = {**config, "reset_defaults": defaults}
                created = host(self, entry=".sim_host_fixture:RequiredResetWorld", profile=profile, start=False)
                made = GymnasiumBridge(env=created, process=profile, host=created, autoreset=True)
                self.addCleanup(made.close)
                self.assertEqual(made.reset_inputs(), ("seed", "options"))

                first = made.call(STEP, step_args)
                self.assertTrue(first["terminated"])
                self.assertEqual(first["observation"]["values"][:2], [0.0, 1.0])
                automatic = made.call(STEP, step_args)
                self.assertEqual(automatic["observation"]["values"][:2], [-1.0, 2.0])
                explicit = made.call(RESET, {"seed": 73})
                self.assertEqual(explicit["observation"]["values"][:2], [73.0, 3.0])
                self.assertEqual(explicit["seed"], 73)

    def test_host_rejects_list_and_dict_step_rewards_and_flags(self):
        created = host(self, start=False)
        for original in ([0, 0.0, False, {}], [0, 0.0, False, False, {}]):
            for index in range(1, len(original) - 1):
                for malformed in ([], {}):
                    with self.subTest(arity=len(original), index=index, malformed=malformed):
                        items = original.copy()
                        items[index] = malformed
                        with patch.object(created, "_roundtrip", return_value={"result": items}):
                            with self.assertRaises(HostAfterEffect):
                                created.step(0)

    def test_capabilities_and_notes_name_the_host(self):
        made, _created = bridge(self)
        natives = {item["capability_id"]: item["native"] for item in made.capabilities()}
        self.assertIn("isolated simulator host", natives[STEP])
        self.assertEqual(made.estop_native, "conn.pause")
        self.assertIn("isolated_process_v1", " ".join(made.operating_notes()))
        self.assertEqual(made.reset_inputs(), ("seed", "options"))

    def test_the_bridge_refuses_a_host_of_another_profile_and_combinations(self):
        created = host(self, start=False)
        with self.assertRaises(Exception):
            GymnasiumBridge(env=created, process={**PROFILE, "stop_timeout_s": 0.5}, host=created)
        with self.assertRaises(Exception):
            GymnasiumBridge(env=created, process=PROFILE, host=None)
        with self.assertRaises(Exception):
            GymnasiumBridge(env=created, process=PROFILE, host=created,
                            asynchronous={"mode": "asyncio_owned_loop_v1", "step": "sync", "reset": "sync",
                                          "reset_kwargs": [], "step_timeout_s": 1, "reset_timeout_s": 1,
                                          "close_timeout_s": 1})

    def test_estop_stops_reads_back_and_reset_unfences(self):
        made, created = bridge(self)
        made.call(STEP, {"ticks": 1, "action": {"values": [0.5, 0.5]}})
        self.assertEqual(made.estop("test"), {"stop": "conn.pause", "readback": "conn.properties().paused",
                                              "confirmed": True})
        self.assertEqual(made.safety_status(), {})
        self.assertTrue(created.state()["fenced"])
        with self.assertRaises(Exception) as refused:
            made.call(STEP, {"ticks": 1, "action": {"values": [0.5, 0.5]}})
        self.assertEqual(code(refused.exception), "MHS.SAFETY.ESTOP_ENGAGED")
        self.assertEqual(made.world_state()["tick"], 1)   # the refused call did not step
        made.reset()
        self.assertFalse(created.state()["fenced"])
        self.assertEqual(made.call(STEP, {"ticks": 1, "action": {"values": [0.5, 0.5]}})["tick"], 2)

    def test_a_stop_undone_by_the_step_in_flight_is_sent_again(self):
        # The step unpauses at its end, after the first stop: only the stop sent after it settled can confirm.
        made, created = bridge(self, step_delay=0.4, unpause_at_end=True)
        made.call(RESET, {})
        worker = threading.Thread(target=lambda: made.call(STEP, {"ticks": 1, "action": {"values": [0.1, 0.1]}}),
                                  daemon=True)
        worker.start()
        self.assertTrue(wait_for(lambda: created.ping().get("world_active") is True, 3.0))
        self.assertTrue(made.estop("during a step")["confirmed"])
        worker.join(3.0)
        self.assertIs(created.readback(), True)

    def test_a_readback_that_does_not_confirm_is_unknown_and_blocks_reset(self):
        made, _created = bridge(self, ignore_stop=True)
        made.call(RESET, {})
        with self.assertRaises(Exception) as caught:
            made.estop("ignored")
        self.assertEqual(code(caught.exception), "MHS.OUTCOME.UNKNOWN")
        self.assertIn("returned False, not True", str(caught.exception))
        self.assertEqual(made.safety_status(), {"safe_state": {"achieved": False}})
        with self.assertRaises(Exception) as refused:
            made.reset()
        self.assertEqual(code(refused.exception), "MHS.SAFETY.RESET_REFUSED")

    def test_failed_and_hung_stops_are_unknown(self):
        for options in ({"stop_error": True}, {"stop_exit": True}, {"stop_hang": 3.0}):
            made, _created = bridge(self, **options)
            made.call(RESET, {})
            started = time.monotonic()
            with self.assertRaises(Exception) as caught:
                made.estop("bad stop")
            self.assertLess(time.monotonic() - started, 2.5)
            self.assertEqual(code(caught.exception), "MHS.OUTCOME.UNKNOWN", options)
            self.assertEqual(made.safety_status(), {"safe_state": {"achieved": False}}, options)

    def test_a_dead_host_is_an_unreached_safe_state(self):
        made, created = bridge(self)
        made.call(RESET, {})
        os.kill(created.describe()["pid"], signal.SIGKILL)
        self.assertTrue(wait_for(lambda: created.state()["state"] == "dead"))
        self.assertEqual(made.safety_status(), {"safe_state": {"achieved": False}})
        with self.assertRaises(Exception) as caught:
            made.estop("dead")
        self.assertEqual(code(caught.exception), "MHS.OUTCOME.UNKNOWN")
        with self.assertRaises(Exception) as refused:
            made.reset()
        self.assertEqual(code(refused.exception), "MHS.SAFETY.RESET_REFUSED")

    def test_no_world_call_is_sent_after_the_estop(self):
        made, created = bridge(self)
        made.call(RESET, {})
        env = made._ensure_env()
        made._admitted.epoch, made._admitted.context = made.estop_epoch, None
        made._engage_estop()                           # an e-stop between admission and dispatch
        with self.assertRaises(signals.Cancelled):
            made._host_invoke("step", partial(env.step, [1.0, 1.0]))
        self.assertEqual(created.ping()["world_active"], False)
        self.assertEqual(created.step([0.0, 0.0])[0][2], 1.0)   # the refused step never ran: this is the first

    def test_a_step_past_its_bound_is_unknown_owned_and_needs_a_world_reset(self):
        made, created = bridge(self, profile={**PROFILE, "step_timeout_s": 0.2}, step_delay=0.6)
        made.call(RESET, {})
        with self.assertRaises(Exception) as caught:
            made.call(STEP, {"ticks": 1, "action": {"values": [0.0, 0.0]}})
        self.assertEqual(code(caught.exception), "MHS.OUTCOME.UNKNOWN")
        self.assertEqual(made.safety_status(), {"safe_state": {"achieved": False}})
        with self.assertRaises(Exception) as busy:
            made.call(RESET, {})
        self.assertEqual(code(busy.exception), "MHS.DEVICE.BUSY")
        with self.assertRaises(Exception) as refused:
            made.reset()
        self.assertEqual(code(refused.exception), "MHS.SAFETY.RESET_REFUSED")
        self.assertTrue(made.settle_native_work(3.0))
        with self.assertRaises(Exception) as precondition:
            made.call(STEP, {"ticks": 1, "action": {"values": [0.0, 0.0]}})
        self.assertEqual(code(precondition.exception), "MHS.DEVICE.PRECONDITION_UNMET")
        made.call(RESET, {})                           # an explicit world reset clears the fault: steps run again
        with self.assertRaises(Exception) as dispatched:
            made.call(STEP, {"ticks": 1, "action": {"values": [0.0, 0.0]}})
        self.assertEqual(code(dispatched.exception), "MHS.OUTCOME.UNKNOWN")
        self.assertTrue(made.settle_native_work(3.0))

    def test_an_exit_inside_a_step_is_a_fault_not_an_endpoint_exit(self):
        made, created = bridge(self, step="exit")
        made.call(RESET, {})
        with self.assertRaises(Exception) as caught:
            made.call(STEP, {"ticks": 1, "action": {"values": [0.0, 0.0]}})
        self.assertEqual(code(caught.exception), "MHS.DEVICE.FAULTED")
        self.assertIn("contained", str(caught.exception))
        self.assertTrue(made.estop("after the exit")["confirmed"])

    def test_an_unsettled_close_leaves_the_estop_unconfirmed(self):
        made, _created = bridge(self, ignore_stop=True, unpause_at_end=True)
        made.call(STEP, {"ticks": 1, "action": {"values": [0.0, 0.0]}})
        made.close()
        self.assertTrue(made.host_status()["close"].startswith("unsettled:"))
        with self.assertRaises(Exception) as caught:
            made.estop("after an unsettled close")
        self.assertEqual(code(caught.exception), "MHS.OUTCOME.UNKNOWN")

    def test_close_records_its_outcome(self):
        made, created = bridge(self, close="exit")
        made.call(RESET, {})
        made.close()
        self.assertEqual(made.host_status()["close"], "settled")
        self.assertEqual(made.estop("after close"), {})   # a settled close left nothing running
        self.assertIsNotNone(created._proc.poll())


if __name__ == "__main__":
    unittest.main()
