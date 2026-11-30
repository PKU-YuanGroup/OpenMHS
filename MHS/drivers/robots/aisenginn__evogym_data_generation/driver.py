"""OpenMHS driver for gh.aisenginn/evogym_data_generation: the Walker-v0 Gymnasium environment.

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
whole contract from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` where the action is
``{values}`` with one actuator target per actuator, bounded by the upstream ``Box(0.6, 1.6)`` (walk.py:36),
``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The device is simulated (R0):
there is no hardware backend, no e-stop path to a machine and no operator-required limit.

The ``fake`` backend is this package's pure Python analytic stand-in (fake.py).  The ``sim`` backend is the real
upstream: the bridge imports ``evogym.envs``, whose module-level ``register(...)`` calls create ``Walker-v0``
(evogym/envs/__init__.py:13-20), and builds the registered id with ``gymnasium.make("Walker-v0", body=...)``, as the
upstream's own test and example do (tests/screen_free/test_baseline_envs.py:29-30, examples/gym_test.py:8-9).
``WalkingFlat.__init__`` requires a robot ``body`` ndarray (walk.py:17-27), supplied through ``env_kwargs`` as a fixed
5x5 voxel array with one horizontal actuator; the Walker-v0 world JSON is the environment's own (walk.py:26).
Installing the package builds the CMake extension ``evogym.simulator_cpp`` (setup.py:61-65, pyproject.toml:40); the
driver never imports the clone.

The ``fidelity`` attribute is the contract of the model as deployed (spec 05-fidelity FID-002).  It describes the
analytic fake, not the upstream soft-body simulator, and states the gaps; ``fidelity_by_backend["sim"]`` is the real
simulator's contract.  Every constant and rule cites a line of the clone at commit
91c05ab7a793f86e099c21d377f183c95c9990cd.  This package is model-authored and unreviewed.
"""

import numpy as np

from mhs.driver import Fact, GymnasiumDriver

WALK = "evogym/envs/walk.py"
BASE = "evogym/envs/base.py"
REGISTRY = "evogym/envs/__init__.py"
SIM = "evogym/simulator/SimulatorCPP/Sim.cpp"
ENVIRONMENT = "evogym/simulator/SimulatorCPP/Environment.cpp"
UTILS = "evogym/utils.py"
PY_SIM = "evogym/sim.py"
VIEWER = "evogym/viewer.py"

# The upstream constructor requires a robot body (walk.py:17-27), and its own test samples a 5x5 one
# (tests/screen_free/test_baseline_envs.py:29-30).  A fixed valid 5x5 body with one H_ACT
# (utils.py:8-15) is the deployment configuration; the fake already stands in for the same body.
_WALKER_BODY = np.array(
    [
        [2, 2, 2, 2, 2],
        [2, 2, 2, 2, 2],
        [2, 2, 3, 2, 2],
        [2, 2, 2, 2, 2],
        [2, 2, 2, 2, 2],
    ],
    dtype=float,
)


