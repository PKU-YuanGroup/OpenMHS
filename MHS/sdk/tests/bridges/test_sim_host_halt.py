"""The built-in halt of the isolated simulator host: a declared stop that lives in the child.

Real child processes, the synthetic environment in :mod:`tests.bridges.sim_host_fixture`. An attribute-path profile
is compared with ``origin/main`` in memory (``notes`` and ``descriptor``) and is also covered by the untouched cases
in :mod:`tests.bridges.test_sim_host`.
"""
from __future__ import annotations

import os
import shutil
import signal
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

from mhs.bridge import sim_host
from mhs.bridge.sim_host import HostFenced, HostUnavailable, ProcessProfile, ProcessProfileError
from mhs.driver.families import GymnasiumDriver
from mhs.driver.spec import DriverDefinitionError

from tests.bridges.test_sim_host import PROFILE, RESET, STEP, bridge, code, host, wait_for

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORLD = "mhs-sim-host-world"
HALT = {
    "mode": "isolated_process_v1", "reset_kwargs": ["seed", "options"],
    "start_timeout_s": 20.0, "step_timeout_s": 2.0, "reset_timeout_s": 2.0, "close_timeout_s": 3.0,
    "stop": {"builtin": "halt"}, "readback": {"builtin": "halt"},
    "stop_timeout_s": 1.0, "settle_timeout_s": 2.0,
}
SEED = "cap.world.seed.v1"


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


def _release_once_fenced(created, hold: Path) -> None:
    """Write the release file once the endpoint has fenced the host.

    ``state()`` is local: a ping would occupy the control lane the stop itself needs. The child's own fence is
    what :meth:`test_readback_stays_false_until_the_step_in_flight_returns` waits on, through ``stop``'s reply.
    """

    def release() -> None:
        if wait_for(lambda: created.state().get("fenced") is True, 5.0):
            (hold / "release").write_text("go\n", encoding="utf-8")

    threading.Thread(target=release, daemon=True).start()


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

    def test_an_attribute_path_profile_matches_origin_main(self) -> None:
        # Differential: load origin/main's sim_host.py and compare the public profile text. The existing
        # attribute-path cases in test_sim_host.py are unchanged and must keep passing.
        import sys
        import types
        source = subprocess.check_output(
            ["git", "show", "origin/main:MHS/sdk/src/mhs/bridge/sim_host.py"], cwd=ROOT, text=True)
        module = types.ModuleType("sim_host_origin_main")
        module.__file__ = str(sim_host.__file__)
        sys.modules[module.__name__] = module
        self.addCleanup(sys.modules.pop, module.__name__, None)
        exec(compile(source, module.__file__, "exec"), module.__dict__)  # noqa: S102 - the pinned main module
        old = module.ProcessProfile.resolve(PROFILE)
        new = ProcessProfile.resolve(PROFILE)
        self.assertIsNone(new.stop_builtin)
        self.assertEqual(new.notes(), old.notes())
        self.assertEqual(new.descriptor(), old.descriptor())
        self.assertEqual(new.readback_label, old.readback_label)
        self.assertNotIn("builtin:halt", " ".join(new.notes()))


class BuiltinHostTests(unittest.TestCase):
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
        created = host(self, profile=HALT, hold=str(hold))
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
        made, created = bridge(self, profile=HALT, hold=str(hold))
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
        _release_once_fenced(created, hold)
        self.assertEqual(made.estop("during a step"),
                         {"stop": "builtin:halt", "readback": "builtin:halt", "confirmed": True})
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
        profile = {**HALT, "settle_timeout_s": 0.3}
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
