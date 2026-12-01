"""OpenMHS driver for gh.nicrusso7/rex-gym: the RexWalk-v0 environment (a Gymnasium family driver).

A ``GymnasiumDriver`` is configuration only: ``env_id`` names the environment and the bridge derives the whole
contract from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action derived from
``Box(-0.4, 0.4)`` of two elements (the default ``ik`` signal mode), ``cap.world.reset.v1`` takes ``{seed, options}``
and ``cap.world.seed.v1`` takes ``{seed}``.  The device is simulated (R0): there is no hardware backend, no e-stop
path to a machine and no operator-required limit.

The source install specified by the card cannot resolve on Python 3.10 because setup requires
``tensorflow==1.15.5`` (``setup.py:14-29``, ``requirements.txt:4``).  The editable fallback exposes the pinned export
at ``/src`` on ``PYTHONPATH`` and installs the walk dependencies recorded in ``sim.lock.json``
(``environment.source_on_path``, ``environment.install``, ``environment.constraints``, and
``environment.resolved``).

The registered walk path (``rex_gym/playground/__init__.py:5-9,24-29``) runs on Gym 0.23.1, NumPy 1.26.4 and PyBullet
3.2.7 (``sim.lock.json``, ``environment.resolved``); upstream pins ``gym==0.17.1``, ``numpy==1.17.3`` and
``pybullet==2.8.3`` (``requirements.txt:1-3``).  Gym 0.23.1 preserves the observation-only reset and the four-value
step exercised by the gate (``rex_gym/envs/gym/walk_env.py:125-154``,
``rex_gym/envs/rex_gym_env.py:403-414``).  The upstream code stores Gym's RNG without using it on the walk path
(``rex_gym/envs/rex_gym_env.py:359-361``), and the gait calls ``np.math.factorial``
(``rex_gym/model/gait_planner.py:22-28``).  PyBullet supplies both the solver and ``plane.urdf``
(``rex_gym/envs/rex_gym_env.py:54,305-314``), while the robot URDF comes from the clone
(``rex_gym/model/rex.py:9,274-287``).  The passing gate establishes compatibility; numerical, contact and trajectory
equivalence to the original stack is unverified.

The ``sim`` backend is the registered environment: importing ``env_module`` runs the legacy-gym registration
(``rex_gym/playground/__init__.py:1-29``) and the bridge calls ``gym.make('RexWalk-v0', terrain_id='plane')``.
``terrain_id`` is required because ``RexWalkEnv``'s default None is not a key of ``terrain.ROBOT_INIT_POSITION``
(``rex_gym/model/rex.py:149``, ``rex_gym/model/terrain.py:14-19``); ``plane`` is Rex's own default
(``rex_gym/model/rex.py:66``), the policy command's default (``rex_gym/cli/entry_point.py:19``) and the README's
default terrain (``README.md:162``).  The fake backend stays the package's own pure Python stand-in (fake.py).

The class-level ``fidelity`` is the fake's F0 contract; ``fidelity_by_backend['sim']`` is the real pybullet contract
(F1).  OpenMHS paths and line numbers under ``MHS/`` refer to commit ``6accc1ab``.  This package is model-authored
and unreviewed.
"""

from mhs.driver import Fact, GymnasiumDriver

WALK = "rex_gym/envs/gym/walk_env.py"
BASE = "rex_gym/envs/rex_gym_env.py"
REGISTER = "rex_gym/playground/__init__.py"


