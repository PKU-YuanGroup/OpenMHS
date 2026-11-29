"""OpenMHS driver for gh.uoe-agents/skill-aware-panda-gym: the PandaSkillAware-v3 environment.

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the whole contract
from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action derived from the
robot's action space, ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The
device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required limit.

PandaSkillAware-v3 is a PyBullet simulation of a Franka Panda that pushes, rolls or picks a cube, and
``info["state"]`` labels which skill the last step used (``README.md:27``).  The gate cannot import the upstream
stack (panda-gym, gymnasium, pybullet, numpy and scipy, ``setup.py:23``), so the ``fake`` backend is the package's
own pure Python stand-in (``fake.py``).  A backend name that ``backends`` does not list (``sim``) is served by
``gymnasium.make("PandaSkillAware-v3")`` (``GymnasiumDriver.open_native``) after the bridge imports ``env_module``.
Importing ``skill_aware_panda_gym`` runs the module-level ``register(...)`` (``skill_aware_panda_gym/__init__.py:7``).
The upstream package was not run here.

The action space and the observation layout are built by panda-gym's ``Panda`` and ``RobotTaskEnv`` classes in the
external dependency; the clone imports them and does not state their dimensions or bounds, so the driver declares
no Limit and the fake's arrays are test data (see the fidelity ``gaps``).  The class-level ``fidelity`` is the FAKE
backend's contract (spec 05-fidelity section 2): the pure Python stand-in is level F0 and makes no claim about forces
or contacts.  ``fidelity_by_backend["sim"]`` is the REAL simulator's complete contract: the clone builds panda-gym's
PyBullet simulation (``skill_aware_panda_gym/envs/__init__.py:16`` and ``:107``) and advances it once per step
(``:157``), so it is F1; panda-gym 3.0.7 (the version pinned by ``sim.lock.json``) sets a 1/500 s (2 ms) physics step
and 20 substeps, a 40 ms control period (``panda_gym/pybullet.py:28``, ``:54-55`` and ``:61-69``).  The contract
publishes the 2 ms physics step as ``timestep_ms`` and states the 40 ms control period in its gaps; it claims no MHS
determinism because the bridge state hash counts the episode (``MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397`` and
``:1862``).  Every fact cites a line of the clone at the pinned commit (4910d3733da4df60991d5cd82e839e5eb16e6b74);
values that come from the external dependency cite its pinned version.  This package is model-authored and unreviewed:
it is checked on the fake backend only, and the sim contract is source-derived rather than run here.
"""

from mhs.driver import Fact, GymnasiumDriver

ENVS = "skill_aware_panda_gym/envs/__init__.py"
INIT = "skill_aware_panda_gym/__init__.py"


