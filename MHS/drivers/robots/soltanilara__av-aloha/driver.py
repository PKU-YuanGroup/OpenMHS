"""OpenMHS driver for gh.soltanilara/av-aloha: the ``gym_guided_vision`` InsertPeg Gymnasium environment.

The card classifies the repository as a simulated Gymnasium environment (``family: gymnasium``), so this is a
configuration-only :class:`mhs.driver.GymnasiumDriver`: ``env_id`` names the registered environment
``gym_guided_vision/InsertPeg-3Arms-v0`` and the bridge derives ``cap.world.step.v1``, ``cap.world.reset.v1`` and
``cap.world.seed.v1`` from the environment's spaces and reset signature.  No Limit is declared: the bridge derives
``action.values`` from the environment's action space, and the upstream action space is the unbounded
``Box(-inf, inf, (21,), float32)`` of ``env.py:87``.

``backends["fake"]`` is the package's ``FakeInsertPegEnv`` (``fake.py``), an analytic stand-in with the upstream
action layout and observation keys, not the upstream simulator and not a recording; the class-level ``fidelity``
describes that fake.  ``backends["sim"]`` imports ``gym_guided_vision`` (whose module body runs the registration),
builds the registered environment with ``gymnasium.make(env_id)``, and wraps it only to carry the six large uint8
camera arrays losslessly in the bridge's JSON form: ``reset``/``step`` return the upstream reward, flags, info and
observation values unchanged, and each array of at least 1024 values becomes a zlib-compressed base64 envelope with
its dtype and shape; ``close`` also releases the dm_control render contexts that the upstream close leaves to
garbage collection.  ``fidelity_by_backend["sim"]`` carries the real MuJoCo model's contract so the sim endpoint
does not publish the fake's.  ``timing_by_backend["sim"]`` states the model's 2 ms physics timestep and the environment's 20-step
control period (``constants.py:20-23``, ``env.py:217-218``): the SDK then accepts ``ticks`` in physics units and
runs one native ``env.step`` per whole 20-tick control period, which is the same 40 ms transition the environment
performs, and rejects a tick count that is not a multiple of 20 before calling it.

Every Fact cites a line of the clone at the pinned commit 65da5200dda9200ced58bc3dadb5345f4703d017.  This package is
model-authored and unreviewed; the fake backend is checked here and the orchestrator's ``--backend sim`` run is the
check of the real environment.
"""

import base64
import zlib
from collections.abc import Mapping

from mhs.driver import Fact, GymnasiumDriver

ENV = "gym_guided_vision/gym_guided_vision/env.py"
CONSTANTS = "gym_guided_vision/gym_guided_vision/constants.py"
REGISTRY = "gym_guided_vision/gym_guided_vision/__init__.py"

#: Arrays at least this large are carried as a lossless zlib+base64 envelope in the sim backend's observation.
_ENVELOPE_MIN_VALUES = 1024


def _lossless(value):
    """Carry large native arrays in a JSON-safe envelope without changing their values.

    ``GuidedVisionEnv.get_obs`` renders the six cameras at 480 x 640 x 3 uint8 on every observation
    (``env.py:180-190``).  The bridge's default JSON projection turns each one into a list of 921600 numbers, and the
    strict server hashes and validates that list several times; the class bound of ``cap.world.step.v1`` is 5000 ms
    (``MHS/spec/capabilities.json:422``).  Six such lists cannot fit.  The envelope keeps the dtype, shape and raw
    bytes (deflate level 1, then base64), so a reader reconstructs exactly the same values, while the state document
    the server hashes is smaller and the bridge handles one string per camera.
    """
    if isinstance(value, Mapping):
        return {str(key): _lossless(item) for key, item in value.items()}
    size = getattr(value, "size", None)
    dtype = getattr(value, "dtype", None)
    shape = getattr(value, "shape", None)
    tobytes = getattr(value, "tobytes", None)
    kind = getattr(dtype, "kind", None)
    if (isinstance(size, int) and size >= _ENVELOPE_MIN_VALUES and isinstance(kind, str)
            and kind in ("b", "u", "i", "f", "c") and shape is not None and callable(tobytes)):
        return {
            "encoding": "zlib+base64",
            "dtype": str(getattr(dtype, "str", dtype)),
            "shape": [int(item) for item in shape],
            "data": base64.b64encode(zlib.compress(tobytes(), 1)).decode("ascii"),
        }
    return value


