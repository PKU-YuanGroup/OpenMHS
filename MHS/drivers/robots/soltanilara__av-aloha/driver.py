"""OpenMHS driver for gh.soltanilara/av-aloha: the ``gym_guided_vision`` InsertPeg Gymnasium environment.

The card classifies the repository as a simulated Gymnasium environment (``family: gymnasium``), so this is a
configuration-only :class:`mhs.driver.GymnasiumDriver`: ``env_id`` names the registered environment
``gym_guided_vision/InsertPeg-3Arms-v0`` and the bridge derives ``cap.world.step.v1``, ``cap.world.reset.v1`` and
``cap.world.seed.v1`` from the environment's spaces and reset signature.  The action space is the unbounded
``Box(-inf, inf, (21,), float32)`` of ``env.py:87``, so the bridge derives no finite bound from it.  The sim
binding of ``cap.world.step.v1`` declares one limit per element.  Each joint target cites the position
``ctrlrange`` of the actuator class ``step`` writes it to.  Each gripper action cites the ``0`` to ``1`` range
written next to that element.  The Python ``step`` does not clip.  The sim endpoint refuses a value outside
those cited bounds before the native call.  The fake binding declares no element limits, so it keeps the
unbounded Box.

``backends["fake"]`` is the package's ``FakeInsertPegEnv`` (``fake.py``), an analytic stand-in with the upstream
action layout and observation keys, not the upstream simulator and not a recording; the class-level ``fidelity``
describes that fake.  ``backends["sim"]`` imports ``gym_guided_vision`` (whose module body runs the registration),
builds the registered environment with ``gymnasium.make(env_id)``, and wraps it only to expose the upstream
``_physics`` under the public name ``physics`` and to release dm_control render contexts on ``close``.  ``reset``
and ``step`` return the upstream observation, reward, flags and info unchanged, so each uint8 camera array reaches
the bridge and a frame of at least 16384 elements is published as a frame descriptor.  ``fidelity_by_backend["sim"]``
carries the real MuJoCo model's contract so the sim endpoint does not publish the fake's.  ``timing_by_backend["sim"]``
states the model's 2 ms physics timestep and the environment's 20-step control period (``constants.py:20-23``,
``env.py:217-218``): the SDK then accepts ``ticks`` in physics units and runs one native ``env.step`` per whole
20-tick control period, which is the same 40 ms transition the environment performs, and rejects a tick count
that is not a multiple of 20 before calling it.

Every Fact cites a line of the clone at the pinned commit 65da5200dda9200ced58bc3dadb5345f4703d017.  This package is
model-authored and unreviewed; the fake backend is checked here and the orchestrator's ``--backend sim`` run is the
check of the real environment.
"""

import contextvars
from collections.abc import Mapping

from mhs.driver import Action, Fact, GymnasiumDriver, Limit

#: The backend name of the instance whose model is being built.  The family reads ``cls.actions``
#: while it builds that model, and it reads the class attribute.  The default is the fake envelope.
_SERVED_BACKEND: contextvars.ContextVar[str] = contextvars.ContextVar("av_aloha_served_backend", default="fake")

ENV = "gym_guided_vision/gym_guided_vision/env.py"
CONSTANTS = "gym_guided_vision/gym_guided_vision/constants.py"
REGISTRY = "gym_guided_vision/gym_guided_vision/__init__.py"
XML = "gym_guided_vision/gym_guided_vision/assets/aloha_sim.xml"
ACTUATORS = "gym_guided_vision/gym_guided_vision/assets/joint_position_actuators.xml"
TASK_XML = "gym_guided_vision/gym_guided_vision/assets/task_insert_peg.xml"
SCENE_XML = "gym_guided_vision/gym_guided_vision/assets/scene.xml"

