"""Acceptance run of the VAB package: the gate, plus cases for what is specific to this driver.

Add cases, never remove the ``check_driver`` call.  ``VABCases`` run on the fake backend (``fake.py``).  The sim cases
run the sim driver on an in-memory stub of ``VABEnv`` with numpy arrays (numpy is in MHS/sdk/requirements-test.txt);
robosuite and MuJoCo are not installed where the gate runs, so nothing here compares either with the upstream.
"""

import collections
import copy
import importlib.util
import json
import math
import os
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


try:
    import numpy as np
except ImportError:  # CI and the validation environment install numpy (MHS/sdk/requirements-test.txt)
    np = None

NEEDS_NUMPY = unittest.skipIf(np is None, "numpy is not installed")
FAULTED = "MHS.DEVICE.FAULTED"
STATE_INVALID = "MHS.RESOURCE.STATE_INVALID"
ENVELOPE = "MHS.SAFETY.ENVELOPE_VIOLATION"
LIMITS_UNSET = "MHS.SAFETY.LIMITS_UNSET"
#: The table-driven cases patch FRAME_SHAPE to this small frame so a run stays short; the contract pins and the
#: full-frame and served cases keep the pinned 128 x 128 x 3.
SMALL_FRAME = (2, 2, 3)
_SIM_ZERO = {"values": [0.0] * 7}
_DROP = object()


class _StubVAB:
    """In-memory stand-in for ``VABEnv`` with the pinned result types and a readable physics clock.  Not the fake.

    A valid reset returns ``observation(init_index)``; a valid step returns ``result(steps)``.  ``reset_returns`` and
    ``step_returns`` replace those values (a callable is called), and ``reset_clock`` is the clock a reset leaves.
    """

    def __init__(self, module, n_inits=3):
        self.module = module
        timestep = module.PHYSICS_TIMESTEP_MS / 1000.0
        self.sim = type("Sim", (), {})()
        self.sim.model = type("Model", (), {})()
        self.sim.model.opt = type("Opt", (), {"timestep": timestep})()
        self.sim.data = type("Data", (), {"time": 0.0})()
        self.task = type("Task", (), {"inits": [{} for _ in range(n_inits)]})()
        self.action_dim = module.ACTION_DIM
        self.language_instruction = "pick"
        self.resets = 0
        self.steps = 0
        self.actions = []
        self.fail_reset = False
        self.silent_reset = False
        self.reset_returns = None
        self.step_returns = None
        self.reset_clock = 0.0
        self._advance = timestep * module.CONTROL_DECIMATION

    def observation(self, level):
        module = self.module
        return {
            "images": {name: np.full(module.FRAME_SHAPE, int(level) % 256, dtype=np.uint8) for name in module.CAMERAS},
            "proprio": {name: np.full(shape, float(level), dtype=np.float32)
                        for name, shape in module.PROPRIO_SHAPES.items()},
        }

    def result(self, level, **info):
        fields = {"success": False, "language": "pick", "completion_rate": 0.0}
        fields.update(info)
        return self.observation(level), 0.0, False, fields

    def reset(self, init_index=None):
        self.resets += 1
        self.sim.data.time = self.reset_clock
        if self.fail_reset:
            raise RuntimeError() if self.silent_reset else RuntimeError("reset exploded")
        if self.reset_returns is not None:
            value = self.reset_returns
            return value() if callable(value) else value
        return self.observation(init_index or 0)

    def step(self, action):
        self.steps += 1
        self.actions.append(list(action))
        self.sim.data.time += self._advance
        if self.step_returns is not None:
            value = self.step_returns
            return value() if callable(value) else value
        return self.result(self.steps)


class _TolistImages:
    """Has ``tolist`` and is not the images dict ``env.py:256`` builds."""

    def tolist(self):
        return {"agentview": [[[0, 1, 2]]]}


class _LeafObject:
    """Has ``tolist`` and stringifies.  Neither makes it an observation array."""

    def tolist(self):
        return [0.0]

    def __str__(self):
        return "stringified"


def _edit(observation, path, value=_DROP):
    holder = observation
    for key in path[:-1]:
        holder = holder[key]
    if value is _DROP:
        del holder[path[-1]]
    else:
        holder[path[-1]] = value
    return observation


