"""OpenMHS driver for gh.jkoba0512/genesis_humanoid_rl: the Genesis Unitree G1 walking environment.

A GymnasiumDriver is configuration only: the bridge derives the contract from the environment's spaces.  Here
``cap.world.step.v1`` takes ``{ticks, action}`` with the action ``{values}`` bounded by ``Box(low=-1.0, high=1.0)``
over the joint array, ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The
device is a simulated G1 (R0): there is no hardware backend, no e-stop path to a machine and no operator-required
limit.

The upstream is a Gymnasium ``Env`` that wraps the Genesis physics engine.  ``HumanoidWalk-v0`` is the unused
default ``env_id`` in ``make_humanoid_env``; the factory directly constructs ``SB3HumanoidEnv`` and the pinned
Python tree has no registration for that ID (sb3_wrapper.py:131-154).  The published class is
``HumanoidWalkingEnv`` (humanoid_env.py:24); the ``sim`` backend is ``.host:make_env``, which the SDK isolated
simulator host imports and calls in a child process (MHS/sdk/docs/sim-host.md).  The child constructs the class
with its defaults and calls ``reset`` once so the live spaces exist, which is what ``SB3HumanoidEnv.__init__``
does for the same reason (sb3_wrapper.py:43-48).  The constructor calls ``gs.init()`` without arguments and
suppresses only a ``RuntimeError`` containing ``Genesis already initialized`` (humanoid_env.py:49-54); the binding
runs every driver in its own child instead of sharing one runtime.  The stop is the host's built-in halt: the host
fences new ``step`` and ``reset`` calls, confirms halt after any in-flight world call has settled, and leaves the
last published observation readable when one exists (MHS/sdk/docs/sim-host.md:100-124;
MHS/sdk/src/mhs/bridge/gymnasium.py:2809-2817).  That stop is not an upstream function;
``HumanoidWalkingEnv.close`` is a no-op (humanoid_env.py:331-334).

The clone has packaging (``pyproject.toml:1-7,38-40``).  The run installs it editable, as recorded in
``sim.lock.json`` under ``environment.install``, so the upstream module's own path calculation
(humanoid_env.py:17-21) reaches ``robot_grounding`` and the G1 assets in the checkout (humanoid_env.py:98).  No
``source-path.txt`` is used.  The editable project install supplies the declared dependencies, with no extra
requirements in this run (``pyproject.toml:7-26``); ``sim.lock.json`` also records the constraints and resolved
versions under ``environment.constraints`` and ``environment.resolved``.  The sim run uses Linux/arm64 and Python
3.10, recorded
in ``sim.lock.json`` under ``environment.platform`` and ``environment.python``; the upstream requires Python
``>=3.10,<3.11`` (pyproject.toml:6).

The class-level ``fidelity`` describes the fake (F0, no physics).  ``fidelity_by_backend["sim"]`` is the real
environment's contract: a Genesis rigid-body scene (F1), built and driven in the SDK host.  The engine name is
cited at humanoid_env.py:7; the deployed ``genesis 1.4.5`` is recorded by ``sim.lock.json`` under
``environment.resolved`` and the pin under ``environment.constraints``.  Every fact cites a line of the clone at
the pinned commit (32e5bd1a1e516bf4caedcb31f1a8ee366f2efebc).  OpenMHS SDK, spec and schema citations under
``MHS/`` use OpenMHS main at ``a110d4c8``.  This package is model-authored and unreviewed: the fake backend is
checked in this workspace and the sim backend is the orchestrator's execution.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "src/genesis_humanoid_rl/environments/humanoid_env.py"
WRAPPER = "src/genesis_humanoid_rl/environments/sb3_wrapper.py"

#: Sim-host bounds are package choices, not upstream numbers.  ``reset(seed, options)`` is the native signature
#: (humanoid_env.py:71-73).  The start and reset bounds leave room for a Genesis scene build and the ten settle steps
#: (humanoid_env.py:110-120); every driver gets a fresh child, so each start performs that build.  The gate's whole
#: run is bounded at 900 s (``mhs.driver.check.GATE_TIMEOUT_S``), so a start bound of 900 s would spend the whole
#: budget on one child and leave no report; the 600 s start and 300 s reset bounds leave room for the first build and
#: the 29-joint scene.  The close bound is 10 s: the upstream close is a no-op (humanoid_env.py:331-334), and the SDK
#: host waits separately for world idle, the close reply and child exit, each at that bound, and if the child is still
#: alive after the 10 s exit wait, sends SIGTERM; if it is still alive after a separate 10 s grace period, sends
#: SIGKILL (MHS/sdk/src/mhs/bridge/sim_host.py:893-916,957-974; MHS/sdk/docs/sim-host.md:130-135).  The stop is the
#: host's built-in halt, not an attribute of the environment (MHS/sdk/docs/sim-host.md).
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": ["seed", "options"],
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [],
}


class GenesisHumanoid(GymnasiumDriver):
    device_id = "genesis-humanoid"
    env_id = "HumanoidWalk-v0"
    native = "genesis_humanoid_rl.environments.humanoid_env:HumanoidWalkingEnv"
    #: ``fake`` is the package's pure Python stand-in.  ``sim`` builds the upstream class in the SDK host because
    #: ``HumanoidWalk-v0`` is an unused default id (sb3_wrapper.py:131-154) and is not registered with Gymnasium.
    backends = {"fake": ".fake:FakeHumanoidWalkingEnv", "sim": ".host:make_env"}
    #: The sim bounds are package choices.  The fake backend is not hosted and keeps the software latch.
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 600.0, "step_timeout_s": 60.0, "reset_timeout_s": 300.0,
                "close_timeout_s": 10.0, "stop_timeout_s": 5.0, "settle_timeout_s": 30.0},
    }
    display_name = "Genesis Humanoid RL (Unitree G1 walking environment)"
    vendor, model = "jkoba0512", "Unitree G1 (Genesis)"
    tags = ["humanoid", "unitree-g1", "genesis", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("The environment imports Env and spaces from gymnasium", source="upstream_code", ref=f"{ENV}:8"),
        Fact("HumanoidWalkingEnv subclasses gymnasium.Env", source="upstream_code", ref=f"{ENV}:24"),
        Fact("The constructor sets render_mode, simulation_fps, control_freq, episode_length and target_velocity "
             "before gs.init()", source="upstream_code", ref=f"{ENV}:41-47"),
        Fact("The constructor calls gs.init() without arguments and suppresses only a RuntimeError containing "
             "'Genesis already initialized'", source="upstream_code", ref=f"{ENV}:49-54"),
        Fact("reset accepts seed and options", source="upstream_code", ref=f"{ENV}:71-73"),
        Fact("reset loads the Unitree G1 from assets/robots/g1/g1_29dof.urdf and spawns it at (0, 0, 1.0)",
             source="upstream_code", ref=f"{ENV}:98-105"),
        Fact("The scene is built and the robot is grounded and stepped ten times before the spaces are set",
             source="upstream_code", ref=f"{ENV}:110-139"),
        Fact("The action space is Box(low=-1.0, high=1.0, shape=(num_joints,), dtype=np.float32)",
             source="upstream_code", ref=f"{ENV}:129-131"),
        Fact("The observation space is an unbounded Box of 3 + 4 + 3 * num_joints + 1 values: base position (3), "
             "orientation quaternion (4), joint positions, joint velocities, previous action and target velocity (1)",
             source="upstream_code", ref=f"{ENV}:133-139"),
        Fact("The constructor defaults are simulation_fps=100, control_freq=20, episode_length=1000 and "
             "target_velocity=1.0", source="upstream_code", ref=f"{ENV}:35-38"),
        Fact("The scene sets show_viewer=False and uses dt=1.0/simulation_fps with 10 substeps", source="upstream_code",
             ref=f"{ENV}:78-84"),
        Fact("Each control step advances simulation_fps // control_freq scene steps", source="upstream_code",
             ref=f"{ENV}:169-171"),
        Fact("step clips the action to [-1.0, 1.0] and adds action * 0.1 to the current joint positions before "
             "position control", source="upstream_code", ref=f"{ENV}:152-166"),
        Fact("An episode is truncated when current_step >= episode_length", source="upstream_code",
             ref=f"{ENV}:184"),
        Fact("The episode terminates when the base height is below 0.3, |x| > 10.0 or |y| > 5.0, or the base "
             "height is above 2.0", source="upstream_code", ref=f"{ENV}:303-320"),
        Fact("The reward adds a forward-velocity term capped at 2.0 times target_velocity, a stability term weighted "
             "0.5 and a height term around 0.8 weighted 0.3, and subtracts energy and smoothness penalties capped at "
             "10.0 and 2.0 with weight 0.1", source="upstream_code", ref=f"{ENV}:236-279"),
        Fact("The observation concatenates base position (3), quaternion (4), joint positions, joint velocities, "
             "previous action and target velocity (1)", source="upstream_code", ref=f"{ENV}:210-220"),
        Fact("reset returns (observation, {})", source="upstream_code", ref=f"{ENV}:148"),
        Fact("reset creates a new Genesis scene and adds the ground plane and the robot on every call",
             source="upstream_code", ref=f"{ENV}:77-95"),
        Fact("The environment computes project_root from four directories above its own file and inserts it on "
             "sys.path", source="upstream_code", ref=f"{ENV}:17-21"),
        Fact("render() has no drawing body, including in 'human' mode", source="upstream_code",
             ref=f"{ENV}:325-329"),
        Fact("The environment's close is a no-op", source="upstream_code", ref=f"{ENV}:331-334"),
        Fact("SB3HumanoidEnv constructs a HumanoidWalkingEnv and resets it once before copying its spaces",
             source="upstream_code", ref=f"{WRAPPER}:34-48"),
        Fact("SB3HumanoidEnv.reset seeds numpy when a seed is given and then resets the wrapped environment",
             source="upstream_code", ref=f"{WRAPPER}:62-65"),
        Fact("HumanoidWalk-v0 is the unused default env_id in make_humanoid_env; the factory directly constructs "
             "SB3HumanoidEnv.  The pinned Python tree has no registration for that ID", source="upstream_code",
             ref=f"{WRAPPER}:131-154"),
        Fact("The project requires Python >=3.10,<3.11 and depends on genesis-world, stable-baselines3 and "
             "gymnasium", source="upstream_code", ref="pyproject.toml:6-12"),
        Fact("The build system is setuptools and the project declares no package data for robot_grounding or the "
             "G1 assets", source="upstream_code", ref="pyproject.toml:38-40"),
        Fact("The project's lock records the project itself as an editable install", source="upstream_code",
             ref="uv.lock:364"),
        Fact("The README installs the project with uv sync", source="vendor_doc", ref="README.md:40"),
        Fact("The upstream training log records 'Training failed: Genesis already initialized.' after one "
             "environment was built", source="vendor_doc", ref="training_simple.log:184-188"),
        Fact("The upstream training log records an already-initialized error in a vector-env constructor",
             source="vendor_doc", ref="training_simple.log:229-239"),
        Fact("The G1 asset README lists the g1_29dof model with 6*2 leg, 3 waist and 7*2 arm joints",
             source="vendor_doc", ref="assets/robots/g1/README.md:20"),
        Fact("The README describes the project as a full 35-DOF humanoid robot simulation", source="vendor_doc",
             ref="README.md:14"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fake backend's contract (spec 05-fidelity): pure Python kinematic transitions, no Genesis physics.
    fidelity = {
        "engine": "analytic:pure Python kinematic stand-in (no Genesis)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake repeats a trajectory for every seed and echoes the seed without changing its start "
                     "state; cap.world.seed.v1 supplies the seed of the next reset",
        },
        "timestep_ms": 50.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake backend is a pure Python kinematic stand-in for HumanoidWalkingEnv: it runs no Genesis scene, "
            "integrates no rigid-body contacts, gravity, actuator torque or sensor noise, and was never compared "
            "with the upstream simulator",
            "the fake uses 6 stand-in joints; the real environment sizes its action and observation spaces from "
            "robot.n_dofs after loading g1_29dof.urdf, so the real arrays are larger (the README describes a 35-DOF "
            "humanoid and the asset table lists 29 joint DOF for g1_29dof)",
            "the fake moves each joint by action * 0.1 and keeps the base at the spawn point; upstream drives "
            "Genesis position control and lets the base move, fall and terminate",
            "no wall-clock pacing: realtime_factor 0 and ticks advance simulated time by timestep_ms (50 ms) only; "
            "render() is a no-op and no Genesis viewer is modelled",
            "no snapshot and restore: the environment exposes no get_state/set_state",
            "the fake does not model the automatic grounding step: it keeps the spawn height instead of the height "
            "RobotGroundingCalculator computes (humanoid_env.py:112-120)",
            "no physical G1 or hardware is modelled and no result was validated against one",
        ],
    }
    #: The real environment's contract, served by ``.host:make_env`` in the SDK isolated simulator host.  It
    #: replaces the fake's engine, level, determinism and gaps for the sim backend; the other members are repeated
    #: here so the whole contract reads in one place.  The engine name is cited at humanoid_env.py:7; the deployed
    #: genesis 1.4.5 is recorded by ``sim.lock.json`` under ``environment.resolved`` and its pin under
    #: ``environment.constraints``.
    fidelity_by_backend = {
        "sim": {
            "engine": "genesis 1.4.5",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "notes": "The SDK queues a seed for the next reset that omits an explicit seed "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:3215-3224,3606-3626), and the native reset passes "
                         "it to Gymnasium (humanoid_env.py:71-75).  The reset seed reaches Gymnasium, with no "
                         "demonstrated seed path into Genesis scene creation or stepping.",
            },
            "timestep_ms": 50.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "The run record has no Xvfb setting.  The factory uses the upstream render_mode=None default "
                "(humanoid_env.py:34) and scene construction sets show_viewer=False (humanoid_env.py:78-90); render() "
                "has no drawing body, including in \"human\" mode (humanoid_env.py:325-329)",
                "No wall-clock pacing.  One control tick advances five 10 ms Genesis scene steps, each configured "
                "with 10 substeps (humanoid_env.py:35-36, :78-83, :168-195)",
                "no snapshot and restore: the environment exposes no get_state/set_state",
                "The G1 URDF supplies foot collision geometry and the environment leaves contact settings to "
                "Genesis defaults.  Actions command joint-position offsets.  The reward uses a base-height penalty "
                "as a proxy for foot contact (assets/robots/g1/g1_29dof.urdf:195-232,375-412; "
                "humanoid_env.py:78-110, :152-166, :281-286)",
                "Observations use simulator state directly.  The environment exposes no modeled IMU, camera, "
                "contact-force channel, or measurement noise (humanoid_env.py:197-222)",
                "the sim backend runs in the SDK isolated simulator host and the e-stop is that host's built-in "
                "halt: the host fences new step and reset calls, confirms halt after any in-flight world call has "
                "settled, and leaves the last published observation readable when one exists "
                "(MHS/sdk/docs/sim-host.md:100-124; MHS/sdk/src/mhs/bridge/gymnasium.py:2809-2817).  That stop is "
                "not an upstream function; HumanoidWalkingEnv.close is a no-op (humanoid_env.py:331-334)",
                "the run uses the record-pinned Genesis 1.4.5 on Linux/arm64 and the environment lets Genesis select "
                "the backend (humanoid_env.py:51).  Upstream locks Genesis at 0.2.1 and its Taichi dependency at "
                "1.7.3 (uv.lock:426-457), and the lock lists no Linux/arm64 wheel for Taichi 1.7.3 "
                "(uv.lock:1823-1836).  Any observed CPU selection is attributed to the deployment record",
                "Full reset creates a new scene, reloads and settles the robot, and resets episode state.  The "
                "environment does not explicitly destroy the previous scene (humanoid_env.py:71-148); the SDK "
                "host ends the child when the driver closes (MHS/sdk/docs/sim-host.md:84-91)",
                "This backend operates a simulated Unitree G1.  The package declares no validation against a "
                "physical device (humanoid_env.py:94-110; this sim declaration)",
                "the SDK host waits separately for world idle, the close reply and child exit, each bounded at "
                "10 s; a host that does not exit is sent SIGTERM and allowed a separate grace period (also 10 s) "
                "before SIGKILL of its process group (MHS/sdk/src/mhs/bridge/sim_host.py:893-916,957-974; "
                "MHS/sdk/docs/sim-host.md:130-135).  Each wait is a host bound, not an upstream duration; "
                "HumanoidWalkingEnv.close is a no-op (humanoid_env.py:331-334)",
                "One real step advances five Genesis scene steps (humanoid_env.py:168-177) through the host, and "
                "the host collects after every world call (MHS/sdk/docs/sim-host.md:130-135); the step keeps the "
                "class's 5,000 ms execution bound (MHS/spec/capabilities.json:421-423)",
            ],
        },
    }
