"""Acceptance run of the AV-ALOHA gym_guided_vision InsertPeg package: the gate plus driver-specific cases.

The cases run on the fake backend (fake.py) and do not import gym_guided_vision, MuJoCo or dm_control, so
nothing here opens the real simulator.
"""

import importlib.util
import unittest
from pathlib import Path

from mhs.adapter import close_server, load
from mhs.testing import check_driver, client_for

HERE = Path(__file__).resolve().parent
ESTOP = "MHS.SAFETY.ESTOP_ENGAGED"
INPUT_INVALID = "MHS.CAPABILITY.INPUT_INVALID"
CAMERAS = {
    "zed_cam_left",
    "zed_cam_right",
    "wrist_cam_left",
    "wrist_cam_right",
    "overhead_cam",
    "worms_eye_cam",
}


def _load_module(name, filename):
    """Load one package file by path."""
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_driver_module():
    """Load the package's driver.py by path (it imports only mhs and the standard library)."""
    return _load_module("av_aloha_driver_under_test", "driver.py")


def _load_fake_module():
    """Load fake.py by path. The sim-limit case uses it as a supplied native and does not import the clone."""
    return _load_module("av_aloha_fake_under_test", "fake.py")


class _Clock:
    """Stand-in physics clock: 2 ms timestep and a zero clock, the timing profile's two reads."""

    class model:
        class opt:
            timestep = 0.002

    class data:
        time = 0.0


class _Physics:
    """Stand-in for the dm_control Physics object read by the timing profile."""

    def __init__(self):
        self._contexts = None
        self.freed = False

    def _free_rendering_contexts(self):
        self._contexts = None
        self.freed = True


class _BaseEnv:
    """A stand-in for InsertPegEnv: the private _physics plus Gymnasium's unwrapped."""

    def __init__(self):
        self._physics = _Physics()
        self.action_space = object()
        self.observation_space = object()
        self.closed = False

    @property
    def unwrapped(self):
        return self

    def close(self):
        self.closed = True


class _OuterEnv:
    """A stand-in for a Gymnasium wrapper: it exposes unwrapped but not the private _physics."""

    def __init__(self, env):
        self.env = env
        self.action_space = env.action_space
        self.observation_space = env.observation_space

    @property
    def unwrapped(self):
        return self.env.unwrapped

    def get_wrapper_attr(self, name):
        if hasattr(self.env, name):
            return getattr(self.env, name)
        raise AttributeError(name)

class DriverGate(unittest.TestCase):
    def test_gate(self) -> None:
        report = check_driver(HERE, backend="fake")
        self.assertEqual(report["failed"], [], report)


