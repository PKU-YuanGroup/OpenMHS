"""OpenMHS driver for gh.xarm-developer/uf-gym: the XArm6Reach-v3 environment (a Gymnasium family driver).

``uf_gym`` adds UFACTORY xArm6/xArm7 models to panda-gym and registers Gymnasium environment ids on import.  This
package serves one of them, ``XArm6Reach-v3``: the task card's first confirmed entry symbol
``uf_gym.envs.uf_tasks.xarm6_tasks:XArm6ReachEnv``.  A GymnasiumDriver is configuration only; the bridge derives
``cap.world.step.v1`` (``{ticks, action}`` with ``action.values`` from the environment's ``Box`` action space),
``cap.world.reset.v1`` (``{seed, options}``) and ``cap.world.seed.v1`` (``{seed}``) from the environment.

The device is simulated (R0): it has no hardware backend and no operator-required limit.  The gate cannot import
gymnasium, pybullet or panda-gym (the clone declares pybullet and panda-gym as external prerequisites,
README.md:11-12, and its scripts add a sibling panda-gym checkout to sys.path, test_xarm6_reach.py:3), so the
``fake`` backend is the package's own pure Python kinematic stand-in (fake.py).  A backend name that ``backends``
does not list (``sim``) is served by ``gymnasium.make(env_id, **env_kwargs)`` (GymnasiumDriver.open_native) after
the bridge imports ``env_module``.  Importing ``uf_gym`` runs the module-level ``register(...)`` calls
(uf_gym/__init__.py:3, :15-20).  The upstream package was not run here.

The class-level ``fidelity`` is the FAKE backend's contract (spec 05-fidelity FID-002): ``fake.py`` is a pure
Python kinematic stand-in that never calls PyBullet and is F0.  ``fidelity_by_backend["sim"]`` is the REAL
simulator's complete contract: the clone builds panda-gym's PyBullet simulation (xarm6_tasks.py:201) and one
environment step advances it once, so it is F1.  panda-gym 3.0.7 (the version installed by ``sim.lock.json``) sets
a 1/500 s (2 ms) physics step and 20 substeps per ``sim.step``, so one environment step is a 40 ms control period
(panda_gym/pybullet.py:28, :54 and :61-69); the sim contract declares the 2 ms physics step as ``timestep_ms``.
Every Fact cites a line of the clone at the pinned commit; values
that come from the external dependency cite its pinned version.  This package is model-authored and unreviewed:
it is checked on the fake backend only, and the sim contract is source-derived rather than run here.  The other
entry symbols of the card (XArm6ReachEnv's siblings in ``xarm6_tasks.py`` and ``xarm7_tasks.py`` and the
XArm6/XArm7 robot classes) are named in facts.md and are not served by this package.
"""

from mhs.driver import Fact, GymnasiumDriver

TASKS6 = "uf_gym/envs/uf_tasks/xarm6_tasks.py"
ROBOT6 = "uf_gym/envs/uf_robots/xarm6.py"
REGISTRATION = "uf_gym/__init__.py"


