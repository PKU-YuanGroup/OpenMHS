"""OpenMHS driver for gh.qgallouedec/panda-gym: the PandaReach-v3 environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the whole contract
from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action ``{values}`` bounded
element by element by ``Box(-1.0, 1.0, shape=(3,))`` (the end-effector displacement), ``cap.world.reset.v1`` takes
``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The device is simulated (R0): there is no hardware backend,
no e-stop path to a machine and no operator-required limit.

PandaReach-v3 is a PyBullet simulation of a Franka Panda arm that must move its end-effector to a sampled goal.  The
gate cannot import panda-gym (it needs gymnasium, pybullet, numpy and scipy, setup.py:23), so the ``fake`` backend is
the package's own pure Python stand-in (fake.py).  A backend name that ``backends`` does not list (``sim``) is served
by ``gymnasium.make("PandaReach-v3")`` (GymnasiumDriver.open_native) after the bridge imports ``env_module``.
Importing ``panda_gym`` runs the module-level ``register(...)`` calls (panda_gym/__init__.py:10-22).  This package is
checked here on the fake backend only; ``sim.lock.json`` records the separate run of the real simulator.

The class-level ``fidelity`` is the FAKE backend's contract (spec 05-fidelity FID-002): ``fake.py`` is a pure Python
kinematic stand-in, never calls PyBullet and is F0.  ``fidelity_by_backend["sim"]`` is the REAL simulator's complete
contract: ``RobotTaskEnv.step`` advances a PyBullet rigid-body model (panda_gym/pybullet.py:49-70), so it is F1.
Every value and rule cites a line of the clone at the pinned commit (10c4d8adaab07d8a29b2f8dc0aa85f8edd8532ae).
This package is model-authored and unreviewed.
"""

from mhs.driver import Fact, GymnasiumDriver

INIT = "panda_gym/__init__.py"
TASKS = "panda_gym/envs/panda_tasks.py"
CORE = "panda_gym/envs/core.py"
PANDA = "panda_gym/envs/robots/panda.py"
REACH = "panda_gym/envs/tasks/reach.py"
UTILS = "panda_gym/utils.py"
PYBULLET = "panda_gym/pybullet.py"