class InsertPegCases(unittest.TestCase):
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

    def test_reset_returns_the_upstream_observation_layout(self) -> None:
        client = self.serve()
        receipt = self.reset(client, seed=3)
        self.assertEqual(receipt["status"], "completed", receipt)
        observation = receipt["output"]["observation"]
        self.assertEqual(set(observation), {"pixels", "agent_pos"})
        self.assertEqual(set(observation["pixels"]), CAMERAS)
        for camera in CAMERAS:
            frame = observation["pixels"][camera]["frame"]
            # env.py:66-85: uint8 (480, 640, 3), served as a descriptor; the bytes are a zero placeholder
            self.assertEqual((frame["shape"], frame["dtype"]), ([480, 640, 3], "uint8"), camera)
            self.assertNotIn("values", observation["pixels"][camera])
        self.assertEqual(len(observation["agent_pos"]["values"]), 21)

    def test_step_applies_the_21_value_action_layout(self) -> None:
        client = self.serve()
        # inside every cited element bound: joints stay under the narrowest ctrlrange and grippers stay in 0..1
        values = [round(0.01 * (index + 1), 4) for index in range(21)]
        receipt = self.step(client, values)
        self.assertEqual(receipt["status"], "completed", receipt)
        output = receipt["output"]
        self.assertEqual(output["tick"], 1)
        self.assertEqual(output["reward"], 0.0)
        self.assertEqual((output["terminated"], output["truncated"]), (False, False))
        # fake.py writes the same slices as GuidedVisionEnv.step (env.py:204-215), so the observation echoes them
        self.assertEqual(output["observation"]["agent_pos"]["values"], values)
        self.assertEqual(self.state(client)["tick"], 1)

    def test_a_step_without_an_action_is_refused(self) -> None:
        client = self.serve()
        refused = client.invoke("cap.world.step.v1", {"ticks": 1}, **self.ids)
        self.assertEqual(refused["status"], "rejected", refused)
        self.assertEqual(refused["error"]["mhs_code"], INPUT_INVALID)

    def test_an_action_of_the_wrong_length_is_refused(self) -> None:
        client = self.serve()
        for values in ([0.0] * 20, [0.0] * 22):
            refused = self.step(client, values)
            self.assertEqual(refused["status"], "rejected", values)
            self.assertEqual(refused["error"]["mhs_code"], INPUT_INVALID, values)
        self.assertEqual(self.state(client)["tick"], 0)        # the refused steps changed nothing

    def test_the_seed_action_sets_the_next_reset(self) -> None:
        client = self.serve()
        self.assertEqual(self.reset(client, seed=7)["output"]["seed"], 7)
        accepted = client.invoke("cap.world.seed.v1", {"seed": 11}, **self.ids)
        self.assertEqual(accepted["status"], "completed", accepted)
        self.assertEqual((accepted["output"]["seed"], accepted["output"]["accepted"]), (11, True))
        self.assertEqual(self.reset(client)["output"]["seed"], 11)

    def test_reset_options_are_accepted(self) -> None:
        client = self.serve()
        receipt = self.reset(client, options={"note": "the upstream reset accepts options"})
        self.assertEqual(receipt["status"], "completed", receipt)
        self.assertEqual(self.state(client)["tick"], 0)

    def test_the_fidelity_contract_is_published(self) -> None:
        client = self.serve()
        device = client.inspect(self.ids["device_id"])
        fidelity = device["fidelity"]
        self.assertEqual(device["mode"], "simulated")
        self.assertEqual(device["resources"][0]["kind"], "world.sim")
        self.assertEqual(fidelity["engine"], "analytic:av-aloha-insert-peg-fake")
        self.assertEqual(fidelity["fidelity_level"], "F0")
        self.assertEqual(fidelity["determinism"]["kind"], "exact")
        self.assertEqual(fidelity["determinism"]["seed_control"], "none")
        self.assertEqual((fidelity["timestep_ms"], fidelity["realtime_factor"], fidelity["clock"]),
                         (40.0, 0, "lockstep"))
        self.assertEqual((fidelity["reset"], fidelity["snapshot_restore"]), ("full", False))
        gaps = " ".join(fidelity["gaps"])
        self.assertIn("480x640x3", gaps)                       # the real camera size is named
        self.assertIn("analytic stand-in", gaps)

    def test_the_sim_backend_publishes_its_own_fidelity_contract(self) -> None:
        driver = _load_driver_module()
        self.assertEqual(driver.AVAlohaInsertPeg.env_module, "gym_guided_vision")
        self.assertIn("sim", driver.AVAlohaInsertPeg.backends)
        self.assertTrue(callable(driver.AVAlohaInsertPeg.backends["sim"]))
        sim = driver.AVAlohaInsertPeg.fidelity_by_backend["sim"]
        self.assertEqual((sim["fidelity_level"], sim["timestep_ms"]), ("F1", 2.0))
        self.assertEqual(sim["determinism"]["kind"], "statistical")
        self.assertEqual((sim["realtime_factor"], sim["clock"], sim["reset"], sim["snapshot_restore"]),
                         (0, "lockstep", "full", False))
        gaps = " ".join(sim["gaps"])
        self.assertIn("frame descriptor", gaps)                # large uint8 cameras are not inline number lists
        self.assertIn("480x640x3", gaps)                       # the real camera size is named
        timing = driver.AVAlohaInsertPeg.timing_by_backend["sim"]
        self.assertEqual(timing["mode"], "physics_ticks_v1")
        self.assertEqual(timing["control_decimation"], 20)     # SIM_PHYSICS_ENV_STEP_RATIO
        self.assertEqual(timing["physics_timestep_attr"], "physics.model.opt.timestep")
        self.assertEqual(timing["physics_clock_attr"], "physics.data.time")
        self.assertIs(timing["native_autoreset"], False)
        self.assertIs(timing["reset_advances_physics"], False)


    def test_the_sim_wrapper_exposes_the_upstream_physics(self) -> None:
        driver = _load_driver_module()
        base = _BaseEnv()
        wrapped = driver._SimEnv(_OuterEnv(base))
        self.assertIs(wrapped.physics, base._physics)          # the timing getter's public path
        with self.assertRaises(AttributeError):
            wrapped.get_wrapper_attr("physics")               # the outer wrapper cannot see the private name

    def test_close_releases_the_dm_control_render_contexts(self) -> None:
        driver = _load_driver_module()
        base = _BaseEnv()
        base._physics._contexts = object()                    # a rendered Physics
        wrapped = driver._SimEnv(base)
        wrapped.close()
        self.assertTrue(base.closed)                           # the upstream close still runs
        self.assertTrue(base._physics.freed)                   # the rendering contexts are released
        wrapped.close()                                        # a second close is harmless
        self.assertIsNone(base._physics._contexts)

    def test_the_sim_wrapper_returns_the_upstream_observation(self) -> None:
        driver = _load_driver_module()
        sentinel = {"pixels": {"zed_cam_left": object()}}
        base = _BaseEnv()

        def reset(**kwargs):
            return sentinel, {"is_success": False}

        def step(action):
            return sentinel, 0.0, False, False, {"action": action}

        base.reset = reset
        base.step = step
        wrapped = driver._SimEnv(base)
        observation, info = wrapped.reset(seed=1)
        self.assertIs(observation, sentinel)                  # not rewritten into an inline envelope
        self.assertEqual(info, {"is_success": False})
        stepped, reward, terminated, truncated, step_info = wrapped.step([0.0] * 21)
        self.assertIs(stepped, sentinel)
        self.assertEqual((reward, terminated, truncated), (0.0, False, False))
        self.assertEqual(step_info["action"], [0.0] * 21)
        self.assertFalse(hasattr(driver, "_lossless"))

    def test_the_sim_factory_installs_the_action_envelope(self) -> None:
        driver = _load_driver_module()
        fake_mod = _load_fake_module()
        # The family declares no action table. The fake Box stays unbounded, so it publishes no limits.
        self.assertEqual(len(driver.AVAlohaInsertPeg.actions), 0)
        self.assertIsNone(driver.AVAlohaInsertPeg.action_space_ref)
        fake = driver.AVAlohaInsertPeg(backend="fake", native=fake_mod.FakeInsertPegEnv())
        self.addCleanup(fake.close)
        fake_step = next(item for item in fake._model.bindings if item.capability_id == "cap.world.step.v1")
        self.assertFalse(fake_step.limits)
        # The factory wrapper, not a class action table, carries the 21-element envelope.
        native = fake_mod.FakeInsertPegEnv()
        native._physics = _Clock()
        native.unwrapped = native
        wrapped = driver._SimEnv(native)
        self.assertEqual(native.action_space.low[0], float("-inf"))  # the upstream object is unchanged
        space = wrapped.action_space
        self.assertEqual(len(space.low), 21)
        self.assertEqual((space.low[0], space.high[0]), (-3.14158, 3.14158))
        self.assertEqual((space.low[6], space.high[6]), (0.0, 1.0))
        self.assertEqual((space.low[13], space.high[13]), (0.0, 1.0))
        self.assertEqual((space.low[20], space.high[20]), (-3.14158, 3.14158))
        sim = driver.AVAlohaInsertPeg(backend="sim", native=wrapped)
        self.addCleanup(sim.close)
        limits = next(item for item in sim._model.bindings if item.capability_id == "cap.world.step.v1").limits
        self.assertEqual(set(limits), {"action.values"})
        rule = limits["action.values"]
        self.assertEqual(len(rule["min"]), 21)
        self.assertEqual((rule["min"][0], rule["max"][0]), (-3.14158, 3.14158))
        self.assertEqual((rule["min"][6], rule["max"][6]), (0.0, 1.0))
        self.assertEqual((rule["min"][13], rule["max"][13]), (0.0, 1.0))
        self.assertEqual((rule["min"][20], rule["max"][20]), (-3.14158, 3.14158))
        self.assertNotIn("source", rule)                               # one ref cannot cite every bound line

    def test_a_gripper_command_outside_0_to_1_is_accepted_on_the_fake(self) -> None:
        client = self.serve()
        values = [0.0] * 21
        values[6] = 1.1                                          # the fake Box is unbounded (env.py:87)
        receipt = self.step(client, values)
        self.assertEqual(receipt["status"], "completed", receipt)
        self.assertEqual(receipt["output"]["observation"]["agent_pos"]["values"][6], 1.1)
        self.assertEqual(self.state(client)["tick"], 1)

    def test_the_estop_latches_the_simulation(self) -> None:
        client = self.serve()
        self.assertEqual(self.step(client, [0.0] * 21)["status"], "completed")
        client.estop("test", **self.ids)
        for refused in (self.step(client, [0.0] * 21), self.reset(client, seed=1)):
            self.assertEqual(refused["status"], "rejected", refused)
            self.assertEqual(refused["error"]["mhs_code"], ESTOP, refused)
        self.assertEqual(self.state(client)["tick"], 1)        # readable, and not advanced


if __name__ == "__main__":
    unittest.main()