class RexWalk(GymnasiumDriver):
    device_id = "rex-walk"
    env_id = "RexWalk-v0"
    #: Importing this module runs the module-level legacy-gym register(...) calls, including RexWalk-v0
    #: (rex_gym/playground/__init__.py:1-29).  The bridge imports it before gym.make.
    env_module = "rex_gym.playground"
    #: RexWalkEnv's terrain_id defaults to None and is forwarded to Rex, whose constructor indexes
    #: terrain.ROBOT_INIT_POSITION[terrain_id] (rex_gym/model/rex.py:149); the dict keys are mounts, plane, hills,
    #: maze and random (rex_gym/model/terrain.py:14-19), so None raises KeyError.  plane is Rex's parameter default
    #: (rex_gym/model/rex.py:66), the policy command's --terrain default (rex_gym/cli/entry_point.py:19) and the
    #: README's default terrain (README.md:162); it is the scene the package publishes, not a substitute task.
    env_kwargs = {"terrain_id": "plane"}
    #: The bridge's configured seed of the first episode; placeholder configuration, not a device parameter.
    seed = 0
    native = "rex_gym.envs.gym.walk_env:RexWalkEnv"
    backends = {"fake": ".fake:FakeRexWalkEnv"}
    display_name = "Rex-gym RexWalk-v0 (quadruped walk simulation)"
    vendor, model = "Nicola Russo", "rex-gym 0.2.7 RexWalk-v0"
    tags = ["rex-gym", "quadruped", "locomotion", "pybullet", "reinforcement-learning", "simulation", "gym"]
    facts = [
        Fact("RexWalk-v0 is registered with entry point rex_gym.envs.gym.walk_env:RexWalkEnv and "
             "max_episode_steps=2500", source="upstream_code", ref=f"{REGISTER}:24-29"),
        Fact("RexWalkEnv is the alternating-leg locomotion environment for the quadruped Rex",
             source="upstream_code", ref=f"{WALK}:17-24"),
        Fact("With the default signal_type 'ik' the action space is a Box of two elements bounded by -0.4 and 0.4; "
             "the 'ol' signal mode has eight elements bounded by -0.01 and 0.01", source="upstream_code",
             ref=f"{WALK}:104-114"),
        Fact("An observation is [roll, pitch, roll_rate, pitch_rate] of the robot base", source="upstream_code",
             ref=f"{WALK}:356-362"),
        Fact("The observation upper bound is 2*pi for roll and pitch and 2*pi/time_step for the two rates, and the "
             "lower bound is its negation", source="upstream_code", ref=f"{WALK}:364-378"),
        Fact("The default control_time_step is 0.005 s and the default action_repeat is 5", source="upstream_code",
             ref=f"{WALK}:34-35"),
        Fact("The base environment computes its simulation step as control_time_step/action_repeat, which is "
             "0.001 s with the RexWalk defaults", source="upstream_code", ref=f"{BASE}:170-173"),
        Fact("The base reset sets the pybullet time step to that simulation step", source="upstream_code",
             ref=f"{BASE}:308"),
        Fact("The base constructor builds the observation space as a Box from the lower bound minus OBSERVATION_EPS "
             "to the upper bound plus OBSERVATION_EPS", source="upstream_code", ref=f"{BASE}:277-282"),
        Fact("RexWalkEnv.reset resets its flags, draws the backwards flag and the target position from Python's "
             "global random module and returns _get_observation()", source="upstream_code", ref=f"{WALK}:125-154"),
        Fact("RexWalkEnv.reset passes the stand initial pose and a 0.5 s reset duration to the base reset",
             source="upstream_code", ref=f"{WALK}:125-129"),
        Fact("seed(seed) replaces the environment's numpy generator with gym.utils.seeding.np_random and returns "
             "[seed]", source="upstream_code", ref=f"{BASE}:359-361"),
        Fact("step applies the action through rex.Step, computes the reward and termination, increments the step "
             "counter and returns (observation, reward, done, info)", source="upstream_code", ref=f"{BASE}:403-414"),
        Fact("The walk environment considers Rex fallen when the dot product of the world up vector and the base up "
             "vector is below 0.85", source="upstream_code", ref=f"{WALK}:326-338"),
        Fact("The base termination is is_fallen() or env_goal_reached or _out_of_trajectory()",
             source="upstream_code", ref=f"{BASE}:490-499"),
        Fact("RexWalkEnv sets goal_reached and is_terminating when the base x is within 0.15 of the target "
             "position", source="upstream_code", ref=f"{WALK}:207-215"),
        Fact("The reward weights default to distance 1.0, energy 0.0005, drift 2.0 and shake 0.005",
             source="upstream_code", ref=f"{BASE}:56-59"),
        Fact("The base reward is the sum of the weighted forward, energy, drift and shake terms",
             source="upstream_code", ref=f"{BASE}:538-542"),
        Fact("RexWalkEnv declares the render modes human and rgb_array at 66 frames per second",
             source="upstream_code", ref=f"{WALK}:27"),
        Fact("The clone pins numpy 1.17.3, pybullet 2.8.3, gym 0.17.1, tensorflow 1.15.5 and "
             "tensorflow-probability 0.8 in requirements.txt", source="upstream_code", ref="requirements.txt:1-7"),
        Fact("Importing rex_gym.playground runs the module-level register(...) calls, including RexWalk-v0",
             source="upstream_code", ref=f"{REGISTER}:1-29"),
        Fact("RexWalkEnv's terrain_id defaults to None and is forwarded to RexGymEnv",
             source="upstream_code", ref=f"{WALK}:49-100"),
        Fact("The base environment stores terrain_id and passes it to Rex during its construction-time hard reset",
             source="upstream_code", ref=f"{BASE}:268-342"),
        Fact("Rex indexes terrain.ROBOT_INIT_POSITION with terrain_id before it loads the URDF",
             source="upstream_code", ref="rex_gym/model/rex.py:149-287"),
        Fact("The ROBOT_INIT_POSITION keys are mounts, plane, hills, maze and random, so None is not a terrain",
             source="upstream_code", ref="rex_gym/model/terrain.py:14-19"),
        Fact("Rex's terrain_id parameter defaults to plane", source="upstream_code",
             ref="rex_gym/model/rex.py:66"),
        Fact("The policy command defaults --terrain to plane", source="upstream_code",
             ref="rex_gym/cli/entry_point.py:19"),
        Fact("The README calls plane the default terrain", source="vendor_doc", ref="README.md:162"),
        Fact("The walk environment imports gym, numpy, pybullet and pybullet_data",
             source="upstream_code", ref=f"{BASE}:4-17"),
        Fact("The registration imports Gym and registers the walk entry point "
             "(rex_gym/playground/__init__.py:1-2,24-29); the walk import path "
             "(rex_gym/envs/gym/walk_env.py:4-12; rex_gym/envs/rex_gym_env.py:4-17) does not reach the TensorFlow "
             "imports in the trainer (rex_gym/playground/trainer.py:9) or policy player "
             "(rex_gym/playground/policy_player.py:7)", source="upstream_code", ref=f"{REGISTER}:1-29"),
        Fact("The trainer imports tensorflow.compat.v1", source="upstream_code",
             ref="rex_gym/playground/trainer.py:9"),
        Fact("With render false the base constructor creates a BulletClient without a GUI", source="upstream_code",
             ref=f"{BASE}:228-231"),
        Fact("The base reset's hard-reset branch resets the simulation, loads plane.urdf and constructs Rex",
             source="upstream_code", ref=f"{BASE}:305-321"),
        Fact("Rex loads its URDF through the vendored pybullet_data path "
             "(rex_gym/model/rex.py:9,274-287; rex_gym/util/pybullet_data/__init__.py:4-6)",
             source="upstream_code", ref="rex_gym/model/rex.py:274-287"),
        Fact("Rex.Step applies the action and calls stepSimulation action_repeat times", source="upstream_code",
             ref="rex_gym/model/rex.py:158-163"),
        Fact("The default IK controller computes motor targets from a gait phase derived from time.time() "
             "(rex_gym/model/gait_planner.py:108-112), so command cadence can affect those targets "
             "(rex_gym/envs/gym/walk_env.py:276-290,317-324)", source="upstream_code",
             ref=f"{WALK}:276-324"),
        Fact("The environment sleeps for real time only when render is true", source="upstream_code",
             ref=f"{BASE}:387-394"),
        Fact("close only calls rex.Terminate()", source="upstream_code", ref=f"{BASE}:287-291"),
        Fact("Rex.Terminate is an empty method", source="upstream_code",
             ref="rex_gym/model/rex.py:165-166"),
        Fact("The README instructs users to create a Python 3.7 environment", source="vendor_doc",
             ref="README.md:22-26"),
        Fact("The README documents Rex as a 12-joint robot with 3 motors for each leg and imports the model into "
             "pyBullet", source="vendor_doc", ref="README.md:87-89"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop the runtime refuses every step and reset until "
                  "mhs.safety.reset clears the latch, and the last world state stays readable; the simulator has no "
                  "native stop")
    #: The fidelity contract of the default (fake) backend (spec 05-fidelity section 2).  The fake is a pure
    #: Python placeholder: it does not integrate the upstream pybullet model, so it is declared F0.  The real
    #: simulator's contract is ``fidelity_by_backend["sim"]`` below; the bridge derives the lockstep clock and
    #: writes it out so the whole fake contract reads in one place.
    fidelity = {
        "engine": "analytic:rex-walk-fake (the upstream pybullet RexWalk-v0 is not integrated)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake draws its reset values from random.Random(seed) and one seed repeats a fake "
                     "trajectory; the upstream reset draws the backwards flag and target position from Python's "
                     "global random module (walk_env.py:133-146), which the fake does not model",
        },
        "timestep_ms": 1.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "F0: the fake is a pure Python placeholder with no contacts, friction, gravity, URDF, 12-joint motor "
            "model, gait planner, inverse kinematics, fall test or reward; it advances a four-value placeholder "
            "observation and returns reward 0.0",
            "the fake does not reproduce the upstream pybullet model and was never compared with it; its "
            "trajectories are not a physics claim",
            "the fake applies the registered 2500-step limit as gymnasium truncation; the upstream class alone "
            "never truncates (its step returns the legacy 4-tuple) and gym.make wraps it in a TimeLimit "
            "(rex_gym/playground/__init__.py:24-29)",
            "the fake draws the backwards flag and target from random.Random(seed); the upstream reset draws them "
            "from Python's global random module (walk_env.py:133-146), so one seed repeats only the fake",
            "no rendering: the metadata declares human and rgb_array at 66 frames per second (walk_env.py:27) but "
            "the fake draws no frames and cap.world.render.v1 is unbound",
            "no wall-clock pacing: realtime_factor 0; one fake step advances one placeholder control step and does "
            "not model action_repeat=5 physics steps of 1 ms (walk_env.py:34-35, rex_gym_env.py:170-173)",
            "snapshot and restore are not offered: the fake exposes no get_state/set_state",
            "the legacy reset() signature takes no options (walk_env.py:125); the fake accepts reset() and the "
            "bridge ignores a non-empty options object",
        ],
    }
    #: The contract of the real pybullet environment the sim backend opens.  The fake stays F0; this entry is F1
    #: because pybullet integrates the Rex URDF and the plane and resolves their contacts
    #: (rex_gym/envs/rex_gym_env.py:305-321, rex_gym/model/rex.py:270-287).  The deployed engine is PyBullet 3.2.7
    #: (sim.lock.json, environment.resolved); upstream pins 2.8.3 (requirements.txt:2).  Every value is cited here:
    #: engine/F1 and the step: rex_gym_env.py:9-10 (PyBullet imports), :228-231 (BulletClient), :305-321 (plane + Rex),
    #: rex.py:158-163 (stepSimulation) and :270-287 (URDF); timestep 5 ms control tick: walk_env.py:34-35 and
    #: rex_gym_env.py:170-173,:308, with rex.py:158-163 (five 1 ms stepSimulation calls); reset:
    #: rex_gym_env.py:218,268-284,296-350 and walk_env.py:79-83,119-154; determinism: rex_gym_env.py:359-361,
    #: walk_env.py:133-146,246-250,276-283 and gait_planner.py:108-112; no wall clock: rex_gym_env.py:387-394 with
    #: walk_env.py:41 (render defaults to false); no native stop: rex_gym_env.py:287-291 and rex.py:165-166.  The
    #: terrain is the package's default: env_kwargs terrain_id="plane".
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet:RexWalk-v0",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "seed(seed) replaces the environment's numpy generator (rex_gym_env.py:359-361), but "
                         "reset() draws the backwards flag and the target position from Python's global random "
                         "module (walk_env.py:133-146), so a seed does not fix a whole trajectory. The walk reset "
                         "uses Python's global random state, and the default IK gait reads wall-clock time "
                         "(walk_env.py:133-146,246-250,276-283; gait_planner.py:108-112). The public seed action "
                         "queues a seed for the next reset "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:3205-3218,3575-3598), but it does not control the "
                         "trajectory.",
            },
            "timestep_ms": 5.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "RexWalk-v0 runs on PyBullet 3.2.7 (sim.lock.json, environment.resolved). Upstream pins PyBullet "
                "2.8.3 (requirements.txt:2).",
                "PyBullet resolves contacts between the Rex URDF and the plane. The walk environment enables the "
                "DC motor model and overheat protection. It observes simulated roll, pitch and their rates, with "
                "zero configured observation noise and latency. Contact and actuator fidelity have no physical "
                "validation (rex_gym/envs/rex_gym_env.py:305-334; "
                "rex_gym/util/pybullet_data/assets/urdf/rex.urdf:23-32; "
                "rex_gym/envs/gym/walk_env.py:36-42,79-88,356-362; "
                "rex_gym/model/rex.py:22,595-623,765-769).",
                "the served reset is not fully seeded: seed(seed) replaces the numpy generator "
                "(rex_gym_env.py:359-361), but reset draws the backwards flag and target position from Python's "
                "global random module (walk_env.py:133-146); on TypeError, the bridge calls env.seed(seed) if a "
                "seed is available, then calls env.reset() without keywords "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:3588-3594 at OpenMHS 6accc1ab), so one seed does not repeat "
                "a trajectory. "
                "Constructing the plane environment calls random.seed(10) after the initial reset "
                "(rex_gym_env.py:268-276; rex_gym/model/terrain.py:23-30), and subsequent walk resets consume "
                "that same process-global generator (walk_env.py:133-146).",
                "the served reset is partial: RexWalkEnv requests hard_reset=False "
                "(rex_gym/envs/gym/walk_env.py:79-83,119-154); the base construction-time reset builds the "
                "world, and later resets reposition the existing robot and retain the gait planner, including "
                "its phase and last wall-clock timestamp (rex_gym/envs/rex_gym_env.py:218,268-284,304-342; "
                "rex_gym/model/rex.py:296-324; rex_gym/model/gait_planner.py:8-14,108-110).",
                "The default IK controller computes motor targets from a gait phase derived from time.time() "
                "(rex_gym/model/gait_planner.py:108-112; "
                "rex_gym/envs/gym/walk_env.py:276-290,317-324), so command cadence can affect those targets.",
                "No wall-clock pacing. Each control tick advances five 1 ms PyBullet steps, for 5 ms simulated "
                "time (walk_env.py:34-35,41; rex_gym_env.py:170-173,387-394; "
                "rex_gym/model/rex.py:158-163).",
                "RexWalk-v0 uses render=False by default. Upstream exposes an rgb_array renderer, but the served "
                "observation contains four scalars and MHS publishes no camera capability "
                "(rex_gym/playground/__init__.py:24-29; rex_gym/envs/rex_gym_env.py:416-439; "
                "rex_gym/envs/gym/walk_env.py:41,356-362; "
                "MHS/sdk/src/mhs/bridge/gymnasium.py:2993-3002).",
                "snapshot and restore are not offered: RexWalkEnv defines no get_state/set_state.",
                "the served construction passes terrain_id='plane' because RexWalkEnv's default None is not a key "
                "of terrain.ROBOT_INIT_POSITION (rex_gym/model/rex.py:149, "
                "rex_gym/model/terrain.py:14-19); plane is Rex's default (rex_gym/model/rex.py:66), the policy "
                "command's default (rex_gym/cli/entry_point.py:19) and the README's default terrain (README.md:162).",
                "Gym applies the registered 2,500-step limit (rex_gym/playground/__init__.py:24-29). The MHS "
                "bridge maps a legacy four-value result's done to terminated and leaves truncated=false, "
                "including when timeout metadata is in info "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:3435-3451).",
                "The bridge tries the requested reset keywords. On TypeError it applies a seed if one is "
                "available and calls reset() without keywords, so legacy reset ignores non-empty options "
                "(rex_gym/envs/gym/walk_env.py:125; MHS/sdk/src/mhs/bridge/gymnasium.py:3575-3598).",
                "MHS uses the software e-stop latch. The environment runs in the endpoint process. close() calls "
                "the empty Rex.Terminate(), and BulletClient attempts disconnect on finalization "
                "(rex_gym/envs/rex_gym_env.py:287-291; rex_gym/model/rex.py:165-166; "
                "rex_gym/util/bullet_client.py:25-38; MHS/sdk/src/mhs/bridge/gymnasium.py:2103-2110,2132-2156,"
                "3846-3860 at OpenMHS 6accc1ab).",
                "not validated against a physical robot: no hardware was compared with this model.",
            ],
        },
    }