class PandaReach(GymnasiumDriver):
    device_id = "panda-reach"
    env_id = "PandaReach-v3"
    env_module = "panda_gym"  # importing it runs register(...) at panda_gym/__init__.py:17
    native = "panda_gym.envs.panda_tasks:PandaReachEnv"
    backends = {"fake": ".fake:FakePandaReachEnv"}
    action_space_ref = f"{PANDA}:31-33"
    display_name = "panda-gym PandaReach-v3 (PyBullet)"
    vendor, model = "Quentin Gallouedec", "PandaReach-v3"
    tags = ["panda", "franka", "reach", "pybullet", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("panda-gym is a set of robotic environments based on the PyBullet physics engine and gymnasium",
             source="vendor_doc", ref="README.md:3"),
        Fact("The documented use is gym.make('PandaReach-v3', render_mode='human') followed by reset() and "
             "step(action)", source="vendor_doc", ref="docs/guide/quick_start.rst:6-19"),
        Fact("PandaReach-v3 is registered with entry point panda_gym.envs:PandaReachEnv, kwargs reward_type='sparse' "
             "and control_type='ee', and max_episode_steps=50 (100 only for Stack)",
             source="upstream_code", ref=f"{INIT}:10-21"),
        Fact("The register calls sit at module level in panda_gym, so PandaReach-v3 is in the gymnasium registry "
             "only after that module is imported",
             source="upstream_code", ref=f"{INIT}:10-22"),
        Fact("PandaReachEnv builds the Panda robot with block_gripper=True, so the gripper is not part of the action",
             source="upstream_code", ref=f"{TASKS}:202"),
        Fact("Panda's action space is Box(-1.0, 1.0, shape=(n_action,)) in float32, with n_action 3 for end-effector "
             "control and 7 for joint control, plus one for the gripper when it is not blocked",
             source="upstream_code", ref=f"{PANDA}:31-33"),
        Fact("An end-effector action moves the target by at most 0.05 per step and the target height is clipped to "
             "0 or above", source="upstream_code", ref=f"{PANDA}:81-86"),
        Fact("The Reach distance_threshold defaults to 0.05 and goal_range to 0.3",
             source="upstream_code", ref=f"{REACH}:15-16"),
        Fact("The Reach goal is drawn uniformly from goal_range_low [-0.15, -0.15, 0] to goal_range_high "
             "[0.15, 0.15, 0.3]", source="upstream_code", ref=f"{REACH}:22-23"),
        Fact("distance is the Euclidean norm rounded to 6 decimals", source="upstream_code",
             ref=f"{UTILS}:15-17"),
        Fact("Reach.is_success returns True when the distance is below the threshold", source="upstream_code",
             ref=f"{REACH}:55-57"),
        Fact("The sparse Reach reward is -1 outside the threshold and 0 inside it; the dense reward is minus the "
             "distance", source="upstream_code", ref=f"{REACH}:59-64"),
        Fact("Panda.get_obs returns the end-effector position and velocity, and omits the finger width when the "
             "gripper is blocked", source="upstream_code", ref=f"{PANDA}:109-119"),
        Fact("Reach has no task-specific observation and its achieved goal is the end-effector position",
             source="upstream_code", ref=f"{REACH}:39-44"),
        Fact("RobotTaskEnv concatenates the robot and task observations and adds the achieved and desired goals",
             source="upstream_code", ref=f"{CORE}:265-274"),
        Fact("The RobotTaskEnv observation space is a Dict of three Box(-10.0, 10.0) members",
             source="upstream_code", ref=f"{CORE}:237-243"),
        Fact("RobotTaskEnv.reset seeds gym.Env, gives the task the same generator, resets the robot and the task, and "
             "returns is_success", source="upstream_code", ref=f"{CORE}:276-286"),
        Fact("Panda.reset sets the neutral joint values", source="upstream_code", ref=f"{PANDA}:121-126"),
        Fact("Reach.reset samples a new goal and places the target there", source="upstream_code",
             ref=f"{REACH}:46-53"),
        Fact("RobotTaskEnv.step applies the action, advances the simulation once, terminates on task success, sets "
             "truncated=False and computes the reward", source="upstream_code", ref=f"{CORE}:316-325"),
        Fact("PyBullet sets the physics timestep to 1/500 s and exposes dt as timestep * n_substeps",
             source="upstream_code", ref=f"{PYBULLET}:53-64"),
        Fact("n_substeps defaults to 20", source="upstream_code", ref=f"{PYBULLET}:28"),
        Fact("PyBullet.step advances n_substeps physics steps per call", source="upstream_code",
             ref=f"{PYBULLET}:66-70"),
        Fact("The runtime dependencies are gymnasium>=0.26, pybullet, numpy<2 and scipy", source="upstream_code",
             ref="setup.py:23"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  ``fake.py`` is a pure Python kinematic stand-in: it never calls PyBullet, inverse kinematics or
    #: the upstream environment, and moves the end-effector by the clipped action times 0.05 (fake.py:121-135).  The
    #: REAL simulator's complete contract is ``fidelity_by_backend["sim"]`` below and does not inherit this engine,
    #: determinism note or these gaps.
    fidelity = {
        # Not the upstream engine: the real step is PyBullet (panda_gym/pybullet.py:49-70).
        "engine": "analytic:FakePandaReachEnv (pure Python kinematic stand-in, no PyBullet)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset(seed) reseeds Python's random.Random and samples its goal from it "
                     "(fake.py:111-115); cap.world.seed.v1 stores the seed for the next reset, so seed_control is "
                     "parameter. Upstream draws the goal from numpy's generator (reach.py:50-53), so one seed "
                     "repeats on the fake but gives different goals and trajectories than the simulator",
        },
        # Placeholder: 40.0 ms copies the upstream control period dt = (1/500 s) * 20 (pybullet.py:28 and :53-64);
        # the fake integrates no physics and its one discrete kinematic update per tick does not model that step.
        "timestep_ms": 40.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake moves the end-effector directly by the clipped action times 0.05 "
            "(fake.py:121-135); it never calls PyBullet and has no rigid bodies, inverse kinematics, contacts, "
            "friction, actuator, sensor or noise model, so it cannot reproduce the simulator's trajectories",
            "the fake draws goals with Python's random.Random while upstream draws them from numpy's generator "
            "(reach.py:50-53), so one seed gives different goals and trajectories on the two",
            "the fake applies the 50-step TimeLimit that gymnasium.make adds to PandaReach-v3 "
            "(panda_gym/__init__.py:17-22); RobotTaskEnv.step itself sets truncated=False (core.py:316-325)",
            "the fake's start end-effector position is test data, not a calibrated model, so its trajectories were "
            "not compared with a PyBullet run",
            "observations are Python float lists; upstream returns float32 numpy arrays of the same six (robot) and "
            "three (goal) values (core.py:265-274)",
            "no rendering: render_mode is not served and the fake has no renderer",
            "no snapshot and restore through get_state/set_state; the fake has no checkpoint methods",
            "no wall-clock pacing: realtime_factor 0; a fake step advances placeholder state only",
            "no physical device is modelled and the stand-in was not validated against one: F3 is not claimed",
        ],
    }
    #: The REAL simulator's complete contract (MHS-005 section 2.3 F1).  The ``sim`` backend is the Gymnasium family
    #: default: ``gymnasium.make("PandaReach-v3")`` after ``env_module`` imports ``panda_gym`` (__init__.py:10-22).
    #: Every value below cites the upstream line that states it; where the clone states nothing, the gaps say so.
    #: ``engine``: PyBullet through pybullet_utils' BulletClient (pybullet.py:6-8 and :49), gravity set at :58 and
    #: advanced by ``stepSimulation`` at :66-69.
    #: ``fidelity_level`` F1: PyBullet integrates the URDF-loaded Panda with gravity and contacts against the fixed
    #: table and plane (core.py:41-53; reach.py:27-37; pybullet.py:49-58, :66-69 and :596-641); the target sphere is
    #: a ghost with no collision shape (reach.py:30-37; pybullet.py:580-586).  The arm joints are position-controlled
    #: with fixed forces (panda.py:41 and :52-70; pybullet.py:333-348); actuator gains and response, sensor and noise
    #: models are not modelled, so F2 is not claimed.
    #: ``determinism`` none: reset(seed) calls gymnasium Env.reset and gives the task the same numpy generator
    #: (core.py:276-280), and Reach._sample_goal draws the goal from it (reach.py:50-53); cap.world.seed.v1 stores
    #: the seed for the next reset, so seed_control is parameter.  But the pinned source states no bit-exact replay
    #: guarantee and sets no deterministic-overlap or single-thread PyBullet option (searched panda_gym/; the
    #: client is configured at pybullet.py:49-58), and the bridge state hash includes its episode and tick
    #: counters (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1396, :1860-1863), so identical state hashes from the
    #: same seed are not established (kind none); no trajectory was repeated here.
    #: ``timestep_ms`` 2.0: the physics integration step is 1/500 s, set by setTimeStep (pybullet.py:54-55).  One
    #: RobotTaskEnv.step is one PyBullet.step of n_substeps=20 such steps (pybullet.py:28 and :66-70;
    #: core.py:316-318), a 40 ms control period exposed as dt (pybullet.py:61-64), not the timestep.
    #: ``realtime_factor`` 0: PyBullet.step loops stepSimulation without sleeping (pybullet.py:66-69).
    #: ``clock`` lockstep: simulated time advances only inside step (core.py:316-318; pybullet.py:66-69).
    #: ``reset`` partial: reset seeds the environment, resets the robot to its neutral joint values and re-samples
    #: and places the goal (core.py:276-286; panda.py:121-126; reach.py:46-53), but it never calls resetSimulation,
    #: so the PyBullet client, its clock and caches persist (searched panda_gym/; the only engine setup is
    #: pybullet.py:49-58).
    #: ``snapshot_restore`` false: the bridge serves no checkpoint profile, and the upstream save_state,
    #: restore_state and remove_state use PyBullet state ids (core.py:288-314; pybullet.py:76-99), not the
    #: get_state/set_state pair the bridge needs.
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset(seed) calls gymnasium Env.reset, then gives the task the same numpy generator "
                         "(core.py:276-280), and Reach._sample_goal draws the goal from it (reach.py:50-53). "
                         "cap.world.seed.v1 stores the seed for the next reset, so seed_control is parameter. But "
                         "the pinned source states no bit-exact replay guarantee and sets no deterministic-overlap "
                         "or single-thread PyBullet option (searched panda_gym/; the client is configured at "
                         "pybullet.py:49-58), and the bridge state hash includes "
                         "its episode and tick counters (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1396, :1860-1863); "
                         "identical state hashes from the same seed are not established, so the kind is none. No "
                         "upstream trajectory was repeated here",
            },
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "no F2 actuator, sensor or noise model: PyBullet integrates the URDF-loaded Panda with gravity and "
                "contacts against the fixed table and plane (core.py:41-53; reach.py:27-37; pybullet.py:49-58, "
                ":66-69 and :596-641), but the target sphere is created with ghost=True and has no collision "
                "shape or mass "
                "(reach.py:30-37; pybullet.py:580-586). The arm is position-controlled with fixed joint forces "
                "(panda.py:41; pybullet.py:333-348); actuator gains and response, sensor and noise models are not "
                "modelled, so F2 is not claimed",
                "timestep_ms 2.0 is the physics integration step: PyBullet sets 1/500 s (pybullet.py:54-55) and one "
                "bridge tick is one environment step (core.py:316-318) that calls PyBullet.step and runs "
                "n_substeps=20 physics steps of 1/500 s each (pybullet.py:28 and :66-70). The 40 ms control period "
                "dt = timestep * n_substeps (pybullet.py:61-64) is not the timestep",
                "no wall-clock pacing: realtime_factor 0; PyBullet.step runs stepSimulation without sleeping "
                "(pybullet.py:66-69), and neither reset nor step paces to the wall clock",
                "reset is partial: it is the upstream's robot-and-task reset, not a PyBullet resetSimulation. "
                "Panda.reset sets the neutral joint values (panda.py:121-126) and Reach.reset re-samples and places "
                "the goal (reach.py:46-53), but the PyBullet client itself is not rebuilt and resetSimulation is "
                "never called (core.py:276-286; searched panda_gym/), so the engine clock and caches persist",
                "snapshot and restore are not offered: the upstream save_state, restore_state and remove_state use "
                "PyBullet state ids (core.py:288-314; pybullet.py:76-99), not the get_state/set_state JSON "
                "checkpoint the bridge serves, and the package configures no checkpoint profile",
                "rendering (render_mode 'human' or 'rgb_array') is not served by the world capabilities, and "
                "cap.world.render.v1 is unbound (pybullet.py:101-153; core.py:330-345)",
                "no determinism claim: the reset seed controls only the goal draw (core.py:276-280; reach.py:50-53); "
                "the pinned source states no bit-exact replay guarantee and sets no deterministic-overlap or "
                "single-thread PyBullet option (searched panda_gym/; the client is configured at "
                "pybullet.py:49-58), and the bridge state hash includes its episode "
                "and tick counters (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1396, :1860-1863), so identical state "
                "hashes from the same seed are not established. No upstream trajectory was run or compared",
                "the source states no wall-clock duration for a step or reset (searched panda_gym/; PyBullet.step "
                "and RobotTaskEnv.reset have no duration), so no wall-clock timing is claimed",
                "no physical Panda or workspace was compared with this simulator: F3 is not claimed",
                "the fake backend is a separate F0 stand-in and was not compared with this simulator",
            ],
        },
    }
