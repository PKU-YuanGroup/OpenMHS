"""G5 compares the fidelity contract a sim backend publishes with the fake's.

The fake contract is the one already rendered into the default reference. The sim contract is the one rendered from
the simulator the gate already opened. These tests drive ``run_check`` (G3 and G5) on a tutorial copy, so deleting
the call in ``_g5`` fails them. No third-party simulator is imported.
"""
from __future__ import annotations

import copy
import json
import unittest

from mhs.driver.check import stable_digest
from tests.driver import gate_support as gs

GATES = ["G3", "G5"]
SHARED = "G5.FIDELITY_SHARED"
UNREAD = "G5.FIDELITY_UNREAD"
FIDELITY = ("{'engine': 'shared-placeholder', 'fidelity_level': 'F1', "
            "'determinism': {'kind': 'seeded', 'seed_control': 'parameter'}, "
            "'timestep_ms': 0, 'realtime_factor': 0, 'clock': 'lockstep', 'reset': 'full', "
            "'snapshot_restore': False, "
            "'gaps': ['a kinematic placeholder; the fake does not integrate upstream dynamics']}")
UPSTREAM = (
    "class World:\n"
    "    def __init__(self):\n"
    "        self.action_space = self.observation_space = None\n\n"
    "    def reset(self, seed=None, options=None):\n"
    "        return [0.0], {}\n\n"
    "    def step(self, action):\n"
    "        return [0.0], 0.0, False, False, {}\n\n"
    "    def close(self):\n"
    "        pass\n")
WORLDS = (
    "class Box:\n"
    "    def __init__(self, low, high):\n"
    "        self.low, self.high, self.shape, self.dtype = list(low), list(high), (len(low),), 'float32'\n\n\n"
    "class FakeWorld:\n"
    "    def __init__(self, **_options):\n"
    "        self.action_space = Box([-0.5, -0.5], [0.5, 0.5])\n"
    "        self.observation_space = Box([-10.0], [10.0])\n\n"
    "    def reset(self, seed=None, options=None):\n"
    "        return [0.0], {}\n\n"
    "    def step(self, action):\n"
    "        return [0.0], 0.0, False, False, {}\n\n"
    "    def close(self):\n"
    "        pass\n\n\n"
    "class SimWorld(FakeWorld):\n"
    "    pass\n\n\n"
    "class Broken:\n"
    "    def __init__(self, **_options):\n"
    "        raise RuntimeError('stand-in refused')\n")


def _codes(report, gate="G5"):
    return [finding["code"] for item in report["gates"] if item["id"] == gate for finding in item["findings"]]


def _message(report, code):
    return next(finding["message"] for item in report["gates"] if item["id"] == "G5"
                for finding in item["findings"] if finding["code"] == code)


def _driver(backends: str, *, header: str = "", extra: str = "") -> str:
    return (header + "from mhs.driver import GymnasiumDriver\n\n\n"
            "class Twin(GymnasiumDriver):\n"
            "    device_id = 'twin'\n"
            "    env_id = 'Twin-v0'\n"
            "    native = 'thermo.twin:World'\n"
            f"    backends = {backends}\n"
            "    safe_state = 'the simulation stops advancing'\n"
            f"    fidelity = {FIDELITY}\n" + extra)


def _package(test, backends: str, *, header: str = "", extra: str = "", regenerate: bool = True):
    directory = gs.copy_tutorial(test)
    (directory / "vendor" / "thermo" / "twin.py").write_text(UPSTREAM, encoding="utf-8")
    (directory / "fake.py").write_text(WORLDS, encoding="utf-8")
    (directory / "driver.py").write_text(_driver(backends, header=header, extra=extra), encoding="utf-8")
    gs.edit_json(directory, "task.json", family="gymnasium", helper="GymnasiumDriver", decision="family-config",
                 safety={"expected_mode": "simulated", "risk_floor": "R0", "limit_hints": []},
                 entry_symbols=[{"symbol": "thermo.twin:World", "file": "thermo/twin.py", "line": 1,
                                 "confidence": "override"}])
    if regenerate:
        gs.regenerate(directory)
    return directory