class XArm6Reach(GymnasiumDriver):
    device_id = "xarm6-reach"
    env_id = "XArm6Reach-v3"
    env_module = "uf_gym"  # importing it runs register(...) at uf_gym/__init__.py:15
    env_kwargs = {"reward_type": "sparse", "control_type": "ee"}
    native = "uf_gym.envs.uf_tasks.xarm6_tasks:XArm6ReachEnv"
    backends = {"fake": ".fake:FakeXArm6ReachEnv"}
    action_space_ref = f"{ROBOT6}:32-34"
    display_name = "UFACTORY xArm6 Reach (panda-gym / PyBullet)"
    vendor, model = "UFACTORY", "XArm6Reach-v3"
    tags = ["ufactory", "xarm6", "reach", "panda-gym", "pybullet", "reinforcement-learning", "simulation",
            "gymnasium"]
    facts = [
        Fact("The repository adds UFACTORY robot model support to panda-gym training and simulation tools for "
             "reinforcement learning", source="vendor_doc", ref="README.md:3"),
        Fact("pybullet and panda-gym are prerequisites of the repository", source="vendor_doc",
             ref="README.md:11-12"),
        Fact("The scripts add a sibling ../panda-gym checkout to sys.path, so panda-gym is external to this "
             "repository", source="upstream_code", ref="test_xarm6_reach.py:3"),
        Fact("Only xArm6 and xArm7 (with gripper) are supported currently", source="vendor_doc",
             ref="README.md:27"),
        Fact("uf_gym registers each XArm6*-v3 id on import, with entry_point uf_gym.envs:XArm6{task}Env and "
             "max_episode_steps 50, or 100 for the Stack task", source="upstream_code",
             ref=f"{REGISTRATION}:13-20"),
        Fact("The same registration loop also creates the XArm7*-v3 ids, with entry_point "
             "uf_gym.envs:XArm7{task}Env and the same 50/100-step limit", source="upstream_code",
             ref=f"{REGISTRATION}:24-31"),
        Fact("XArm6Reach-v3 is registered on the sparse/ee iteration: the loop visits sparse before dense and ee "
             "before joints, and those two choices add no suffix to the id", source="upstream_code",
             ref=f"{REGISTRATION}:8-13"),
        Fact("Importing uf_gym runs register(...) for XArm6Reach-v3: the call is at module level, so the id is in "
             "the gymnasium registry only after that module is imported", source="upstream_code",
             ref=f"{REGISTRATION}:3-20"),
        Fact("XArm6ReachEnv is the entry class of XArm6Reach-v3", source="upstream_code", ref=f"{TASKS6}:167"),
        Fact("XArm6ReachEnv builds a PyBullet simulation, creates an XArm6 with block_gripper=True at base "
             "position [-0.5, 0.0, 0.0], and attaches a Reach task that uses the robot's end-effector position",
             source="upstream_code", ref=f"{TASKS6}:201-203"),
        Fact("With control_type 'ee' the XArm6 action has three arm dimensions, and the gripper adds one unless "
             "block_gripper is true; the action space is Box(-1.0, 1.0, shape=(n_action,), dtype=np.float32)",
             source="upstream_code", ref=f"{ROBOT6}:32-34"),
        Fact("set_action clips every action to the action space before using it", source="upstream_code",
             ref=f"{ROBOT6}:56"),
        Fact("An end-effector action is scaled by 0.05 m per unit before inverse kinematics", source="upstream_code",
             ref=f"{ROBOT6}:85"),
        Fact("The target end-effector height is clipped at z=0", source="upstream_code", ref=f"{ROBOT6}:90"),
        Fact("With the gripper blocked, the neutral pose is the six arm angles 0.0, -1.103210210442149, "
             "-0.5245520784266224, 0.0, 1.62760333106346, 0.0 rad and the end-effector is link 6",
             source="upstream_code", ref=f"{ROBOT6}:46-47"),
        Fact("XArm6.reset sets the arm to its neutral joint values", source="upstream_code",
             ref=f"{ROBOT6}:125-127"),
        Fact("get_obs returns the end-effector position and velocity, plus the finger width when the gripper is "
             "not blocked", source="upstream_code", ref=f"{ROBOT6}:113-123"),
        Fact("get_ee_position and get_ee_velocity return the link position and velocity of ee_link",
             source="upstream_code", ref=f"{ROBOT6}:138-143"),
        Fact("The test script creates XArm6Reach-v3 with gymnasium.make and drives it through reset, step, render "
             "and close", source="upstream_code", ref="test_xarm6_reach.py:24-40"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  ``fake.py`` is a pure Python kinematic stand-in: it never calls PyBullet or the upstream
    #: environment, so the level is F0 and ``timestep_ms`` is 0 (one discrete transition per tick).  The REAL
    #: simulator's complete contract is ``fidelity_by_backend["sim"]`` below and does not inherit this engine,
    #: determinism note or these gaps.
    fidelity = {
        # Not the upstream engine: the real step is PyBullet (uf_gym/envs/uf_tasks/xarm6_tasks.py:13 and :201;
        # panda-gym 3.0.7 panda_gym/pybullet.py:6-8, :49 and :66-69).
        "engine": "analytic:FakeXArm6ReachEnv (pure Python kinematic stand-in, no PyBullet)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset(seed) reseeds Python's random.Random and samples its placeholder goal from it "
                     "(fake.py:107-121), so one seed and one action sequence repeat the fake's state hash; upstream "
                     "reset is inherited from panda-gym's RobotTaskEnv, which reseeds the task's numpy generator "
                     "(panda-gym 3.0.7 panda_gym/envs/core.py:276-280) and whose Reach task draws the goal from it "
                     "(panda_gym/envs/tasks/reach.py:46-53), so one seed does not give the same trajectory on the "
                     "two",
        },
        # The fake models no simulated time: it advances one discrete transition per tick and integrates no physics.
        "timestep_ms": 0.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake moves the end-effector directly by the clipped action times 0.05 "
            "(fake.py:123-138); it never calls PyBullet and has no rigid bodies, inverse kinematics, contacts, "
            "friction, actuator, sensor or noise model, so it cannot reproduce the simulator's trajectories; the "
            "upstream environment builds a PyBullet simulation (uf_gym/envs/uf_tasks/xarm6_tasks.py:201) whose "
            "dynamics the fake does not reproduce",
            "timestep_ms is 0: the fake advances one discrete transition per tick and models no simulated time. The "
            "uf-gym clone states no PyBullet timestep; the pinned panda-gym 3.0.7 dependency sets a 1/500 s physics "
            "step and 20 substeps per sim.step (sim.lock.json:29; panda_gym/pybullet.py:28, :54 and :66-69), which "
            "is the sim backend's 40 ms control period, not a duration this stand-in integrates",
            "no wall-clock pacing: realtime_factor 0, so ticks are not wall-clock seconds and no timing model is "
            "claimed for the stand-in",
            "the observation is a flat placeholder vector (end-effector position, velocity and goal), not the "
            "upstream observation structure: the upstream class inherits its observation space from panda-gym's "
            "RobotTaskEnv, which is not in the clone and was not imported",
            "the reward, the goal range and the success radius are placeholders; the upstream Reach reward is "
            "computed by panda-gym, which is not in the clone, so no reward semantics are claimed",
            "the fake exposes no get_state or set_state and the bridge configures no checkpoint profile; "
            "panda-gym's save_state and restore_state use PyBullet state ids (panda-gym 3.0.7 "
            "panda_gym/envs/core.py:288-314), not the bridge's JSON checkpoint",
            "no physical xArm device is modelled and nothing in this package was validated against hardware",
        ],
    }
    #: The REAL simulator's complete contract (MHS-005 section 2.3 F1).  The ``sim`` backend is the Gymnasium family
    #: default: ``gymnasium.make("XArm6Reach-v3", **env_kwargs)`` after ``env_module`` imports uf_gym
    #: (uf_gym/__init__.py:15-20).  The clone states the engine, the URDF and the control path; panda-gym 3.0.7
    #: (the version installed by sim.lock.json:29) states the physics timestep, n_substeps, seeding and state ids.
    #: Where neither states a value, the gaps say so instead of inventing one.
    #: ``engine``: the clone imports PyBullet from panda-gym (uf_gym/envs/uf_tasks/xarm6_tasks.py:13), constructs it
    #: at :201 and advances it once per step through panda-gym's RobotTaskEnv/PyBulletRobot (panda-gym 3.0.7
    #: panda_gym/pybullet.py:6-8 and :49; stepSimulation at :66-69).
    #: ``fidelity_level`` F1: PyBullet integrates the URDF-loaded xArm6 with gravity and contacts against the fixed
    #: table and plane (uf_gym/envs/uf_tasks/xarm6_tasks.py:201-203; uf_gym/envs/uf_robots/xarm6.py:37-43;
    #: urdf/xarm/xarm6_robot_white.urdf:55-65; panda-gym 3.0.7 panda_gym/envs/tasks/reach.py:27-29 and
    #: panda_gym/pybullet.py:49-58 and :66-69); the target
    #: sphere is a ghost with no collision shape or mass (panda_gym/envs/tasks/reach.py:27-37;
    #: panda_gym/pybullet.py:580-586).  The arm is position-controlled with fixed joint forces (xarm6.py:41-42 and
    #: :74; panda_gym/pybullet.py:333-348); no separate actuator gain/response, sensor or noise model is declared,
    #: so F2 is not claimed.
    #: ``determinism`` none: reset(seed) calls gymnasium Env.reset and then seeds the Reach task's numpy generator
    #: from that seed (panda-gym 3.0.7 panda_gym/envs/core.py:276-280); Reach.reset draws the goal from it
    #: (panda_gym/envs/tasks/reach.py:46-53) and cap.world.seed.v1 stores the seed for the next reset
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:1425-1436 and :1796-1800).  But the pinned source states no bit-exact
    #: replay guarantee and sets no deterministic-overlap or single-thread PyBullet option (searched panda_gym/ and
    #: the uf-gym clone; the client is configured at panda-gym 3.0.7 panda_gym/pybullet.py:49-58), and the bridge
    #: state hash includes its episode and tick counters (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1396 and
    #: :1860-1863); identical state hashes from the same seed are not established, so the kind is none.
    #: ``timestep_ms`` 2.0: the physics integration step is 1/500 s, set by setTimeStep (panda-gym 3.0.7
    #: panda_gym/pybullet.py:54-55).  One RobotTaskEnv.step is one PyBullet.step of n_substeps=20 such steps
    #: (panda_gym/pybullet.py:28 and :66-69; panda_gym/envs/core.py:316-318), a 40 ms control period exposed as dt
    #: (panda_gym/pybullet.py:61-64), not the timestep.  The uf-gym clone states neither constant, so the gap below
    #: names the pinned dependency the values come from.
    #: ``realtime_factor`` 0: PyBullet.step loops stepSimulation without sleeping (panda_gym/pybullet.py:66-69), and
    #: the clone adds no pacing (test_xarm6_reach.py:34 sleeps in the test loop, not in the environment).
    #: ``clock`` lockstep: only a step or a reset advances the environment (panda-gym 3.0.7 panda_gym/envs/core.py:
    #: 276-286 and :316-325); neither the clone nor panda-gym starts a background clock.
    #: ``reset`` partial: RobotTaskEnv.reset resets the robot to its neutral joint values and resets the task
    #: (panda_gym/envs/core.py:276-286; xarm6.py:125-127; panda_gym/envs/tasks/reach.py:46-53), but it never calls
    #: resetSimulation, whose only call is PyBullet.__init__ (panda-gym/pybullet.py:56), so the PyBullet client,
    #: its clock and caches persist.
    #: ``snapshot_restore`` false: the driver serves no checkpoint profile, and panda-gym's save_state,
    #: restore_state and remove_state use PyBullet state ids (panda_gym/envs/core.py:288-314;
    #: panda_gym/pybullet.py:76-99), not the get_state/set_state JSON checkpoint the bridge needs.
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset(seed) calls gymnasium Env.reset and then seeds the Reach task's numpy generator from "
                         "that seed (panda-gym 3.0.7 panda_gym/envs/core.py:276-280); Reach.reset draws the goal from "
                         "it (panda_gym/envs/tasks/reach.py:46-53), and cap.world.seed.v1 stores the seed for the next "
                         "reset (MHS/sdk/src/mhs/bridge/gymnasium.py:1425-1436 and :1796-1800), so seed_control is "
                         "parameter. But the pinned source states no bit-exact replay guarantee and sets no "
                         "deterministic-overlap or single-thread PyBullet option (searched panda_gym/ and the uf-gym "
                         "clone; the client is configured at panda-gym 3.0.7 panda_gym/pybullet.py:49-58), and the "
                         "bridge state "
                         "hash includes its episode and tick counters (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1396 "
                         "and :1860-1863); identical state hashes from the same seed are not established, so the kind "
                         "is none. No trajectory was repeated here",
            },
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "no separate actuator gain/response, sensor or noise model: PyBullet integrates the URDF-loaded "
                "xArm6 with gravity and contacts against the fixed table and plane "
                "(uf_gym/envs/uf_tasks/xarm6_tasks.py:201-203; uf_gym/envs/uf_robots/xarm6.py:37-43; "
                "urdf/xarm/xarm6_robot_white.urdf:55-65; panda-gym 3.0.7 panda_gym/envs/tasks/reach.py:27-29 and "
                "panda_gym/pybullet.py:49-58 and :66-69), "
                "and the URDF carries joint damping/friction and effort limits (urdf/xarm/xarm6_robot_white.urdf:"
                "92-93, :120-121, :148-149, :176-177, :204-205 and :232-233), but the arm is position-controlled "
                "with fixed joint forces (uf_gym/envs/uf_robots/xarm6.py:41-42 and :74; panda-gym 3.0.7 "
                "panda_gym/pybullet.py:333-348) and the target sphere is a ghost with no collision shape or mass "
                "(panda-gym 3.0.7 panda_gym/envs/tasks/reach.py:27-37; panda_gym/pybullet.py:580-586), so F2 is not "
                "claimed",
                "timestep_ms 2.0 is the physics integration step: PyBullet sets 1/500 s (panda-gym 3.0.7 "
                "panda_gym/pybullet.py:54-55) and one bridge tick is one environment step (panda-gym 3.0.7 "
                "panda_gym/envs/core.py:316-318) that calls PyBullet.step and runs n_substeps=20 physics steps of "
                "1/500 s each (panda_gym/pybullet.py:28 and :66-69). The 40 ms control period dt = timestep * "
                "n_substeps (panda_gym/pybullet.py:61-64) is not the timestep. The uf-gym clone states neither the "
                "PyBullet timestep nor n_substeps; both values come from the panda-gym 3.0.7 dependency installed by "
                "sim.lock.json:29",
                "no wall-clock pacing: realtime_factor 0; PyBullet.step runs stepSimulation without sleeping "
                "(panda-gym 3.0.7 panda_gym/pybullet.py:66-69), and neither reset nor step paces to the wall clock. "
                "test_xarm6_reach.py:34 sleeps in the test loop, not in the environment",
                "reset is partial: it is the upstream robot-and-task reset, not a PyBullet resetSimulation. "
                "XArm6.reset sets the neutral joint values (uf_gym/envs/uf_robots/xarm6.py:125-127) and Reach.reset "
                "re-samples and places the goal (panda-gym 3.0.7 panda_gym/envs/tasks/reach.py:46-53), but the "
                "PyBullet client itself is not rebuilt and resetSimulation is never called after construction "
                "(panda-gym 3.0.7 panda_gym/envs/core.py:276-286; the only call is panda_gym/pybullet.py:56), so the "
                "engine clock and caches persist",
                "snapshot and restore are not offered: the served lifecycle has no checkpoint profile, and "
                "panda-gym's save_state, restore_state and remove_state use PyBullet state ids "
                "(panda-gym 3.0.7 panda_gym/envs/core.py:288-314; panda_gym/pybullet.py:76-99), not the "
                "get_state/set_state JSON checkpoint the bridge serves",
                "no determinism claim: the reset seed controls only the goal draw (panda-gym 3.0.7 "
                "panda_gym/envs/core.py:276-280; panda_gym/envs/tasks/reach.py:46-53); the pinned source states no "
                "bit-exact replay guarantee and sets no deterministic-overlap or single-thread PyBullet option "
                "(searched panda_gym/ and the uf-gym clone; the client is configured at "
                "panda_gym/pybullet.py:49-58), and the bridge state hash includes its episode and tick counters "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1396 and :1860-1863), so identical state hashes from the "
                "same seed are not established. No trajectory was repeated here",
                "the source states no wall-clock duration or pacing for a step or reset (it states only the "
                "simulated 2 ms timestep and 40 ms control period), so no wall-clock timing is claimed",
                "no physical xArm6 or workspace was compared with this simulator: F3 is not claimed",
                "the fake backend is a separate F0 stand-in and was not compared with this simulator",
            ],
        },
    }
