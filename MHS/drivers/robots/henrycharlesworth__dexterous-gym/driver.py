"""OpenMHS driver for gh.henrycharlesworth/dexterous-gym: the EggHandOver-v0 environment.

A ``GymnasiumDriver`` is configuration only: ``env_id`` names the registered environment and the bridge derives the
contract from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action
``{"values": [...]}`` bounded by the environment's ``Box(-1, 1, shape=(40,))`` and ``cap.world.reset.v1`` takes
``{seed, options}``.  On the sim backend the reset accepts and discards a valid protocol seed and rejects nonempty
``options``; the child calls native ``reset()`` with no arguments and no ``cap.world.seed.v1`` is exposed.  The device
is simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required limit.

The upstream environment is the legacy Gym API (``gym.GoalEnv``) over ``mujoco_py`` and a native MuJoCo model
(``dexterous_gym/core/two_hand_robot_env.py:20,29-30``).  The ``fake`` backend is the package's pure Python stand-in
for the registered ``EggHandOver-v0`` (``fake.py``); it integrates no rigid-body dynamics and is F0.

The ``sim`` backend is the real upstream environment, built in the SDK isolated simulator host (``.host:make_env``).
The host child imports ``dexterous_gym`` (whose module body runs the registration at
``dexterous_gym/__init__.py:1,6-11``) and returns ``gym.make("EggHandOver-v0")`` from the same legacy ``gym`` the
upstream registers in; the registration's ``reward_type='dense'`` and 75-step ``TimeLimit`` apply.

The README lists Gym 0.15.3 as last tested (``README.md:9-15``).  This Python 3.10 deployment selects Gym 0.17.2 for
its ``GoalEnv``, ``gym.envs.robotics.rotations``, and legacy reset and step interfaces (``sim.lock.json``
``environment.python``, ``environment.constraints`` and ``environment.resolved``; installed Gym ``__init__.py:7-9``,
``core.py:165-171``, ``wrappers/time_limit.py:14-25`` and ``utils/seeding.py:10-18,44-55``;
``dexterous_gym/core/two_hand_robot_env.py:20,72-102``; ``dexterous_gym/core/two_hands_env.py:2``).  The installed
``GoalEnv.reset()`` checks the three observation keys, ``TimeLimit.reset()`` clears the episode counter and forwards
the native reset, and Gym initializes the environment RNG as described in the sim determinism notes.  Reset,
seed-stream and trajectory equivalence with Gym 0.15.3 are unverified.

The upstream README lists ``mujoco-py`` 2.0.2.13 in its last-tested stack (``README.md:9-15``).  That binding targets
MuJoCo 2.0 (installed ``mujoco_py/version.py:3-5``).  This deployment selects ``mujoco-py`` 2.1.2.14 for the supplied
public MuJoCo 2.1.0 archive (``sim.lock.json`` ``environment.resolved`` and ``environment.assets``; installed
``mujoco_py/version.py:3-13`` and ``builder.py:204-217``; the archive's ``include/mujoco.h:36-37``).  It loads the
same pinned MJCF (``dexterous_gym/core/two_hand_robot_env.py:29-30,76-88``) and runs both reset settling and control
transitions on MuJoCo 2.1.0 (``dexterous_gym/core/two_hands_env.py:133-165``; installed
``mujoco_py/mjsim.pyx:115-129``).  Numerical equivalence with MuJoCo 2.0 is unverified.

The host's stop is the SDK built-in halt, not an upstream function: the environment's ``close`` only drops a
viewer (``dexterous_gym/core/two_hand_robot_env.py:104-108``) and its native ``reset`` takes no seed
(``:90``), so the host declares ``reset_kwargs=[]``.  ``fidelity_by_backend["sim"]`` publishes the real MuJoCo
contract (F1) instead of the fake's F0 contract.

Every fact cites a line of the clone at the pinned commit dd047ad7f47ba78e2a4e2642e39bc0c0b778e594.  Line numbers
under ``MHS/`` refer to OpenMHS main at ``cee7e0bd``.  This package is model-authored and unreviewed; the fake
backend is checked here and the sim backend is the orchestrator's execution.
"""