class PandaSkillAware(GymnasiumDriver):
    device_id = "panda-skill-aware"
    env_id = "PandaSkillAware-v3"
    env_module = "skill_aware_panda_gym"  # importing it runs register(...) at skill_aware_panda_gym/__init__.py:7
    native = "skill_aware_panda_gym.envs:PandaPushEnv"
    backends = {"fake": ".fake:FakePandaPushEnv"}
    device_kind = "world.sim"
    mode = "simulated"
    risk = "R0"
    display_name = "Skill-aware Panda-gym PandaSkillAware-v3 (PyBullet)"
    vendor, model = "uoe-agents", "PandaSkillAware-v3"
    tags = ["panda", "franka", "push", "pybullet", "reinforcement-learning", "simulation", "gymnasium",
            "skill-aware"]
    facts = [
        Fact("The project is the modified Panda-gym benchmark for evaluating skill-aware reinforcement-learning "
             "algorithms", source="vendor_doc", ref="README.md:2"),
        Fact("The documented use is gym.make('PandaSkillAware-v3', render_mode='rgb_array', friction=1.0, mass=1.0) "
             "followed by reset() and step(action), which returns observation, reward, terminated, truncated and "
             "info", source="vendor_doc", ref="README.md:20-26"),
        Fact("info['state'] is one of push, roll, pick and down", source="vendor_doc", ref="README.md:27"),
        Fact("PandaSkillAware-v3 is registered with entry point skill_aware_panda_gym.envs:PandaPushEnv and "
             "max_episode_steps=50", source="upstream_code", ref=f"{INIT}:7-11"),
        Fact("The register call for PandaSkillAware-v3 is at module level, so the id is in the gymnasium registry "
             "only after skill_aware_panda_gym is imported", source="upstream_code", ref=f"{INIT}:6-11"),
        Fact("PandaPushEnv is a RobotTaskEnv task environment", source="upstream_code", ref=f"{ENVS}:70"),
        Fact("PandaPushEnv builds PyBullet with the requested render mode and renderer and a Panda robot in that "
             "simulation, with block_gripper=False and base_position [-0.6, 0.0, 0.0]",
             source="upstream_code", ref=f"{ENVS}:107-108"),
        Fact("control_type selects end-effector control ('ee', the default) or joint control ('joints')",
             source="upstream_code", ref=f"{ENVS}:76-77"),
        Fact("friction and mass are constructor arguments that default to 1.0", source="upstream_code",
             ref=f"{ENVS}:104-105"),
        Fact("set_obs_friction_mass writes the mass to the object body with changeDynamics and the lateral friction "
             "to the table body", source="upstream_code", ref=f"{ENVS}:125-130"),
        Fact("The task wrapper's defaults are distance_threshold 0.05, goal_xy_range 0.3, goal_z_range 0.11, "
             "obj_xy_range 0.3 and object_height 1.0", source="upstream_code", ref=f"{ENVS}:24-28"),
        Fact("The environment constructs the task with the requested object_height and goal_z_range=0.0",
             source="upstream_code", ref=f"{ENVS}:109"),
        Fact("get_state labels the object 'pick' when it is above 0.021 with no table contact and both finger "
             "contacts, 'roll' when it is above 0.021 otherwise, 'push' when it is between 0.019 and 0.21, and "
             "'down' otherwise", source="upstream_code", ref=f"{ENVS}:141-153"),
        Fact("PandaPushEnv.step applies the action, advances the simulation once, sets truncated=False, and returns "
             "the five-value Gymnasium result with info['state']", source="upstream_code", ref=f"{ENVS}:155-166"),
        Fact("The installation requirements are gymnasium>=0.26, pybullet, numpy, scipy and panda-gym, with no "
             "serial, VISA or vendor-SDK dependency", source="upstream_code", ref="setup.py:23"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  ``fake.py`` is a pure Python kinematic stand-in: it never calls PyBullet or the upstream
    #: environment and moves the object by placeholder geometry.  The REAL simulator's complete contract is
    #: ``fidelity_by_backend["sim"]`` below and does not inherit this engine, determinism note or these gaps.
    fidelity = {
        # Not the upstream engine: the real step is PyBullet (skill_aware_panda_gym/envs/__init__.py:16, :107 and
        # :157; panda-gym 3.0.7 panda_gym/pybullet.py:6-8, :49 and :66-69).
        "engine": "analytic:skill_aware_panda_gym.fake:FakePandaPushEnv (pure Python kinematic stand-in, no PyBullet)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset(seed=...) fixes the object and goal draws with Python's random.Random and "
                     "its step is deterministic, so one seed repeats a trajectory on this package; the upstream "
                     "reset is inherited from panda-gym's RobotTaskEnv, which reseeds the task's numpy generator "
                     "(panda-gym 3.0.7 panda_gym/envs/core.py:276-280) and whose task draws use it "
                     "(skill_aware_panda_gym/envs/__init__.py:59 and :66), so one seed does not give the same "
                     "trajectory on the fake and upstream",
        },
        "timestep_ms": 0.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "analytic kinematics only: no rigid-body dynamics, contacts, friction, mass, actuator or sensor noise; "
            "the skill label comes from the stand-in's own geometric flags, not from PyBullet contact points",
            "the fake models no simulated time, so timestep_ms is 0: it advances one transition per step. The clone "
            "states no timestep; the pinned panda-gym 3.0.7 dependency sets a 1/500 s physics timestep and 20 "
            "substeps per sim.step (panda_gym/pybullet.py:28, :53-64 and :66-69), which is the sim backend's 40 ms "
            "control period, not a duration this stand-in integrates",
            "the fake reproduces the registration's 50-step TimeLimit although the clone's own step always "
            "returns truncated=False",
            "the action space is built by panda-gym's Panda class, an external dependency that is not in this "
            "clone: the fake's Box bounds and width are test data, although they match panda-gym 3.0.7's "
            "Box(-1.0, 1.0, (4,)) for control_type 'ee' and block_gripper=False "
            "(panda_gym/envs/robots/panda.py:31-33; skill_aware_panda_gym/envs/__init__.py:108)",
            "the observation structure follows panda-gym's external RobotTaskEnv (a robot block, the task's object "
            "pose and velocity block, and the achieved and desired goals); its sizes are stand-in test data, not "
            "stated by this clone",
            "the clone defines no reset of its own and seeds nothing: the fake seeds Python's random.Random while "
            "panda-gym's RobotTaskEnv uses numpy's generator",
            "no rendering is modelled (render_mode is accepted and ignored), and snapshot/restore is not offered",
            "no physical Panda, table or object is modelled or compared: F3 is not claimed",
        ],
    }
    #: The REAL simulator's complete contract (MHS-005 section 2.3 F1).  The ``sim`` backend is the Gymnasium family
    #: default: ``gymnasium.make("PandaSkillAware-v3")`` after ``env_module`` imports skill_aware_panda_gym
    #: (skill_aware_panda_gym/__init__.py:6-11).  Every value below cites the source that states it: the pinned clone
    #: states the engine and the step, and panda-gym 3.0.7 (the version pinned by sim.lock.json) states the timestep
    #: and seed-control constants.  Where neither states a value, the gaps say so instead of inventing one.
    #: ``engine``: the clone imports PyBullet from panda-gym (skill_aware_panda_gym/envs/__init__.py:16), constructs
    #: it at :107 and advances it at :157; panda-gym 3.0.7 wraps pybullet_utils' BulletClient
    #: (panda_gym/pybullet.py:6-8 and :49) and steps it with stepSimulation (:66-69).
    #: ``fidelity_level`` F1: PyBullet integrates the URDF-loaded Panda, the plane and table and the object and
    #: target boxes (skill_aware_panda_gym/envs/__init__.py:35-54 and :107-108; panda-gym 3.0.7
    #: panda_gym/pybullet.py:49-58 and :66-69) with gravity and contacts (skill_aware_panda_gym/envs/__init__.py:
    #: 136-144).  The arm is position-controlled with fixed joint forces (panda-gym 3.0.7
    #: panda_gym/envs/robots/panda.py:31-41 and :52-70); no actuator dynamics, sensor or noise model is declared
    #: beyond those forces, and contact and friction parameters are the engine's except those the clone and the
    #: Panda setup set, so F2 is not claimed.
    #: ``determinism``: kind none and seed_control parameter.  reset(seed) calls gymnasium Env.reset and reseeds the
    #: task's numpy generator (panda-gym 3.0.7 panda_gym/envs/core.py:276-280); the clone's _sample_goal and
    #: _sample_object draw from it (skill_aware_panda_gym/envs/__init__.py:59 and :66), and cap.world.seed.v1 stores
    #: the seed for the next reset.  No MHS determinism is claimed: the Gymnasium bridge's state hash includes an
    #: incrementing episode counter and the tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397 and :1862), so
    #: successive seeded resets of one endpoint do not produce identical state hashes; the upstream states no
    #: bit-exact replay guarantee for the PyBullet solver, and no trajectory was compared.
    #: ``timestep_ms`` 2.0: the physics step set by setTimeStep(1/500) (panda-gym 3.0.7 panda_gym/pybullet.py:54-55).
    #: One bridge tick is one PandaPushEnv.step (skill_aware_panda_gym/envs/__init__.py:155-166), which calls
    #: PyBullet.step and runs n_substeps 20 (panda-gym 3.0.7 panda_gym/pybullet.py:28, :53 and :66-69) physics steps;
    #: the control period is the dt of (1/500 s) * 20 = 40 ms (panda-gym 3.0.7 panda_gym/pybullet.py:61-64).
    #: ``realtime_factor`` 0: PyBullet.step loops stepSimulation without sleeping (panda-gym 3.0.7
    #: panda_gym/pybullet.py:66-69), and the clone adds no pacing.
    #: ``clock`` lockstep: only a step or a reset advances the environment (skill_aware_panda_gym/envs/__init__.py:
    #: 155-166); neither the clone nor panda-gym starts a background clock.
    #: ``reset`` full: panda-gym's RobotTaskEnv.reset resets the robot to its neutral joint values and resets the task
    #: (panda-gym 3.0.7 panda_gym/envs/core.py:276-286; panda_gym/envs/tasks/pick_and_place.py:64-68;
    #: panda_gym/envs/robots/panda.py:121-126), but the PyBullet client itself is not rebuilt.
    #: ``snapshot_restore`` false: the driver serves no checkpoint profile, the clone's get_state returns the skill
    #: label (skill_aware_panda_gym/envs/__init__.py:132-153), and panda-gym's save_state/restore_state use PyBullet
    #: state ids (panda-gym 3.0.7 panda_gym/envs/core.py:288-314; panda_gym/pybullet.py:76-99), not the
    #: get_state/set_state pair the bridge needs.
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset(seed) calls gymnasium Env.reset and reseeds the task's numpy generator "
                         "(panda-gym 3.0.7 panda_gym/envs/core.py:276-280); the clone's _sample_goal and "
                         "_sample_object draw the goal and object from it "
                         "(skill_aware_panda_gym/envs/__init__.py:59 and :66), and cap.world.seed.v1 stores the "
                         "seed for the next reset, so seed_control is parameter. No MHS determinism is claimed: "
                         "the Gymnasium bridge's state hash includes an incrementing episode counter and the tick "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397 and :1862), so successive seeded resets "
                         "of one endpoint do not produce identical state hashes; the upstream states no bit-exact "
                         "guarantee for the PyBullet solver, and no trajectory was run or compared here",
            },
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "rigid contacts and friction are PyBullet's, not a validated contact model: the scene is the "
                "URDF-loaded Panda, a plane, a table and object/target boxes (skill_aware_panda_gym/envs/__init__.py:"
                "35-54 and :107-108; panda-gym 3.0.7 panda_gym/pybullet.py:49-58 and :66-69); the code sets the "
                "object mass and table lateral friction (skill_aware_panda_gym/envs/__init__.py:125-130) and the "
                "finger lateral and spinning friction (panda-gym 3.0.7 panda_gym/envs/robots/panda.py:47-50), the "
                "arm is position-controlled with fixed joint forces and has no actuator dynamics, sensor model or "
                "noise model (panda-gym 3.0.7 panda_gym/envs/robots/panda.py:31-41 and :52-70), so F2 is not "
                "claimed",
                "timestep_ms 2.0 is the physics step the engine uses: PyBullet.setTimeStep(1/500) (panda-gym 3.0.7 "
                "panda_gym/pybullet.py:54-55); one bridge tick is one PandaPushEnv.step "
                "(skill_aware_panda_gym/envs/__init__.py:155-166), which calls PyBullet.step and runs n_substeps 20 "
                "(panda-gym 3.0.7 panda_gym/pybullet.py:28, :53 and :66-69) physics steps, so the control period is "
                "40 ms (panda-gym 3.0.7 panda_gym/pybullet.py:61-64). A tick advances one control period, not one "
                "physics step",
                "no wall-clock pacing: realtime_factor 0; PyBullet.step runs stepSimulation without sleeping "
                "(panda-gym 3.0.7 panda_gym/pybullet.py:66-69), and neither reset nor step paces to the wall clock",
                "reset is the upstream robot-and-task reset, not a PyBullet resetSimulation: panda-gym's "
                "RobotTaskEnv.reset resets the robot to its neutral joint values and resets the task "
                "(panda-gym 3.0.7 panda_gym/envs/core.py:276-286; panda_gym/envs/tasks/pick_and_place.py:64-68; "
                "panda_gym/envs/robots/panda.py:121-126), but the "
                "PyBullet client itself is not rebuilt",
                "snapshot and restore are not offered: the served lifecycle has no checkpoint profile, the clone's "
                "get_state returns the skill label (skill_aware_panda_gym/envs/__init__.py:132-153), and panda-gym's "
                "save_state/restore_state use PyBullet state ids (panda-gym 3.0.7 panda_gym/envs/core.py:288-314; "
                "panda_gym/pybullet.py:76-99), not the get_state/set_state JSON checkpoint the bridge serves",
                "no MHS replay equality is claimed: the Gymnasium bridge's state hash includes an incrementing "
                "episode counter and the tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397 and :1862), so "
                "successive seeded resets of one endpoint do not produce identical state hashes; only the object "
                "and goal draws are seeded (panda-gym 3.0.7 panda_gym/envs/core.py:276-280; "
                "skill_aware_panda_gym/envs/__init__.py:59 and :66), the upstream states no bit-exact guarantee for "
                "the PyBullet solver, and no trajectory was run or compared here",
                "the source states no wall-clock duration for a step or reset, so no wall-clock timing is claimed",
                "no physical Panda, table or object was compared with this simulator: F3 is not claimed",
                "the fake backend is a separate F0 stand-in and was not compared with this simulator",
            ],
        },
    }
