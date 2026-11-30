"""OpenMHS driver for gh.isri-aist/robomanipbaselines: the MuJoCo UR5e cable-passing task.

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the contract from
the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action ``{"values": [...]}``
bounded per element by the seven actuator control ranges of the UR5e model, ``cap.world.reset.v1`` takes
``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The device is simulated (R0): there is no hardware backend,
no e-stop path to a machine and no operator-required limit.

The ``fake`` backend is the package's own pure Python kinematic stand-in (fake.py) for ``MujocoUR5eCableEnv``: it
reproduces the spaces, the seven-value action, the fixed start pose restored by ``reset_model``, the step semantics
and the timestep, but it has no MuJoCo dynamics, contacts, cable geometry, camera images or reward geometry.

The ``sim`` backend is ``_build_sim_env``: it imports the registered module
``robo_manip_baselines.envs.mujoco`` and constructs ``MujocoUR5eCableEnv``, the class the registration names
(envs/__init__.py:5-8); the module's import also runs the registration because ``robo_manip_baselines/__init__.py``
imports ``envs`` at package import (robo_manip_baselines/__init__.py:1-2).  The install is editable
(doc/install.md:8): ``setup.py:11-14`` declares no package data and ``pyproject.toml:129-130`` finds only Python
packages, so a non-editable wheel omits the MJCF scenes, meshes and textures under
``robo_manip_baselines/envs/assets`` that the constructor loads relative to its own module file
(MujocoUR5eCableEnv.py:16-19).  The gate mounts the pinned tree at ``/src`` read-only.

The upstream constructor creates one 640x480 ``OffScreenViewer`` per camera (MujocoEnvBase.py:52-65), and every
step renders the rgb and depth image of the front, left, right and hand cameras into ``info``
(MujocoEnvBase.py:103-126).  ``_InfoEnvelopeEnv`` delegates every call to that object and only re-encodes those
large arrays as lossless zlib-compressed base64 envelopes (dtype, shape and raw bytes; the pixel values are
unchanged), so a world state read is not a nested JSON number list and the per-command state hash is not an
11 MB JSON document.  It changes no observation, reward, action, space or physics value.

The factory resets the environment once before the bridge's first command.  That reset renders the four cameras
through the upstream ``reset``/``_get_reset_info`` path (MujocoEnvBase.py:163-165 and :103-126), so the OSMesa
contexts and their shader programs are warm when ``cap.world.step.v1`` first resets and steps inside its 5000 ms
class bound.  The bridge's own first reset restores the same fixed ``init_qpos``/``init_qvel``, so the warm-up
changes no simulation, observation, reward or action value; ``run-env.json`` gives Mesa llvmpipe six threads
(``LP_NUM_THREADS``) and a writable shader cache under ``/tmp`` because one step is eight 640x480 renders.

The class-level ``fidelity`` attribute describes the fake (spec 05-fidelity FID-002): a kinematic F0 stand-in with
the upstream 32 ms control period and a fixed start pose.  ``fidelity_by_backend["sim"]`` describes the real MuJoCo
environment instead.  Every constant and rule cites a line of the clone at the pinned commit
(8535948420f8f9bc979fdb31ed049d1c82b906b2).  This package is model-authored and unreviewed; the sim backend was not
run where this driver was written, so the orchestrator's container is its check.
"""

import base64
import zlib
from collections.abc import Mapping

from mhs.driver import Fact, GymnasiumDriver

ENV_INIT = "robo_manip_baselines/envs/__init__.py"
PACKAGE_INIT = "robo_manip_baselines/__init__.py"
CLASS_FILE = "robo_manip_baselines/envs/mujoco/ur5e/MujocoUR5eCableEnv.py"
BASE_FILE = "robo_manip_baselines/envs/mujoco/MujocoEnvBase.py"
UR5E_BASE = "robo_manip_baselines/envs/mujoco/ur5e/MujocoUR5eEnvBase.py"
BODY_FILE = "robo_manip_baselines/envs/assets/mujoco/robots/ur5e/ur5e_integrated_body.xml"
SCENE = "robo_manip_baselines/envs/assets/mujoco/envs/ur5e/env_ur5e_cable.xml"
COMMON_SCENE = "robo_manip_baselines/envs/assets/mujoco/envs/ur5e/env_ur5e_common.xml"
SHARED_CONFIG = "robo_manip_baselines/envs/assets/mujoco/robots/ur5e/ur5e_integrated_shared_config.xml"
SPECIFIC_CONFIG = "robo_manip_baselines/envs/assets/mujoco/robots/ur5e/ur5e_integrated_specific_config.xml"