# (min, max, ref) in joint order: waist, shoulder, elbow, forearm_roll, wrist_angle, wrist_rotate.
# Each pair is the position ctrlrange of that default class (aloha_sim.xml).
_ARM = (
    (-3.14158, 3.14158, f"{XML}:37"),
    (-1.5, 1.25664, f"{XML}:41"),
    (-1.76278, 1.6057, f"{XML}:45"),
    (-1.57, 1.57, f"{XML}:49"),
    (-1.8675, 2.23402, f"{XML}:53"),
    (-3.14158, 3.14158, f"{XML}:57"),
)
# The gripper action is the normalized value the step comments state, not the finger ctrlrange in meters.
_LEFT_GRIPPER = (0.0, 1.0, f"{ENV}:205")
_RIGHT_GRIPPER = (0.0, 1.0, f"{ENV}:207")
# Middle-arm wrists, after the four joints that arm shares with the side arms.
_MIDDLE_TAIL = (
    (-1.8675, 2.23402, f"{XML}:61"),
    (-3.14158, 3.14158, f"{XML}:65"),
    (-3.14158, 3.14158, f"{XML}:69"),
)


def _step_limits() -> dict[str, Limit]:
    """One cited bound per action element, in the order ``GuidedVisionEnv.step`` writes (``env.py:203-215``)."""
    # left 6 joints, left gripper, right 6 joints, right gripper, middle 4 joints, 3 middle wrists.
    specs = (*_ARM, _LEFT_GRIPPER, *_ARM, _RIGHT_GRIPPER, *_ARM[:4], *_MIDDLE_TAIL)
    return {
        f"action.values[{index}]": Limit(min=low, max=high, source="upstream_code", ref=ref)
        for index, (low, high, ref) in enumerate(specs)
    }


class _SelectBackend(type):
    """Remember ``backend=`` while the instance model is built.

    This is not a method of the Gymnasium family subclass.  ``Driver.__init__`` builds the model after
    ``self.backend`` is set, and the family still copies ``cls.actions``.
    """

    def __call__(cls, *args, **kwargs):
        token = _SERVED_BACKEND.set(str(kwargs.get("backend") or "fake"))
        try:
            return super().__call__(*args, **kwargs)
        finally:
            _SERVED_BACKEND.reset(token)


class _BackendActions(Mapping):
    """The cited step limits while a sim instance is built, and an empty mapping for the fake."""

    def __getitem__(self, key):
        if _SERVED_BACKEND.get() != "sim" or key != "cap.world.step.v1":
            raise KeyError(key)
        return Action(name="step", limits=_step_limits())

    def __iter__(self):
        if _SERVED_BACKEND.get() == "sim":
            yield "cap.world.step.v1"

    def __len__(self):
        return 1 if _SERVED_BACKEND.get() == "sim" else 0