def _bad_observations(env):
    """One malformed observation per class of the contract: containers, names, dtypes, shapes, finiteness."""

    def valid():
        return env.observation(1)

    frame = valid()["images"]["agentview"]
    vector = valid()["proprio"]["joint_pos"]
    nan_vector = vector.copy()
    nan_vector[0] = np.nan
    return [
        ("not_a_dict", [valid()]),
        ("dict_subclass", collections.OrderedDict(valid())),
        ("extra_key", _edit(valid(), ("extra",), 1)),
        ("missing_key", _edit(valid(), ("proprio",))),
        ("images_object_with_tolist", _edit(valid(), ("images",), _TolistImages())),
        ("camera_missing", _edit(valid(), ("images", "robot0_eye_in_hand"))),
        ("camera_extra", _edit(valid(), ("images", "agentview_depth"), frame.copy())),
        ("camera_integer_key", _edit(_edit(valid(), ("images", "agentview")), ("images", 0), frame.copy())),
        ("frame_float32", _edit(valid(), ("images", "agentview"), frame.astype(np.float32))),
        ("frame_int64", _edit(valid(), ("images", "agentview"), frame.astype(np.int64))),
        ("frame_shape", _edit(valid(), ("images", "agentview"), frame[:-1])),
        ("frame_scalar", _edit(valid(), ("images", "agentview"), np.uint8(0))),
        ("frame_list", _edit(valid(), ("images", "agentview"), frame.tolist())),
        ("frame_object_dtype", _edit(valid(), ("images", "agentview"), frame.astype(object))),
        ("proprio_missing", _edit(valid(), ("proprio", "gripper_qpos"))),
        ("proprio_extra", _edit(valid(), ("proprio", "joint_acc"), vector.copy())),
        ("proprio_float64", _edit(valid(), ("proprio", "joint_pos"), vector.astype(np.float64))),
        ("proprio_swapped_byte_order", _edit(valid(), ("proprio", "joint_pos"),
                                             vector.astype(vector.dtype.newbyteorder()))),
        ("proprio_bool", _edit(valid(), ("proprio", "joint_pos"), vector.astype(bool))),
        ("proprio_short", _edit(valid(), ("proprio", "joint_pos"), vector[:-1])),
        ("proprio_two_dimensional", _edit(valid(), ("proprio", "joint_pos"), vector.reshape(1, -1))),
        ("proprio_nan", _edit(valid(), ("proprio", "joint_pos"), nan_vector)),
        ("proprio_negative_infinity", _edit(valid(), ("proprio", "eef_pos"),
                                            np.full(3, -np.inf, dtype=np.float32))),
        ("proprio_list", _edit(valid(), ("proprio", "joint_pos"), vector.tolist())),
        ("proprio_masked_array", _edit(valid(), ("proprio", "joint_pos"), np.ma.masked_array(vector))),
        ("proprio_object_with_tolist", _edit(valid(), ("proprio", "joint_pos"), _LeafObject())),
        ("proprio_string", _edit(valid(), ("proprio", "joint_pos"), "0.1")),
    ]


def _bad_reset_attributes():
    """A malformed ``language_instruction`` or ``action_dim`` read right after a reset."""

    return [
        ("language_bytes", "language_instruction", b"pick"),
        ("language_none", "language_instruction", None),
        ("language_list", "language_instruction", ["pick"]),
        ("language_lone_surrogate", "language_instruction", "pick \ud800"),
        ("action_dim_string", "action_dim", "7"),
        ("action_dim_eight", "action_dim", 8),
        ("action_dim_float", "action_dim", 7.0),
        ("action_dim_bool", "action_dim", True),
        ("action_dim_numpy", "action_dim", np.int64(7) if np is not None else None),
    ]


