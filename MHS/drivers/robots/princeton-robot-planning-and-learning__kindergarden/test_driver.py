"""Acceptance run of the kindergarden TidyBot package: the gate, plus cases specific to this model.

Add cases, never remove the check_driver call.  The cases run on the fake backend (fake.py): MuJoCo is not installed
where the gate runs, so nothing here compares the stand-in with the engine or with a robot.  The sim contract is
asserted from the class declaration only.
"""

import unittest
from pathlib import Path

from mhs.adapter import close_server, load
from mhs.testing import check_driver, client_for

HERE = Path(__file__).resolve().parent
UNSET = "MHS.SAFETY.LIMITS_UNSET"
ESTOP = "MHS.SAFETY.ESTOP_ENGAGED"
#: derived from the clone's model: 11 actuators, 18 one-coordinate joints and 18 velocities
CTRL = 11
QPOS = 18
QVEL = 18


class DriverGate(unittest.TestCase):
    def test_gate(self) -> None:
        report = check_driver(HERE, backend="fake")
        self.assertEqual(report["failed"], [], report)


class TidyBotCases(unittest.TestCase):
    def serve(self):
        server = load(HERE, backend="fake")
        self.addCleanup(close_server, server)
        client = client_for(server)
        device_id = client.hello()["devices"][0]["device_id"]
        session = client.open_session(device_ids=[device_id])["session_id"]
        self.ids = {"device_id": device_id, "session_id": session}
        return client

    def step(self, client, payload, ticks=1):
        fields = {"ticks": ticks}
        fields.update(payload)
        return client.invoke("cap.world.step.v1", fields, **self.ids)

    def reset(self, client, **fields):
        return client.invoke("cap.world.reset.v1", fields, **self.ids)

    def state(self, client):
        return client.read("world", **self.ids)["state"]

    def test_the_model_shape_is_the_clone(self) -> None:
        client = self.serve()
        state = self.state(client)
        self.assertEqual((len(state["qpos"]), len(state["qvel"]), len(state["ctrl"])), (QPOS, QVEL, CTRL))
        self.assertEqual((state["time_ms"], state["tick"], state["seed"]), (0, 0, 0))
        self.assertEqual(state["timestep_ms"], 2.0)

    def test_a_step_without_action_advances_time(self) -> None:
        client = self.serve()
        receipt = self.step(client, {})
        self.assertEqual(receipt["status"], "completed", receipt)
        state = self.state(client)
        self.assertEqual((state["time_ms"], state["tick"]), (2, 1))
        self.assertTrue(all(value == 0.0 for value in state["qpos"]))

    def test_the_base_controls_are_operator_required(self) -> None:
        client = self.serve()
        receipt = self.step(client, {"action": {"ctrl": [0.0] * CTRL}})
        self.assertEqual(receipt["status"], "rejected", receipt)
        self.assertEqual(receipt["error"]["mhs_code"], UNSET)
        self.assertEqual(self.state(client)["tick"], 0)

    def test_the_example_overlay_admits_a_base_command_inside_it(self) -> None:
        server = load(HERE, backend="fake", site_limits=str(HERE / "site-limits.example.json"))
        self.addCleanup(close_server, server)
        client = client_for(server)
        device_id = client.hello()["devices"][0]["device_id"]
        session = client.open_session(device_ids=[device_id])["session_id"]
        self.ids = {"device_id": device_id, "session_id": session}
        inside = self.step(client, {"action": {"ctrl": [0.0] * CTRL}})
        self.assertEqual(inside["status"], "completed", inside)
        self.assertEqual(self.state(client)["tick"], 1)
        wide = self.step(client, {"action": {"ctrl": [2.0] + [0.0] * (CTRL - 1)}})
        self.assertEqual(wide["status"], "rejected", wide)
        self.assertEqual(wide["error"]["mhs_code"], "MHS.SAFETY.ENVELOPE_VIOLATION")
        arm = self.step(client, {"action": {"ctrl": [0.0] * 3 + [201.0] + [0.0] * (CTRL - 4)}})
        self.assertEqual(arm["status"], "rejected", arm)
        self.assertEqual(arm["error"]["mhs_code"], "MHS.SAFETY.ENVELOPE_VIOLATION")
        self.assertEqual(self.state(client)["tick"], 1)

    def test_reset_restores_the_model_defaults(self) -> None:
        client = self.serve()
        self.assertEqual(self.step(client, {}, ticks=3)["status"], "completed")
        receipt = self.reset(client)
        self.assertEqual(receipt["status"], "completed")
        self.assertEqual(receipt["output"]["seed"], 0)
        state = self.state(client)
        self.assertEqual((state["time_ms"], state["tick"]), (0, 0))
        self.assertTrue(all(value == 0.0 for value in state["qpos"]))
        self.assertTrue(all(value == 0.0 for value in state["qvel"]))
        self.assertTrue(all(value == 0.0 for value in state["ctrl"]))

    def test_the_fake_fidelity_contract_is_published(self) -> None:
        client = self.serve()
        device = client.inspect(self.ids["device_id"])
        fidelity = device["fidelity"]
        self.assertEqual(device["mode"], "simulated")
        self.assertEqual((fidelity["engine"], fidelity["fidelity_level"]), ("mujoco", "F0"))
        self.assertEqual(fidelity["determinism"]["kind"], "exact")
        self.assertEqual(fidelity["determinism"]["seed_control"], "none")
        self.assertEqual((fidelity["timestep_ms"], fidelity["realtime_factor"], fidelity["clock"]), (2.0, 0, "lockstep"))
        self.assertEqual((fidelity["reset"], fidelity["snapshot_restore"]), ("full", True))
        self.assertGreaterEqual(len(fidelity["gaps"]), 5)

    def test_the_sim_fidelity_contract_is_declared(self) -> None:
        from mhs.driver.loader import driver_class

        sim = driver_class(HERE).fidelity_by_backend["sim"]
        self.assertEqual((sim["engine"], sim["fidelity_level"]), ("mujoco", "F1"))
        self.assertEqual(sim["determinism"]["kind"], "exact")
        self.assertEqual(sim["determinism"]["seed_control"], "none")
        self.assertEqual((sim["timestep_ms"], sim["realtime_factor"], sim["clock"]), (2.0, 0, "lockstep"))
        self.assertEqual((sim["reset"], sim["snapshot_restore"]), ("full", True))
        self.assertGreaterEqual(len(sim["gaps"]), 5)
        self.assertIn("tidybot.xml", driver_class(HERE).model_path)

    def test_the_estop_latches_the_simulation(self) -> None:
        client = self.serve()
        self.assertEqual(self.step(client, {})["status"], "completed")
        client.estop("test", **self.ids)
        for refused in (self.step(client, {}), self.reset(client)):
            self.assertEqual(refused["status"], "rejected")
            self.assertEqual(refused["error"]["mhs_code"], ESTOP)
        self.assertEqual(self.state(client)["tick"], 1)


if __name__ == "__main__":
    unittest.main()