def _check(directory, backend):
    return gs.check(directory, gates=GATES, backend=backend)


class SharedFidelityGateTests(unittest.TestCase):
    def test_a_shared_contract_warns_on_sim_and_not_on_fake(self) -> None:
        directory = _package(self, "{'fake': '.fake:FakeWorld', 'sim': '.fake:SimWorld'}")
        sim = _check(directory, "sim")
        fake = _check(directory, "fake")
        self.assertTrue(sim["passed"], gs.findings(sim))
        self.assertEqual(gs.statuses(sim)["G5"], "warn")
        self.assertIn(SHARED, _codes(sim))
        self.assertEqual([finding["severity"] for item in sim["gates"] if item["id"] == "G5"
                          for finding in item["findings"] if finding["code"] == SHARED], ["warning"])
        message = _message(sim, SHARED)
        self.assertIn("fake", message)
        self.assertIn("sim", message)
        self.assertIn("agent", message)
        self.assertIn("fidelity_level 'F1'", message)
        self.assertIn("engine 'shared-placeholder'", message)
        self.assertIn("fidelity_by_backend", message)
        self.assertIn("MHS/sdk/docs/driver-authoring.md", message)
        self.assertNotIn(SHARED, _codes(fake))
        self.assertNotIn(UNREAD, _codes(fake))

    def test_fidelity_by_backend_and_a_gap_split_do_not_warn(self) -> None:
        shared = _package(self, "{'fake': '.fake:FakeWorld', 'sim': '.fake:SimWorld'}")
        self.assertIn(SHARED, _codes(_check(shared, "sim")))
        # Only the gap list differs, so a comparison that dropped a field would still warn.
        split = _package(self, "{'fake': '.fake:FakeWorld', 'sim': '.fake:SimWorld'}",
                         extra="    fidelity_by_backend = {'sim': {'gaps': "
                               "['the sim backend integrates the declared model']}}\n")
        report = _check(split, "sim")
        self.assertTrue(report["passed"], gs.findings(report))
        self.assertNotIn(SHARED, _codes(report))
        self.assertNotIn(UNREAD, _codes(report))

    def test_the_same_factory_does_not_warn_and_two_factories_do(self) -> None:
        different = _package(self, "{'fake': '.fake:FakeWorld', 'sim': '.fake:SimWorld'}")
        self.assertIn(SHARED, _codes(_check(different, "sim")))
        same_string = _package(self, "{'fake': '.fake:FakeWorld', 'sim': '.fake:FakeWorld'}")
        report = _check(same_string, "sim")
        self.assertTrue(report["passed"], gs.findings(report))
        self.assertNotIn(SHARED, _codes(report))
        self.assertNotIn(UNREAD, _codes(report))
        header = ("from .fake import FakeWorld\n\n\n"
                  "def make_world(**_options):\n"
                  "    return FakeWorld()\n\n\n")
        same_object = _package(self, "{'fake': make_world, 'sim': make_world}", header=header)
        report = _check(same_object, "sim")
        self.assertTrue(report["passed"], gs.findings(report))
        self.assertNotIn(SHARED, _codes(report))
        self.assertNotIn(UNREAD, _codes(report))
        two = ("from .fake import FakeWorld\n\n\n"
               "def make_fake(**_options):\n"
               "    return FakeWorld()\n\n\n"
               "def make_sim(**_options):\n"
               "    return FakeWorld()\n\n\n")
        split_factories = _package(self, "{'fake': make_fake, 'sim': make_sim}", header=two)
        self.assertIn(SHARED, _codes(_check(split_factories, "sim")))

    def test_the_stable_digest_includes_the_warning(self) -> None:
        directory = _package(self, "{'fake': '.fake:FakeWorld', 'sim': '.fake:SimWorld'}")
        report = _check(directory, "sim")
        self.assertIn(SHARED, _codes(report))
        stripped = copy.deepcopy(report)
        gate = next(item for item in stripped["gates"] if item["id"] == "G5")
        self.assertEqual(gate["status"], "warn")
        gate["findings"] = [finding for finding in gate["findings"] if finding["code"] != SHARED]
        self.assertEqual(gate["status"], "warn")  # status held, so the digest change is the finding itself
        self.assertNotEqual(stable_digest(report), stable_digest(stripped))
        fake = _check(directory, "fake")
        self.assertNotIn(SHARED, json.dumps(fake))

    def test_an_unreadable_fake_warns_and_is_not_a_pass(self) -> None:
        broken = _package(self, "{'fake': '.fake:Broken', 'sim': '.fake:SimWorld'}", regenerate=False)
        sim = _check(broken, "sim")
        self.assertIn("G5.RENDER", _codes(sim))
        self.assertIn(UNREAD, _codes(sim))
        self.assertNotIn(SHARED, _codes(sim))
        message = _message(sim, UNREAD)
        self.assertIn("This is not a pass.", message)
        self.assertIn("stand-in refused", message)
        fake = _check(broken, "fake")
        self.assertNotIn(UNREAD, _codes(fake))
        self.assertNotIn(SHARED, _codes(fake))
        outside = _package(self, "{'fake': 'not_a_real_upstream.sim:World', 'sim': '.fake:SimWorld'}",
                           regenerate=False)
        report = _check(outside, "sim")
        self.assertIn(UNREAD, _codes(report))
        self.assertNotIn(SHARED, _codes(report))
        self.assertIn("does not import", _message(report, UNREAD))
        omitted = _package(self, "{'sim': '.fake:SimWorld'}", regenerate=False)
        report = _check(omitted, "sim")
        self.assertIn(UNREAD, _codes(report))
        self.assertNotIn(SHARED, _codes(report))
        self.assertIn("default factory", _message(report, UNREAD))
        self.assertIn("This is not a pass.", _message(report, UNREAD))

    def test_a_direct_driver_without_an_open_simulator_is_unread(self) -> None:
        directory = gs.copy_tutorial(self)
        gs.edit(directory, "driver.py", 'mode = "hardware"', 'mode = "simulated"')
        gs.edit(directory, "driver.py",
                'backends = {"hardware": ".native:connect", "fake": ".fake:FakeController"}',
                "backends = {'fake': '.fake:FakeController', 'sim': '.fake:SimController'}\n"
                "    fidelity = {'engine': 'class-contract', 'fidelity_level': 'F0', "
                "'determinism': {'kind': 'none', 'seed_control': 'none'}, 'timestep_ms': 0, "
                "'realtime_factor': 0, 'clock': 'lockstep', 'reset': 'full', "
                "'snapshot_restore': False, 'gaps': ['class contract']}")
        fake = (directory / "fake.py").read_text(encoding="utf-8")
        (directory / "fake.py").write_text(fake + "\n\nclass SimController(FakeController):\n    pass\n",
                                           encoding="utf-8")
        gs.edit_json(directory, "task.json",
                     safety={"expected_mode": "simulated", "risk_floor": "R2", "limit_hints": ["MANUAL.md:9"]})
        gs.regenerate(directory)
        sim = _check(directory, "sim")
        self.assertTrue(sim["passed"], gs.findings(sim))
        self.assertIn(UNREAD, _codes(sim))
        self.assertNotIn(SHARED, _codes(sim))
        self.assertIn("This is not a pass.", _message(sim, UNREAD))
        self.assertIn("fidelity_by_backend", _message(sim, UNREAD))
        fake_report = _check(directory, "fake")
        self.assertNotIn(UNREAD, _codes(fake_report))
        self.assertNotIn(SHARED, _codes(fake_report))


if __name__ == "__main__":
    unittest.main()