class EvogymWalker(GymnasiumDriver):
    device_id = "evogym_walker_v0"
    env_id = "Walker-v0"
    env_module = "evogym.envs"  # importing it runs register('Walker-v0', ...) at evogym/envs/__init__.py:16-20
    env_kwargs = {"body": _WALKER_BODY}
    native = "evogym.envs.walk:WalkingFlat"
    backends = {"fake": ".fake:FakeWalkerEnv"}
    # The fake's action width belongs to its placeholder body.  On the fake the bridge records the bounds as
    # fake-derived; the upstream numeric range is documented as a Fact, and the sim backend derives its own
    # bounds from the live environment.
    fidelity_level = "F0"
    display_name = "Evogym Walker-v0 (soft-robot locomotion)"
    vendor, model = "Evogym", "Walker-v0"
    tags = ["evogym", "soft-robot", "walker", "locomotion", "reinforcement-learning", "simulation",
            "gymnasium"]
    facts = [
        Fact("The repository is built on Evogym, a simulation environment for evolutionary robotics and soft "
             "robots", source="vendor_doc", ref="README.md:7"),
        Fact("The package requires Python >=3.7 and <3.11", source="upstream_code", ref="pyproject.toml:40"),
        Fact("The package depends on gymnasium and numpy<2.0.0", source="upstream_code",
             ref="pyproject.toml:46-49"),
        Fact("Installation builds the CMake extension evogym.simulator_cpp from evogym/simulator",
             source="upstream_code", ref="setup.py:61-65"),
        Fact("Importing evogym.envs runs the module-level register(...) calls that create the environment ids",
             source="upstream_code", ref=f"{REGISTRY}:13-20"),
        Fact("WalkingFlat is the concrete environment class of evogym.envs.walk", source="upstream_code",
             ref=f"{WALK}:15"),
        Fact("Walker-v0 is registered with entry point evogym.envs.walk:WalkingFlat and max_episode_steps=500",
             source="upstream_code", ref=f"{REGISTRY}:16-20"),
        Fact("WalkingFlat requires a robot body ndarray as its first constructor argument",
             source="upstream_code", ref=f"{WALK}:17-27"),
        Fact("WalkingFlat loads the Walker-v0 world and adds the robot body at position (1, 1)",
             source="upstream_code", ref=f"{WALK}:26-27"),
        Fact("The number of action values is the number of actuator indices of the robot",
             source="upstream_code", ref=f"{WALK}:33"),
        Fact("num_robot_points is the size of the robot's position array", source="upstream_code",
             ref=f"{WALK}:34"),
        Fact("The action space is Box(low=0.6, high=1.6, shape=(num_actuators,))", source="upstream_code",
             ref=f"{WALK}:36"),
        Fact("The observation space is Box(low=-100.0, high=100.0, shape=(2 + num_robot_points,))",
             source="upstream_code", ref=f"{WALK}:37"),
        Fact("The environment's step forwards the robot action to the base step as a one-entry robot dictionary",
             source="upstream_code", ref=f"{WALK}:45"),
        Fact("EvoGymBase.step clips every actuator value to [0.6, 1.6] before setting it", source="upstream_code",
             ref=f"{BASE}:54-57"),
        Fact("The observation concatenates the robot's centre-of-mass velocity with its relative point positions",
             source="upstream_code", ref=f"{WALK}:51-54"),
        Fact("get_relative_pos_obs subtracts the point centre and flattens the coordinate array",
             source="upstream_code", ref=f"{BASE}:260-262"),
        Fact("The reward is the change of the robot's centre-of-mass x between the previous and the new step",
             source="upstream_code", ref=f"{WALK}:56-59"),
        Fact("An unstable simulation subtracts 3.0 from the reward", source="upstream_code", ref=f"{WALK}:62-64"),
        Fact("The goal is met when the centre-of-mass x exceeds 99 voxel sizes and adds 1.0 to the reward",
             source="upstream_code", ref=f"{WALK}:67-69"),
        Fact("WalkingFlat.step returns five values and always reports truncated=False", source="upstream_code",
             ref=f"{WALK}:72"),
        Fact("WalkingFlat.reset calls the base reset and returns the observation with an empty info dict",
             source="upstream_code", ref=f"{WALK}:74-84"),
        Fact("EvoGymBase.reset ignores its seed and options arguments and resets the simulator",
             source="upstream_code", ref=f"{BASE}:65-69"),
        Fact("BenchmarkBase.VOXEL_SIZE is 0.1", source="upstream_code", ref=f"{BASE}:384"),
        Fact("The simulator sets physics_updates_per_step to 30", source="upstream_code", ref=f"{SIM}:23"),
        Fact("Sim::step returns before incrementing sim_time when an update reports instability",
             source="upstream_code", ref=f"{SIM}:105-114"),
        Fact("Each physics update integrates 0.0001 s with the RK4 integrator", source="upstream_code",
             ref=f"{ENVIRONMENT}:190"),
        Fact("The C++ physics loop has no active random source: its only rand() perturbations are commented out",
             source="upstream_code", ref=f"{ENVIRONMENT}:175-183"),
        Fact("EvoSim.reset reverts the simulation to snapshot 0", source="upstream_code", ref=f"{PY_SIM}:245-249"),
        Fact("The project's own test samples a 5x5 robot and constructs an environment with "
             "gym.make(env_name, body=body)", source="upstream_code",
             ref="tests/screen_free/test_baseline_envs.py:29-30"),
        Fact("The Walker-v0 example supplies a body from sample_robot((5,5))", source="upstream_code",
             ref="examples/gym_test.py:8-9"),
        Fact("The voxel types define H_ACT as 3 and V_ACT as 4", source="upstream_code", ref=f"{UTILS}:8-15"),
        Fact("EvoViewer initializes its viewer lazily in _init_viewer", source="upstream_code",
             ref=f"{VIEWER}:413-419"),
        Fact("EvoGymBase constructs an EvoViewer in its constructor but does not render there",
             source="upstream_code", ref=f"{BASE}:35-41"),
        Fact("WalkingFlat render_mode defaults to None", source="upstream_code", ref=f"{WALK}:21"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The contract of the analytic fake this package deploys, not of the upstream soft-body simulator.  The
    #: timestep is 30 RK4 updates of 0.0001 s (Sim.cpp:23, Environment.cpp:190); reset is full and no checkpoint
    #: method is exposed.
    fidelity = {
        "engine": "analytic:evogym Walker-v0 fake",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the fake's transitions are deterministic and the upstream reset ignores seed and options "
                     "(base.py:65-69, walk.py:74-84), so a reset reproduces the same initial state with or without "
                     "a seed; the bridge still advertises cap.world.seed.v1 because the reset signature accepts "
                     "seed, but the value does not change the initial state or the fake trajectory",
        },
        "timestep_ms": 3.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "no soft-body simulation: the C++ point-mass physics, actuator deformation, contacts, collisions, "
            "constraint solving and self-collision instability flag are not modelled",
            "the fake moves a single centre of mass at a placeholder gain from the mean clipped actuator value "
            "and holds four material points at fixed relative offsets; it is an F0 stand-in, not a re-implementation "
            "of the upstream dynamics",
            "the observation has 2 + 2*4 = 10 values (four placeholder material points); the upstream size is "
            "2 + num_robot_points (walk.py:34), where num_robot_points comes from the compiled simulator and the "
            "robot body, so the fake's array is a placeholder whose size is not the device's",
            "the fake's body is a placeholder 5x5 robot with one horizontal actuator; the upstream body is the "
            "required body argument of WalkingFlat.__init__ (walk.py:17-27) and may have any valid shape and "
            "actuator count, so the action width is a placeholder configuration, not a device property; the "
            "derived action bounds have fake provenance and no action_space_ref",
            "the fake applies the 500-step time limit that gymnasium.make adds to Walker-v0 (evogym/envs/"
            "__init__.py:19); WalkingFlat.step itself always returns truncated=False (walk.py:72)",
            "the fake is not the upstream simulator: the sim backend imports evogym.envs and builds the registered "
            "Walker-v0 with gymnasium.make and the compiled evogym.simulator_cpp (envs/__init__.py:16-20, "
            "setup.py:61-65); its contract is published separately in fidelity_by_backend['sim']",
            "the fake returns Python floats and lists; upstream returns NumPy arrays and declares its Box "
            "spaces with dtype=float (walk.py:36-37)",
            "no rendering and no snapshot or restore: the fake exposes no renderer or get_state/set_state",
            "no wall-clock pacing: realtime_factor is 0 and only ticks advance the 3 ms simulated timestep",
        ],
    }
    #: The real simulator's contract (spec 05-fidelity FID-002).  Importing evogym.envs registers Walker-v0
    #: (envs/__init__.py:13-20) and gymnasium.make builds evogym.envs.walk:WalkingFlat with the body in env_kwargs.
    #: Level F1: RK4 integrates point-mass and spring forces and the solver resolves collisions; the bodies are
    #: not rigid (Environment.cpp:186-196, PhysicsEngine.cpp:500-513).  timestep_ms is the nominal control
    #: period, 30 RK4 updates of 0.1 ms (Sim.cpp:23, Environment.cpp:190).  An unstable Sim::step returns
    #: before sim_time advances (Sim.cpp:105-114) and get_time() counts completed transitions
    #: (PythonBindings.cpp:35-38, base.py:150-157), so no physics-tick declaration is made.
    fidelity_by_backend = {
        "sim": {
            "engine": "custom:evogym.simulator_cpp (C++ point-mass soft-body engine built by CMake)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "the C++ physics loop has no active random source (its only rand() perturbations are "
                         "commented out, evogym/simulator/SimulatorCPP/Environment.cpp:175-183) and EvoGymBase.reset "
                         "ignores seed and options (evogym/envs/base.py:65-69), so the seed controls no draw; "
                         "EvoSim.reset reverts to snapshot 0 (evogym/sim.py:245-249). The eight-step fresh-endpoint "
                         "comparison on 2026-11-29 matched. Same-endpoint resets change the episode component of "
                         "the state hash (MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761,2225-2228). No determinism "
                         "kind is claimed",
            },
            "timestep_ms": 3.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "A tick is one control call: a stable Sim::step integrates 30 RK4 updates of 0.1 ms, a nominal "
                "3 ms, and timestep_ms names that nominal control period (evogym/simulator/SimulatorCPP/"
                "Sim.cpp:23, evogym/simulator/SimulatorCPP/Sim.cpp:105-114, evogym/simulator/SimulatorCPP/"
                "Environment.cpp:190). The physics steps inside a tick are not counted and the step output "
                "counts control ticks, because get_time() counts completed transitions and an unstable call "
                "returns before sim_time advances, so the call can end early and then advance less than the "
                "nominal 3 ms (evogym/simulator/SimulatorCPP/Sim.cpp:105-114, evogym/simulator/SimulatorCPP/"
                "Environment.cpp:186-196, evogym/simulator/SimulatorCPP/PythonBindings.cpp:35-38, "
                "evogym/envs/base.py:150-157).",
                "the robot is a fixed 5x5 body with one horizontal actuator supplied through env_kwargs because "
                "WalkingFlat requires a body (walk.py:17-27); the upstream test samples a 5x5 body with "
                "sample_robot (tests/screen_free/test_baseline_envs.py:29-30), and the observation width follows "
                "the body (walk.py:33-37), so a different body changes the observation and action widths",
                "reset ignores seed and options (base.py:65-69): EvoSim.reset always returns to snapshot 0 "
                "(evogym/sim.py:245-248), so the seed input does not change the initial state",
                "Rewinds point positions, velocities and simulator time to snapshot zero. Actuator equilibrium "
                "state is outside the snapshot (evogym/sim.py:245-249, "
                "evogym/simulator/SimulatorCPP/Sim.cpp:126-129, "
                "evogym/simulator/SimulatorCPP/Environment.cpp:239-260, "
                "evogym/simulator/SimulatorCPP/PhysicsEngine.cpp:99-115).",
                "snapshot and restore are not offered by the Gymnasium environment: it exposes no "
                "get_state/set_state, although the C++ Sim has revert(sim_time) "
                "(evogym/simulator/SimulatorCPP/PythonBindings.cpp:37, evogym/sim.py:245-248)",
                "With render_mode=None, the served reset and step path does not initialize the viewer "
                "(evogym/envs/walk.py:17-22, evogym/envs/base.py:35-41,54-69).",
                "The fixed voxel body uses the pinned solver's spring, collision and actuator parameters. "
                "Actuation changes spring equilibrium lengths. Physical robot validation is absent "
                "(evogym/simulator/SimulatorCPP/Environment.cpp:186-196,225-236, "
                "evogym/simulator/SimulatorCPP/PhysicsEngine.cpp:74-95,99-115).",
                "The bodies are not rigid: the solver integrates deformable voxel point-mass and spring dynamics "
                "and resolves collisions (evogym/simulator/SimulatorCPP/Environment.cpp:186-196, "
                "evogym/simulator/SimulatorCPP/PhysicsEngine.cpp:500-513).",
                "no wall-clock pacing: realtime_factor 0; only ticks advance the nominal 3 ms control period, "
                "and an unstable call can end early and then advance less than that period "
                "(evogym/simulator/SimulatorCPP/Sim.cpp:105-114)",
            ],
        },
    }

    @classmethod
    def _fill_model(cls, model, instance, problems) -> None:
        """Name the physics step and the nominal control period on the sim profile.

        The family writes ``operating_notes`` and the step binding's timing notes only from a
        ``physics_ticks_v1`` descriptor. This backend does not declare one: ``get_time()`` counts
        completed control transitions, and an unstable call can return early. The notes below are
        the same two numbers, and they are not written for the fake backend.
        """
        super()._fill_model(model, instance, problems)
        if instance is None or getattr(instance, "backend", None) != "sim":
            return
        note = ("Physics timestep 0.1 ms (one RK4 update, Environment.cpp:190); nominal control period "
                "3 ms (30 updates per Sim::step, Sim.cpp:23, Sim.cpp:105-114). timestep_ms is that nominal "
                "control period. An unstable call can return before all 30 updates and then advances less "
                "than 3 ms. No wall-clock pacing.")
        model.operating_notes = (note,)
        step = model.binding("cap.world.step.v1")
        if step is None:
            return
        step.title = note
        schema = getattr(step, "input_schema", None)
        ticks = schema.get("properties", {}).get("ticks") if isinstance(schema, dict) else None
        if isinstance(ticks, dict):
            ticks["description"] = (
                "Control ticks to advance. Each tick is one native control call of 30 RK4 physics steps "
                "of 0.1 ms, a nominal control period of 3 ms; the physics steps inside a tick are not "
                "counted. An unstable call can end early and advance less than 3 ms.")
