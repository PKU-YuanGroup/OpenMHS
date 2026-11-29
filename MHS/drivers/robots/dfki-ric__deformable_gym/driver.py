"""OpenMHS driver for gh.dfki-ric/deformable_gym: the FloatingMiaGraspInsole-v0 Gymnasium environment.

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
whole contract from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` where the action is
a 10-value Box (``{"values": [...]}``: 3 end-effector position offsets, 4 orientation offsets and 3 finger
commands), ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The device is
simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required limit.

The fake backend is the package's own pure Python environment (``fake.py``), because the upstream package needs
PyBullet, a deformable-body simulation and numpy, and package code never imports or runs the clone.  A backend name
that ``backends`` does not list (``sim``) is served by ``GymnasiumDriver.open_native``: the bridge imports
``env_module = "deformable_gym"`` (the module body runs the ``register(...)`` call at
``deformable_gym/__init__.py:6-14``) and then calls ``gymnasium.make(env_id)``; that path needs the upstream package
installed and is left to the orchestrator's sim run (README.md:78 documents the same ``gymnasium.make``).

The class-level ``fidelity`` is the FAKE backend's contract: F0, because the pure Python stand-in does not integrate
the upstream PyBullet step.  ``fidelity_by_backend["sim"]`` is the real simulator's own complete contract: F1,
PyBullet rigid-body and soft-body dynamics with contacts.  Every upstream constant and rule cites a line of the
clone at the pinned commit (5b67bc9eb28f3c4356c49d0192906fec1752d1a1); the determinism note also cites the MHS
Gymnasium bridge's episode counter.  This package is model-authored and unreviewed: the local
gate checks the fake backend, and the orchestrator runs the sim backend separately.
"""

from mhs.driver import Fact, GymnasiumDriver

INIT = "deformable_gym/__init__.py"
ENV = "deformable_gym/envs/floating_mia_grasp_env.py"
BASE = "deformable_gym/envs/base_env.py"
GRASP = "deformable_gym/envs/grasp_env.py"
BULLET = "deformable_gym/envs/bullet_simulation.py"
MIA = "deformable_gym/robots/mia_hand.py"
SENSORS = "deformable_gym/robots/sensors.py"
PYBULLET_HELPER = "deformable_gym/helpers/pybullet_helper.py"
URDF = "deformable_gym/assets/robots/urdf/mia_hand.urdf"


