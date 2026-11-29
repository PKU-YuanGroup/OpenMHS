"""Acceptance run of the unitree_sim package: the gate, plus cases for what is specific to this driver.

Add cases, never remove the check_driver call.  The cases run on the fake backend (fake.py): MuJoCo itself is not
installed where the gate runs, so nothing here compares the stand-in with the real engine.
"""

import unittest
from pathlib import Path

from mhs.adapter import close_server, load
from mhs.testing import check_driver, client_for

HERE = Path(__file__).resolve().parent
ENVELOPE = "MHS.SAFETY.ENVELOPE_VIOLATION"
ESTOP = "MHS.SAFETY.ESTOP_ENGAGED"
NQ = 19          # 7 qpos of the free base (a1.xml:42) plus 12 hinge joints (a1.xml:45-123)
NV = 18          # 6 qvel of the free base plus 12 hinge joints
NU = 12          # 12 position actuators, one per hinge joint (a1.xml:126-139)
#: The model defaults that mj_resetData restores: the torso starts at z=0.45 (a1.xml:36), identity quaternion,
#: and every hinge at 0.  This is test data read from the model, not a Fact or a Limit.
QPOS0 = [0.0, 0.0, 0.45, 1.0, 0.0, 0.0, 0.0] + [0.0] * 12
#: An in-range control vector: (hip, thigh, calf) repeated for FR, FL, RR and RL.  Test data.
MID = [0.0, 0.0, -1.5] * 4
TARGET = [0.5, 1.0, -1.0] * 4


class DriverGate(unittest.TestCase):
    def test_gate(self) -> None:
        report = check_driver(HERE, backend="fake")
        self.assertEqual(report["failed"], [], report)


class UnitreeA1Cases(unittest.TestCase):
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

    def test_the_card_models_exist_in_the_clone(self) -> None:
        clone = HERE.parents[3] / "robots" / "vikashplus" / "unitree_sim"
        for name in ("a1.xml", "aliengo.xml", "laikago.xml"):
            self.assertTrue((clone / name).is_file(), name)

    def test_the_model_shape_comes_from_the_card_model(self) -> None:
        client = self.serve()
        state = self.state(client)
        self.assertEqual((len(state["qpos"]), len(state["qvel"])), (NQ, NV))
        self.assertEqual(len(state["ctrl"]), NU)
        self.assertEqual(state["timestep_ms"], 2.0)          # the model sets no timestep: the library default
        self.assertEqual(state["tick"], 0)
        self.assertEqual(state["qpos"], QPOS0)
        self.assertEqual(state["time_ms"], 0)

    def test_a_step_is_bounded_by_the_actuator_control_ranges(self) -> None:
        client = self.serve()
        self.assertEqual(self.reset(client)["status"], "completed")
        self.assertEqual(self.step(client, MID, ticks=2)["status"], "completed")
        self.assertEqual(self.state(client)["tick"], 2)
        # one out-of-range value per joint kind: above the hip and thigh maxima, above the calf maximum, and
        # below a hip minimum (a1.xml:127-138)
        for index, value in ((0, 0.9), (1, 4.3), (2, -0.5), (5, -3.0)):
            refused = self.step(client, MID[:index] + [value] + MID[index + 1:])
            self.assertEqual(refused["status"], "rejected", (index, value))
            self.assertEqual(refused["error"]["mhs_code"], ENVELOPE, (index, value))
            self.assertEqual(refused["error"]["details"]["path"], f"action.ctrl[{index}]", (index, value))
        self.assertEqual(self.state(client)["tick"], 2)       # the refused steps changed nothing

    def test_the_state_follows_the_control_target(self) -> None:
        client = self.serve()
        first = self.step(client, TARGET)["output"]["observation"]
        second = self.step(client, TARGET)["output"]["observation"]
        self.assertNotEqual(first["qpos"], second["qpos"])
        self.assertEqual(second["time"], 0.004)              # two ticks of the 2 ms step
        self.assertGreater(second["qpos"][7], 0.0)           # FR_hip moves toward its positive target

    def test_a_reset_restores_the_model_defaults(self) -> None:
        client = self.serve()
        self.step(client, TARGET, ticks=3)
        self.assertEqual(self.reset(client)["status"], "completed")
        output = self.reset(client)["output"]
        self.assertEqual(self.state(client)["tick"], 0)
        self.assertEqual(output["observation"]["qpos"], QPOS0)
        self.assertEqual(output["observation"]["time"], 0.0)

    def test_the_fidelity_contract_is_published(self) -> None:
        client = self.serve()
        device = client.inspect(self.ids["device_id"])
        fidelity = device["fidelity"]
        self.assertEqual(device["mode"], "simulated")
        # The gate serves the fake backend: its contract is the stand-in's F0, not the real simulator's F1
        # (driver.py fidelity_by_backend["sim"]).
        self.assertTrue(fidelity["engine"].startswith("analytic:"), fidelity["engine"])
        self.assertEqual(fidelity["fidelity_level"], "F0")
        self.assertEqual((fidelity["realtime_factor"], fidelity["clock"]), (0, "lockstep"))
        self.assertEqual(fidelity["timestep_ms"], 2.0)
        self.assertEqual((fidelity["reset"], fidelity["snapshot_restore"]), ("full", True))
        self.assertGreaterEqual(len(fidelity["gaps"]), 4)
        self.assertIn("absence of dynamics", fidelity["gaps"][0])

    def test_the_estop_latches_the_simulation(self) -> None:
        client = self.serve()
        self.assertEqual(self.step(client, MID)["status"], "completed")
        client.estop("test", **self.ids)
        for refused in (self.step(client, MID), self.reset(client)):
            self.assertEqual(refused["error"]["mhs_code"], ESTOP)
        self.assertEqual(self.state(client)["tick"], 1)       # readable, and not advanced


if __name__ == "__main__":
    unittest.main()
