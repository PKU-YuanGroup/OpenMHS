"""Acceptance run of the Gym Aloha package: the gate, plus cases for what is specific to this driver.

The cases run on the fake backend (fake.py): gymnasium, dm_control and MuJoCo are not installed where the fake gate
runs, so nothing here opens the real simulator.  The fake's success rule and its 4 x 4 x 3 stand-in image are test
data, not facts about the clone.  The lossless-envelope case uses a stdlib stand-in for the NumPy array, so it also
runs without NumPy.
"""

import base64
import importlib.util
import unittest
from pathlib import Path

from mhs.adapter import close_server, load
from mhs.testing import check_driver, client_for

HERE = Path(__file__).resolve().parent
ENVELOPE = "MHS.SAFETY.ENVELOPE_VIOLATION"
ESTOP = "MHS.SAFETY.ESTOP_ENGAGED"
PRECONDITION = "MHS.DEVICE.PRECONDITION_UNMET"
ZERO_ACTION = [0.0] * 14
SUCCESS_ACTION = [0.0] * 14
SUCCESS_ACTION[0] = 0.9
SUCCESS_ACTION[6] = 0.9


def _load_driver_module():
    """Load the package's driver.py by path (it imports only mhs and the standard library)."""
    spec = importlib.util.spec_from_file_location("aloha_driver_under_test", HERE / "driver.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Dtype:
    kind = "u"
    str = "|u1"


class _Array:
    """A tiny stdlib stand-in for a NumPy array (size, dtype, shape and tobytes)."""

    def __init__(self, data):
        self._data = bytes(data)
        self.size = len(self._data)
        self.dtype = _Dtype()
        self.shape = (len(self._data),)

    def tobytes(self):
        return self._data


class DriverGate(unittest.TestCase):
    def test_gate(self) -> None:
        report = check_driver(HERE, backend="fake")
        self.assertEqual(report["failed"], [], report)


class AlohaCases(unittest.TestCase):
    def serve(self):
        server = load(HERE, backend="fake")
        self.addCleanup(close_server, server)
        client = client_for(server)
        device_id = client.hello()["devices"][0]["device_id"]
        session = client.open_session(device_ids=[device_id])["session_id"]
        self.ids = {"device_id": device_id, "session_id": session}
        return client

    def reset(self, client, **fields):
        return client.invoke("cap.world.reset.v1", fields, **self.ids)

    def step(self, client, values, ticks=1):
        return client.invoke("cap.world.step.v1", {"ticks": ticks, "action": {"values": values}}, **self.ids)

    def state(self, client):
        return client.read("world", **self.ids)["state"]

    def test_the_action_space_is_the_limit(self) -> None:
        client = self.serve()
        self.assertEqual(self.step(client, ZERO_ACTION)["status"], "completed")
        high = list(ZERO_ACTION)
        high[0] = 1.5
        low = list(ZERO_ACTION)
        low[13] = -1.5
        for values in (high, low):
            refused = self.step(client, values)
            self.assertEqual(refused["status"], "rejected", values)
            self.assertEqual(refused["error"]["mhs_code"], ENVELOPE, values)
        self.assertEqual(self.state(client)["tick"], 1)                  # the refused steps changed nothing

    def test_the_first_step_returns_the_fake_observation_and_flags(self) -> None:
        client = self.serve()
        receipt = self.step(client, ZERO_ACTION)
        self.assertEqual(receipt["status"], "completed")
        output = receipt["output"]
        observation = output["observation"]
        self.assertEqual(list(observation), ["top"])
        self.assertEqual(len(observation["top"]["values"]), 4)            # stand-in rows, not the 480 x 640 device image
        self.assertEqual((output["reward"], output["tick"]), (0.0, 1))
        self.assertEqual((output["terminated"], output["truncated"]), (False, False))

    def test_a_seed_repeats_the_fake_trajectory(self) -> None:
        def trajectory(seed):
            client = self.serve()                                  # a fresh world: the hash counts episodes
            self.assertEqual(self.reset(client, seed=seed)["output"]["seed"], seed)
            hashes = []
            for values in (ZERO_ACTION, SUCCESS_ACTION, ZERO_ACTION, SUCCESS_ACTION):
                hashes.append(self.step(client, values)["output"]["state_hash"])
            return hashes

        first = trajectory(11)
        self.assertEqual(trajectory(11), first)
        self.assertNotEqual(trajectory(12), first)

    def test_the_seed_class_sets_the_next_reset(self) -> None:
        client = self.serve()
        self.assertEqual(client.invoke("cap.world.seed.v1", {"seed": 21}, **self.ids)["output"]["accepted"], True)
        first = self.reset(client)["output"]
        self.assertEqual(first["seed"], 21)
        self.assertEqual(self.reset(client, seed=21)["output"]["observation"], first["observation"])

    def test_the_fake_reaches_success_after_four_action_steps(self) -> None:
        client = self.serve()
        self.assertEqual(self.reset(client, seed=1)["status"], "completed")
        output = None
        for expected in (1.0, 2.0, 3.0, 4.0):
            receipt = self.step(client, SUCCESS_ACTION)
            self.assertEqual(receipt["status"], "completed", expected)
            output = receipt["output"]
            self.assertEqual(output["reward"], expected)
        self.assertEqual(output["terminated"], True)
        self.assertEqual(output["truncated"], False)
        state = self.state(client)
        self.assertEqual(state["info"]["is_success"], True)
        ended = self.step(client, SUCCESS_ACTION)
        self.assertEqual((ended["status"], ended["error"]["mhs_code"]), ("failed", PRECONDITION))

    def test_an_episode_is_truncated_at_300_steps(self) -> None:
        client = self.serve()
        self.assertEqual(self.reset(client, seed=4)["status"], "completed")
        receipt = self.step(client, ZERO_ACTION, ticks=300)
        self.assertEqual(receipt["status"], "completed")
        output = receipt["output"]
        # the registration's max_episode_steps=300 is the time limit (gym_aloha/__init__.py:6), not AlohaEnv's flag
        self.assertEqual((output["tick"], output["terminated"], output["truncated"]), (300, False, True))
        ended = self.step(client, ZERO_ACTION)
        self.assertEqual((ended["status"], ended["error"]["mhs_code"]), ("failed", PRECONDITION))
        self.assertEqual(self.reset(client, seed=4)["status"], "completed")
        self.assertEqual(self.state(client)["tick"], 0)

    def test_the_fidelity_contract_is_published(self) -> None:
        client = self.serve()
        device = client.inspect(self.ids["device_id"])
        fidelity = device["fidelity"]
        self.assertEqual(device["mode"], "simulated")
        # the served contract is the fake's: the class-level fidelity describes the F0 stand-in
        self.assertIn("pure-Python kinematic fake", fidelity["engine"])
        self.assertEqual(fidelity["fidelity_level"], "F0")
        self.assertEqual(fidelity["determinism"]["kind"], "seeded")
        self.assertEqual((fidelity["timestep_ms"], fidelity["realtime_factor"], fidelity["clock"]), (0.0, 0, "lockstep"))
        self.assertEqual((fidelity["reset"], fidelity["snapshot_restore"]), ("full", False))
        self.assertGreaterEqual(len(fidelity["gaps"]), 6)
        # the real simulator's contract is published only by the sim backend
        driver = _load_driver_module()
        self.assertEqual(driver.Aloha.env_module, "gym_aloha")
        sim = driver.Aloha.fidelity_by_backend["sim"]
        self.assertEqual(sim["engine"], "gym_aloha:AlohaInsertion-v0 (dm_control MuJoCo)")
        self.assertEqual((sim["fidelity_level"], sim["timestep_ms"]), ("F1", 20.0))
        self.assertEqual(sim["determinism"]["kind"], "statistical")
        self.assertEqual(callable(driver.Aloha.backends["sim"]), True)

    def test_large_observations_are_carried_losslessly(self) -> None:
        driver = _load_driver_module()
        payload = bytes(range(256)) * 8                              # 2048 values, at or above the envelope threshold
        encoded = driver._lossless({"top": _Array(payload)})
        envelope = encoded["top"]
        self.assertEqual(envelope["encoding"], "base64")
        self.assertEqual((envelope["dtype"], envelope["shape"]), ("|u1", [2048]))
        self.assertEqual(base64.b64decode(envelope["data"]), payload)
        small = _Array(b"\x01\x02")                                  # below the threshold: unchanged
        self.assertIs(driver._lossless({"top": small})["top"], small)

    def test_the_estop_latches_the_simulation(self) -> None:
        client = self.serve()
        self.assertEqual(self.step(client, ZERO_ACTION)["status"], "completed")
        client.estop("test", **self.ids)
        for refused in (self.step(client, ZERO_ACTION), self.reset(client, seed=1)):
            self.assertEqual(refused["error"]["mhs_code"], ESTOP)
        self.assertEqual(self.state(client)["tick"], 1)                  # readable, and not advanced


if __name__ == "__main__":
    unittest.main()
