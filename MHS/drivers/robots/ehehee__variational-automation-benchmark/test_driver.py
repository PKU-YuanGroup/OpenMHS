"""Acceptance run of the VAB package: the gate, plus cases for what is specific to this driver.

Add cases, never remove the ``check_driver`` call.  The cases run on the fake backend (``fake.py``); robosuite, MuJoCo
and numpy are not installed where the gate runs, so nothing here compares the fake with the upstream environment.
"""

import copy
import importlib.util
import unittest
from pathlib import Path

from mhs.adapter import close_server, load
from mhs.errors import MHSError
from mhs.signals import DriverFailed
from mhs.testing import check_driver, client_for

HERE = Path(__file__).resolve().parent
ESTOP = "MHS.SAFETY.ESTOP_ENGAGED"
INPUT_INVALID = "MHS.CAPABILITY.INPUT_INVALID"
PRECONDITION = "MHS.DEVICE.PRECONDITION_UNMET"
ZERO = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
PUSH = [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]


class DriverGate(unittest.TestCase):
    def test_gate(self) -> None:
        report = check_driver(HERE, backend="fake")
        self.assertEqual(report["failed"], [], report)


class VABCases(unittest.TestCase):
    def serve(self):
        server = load(HERE, backend="fake")
        self.addCleanup(close_server, server)
        client = client_for(server)
        device_id = client.hello()["devices"][0]["device_id"]
        session = client.open_session(device_ids=[device_id])["session_id"]
        self.ids = {"device_id": device_id, "session_id": session}
        return client

    def reset(self, client, seed=0):
        return client.invoke("cap.world.reset.v1", {"seed": seed}, **self.ids)

    def step(self, client, values=None, ticks=1):
        return client.invoke("cap.world.step.v1",
                             {"ticks": ticks, "action": {"values": list(values or ZERO)}}, **self.ids)

    def state(self, client):
        return client.read("world", **self.ids)["state"]

    def test_reset_returns_the_strict_observation_and_the_seed(self) -> None:
        client = self.serve()
        receipt = self.reset(client, seed=3)
        self.assertEqual(receipt["status"], "completed")
        self.assertEqual(receipt["output"]["seed"], 3)
        observation = receipt["output"]["observation"]
        self.assertEqual(set(observation), {"images", "proprio"})
        self.assertEqual(set(observation["proprio"]),
                         {"joint_pos", "joint_vel", "eef_pos", "eef_quat", "gripper_qpos"})
        state = self.state(client)
        self.assertEqual((state["tick"], state["init_index"], state["episode"]), (0, 3, 1))

    def test_a_step_advances_the_tick_and_changes_the_observation(self) -> None:
        client = self.serve()
        self.reset(client)
        first = self.step(client, values=PUSH, ticks=1)["output"]
        second = self.step(client, values=PUSH, ticks=2)["output"]
        self.assertEqual(second["tick"], 3)
        self.assertNotEqual(first["observation"]["proprio"]["joint_pos"],
                            second["observation"]["proprio"]["joint_pos"])
        self.assertTrue(second["state_hash"].startswith("sha256:"))
        self.assertEqual(second["reward"], 0.0)
        self.assertFalse(second["terminated"])
        self.assertFalse(second["truncated"])
        self.assertEqual(self.state(client)["tick"], 3)

    def test_a_zero_action_still_advances_the_clock(self) -> None:
        client = self.serve()
        self.reset(client)
        before = self.state(client)["observation"]["images"]
        output = self.step(client, values=ZERO)["output"]
        self.assertEqual(output["tick"], 1)
        self.assertNotEqual(before, output["observation"]["images"])

    def test_reset_seed_selects_the_initial_state(self) -> None:
        client = self.serve()
        first = self.reset(client, seed=0)["output"]["observation"]["proprio"]["joint_pos"]
        second = self.reset(client, seed=1)["output"]["observation"]["proprio"]["joint_pos"]
        self.assertNotEqual(first, second)
        self.assertEqual(self.state(client)["init_index"], 1)

    def test_ticks_outside_the_class_bound_are_refused(self) -> None:
        client = self.serve()
        self.reset(client)
        for ticks in (0, 10001):
            refused = self.step(client, ticks=ticks)
            self.assertEqual(refused["status"], "rejected", ticks)
            self.assertEqual(refused["error"]["mhs_code"], INPUT_INVALID, ticks)
        self.assertEqual(self.state(client)["tick"], 0)

    def test_the_action_values_are_required(self) -> None:
        client = self.serve()
        refused = client.invoke("cap.world.step.v1", {"ticks": 1, "action": {}}, **self.ids)
        self.assertEqual(refused["status"], "rejected")
        self.assertEqual(refused["error"]["mhs_code"], INPUT_INVALID)
        self.assertEqual(self.state(client)["tick"], 0)

    def test_a_short_action_is_padded_and_advances(self) -> None:
        client = self.serve()
        self.reset(client)
        receipt = self.step(client, values=[0.0])
        self.assertEqual(receipt["status"], "completed")
        self.assertEqual(receipt["output"]["tick"], 1)
        self.assertEqual(self.state(client)["tick"], 1)

    def test_an_action_outside_unit_range_is_accepted_by_the_fake(self) -> None:
        client = self.serve()
        self.reset(client)
        receipt = self.step(client, values=[2.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        self.assertEqual(receipt["status"], "completed")
        self.assertEqual(receipt["output"]["tick"], 1)
        self.assertEqual(self.state(client)["tick"], 1)

    def test_the_reset_seed_is_required(self) -> None:
        client = self.serve()
        refused = client.invoke("cap.world.reset.v1", {}, **self.ids)
        self.assertEqual(refused["status"], "rejected")
        self.assertEqual(refused["error"]["mhs_code"], INPUT_INVALID)

    def test_an_out_of_range_seed_is_a_failed_native_call(self) -> None:
        client = self.serve()
        receipt = self.reset(client, seed=50)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["error"]["mhs_code"], PRECONDITION)

    def test_the_fidelity_contract_is_published(self) -> None:
        client = self.serve()
        device = client.inspect(self.ids["device_id"])
        fidelity = device["fidelity"]
        self.assertEqual(device["mode"], "simulated")
        self.assertEqual(device["safety"]["risk_class"], "R0")
        self.assertEqual((fidelity["engine"], fidelity["fidelity_level"]),
                         ("analytic:libero.vab.env/VABEnv fake (no physics)", "F0"))
        self.assertEqual((fidelity["realtime_factor"], fidelity["clock"]), (0, "lockstep"))
        self.assertEqual(fidelity["timestep_ms"], 50.0)
        self.assertGreaterEqual(len(fidelity["gaps"]), 6)

    def test_the_sim_fidelity_contract_is_declared(self) -> None:
        from mhs.adapter import load_driver
        driver = load_driver(HERE, "fake")
        self.addCleanup(driver.close)
        sim = driver.fidelity_for("sim")
        self.assertEqual((sim["engine"], sim["fidelity_level"]), ("mujoco:libero.vab.env/VABEnv", "F1"))
        self.assertEqual((sim["determinism"]["kind"], sim["determinism"]["seed_control"]), ("none", "none"))
        self.assertIn("failed reset", sim["determinism"]["notes"])
        self.assertIn("2026-11-29", sim["determinism"]["notes"])
        self.assertIn("valid index", sim["determinism"]["notes"])
        self.assertNotIn("seeded runs", sim["determinism"]["notes"])
        self.assertEqual((sim["timestep_ms"], sim["realtime_factor"], sim["clock"]), (2.0, 0, "lockstep"))
        self.assertEqual((sim["reset"], sim["snapshot_restore"]), ("full", False))
        self.assertGreaterEqual(len(sim["gaps"]), 6)
        self.assertIn("Franka Panda", sim["gaps"][7])
        self.assertEqual(type(driver).timing_by_backend["sim"]["control_decimation"], 25)
        self.assertEqual(type(driver).timing_by_backend["sim"]["physics_timestep_attr"], "sim.model.opt.timestep")
        refs = type(driver).timing_by_backend["sim"]["source_refs"]
        self.assertIn("robosuite/utils/binding_utils.py:244-260", refs)
        self.assertIn("robosuite/utils/binding_utils.py:555-571", refs)
        self.assertIn("robosuite/utils/binding_utils.py:1058-1084", refs)

    def test_the_estop_latches_the_simulation(self) -> None:
        client = self.serve()
        self.reset(client)
        self.assertEqual(self.step(client, values=ZERO)["status"], "completed")
        client.estop("test", **self.ids)
        for refused in (self.step(client, values=ZERO), self.reset(client)):
            self.assertEqual(refused["error"]["mhs_code"], ESTOP)
        self.assertEqual(self.state(client)["tick"], 1)


def _package_driver():
    spec = importlib.util.spec_from_file_location("vab_package_driver", HERE / "driver.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _StubVAB:
    """In-memory stand-in with a readable physics clock.  Not the fake backend."""

    def __init__(self, timestep, n_inits=3):
        self.sim = type("Sim", (), {})()
        self.sim.model = type("Model", (), {})()
        self.sim.model.opt = type("Opt", (), {"timestep": timestep})()
        self.sim.data = type("Data", (), {"time": 0.0})()
        self.task = type("Task", (), {"inits": [{} for _ in range(n_inits)]})()
        self.action_dim = 7
        self.language_instruction = "pick"
        self.resets = 0
        self.steps = 0
        self.reward = 0.0
        self.fail_reset = False
        self.silent_reset = False
        self.list_observation = False
        self.reset_returns = None
        self.step_returns = None
        self._advance = timestep * 25

    def reset(self, init_index=None):
        self.resets += 1
        self.sim.data.time = 0.0
        if self.fail_reset:
            raise RuntimeError() if self.silent_reset else RuntimeError("reset exploded")
        if self.reset_returns is not None:
            value = self.reset_returns
            return value() if callable(value) else value
        return {"images": {}, "proprio": {"joint_pos": [float(init_index or 0)]}}

    def step(self, action):
        self.steps += 1
        self.sim.data.time += self._advance
        if self.step_returns is not None:
            value = self.step_returns
            return value() if callable(value) else value
        info = {"success": False, "language": self.language_instruction, "completion_rate": 0.0}
        if self.list_observation:
            return [self.steps], self.reward, False, info
        return {"images": {}, "proprio": {"joint_pos": [float(self.steps)]}}, self.reward, False, info


class SimFaultCases(unittest.TestCase):
    """The sim timing latch, exercised on a stub.  The fake's one- and two-tick cases stay above."""

    def driver(self, env):
        module = _package_driver()
        driver = module.VABEnvDriver(backend="sim", native=env)
        self.addCleanup(driver.close)
        return driver

    def test_a_malformed_reward_latches_verified_progress(self) -> None:
        module = _package_driver()
        env = _StubVAB(module.PHYSICS_TIMESTEP_MS / 1000.0)
        driver = self.driver(env)
        self.assertEqual(driver.reset_world(0)["seed"], 0)
        self.assertEqual(driver._step_physics(25, {"values": [0.0] * 7})["tick"], 25)
        env.reward = "not-a-reward"
        with self.assertRaises(DriverFailed) as caught:
            driver._step_physics(25, {"values": [0.0] * 7})
        self.assertEqual(caught.exception.code, "MHS.DEVICE.FAULTED")
        self.assertEqual(driver._tick_value(), 50)
        self.assertIsNotNone(driver._timing_fault)
        env.reward = 0.0
        with self.assertRaises(DriverFailed) as refused:
            driver._step_physics(25, {"values": [0.0] * 7})
        self.assertEqual(refused.exception.code, "MHS.DEVICE.PRECONDITION_UNMET")
        self.assertEqual(driver._tick_value(), 50)
        self.assertEqual(env.steps, 2)

    def test_an_invalid_scenario_is_rejected_before_native_reset(self) -> None:
        module = _package_driver()
        env = _StubVAB(module.PHYSICS_TIMESTEP_MS / 1000.0)
        driver = self.driver(env)
        with self.assertRaises(DriverFailed) as caught:
            driver.reset_world(50)
        self.assertEqual(caught.exception.code, "MHS.DEVICE.PRECONDITION_UNMET")
        self.assertEqual(getattr(caught.exception, "native_code", None), "IndexError")
        self.assertEqual(env.resets, 0)
        self.assertIsNone(driver._timing_fault)

    def test_a_failure_after_native_reset_starts_latches_stepping(self) -> None:
        module = _package_driver()
        env = _StubVAB(module.PHYSICS_TIMESTEP_MS / 1000.0)
        driver = self.driver(env)
        self.assertEqual(driver.reset_world(0)["seed"], 0)
        self.assertEqual(env.sim.data.time, 0.0)
        env.fail_reset = True
        with self.assertRaises(DriverFailed) as caught:
            driver.reset_world(1)
        self.assertEqual(caught.exception.code, "MHS.DEVICE.FAULTED")
        self.assertIsNotNone(driver._timing_fault)
        env.fail_reset = False
        with self.assertRaises(DriverFailed) as refused:
            driver._step_physics(25, {"values": [0.0] * 7})
        self.assertEqual(refused.exception.code, "MHS.DEVICE.PRECONDITION_UNMET")
        self.assertEqual(env.steps, 0)
        cleared = driver.reset_world(1)
        self.assertEqual(cleared["seed"], 1)
        self.assertIsNone(driver._timing_fault)
        self.assertEqual(driver._step_physics(25, {"values": [0.0] * 7})["tick"], 25)

    def test_a_list_observation_is_refused_before_the_next_control_call(self) -> None:
        module = _package_driver()
        env = _StubVAB(module.PHYSICS_TIMESTEP_MS / 1000.0)
        driver = self.driver(env)
        self.assertEqual(driver.reset_world(0)["seed"], 0)
        env.list_observation = True
        with self.assertRaises(DriverFailed) as caught:
            driver._step_physics(50, {"values": [0.0] * 7})
        self.assertEqual(caught.exception.code, "MHS.DEVICE.FAULTED")
        self.assertEqual(env.steps, 1)
        self.assertEqual(driver._tick_value(), 25)
        self.assertNotIn("value", driver._observation_value())
        self.assertIn("images", driver._observation_value())
        self.assertTrue(driver._timing_fault)
        with self.assertRaises(DriverFailed) as refused:
            driver._step_physics(25, {"values": [0.0] * 7})
        self.assertEqual(refused.exception.code, "MHS.DEVICE.PRECONDITION_UNMET")
        self.assertEqual(env.steps, 1)

    def test_a_silent_reset_failure_latches_stepping(self) -> None:
        module = _package_driver()
        env = _StubVAB(module.PHYSICS_TIMESTEP_MS / 1000.0)
        driver = self.driver(env)
        self.assertEqual(driver.reset_world(0)["seed"], 0)
        env.fail_reset = True
        env.silent_reset = True
        with self.assertRaises(DriverFailed) as caught:
            driver.reset_world(1)
        self.assertEqual(caught.exception.code, "MHS.DEVICE.FAULTED")
        self.assertEqual(driver._timing_fault, "native reset failed")
        env.fail_reset = False
        env.silent_reset = False
        with self.assertRaises(DriverFailed) as refused:
            driver._step_physics(25, {"values": [0.0] * 7})
        self.assertEqual(refused.exception.code, "MHS.DEVICE.PRECONDITION_UNMET")
        self.assertEqual(env.steps, 0)


class _TolistImages:
    """Has ``tolist`` and is not the images mapping ``env.py:256`` builds."""

    def tolist(self):
        return {"agentview": [[[0, 1, 2]]]}


class _LeafObject:
    """Has ``tolist`` and stringifies.  Neither makes it an observation leaf."""

    def tolist(self):
        return [0.0]

    def __str__(self):
        return "stringified"


def _good_info():
    return {"success": False, "language": "pick", "completion_rate": 0.0}


def _observation_cases():
    return (
        ("list", [1]),
        ("extra_key", {"images": {}, "proprio": {}, "extra": 1}),
        ("missing_key", {"images": {}}),
        ("images_tolist", {"images": _TolistImages(), "proprio": {}}),
        ("leaf_object", {"images": {}, "proprio": {"joint_pos": _LeafObject()}}),
        ("leaf_string", {"images": {}, "proprio": {"joint_pos": "0.1"}}),
        ("nested_nan", {"images": {}, "proprio": {"joint_pos": [float("nan")]}}),
        ("nested_inf", {"images": {}, "proprio": {"joint_pos": [float("inf")]}}),
    )


def _step_result(observation=None, reward=0.0, done=False, success=False, completion=0.0, info=None):
    if info is None:
        info = {"success": success, "language": "pick", "completion_rate": completion}
    if observation is None:
        observation = {"images": {}, "proprio": {"joint_pos": [1.0]}}
    return observation, reward, done, info


def _step_cases():
    rows = [("observation_" + name, _step_result(observation=value)) for name, value in _observation_cases()]
    rows.extend((
        ("reward_nan", _step_result(reward=float("nan"))),
        ("reward_string", _step_result(reward="0")),
        ("reward_none", _step_result(reward=None)),
        ("reward_bool", _step_result(reward=True)),
        ("done_nan", _step_result(done=float("nan"))),
        ("done_int", _step_result(done=2)),
        ("done_none", _step_result(done=None)),
        ("done_string", _step_result(done="x")),
        ("success_nan", _step_result(success=float("nan"))),
        ("success_int", _step_result(success=2)),
        ("success_none", _step_result(success=None)),
        ("success_string", _step_result(success="x")),
        ("completion_high", _step_result(completion=2.0)),
        ("completion_low", _step_result(completion=-0.1)),
        ("completion_nan", _step_result(completion=float("nan"))),
        ("info_list", _step_result(info=[])),
    ))
    return rows


_ZERO_ACTION = {"values": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]}
FAULTED = "MHS.DEVICE.FAULTED"
STATE_INVALID = "MHS.RESOURCE.STATE_INVALID"


class NativeContractCases(unittest.TestCase):
    """One refusal per malformed native value, at a step, an explicit reset and the opening reset."""

    def setUp(self):
        self.module = _package_driver()

    def make(self):
        env = _StubVAB(self.module.PHYSICS_TIMESTEP_MS / 1000.0)
        driver = self.module.VABEnvDriver(backend="sim", native=env)
        self.addCleanup(driver.close)
        return driver, env

    def published(self, driver):
        return {
            "observation": copy.deepcopy(driver._observation),
            "reward": driver._reward,
            "success": driver._success,
            "completion_rate": driver._completion_rate,
            "done": driver._done,
            "language": driver._language,
            "episode": driver._episode,
            "init_index": driver._init_index,
        }

    def assert_fault(self, caught, code):
        self.assertEqual(caught.exception.code, code)
        self.assertTrue(caught.exception.driver_subset)
        self.assertNotIn("stringified", str(caught.exception))

    def assert_cleared(self, driver, env, steps_before):
        env.step_returns = None
        env.reset_returns = None
        cleared = driver.reset_world(1)
        self.assertEqual(cleared["seed"], 1)
        self.assertIsNone(driver._timing_fault)
        self.assertIsNone(driver._startup_fault)
        self.assertEqual(driver.observation()["proprio"]["joint_pos"], [1.0])
        self.assertEqual(driver._step_physics(25, _ZERO_ACTION)["tick"], 25)
        self.assertEqual(env.steps, steps_before + 1)

    def test_a_step_result_is_refused_before_the_next_control_call(self):
        for name, result in _step_cases():
            with self.subTest(name=name):
                driver, env = self.make()
                self.assertEqual(driver.reset_world(0)["seed"], 0)
                before = self.published(driver)
                env.step_returns = result
                with self.assertRaises(DriverFailed) as caught:
                    driver._step_physics(50, _ZERO_ACTION)
                self.assert_fault(caught, FAULTED)
                self.assertEqual(driver._timing_fault, self.module.RESULT_FAULT)
                self.assertEqual(self.published(driver), before)
                self.assertEqual(driver.read("world")["observation"], before["observation"])
                self.assertEqual(driver.read("world")["reward"], before["reward"])
                self.assertEqual(driver._tick_value(), 25)
                self.assertEqual(env.steps, 1)
                with self.assertRaises(DriverFailed) as refused:
                    driver._step_physics(25, _ZERO_ACTION)
                self.assert_fault(refused, PRECONDITION)
                self.assertEqual(env.steps, 1)
                self.assertEqual(driver._tick_value(), 25)
                self.assert_cleared(driver, env, 1)

    def test_an_explicit_reset_observation_is_refused_before_stepping(self):
        for name, observation in _observation_cases():
            with self.subTest(name=name):
                driver, env = self.make()
                self.assertEqual(driver.reset_world(0)["seed"], 0)
                before = self.published(driver)
                tick = driver._tick_value()
                env.reset_returns = observation
                with self.assertRaises(DriverFailed) as caught:
                    driver.reset_world(1)
                self.assert_fault(caught, FAULTED)
                self.assertEqual(driver._timing_fault, self.module.RESET_FAULT)
                self.assertIsNone(driver._startup_fault)
                self.assertEqual(self.published(driver), before)
                self.assertEqual(driver._tick_value(), tick)
                self.assertEqual(driver.observation(), before["observation"])
                self.assertEqual(driver.read("world")["tick"], tick)
                self.assertEqual(env.resets, 2)
                with self.assertRaises(DriverFailed) as refused:
                    driver._step_physics(50, _ZERO_ACTION)
                self.assert_fault(refused, PRECONDITION)
                self.assertEqual(env.steps, 0)
                self.assert_cleared(driver, env, 0)

    def test_the_opening_reset_observation_faults_the_endpoint(self):
        for name, observation in _observation_cases():
            with self.subTest(name=name):
                driver, env = self.make()
                env.reset_returns = observation
                driver.setup()
                self.assertEqual(env.resets, 1)
                self.assertEqual(driver._startup_fault, self.module.RESET_FAULT)
                self.assertEqual(driver._timing_fault, self.module.RESET_FAULT)
                self.assertEqual(driver._observation, {"images": {}, "proprio": {}})
                self.assertEqual(driver._tick_value(), 0)
                self.assertEqual(driver._reward, 0.0)
                self.assertFalse(driver._success)
                self.assertEqual(driver._completion_rate, 0.0)
                self.assertIsNone(driver._timing)
                with self.assertRaises(DriverFailed) as read_method:
                    driver.observation()
                self.assert_fault(read_method, FAULTED)
                with self.assertRaises(MHSError) as read_state:
                    driver.read("world")
                self.assertEqual(read_state.exception.code, FAULTED)
                self.assertNotEqual(read_state.exception.code, STATE_INVALID)
                with self.assertRaises(DriverFailed) as refused:
                    driver._step_physics(50, _ZERO_ACTION)
                self.assert_fault(refused, PRECONDITION)
                self.assertEqual(env.steps, 0)
                self.assert_cleared(driver, env, 0)

    def test_a_valid_opening_reset_serves_the_observation(self):
        driver, env = self.make()
        driver.setup()
        self.assertIsNone(driver._startup_fault)
        self.assertIsNone(driver._timing_fault)
        self.assertEqual(driver.observation()["proprio"]["joint_pos"], [0.0])
        self.assertEqual(driver.read("world")["language"], "pick")
        self.assertEqual(driver._step_physics(25, _ZERO_ACTION)["tick"], 25)
        self.assertEqual(env.steps, 1)

    def test_numpy_leaves_are_accepted(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("numpy is not installed")
        driver, env = self.make()
        self.assertEqual(driver.reset_world(0)["seed"], 0)
        image = np.zeros((1, 1, 3), dtype=np.uint8)
        image[0, 0] = (1, 2, 3)
        env.step_returns = _step_result(
            observation={"images": {"agentview": image},
                         "proprio": {"joint_pos": np.asarray([0.25], dtype=np.float32)}},
            reward=np.float64(1.0),
            done=np.bool_(False),
            info={"success": np.bool_(True), "language": "pick",
                  "completion_rate": np.float64(1.0)},
        )
        output = driver._step_physics(25, _ZERO_ACTION)
        self.assertEqual(output["observation"]["images"]["agentview"], [[[1, 2, 3]]])
        self.assertEqual(output["observation"]["proprio"]["joint_pos"], [0.25])
        self.assertEqual(output["reward"], 1.0)
        self.assertFalse(output["terminated"])
        self.assertTrue(driver.success())
        self.assertEqual(driver.completion_rate(), 1.0)
        self.assertIsNone(driver._timing_fault)


if __name__ == "__main__":
    unittest.main()