from mhs.driver import Fact, GymnasiumDriver

REGISTRY = "dexterous_gym/__init__.py"
ENV = "dexterous_gym/envs/egg_hand_over.py"
CORE = "dexterous_gym/core/two_hands_env.py"
ROBOT = "dexterous_gym/core/two_hand_robot_env.py"
MODEL = "dexterous_gym/envs/hand/egg_handover.xml"
README = "README.md"
SETUP = "setup.py"

#: The isolated-host bounds are package choices, not upstream numbers.  The native reset signature is ``reset(self)``
#: (``dexterous_gym/core/two_hand_robot_env.py:90``), so ``reset_kwargs`` is empty.  The sim stop is the SDK host's
#: built-in halt, not an attribute of the environment: ``close`` only drops a viewer
#: (``dexterous_gym/core/two_hand_robot_env.py:104-108``).  ``start_timeout_s`` is 1500 s: the first construction
#: imports ``mujoco_py``, which builds and loads its Cython extension when the installed wheel has none
#: (``robots/openai/mujoco-py/mujoco_py/builder.py:92-111``), and then loads the MJCF model
#: (``dexterous_gym/core/two_hand_robot_env.py:29-30``); this is a package-choice bound for that one-time build
#: under x86 emulation, not an upstream number.  The other bounds leave room for model construction and the reset's
#: ten zero-action MuJoCo steps (``dexterous_gym/core/two_hands_env.py:159-165``) under x86 emulation.
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": [],
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [],
}