def _bad_step_results(env):
    """One malformed ``VABEnv.step`` return per class: arity, observation, reward, done, info and its fields."""

    def result(reward=0.0, done=False, info=None, **fields):
        observation, _reward, _done, good = env.result(1, **fields)
        return observation, reward, done, good if info is None else info

    rows = [("observation_" + name, (bad, 0.0, False, env.result(1)[3])) for name, bad in _bad_observations(env)]
    rows += [
        ("result_list", list(result())),
        ("result_three", result()[:3]),
        ("result_five", result() + (None,)),
        ("reward_nan", result(reward=float("nan"))),
        ("reward_negative", result(reward=-12.5)),
        ("reward_half", result(reward=0.5)),
        ("reward_int", result(reward=1)),
        ("reward_bool", result(reward=True)),
        ("reward_string", result(reward="0")),
        ("reward_none", result(reward=None)),
        ("reward_numpy_float32", result(reward=np.float32(1.0))),
        ("done_nan", result(done=float("nan"))),
        ("done_int", result(done=0)),
        ("done_none", result(done=None)),
        ("done_numpy_bool", result(done=np.bool_(False))),
        ("info_list", result(info=[])),
        ("info_dict_subclass", result(info=collections.OrderedDict(success=False, language="pick",
                                                                   completion_rate=0.0))),
        ("info_missing_key", result(info={"success": False, "language": "pick"})),
        ("info_extra_key", result(extra=1)),
        ("success_nan", result(success=float("nan"))),
        ("success_int", result(success=1)),
        ("success_none", result(success=None)),
        ("success_numpy_bool", result(success=np.bool_(True))),
        ("language_other_text", result(language="place")),
        ("language_bytes", result(language=b"pick")),
        ("completion_above_one", result(completion_rate=2.0)),
        ("completion_one_ulp_above", result(completion_rate=math.nextafter(1.0, 2.0))),
        ("completion_below_zero", result(completion_rate=-0.1)),
        ("completion_nan", result(completion_rate=float("nan"))),
        ("completion_infinity", result(completion_rate=float("inf"))),
        ("completion_int", result(completion_rate=1)),
        ("completion_string", result(completion_rate="0.5")),
    ]
    return rows