class _LosslessObservationEnv:
    """The upstream environment, with its large observation arrays carried losslessly in the bridge's JSON form.

    This is a pass-through: ``reset`` and ``step`` delegate to the registered environment and return its reward,
    terminal flags and info unchanged; only large observation arrays are encoded (``_lossless``).  The action and
    observation spaces are the upstream objects, so the bridge derives the same contract.  ``__getattr__`` forwards
    every other attribute (``unwrapped``, ``spec``, ``metadata``) to the upstream environment.
    """

    def __init__(self, env):
        self._env = env
        self.action_space = env.action_space
        self.observation_space = env.observation_space

    @property
    def physics(self):
        """The upstream dm_control Physics (``env.py:54-56``), read by the timing profile.

        The upstream stores it as the private ``_physics``; this public name is only the read-only accessor the
        bridge's timing getter resolves.  Gymnasium's outer wrappers do not forward private names, so the base
        environment is reached through ``unwrapped``.  It returns the same object and changes nothing.
        """
        return self._env.unwrapped._physics

    def reset(self, **kwargs):
        observation, info = self._env.reset(**kwargs)
        return _lossless(observation), info

    def step(self, action):
        observation, reward, terminated, truncated, info = self._env.step(action)
        return _lossless(observation), reward, terminated, truncated, info

    def render(self):
        return self._env.render()

    def close(self):
        """Close the upstream environment and release its lazily created dm_control render contexts.

        The upstream ``close`` only closes the passive viewer (``env.py:400-408``); the MuJoCo render contexts are
        created on the first ``get_obs`` and otherwise freed only when the ``Physics`` object is garbage-collected.
        ``dm_control`` offloads the free to a dedicated render-executor thread, and a collection that happens while
        a later environment is being constructed can block that thread.  Releasing the same contexts deterministically
        here, after the upstream close, changes neither the observation nor the physics; it only stops the next
        environment's constructor from collecting an old rendering context on the wrong thread.
        """
        env = self._env
        try:
            env.close()
        finally:
            physics = getattr(getattr(env, "unwrapped", None), "_physics", None)
            if getattr(physics, "_contexts", None) is not None:
                try:
                    physics._free_rendering_contexts()
                except Exception:  # noqa: BLE001 - closing never fails
                    pass

    def __getattr__(self, name):
        return getattr(self._env, name)


def make_sim_env():
    """Build the registered environment with its registration kwargs, carrying large arrays losslessly.

    The import is what a user of the environment does: it runs the module-level ``register(...)`` loop for
    ``gym_guided_vision/InsertPeg-3Arms-v0`` (``gym_guided_vision/__init__.py:88-101``).  ``gymnasium.make`` then
    imports the registered entry point ``gym_guided_vision.env:InsertPegEnv`` (``__init__.py:91``) and builds it with
    the registered ``num_arms`` 3, six cameras and 480 x 640 observation (``__init__.py:6-12``, ``:95-100``).
    """
    import gym_guided_vision  # noqa: F401 - the module body runs the register(...) loop at __init__.py:88-101
    import gymnasium

    return _LosslessObservationEnv(gymnasium.make(AVAlohaInsertPeg.env_id))


