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
MuJoCo environment instead.  The upstream environment uses MuJoCo's 0.002 s physics timestep (scene.xml:6) and
``frame_skip`` 40 (base_robot_env.py:37), so one ``env.step`` integrates 40 physics steps and covers an 80 ms
control period (base_robot_env.py:275-296).  On the sim backend, ``timestep_ms`` is that 80 ms control period
and there is no ``timing_by_backend`` entry: MuJoCo can reset ``data.time`` from inside ``mj_step``, so the
physics steps inside a call are not counted.  The fake keeps the 80 ms step interval and not the engine.  Every
constant and rule below cites a line of the clone at the pinned commit
89b7e23cc5acbd9a164222fa548cb0113684523e.  This package is model-authored and unreviewed (``reviewed_by`` stays
null).  ``sim.lock.json`` records a later run of the sim backend on MuJoCo 3.2.7.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "homestri_ur5e_rl/envs/base_robot/base_robot_env.py"
MUJOCO_ENV = "homestri_ur5e_rl/envs/mujoco/mujoco_env.py"
SCENE = "homestri_ur5e_rl/envs/assets/base_robot/scene.xml"
#: Sim profile and step notes.  One control call is frame_skip 40 physics steps of 2 ms
#: (scene.xml:6, base_robot_env.py:37, :275-296, mujoco_env.py:402-405), an 80 ms control period.
#: The fake backend does not use this text.
_SIM_STEP_NOTE = (
    "Physics timestep 2 ms (homestri_ur5e_rl/envs/assets/base_robot/scene.xml:6); "
    "one control call integrates frame_skip 40 physics steps "
    "(homestri_ur5e_rl/envs/base_robot/base_robot_env.py:37, :275-296; "
    "homestri_ur5e_rl/envs/mujoco/mujoco_env.py:402-405), "
    "an 80 ms control period. timestep_ms is that control period. The step output counts control ticks; "
    "the physics steps inside a tick are not counted."
)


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
    #: No ``timing_by_backend`` entry for sim.  One ``BaseRobot.step`` is one control call of ``frame_skip``
    #: 40 physics steps of the 0.002 s timestep (base_robot_env.py:37, :275-296; scene.xml:6;
    #: mujoco_env.py:402-405), an 80 ms control period, and ``timestep_ms`` names that period.  The constructed
    #: environment stores model and data (mujoco_env.py:72) and ``model.opt.timestep`` is the physics timestep
    #: (mujoco_env.py:170), but the served scene enables warmstart and does not disable numerical autoreset
    #: (scene.xml:6-8).  MuJoCo 3.2.7 ``mj_step`` calls ``mj_checkPos``, ``mj_checkVel`` and ``mj_checkAcc``,
    #: which call ``mj_resetData`` on a bad position, velocity or acceleration unless autoreset is disabled
    #: (src/engine/engine_forward.c:52-98, :1069-1076); ``mj_defaultOption`` leaves ``disableflags`` at 0
    #: (src/engine/engine_io.c:161) and ``mj_resetData`` sets ``data.time`` to 0 (src/engine/engine_io.c:1900).
    #: A reset at clock zero can still match the nominal before-and-after ``data.time`` delta
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:3376-3410; MHS/sdk/docs/simulation-timing.md:45-58), so the physics
    #: steps inside the call are not declared.  Explicit reset calls ``mj_resetData`` and then ``mj_forward``
    #: and does not call ``mj_step`` (mujoco_env.py:391-400).  The fake backend is not listed and keeps its
    #: 80 ms environment-step contract.
    #: The fidelity contract of the real MuJoCo environment the sim backend opens (spec 05-fidelity section 2.1,
    #: FID-002).  It is F1: rigid-body dynamics with contacts, with no validated actuator/sensor/noise model and no
    #: validation against the physical arm, gripper or cable.  Each value cites the line it describes:
    #: * engine: MuJoCo 3.2.7 is the recorded deployment (sim.lock.json:32, :49).  setup.py:9 requires mujoco and
    #:   states no version.  mujoco_env.py:384 loads the MJCF with MjModel.from_xml_path and :405 calls mj_step.
    #: * F1: the scene has a floor plane and collision geoms with contact exclusions (scene.xml:158-160, :184-225,
    #:   :352-359), the controller applies joint torques (operational_space_controller.py:98-104, :144-150) and
    #:   do_simulation runs mj_step (base_robot_env.py:275-296; mujoco_env.py:402-410).
    #: * timestep_ms 80.0: the control period.  scene.xml:6 sets the 0.002 s physics timestep and one env.step
    #:   integrates frame_skip 40 of those steps (base_robot_env.py:37, :275-296; mujoco_env.py:402-405).
    #:   The profile operating_notes and the step notes name both numbers.  There is no timing_by_backend entry.
    #: * determinism none and seed_control none: reset passes the seed to Gymnasium (mujoco_env.py:145-155) and
    #:   the inspected physics reset and step do not use it (base_robot_env.py:313-319; mujoco_env.py:391-400;
    #:   base_robot_env.py:270-303).  One fresh-endpoint trajectory matched.  The bridge hash includes the episode
    #:   counter (MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1760, :2226), so a later reset on the same endpoint
    #:   changes the hash.
    #: * realtime_factor 0 and clock lockstep: only step and reset advance the model, and neither sleeps or starts a
    #:   clock (base_robot_env.py:270-303; mujoco_env.py:145-160, :402-410).
    #: * reset full: reset calls mj_resetData and reset_model restores the fixed qpos/qvel
    #:   (mujoco_env.py:145-160, :391-392; base_robot_env.py:313-319).
    #: * snapshot_restore false: the class provides set_state and a qpos/qvel state_vector but no get_state
    #:   (mujoco_env.py:191-193, :394-400), and this driver declares no checkpoint_by_backend.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco 3.2.7",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "MujocoEnv.reset passes the supplied seed to Gymnasium's super().reset(seed=seed) "
                         "(mujoco_env.py:145-155) before reset_model restores the fixed init_qpos/init_qvel "
                         "(base_robot_env.py:313-319). The inspected physics reset and step do not use that "
                         "generator (mujoco_env.py:391-400; base_robot_env.py:270-303). One fresh-endpoint "
                         "trajectory matched. The MHS Gymnasium bridge includes the episode counter in the state "
                         "hash (MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1760, :2226), so a later reset on the "
                         "same endpoint changes the hash even when the native trajectory repeats.",
            },
            "timestep_ms": 80.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics with contacts: the operational-space controller computes joint torques from "
                "the model's mass matrix and site Jacobian "
                "(homestri_ur5e_rl/controllers/operational_space_controller.py:98-104, :144-150), the scene has a "
                "floor plane and collision geoms with contact exclusions (scene.xml:158-160, :184-225, :352-359), "
                "and the step loop calls mj_step through do_simulation (base_robot_env.py:275-296; "
                "mujoco_env.py:402-410). The arm joints use MuJoCo motor actuators and the gripper a general "
                "actuator (scene.xml:393-408); the force/torque sensors are declared with no noise model "
                "(scene.xml:410-413), and contacts, friction, the Robotiq 2F-85 actuator model and the flexible "
                "cable (wire.xml:16-19, :34-64) are not validated against a physical UR5e, gripper or cable; no "
                "actuator, sensor or measurement-noise dynamics are identified, so F2 and F3 are not claimed",
                "the seventh action value is written unchanged to ctrl[6] (base_robot_env.py:294) while the "
                "gripper actuator's ctrlrange is 0 to 255 (scene.xml:404-408) and the action space is [-1, 1] "
                "(base_robot_env.py:65), so the commanded gripper value stays in [-1, 1]: only the 0..1 part of "
                "the actuator's control range is available",
                "step always returns reward 0.0, terminated=False, truncated=False and an empty info dict "
                "(base_robot_env.py:301-303); the environment defines no task success, contact event or failure "
                "signal, even though the physics includes contacts",
                "no snapshot or restore: the base class provides set_state (mujoco_env.py:394-400) and a qpos/qvel "
                "state_vector (mujoco_env.py:191-193) but no get_state, and this driver declares no "
                "checkpoint_by_backend, so only a full reset is offered",
                "no wall-clock pacing (realtime_factor 0): a tick is one control call that integrates frame_skip 40 "
                "physics steps of 2 ms, an 80 ms control period, and timestep_ms names that control period "
                "(scene.xml:6; base_robot_env.py:37, :275-296; mujoco_env.py:402-405). The physics steps inside "
                "a tick are not counted and the step output counts control ticks, because the served scene "
                "enables warmstart and leaves numerical autoreset enabled (scene.xml:6-8; MuJoCo 3.2.7 "
                "src/engine/engine_io.c:161 sets disableflags to 0) and mj_step calls mj_checkPos, mj_checkVel "
                "and mj_checkAcc, which call mj_resetData and set data.time to 0 on a bad position, velocity or "
                "acceleration (src/engine/engine_forward.c:52-98, :1069-1076; src/engine/engine_io.c:1900), so a "
                "reset at clock zero can still match the nominal before-and-after data.time delta "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:3376-3410; MHS/sdk/docs/simulation-timing.md:45-58)",
                "The served scene includes the elasticity cable at scene.xml:14. wire.xml:56-63 supplies model "
                "constants whose measurement and calibration provenance is undisclosed.",
                "deployment: the environment is loaded from the editable source tree; a non-editable wheel built "
                "from setup.py:6 (find_packages, no package data) omits the envs/mujoco and utils modules and the "
                "envs/assets MJCF that base_robot_env.py:11, :41-44 imports and loads",
                "One eight-step trajectory matched across fresh endpoints. Physical UR5e, gripper and cable "
                "validation is unreported.",
            ],
        },
    }

    @classmethod
    def _fill_model(cls, model, instance, problems):
        super()._fill_model(model, instance, problems)
        # The fake backend keeps the contract it already publishes.  These notes exist only on the sim model.
        if instance is None or getattr(instance, "backend", None) != "sim":
            return
        step = model.binding("cap.world.step.v1")
        if step is None:
            return
        model.operating_notes = (_SIM_STEP_NOTE,)
        step.title = _SIM_STEP_NOTE
        schema = step.input_schema
        properties = schema.get("properties") if isinstance(schema, dict) else None
        ticks = properties.get("ticks") if isinstance(properties, dict) else None
        if isinstance(ticks, dict):
            ticks["description"] = _SIM_STEP_NOTE