@NEEDS_NUMPY
class NativeContractCases(unittest.TestCase):
    """Every malformed native value is refused by accept_native before anything is stored or published.

    Each case runs at the place the value occurs: the step result inside a two-call request, an explicit reset and
    the opening reset.  Every case checks the refusal's code, that nothing was published, the verified ticks, that
    no further control call was dispatched, that the next step is refused and that a valid reset recovers.
    """

    def setUp(self):
        self.module = _package_driver()
        self.module.FRAME_SHAPE = SMALL_FRAME

    def make(self):
        env = _StubVAB(self.module)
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
            "action_dim": driver._action_dim,
        }

    def assert_refused(self, caught, code):
        self.assertEqual(caught.exception.code, code)
        self.assertTrue(caught.exception.driver_subset)
        self.assertNotIn("stringified", str(caught.exception))

    def assert_recovers(self, driver, env, steps_before):
        env.step_returns = env.reset_returns = None
        env.language_instruction, env.action_dim = "pick", self.module.ACTION_DIM
        env.reset_clock, env.fail_reset = 0.0, False
        env.sim.model.opt.timestep = self.module.PHYSICS_TIMESTEP_MS / 1000.0
        cleared = driver.reset_world(1)
        self.assertEqual(cleared["seed"], 1)
        self.assertIsNone(driver._timing_fault)
        self.assertIsNone(driver._startup_fault)
        self.assertEqual(driver.observation()["proprio"]["joint_pos"], [1.0] * 7)
        self.assertEqual(driver.read("world")["action_dim"], 7)
        self.assertEqual(driver._step_physics(25, _SIM_ZERO)["tick"], 25)
        self.assertEqual(env.steps, steps_before + 1)

    def test_a_step_result_is_refused_before_the_next_control_call(self):
        rows = _bad_step_results(_StubVAB(self.module))
        self.assertGreaterEqual(len(rows), 55)
        for name, result in rows:
            with self.subTest(name=name):
                driver, env = self.make()
                self.assertEqual(driver.reset_world(0)["seed"], 0)
                before, before_read = self.published(driver), driver.read("world")
                env.step_returns = result
                with self.assertRaises(DriverFailed) as caught:
                    driver._step_physics(50, _SIM_ZERO)
                self.assert_refused(caught, FAULTED)
                self.assertIsInstance(caught.exception.__cause__, self.module.NativeContractError)
                self.assertEqual(driver._timing_fault, self.module.RESULT_FAULT)
                self.assertEqual(self.published(driver), before)
                after_read = driver.read("world")
                self.assertEqual(after_read.pop("tick"), 25)
                before_read.pop("tick")
                self.assertEqual(after_read, before_read)
                self.assertEqual(env.steps, 1)
                with self.assertRaises(DriverFailed) as refused:
                    driver._step_physics(25, _SIM_ZERO)
                self.assert_refused(refused, PRECONDITION)
                self.assertEqual((env.steps, driver._tick_value()), (1, 25))
                self.assert_recovers(driver, env, 1)

    def _bad_resets(self):
        """(name, apply) pairs; ``apply(env)`` makes the next native reset return or expose a malformed value."""

        rows = [(name, (lambda bad: lambda env: setattr(env, "reset_returns", bad))(bad))
                for name, bad in _bad_observations(_StubVAB(self.module))]
        rows += [(name, (lambda attr, bad: lambda env: setattr(env, attr, bad))(attr, bad))
                 for name, attr, bad in _bad_reset_attributes()]
        return rows

    def test_an_explicit_reset_result_is_refused_before_stepping(self):
        rows = self._bad_resets()
        self.assertGreaterEqual(len(rows), 36)
        for name, apply in rows:
            with self.subTest(name=name):
                driver, env = self.make()
                self.assertEqual(driver.reset_world(0)["seed"], 0)
                self.assertEqual(driver._step_physics(25, _SIM_ZERO)["tick"], 25)
                before, before_read = self.published(driver), driver.read("world")
                apply(env)
                with self.assertRaises(DriverFailed) as caught:
                    driver.reset_world(1)
                self.assert_refused(caught, FAULTED)
                self.assertIsInstance(caught.exception.__cause__, self.module.NativeContractError)
                self.assertEqual(driver._timing_fault, self.module.RESET_FAULT)
                self.assertIsNone(driver._startup_fault)
                self.assertEqual(self.published(driver), before)
                self.assertEqual(driver.read("world"), before_read)
                self.assertEqual(env.resets, 2)
                with self.assertRaises(DriverFailed) as refused:
                    driver._step_physics(50, _SIM_ZERO)
                self.assert_refused(refused, PRECONDITION)
                self.assertEqual(env.steps, 1)
                self.assert_recovers(driver, env, 1)

    def assert_faulted_start(self, driver, env):
        self.assertEqual(driver._startup_fault, self.module.RESET_FAULT)
        self.assertEqual(driver._timing_fault, self.module.RESET_FAULT)
        self.assertIsNone(driver._timing)
        self.assertIsNone(driver._action_dim)
        self.assertEqual(driver._observation, {"images": {}, "proprio": {}})
        self.assertEqual((driver._tick_value(), driver._reward, driver._success, driver._completion_rate),
                         (0, 0.0, False, 0.0))
        with self.assertRaises(DriverFailed) as read_method:
            driver.observation()
        self.assert_refused(read_method, FAULTED)
        with self.assertRaises(MHSError) as read_state:
            driver.read("world")
        self.assertEqual(read_state.exception.code, FAULTED)
        self.assertNotEqual(read_state.exception.code, STATE_INVALID)
        with self.assertRaises(DriverFailed) as refused:
            driver._step_physics(50, _SIM_ZERO)
        self.assert_refused(refused, PRECONDITION)
        self.assertEqual(env.steps, 0)

    def _bad_openings(self):
        """The opening reset's own failures: the clock, the timestep and the native call."""

        def timestep(value):
            return lambda env: setattr(env.sim.model.opt, "timestep", value)

        return self._bad_resets() + [
            ("timestep_nan", timestep(float("nan"))),
            ("timestep_not_2_ms", timestep(0.001)),
            ("clock_not_zero_after_reset", lambda env: setattr(env, "reset_clock", 0.002)),
            ("native_reset_raises", lambda env: setattr(env, "fail_reset", True)),
            ("native_reset_raises_silently",
             lambda env: (setattr(env, "fail_reset", True), setattr(env, "silent_reset", True))),
        ]

    def test_the_opening_reset_result_faults_the_endpoint(self):
        rows = self._bad_openings()
        self.assertGreaterEqual(len(rows), 41)
        for name, apply in rows:
            with self.subTest(name=name):
                driver, env = self.make()
                apply(env)
                driver.setup()
                self.assertEqual(env.resets, 1)
                self.assert_faulted_start(driver, env)
                env.silent_reset = False
                self.assert_recovers(driver, env, 0)

    def test_the_constructor_serves_a_faulted_endpoint(self):
        """The opening reset runs inside ``open`` when the factory builds the environment; it never raises."""

        for name, apply in self._bad_openings():
            with self.subTest(name=name):
                env = _StubVAB(self.module)
                apply(env)

                class Opening(self.module.VABEnvDriver):
                    backends = {"fake": ".fake:FakeVABEnv", "sim": lambda **_: env}

                driver = Opening(backend="sim", base_dir=HERE)
                self.addCleanup(driver.close)
                self.assertEqual(env.resets, 1)
                self.assert_faulted_start(driver, env)
                env.silent_reset = False
                self.assert_recovers(driver, env, 0)

    def test_an_explicit_reset_clock_fault_keeps_the_previous_episode(self):
        for name, apply in (("clock_not_zero", lambda env: setattr(env, "reset_clock", 0.002)),
                            ("timestep_changed", lambda env: setattr(env.sim.model.opt, "timestep", 0.001)),
                            ("native_raises_silently",
                             lambda env: (setattr(env, "fail_reset", True), setattr(env, "silent_reset", True)))):
            with self.subTest(name=name):
                driver, env = self.make()
                driver.reset_world(0)
                driver._step_physics(25, _SIM_ZERO)
                before, before_read = self.published(driver), driver.read("world")
                apply(env)
                with self.assertRaises(DriverFailed) as caught:
                    driver.reset_world(1)
                self.assert_refused(caught, FAULTED)
                self.assertEqual(driver._timing_fault, self.module.RESET_FAULT)
                self.assertEqual((self.published(driver), driver.read("world")), (before, before_read))
                with self.assertRaises(DriverFailed) as refused:
                    driver._step_physics(25, _SIM_ZERO)
                self.assert_refused(refused, PRECONDITION)
                env.silent_reset = False
                self.assert_recovers(driver, env, 1)

    def test_the_live_width_never_reaches_a_read(self):
        driver, env = self.make()
        driver.setup()
        self.assertEqual((driver.action_dim(), driver.read("world")["action_dim"]), (7, 7))
        env.action_dim = "8"
        self.assertEqual((driver.action_dim(), driver.read("world")["action_dim"]), (7, 7))
        with self.assertRaises(DriverFailed) as caught:
            driver.reset_world(1)
        self.assert_refused(caught, FAULTED)
        self.assertEqual((driver.action_dim(), driver.read("world")["action_dim"]), (7, 7))
        self.assert_recovers(driver, env, 0)

    def test_the_publish_check_sees_the_full_candidate(self):
        """``_publishable`` gets the world state as the read publishes it and the output, before any store."""

        driver, env = self.make()
        seen = []
        original = self.module._publishable
        self.module._publishable = lambda *documents: (seen.append(documents), original(*documents))
        response = driver.reset_world(0)
        state, output = seen[-1]
        self.assertEqual(set(state), set(driver.read("world")))
        self.assertEqual(state, driver.read("world"))
        self.assertEqual(output, response)
        step = driver._step_physics(25, _SIM_ZERO)
        state, output = seen[-1]
        self.assertEqual(state, driver.read("world"))
        self.assertEqual(output, step)
        driver.setup()
        self.assertEqual(len(seen[-1]), 1)
        self.assertEqual(seen[-1][0], driver.read("world"))

    def test_a_candidate_the_sdk_cannot_serialise_is_refused_before_it_is_stored(self):
        nested = 0.0
        for _ in range(13):
            nested = [nested]
        for document in ({"observation": nested}, {"language": "pick \udfff"}, {"tick": 2 ** 53}):
            with self.subTest(document=str(document)[:40]):
                with self.assertRaises(self.module.NativeContractError):
                    self.module._publishable({"tick": 0}, document)
        self.module._publishable({"observation": [[[[0]]]], "language": "pick"})

        def refuse(*documents):
            raise self.module.NativeContractError("the result cannot be published")

        driver, env = self.make()
        driver.reset_world(0)
        before, before_read = self.published(driver), driver.read("world")
        self.module._publishable = refuse
        with self.assertRaises(DriverFailed) as caught:
            driver._step_physics(50, _SIM_ZERO)
        self.assert_refused(caught, FAULTED)
        self.assertEqual((env.steps, driver._tick_value(), self.published(driver)), (1, 25, before))
        with self.assertRaises(DriverFailed) as reset:
            driver.reset_world(1)
        self.assert_refused(reset, FAULTED)
        self.assertEqual(self.published(driver), before)
        opening, opening_env = self.make()
        opening.setup()
        self.assert_faulted_start(opening, opening_env)
        after_read = driver.read("world")
        self.assertEqual(after_read.pop("tick"), 25)
        before_read.pop("tick")
        self.assertEqual(after_read, before_read)