class _SimEnv:
    """The registered environment, with a public physics accessor and deterministic render-context cleanup.

    ``reset`` and ``step`` return the upstream observation, reward, flags and info unchanged.  The action and
    observation spaces are the upstream objects, so the bridge derives the same contract.  A uint8 camera array
    therefore stays an array and the bridge publishes a large frame as a descriptor.  ``__getattr__`` forwards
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
        return self._env.reset(**kwargs)

    def step(self, action):
        return self._env.step(action)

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
    """Build the registered environment with its registration kwargs and return its observations unchanged.

    The import is what a user of the environment does: it runs the module-level ``register(...)`` loop for
    ``gym_guided_vision/InsertPeg-3Arms-v0`` (``gym_guided_vision/__init__.py:88-101``).  ``gymnasium.make`` then
    imports the registered entry point ``gym_guided_vision.env:InsertPegEnv`` (``__init__.py:91``) and builds it with
    the registered ``num_arms`` 3, six cameras and 480 x 640 observation (``__init__.py:6-12``, ``:95-100``).
    """
    import gym_guided_vision  # noqa: F401 - the module body runs the register(...) loop at __init__.py:88-101
    import gymnasium

    return _SimEnv(gymnasium.make(AVAlohaInsertPeg.env_id))


class AVAlohaInsertPeg(GymnasiumDriver, metaclass=_SelectBackend):
    """The registered 3-arm InsertPeg environment of ``gym_guided_vision``."""

    device_id = "av-aloha-insert-peg"
    env_id = "gym_guided_vision/InsertPeg-3Arms-v0"
    #: Importing gym_guided_vision runs the module-level register(...) loop (__init__.py:88-101).
    env_module = "gym_guided_vision"
    native = "gym_guided_vision.env:InsertPegEnv"
    backends = {"fake": ".fake:FakeInsertPegEnv", "sim": make_sim_env}
    action_space_ref = f"{ENV}:87"
    #: The space is unbounded (``env.py:87``).  The sim binding keeps the cited element limits.
    #: The fake binding is empty, so the fake keeps that Box.
    actions = _BackendActions()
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
        Fact("InsertPegEnv loads task_insert_peg.xml", source="upstream_code", ref=f"{ENV}:417"),
        Fact("task_insert_peg.xml includes scene.xml", source="upstream_code", ref=f"{TASK_XML}:2"),
        Fact("scene.xml includes aloha_sim.xml", source="upstream_code", ref=f"{SCENE_XML}:4"),
        Fact("aloha_sim.xml includes joint_position_actuators.xml", source="upstream_code", ref=f"{XML}:381"),
        Fact("The position default classes waist, shoulder, elbow, forearm_roll, wrist_angle, wrist_rotate, "
             "wrist_1_joint, wrist_2_joint and wrist_3_joint each set a position ctrlrange",
             source="upstream_code", ref=f"{XML}:35-69"),
        Fact("joint_position_actuators.xml binds each left and right arm joint to those classes and each gripper "
             "to class finger, and binds the seven middle joints to waist, shoulder, elbow, forearm_roll, "
             "wrist_1_joint, wrist_2_joint and wrist_3_joint", source="upstream_code", ref=f"{ACTUATORS}:3-25"),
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
            "the fake's six cameras match the upstream 480x640x3 uint8 render (env.py:66-85, __init__.py:9-11) "
            "and are served as descriptors; the pixel bytes are a zero placeholder, not a MuJoCo picture",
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
        #: ``make_sim_env``.  Observations are the upstream arrays; large uint8 frames are frame descriptors.
        "sim": {
            "engine": "mujoco==3.17.0 (sim.lock.json:75), dm-control==1.0.50 (sim.lock.json:46); "
                      "gym_guided_vision/pyproject.toml:10-11 allows mujoco ^3.2.2 and dm-control ^1.0.22; "
                      "mujoco:gym_guided_vision/InsertPeg-3Arms-v0 (dm_control mjcf, env.py:53-56)",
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
                "six cameras are rendered at 480x640x3 uint8 on every observation (__init__.py:9-11, env.py:66-78, "
                "env.py:180-190) and the sim backend returns those arrays unchanged; a uint8 image of at least "
                "16384 elements is published as a frame descriptor (shape, dtype and digest) instead of an inline "
                "number list, and nothing is resized, cropped or dropped",
                "get_obs renders each camera with the dm_control physics renderer at the observation height and width "
                "(env.py:180-190); InsertPegEnv.get_reward reads native contact pairs and scores gripper, table, "
                "peg-hole and pin contacts (env.py:425-472). Those are a synthetic camera and a native "
                "contact-derived reward. Their physical calibration and noise fidelity were unvalidated",
                "reset(seed) does not control the peg and hole placement (env.py:482, 489), so replay is "
                "statistical",
                "no wall-clock pacing: realtime_factor 0; each environment step advances 20 physics steps of "
                "0.002 s, i.e. 40 ms (constants.py:20-23, env.py:218)",
                "snapshot and restore are not offered: this package declares no SDK checkpoint profile, so the bridge "
                "publishes no native checkpoint and snapshot_restore is false",
                "only InsertPegEnv is served; SlotInsertionEnv, SewNeedleEnv, TubeTransferEnv and HookPackageEnv "
                "are separate tasks outside this package",
                "no physical device is modelled and the model was never validated against one",
            ],
        },
    }