class AVAlohaInsertPeg(GymnasiumDriver):
    """The registered 3-arm InsertPeg environment of ``gym_guided_vision``."""

    device_id = "av-aloha-insert-peg"
    env_id = "gym_guided_vision/InsertPeg-3Arms-v0"
    #: Importing gym_guided_vision runs the module-level register(...) loop (__init__.py:88-101).
    env_module = "gym_guided_vision"
    native = "gym_guided_vision.env:InsertPegEnv"
    backends = {"fake": ".fake:FakeInsertPegEnv", "sim": make_sim_env}
    action_space_ref = f"{ENV}:87"
    #: One native ``env.step`` integrates SIM_PHYSICS_ENV_STEP_RATIO physics steps of SIM_PHYSICS_DT
    #: (``constants.py:20-23``, ``env.py:217-218``); reset restores the model without integrating
    #: (``env.py:228-249``).  The physics timestep and clock are the dm_control model's own (``env.py:54-56``);
    #: the wrapper's public ``physics`` property returns that same object so the attribute paths are ordinary names.
    timing_by_backend = {
        "sim": {
            "mode": "physics_ticks_v1",
            "control_decimation": 20,
            "physics_timestep_attr": "physics.model.opt.timestep",
            "physics_clock_attr": "physics.data.time",
            "native_autoreset": False,
            "reset_advances_physics": False,
            "source_refs": [f"{CONSTANTS}:20-23", f"{ENV}:217-218", f"{ENV}:228-249"],
        },
    }
    display_name = "AV-ALOHA gym_guided_vision InsertPeg (3 arms)"
    vendor, model = "soltanilara", "gym_guided_vision/InsertPeg-3Arms-v0"
    tags = ["av-aloha", "aloha", "gymnasium", "mujoco", "manipulation", "insert-peg", "simulation"]
    facts = [
        Fact("The ENVS entry for gym_guided_vision/InsertPeg-3Arms-v0 selects InsertPegEnv with num_arms=3, six "
             "cameras and 480x640 observations", source="upstream_code",
             ref=f"{REGISTRY}:6-12"),
        Fact("The registry loop constructs entry points as gym_guided_vision.env followed by the ENVS class name",
             source="upstream_code", ref=f"{REGISTRY}:88-91"),
        Fact("Importing gym_guided_vision runs the module-level loop that registers "
             "gym_guided_vision/InsertPeg-3Arms-v0 with entry point gym_guided_vision.env:InsertPegEnv and the "
             "num_arms 3, six-camera and 480x640 kwargs from the ENVS entry", source="upstream_code",
             ref=f"{REGISTRY}:88-101"),
        Fact("The six camera names are zed_cam_left, zed_cam_right, wrist_cam_left, wrist_cam_right, overhead_cam "
             "and worms_eye_cam", source="upstream_code", ref=f"{CONSTANTS}:8-15"),
        Fact("The observation space is a Dict of per-camera Box(480, 640, 3) uint8 pixels and an agent_pos Box of "
             "num_joints float64 values", source="upstream_code", ref=f"{ENV}:36-85"),
        Fact("The action space is Box(-inf, inf, (num_joints,), float32)", source="upstream_code",
             ref=f"{ENV}:87"),
        Fact("num_joints is 21 for three arms and 14 for two arms", source="upstream_code",
             ref=f"{ENV}:60-64"),
        Fact("The physics timestep is 0.002 s and 20 physics steps make one environment step (SIM_DT 0.04 s)",
             source="upstream_code", ref=f"{CONSTANTS}:20-23"),
        Fact("step advances the physics by SIM_PHYSICS_ENV_STEP_RATIO physics steps", source="upstream_code",
             ref=f"{ENV}:217-218"),
        Fact("The model physics timestep is SIM_PHYSICS_DT 0.002 s and one environment step integrates the 20 "
             "SIM_PHYSICS_DT steps of SIM_PHYSICS_ENV_STEP_RATIO, a 0.04 s control period",
             source="upstream_code", ref=f"{CONSTANTS}:20-23"),
        Fact("The environment sets the MJCF option timestep to SIM_PHYSICS_DT before building the dm_control "
             "Physics and stores it as _physics; the sim wrapper exposes that same object as physics, whose "
             "model.opt.timestep and data.time the timing declaration reads",
             source="upstream_code", ref=f"{ENV}:54-56"),
        Fact("reset restores the physics (physics.reset) and calls forward without integrating a physics step, so "
             "the physics clock is zero after reset", source="upstream_code", ref=f"{ENV}:228-249"),
        Fact("step applies six left joint targets and the left gripper, six right joint targets and the right "
             "gripper, and the seven middle joint targets when num_arms is 3", source="upstream_code",
             ref=f"{ENV}:203-226"),
        Fact("The gripper normalization divides by the model's ctrlrange span and the unnormalization multiplies "
             "back", source="upstream_code", ref=f"{ENV}:156-161"),
        Fact("step documents the left and right gripper actions as values from 0 to 1", source="upstream_code",
             ref=f"{ENV}:203-207"),
        Fact("reset restores the physics, applies the fixed arm poses and open-gripper commands, calls forward and "
             "returns the observation with is_success False", source="upstream_code", ref=f"{ENV}:228-249"),
        Fact("The base step always returns terminated=False and truncated=False, and reports success only in info "
             "as reward == max_reward", source="upstream_code", ref=f"{ENV}:222-224"),
        Fact("InsertPegEnv sets max_reward to 4", source="upstream_code", ref=f"{ENV}:420"),
        Fact("InsertPegEnv.get_reward starts at 0, sets 1 for both gripper contacts, 2 for both gripper contacts "
             "without either table contact, 3 for peg-hole contact without either table contact, and finally 4 "
             "for pin contact", source="upstream_code", ref=f"{ENV}:425-472"),
        Fact("InsertPegEnv.reset draws the peg and hole placements from the global numpy RNG with "
             "np.random.uniform after the seeded super().reset", source="upstream_code", ref=f"{ENV}:474-496"),
        Fact("The environments are registered with nondeterministic=True because even seeded rendered observations "
             "differ slightly", source="upstream_code", ref=f"{REGISTRY}:88-94"),
        Fact("close closes the passive viewer when one was opened", source="upstream_code",
             ref=f"{ENV}:400-408"),
        Fact("SlotInsertionEnv loads task_slot_insertion.xml and sets max_reward to 4", source="upstream_code",
             ref=f"{ENV}:503-508"),
        Fact("SewNeedleEnv loads task_sew_needle.xml and sets max_reward to 5", source="upstream_code",
             ref=f"{ENV}:592-597"),
        Fact("TubeTransferEnv loads task_tube_transfer.xml and sets max_reward to 3", source="upstream_code",
             ref=f"{ENV}:693-698"),
        Fact("HookPackageEnv loads task_hook_package.xml and sets max_reward to 4", source="upstream_code",
             ref=f"{ENV}:782-787"),
        Fact("The separate RealEnv imports InterbotixManipulatorXS, JointSingleCommand and rospy",
             source="upstream_code", ref="data_collection_scripts/real_env.py:28-30"),
        Fact("RealEnv.reset reboots gripper motors, opens and closes grippers, then moves all three arms",
             source="upstream_code", ref="data_collection_scripts/real_env.py:176-185"),
        Fact("The simulation assets LICENSE names Trossen Robotics and has three redistribution conditions",
             source="vendor_doc", ref="gym_guided_vision/gym_guided_vision/assets/LICENSE:1-16"),
    ]
    safe_state = ("the lockstep fake stops advancing once in-flight work settles; the runtime latch refuses step, "
                  "reset and seed until mhs.safety.reset clears it; state stays readable; no stop of the separate "
                  "ROS/Interbotix RealEnv or physical arms is claimed")
    #: The fidelity contract of the fake backend as deployed (spec 05-fidelity section 2).  The bridge derives the
    #: engine, the determinism kind and the lockstep clock; they are written out so the whole contract reads in one
    #: place.  ``fidelity_by_backend["sim"]`` carries the real MuJoCo model's contract.
    fidelity = {
        "engine": "gymnasium:gym_guided_vision/InsertPeg-3Arms-v0",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "statistical",
            "seed_control": "none",
            "notes": "reset(seed) calls the Gymnasium Env reset and seeds np_random, but InsertPegEnv.reset draws "
                     "the peg and hole placement from the global numpy RNG (env.py:482, 489) and the registration "
                     "sets nondeterministic=True (__init__.py:92-94), so a seed does not reproduce a trajectory; "
                     "the fake's own outputs are fixed, while the real simulation is only statistically "
                     "deterministic",
        },
        "timestep_ms": 40.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake backend is an analytic stand-in, not the upstream MuJoCo simulator: it has no rigid-body "
            "dynamics, contacts, gravity, constraints, actuator model, peg or hole object, or contact-based "
            "reward; its joints follow the commanded targets immediately and its reward is always 0",
            "the upstream renders six cameras at 480x640x3 uint8 (env.py:66-85, __init__.py:9-11); the fake "
            "returns a 2x2x3 placeholder image per camera to keep receipts small",
            "the fake is not a recording and was not compared with the upstream environment: the sim backend "
            "builds the real MuJoCo model (fidelity_by_backend['sim']) but no recorded episode was replayed "
            "against the fake",
            "reset(seed) does not control the upstream peg and hole placement (env.py:482, 489), so even the real "
            "simulation is only statistically deterministic",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms (40 ms per "
            "environment step) only",
            "snapshot and restore are not offered: the environment exposes no get_state/set_state, so no "
            "checkpoint profile is declared",
            "the fake does not serve the real simulation: the sim backend imports gym_guided_vision, builds the "
            "registered InsertPegEnv and carries its six 480x640x3 images (fidelity_by_backend['sim'])",
            "only InsertPegEnv is served; GuidedVisionEnv is its base and SlotInsertionEnv, SewNeedleEnv, "
            "TubeTransferEnv and HookPackageEnv are separate tasks outside this package",
            "data_collection_scripts/real_env.py contains a separate ROS/Interbotix RealEnv; its reset reboots "
            "gripper motors and moves the arms (:176-185); no RealEnv factory or hardware route is served",
            "the repository licence remains NOASSERTION on the card and requires an owner publication decision; "
            "the Trossen Robotics assets LICENSE has separate three-clause redistribution conditions",
        ],
    }
    fidelity_by_backend = {
        "fake": {
            "engine": "analytic:av-aloha-insert-peg-fake",
            "determinism": {
                "kind": "exact",
                "seed_control": "none",
                "notes": "the fake has fixed placeholder arm poses and pixels, no peg/hole objects and reward 0; "
                         "its outputs repeat independently of seed, unlike the upstream task placement",
            },
        },
        #: The real simulator's contract (spec 05-fidelity FID-002): the registered environment built by
        #: ``make_sim_env``.  Only the JSON representation of its large observation arrays is changed (``_lossless``).
        "sim": {
            "engine": "mujoco:gym_guided_vision/InsertPeg-3Arms-v0 (dm_control mjcf)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "statistical",
                "seed_control": "none",
                "notes": "reset(seed) calls the Gymnasium Env reset and seeds np_random (env.py:228-229), but "
                         "InsertPegEnv.reset then draws the peg and hole placement from the global numpy RNG "
                         "(env.py:482, 489), and the registration sets nondeterministic=True because even seeded "
                         "rendered observations differ slightly (__init__.py:92-94): a seed does not reproduce a "
                         "trajectory, so replay is statistical, not bit-exact",
            },
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "the upstream is a MuJoCo/dm_control rigid-body model (mjcf.from_path at env.py:53, "
                "mjcf.Physics.from_mjcf_model at env.py:56) of three ViperX arms, a peg, a hole and a table; every "
                "physics, contact and rendering value is the upstream one",
                "the published timestep_ms is the model's 2 ms physics timestep (constants.py:20, env.py:54); one "
                "native environment step advances 20 of those ticks and is a 40 ms control period "
                "(constants.py:20-23, env.py:217-218), and the step input's ticks are multiples of 20",
                "six cameras are rendered at 480x640x3 uint8 on every observation (env.py:180-190) and the sim "
                "backend returns all six; their values are unchanged",
                "each large uint8 array is carried losslessly as a zlib-compressed base64 envelope with its dtype "
                "and shape (the bridge's default number-list form does not fit the 5000 ms cap.world.step.v1 class "
                "bound); the decoder reconstructs exactly the same values, and nothing is resized, cropped, dropped "
                "or otherwise changed",
                "contacts and actuators are the upstream MJCF model's (position actuators with ctrlrange and the "
                "armature/frictionloss in assets/aloha_sim.xml:37-57); no sensor noise is added, and the model was "
                "never validated against a physical AV-ALOHA, so this is F1, not F3",
                "reset(seed) does not control the peg and hole placement (env.py:482, 489), so replay is "
                "statistical",
                "no wall-clock pacing: realtime_factor 0; each environment step advances 20 physics steps of "
                "0.002 s, i.e. 40 ms (constants.py:20-23, env.py:218)",
                "snapshot and restore are not offered: the environment exposes set_qpos but no state getter "
                "(env.py:251-253), so the bridge cannot offer the pair",
                "only InsertPegEnv is served; SlotInsertionEnv, SewNeedleEnv, TubeTransferEnv and HookPackageEnv "
                "are separate tasks outside this package",
                "no physical device is modelled and the model was never validated against one",
            ],
        },
    }