@NEEDS_NUMPY
class PinnedContractCases(unittest.TestCase):
    """The contract constants are the cited values, and the pinned-size result passes end to end."""

    def test_the_contract_constants_are_the_cited_values(self):
        module = _package_driver()
        self.assertEqual(module.CAMERAS, ("agentview", "robot0_eye_in_hand"))
        self.assertEqual((module.FRAME_DTYPE, module.FRAME_SHAPE), ("uint8", (128, 128, 3)))
        self.assertEqual(module.PROPRIO_DTYPE, "float32")
        self.assertEqual(module.PROPRIO_SHAPES, {"joint_pos": (7,), "joint_vel": (7,), "eef_pos": (3,),
                                                 "eef_quat": (4,), "gripper_qpos": (2,)})
        self.assertEqual(module.REWARDS, (0.0, 1.0))
        self.assertEqual(set(module.INFO_KEYS), {"success", "language", "completion_rate"})
        self.assertEqual(module.ACTION_DIM, 7)

    def test_the_sim_step_budget_is_ten_times_the_longest_measured_step(self):
        """8049 ms was the longest step of the 2026-12-01 end-to-end run; the fake keeps the class bound."""

        module = _package_driver()
        self.assertEqual(module.STEP_MAX_DURATION_MS, 10 * max(8049, 5000))
        driver = module.VABEnvDriver(backend="sim", native=_StubVAB(module))
        self.addCleanup(driver.close)
        self.assertEqual(driver._model.binding("cap.world.step.v1").constraints["max_duration_ms"], 80490)
        fake = module.VABEnvDriver.driver_model().binding("cap.world.step.v1")
        self.assertNotIn("max_duration_ms", fake.constraints)

    def test_the_constants_match_the_pinned_clone(self):
        clone = Path(os.environ.get("MHS_DRIVER_GATE_CLONE") or
                     HERE.parents[3] / "robots" / "ehehee" / "variational-automation-benchmark")
        module = _package_driver()
        task, env_py, readme = (clone / module.TASK_YAML, clone / module.ENV, clone / module.README)
        if not (task.is_file() and env_py.is_file() and readme.is_file()):
            self.skipTest("the pinned clone is not available here")
        task_lines = task.read_text(encoding="utf-8").splitlines()
        self.assertEqual(task_lines[4:8], ["cameras: [agentview, robot0_eye_in_hand]", "camera_height: 128",
                                           "camera_width: 128", "camera_depth: false"])
        env_lines = env_py.read_text(encoding="utf-8").splitlines()
        self.assertIn("np.asarray(raw[src], dtype=np.float32)", env_lines[273])
        self.assertEqual([line.split('"')[3] for line in env_lines[266:271]], list(module.PROPRIO_SHAPES))
        self.assertEqual(env_lines[252].strip(), "return 1.0 if self._check_success() else 0.0")
        self.assertEqual(env_lines[227].strip(), "return self._filter_obs(obs), reward, done, info")
        readme_lines = readme.read_text(encoding="utf-8").splitlines()
        self.assertIn("uint8[H,W,3]", readme_lines[54])
        for offset, (name, shape) in enumerate(module.PROPRIO_SHAPES.items()):
            self.assertIn(f'"{name}":', readme_lines[56 + offset])
            self.assertIn(f"float32[{shape[0]}]", readme_lines[56 + offset])

    def test_a_pinned_size_result_is_published(self):
        module = _package_driver()
        env = _StubVAB(module)
        driver = module.VABEnvDriver(backend="sim", native=env)
        self.addCleanup(driver.close)
        driver.setup()
        self.assertIsNone(driver._startup_fault)
        observation = driver.observation()
        self.assertEqual(set(observation["images"]), set(module.CAMERAS))
        frame = observation["images"]["agentview"]
        self.assertEqual((len(frame), len(frame[0]), len(frame[0][0]), frame[0][0][0]), (128, 128, 3, 0))
        self.assertEqual(driver.read("world")["language"], "pick")
        env.step_returns = lambda: (env.observation(1), 1.0, False,
                                    {"success": True, "language": "pick", "completion_rate": 1.0})
        output = driver._step_physics(25, _SIM_ZERO)
        self.assertEqual((output["tick"], output["reward"], output["terminated"]), (25, 1.0, False))
        self.assertEqual(output["observation"]["proprio"]["eef_quat"], [1.0] * 4)
        self.assertEqual(output["observation"]["images"]["robot0_eye_in_hand"][127][127], [1, 1, 1])
        self.assertTrue(driver.success())
        self.assertEqual(driver.completion_rate(), 1.0)
        bad = env.observation(1)
        bad["images"]["agentview"] = bad["images"]["agentview"][:127]
        env.step_returns = (bad, 0.0, False, {"success": False, "language": "pick", "completion_rate": 0.0})
        with self.assertRaises(DriverFailed) as caught:
            driver._step_physics(25, _SIM_ZERO)
        self.assertEqual(caught.exception.code, FAULTED)
        self.assertTrue(driver.success())


