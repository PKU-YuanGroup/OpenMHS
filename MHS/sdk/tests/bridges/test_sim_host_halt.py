"""The built-in halt of the isolated simulator host: a declared stop that lives in the child.

Real child processes, the synthetic environment in :mod:`tests.bridges.sim_host_fixture`. An attribute-path profile
must publish what the main branch published before the built-in existed: a fingerprint of its notes, descriptor
and read-back label is checked everywhere (a source export has no git), and where the pinned commit is in the
object store the two modules are also compared value by value. The untouched cases in
:mod:`tests.bridges.test_sim_host` cover the behaviour.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

from mhs.bridge import sim_host
from mhs.bridge.gymnasium import GymnasiumBridge
from mhs.bridge.sim_host import (ChildCallError, HostAfterEffect, HostFenced, HostUnavailable, ProcessProfile,
                                 ProcessProfileError)
from mhs.driver.families import GymnasiumDriver
from mhs.driver.spec import DriverDefinitionError
from mhs.errors import MHSError

from tests.bridges.test_sim_host import ARRAY_PROFILE, NUMPY, PROFILE, RESET, STEP, bridge, code, host, wait_for

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORLD = "mhs-sim-host-world"
HALT = {
    "mode": "isolated_process_v1", "reset_kwargs": ["seed", "options"],
    "start_timeout_s": 20.0, "step_timeout_s": 2.0, "reset_timeout_s": 2.0, "close_timeout_s": 3.0,
    "stop": {"builtin": "halt"}, "readback": {"builtin": "halt"},
    "stop_timeout_s": 1.0, "settle_timeout_s": 2.0,
}
# A test that holds a step waits on events, not on time: its bounds only have to outlast a loaded machine.
HELD = {**HALT, "step_timeout_s": 300.0, "settle_timeout_s": 60.0, "stop_timeout_s": 20.0}
SEED = "cap.world.seed.v1"
# The main branch before the built-in halt, and what its attribute-path profile published for ``PROFILE``.
MAIN_COMMIT = "79c20f81f674c66ec2b22689b69b8c335f1a0d93"
MAIN_PROFILE_SHA256 = "11210a37ca4d92912d828120d394e0cb48a06c0503b1f76535ee2153408fbe90"


def _published(profile) -> dict:
    return {"notes": list(profile.notes()), "descriptor": profile.descriptor(),
            "readback_label": profile.readback_label}


def _main_sim_host():
    """``sim_host.py`` of the pinned main-branch commit, or None when the object store does not have it."""
    spec = f"{MAIN_COMMIT}:MHS/sdk/src/mhs/bridge/sim_host.py"
    try:
        probe = subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", spec], capture_output=True)
    except OSError:
        return None
    if probe.returncode != 0:
        return None
    return subprocess.check_output(["git", "-C", str(ROOT), "show", spec], text=True)


def _log(test) -> Path:
    directory = Path(tempfile.mkdtemp(prefix="mhs-sim-host-halt-"))
    test.addCleanup(shutil.rmtree, directory, True)
    return directory / "events"


def _hold(test) -> Path:
    directory = Path(tempfile.mkdtemp(prefix="mhs-sim-host-hold-"))
    test.addCleanup(shutil.rmtree, directory, True)
    return directory


def _wait_inside_step(test, created, hold: Path) -> None:
    """The step body has started: the entered file exists and the child reports a world call."""
    test.assertTrue(wait_for(
        lambda: (hold / "entered").is_file() and created.ping().get("world_active") is True, 5.0))


def _release_after_the_childs_stop_reply(created, hold: Path) -> list:
    """Release the held step only when the child has answered the stop; return the list its replies go to.

    The reply says whether a world call was running when the halt arrived in the child, so the caller can
    assert that the stop really met a step in flight (a parent-side fence is set before the request is written
    and would also be seen with an idle child).
    """

    replies: list = []
    stop = created.stop

    def stop_then_release():
        reply = stop()
        replies.append(reply)
        (hold / "release").write_text("go\n", encoding="utf-8")
        return reply

    created.stop = stop_then_release
    return replies


class BuiltinProfileTests(unittest.TestCase):
    def test_halt_resolves_as_a_declared_stop(self) -> None:
        profile = ProcessProfile.resolve(HALT)
        self.assertEqual(profile.stop_builtin, "halt")
        self.assertEqual(profile.stop, "builtin:halt")
        self.assertEqual(profile.readback_label, "builtin:halt")
        self.assertIs(profile.readback_equals, True)
        self.assertTrue(profile.confirms(True))
        self.assertFalse(profile.confirms(1))
        self.assertEqual(profile.descriptor()["stop"], {"builtin": "halt"})
        self.assertEqual(profile.descriptor()["readback"], {"builtin": "halt"})
        notes = " ".join(profile.notes())
        for text in ("builtin:halt", "not an upstream function", "world lane", "garbage collection",
                     "signal handler"):
            self.assertIn(text, notes, text)

    def test_unknown_mixed_and_hardware_declarations_are_refused(self) -> None:
        refused = [
            {**HALT, "stop": {"builtin": "pause"}, "readback": {"builtin": "pause"}},
            {**HALT, "stop": {"builtin": "halt", "path": "conn.pause"}},
            {**HALT, "readback": {"builtin": "halt", "equals": True}},
            {**HALT, "stop": "conn.pause"},
            {**HALT, "readback": {"path": "conn.properties", "field": "paused", "equals": True}},
            {**PROFILE, "stop": {"builtin": "halt"}},
            {**PROFILE, "readback": {"builtin": "halt"}},
        ]
        for config in refused:
            with self.assertRaises(ProcessProfileError, msg=config):
                ProcessProfile.resolve(config)

        class _OnHardware(GymnasiumDriver):
            backends = {"sim": ".host:make_env"}
            process_by_backend = {"hardware": HALT}

        with self.assertRaises(DriverDefinitionError) as hardware:
            _OnHardware._process_configs()
        self.assertIn("no hardware backend", str(hardware.exception))

        class _Mixed(GymnasiumDriver):
            backends = {"sim": ".host:make_env"}
            process_by_backend = {"sim": {**HALT, "stop": "conn.pause"}}

        with self.assertRaises(DriverDefinitionError) as mixed:
            _Mixed._process_configs()
        self.assertIn("builtin", str(mixed.exception))

        class _Both(GymnasiumDriver):
            backends = {"fake": ".sim_host_fixture:make", "sim": ".sim_host_fixture:make"}
            process_by_backend = {"fake": HALT, "sim": HALT}

        self.assertEqual(set(_Both._process_configs()), {"fake", "sim"})

    def test_an_attribute_path_profile_publishes_what_the_main_branch_published(self) -> None:
        # Runs without git: the fingerprint was taken from the main branch at MAIN_COMMIT.
        new = ProcessProfile.resolve(PROFILE)
        self.assertIsNone(new.stop_builtin)
        self.assertEqual(new.descriptor()["stop"], "conn.pause")
        self.assertEqual(new.descriptor()["readback"],
                         {"equals": True, "field": "paused", "path": "conn.properties"})
        self.assertEqual(new.readback_label, "conn.properties().paused")
        self.assertNotIn("builtin:halt", " ".join(new.notes()))
        blob = json.dumps(_published(new), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        self.assertEqual(hashlib.sha256(blob.encode("utf-8")).hexdigest(), MAIN_PROFILE_SHA256,
                         "an attribute-path profile no longer publishes the main branch's notes or descriptor")

    def test_an_attribute_path_profile_matches_the_pinned_main_module(self) -> None:
        import sys
        import types
        source = _main_sim_host()
        if source is None:
            self.skipTest(f"commit {MAIN_COMMIT} is not in the object store (a source export or a shallow "
                          "clone); the fingerprint test covers the same values")
        module = types.ModuleType("sim_host_main_" + MAIN_COMMIT[:12])
        module.__file__ = str(sim_host.__file__)
        sys.modules[module.__name__] = module
        self.addCleanup(sys.modules.pop, module.__name__, None)
        exec(compile(source, module.__file__, "exec"), module.__dict__)  # noqa: S102 - the pinned main module
        self.assertEqual(_published(ProcessProfile.resolve(PROFILE)),
                         _published(module.ProcessProfile.resolve(PROFILE)))


class BuiltinHostTests(unittest.TestCase):
    @unittest.skipUnless(NUMPY, "numpy is not installed")
    def test_refused_array_replies_preserve_the_world_and_the_halt_still_confirms(self) -> None:
        profile = {**HALT, "step_timeout_s": ARRAY_PROFILE["step_timeout_s"],
                   "reset_timeout_s": ARRAY_PROFILE["reset_timeout_s"]}
        created = host(self, entry=".sim_host_fixture:ArrayWorld", profile=profile, start=False,
                       invalid="reserved", large_action=True)
        made = GymnasiumBridge(env=created, process=profile, host=created)
        self.addCleanup(made.close)
        published = made.call(RESET, {"seed": 7})
        self.assertIn("frame", published["observation"]["front"])
        before = made.world_state()

        for cap, args in ((STEP, {"ticks": 1, "action": {"values": [0.0] * 4096}}),
                          (RESET, {"options": {"invalid": "object"}})):
            with self.subTest(cap=cap):
                with self.assertRaisesRegex(MHSError, "TypeError") as caught:
                    made.call(cap, args)
                self.assertEqual(code(caught.exception), "MHS.OUTCOME.UNKNOWN")
                self.assertEqual(made.world_state(), before)
                self.assertIsNone(created.world_owned())

        self.assertEqual(created.stop(), {"world_active": False})
        self.assertIs(created.readback(), True)

    def test_halt_while_idle_refuses_world_calls_until_unfence(self) -> None:
        created = host(self, profile=HALT)
        created.reset()
        self.assertIs(created.readback(), False)
        self.assertEqual(created.stop(), {"world_active": False})
        self.assertIs(created.ping()["halted"], True)
        self.assertIs(created.readback(), True)
        with self.assertRaises(HostFenced) as endpoint:
            created.step([1.0, 0.0])
        self.assertEqual(endpoint.exception.where, "endpoint")
        created._fenced = False
        with self.assertRaises(HostFenced) as child:
            created.reset()
        self.assertEqual(child.exception.where, "host")
        created.stop()
        before = created.ping()
        self.assertIs(before["halted"], True)
        created.unfence()
        self.assertIs(created.ping()["halted"], False)
        self.assertIs(created.ping()["fenced"], False)
        self.assertIs(created.readback(), False)
        observed = created.step([1.0, 0.0])[0]
        self.assertEqual(observed[2], 1.0)          # the release did not rewind; this is the first step
        self.assertEqual(created.close(), "settled")

    def test_a_step_advances_and_the_release_does_not_rewind_it(self) -> None:
        created = host(self, profile=HALT)
        created.reset()
        self.assertEqual(created.step([1.0, 0.0])[0][0], 0.1)
        created.stop()
        with self.assertRaises(HostFenced):
            created.step([1.0, 0.0])
        created.unfence()
        observed = created.step([1.0, 0.0])[0]
        self.assertEqual((observed[0], observed[2]), (0.2, 2.0))

    def test_readback_stays_false_until_the_step_in_flight_returns(self) -> None:
        hold = _hold(self)
        created = host(self, profile=HELD, hold=str(hold))
        created.reset()
        errors: list[BaseException] = []

        def run() -> None:
            try:
                created.step([0.0, 0.0])
            except BaseException as exc:  # noqa: BLE001
                errors.append(exc)

        worker = threading.Thread(target=run, daemon=True)
        worker.start()
        _wait_inside_step(self, created, hold)
        self.assertEqual(created.stop(), {"world_active": True})
        self.assertIs(created.ping()["halted"], True)
        self.assertIs(created.readback(), False)
        (hold / "release").write_text("go\n", encoding="utf-8")
        self.assertTrue(created.wait_world_idle(3.0))
        worker.join(5.0)
        self.assertEqual(errors, [])
        self.assertIs(created.readback(), True)
        with self.assertRaises(HostFenced):
            created.step([0.0, 0.0])

    def test_readback_waits_for_the_step_in_flight_and_confirms_inside_the_budget(self) -> None:
        hold = _hold(self)
        made, created = bridge(self, profile=HELD, hold=str(hold))
        made.call(RESET, {})
        errors: list[BaseException] = []

        def run() -> None:
            try:
                made.call(STEP, {"ticks": 1, "action": {"values": [0.1, 0.0]}})
            except BaseException as exc:  # noqa: BLE001 - the assertion is that the step itself completes
                errors.append(exc)

        worker = threading.Thread(target=run, daemon=True)
        worker.start()
        _wait_inside_step(self, created, hold)
        self.assertIs(created.readback(), False)     # not halted yet, and a world call is running
        replies = _release_after_the_childs_stop_reply(created, hold)
        self.assertEqual(made.estop("during a step"),
                         {"stop": "builtin:halt", "readback": "builtin:halt", "confirmed": True})
        self.assertEqual(replies[0], {"world_active": True})     # the halt met the step inside the child
        self.assertTrue(wait_for(lambda: created.ping().get("world_active") is False, 5.0))
        worker.join(5.0)
        self.assertIs(created.readback(), True)
        self.assertEqual(errors, [])
        with self.assertRaises(Exception) as refused:
            made.call(STEP, {"ticks": 1, "action": {"values": [0.1, 0.0]}})
        self.assertEqual(code(refused.exception), "MHS.SAFETY.ESTOP_ENGAGED")
        with self.assertRaises(Exception) as seeded:
            made.call(SEED, {"seed": 1})
        self.assertEqual(code(seeded.exception), "MHS.SAFETY.ESTOP_ENGAGED")
        made.reset()
        self.assertIs(created.ping()["halted"], False)
        self.assertEqual(made.call(STEP, {"ticks": 1, "action": {"values": [0.1, 0.0]}})["tick"], 2)

    def test_a_step_past_the_settle_budget_is_an_unreached_safe_state(self) -> None:
        hold = _hold(self)
        profile = {**HELD, "settle_timeout_s": 0.3}
        made, created = bridge(self, profile=profile, hold=str(hold))
        made.call(RESET, {})
        worker = threading.Thread(target=lambda: made.call(STEP, {"ticks": 1, "action": {"values": [0.0, 0.0]}}),
                                 daemon=True)
        worker.start()
        _wait_inside_step(self, created, hold)
        with self.assertRaises(Exception) as caught:
            made.estop("past the budget")
        self.assertEqual(code(caught.exception), "MHS.OUTCOME.UNKNOWN")
        self.assertIn("did not end within", str(caught.exception))
        self.assertEqual(made.safety_status(), {"safe_state": {"achieved": False}})
        self.assertIs(created.readback(), False)     # the step is still inside the hold
        (hold / "release").write_text("go\n", encoding="utf-8")
        self.assertTrue(created.wait_world_idle(3.0))
        worker.join(5.0)
        self.assertIs(created.readback(), True)      # the flag was set; the receipt stayed unreached
        with self.assertRaises(Exception) as refused:
            made.reset()
        self.assertEqual(code(refused.exception), "MHS.SAFETY.RESET_REFUSED")

    def test_a_child_killed_during_a_step_is_a_dead_host(self) -> None:
        hold = _hold(self)
        created = host(self, profile=HALT, hold=str(hold))
        created.reset()
        errors: list[BaseException] = []

        def run() -> None:
            try:
                created.step([0.0, 0.0])
            except BaseException as exc:  # noqa: BLE001
                errors.append(exc)

        threading.Thread(target=run, daemon=True).start()
        _wait_inside_step(self, created, hold)
        os.kill(created.describe()["pid"], signal.SIGKILL)
        self.assertTrue(wait_for(lambda: bool(errors), 5.0))
        self.assertIsInstance(errors[0], HostUnavailable)
        self.assertTrue(errors[0].sent)
        self.assertTrue(wait_for(lambda: created.state()["state"] == "dead"))
        with self.assertRaises(HostUnavailable):
            created.stop()

    def test_builtin_construction_step_and_close_share_one_thread_and_its_finalizers(self) -> None:
        log = _log(self)
        created = host(self, profile=HALT, log=str(log), record_threads=True)
        text = log.read_text(encoding="utf-8")
        for line in (f"construct {WORLD}", f"finalizer construct {WORLD}", "gc off"):
            self.assertIn(line, text, text)
        self.assertNotIn("MainThread", text)
        created.reset()
        created.step([0.0, 0.0])
        text = log.read_text(encoding="utf-8")
        for line in (f"step {WORLD}", f"finalizer step {WORLD}"):
            self.assertIn(line, text, text)
        self.assertEqual(created.close(), "settled")
        text = log.read_text(encoding="utf-8")
        for line in (f"close {WORLD}", f"finalizer close {WORLD}"):
            self.assertIn(line, text, text)

    def test_readback_stays_false_while_a_finalizer_of_the_step_still_runs(self) -> None:
        # Two owners of a finalizer that changes the world after env.step returned: cyclic garbage the step
        # left behind (the collection finds it) and the step's own info (it dies when the host drops the
        # native result).  Either way the world call is not over, so the halt is not confirmed.
        for option in ("finalizer_hold", "info_hold"):
            with self.subTest(owner=option):
                hold = _hold(self)
                created = host(self, profile=HELD, **{option: str(hold)})
                created.reset()
                results: list = []
                errors: list[BaseException] = []

                def run() -> None:
                    try:
                        results.append(created.step([1.0, 0.0]))
                    except BaseException as exc:  # noqa: BLE001
                        errors.append(exc)

                worker = threading.Thread(target=run, daemon=True)
                worker.start()
                self.assertTrue(wait_for(lambda: (hold / "finalizer-entered").is_file(), 30.0))
                self.assertEqual(created.stop(), {"world_active": True})
                self.assertIs(created.readback(), False)
                (hold / "finalizer-release").write_text("go\n", encoding="utf-8")
                self.assertTrue(created.wait_world_idle(30.0))
                worker.join(30.0)
                self.assertEqual(errors, [])
                self.assertEqual(len(results), 1)
                self.assertIs(created.readback(), True)      # only now: nothing of that step can change the world
                created.close()

    def test_a_collection_that_fails_is_an_outcome_and_the_lane_is_idle_again(self) -> None:
        created = host(self, profile=HALT, collect="raise_once")
        created.reset()
        with self.assertRaises(HostAfterEffect) as caught:
            created.step([1.0, 0.0])                     # the step ran; the collection that ends it failed
        self.assertIn("collection", str(caught.exception))
        self.assertIs(created.ping()["world_active"], False)
        self.assertEqual(created.stop(), {"world_active": False})
        self.assertIs(created.readback(), True)
        created.unfence()
        self.assertEqual(created.step([1.0, 0.0])[0][2], 2.0)    # the first step did take effect

    def test_a_close_that_fails_still_finalizes_what_the_environment_owns(self) -> None:
        # An exit, and an AttributeError whose ``obj`` is the environment itself: neither the frames of the
        # exception nor the exception object may keep the environment past the collection on the world lane.
        for how, outcome in (("exit", "settled"), ("attribute", "unsettled")):
            with self.subTest(close=how):
                log = _log(self)
                created = host(self, profile=HALT, log=str(log), own_cycle=True, close=how)
                created.reset()
                # An exit requested by close is a normal end; an error raised by close is not.
                self.assertTrue(created.close().startswith(outcome))
                text = log.read_text(encoding="utf-8")
                self.assertIn(f"finalizer owned {WORLD}", text, text)
                self.assertEqual(text.count("finalizer owned"), 1, text)

    def test_an_exception_that_cannot_be_altered_is_the_outcome_and_the_lane_is_idle(self) -> None:
        log = _log(self)
        created = host(self, profile=HALT, step="frozen", log=str(log))
        created.reset()
        with self.assertRaises(ChildCallError) as caught:
            created.step([1.0, 0.0])
        self.assertIn("_FrozenError", str(caught.exception))
        self.assertIn("the simulator refused", str(caught.exception))
        # The collection that ends the call ran, on the world lane, before the error was sent.
        self.assertIn(f"finalizer frozen-step {WORLD}", log.read_text(encoding="utf-8"))
        self.assertIs(created.ping()["world_active"], False)
        self.assertEqual(created.stop(), {"world_active": False})
        self.assertIs(created.readback(), True)

    def test_a_constructor_that_raises_such_an_exception_fails_the_start(self) -> None:
        log = _log(self)
        created = host(self, profile=HALT, start=False, construct="frozen", log=str(log))
        with self.assertRaisesRegex(HostUnavailable, "could not be built in the simulator host.*_FrozenError"):
            created.start()
        self.assertEqual(created.state()["state"], "failed")
        self.assertIn(f"finalizer frozen-construct {WORLD}", log.read_text(encoding="utf-8"))

    def test_close_finalizes_what_the_environment_owns_on_the_world_lane(self) -> None:
        log = _log(self)
        created = host(self, profile=HALT, log=str(log), own_cycle=True)
        created.reset()
        created.step([0.0, 0.0])
        self.assertNotIn("finalizer owned", log.read_text(encoding="utf-8"))   # alive while the world is
        self.assertEqual(created.close(), "settled")
        text = log.read_text(encoding="utf-8")
        self.assertIn(f"finalizer owned {WORLD}", text, text)
        self.assertEqual(text.count("finalizer owned"), 1, text)

    def test_an_attribute_path_profile_still_constructs_on_the_main_thread(self) -> None:
        log = _log(self)
        created = host(self, log=str(log), record_threads=True, construct="signal")
        text = log.read_text(encoding="utf-8")
        self.assertIn("signal-registered", text)
        self.assertIn("construct MainThread", text)
        self.assertIn("gc on", text)
        self.assertNotIn(f"construct {WORLD}", text)
        self.assertEqual(set(created.ping()), {"fenced", "world_active", "exit_requested", "closed"})
        created.step([0.0, 0.0])
        created.close()
        text = log.read_text(encoding="utf-8")
        self.assertIn(f"step {WORLD}", text)
        self.assertIn(f"close {WORLD}", text)

    def test_a_signal_handler_in_the_factory_fails_on_the_builtin_profile(self) -> None:
        with self.assertRaises(HostUnavailable) as caught:
            host(self, profile=HALT, construct="signal")
        self.assertIn("signal", str(caught.exception).lower())


if __name__ == "__main__":
    unittest.main()
