"""OpenMHS driver for gh.seohongpark/ocbench: the ``block-cpu-single-task1-v0`` environment.

OCBench is a controllable robotic manipulation benchmark whose CPU environments follow the Gymnasium
interface and wrap a MuJoCo model (``README.md:55-56``).  This package targets the first registered CPU
environment, ``block-cpu-single-task1-v0``: a UR5e arm with a Robotiq 2F85 gripper moving one cube to a
target (``ocbench/__init__.py:74-79``).  ``ocbench.envs.block_env:BlockEnv`` is the card's AST-confirmed
entry class and the environment's import path, so it is the ``native`` symbol.

A GymnasiumDriver is configuration only.  ``env_id`` names the environment, ``env_kwargs`` selects the
single-cube task, and the bridge derives the whole contract from the environment's spaces:
``cap.world.step.v1`` takes ``{ticks, action}`` with ``action.values`` a seven-value array bounded by the
environment's ``Box(-1, 1)`` (``ocbench/envs/manipulation_env.py:107-114``), ``cap.world.reset.v1`` takes
``{seed, options}`` and ``cap.world.seed.v1`` takes ``{seed}``.  The device is simulated (R0): there is no
hardware backend, no e-stop path to a machine and no operator-required limit.

The gate cannot import the upstream package (it needs MuJoCo, dm_control, Gymnasium and numpy,
``pyproject.toml:9-14``), and package code never imports the clone, so the ``fake`` backend is the
package's own pure Python stand-in (``fake.py``).  A backend name that ``backends`` does not list (``sim``)
is served by ``gymnasium.make(env_id, **env_kwargs)`` through ``GymnasiumDriver.open_native``.  ``pyproject.toml``
declares no gymnasium entry point (``pyproject.toml:5-46``), so installing the package does not register the id.
``env_module = "ocbench"`` makes the bridge import that module first; its body runs ``register(...)`` for
``block-cpu-single-task1-v0`` (``ocbench/__init__.py:74-79``).  The fake backend is built from ``backends`` and
does not use ``env_module``.

The class-level ``fidelity`` is the FAKE backend's contract (spec 05-fidelity FID-002): ``fake.py`` is a pure
Python kinematic stand-in that never calls ``mujoco.mj_step`` (``ocbench/envs/env.py:236``), so it is F0.
``fidelity_by_backend["sim"]`` is the REAL simulator's complete contract: ``CustomMuJoCoEnv.step`` advances a
MuJoCo rigid-body model with ``mujoco.mj_step`` (``env.py:236``), so it is F1.  Every value cites the upstream
line that states it at the pinned commit; a value the clone does not state is said so in ``gaps``.  For the
single-cube task the observation vector is 28 values: six joint positions, six joint velocities, three scaled
effector positions, cos and sin of the effector yaw, scaled gripper opening, gripper contact, and the cube's
three scaled positions, four quaternion values and cos and sin of its yaw (``block_env.py:308-336``).  This
package is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

INIT = "ocbench/__init__.py"
BLOCK = "ocbench/envs/block_env.py"
MANIP = "ocbench/envs/manipulation_env.py"
ENV = "ocbench/envs/env.py"


class BlockSingleTask1(GymnasiumDriver):
    device_id = "ocbench-block-single-task1"
    env_id = "block-cpu-single-task1-v0"
    env_module = "ocbench"  # importing it runs register(...) at ocbench/__init__.py:74-79
    env_kwargs = {"env_type": "single", "task_id": 1}
    native = "ocbench.envs.block_env:BlockEnv"
    backends = {"fake": ".fake:FakeBlockEnv"}
    #: The upstream line that defines the action space the fake copies: Box(-1, 1, shape=(7,)) at
    #: ocbench/envs/manipulation_env.py:107-114.  The derived action.values limit is upstream_code with this ref.
    action_space_ref = f"{MANIP}:107-114"
    display_name = "OCBench block-cpu-single-task1-v0 (MuJoCo UR5e cube manipulation)"
    vendor, model = "Seohong Park", "block-cpu-single-task1-v0"
    tags = ["ocbench", "mujoco", "manipulation", "block", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("The README's quick-start example makes block-cpu-single-task1-v0 and steps it with an action "
             "sampled from its action space", source="vendor_doc", ref="README.md:62-70"),
        Fact("block-cpu-single-task1-v0 is registered with entry point ocbench.envs.block_env:BlockEnv, "
             "max_episode_steps=1250 and kwargs env_type='single', task_id=1", source="upstream_code",
             ref=f"{INIT}:74-79"),
        Fact("Importing ocbench runs the module-level register call that registers block-cpu-single-task1-v0",
             source="upstream_code", ref=f"{INIT}:74-79"),
        Fact("ocbench.make returns gymnasium.make(env_name, **kwargs) for CPU environments", source="upstream_code",
             ref=f"{INIT}:35-44"),
        Fact("BlockEnv subclasses ManipulationEnv and the single env_type installs one cube", source="upstream_code",
             ref=f"{BLOCK}:9-21"),
        Fact("The single task is named move and its goal position is [0.425, 0.0, 0.03]", source="upstream_code",
             ref=f"{BLOCK}:58-65"),
        Fact("The action space is a Box of seven float32 values from -1 to 1", source="upstream_code",
             ref=f"{MANIP}:107-114"),
        Fact("The per-joint action deltas are 0.18, 0.18, 0.18, 0.36, 0.36, 0.36 and 0.12 times "
             "action_delta_scale", source="upstream_code", ref=f"{MANIP}:79-82"),
        Fact("unnormalize_action clips every action value to [-1, 1] and multiplies it by the joint action "
             "deltas", source="upstream_code", ref=f"{MANIP}:120-122"),
        Fact("ManipulationEnv defaults physics_timestep to 0.002 s and control_timestep to 0.02 s",
             source="upstream_code", ref=f"{MANIP}:13-25"),
        Fact("set_timesteps sets the number of physics steps per control step to control_timestep divided by "
             "physics_timestep", source="upstream_code", ref=f"{ENV}:271-288"),
        Fact("CustomMuJoCoEnv assigns the physics timestep to mjModel.opt.timestep",
             source="upstream_code", ref=f"{ENV}:159-160"),
        Fact("CustomMuJoCoEnv compiles the composed MJCF into mujoco.MjModel and mujoco.MjData with "
             "mujoco.MjModel.from_xml_string", source="upstream_code", ref=f"{ENV}:148-163"),
        Fact("CustomMuJoCoEnv.step applies the action, advances the model with mujoco.mj_step(nstep=self._n_steps), "
             "computes the flags, observation and reward, and returns the five-tuple", source="upstream_code",
             ref=f"{ENV}:222-244"),
        Fact("CustomMuJoCoEnv.reset calls Gymnasium's reset(seed=seed, options=options), which seeds np_random, "
             "then calls initialize_episode", source="upstream_code", ref=f"{ENV}:184-211"),
        Fact("ManipulationEnv.initialize_arm draws the initial effector position and yaw from self.np_random",
             source="upstream_code", ref=f"{MANIP}:262-280"),
        Fact("BlockEnv._randomize_blocks draws each cube's xy and yaw from self.np_random", source="upstream_code",
             ref=f"{BLOCK}:136-148"),
        Fact("ManipulationEnv defaults ob_type to 'states', so the served observation is the state vector",
             source="upstream_code", ref=f"{MANIP}:13-17"),
        Fact("CustomMuJoCoEnv defines set_state(qpos, qvel) but no get_state", source="upstream_code",
             ref=f"{ENV}:213-220"),
        Fact("The upstream requires mujoco >= 3.1.6", source="upstream_code", ref="pyproject.toml:10"),
        Fact("BlockEnv.compute_observation concatenates joint positions, joint velocities, the scaled effector "
             "position, cos and sin of the effector yaw, the scaled gripper opening and gripper contact",
             source="upstream_code", ref=f"{BLOCK}:317-325"),
        Fact("BlockEnv appends every cube's three scaled positions, four quaternion values, cos yaw and sin yaw "
             "to the observation", source="upstream_code", ref=f"{BLOCK}:326-333"),
        Fact("The observation space is a Box from -inf to +inf with the observation shape", source="upstream_code",
             ref=f"{MANIP}:95-105"),
        Fact("The reward is 1.0 when success is true, failure is false and the state is healthy; otherwise 0.0",
             source="upstream_code", ref=f"{MANIP}:395-396"),
        Fact("A cube is successful when its distance to the target mocap is at most 0.04", source="upstream_code",
             ref=f"{BLOCK}:244-255"),
        Fact("The episode terminates when terminate_at_success and success, or failure, or the state is not "
             "healthy", source="upstream_code", ref=f"{MANIP}:409-410"),
        Fact("terminate_at_success defaults to True", source="upstream_code", ref=f"{MANIP}:18"),
        Fact("CustomMuJoCoEnv.truncate_episode returns False, so the environment itself never truncates",
             source="upstream_code", ref=f"{ENV}:118-123"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, "Choosing the shape").
    #: ``fake.py`` is this package's pure Python kinematic stand-in: it advances a placeholder state
    #: (fake.py:90-104) and never calls ``mujoco.mj_step`` (``ocbench/envs/env.py:236``), so it has no
    #: rigid-body dynamics and cannot claim the simulator's F1.  The REAL simulator's contract is
    #: ``fidelity_by_backend["sim"]`` below and does not inherit this engine, determinism note or gaps.
    fidelity = {
        # Not the upstream engine: the real step is mujoco.mj_step (ocbench/envs/env.py:236).
        "engine": "analytic:FakeBlockEnv (pure Python kinematic stand-in, no MuJoCo)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset(seed) reseeds Python's random.Random (fake.py:110-123) and draws the block "
                     "start and yaw from it (fake.py:117-122); cap.world.seed.v1 stores the seed for the next reset, "
                     "so seed_control is parameter. Upstream draws the arm start and the cube poses from "
                     "gymnasium's seeded np_random (ocbench/envs/manipulation_env.py:262-280; "
                     "ocbench/envs/block_env.py:136-148), so one seed gives different states on the fake and the "
                     "simulator",
        },
        # Placeholder: 20.0 ms copies the upstream control period (ocbench/envs/manipulation_env.py:17); the fake
        # integrates no physics, and its one discrete update per tick (fake.py:90-104) does not model the
        # upstream's 2 ms physics step.
        "timestep_ms": 20.0,
        # The fake's step does not sleep; simulated time advances only in step (fake.py:90-104).
        "realtime_factor": 0,
        "clock": "lockstep",
        # reset restores the stand-in's whole state: qpos, qvel, gripper, block and tick (fake.py:110-123).
        "reset": "full",
        # The stand-in has no checkpoint methods; upstream defines set_state but no get_state
        # (ocbench/envs/env.py:213-220).
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake advances a simple analytic state (fake.py:90-104) and never calls "
            "mujoco.mj_step (ocbench/envs/env.py:236); it has no rigid bodies, contacts, friction, inverse "
            "kinematics, actuator forces, sensor or noise model, so it cannot reproduce the simulator's "
            "trajectories",
            "the fake's timestep_ms 20.0 is a placeholder copied from the upstream control period "
            "(ocbench/envs/manipulation_env.py:17); the fake runs no physics substeps, while upstream steps 0.002 s "
            "of physics (ocbench/envs/manipulation_env.py:16; ocbench/envs/env.py:160 and :236) ten times per "
            "20 ms control period (ocbench/envs/env.py:271-288)",
            "the fake does not compute task success, the target tolerance, the reward or termination; it returns "
            "reward 0.0, terminated False and truncates itself at the registered 1250-step limit (fake.py:90-104), "
            "while upstream computes success and health (ocbench/envs/block_env.py:244-255 and :268-280), reward "
            "(ocbench/envs/manipulation_env.py:395-396) and termination (ocbench/envs/manipulation_env.py:409-410)",
            "the fake's gripper contact is a constant 0.0 and the block quaternion is [1, 0, 0, 0] (fake.py:136-141), "
            "while upstream reads the contact force and the cube's quaternion from mjData "
            "(ocbench/envs/manipulation_env.py:345-347; ocbench/envs/block_env.py:299-306)",
            "the fake draws the block start with Python's random.Random (fake.py:110-123) while upstream draws the "
            "arm start and cube poses from gymnasium's seeded np_random (ocbench/envs/manipulation_env.py:262-280; "
            "ocbench/envs/block_env.py:136-148), so one seed does not replay the same state vector on both",
            "observations are a flat list of Python floats; upstream returns a numpy concatenation "
            "(ocbench/envs/manipulation_env.py:374-393; ocbench/envs/block_env.py:326-336)",
            "no wall-clock pacing: realtime_factor 0; a fake step advances placeholder state only (fake.py:90-104)",
            "snapshot and restore are not offered: the fake has no checkpoint methods; upstream defines set_state "
            "(ocbench/envs/env.py:213-220) but no get_state",
            "no physical device is modelled and the stand-in was never compared with the upstream environment: F3 "
            "is not claimed",
        ],
    }
    #: The REAL simulator's complete contract (MHS-005 section 2.3 F1).  A backend the ``backends`` mapping does
    #: not name (``sim``) leaves ``native`` None, so the Gymnasium bridge imports ``env_module`` (``ocbench``),
    #: whose module-level register calls create block-cpu-single-task1-v0 (``ocbench/__init__.py:74-79``), and
    #: builds it with gymnasium.make.  Every value cites the upstream line that states it; where the clone states
    #: nothing, the gaps say so rather than inventing a value.
    #: engine: MuJoCo (``ocbench/envs/env.py:153-160`` and ``:236``).  CustomMuJoCoEnv compiles the composed MJCF
    #: with mujoco.MjModel.from_xml_string, allocates MjData and assigns mjModel.opt.timestep (``env.py:148-163``),
    #: and CustomMuJoCoEnv.step advances it with mujoco.mj_step(nstep=self._n_steps) (``env.py:236``).
    #: fidelity_level F1: mj_step integrates the rigid UR5e, Robotiq 2F85 and cube geoms and their contacts
    #: (``manipulation_env.py:127-156``; ``block_env.py:150-177``; ``env.py:236-237``).  Not F2: no sensor or noise
    #: model is declared; the observations are direct mjData reads (``manipulation_env.py:331-358``) and the
    #: actuators are position servos with fixed PD gains (``manipulation_env.py:205-208``).
    #: determinism none, seed_control parameter: ManipulationEnv.reset forwards seed to CustomMuJoCoEnv.reset
    #: (``manipulation_env.py:229-249``), which calls Gymnasium Env.reset(seed=...) (``env.py:195``); initialize_arm
    #: (``manipulation_env.py:262-280``) and BlockEnv._randomize_blocks (``block_env.py:136-148``) then draw from
    #: self.np_random, and cap.world.seed.v1 stores the seed for the next reset.  The clone states no bit-exact
    #: solver guarantee, no trajectory was repeated here, and the Gymnasium bridge's state hash includes its
    #: episode counter and tick (``MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397`` and ``:1862``), so successive
    #: seeded resets of one endpoint do not produce identical state hashes; no replay equality is claimed.
    #: timestep_ms 2.0 is the physics timestep: ManipulationEnv defaults physics_timestep=0.002 s and
    #: control_timestep=0.02 s (``manipulation_env.py:16-17``), CustomMuJoCoEnv assigns the physics timestep to
    #: mjModel.opt.timestep (``env.py:160``), and set_timesteps makes n_steps = 0.02 / 0.002 = 10 (``env.py:278-288``)
    #: for mj_step (``env.py:236``); one bridge tick is one env.step = 10 physics steps = 20 ms control period.
    #: realtime_factor 0: step calls mj_step without sleeping (``env.py:222-244``); the clone states no pacing
    #: constant.  clock lockstep: simulated time advances only inside step's mj_step (``env.py:236``).
    #: reset full: reset calls mj_resetData/mj_forward (first reset ``env.py:162-163``, later resets ``:203-208``) and
    #: initialize_episode reinitializes the arm and cubes (``block_env.py:210-242``), with the randomized start noted
    #: in the gaps.
    #: snapshot_restore false: the clone defines set_state (``env.py:213-220``) but no get_state, and this package
    #: configures no checkpoint profile.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset accepts a seed and forwards it to Gymnasium's Env.reset "
                         "(ocbench/envs/manipulation_env.py:229-249; ocbench/envs/env.py:184-211), which seeds "
                         "np_random; initialize_arm (ocbench/envs/manipulation_env.py:262-280) and "
                         "BlockEnv._randomize_blocks (ocbench/envs/block_env.py:136-148) draw the arm and cube "
                         "starts from that generator, and cap.world.seed.v1 stores a seed for the next reset, so "
                         "seed_control is parameter. The served step (ocbench/envs/env.py:222-244) draws no random "
                         "number, but the clone states no bit-exact solver guarantee and no trajectory was repeated "
                         "here. The Gymnasium bridge's state hash also includes its episode counter and tick "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397 and :1862), so successive seeded resets of "
                         "one endpoint do not produce identical state hashes. determinism.kind is none: no replay "
                         "equality is claimed",
            },
            "timestep_ms": 2.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics with contacts: CustomMuJoCoEnv.step calls mujoco.mj_step with "
                "nstep=self._n_steps (ocbench/envs/env.py:236) and then mj_rnePostConstraint for contact forces "
                "(ocbench/envs/env.py:237); the MJCF composes the UR5e arm and Robotiq 2F85 gripper "
                "(ocbench/envs/manipulation_env.py:127-156) and the single cube (ocbench/envs/block_env.py:20-21 "
                "and :150-177). F2 is not claimed: no sensor or noise model is declared, the observations are direct "
                "mjData reads (ocbench/envs/manipulation_env.py:331-358), and the actuators are position servos with "
                "fixed PD gains (ocbench/envs/manipulation_env.py:205-208)",
                "the pinned source states no bit-exact or replay guarantee: reset seeds np_random "
                "(ocbench/envs/env.py:195), initialize_arm and BlockEnv._randomize_blocks draw the arm and cube "
                "starts from it (ocbench/envs/manipulation_env.py:262-280; ocbench/envs/block_env.py:136-148), and "
                "the served step draws no random number (ocbench/envs/env.py:222-244), but no repeated-trajectory "
                "comparison exists in the clone or was run here; the Gymnasium bridge's state hash also includes its "
                "episode counter and tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397 and :1862), so successive "
                "seeded resets of one endpoint do not produce identical state hashes and determinism.kind is none",
                "the upstream states only mujoco >= 3.1.6 (pyproject.toml:10), not an exact engine build; the clone "
                "states no exact MuJoCo version and no bit-exact solver guarantee",
                "timestep_ms 2.0 is the physics timestep, not the duration of one bridge tick: ManipulationEnv "
                "defaults physics_timestep 0.002 s and control_timestep 0.02 s "
                "(ocbench/envs/manipulation_env.py:16-17), CustomMuJoCoEnv assigns the physics timestep to "
                "mjModel.opt.timestep (ocbench/envs/env.py:160), and set_timesteps makes n_steps = 10 "
                "(ocbench/envs/env.py:271-288) for mj_step (ocbench/envs/env.py:236). One cap.world.step.v1 tick is "
                "one env.step = 10 physics steps = 20 ms control period",
                "no wall-clock pacing: realtime_factor 0; step calls mj_step without sleeping "
                "(ocbench/envs/env.py:222-244) and the clone states no realtime factor or wall-clock duration for a "
                "step. Simulated time advances only inside step's mj_step (ocbench/envs/env.py:236)",
                "reset is full but randomized: reset calls mj_resetData/mj_forward (first reset "
                "ocbench/envs/env.py:162-163; later resets :203-208) and initialize_episode sets the arm home qpos, "
                "samples the arm effector position and yaw "
                "(ocbench/envs/manipulation_env.py:262-280) and draws each cube's xy and yaw from np_random "
                "(ocbench/envs/block_env.py:136-148 and :210-242); a later reset without a seed does not reproduce "
                "the same start state",
                "snapshot_restore is false: the clone defines reset (ocbench/envs/env.py:184), step (:222), close "
                "(:378) and set_state (:213-220) but no get_state, and this package configures no checkpoint "
                "profile",
                "the served deployment is the default ob_type='states' (ocbench/envs/manipulation_env.py:15), so the "
                "observation is the 28-value state vector (ocbench/envs/block_env.py:308-336), not a rendered image; "
                "the clone's pixels and render paths "
                "(ocbench/envs/manipulation_env.py:102-103 and :369-372) are not served",
                "episode truncation comes from the registered Gymnasium TimeLimit of 1250 steps "
                "(ocbench/__init__.py:74-79), not from the environment, whose truncate_episode returns False "
                "(ocbench/envs/env.py:118-123)",
                "no physical UR5e, Robotiq 2F85 or cube was compared or measured: the contact, friction and "
                "actuator parameters are those of the MJCF descriptions and the fixed PD gains "
                "(ocbench/descriptions/cube_outer.xml:4; ocbench/descriptions/robotiq_2f85/2f85.xml:48-53; "
                "ocbench/envs/manipulation_env.py:205-208), so F3 is not claimed",
                "this contract is the sim backend only; the fake backend is the separate F0 stand-in and was not "
                "compared with this simulator",
            ],
        },
    }