@NEEDS_NUMPY
class SimFaultCases(unittest.TestCase):
    """The sim timing latch and the scenario check, exercised on the stub."""

    def driver(self):
        module = _package_driver()
        module.FRAME_SHAPE = SMALL_FRAME
        env = _StubVAB(module)
        driver = module.VABEnvDriver(backend="sim", native=env)
        self.addCleanup(driver.close)
        return driver, env

    def test_a_malformed_reward_latches_verified_progress(self) -> None:
        driver, env = self.driver()
        self.assertEqual(driver.reset_world(0)["seed"], 0)
        self.assertEqual(driver._step_physics(25, _SIM_ZERO)["tick"], 25)
        env.step_returns = lambda: env.result(2)[:1] + ("not-a-reward",) + env.result(2)[2:]
        with self.assertRaises(DriverFailed) as caught:
            driver._step_physics(25, _SIM_ZERO)
        self.assertEqual(caught.exception.code, FAULTED)
        self.assertEqual(driver._tick_value(), 50)
        self.assertIsNotNone(driver._timing_fault)
        env.step_returns = None
        with self.assertRaises(DriverFailed) as refused:
            driver._step_physics(25, _SIM_ZERO)
        self.assertEqual(refused.exception.code, PRECONDITION)
        self.assertEqual((driver._tick_value(), env.steps), (50, 2))

    def test_an_invalid_scenario_is_rejected_before_native_reset(self) -> None:
        driver, env = self.driver()
        with self.assertRaises(DriverFailed) as caught:
            driver.reset_world(50)
        self.assertEqual(caught.exception.code, PRECONDITION)
        self.assertEqual(getattr(caught.exception, "native_code", None), "IndexError")
        self.assertEqual(env.resets, 0)
        self.assertIsNone(driver._timing_fault)

    def test_a_failure_after_native_reset_starts_latches_stepping(self) -> None:
        driver, env = self.driver()
        self.assertEqual(driver.reset_world(0)["seed"], 0)
        env.fail_reset = True
        with self.assertRaises(DriverFailed) as caught:
            driver.reset_world(1)
        self.assertEqual(caught.exception.code, FAULTED)
        self.assertIsNotNone(driver._timing_fault)
        env.fail_reset = False
        with self.assertRaises(DriverFailed) as refused:
            driver._step_physics(25, _SIM_ZERO)
        self.assertEqual(refused.exception.code, PRECONDITION)
        self.assertEqual(env.steps, 0)
        self.assertEqual(driver.reset_world(1)["seed"], 1)
        self.assertIsNone(driver._timing_fault)
        self.assertEqual(driver._step_physics(25, _SIM_ZERO)["tick"], 25)

    def test_a_silent_reset_failure_latches_stepping(self) -> None:
        driver, env = self.driver()
        self.assertEqual(driver.reset_world(0)["seed"], 0)
        env.fail_reset = env.silent_reset = True
        with self.assertRaises(DriverFailed) as caught:
            driver.reset_world(1)
        self.assertEqual(caught.exception.code, FAULTED)
        self.assertEqual(driver._timing_fault, "native reset failed")
        env.fail_reset = env.silent_reset = False
        with self.assertRaises(DriverFailed) as refused:
            driver._step_physics(25, _SIM_ZERO)
        self.assertEqual(refused.exception.code, PRECONDITION)
        self.assertEqual(env.steps, 0)

    def test_the_sim_vector_checks_width_and_finiteness_only(self) -> None:
        driver, env = self.driver()
        self.assertEqual(driver._sim_vector({"values": [1.5, -2, 0, 0, 0, 0, 0]}), [1.5, -2.0, 0, 0, 0, 0, 0])
        for name, values in (("short", [0.0] * 6), ("long", [0.0] * 8), ("nan", [float("nan")] + [0.0] * 6),
                             ("infinity", [float("inf")] + [0.0] * 6), ("bool", [True] + [0.0] * 6),
                             ("string", ["0.5"] + [0.0] * 6), ("huge_int", [10 ** 400] + [0.0] * 6),
                             ("not_a_list", "0000000")):
            with self.subTest(name=name):
                with self.assertRaises(DriverFailed) as caught:
                    driver._sim_vector({"values": values})
                self.assertEqual(caught.exception.code, INPUT_INVALID)