class FloatingMiaGrasp(GymnasiumDriver):
    device_id = "floating_mia_grasp"
    env_id = "FloatingMiaGraspInsole-v0"
    #: Importing this package runs the register(...) call at deformable_gym/__init__.py:6-14.
    env_module = "deformable_gym"
    native = "deformable_gym.envs.floating_mia_grasp_env:FloatingMiaGraspEnv"
    backends = {"fake": ".fake:FakeFloatingMiaGraspEnv"}
    display_name = "deformable_gym FloatingMiaGraspInsole-v0 (PyBullet simulation)"
    vendor, model = "DFKI RIC", "FloatingMiaGraspInsole-v0"
    tags = ["grasping", "deformable-object", "reinforcement-learning", "simulation", "pybullet", "gymnasium"]
    facts = [
        Fact("Importing deformable_gym runs the module-level register(...) call that registers "
             "FloatingMiaGraspInsole-v0 with entry point "
             "deformable_gym.envs.floating_mia_grasp_env:FloatingMiaGraspEnv, object_name "
             "'insole_on_conveyor_belt/back' and observable_object_pos True", source="upstream_code",
             ref=f"{INIT}:6-14"),
        Fact("The documented example creates the environment with gymnasium.make('FloatingMiaGraspInsole-v0')",
             source="vendor_doc", ref="README.md:78"),
        Fact("The floating Mia action space bounds the 3 end-effector position offsets by +-0.0005 and the 4 "
             "orientation offsets by +-0.000005", source="upstream_code", ref=f"{ENV}:65-66"),
        Fact("The action space has 10 values: 3 position offsets, 4 orientation offsets and 3 finger commands",
             source="upstream_code", ref=f"{ENV}:117-134"),
        Fact("The finger bounds of the action space are selected from the motor array with actuated_finger_ids "
             "[0, 1, 5]", source="upstream_code", ref=f"{ENV}:88-89"),
        Fact("The observation is the end-effector pose (7 values), 3 finger joint positions and 6 force readings; "
             "with observable_object_pos it appends 3 object position values", source="upstream_code",
             ref=f"{ENV}:162-174"),
        Fact("The observation space bounds the position by -2..2 (z 0..2), the quaternion by -1..1, the three "
             "finger positions by the motor limits, the six forces by -10..10 and the object position by -2..2",
             source="upstream_code", ref=f"{ENV}:91-115"),
        Fact("The default horizon is 100 environment steps", source="upstream_code", ref=f"{BASE}:45"),
        Fact("BaseBulletEnv.step terminates the episode when step_counter reaches the horizon", source="upstream_code",
             ref=f"{BASE}:171"),
        Fact("The simulation registers a time_step subsystem at 100 Hz, with a default time_delta of 0.001 s",
             source="upstream_code", ref=f"{BASE}:48-72"),
        Fact("BulletSimulation connects a pybullet_utils BulletClient", source="upstream_code",
             ref=f"{BULLET}:40-42"),
        Fact("BulletTiming.step advances PyBullet with the client's stepSimulation", source="upstream_code",
             ref=f"{BULLET}:176-185"),
        Fact("GraspEnv constructs BaseBulletEnv with soft=True", source="upstream_code", ref=f"{GRASP}:33"),
        Fact("BulletSimulation.reset uses PyBullet's RESET_USE_DEFORMABLE_WORLD when soft is set",
             source="upstream_code", ref=f"{BULLET}:58-62"),
        Fact("BulletSimulation sets PyBullet's physics timestep from time_delta with setTimeStep",
             source="upstream_code", ref=f"{BULLET}:66"),
        Fact("BulletTiming.add_subsystem converts the 100 Hz time_step trigger to max(1, round(1.0 / frequency / "
             "dt)) = 10 physics steps of the 1 ms timestep", source="upstream_code", ref=f"{BULLET}:148-152"),
        Fact("BulletSimulation.step_to_trigger runs BulletTiming.step until the time_step trigger fires",
             source="upstream_code", ref=f"{BULLET}:84-94"),
        Fact("BulletSimulation calls setRealTimeSimulation with real_time, whose BaseBulletEnv default is False",
             source="upstream_code", ref=f"{BULLET}:65"),
        Fact("GraspEnv's default initial-state sampler is a FixedSampler of INITIAL_POSE", source="upstream_code",
             ref=f"{GRASP}:28-31"),
        Fact("BaseBulletEnv.reset resets the robot, the step counter and the timing, then simulates one time_delta "
             "step", source="upstream_code", ref=f"{BASE}:109-114"),
        Fact("Mia hand motors use PyBullet POSITION_CONTROL with maxVelocity and force", source="upstream_code",
             ref=f"{PYBULLET_HELPER}:157-164"),
        Fact("The simulated Mia hand force sensors clip every reading to the sensor limits", source="upstream_code",
             ref=f"{SENSORS}:182-183"),
        Fact("BaseBulletEnv.reset accepts an options mapping with a hard_reset key that reloads the simulation",
             source="upstream_code", ref=f"{BASE}:104-105"),
        Fact("BaseBulletEnv.reset passes seed and options to gymnasium's Env.reset through "
             "super().reset(seed=seed, options=options)", source="upstream_code", ref=f"{BASE}:97-102"),
        Fact("The reward is 0.0 until the episode terminates; on termination it is +1.0 when the released "
             "object's height is at least 0.9 and -1.0 otherwise", source="upstream_code", ref=f"{GRASP}:60-79"),
        Fact("The initial hand pose is position (0.03, -0.025, 1.0) with Euler angles (-pi/8, pi, 0) converted "
             "by pybullet.getQuaternionFromEuler", source="upstream_code", ref=f"{ENV}:37-39"),
        Fact("MiaHand._correct_index_limit sets the index finger's lower limit to 0.0 and keeps its upper limit",
             source="upstream_code", ref=f"{MIA}:34-37"),
        Fact("The j_index_fle URDF limit is -1.399999976 to 1.399999976", source="upstream_code",
             ref=f"{URDF}:312"),
        Fact("The j_little_fle URDF limit is 0 to 1.396260023", source="upstream_code", ref=f"{URDF}:326"),
        Fact("The j_thumb_opp URDF limit is -0.628 to 0.0", source="upstream_code", ref=f"{URDF}:371"),
        Fact("MiaHand.get_sensor_readings returns six force values", source="upstream_code", ref=f"{MIA}:91-102"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fake backend's own contract (the gate serves this backend).  It is F0 because the stand-in integrates no
    #: upstream dynamics: its step copies the commanded finger positions and keeps the forces and the object fixed
    #: (fake.py).  The real simulator's complete contract is ``fidelity_by_backend["sim"]`` below.
    #: ``timestep_ms`` 10.0 copies the upstream 100 Hz control period (deformable_gym/envs/base_env.py:72); the fake
    #: does not integrate PyBullet's 1 ms physics timestep (deformable_gym/envs/base_env.py:48).
    fidelity = {
        "engine": "analytic:FakeFloatingMiaGraspEnv (pure Python, no PyBullet)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake stores reset(seed) or cap.world.seed.v1 but draws no random value; the fixed initial "
                     "hand pose of floating_mia_grasp_env.py:37-39 makes every episode start identical, so one "
                     "seed and one action sequence repeat this fake.  Upstream reset passes the seed to "
                     "gymnasium's Env.reset (deformable_gym/envs/base_env.py:102); the fake's trajectories are not "
                     "the upstream PyBullet trajectories and no seed makes them so",
        },
        "timestep_ms": 10.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake is a scripted stand-in for a PyBullet soft-body grasping task; it runs "
            "no PyBullet step (the real step is deformable_gym/envs/bullet_simulation.py:183), has no contacts, "
            "deformation, friction, actuator, sensor or noise model, copies the finger positions from the command, "
            "keeps the force readings at zero and never moves the object",
            "the fake's terminal reward is a placeholder; the upstream reward releases the object, advances the "
            "deformable simulation and tests the object mesh height (deformable_gym/envs/grasp_env.py:60-79)",
            "the published action bounds select motor-array entries 0, 1 and 5 while the commands are applied to "
            "the actuated real joints (index, mrl, thumb); the fake keeps the published bounds and does not model "
            "the joint mapping",
            "timestep_ms 10.0 copies the upstream 100 Hz control period (deformable_gym/envs/base_env.py:72) so a "
            "fake tick matches one upstream environment step; the fake does not integrate the 1 ms PyBullet "
            "physics timestep (deformable_gym/envs/base_env.py:48) or the 10 substeps of one upstream step",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms only",
            "the fake returns 19-value Python lists; upstream returns numpy float64 observation arrays and has a "
            "render_mode with a PyBullet GUI",
            "the fake was never compared with a run of the upstream environment; the fake itself needs no "
            "pybullet, numpy or pytransform3d, though the sim install supplies them",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
            "no physical device is modelled and the fake was never validated against one",
        ],
    }
    #: The sim backend's own contract (the real upstream environment built by gymnasium.make(env_id) after importing
    #: deformable_gym, whose register call is at deformable_gym/__init__.py:6-14; README.md:78 shows the make call).
    #: Every value below is supported by a pinned source line or the SDK's Gymnasium bridge contract.
    #: * engine ``pybullet``: BulletSimulation connects a pybullet_utils BulletClient
    #:   (deformable_gym/envs/bullet_simulation.py:40-42) and BulletTiming.step calls stepSimulation
    #:   (deformable_gym/envs/bullet_simulation.py:176-185); GraspEnv constructs BaseBulletEnv with soft=True
    #:   (deformable_gym/envs/grasp_env.py:33) and the soft world is reset with RESET_USE_DEFORMABLE_WORLD
    #:   (deformable_gym/envs/bullet_simulation.py:58-62).
    #: * fidelity_level F1: PyBullet rigid-body and deformable soft-body dynamics with contacts and gravity; the
    #:   actuator is a PyBullet position-controlled joint (deformable_gym/helpers/pybullet_helper.py:157-164) and the
    #:   six force readings are clipped sensor values (deformable_gym/robots/sensors.py:133-183), but no noise model
    #:   is stated and neither the actuator nor the sensors were validated against the physical Mia hand, so F2 is
    #:   not claimed.
    #: * determinism: BaseBulletEnv.reset passes seed and options to gymnasium's Env.reset
    #:   (deformable_gym/envs/base_env.py:97-102); the deployed environment uses a FixedSampler of INITIAL_POSE
    #:   (deformable_gym/envs/grasp_env.py:28-31; floating_mia_grasp_env.py:37-39) whose sample_initial_pose
    #:   returns the fixed array without an RNG (deformable_gym/envs/sampler.py:11-16), so the seed controls no
    #:   draw.  The pinned source states no cross-build bit-exact PyBullet replay and no repeatability test
    #:   exists; the MHS Gymnasium bridge also includes an incrementing episode counter in each state hash
    #:   (MHS/sdk/src/mhs/bridge/gymnasium.py:1391-1397 and :1862).  No determinism kind is claimed.
    #: * timestep_ms 1.0: the PyBullet physics timestep is the BaseBulletEnv time_delta default 0.001 s
    #:   (deformable_gym/envs/base_env.py:48), set with setTimeStep
    #:   (deformable_gym/envs/bullet_simulation.py:66); the 100 Hz time_step subsystem
    #:   (deformable_gym/envs/base_env.py:72) stores max(1, round(1.0 / 100 / 0.001)) = 10 physics steps
    #:   (deformable_gym/envs/bullet_simulation.py:148-152) and step_to_trigger runs until that trigger fires
    #:   (deformable_gym/envs/bullet_simulation.py:84-94).  The 10 ms is the control period of one served tick;
    #:   timestep_ms is the 1 ms physics step.  The reset pre-runs one physics step
    #:   (deformable_gym/envs/base_env.py:113-114), so the first step after a reset runs 9 and later steps 10.
    #: * realtime_factor 0 and clock lockstep: real_time defaults to False (deformable_gym/envs/base_env.py:44) and
    #:   is passed to setRealTimeSimulation (deformable_gym/envs/bullet_simulation.py:65); only BulletTiming.step
    #:   advances the simulation (deformable_gym/envs/bullet_simulation.py:176-185).  The source states no wall-clock
    #:   duration for one step.
    #: * reset full: a default reset resets the robot, the step counter and the timing and simulates one 1 ms step
    #:   (deformable_gym/envs/base_env.py:109-114; deformable_gym/envs/grasp_env.py:47-55); the PyBullet world is
    #:   recreated only when options contains hard_reset (deformable_gym/envs/base_env.py:104-105 and :86-95).
    #: * snapshot_restore false: BaseBulletEnv defines reset and close (deformable_gym/envs/base_env.py:97 and :238)
    #:   and no get_state or set_state.
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "BaseBulletEnv.reset accepts seed and options and passes them to gymnasium's Env.reset "
                         "through super().reset(seed=seed, options=options) "
                         "(deformable_gym/envs/base_env.py:97-102), but the deployed environment uses a "
                         "FixedSampler of INITIAL_POSE (deformable_gym/envs/grasp_env.py:28-31; "
                         "floating_mia_grasp_env.py:37-39) whose sample_initial_pose returns the fixed array "
                         "without an RNG (deformable_gym/envs/sampler.py:11-16), so the seed controls no draw.  "
                         "The pinned source states no cross-build bit-exact PyBullet replay and the trajectory "
                         "repeatability was not tested; the MHS Gymnasium bridge also includes an incrementing "
                         "episode counter in each state hash (MHS/sdk/src/mhs/bridge/gymnasium.py:1391-1397 and "
                         ":1862), so "
                         "no determinism kind is claimed",
            },
            "timestep_ms": 1.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1 PyBullet dynamics with contacts: the soft world is reset with RESET_USE_DEFORMABLE_WORLD "
                "(deformable_gym/envs/bullet_simulation.py:58-62), gravity is set at "
                "deformable_gym/envs/bullet_simulation.py:64 and BulletTiming.step calls stepSimulation "
                "(deformable_gym/envs/bullet_simulation.py:176-185).  The hand is position-controlled "
                "(deformable_gym/helpers/pybullet_helper.py:157-164) and the six force readings are clipped sensor "
                "values (deformable_gym/robots/sensors.py:133-183).  There is no declared noise model, and neither "
                "the actuator nor the sensor model was validated against the physical Mia hand, so F2 is not "
                "claimed",
                "the pinned source does not establish deterministic replay and declares no noise model: the "
                "served reset accepts a seed (deformable_gym/envs/base_env.py:97-102), but the deployed "
                "environment uses a FixedSampler of INITIAL_POSE (deformable_gym/envs/grasp_env.py:28-31; "
                "deformable_gym/envs/floating_mia_grasp_env.py:37-39) whose sample_initial_pose returns the fixed "
                "array without an RNG (deformable_gym/envs/sampler.py:11-16), so the seed controls no draw; the "
                "pinned source states no cross-build bit-exact replay and does not establish deterministic "
                "PyBullet contact ordering or threading, and no repeatability test exists; no sensor, actuator or "
                "process noise is added.  determinism kind none is declared",
                "one cap.world.step.v1 tick is one environment step: the 100 Hz time_step subsystem "
                "(deformable_gym/envs/base_env.py:72) makes BulletTiming.add_subsystem use "
                "max(1, round(1.0 / frequency / dt)) = 10 physics steps "
                "(deformable_gym/envs/bullet_simulation.py:148-152) and step_to_trigger runs until that trigger "
                "fires (deformable_gym/envs/bullet_simulation.py:84-94).  timestep_ms 1.0 is the PyBullet physics "
                "timestep (deformable_gym/envs/base_env.py:48; deformable_gym/envs/bullet_simulation.py:66); the "
                "10 ms is the control period, not the timestep.  The reset pre-runs one physics step "
                "(deformable_gym/envs/base_env.py:113-114), so the first step after reset runs 9 and later steps 10; "
                "a terminating step also runs up to 50 further time_step triggers in the reward path "
                "(deformable_gym/envs/grasp_env.py:65-79), so its simulated duration exceeds a normal tick",
                "reset is full for the episode state but does not recreate the PyBullet world: a default reset "
                "resets the robot, the step counter and the timing and simulates one physics step "
                "(deformable_gym/envs/base_env.py:109-114; deformable_gym/envs/grasp_env.py:47-55); "
                "resetSimulation runs only when options contains hard_reset "
                "(deformable_gym/envs/base_env.py:104-105 and :86-95)",
                "snapshot and restore are not offered: the served class defines reset and close "
                "(deformable_gym/envs/base_env.py:97 and :238) but no get_state or set_state",
                "no physical device was compared with the simulator: the model was never validated against the "
                "physical Mia hand and no F3 metrics or validation record exist",
                "no wall-clock pacing: the source states no wall-clock duration for one step; real_time defaults "
                "to False (deformable_gym/envs/base_env.py:44) and is passed to setRealTimeSimulation "
                "(deformable_gym/envs/bullet_simulation.py:65), so realtime_factor 0 and clock lockstep are the "
                "declared contract",
            ],
        },
    }
