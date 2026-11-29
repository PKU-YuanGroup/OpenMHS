"""OpenMHS driver for gh.ian-chuang/homestri-ur5e-rl: the BaseRobot-v0 MuJoCo Gymnasium environment.

The upstream repository is a MuJoCo Gymnasium environment for manipulating flexible objects with a UR5e robot arm
and a Robotiq 2F-85 gripper (README.md:3, :11-13).  ``BaseRobot`` (base_robot_env.py:24) extends the repository's
``MujocoEnv``; its observation space is a 28-element unbounded float64 ``Box`` (base_robot_env.py:46) and its action
space is a 7-element ``Box`` whose elements are between -1.0 and 1.0 (base_robot_env.py:65).  It is registered as
``BaseRobot-v0`` (``homestri_ur5e_rl/__init__.py:3-6``).

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the whole contract
from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action
``{values: [7 numbers]}`` bounded by the action space, ``cap.world.reset.v1`` takes ``{seed, options}`` and
``cap.world.seed.v1`` takes ``{seed}``.  The device is simulated (R0): there is no hardware backend, no e-stop path
to a machine and no operator-required limit.

The gate cannot import gymnasium, gymnasium-robotics or mujoco (setup.py:7-12), so ``backends["fake"]`` is this
package's own kinematic stand-in for ``BaseRobot`` (fake.py).  A backend name that ``backends`` does not list
(``sim``) is served by ``gymnasium.make("BaseRobot-v0")`` (GymnasiumDriver.open_native).  ``env_module`` names the
package whose import runs the registration at ``homestri_ur5e_rl/__init__.py:1-6``; the bridge imports it before
``gymnasium.make``.  The README installs the repository with ``pip install -e .`` (README.md:48-50), and that editable
install matters: ``setup.py:6`` is ``packages=find_packages()`` with no package data, so a non-editable wheel keeps
only the packages that have an ``__init__.py`` and none of ``homestri_ur5e_rl/envs/assets/``.  The editable install
therefore leaves ``homestri_ur5e_rl/envs/mujoco``, ``homestri_ur5e_rl/utils`` and the MJCF assets next to the code
that imports and loads them (base_robot_env.py:11, :41-44).

The ``fidelity`` attribute describes the model as deployed on the checked fake backend (spec 05-fidelity FID-002):
F0, because the fake is kinematic and has no MuJoCo dynamics.  ``fidelity_by_backend["sim"]`` describes the real
MuJoCo environment instead.  The upstream environment uses MuJoCo with a 0.002 s timestep and a frame skip of 40,
i.e. 80 ms per environment step (scene.xml:6, base_robot_env.py:37); the fake uses the same step interval but not the
engine.  Every constant and rule below cites a line of the clone at the pinned commit
89b7e23cc5acbd9a164222fa548cb0113684523e.  This package is model-authored and unreviewed: the real environment was
not run where this driver was written.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "homestri_ur5e_rl/envs/base_robot/base_robot_env.py"
MUJOCO_ENV = "homestri_ur5e_rl/envs/mujoco/mujoco_env.py"
SCENE = "homestri_ur5e_rl/envs/assets/base_robot/scene.xml"


class HomestriUR5e(GymnasiumDriver):
    device_id = "homestri-ur5e"
    env_id = "BaseRobot-v0"
    #: The environment id is registered by importing the package, not by gymnasium's own registry
    #: (homestri_ur5e_rl/__init__.py:1-6 calls register at import time; the clone's own script imports it first,
    #: scripts/test_base_robot_env.py:1-2).
    env_module = "homestri_ur5e_rl"
    native = "homestri_ur5e_rl.envs.base_robot:BaseRobot"
    backends = {"fake": ".fake:FakeBaseRobot"}
    display_name = "homestri-ur5e-rl BaseRobot-v0 (MuJoCo simulation)"
    vendor, model = "ian-chuang", "homestri-ur5e-rl"
    tags = ["homestri", "ur5e", "robotiq-2f85", "mujoco", "gymnasium", "simulation", "reinforcement-learning"]
    facts = [
        Fact("The repository is a MuJoCo Gymnasium environment for manipulating flexible objects with a UR5e "
             "robot arm and a Robotiq 2F-85 gripper", source="vendor_doc", ref="README.md:3"),
        Fact("The repository combines a MuJoCo simulation of the arm, gripper and flexible cable with Gymnasium "
             "integration and a graphical environment view", source="vendor_doc", ref="README.md:11-13"),
        Fact("The repository declares the dependencies gymnasium-robotics, mujoco, gymnasium and pynput",
             source="upstream_code", ref="setup.py:7-12"),
        Fact("The package registers the environment id BaseRobot-v0 with entry point "
             "homestri_ur5e_rl.envs.base_robot:BaseRobot", source="upstream_code",
             ref="homestri_ur5e_rl/__init__.py:3-6"),
        Fact("The README installs the repository with pip install -e .", source="vendor_doc", ref="README.md:48-50"),
        Fact("setup.py installs find_packages() and declares no package data or include_package_data",
             source="upstream_code", ref="setup.py:3-13"),
        Fact("BaseRobot is a subclass of the repository's MujocoEnv", source="upstream_code", ref=f"{ENV}:24"),
        Fact("The BaseRobot constructor defaults are model_path ../assets/base_robot/scene.xml and frame_skip=40",
             source="upstream_code", ref=f"{ENV}:34-40"),
        Fact("The observation space is a Box with low=-inf, high=inf, shape=(28,) and dtype float64",
             source="upstream_code", ref=f"{ENV}:46"),
        Fact("The action space is a Box with low=-1.0, high=1.0, shape=(7,) and dtype float64",
             source="upstream_code", ref=f"{ENV}:65"),
        Fact("The MuJoCo model uses the implicitfast integrator, angles in radians and a timestep of 0.002 s",
             source="upstream_code", ref=f"{SCENE}:2-6"),
        Fact("The initial joint configuration sets shoulder_lift, elbow and wrist_1 to -pi/2 and wrist_2 to pi/2",
             source="upstream_code", ref=f"{ENV}:216-223"),
        Fact("Each step runs the operational-space controller with action[:6], writes action[6] to the seventh "
             "control channel and calls do_simulation(ctrl, n_frames=1) once per frame_skip iteration",
             source="upstream_code", ref=f"{ENV}:275-296"),
        Fact("step returns the observation with reward 0.0, terminated=False, truncated=False and an empty info "
             "dictionary", source="upstream_code", ref=f"{ENV}:301-303"),
        Fact("The observation concatenates the robot qpos and qvel returned by robot_get_obs",
             source="upstream_code", ref=f"{ENV}:305-311"),
        Fact("reset_model restores init_qpos and init_qvel with set_state and returns the observation",
             source="upstream_code", ref=f"{ENV}:313-319"),
        Fact("MujocoEnv.reset accepts seed and options and calls gymnasium's super().reset(seed=seed) before the "
             "model reset", source="upstream_code", ref=f"{MUJOCO_ENV}:145-160"),
        Fact("The gripper actuator robot0:2f85:fingers_actuator is a general actuator with ctrlrange 0 to 255 and "
             "forcerange -5 to 5", source="upstream_code", ref=f"{SCENE}:404-408"),
        Fact("The README states that the repository is not actively maintained and is experimental",
             source="vendor_doc", ref="README.md:27"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fidelity contract of the model as deployed on the fake backend (spec 05-fidelity section 2.1, FID-002).
    #: The step interval 80.0 ms is frame_skip 40 (base_robot_env.py:37) times the 0.002 s MuJoCo timestep
    #: (scene.xml:6); the fake reproduces that interval but not the engine.
    fidelity = {
        "engine": "gymnasium:BaseRobot-v0",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake reset draws its start state from Python's random.Random(seed); the upstream MuJoCo "
                     "environment uses its own random generator, so one seed does not reproduce the same trajectory "
                     "on the fake and upstream",
        },
        "timestep_ms": 80.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake backend is kinematic, not MuJoCo: it has no rigid-body dynamics, contacts, friction, "
            "actuator or sensor model, and it only integrates the seven action values into a stand-in state",
            "the upstream operational-space controller, the Robotiq 2F-85 gripper and the flexible cable are not "
            "modelled by the fake",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms only",
            "the fake was not compared with the upstream environment: gymnasium, gymnasium-robotics and mujoco "
            "were not importable where the gate ran",
            "snapshot and restore are not offered: BaseRobot inherits set_state but exposes no get_state",
            "no physical UR5e is modelled and nothing was validated against hardware",
        ],
    }
    #: The fidelity contract of the real MuJoCo environment the sim backend opens (spec 05-fidelity section 2.1,
    #: FID-002).  F1: rigid-body dynamics with contacts; no actuator/sensor noise model and no validation against
    #: the physical arm, gripper or cable.  Every value cites the line it describes.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "seeded",
                "seed_control": "parameter",
                "notes": "MujocoEnv.reset accepts seed and options and calls gymnasium's super().reset(seed=seed) "
                         "(mujoco_env.py:145-160); BaseRobot.reset_model then restores the repository's fixed "
                         "init_qpos/init_qvel with set_state (base_robot_env.py:313-319), so no random state depends "
                         "on the seed.  The scene uses the deterministic implicitfast integrator (scene.xml:4), so "
                         "the same initial state and controls advance identically; the seed is accepted but a "
                         "different seed does not change the trajectory.",
            },
            "timestep_ms": 80.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "rigid-body dynamics with contacts only: the operational-space controller (base_robot_env.py:98-128) "
                "computes torques from the model's mass matrix and Jacobian, but contacts, friction, actuator and "
                "sensor fidelity are not validated against a physical UR5e, the Robotiq 2F-85 or the cable",
                "the seventh action value is written unchanged to ctrl[6] (base_robot_env.py:294), the gripper "
                "actuator whose ctrlrange is 0 to 255 (scene.xml:404-408), while the action space is [-1, 1] "
                "(base_robot_env.py:65): only the lower part of the gripper range is reachable",
                "step always returns reward 0.0, terminated=False, truncated=False and an empty info dict "
                "(base_robot_env.py:301-303); no task success, contact event or failure is modelled",
                "no snapshot or restore: BaseRobot inherits set_state (mujoco_env.py:394-400) but exposes no "
                "get_state, so only a full reset is offered",
                "no wall-clock pacing: realtime_factor 0, one tick advances simulated time by timestep_ms only; the "
                "80 ms is frame_skip 40 (base_robot_env.py:37) at the 0.002 s timestep (scene.xml:6)",
                "the model includes the built-in elasticity cable plugin (wire.xml:16-19, :56-58), and the "
                "deployed engine is pinned to mujoco==3.2.7 because the controller calls "
                "mujoco.mj_fullM(model, M, data.qM) (utils/mujoco_utils.py:33-36), an API the last install's "
                "mujoco 3.17.0 no longer has",
                "the environment is loaded from the editable source tree: a non-editable wheel built from "
                "setup.py:6 (find_packages, no package data) omits the envs/mujoco and utils modules and the "
                "envs/assets MJCF that base_robot_env.py:11, :41-44 imports and loads",
                "the real environment was not run where this driver was written; the orchestrator's sim gate is "
                "the execution that checks construction, reset and step",
            ],
        },
    }