@NEEDS_NUMPY
class ServedSimCases(unittest.TestCase):
    """The sim driver behind the strict server (``mhs.adapter.load``) on the stub: limits and public receipts."""

    def serve(self, site_limits=None):
        module = _package_driver()
        env = _StubVAB(module)
        server = load(HERE, backend="sim", native=env, site_limits=site_limits)
        self.addCleanup(close_server, server)
        client = client_for(server)
        device_id = client.hello()["devices"][0]["device_id"]
        session = client.open_session(device_ids=[device_id])["session_id"]
        self.ids = {"device_id": device_id, "session_id": session}
        self.assertEqual(client.invoke("cap.world.reset.v1", {"seed": 0}, **self.ids)["status"], "completed")
        return client, env

    def step(self, client, values, ticks=25):
        return client.invoke("cap.world.step.v1", {"ticks": ticks, "action": {"values": list(values)}}, **self.ids)

    def overlay(self, low, high):
        document = json.loads((HERE / "site-limits.example.json").read_text(encoding="utf-8"))
        bound = document["devices"]["mhs://localhost/vab"]["cap.world.step.v1"]["action.values"]
        bound.update(min=low, max=high)
        return document

    def test_the_operator_overlay_sets_the_sim_bound(self) -> None:
        client, env = self.serve(self.overlay(-2.0, 2.0))
        receipt = self.step(client, [1.5] * 7)
        self.assertEqual(receipt["status"], "completed", receipt)
        self.assertEqual(env.actions, [[1.5] * 7])
        client, env = self.serve(self.overlay(-1.0, 1.0))
        refused = self.step(client, [1.5] * 7)
        self.assertEqual((refused["status"], refused["error"]["mhs_code"]), ("rejected", ENVELOPE))
        self.assertEqual(env.steps, 0)
        client, env = self.serve()
        unset = self.step(client, [0.0] * 7)
        self.assertEqual((unset["status"], unset["error"]["mhs_code"]), ("rejected", LIMITS_UNSET))
        self.assertEqual(env.steps, 0)

    def test_a_malformed_result_fails_the_public_receipt(self) -> None:
        client, env = self.serve(self.overlay(-1.0, 1.0))
        before = client.read("world", **self.ids)["state"]
        env.step_returns = lambda: env.result(1)[:1] + (-12.5,) + env.result(1)[2:]
        failed = self.step(client, [0.0] * 7, ticks=50)
        self.assertEqual((failed["status"], failed["error"]["mhs_code"]), ("failed", FAULTED))
        self.assertNotIn("observation", failed.get("output") or {})
        self.assertEqual(env.steps, 1)
        after = client.read("world", **self.ids)["state"]
        self.assertEqual(after.pop("tick"), 25)
        before.pop("tick")
        self.assertEqual(after, before)
        env.step_returns = None
        refused = self.step(client, [0.0] * 7)
        self.assertEqual(refused["error"]["mhs_code"], PRECONDITION)
        self.assertEqual(env.steps, 1)
        self.assertEqual(client.invoke("cap.world.reset.v1", {"seed": 1}, **self.ids)["status"], "completed")
        self.assertEqual(self.step(client, [0.0] * 7)["status"], "completed")
        self.assertEqual(env.steps, 2)


if __name__ == "__main__":
    unittest.main()