#: Arrays at least this large are camera frames (MujocoEnvBase.py:103-126); tiny arrays keep the bridge's list form.
ARRAY_ENVELOPE_MIN = 1024


def _json_info(value):
    """A JSON-safe copy of one environment ``info`` value.

    ``MujocoEnvBase._get_info`` puts the rgb and depth image of every camera in ``info`` (MujocoEnvBase.py:103-126).
    A NumPy array becomes a lossless zlib-compressed base64 envelope with its dtype, shape and raw C-order bytes,
    so a reader reconstructs exactly the same samples; every other value is returned unchanged for the bridge's own
    JSON conversion.  The observation is not touched.  The compression is lossless and only makes the state document
    the bridge hashes smaller; the rgb and depth pixel values are the upstream values.
    """
    if isinstance(value, Mapping):
        return {str(key): _json_info(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_info(item) for item in value]
    size = getattr(value, "size", None)
    dtype = getattr(value, "dtype", None)
    kind = getattr(dtype, "kind", None)
    shape = getattr(value, "shape", None)
    tobytes = getattr(value, "tobytes", None)
    if (isinstance(size, int) and size >= ARRAY_ENVELOPE_MIN and callable(tobytes) and dtype is not None
            and isinstance(kind, str) and kind in "buifc" and shape is not None):
        # The server hashes the whole world state, info included (MHS/sdk/src/mhs/server.py:8460-8465), on every
        # command; the four rgb and four depth frames are 8.6 MB of samples and 11.5 MB of base64 JSON, whose
        # canonical digest measured about 2.1 s in the run image.  zlib level 1 keeps every sample and makes that
        # document about 2.5 MB (about 0.5 s to hash); the pixel values are not touched.
        return {"encoding": "zlib+base64", "dtype": str(getattr(dtype, "str", dtype)),
                "shape": [int(item) for item in shape],
                "data": base64.b64encode(zlib.compress(tobytes(), 1)).decode("ascii")}
    return value


def _close_upstream(env) -> None:
    """Close the upstream environment.

    ``setup_camera`` stores ``None`` under ``"dummy"`` in Gymnasium's table of viewers (MujocoEnvBase.py:67-69), and
    the upstream ``close`` (MujocoEnvBase.py:167-170) ends in Gymnasium's ``MujocoEnv.close``, whose renderer closes
    every entry of that table and fails on the ``None``.  The placeholder is removed first; nothing else changes.
    """
    renderer = getattr(getattr(env, "unwrapped", env), "mujoco_renderer", None)
    viewers = getattr(renderer, "_viewers", None)
    if isinstance(viewers, dict) and "dummy" in viewers and viewers["dummy"] is None:
        del viewers["dummy"]
    env.close()


class _InfoEnvelopeEnv:
    """The upstream cable environment with its camera ``info`` arrays carried losslessly.

    Every member the bridge reads (``action_space``, ``observation_space``, ``dt``, the spaces and the native
    object) is the upstream object's own; ``reset`` and ``step`` call the upstream methods and only the ``info``
    arrays of a reset/step result are re-encoded by :func:`_json_info` (zlib then base64, losslessly).  ``close``
    is the upstream ``close`` after :func:`_close_upstream` has removed the renderer's ``None`` placeholder.
    """

    def __init__(self, env):
        self._env = env

    @property
    def unwrapped(self):
        return getattr(self._env, "unwrapped", self._env)

    @property
    def action_space(self):
        return self._env.action_space

    @property
    def observation_space(self):
        return self._env.observation_space

    def reset(self, **kwargs):
        result = self._env.reset(**kwargs)
        if isinstance(result, tuple) and len(result) == 2:
            observation, info = result
            return observation, _json_info(info)
        return result

    def step(self, action):
        result = self._env.step(action)
        if isinstance(result, tuple) and len(result) == 5:
            observation, reward, terminated, truncated, info = result
            return observation, reward, terminated, truncated, _json_info(info)
        if isinstance(result, tuple) and len(result) == 4:
            observation, reward, done, info = result
            return observation, reward, done, _json_info(info)
        return result

    def close(self):
        return _close_upstream(self._env)

    def __getattr__(self, name):
        return getattr(self._env, name)


def _build_sim_env(**_options):
    """Construct the registered cable environment (envs/__init__.py:5-8) for the sim backend.

    The one ``reset`` is a warm-up outside the bridge's timed commands: it renders the four cameras through the
    upstream ``reset_model``/``_get_reset_info`` path (MujocoEnvBase.py:163-165, :157-158, :103-126) and leaves the
    environment at the fixed start pose the bridge's first reset restores, so no physics, observation, reward or
    action value changes.  It moves the OSMesa context and shader warm-up out of the first ``cap.world.step.v1``
    (5000 ms class bound), which otherwise also performs the implicit reset and renders the four cameras twice.
    """
    from robo_manip_baselines.envs.mujoco import MujocoUR5eCableEnv

    env = MujocoUR5eCableEnv()
    try:
        env.reset()
    except BaseException:
        try:
            _close_upstream(env)
        except Exception:  # noqa: BLE001 - the failed reset is the error to report, not a failed cleanup
            pass
        raise
    return _InfoEnvelopeEnv(env)


class RoboManipMujocoUR5eCable(GymnasiumDriver):
    device_id = "robomanip-ur5e-cable"
    env_id = "robo_manip_baselines/MujocoUR5eCableEnv-v0"
    #: Importing this module runs the register(...) calls; robo_manip_baselines/__init__.py imports it at package
    #: import (robo_manip_baselines/__init__.py:1-2), and the cable id is registered at envs/__init__.py:5-8.
    env_module = "robo_manip_baselines.envs"
    native = "robo_manip_baselines.envs.mujoco:MujocoUR5eCableEnv"
    backends = {"fake": ".fake:FakeMujocoUR5eCableEnv", "sim": _build_sim_env}
    display_name = "RoboManipBaselines MuJoCo UR5e cable passing"
    vendor, model = "isri-aist", "MujocoUR5eCableEnv-v0"
    tags = ["ur5e", "cable", "manipulation", "mujoco", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("MujocoUR5eCableEnv is registered as robo_manip_baselines/MujocoUR5eCableEnv-v0 with entry point "
             "robo_manip_baselines.envs.mujoco:MujocoUR5eCableEnv", source="upstream_code", ref=f"{ENV_INIT}:5-8"),
        Fact("The package imports robo_manip_baselines.envs at package import, so importing the package runs the "
             "registrations", source="upstream_code", ref=f"{PACKAGE_INIT}:1-2"),
        Fact("The documented common installation is pip install -e .", source="vendor_doc",
             ref="doc/install.md:8"),
        Fact("setup() passes only the distribution name and the version loaded from version.py, with no package "
             "data", source="upstream_code", ref="setup.py:11-14"),
        Fact("The setuptools packages.find table includes only robo_manip_baselines and its Python subpackages",
             source="upstream_code", ref="pyproject.toml:129-130"),
        Fact("The class subclasses MujocoUR5eEnvBase and passes the scene env_ur5e_cable.xml and the init qpos "
             "[pi, -pi/2, -0.75*pi, -0.25*pi, pi/2, pi/2] followed by eight zeros",
             source="upstream_code", ref=f"{CLASS_FILE}:9-32"),
        Fact("The scene is loaded relative to the class module file as ../../assets/mujoco/envs/ur5e/"
             "env_ur5e_cable.xml", source="upstream_code", ref=f"{CLASS_FILE}:16-19"),
        Fact("MujocoEnvBase subclasses gymnasium.envs.mujoco:MujocoEnv and calls it with the model path, frame_skip "
             "8, the observation space, 640x480 rendering and the default camera config",
             source="upstream_code", ref=f"{BASE_FILE}:11-38"),
        Fact("setup_camera creates one OffScreenViewer of width 640 and height 480 for every camera in the model",
             source="upstream_code", ref=f"{BASE_FILE}:52-65"),
        Fact("_get_info renders each camera's rgb_array and depth_array into info['rgb_images'] and "
             "info['depth_images'] on every step", source="upstream_code", ref=f"{BASE_FILE}:103-126"),
        Fact("The scene declares the front, left and right fixed cameras",
             source="upstream_code", ref=f"{SCENE}:17-19"),
        Fact("The UR5e body model declares the hand camera", source="upstream_code", ref=f"{BODY_FILE}:162"),
        Fact("The scene sets the MuJoCo timestep to 0.004 s", source="upstream_code",
             ref=f"{COMMON_SCENE}:3"),
        Fact("MujocoEnvBase sets sim_timestep to 0.004 s and frame_skip to 8, so one environment step advances "
             "0.032 s", source="upstream_code", ref=f"{BASE_FILE}:12-13"),
        Fact("The observation space is a Dict of three Box spaces: joint_pos (7), joint_vel (7) and wrench (6), each "
             "unbounded (-inf, inf)", source="upstream_code", ref=f"{UR5E_BASE}:25-31"),
        Fact("The observation concatenates six arm joint positions and velocities with one normalized gripper value "
             "(rad2deg of the mean gripper qpos, divided by 45 and multiplied by 255), a three-axis force and a "
             "three-axis torque", source="upstream_code", ref=f"{UR5E_BASE}:84-125"),
        Fact("step runs do_simulation(action, frame_skip) and returns (observation, reward, terminated=False, "
             "truncated=False, info); a TimeLimit wrapper would be the only truncation",
             source="upstream_code", ref=f"{BASE_FILE}:82-97"),
        Fact("reset_model restores init_qpos and init_qvel and returns the observation, so the environment reset has "
             "a fixed start pose and does not draw a random one",
             source="upstream_code", ref=f"{BASE_FILE}:163-165"),
        Fact("MujocoEnvBase sets world_random_scale to None", source="upstream_code", ref=f"{BASE_FILE}:42"),
        Fact("modify_world adds np.random uniform noise only when world_random_scale is set",
             source="upstream_code", ref=f"{CLASS_FILE}:107-118"),
        Fact("The cable reward is 1 when the position of every cable_B* body is at or below the first pole's geom "
             "centre plus 1 cm, the cable_end body meets both the x and the y threshold, and a cable segment "
             "crosses the line between the two poles with the required orientation; otherwise it is 0",
             source="upstream_code", ref=f"{CLASS_FILE}:48-105"),
        Fact("The UR5e model defines six arm joint actuators and one gripper tendon actuator",
             source="upstream_code", ref=f"{SPECIFIC_CONFIG}:4-14"),
        Fact("The arm actuator ctrlrange is -6.2831 to 6.2831 and the limited elbow ctrlrange is -3.1415 to "
             "3.1415", source="upstream_code", ref=f"{SHARED_CONFIG}:6-11"),
        Fact("The gripper actuator ctrlrange is 0 to 255", source="upstream_code", ref=f"{SPECIFIC_CONFIG}:13"),
        Fact("The scene includes the UR5e shared and specific configurations and the cable configuration",
             source="upstream_code", ref=f"{SCENE}:9-12"),
        Fact("The upstream pins gymnasium 1.0.0 and mujoco 3.1.6", source="upstream_code",
             ref="pyproject.toml:33-34"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The contract of the model as deployed (spec 05-fidelity section 2).  The fake is kinematic, so F0; the
    #: timestep is the upstream 0.004 s * 8 substeps, and the gaps say what the fake does not model.
    fidelity = {
        "engine": "mujoco:robo_manip_baselines/MujocoUR5eCableEnv-v0",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the bridge accepts a seed and echoes it, but the upstream reset_model restores init_qpos and "
                     "init_qvel and does not draw a random start, so the start state is the same for every seed; the "
                     "fake keeps the same fixed start pose, and its kinematic step is deterministic for the same "
                     "actions.  modify_world can add np.random noise when world_random_scale is set, but the "
                     "environment reset does not call it",
        },
        "timestep_ms": 32.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake is a kinematic stand-in, not MuJoCo: it moves each of the six arm joint positions toward the "
            "action value by a placeholder fraction and moves the normalized gripper value toward the gripper "
            "action; it has no rigid-body dynamics, contacts, cable or pole collision, actuator forces, sensors, "
            "noise or physics integration",
            "the reward is a placeholder 0.0 and the episode never terminates; the upstream reward is 0 or 1 from "
            "the cable geometry in MujocoUR5eCableEnv._get_reward",
            "NOT COVERED: the camera RGB and depth images of the four 640x480 cameras (front, left, right and "
            "hand) that the upstream info dictionary carries; the served cable scene has no tactile plugin sensor "
            "and emits no tactile intensity map (ur5e_integrated_specific_config.xml:17-20, "
            "MujocoEnvBase.py:73-80,128-155); the fake returns an empty info and implements no rendering",
            "the fake returns Python lists of floats; upstream returns numpy float64 arrays",
            "the fake was not compared with the real environment; the real simulator's contract is "
            "fidelity_by_backend['sim']",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
        ],
    }
    #: The contract of the real MuJoCo environment the sim backend opens (spec 05-fidelity section 2).
    #: F1: rigid-body dynamics with contacts, not validated against a physical arm or cable: the simulation call is
    #: MujocoEnvBase.py:82-88, the integrator is implicitfast (env_ur5e_common.xml:3), and the cable, the poles, the
    #: weld and the contact exclusions are env_ur5e_cable.xml:37-64.  The reset is Gymnasium 1.0.0's MujocoEnv.reset
    #: (mj_resetData) followed by reset_model, which restores init_qpos and init_qvel (MujocoEnvBase.py:163-165); the
    #: default world_random_scale None is MujocoEnvBase.py:42; the timestep is MujocoEnvBase.py:12-13 with
    #: env_ur5e_common.xml:3; the camera images are MujocoEnvBase.py:103-126.  The engine is MuJoCo
    #: (MujocoEnvBase.py:3-6,29-38) at the pinned release 3.1.6 (pyproject.toml:33-34).
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:3.1.6",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "seeded",
                "seed_control": "parameter",
                "notes": "the bridge forwards the explicit or queued seed "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:3215-3224,3581-3596) and the wrapper's reset passes "
                         "it on to Gymnasium 1.0.0's Env.reset(seed=seed), which initialises the generator before "
                         "the MuJoCo data is reset; reset_model then restores the fixed init_qpos and init_qvel "
                         "(MujocoEnvBase.py:163-165). The served reset, step, observation, reward and render paths "
                         "draw no random number (MujocoEnvBase.py:82-97,103-158; MujocoUR5eCableEnv.py:48-118; "
                         "MujocoUR5eEnvBase.py:84-125), and the force and torque sensors have no configured noise "
                         "(ur5e_integrated_specific_config.xml:17-20). modify_world would draw np.random noise "
                         "only when world_random_scale is set (MujocoUR5eCableEnv.py:107-118); its default is None "
                         "(MujocoEnvBase.py:42)",
            },
            "timestep_ms": 32.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "MuJoCo models contact and friction, six arm actuators, a tendon-driven gripper, and a cable made "
                "of damped jointed links; the observation reports simulated force and torque. No physical "
                "validation is claimed (env_ur5e_cable.xml:37-64; cable_body.xml:2-16; "
                "ur5e_integrated_shared_config.xml:6-15,51-59; ur5e_integrated_specific_config.xml:4-20,32-37; "
                "MujocoUR5eEnvBase.py:106-125)",
                "the rgb and depth images of the front, left, right and hand cameras are rendered offscreen at "
                "640x480 on every step (MujocoEnvBase.py:52-65,82-88,103-126; env_ur5e_cable.xml:17-19; "
                "ur5e_integrated_body.xml:162) and are carried in info as lossless zlib-compressed base64 "
                "envelopes with dtype, shape and raw C-order bytes (this driver's _json_info): the pixel values "
                "are unchanged, but each array is a JSON object instead of a nested number list. The receipt's "
                "state_hash_after covers those envelopes; the state_hash of the step output does not cover info",
                "no protocol snapshot or restore: this backend configures no checkpoint profile. A full "
                "environment reset is available",
                "no wall-clock pacing. One protocol tick is one environment control call, nominally 32 ms of "
                "simulated time, composed of eight 4 ms MuJoCo physics steps (MujocoEnvBase.py:12-13,29-33,82-83; "
                "env_ur5e_common.xml:3)",
            ],
        },
    }