class EggHandOver(GymnasiumDriver):
    device_id = "dexterous-egg-handover"
    env_id = "EggHandOver-v0"
    native = "dexterous_gym.envs.egg_hand_over:EggHandOver"
    backends = {"fake": ".fake:FakeEggHandOver", "sim": ".host:make_env"}
    #: The sim bounds are package choices, not upstream numbers.  Construction and the first host reply are the slow
    #: part (mujoco_py import plus its one-time cymj build and the MJCF load,
    #: ``robots/openai/mujoco-py/mujoco_py/builder.py:92-111``, ``dexterous_gym/core/two_hand_robot_env.py:29-30``);
    #: a reset runs the ten-step settle of ``dexterous_gym/core/two_hands_env.py:159-165``.  The fake backend has no
    #: process profile and stays in the endpoint with its software latch.
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 1500.0, "step_timeout_s": 60.0, "reset_timeout_s": 300.0,
                "close_timeout_s": 60.0, "stop_timeout_s": 5.0, "settle_timeout_s": 60.0},
    }
    display_name = "Dexterous Gym EggHandOver-v0 (two fixed Shadow hands, egg handover)"
    vendor, model = "Henry Charlesworth", "dexterous-gym 0.1.6"
    tags = ["dexterous-gym", "hand-manipulation", "mujoco", "reinforcement-learning", "simulation", "gym"]
    facts = [
        Fact("EggHandOver-v0 is registered with entry point dexterous_gym.envs.egg_hand_over:EggHandOver, "
             "max_episode_steps 75 and reward_type 'dense'", source="upstream_code", ref=f"{REGISTRY}:6-11"),
        Fact("The package imports register from gym.envs.registration", source="upstream_code", ref=f"{REGISTRY}:1"),
        Fact("The EggHandOver model file is dexterous_gym/envs/hand/egg_handover.xml", source="upstream_code",
             ref=f"{ENV}:6-7"),
        Fact("The EggHandOver model path is built from the installed module's own directory", source="upstream_code",
             ref=f"{ENV}:6-7"),
        Fact("The model's meshdir is ../stls/hand and its texturedir is ../textures", source="upstream_code",
             ref=f"{MODEL}:3"),
        Fact("EggHandOver constructs TwoHandsEnv with moving_hands False, two_objects False and target_rotation "
             "'xyz'", source="upstream_code", ref=f"{ENV}:17-20"),
        Fact("EggHandOver is a gym.GoalEnv through TwoHandsEnv and RobotEnv", source="upstream_code",
             ref=f"{ROBOT}:20"),
        Fact("RobotEnv imports mujoco_py and raises DependencyNotInstalled when it is missing", source="upstream_code",
             ref=f"{ROBOT}:13-16"),
        Fact("RobotEnv loads the model with mujoco_py.load_model_from_path and builds "
             "mujoco_py.MjSim(model, nsubsteps=n_substeps)", source="upstream_code", ref=f"{ROBOT}:29-30"),
        Fact("TwoHandsEnv has 40 actions when moving_hands is False and 52 when it is True", source="upstream_code",
             ref=f"{CORE}:54-57"),
        Fact("The action space is Box(-1.0, 1.0, shape=(n_actions,), dtype float32)", source="upstream_code",
             ref=f"{ROBOT}:45"),
        Fact("Each action component is mapped to the actuator control range as centre + action*range and clipped "
             "to the range", source="upstream_code", ref=f"{CORE}:67-73"),
        Fact("step clips the action, applies it, advances the simulator and returns (observation, reward, done, "
             "info) with done hard-coded False", source="upstream_code", ref=f"{ROBOT}:76-88"),
        Fact("The observation dictionary carries observation, achieved_goal and desired_goal", source="upstream_code",
             ref=f"{CORE}:261-263"),
        Fact("The achieved goal is the object's 7-element joint position and quaternion", source="upstream_code",
             ref=f"{CORE}:75-82"),
        Fact("The observation and both goal spaces are unbounded Box spaces", source="upstream_code",
             ref=f"{ROBOT}:59-63"),
        Fact("A reset restores the initial simulator state, randomises the object's orientation and runs 10 "
             "zero-action simulation steps", source="upstream_code", ref=f"{CORE}:133-165"),
        Fact("RobotEnv.reset samples a new goal and returns the observation", source="upstream_code",
             ref=f"{ROBOT}:90-102"),
        Fact("The native reset signature is reset(self), with no seed or options keyword", source="upstream_code",
             ref=f"{ROBOT}:90"),
        Fact("The constructor calls self.seed() with no argument", source="upstream_code", ref=f"{ROBOT}:39"),
        Fact("The seed is drawn with gym.utils.seeding.np_random", source="upstream_code", ref=f"{ROBOT}:72-74"),
        Fact("The default goal position ranges are x 0.96-1.04, y 0.81-0.89 (hand 1) or 0.60-0.68 (hand 2) and "
             "z 0.20-0.26", source="upstream_code", ref=f"{ENV}:8-9"),
        Fact("The target rotation is a uniformly random axis-angle with angle in [-pi, pi] and axis components in "
             "[-1, 1]", source="upstream_code", ref=f"{CORE}:206-209"),
        Fact("The EggHandOver default success thresholds are 0.01 m for position and 0.1 rad for rotation",
             source="upstream_code", ref=f"{ENV}:13-14"),
        Fact("The dense reward is exp(-(dist_multiplier*d_pos + d_rot)); the sparse reward is success - 1.0",
             source="upstream_code", ref=f"{ENV}:22-29"),
        Fact("The default dist_multiplier is 20.0", source="upstream_code", ref=f"{ENV}:14"),
        Fact("The simulator timestep is 0.002 s", source="upstream_code", ref=f"{MODEL}:4"),
        Fact("n_substeps defaults to 20 simulation steps per call to step", source="upstream_code",
             ref=f"{CORE}:20"),
        Fact("dt is the model timestep times the number of substeps", source="upstream_code",
             ref=f"{ROBOT}:65-67"),
        Fact("close only drops an existing viewer; the environment has no native pause or stop", source="upstream_code",
             ref=f"{ROBOT}:104-108"),
        Fact("setup.py installs find_packages() and the package data hand/*, stls/hand/* and textures/*",
             source="upstream_code", ref=f"{SETUP}:10-15"),
        Fact("The README lists mujoco-py and gym as the two requirements", source="vendor_doc", ref=f"{README}:5"),
        Fact("The README records the last tested environment stack as gym=0.15.3 and mujoco-py=2.0.2.13",
             source="vendor_doc", ref=f"{README}:9-15"),
        Fact("EggHandOver-v0 registers max_episode_steps=75", source="upstream_code", ref=f"{REGISTRY}:6-11"),
    ]
    safe_state = ("The e-stop latches and refuses new step or reset calls. On sim, halt is confirmed after any "
                  "in-flight world call settles. The last published observation stays readable.")
    #: The fidelity contract of the fake backend as deployed (spec 05-fidelity section 2).  ``fidelity_by_backend``
    #: replaces it with the real MuJoCo contract for ``sim``.
    fidelity = {
        "engine": "gym:EggHandOver-v0",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) or cap.world.seed.v1 fixes the fake's Python random generator and the kinematics "
                     "are deterministic, so one implementation repeats a trajectory for the same seed and actions; "
                     "the fake and the upstream MuJoCo model do not share a random stream",
        },
        "timestep_ms": 40.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "kinematic/analytic stand-in: no rigid-body dynamics, contacts, friction, actuator, sensor or noise "
            "model; the action moves hand joint positions directly and the object is held fixed",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms only",
            "the fake was never compared with the upstream MuJoCo environment; the sim backend is the real MuJoCo "
            "one and publishes a separate fidelity contract, so the fake's trajectories and rewards are not "
            "evidence about it",
            "the upstream environment is the legacy Gym API (reset returns only the observation and step returns "
            "a 4-tuple); the fake returns the Gymnasium 5-tuple and applies the registered 75-step truncation itself",
            "the observation is a plain Python list of both hands' joint positions and velocities plus the "
            "object's qpos and qvel; upstream returns float32 numpy arrays",
            "goal sampling and the initial object rotation use Python's random.Random; upstream uses gym's numpy "
            "generator",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
        ],
    }
    #: The fidelity contract of the real MuJoCo environment (spec 05-fidelity section 2).  The engine value is the
    #: installed binding 2.1.2.14 over MuJoCo 2.1.0: the binding's version convention gives 2.1.2.14
    #: (``mujoco_py/version.py:3-13``) and its extension links ``mujoco210`` (``builder.py:204-217``); the archive's
    #: header declares version 210 (``include/mujoco.h:36-37``), and ``sim.lock.json`` records the resolved binding
    #: and the MuJoCo 2.1.0 archive (``environment.resolved`` and ``environment.assets``).  The timestep is the model
    #: option 0.002 s (``dexterous_gym/envs/hand/egg_handover.xml:4``) times the default 20 substeps
    #: (``dexterous_gym/core/two_hands_env.py:20``).  The clock is lockstep: ordinary advancement is command-driven
    #: through ``step`` and ``reset`` (``dexterous_gym/core/two_hand_robot_env.py:76-102``), and a successful reset
    #: itself integrates ten settling calls of 20 physics substeps
    #: (``dexterous_gym/core/two_hands_env.py:159-165``; the bridge issues one native step per served tick,
    #: ``MHS/sdk/src/mhs/bridge/gymnasium.py:3412-3460``).  A full reset restores the saved ``MjSimState``, forwards
    #: the model, randomizes the egg orientation, settles and samples a goal
    #: (``dexterous_gym/core/two_hand_robot_env.py:39-43,90-102``;
    #: ``dexterous_gym/core/two_hands_env.py:133-165,183-209``); the saved state carries time, qpos, qvel, act and
    #: UDD state (installed ``mujoco_py/mjsim.pyx:247-276``), Gym clears the wrapper's step counter
    #: (installed ``gym/wrappers/time_limit.py:23-25``) and the RNG stream continues.  The native reset takes no
    #: seed (``dexterous_gym/core/two_hand_robot_env.py:90``), so no seeded determinism is claimed.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:mujoco-py 2.1.2.14 with MuJoCo 2.1.0",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "The constructor initializes the environment's NumPy RandomState from OS entropy. Reset "
                         "draws the egg's starting rotation and the goal's position and rotation from that same "
                         "generator, including fresh rotation draws on a retry. The Python step path applies the "
                         "supplied action, advances MuJoCo and reads state and reward without drawing from the "
                         "environment or space RNGs. Native replay equivalence is unverified "
                         "(dexterous_gym/core/two_hand_robot_env.py:39-44,72-102,183-187; "
                         "dexterous_gym/core/two_hands_env.py:67-82,84-131,133-165,183-209,228-263; "
                         "dexterous_gym/envs/egg_hand_over.py:22-29; installed gym/utils/seeding.py:10-18,44-55; "
                         "gym/spaces/space.py:9-24; installed mujoco_py/mjsim.pyx:115-129).",
            },
            "timestep_ms": 40.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "The sim reset accepts a valid protocol seed for compatibility and discards it. Nonempty options "
                "are rejected. The sim exposes no cap.world.seed.v1, and the child calls native reset() with no "
                "arguments (dexterous_gym/core/two_hand_robot_env.py:72-74,90-102; "
                "MHS/sdk/src/mhs/bridge/gymnasium.py:2174-2179,3103-3118,3651-3673,3776-3802).",
                "MuJoCo resolves contacts using the model's collision geometry and configured friction, and the "
                "hands use force-limited position actuators. Contact and actuator fidelity against physical "
                "Shadow hands is unverified (dexterous_gym/envs/hand/egg_handover.xml:8,25-33,343-352; "
                "dexterous_gym/envs/hand/shared_two.xml:10-24,429-471; "
                "dexterous_gym/core/two_hands_env.py:67-73).",
                "No wall-clock pacing. A control transition runs when called, with no fixed wall-clock duration "
                "enforced by the simulator "
                "(dexterous_gym/core/two_hand_robot_env.py:76-88; installed mujoco_py/mjsim.pyx:115-129; "
                "MHS/spec/05-fidelity.md:169-176).",
                "Gym 0.17.2 applies `TimeLimit(75)`. At the limit it returns `done=True` and "
                "`info['TimeLimit.truncated']=True`. The SDK's four-tuple path publishes `terminated=True, "
                "truncated=False`. The fake publishes `terminated=False, truncated=True` "
                "(installed gym/envs/registration.py:90-100; gym/wrappers/time_limit.py:14-25; "
                "MHS/sdk/src/mhs/bridge/gymnasium.py:3618-3636; test_driver.py:91-99).",
                "The environment is the legacy Gym API: reset returns only the observation "
                "(dexterous_gym/core/two_hand_robot_env.py:90-102) and step returns a 4-tuple (:76-88); the bridge "
                "maps that to the world contract.",
                "Protocol snapshot and restore are unavailable on this isolated host profile. The environment "
                "uses `MjSim.get_state()` and `set_state()` internally for episode reset "
                "(dexterous_gym/core/two_hand_robot_env.py:39-43; dexterous_gym/core/two_hands_env.py:133-135; "
                "MHS/sdk/docs/sim-host.md:116-119).",
                "The SDK host fences new step and reset calls. It confirms halt once the fence is set and the "
                "current world call has finished. Safety reset clears the fence without rewinding the simulation "
                "(MHS/sdk/docs/sim-host.md:124-151).",
                "The MJCF defines joint-position and touch sensors. The served observation reads joint positions "
                "and velocities, object state and goals directly, with no touch-sensor output or camera frame. The "
                "SDK therefore publishes no `cap.world.render.v1`; upstream has a separate `render()` path "
                "(dexterous_gym/envs/hand/shared_two.xml:366-427; "
                "dexterous_gym/core/two_hands_env.py:228-263; "
                "dexterous_gym/core/two_hand_robot_env.py:110-129; MHS/sdk/docs/sim-host.md:120-122).",
                "The deployment sets `MUJOCO_PY_FORCE_CPU=1` to select the Linux OSMesa build and bypass NVIDIA "
                "EGL selection. Physics uses the same MuJoCo 2.1.0 library. Each control transition is 40 ms, "
                "comprising 20 physics steps of 2 ms each (installed mujoco_py/builder.py:70-79,204-217,267-300; "
                "mujoco_py/gl/osmesashim.c:14-32; dexterous_gym/envs/hand/egg_handover.xml:4; "
                "dexterous_gym/core/two_hands_env.py:20; sim.lock.json environment.run_env).",
            ],
        },
    }
