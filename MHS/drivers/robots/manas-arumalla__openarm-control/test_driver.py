"""Acceptance run of the OpenArm unscrew package: the gate, plus cases for what is specific to this driver.

Add cases, never remove the check_driver call.  The cases run on the fake backend (fake.py): MuJoCo itself is not
installed where the gate runs, so nothing here compares the stand-in with the real engine.  The published fidelity
of that backend is F0.  The real engine's F1 contract is the class's ``fidelity_by_backend["sim"]`` and is not opened
here.
"""

import unittest
from pathlib import Path

from mhs.adapter import close_server, load
from mhs.driver.loader import driver_class
from mhs.testing import check_driver, client_for

HERE = Path(__file__).resolve().parent
ENVELOPE = "MHS.SAFETY.ENVELOPE_VIOLATION"
ESTOP = "MHS.SAFETY.ESTOP_ENGAGED"

#: The served scene has 20 qpos and 20 dof: nine per arm (seven hinges and two finger slides), cap_turn and
#: cap_lift (unscrew_scene.xml:86-87).  qpos order is the kinematic tree: left arm 0-8, right arm 9-17, cap_turn 18,
#: cap_lift 19.  The 17 actuators follow MuJoCo's compile order, not that tree: cap_lift_drive (unscrew_scene.xml:82)
#: is ctrl 0, then the 16 arm actuators (openarm_v20_bimanual.xml:349-365) are ctrl 1-16.
NQ = 20
NU = 17
#: In-range controls in that ctrl order.  cap_lift takes 0.1 m inside 0..0.12, left joint4 takes 1.2 rad (its
#: range starts at 0), the left finger takes 0.4 inside 0..0.7854 and the right finger takes -0.4 inside -0.7854..0.
TARGET = [0.1, 0.1, 0.1, 0.1, 1.2, 0.1, 0.1, 0.1, 0.4, 0.1, 0.1, 1.2, 0.1, 0.1, 0.1, 0.1, -0.4]
MID = [0.05, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.3, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, -0.3]


class DriverGate(unittest.TestCase):
    def test_gate(self) -> None:
        report = check_driver(HERE, backend="fake")
        self.assertEqual(report["failed"], [], report)


class OpenArmUnscrewCases(unittest.TestCase):
    def serve(self):
        server = load(HERE, backend="fake")
        self.addCleanup(close_server, server)
        client = client_for(server)
        device_id = client.hello()["devices"][0]["device_id"]
        session = client.open_session(device_ids=[device_id])["session_id"]
        self.ids = {"device_id": device_id, "session_id": session}
        return client

    def reset(self, client):
        return client.invoke("cap.world.reset.v1", {}, **self.ids)

    def step(self, client, ctrl, ticks=1):
        return client.invoke("cap.world.step.v1", {"ticks": ticks, "action": {"ctrl": list(ctrl)}}, **self.ids)

    def state(self, client):
        return client.read("world", **self.ids)["state"]

    def test_the_model_shape_comes_from_the_card_scene(self) -> None:
        client = self.serve()
        state = self.state(client)
        self.assertEqual((len(state["qpos"]), len(state["qvel"])), (NQ, NQ))
        self.assertEqual(len(state["ctrl"]), NU)
        self.assertEqual(state["timestep_ms"], 2.0)          # unscrew_scene.xml:18
        self.assertEqual(state["tick"], 0)

    def test_a_step_is_bounded_by_the_actuator_control_ranges(self) -> None:
        client = self.serve()
        self.assertEqual(self.reset(client)["status"], "completed")
        self.assertEqual(self.step(client, MID, ticks=2)["status"], "completed")
        self.assertEqual(self.state(client)["tick"], 2)
        # cap_lift, left joint1, left finger, right joint1 and right finger, each outside its own ctrlrange
        for index, value in ((0, 0.13), (1, -3.6), (8, 0.9), (9, 3.6), (16, -0.9)):
            refused = self.step(client, MID[:index] + [value] + MID[index + 1:])
            self.assertEqual(refused["status"], "rejected", (index, value))
            self.assertEqual(refused["error"]["mhs_code"], ENVELOPE, (index, value))
            self.assertEqual(refused["error"]["details"]["path"], f"action.ctrl[{index}]", (index, value))
        self.assertEqual(self.state(client)["tick"], 2)       # the refused steps changed nothing

    def test_the_state_follows_the_control_target(self) -> None:
        client = self.serve()
        self.assertEqual(self.reset(client)["status"], "completed")
        first = self.step(client, TARGET)["output"]["observation"]
        second = self.step(client, TARGET)["output"]["observation"]
        self.assertGreater(first["qpos"][0], 0.0)             # left joint1 (ctrl 1) moves toward 0.1
        self.assertGreater(second["qpos"][0], first["qpos"][0])
        self.assertGreater(first["qpos"][19], 0.0)            # cap_lift (ctrl 0) moves toward 0.1
        self.assertLess(first["qpos"][16], 0.0)               # right finger (ctrl 16) moves toward -0.4
        self.assertEqual(first["qpos"][18], 0.0)              # cap_turn has no actuator
        self.assertAlmostEqual(second["time"], 0.004)         # two ticks of the 2 ms step
        self.assertEqual(self.state(client)["ctrl"], TARGET)

    def test_a_reset_restores_the_model_defaults(self) -> None:
        client = self.serve()
        self.step(client, TARGET, ticks=3)
        receipt = self.reset(client)
        self.assertEqual(receipt["status"], "completed")
        output = receipt["output"]
        self.assertEqual(self.state(client)["tick"], 0)
        self.assertEqual(output["observation"]["qpos"], [0.0] * NQ)
        self.assertEqual(output["observation"]["time"], 0.0)

    def test_the_fidelity_contract_is_published(self) -> None:
        client = self.serve()
        device = client.inspect(self.ids["device_id"])
        fidelity = device["fidelity"]
        self.assertEqual(device["mode"], "simulated")
        # The opened backend is the stand-in, so the published level is F0 (no dynamics).
        self.assertEqual((fidelity["engine"], fidelity["fidelity_level"]),
                         ("analytic:stand-in mujoco module (no physics)", "F0"))
        self.assertEqual((fidelity["timestep_ms"], fidelity["realtime_factor"]), (2.0, 0))
        self.assertEqual((fidelity["clock"], fidelity["reset"]), ("lockstep", "full"))
        self.assertTrue(any("no dynamics" in gap for gap in fidelity["gaps"]))
        self.assertGreaterEqual(len(fidelity["gaps"]), 8)
        # The real simulator's contract is separate and is not the one this fake endpoint serves.
        sim = driver_class(HERE).fidelity_by_backend["sim"]
        self.assertEqual((sim["engine"], sim["fidelity_level"], sim["timestep_ms"]),
                         ("mujoco:openarm_v20_unscrew", "F1", 2.0))
        self.assertEqual(sim["determinism"]["kind"], "exact")
        self.assertTrue(any("contact" in gap for gap in sim["gaps"]))

    def test_the_estop_latches_the_simulation(self) -> None:
        client = self.serve()
        self.assertEqual(self.step(client, MID)["status"], "completed")
        client.estop("test", **self.ids)
        for refused in (self.step(client, MID), self.reset(client)):
            self.assertEqual(refused["error"]["mhs_code"], ESTOP)
        self.assertEqual(self.state(client)["tick"], 1)       # readable, and not advanced


if __name__ == "__main__":
    unittest.main()
