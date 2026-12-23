"""OpenMHS driver for gh.adipandas/gym_multirotor: the QuadrotorPlusHoverEnv-v0 simulator.

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
``cap.world.*`` contract from the environment's action and observation spaces.  ``cap.world.step.v1`` takes
``{ticks, action}`` with ``action.values`` bounded by the four-motor ``Box`` action space (each element 0 to 1, taken
from the model's ``actuator_ctrlrange``), ``cap.world.reset.v1`` takes ``{seed, options}`` and
``cap.world.seed.v1`` ``{seed}``.  The device is a simulation (R0): there is no hardware backend, no e-stop path to a
machine and no operator-required limit.

The upstream environment is a legacy-gym + mujoco_py environment (``requirements.txt:4-5``): importing
``gym_multirotor`` runs the module-level ``register(...)`` call for ``QuadrotorPlusHoverEnv-v0``
(``gym_multirotor/__init__.py:1-12``), and the class subclasses gym's ``mujoco_env.MujocoEnv`` and loads
``assets/quadrotor_plus.xml`` through it (``gym_multirotor/envs/mujoco/base_env.py:46,50,113,241``).  The README
installs the tree editable (``README.md:27``), because ``setup.py:23`` packages only the top-level module and a
normal install would leave the ``envs``/``utils`` subpackages and the XML assets out.  The deployment installs the
pinned export editable and makes it available on ``PYTHONPATH``, so the ``envs``, ``utils`` and XML files are
importable from the source tree (``sim.lock.json:31-34,66-67,98``; ``gym_multirotor/__init__.py:1-4``;
``base_env.py:113,241``).  ``requirements.txt`` names ``gym==0.21.0`` and ``mujoco_py==2.1.2.14``, and the README
points at the mujoco-py instructions for the MuJoCo binaries (``README.md:11-15``).

Gym 0.23.1 is a deployment substitution for the clone's gym 0.21.0 (``requirements.txt:4``), whose source
distribution did not build in the gate's environment.  ``sim.lock.json:30-39,50-56`` records Python 3.10, the editable
install, the constraints and the resolved ``gym==0.23.1`` and ``mujoco-py==2.1.2.14``.  What is served is therefore
Gym 0.23.1's reset: ``MujocoEnv.reset(*, seed=None, return_info=False, options=None)`` seeds ``_np_random`` through
``Env.reset`` when ``seed`` is given (``gym 0.23.1 gym/core.py:83-107``), then calls ``sim.reset()`` and
``reset_model()`` and returns the observation alone unless ``return_info`` is true
(``gym 0.23.1 gym/envs/mujoco/mujoco_env.py:106-120``); neither method reads ``options``.  The package makes no claim
about the clone under gym 0.21.0.  The clone itself supplies the four-tuple step (``quadrotor_plus_hover.py:44-85``),
which the SDK maps to ``terminated=bool(done), truncated=False`` (``MHS/sdk/src/mhs/bridge/gymnasium.py:3619-3627``).
The declared ``["seed", "options"]`` matches that signature and the SDK's permitted keyword set
(``MHS/sdk/src/mhs/bridge/sim_host.py:242-246``).  Citations of ``gym 0.23.1`` and ``mujoco-py`` name lines of those
packages at the versions the record resolves.

``backends["sim"]`` is ``.host:make_env`` in the SDK isolated simulator host.  Its e-stop is the host's built-in halt
(``builtin:halt``), not an upstream function: the host refuses to advance the simulation and the state stays
readable.  The fake backend is the package's pure Python stand-in (fake.py), in the endpoint's process, with the
runtime software latch.  ``fidelity`` below is the fake's F0 contract; ``fidelity_by_backend["sim"]`` is the real
MuJoCo F1 contract.

Every Fact cites a line of the clone at the pinned commit (c13535254b6f6ecc84a32e49320cd989b54304d5).  Line numbers
under ``MHS/`` refer to OpenMHS main at ``cee7e0bd``.  This package is model-authored and unreviewed: the fake
backend is checked in this workspace and the sim backend is the orchestrator's execution.
"""

from mhs.driver import Fact, GymnasiumDriver

QUADROTOR_PLUS = "gym_multirotor/envs/mujoco/quadrotor_plus_hover.py"
BASE_ENV = "gym_multirotor/envs/mujoco/base_env.py"
REGISTRATION = "gym_multirotor/__init__.py"
MODEL_XML = "gym_multirotor/envs/mujoco/assets/quadrotor_plus.xml"
SAMPLING = "gym_multirotor/utils/rand_sampling.py"
README = "README.md"
SETUP = "setup.py"
REQUIREMENTS = "requirements.txt"

#: Sim-host bounds are package choices, not upstream numbers.  ``QuadrotorPlusHoverEnv`` defines ``reset_model``
#: (quadrotor_plus_hover.py:214-225) and neither it nor ``UAVBaseEnv`` (base_env.py:50) defines ``reset``: the
#: method is Gym 0.23.1's
#: ``MujocoEnv.reset(*, seed=None, return_info=False, options=None)``
#: (gym 0.23.1 gym/envs/mujoco/mujoco_env.py:106-120), whose ``seed`` and ``options`` are the SDK's permitted reset
#: keywords (MHS/sdk/src/mhs/bridge/sim_host.py:242-246).  ``start_timeout_s``
#: leaves room for the one-time mujoco-py cymj compile on the world lane (the host imports the package before it can
#: construct the environment); the other bounds are package choices for a MuJoCo construction, reset and close.  The
#: stop and read-back are the SDK host's built-in halt: the upstream class has no pause (Gym 0.23.1's
#: ``MujocoEnv.close`` only drops a viewer, gym 0.23.1 gym/envs/mujoco/mujoco_env.py:181-185, and the host refuses to
#: advance the simulation), so this is not an upstream function
#: (MHS/sdk/docs/sim-host.md:26-42,124-140).
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": ["seed", "options"],
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [],
}


class GymMultirotorQuadrotorPlus(GymnasiumDriver):
    device_id = "quadrotor-plus-hover"
    env_id = "QuadrotorPlusHoverEnv-v0"
    #: The id is created only by the module-level register(...) call in the package __init__
    #: (gym_multirotor/__init__.py:1-12).  The sim factory imports that module before it constructs the class.
    env_module = "gym_multirotor"
    native = "gym_multirotor.envs.mujoco.quadrotor_plus_hover:QuadrotorPlusHoverEnv"
    backends = {"fake": ".fake:FakeQuadrotorPlusEnv", "sim": ".host:make_env"}
    #: The sim host profile.  ``reset_kwargs`` is the Gym 0.23.1 reset signature
    #: (gym 0.23.1 gym/envs/mujoco/mujoco_env.py:106-120) and the SDK's permitted set
    #: (MHS/sdk/src/mhs/bridge/sim_host.py:242-246); the bounds are package choices, with start_timeout_s raised for
    #: the mujoco-py cymj compile on linux/amd64.  The fake backend has no process profile and keeps its in-process
    #: software latch.
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 1500.0, "step_timeout_s": 60.0, "reset_timeout_s": 300.0,
                "close_timeout_s": 120.0, "stop_timeout_s": 5.0, "settle_timeout_s": 60.0},
    }
    action_space_ref = f"{MODEL_XML}:73-76"
    display_name = "gym_multirotor QuadrotorPlusHoverEnv-v0 (MuJoCo quadrotor)"
    vendor, model = "adipandas", "QuadrotorPlusHoverEnv-v0"
    tags = ["quadrotor", "uav", "mujoco", "hover", "reinforcement-learning", "simulation", "gym"]
    facts = [
        Fact("QuadrotorPlusHoverEnv-v0 is registered with frame_skip=5, env_bounding_box=1.2 and randomize_reset=True",
             source="upstream_code", ref=f"{REGISTRATION}:8-12"),
        Fact("Importing gym_multirotor runs the module-level register(...) call that creates "
             "QuadrotorPlusHoverEnv-v0 and also imports the envs subpackage", source="upstream_code",
             ref=f"{REGISTRATION}:1-12"),
        Fact("The QuadrotorPlusHoverEnv constructor defaults are xml_name quadrotor_plus.xml, frame_skip 5, "
             "env_bounding_box 1.2 and randomize_reset False", source="upstream_code",
             ref=f"{QUADROTOR_PLUS}:17-18"),
        Fact("UAVBaseEnv subclasses Gym's MujocoEnv (base_env.py:46-50). QuadrotorPlusHoverEnv implements a "
             "four-element step return (quadrotor_plus_hover.py:44-85) and supplies reset_model "
             "(quadrotor_plus_hover.py:214-225)", source="upstream_code", ref=f"{BASE_ENV}:46-50"),
        Fact("The environment resolves assets/<xml_name> relative to its own module and forms its absolute path "
             "(base_env.py:113), then passes that path and frame_skip to MujocoEnv.__init__ (base_env.py:241)",
             source="upstream_code", ref=f"{BASE_ENV}:241"),
        Fact("step calls self.sim.forward() and _get_obs reads self.sim.data (quadrotor_plus_hover.py:63-64,95-96,"
             "110,114)", source="upstream_code",
             ref=f"{QUADROTOR_PLUS}:63-64"),
        Fact("_get_obs copies self.sim.data.qpos and self.sim.data.qvel (quadrotor_plus_hover.py:95-96) and reads "
             "both the linear and angular root joint velocities with self.sim.data.get_joint_qvel('root') "
             "(quadrotor_plus_hover.py:110,114)", source="upstream_code", ref=f"{QUADROTOR_PLUS}:95-96"),
        Fact("The policy action range is -1.0 to 1.0 and the safe policy range is -0.8 to 0.8",
             source="upstream_code", ref=f"{BASE_ENV}:197-203"),
        Fact("step clips the action to the policy range and maps it to motor inputs hover_force + action * 2.0 / "
             "(policy_range[1] - policy_range[0])", source="upstream_code", ref=f"{QUADROTOR_PLUS}:40-41"),
        Fact("step updates the time counter and clips the action to the policy range before the motor input is "
             "computed", source="upstream_code", ref=f"{QUADROTOR_PLUS}:59-61"),
        Fact("hover_force is mass * gravity_mag * 0.25", source="upstream_code", ref=f"{QUADROTOR_PLUS}:28"),
        Fact("The observation is an 18-value vector: the position error (3), the flattened 3x3 rotation matrix, "
             "linear velocity (3) and angular velocity (3), concatenated in that order", source="upstream_code",
             ref=f"{QUADROTOR_PLUS}:87-116"),
        Fact("The reward sums a position term (position error norm times -position_reward_constant), an orientation "
             "term, linear and angular velocity terms, an action term, the alive bonus, the goal bonus, the bound "
             "penalty and a velocity-towards-goal term, all times reward_scaling_coefficient", source="upstream_code",
             ref=f"{QUADROTOR_PLUS}:132-153"),
        Fact("The reward constants default to bonus_to_reach_goal 15.0, max_reward_for_velocity_towards_goal 2.0, "
             "position 5.0, orientation 0.02, linear velocity 0.01, angular velocity 0.001, action 0.0025, "
             "reward_for_staying_alive 5.0 and reward_scaling_coefficient 1.0", source="upstream_code",
             ref=f"{BASE_ENV}:103-111"),
        Fact("defaults are error_tolerance 0.05 and max_time_steps 1000", source="upstream_code",
             ref=f"{BASE_ENV}:92-93"),
        Fact("done is True when the observation is not finite, the position error norm is not below "
             "env_bounding_box_norm, or _time is not below max_time_steps", source="upstream_code",
             ref=f"{BASE_ENV}:493-505"),
        Fact("env_bounding_box defaults to 1.2 and is the per-axis initial position error bound", source="upstream_code",
             ref=f"{BASE_ENV}:99"),
        Fact("The desired hover position is [0, 0, 3.0]", source="upstream_code", ref=f"{BASE_ENV}:234"),
        Fact("With randomize=False the reset starts at the desired position with zero velocity; with "
             "randomize=True it draws a position offset within env_bounding_box - 0.2 of the desired position and "
             "velocities within init_max_vel and init_max_angular_vel", source="upstream_code",
             ref=f"{QUADROTOR_PLUS}:183-210"),
        Fact("reset_model sets _time to 0, calls initialize_robot(randomize=self.randomize_reset), set_state and "
             "_get_obs", source="upstream_code", ref=f"{QUADROTOR_PLUS}:214-224"),
        Fact("initialize_robot draws the attitude and position from self.np_random but the linear and angular "
             "velocity directions from utils.sample_unit3d()",
             source="upstream_code", ref=f"{QUADROTOR_PLUS}:194-206"),
        Fact("sample_unit3d draws phi and costheta from numpy's global np.random.uniform, not from the "
             "environment's generator", source="upstream_code", ref=f"{SAMPLING}:30-31"),
        Fact("The model timestep is 0.01 s and gravity is -9.81 in z", source="upstream_code", ref=f"{MODEL_XML}:8"),
        Fact("The four motors are ctrl-limited to the range 0 to 1", source="upstream_code",
             ref=f"{MODEL_XML}:73-76"),
        Fact("The README names QuadrotorPlusHoverEnv-v0, TiltrotorPlus8DofHoverEnv-v0 and QuadrotorXHoverEnv-v0 as "
             "the available environments", source="vendor_doc", ref=f"{README}:35-37"),
        Fact("The README's install is pip install -e .", source="vendor_doc", ref=f"{README}:27"),
        Fact("setup.py packages only the top-level gym_multirotor package, so the envs and utils subpackages and "
             "the XML assets are absent from a normal install", source="upstream_code", ref=f"{SETUP}:23"),
        Fact("requirements.txt pins gym==0.21.0 and mujoco_py==2.1.2.14", source="upstream_code",
             ref=f"{REQUIREMENTS}:4-5"),
        Fact("The README points at the mujoco-py install instructions and names mujoco_py==2.1.2.14",
             source="vendor_doc", ref=f"{README}:11-15"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fidelity contract of the fake backend as deployed (spec 05-fidelity section 2).  The fake integrates no
    #: upstream dynamics, so it is F0; the real MuJoCo environment is F1 and is published in
    #: ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "analytic damped point-mass (gym_multirotor fake)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) reseeds the fake's random.Random and its dynamics are deterministic, so the fake "
                     "repeats a trajectory for the same seed and actions; the real environment's seed is only "
                     "partial (see fidelity_by_backend['sim'])",
        },
        "timestep_ms": 50.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake backend is a pure Python stand-in: it re-implements the 18-value observation, the reward "
            "terms and the episode-end predicate; for the action it clips the four inputs to the policy range and "
            "uses their mean minus a hover command as a toy thrust (fake.py:141-148), not the upstream per-motor "
            "mapping (quadrotor_plus_hover.py:30-42). It integrates no rigid-body, contact, thrust-vectoring or "
            "rotor dynamics (F0) and keeps the rotation matrix at the identity",
            "the fake's action space is a four-element Box 0 to 1 taken from the model's actuator ctrlrange "
            "(quadrotor_plus.xml:73-76); the real environment's Box has the same ctrlrange, while its step clips "
            "the action to its -1..1 policy range first (quadrotor_plus_hover.py:40-41,59-61), so the published "
            "space does not cover every policy-range action",
            "initial states use Python's random.Random, while the real environment draws attitude and position "
            "from self.np_random and both initial velocity directions from numpy's global np.random.uniform "
            "(quadrotor_plus_hover.py:194-206, rand_sampling.py:30-31), so a seed gives different trajectories on "
            "the two",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by 50 ms (0.01 s model timestep "
            "times the registered frame_skip 5) only",
            "no rendering, no viewer and no mujoco_py: the fake returns plain Python floats where the real "
            "environment returns a numpy array",
            "snapshot and restore are not offered: the fake exposes no get_state or set_state",
            "no physical device is modelled and the model was never validated against one",
            "the fake is not hosted in the isolated simulator process: its e-stop is the runtime software latch "
            "(native null), while the sim backend's stop is the SDK host's built-in halt",
        ],
    }
    #: The fidelity contract of the real MuJoCo environment the sim backend opens (spec 05-fidelity section 2.1,
    #: FID-002).  F1: rigid-body dynamics with contacts.  The recorded deployment ships Python 3.10, MuJoCo 2.1.0
    #: through mujoco-py 2.1.2.14 and gym 0.23.1 (sim.lock.json:30-39,41-56), with the MuJoCo 2.1.0 Linux x86_64
    #: asset and its loader variables (sim.lock.json:68-79).  The clone supplies the calls: it builds gym's
    #: MujocoEnv at base_env.py:46,50,241 and steps it at quadrotor_plus_hover.py:63-64,95-96,110,114.  mujoco-py's
    #: builder links the mujoco_py.cymj extension against mujoco210 from the MuJoCo bin directory
    #: (mujoco-py/mujoco_py/builder.py:208-217).
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco 2.1.0 (mujoco-py 2.1.2.14, gym 0.23.1 MujocoEnv)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "The bridge queues the seed for reset and echoes the applied value "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:3385-3394,3670-3673,3776-3802). In the registered "
                         "configuration disorient=True, sample_SO3=False and observation_noise_std=0 "
                         "(gym_multirotor/__init__.py:8-12; quadrotor_plus_hover.py:17-18; base_env.py:89-102). "
                         "Attitude and position use self.np_random, while both velocity directions use global "
                         "np.random.uniform (quadrotor_plus_hover.py:188-206; utils/rand_sampling.py:20-36). The "
                         "alternate SciPy SO(3) draw and the optional step noise are inactive "
                         "(quadrotor_plus_hover.py:82-85,188-195; utils/rand_sampling.py:8-17), so the active step "
                         "path has no explicit Python random draw. An equal reset seed does not guarantee an equal "
                         "reset state or replay.",
            },
            "timestep_ms": 50.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            #: ``full`` is an episode and physics-state reset: Gym 0.23.1's ``MujocoEnv.reset`` calls ``sim.reset()``
            #: (gym 0.23.1 gym/envs/mujoco/mujoco_env.py:106-120), which clears the simulator data in mujoco-py
            #: (mjsim.pyx:91-99), and the clone's ``reset_model`` resets ``_time`` and rebuilds pose, velocity and
            #: observation (quadrotor_plus_hover.py:214-225).  The seed gap above remains.
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "rigid-body dynamics with contacts only: the MJCF model integrates a free rigid body and configures "
                "floor contact and geom friction (quadrotor_plus.xml:6-12,23-38,42-63) with four fixed-site motors "
                "(quadrotor_plus.xml:72-78), stepped by the clone's do_simulation and sim.forward() "
                "(quadrotor_plus_hover.py:59-64). It has no separate thrust-vectoring joints, rotor-speed dynamics "
                "or sensor model; the observation comes from simulator state (quadrotor_plus_hover.py:95-116), with "
                "the optional observation noise disabled in this registration (quadrotor_plus_hover.py:69-85; "
                "base_env.py:95-97).",
                "the published action space is the model's actuator_ctrlrange Box 0..1 (quadrotor_plus.xml:73-76), "
                "built by the inherited Gym 0.23.1 MujocoEnv._set_action_space from that ctrlrange "
                "(gym 0.23.1 gym/envs/mujoco/mujoco_env.py:76-80), while the clone's policy range is -1..1 "
                "(base_env.py:197-203) and step clips to it before mapping hover_force + action "
                "(quadrotor_plus_hover.py:40-41,59-61); the published limits do not cover every action the step "
                "would accept.",
                "the seed is partial: the bridge queues a reset seed and echoes the applied value "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:3385-3394,3670-3673,3776-3802). Attitude and position use "
                "self.np_random; both initial velocity directions use numpy's global np.random.uniform "
                "(quadrotor_plus_hover.py:188-206; utils/rand_sampling.py:20-36), so reset(seed) does "
                "not guarantee an equal reset state or replay.",
                "The recorded deployment uses Python 3.10 on linux/amd64 under emulation with the MuJoCo 2.1.0 "
                "Linux x86_64 asset. It runs headless, with the recorded system packages, constraints, resolved "
                "dependencies, writable environment and loader variables (sim.lock.json:5-79,98; the record has no "
                "display key or Xvfb note, which resolves to no virtual display under "
                "MHS/sdk/src/mhs/sim_lock.py:231-236,256-259). The dependency route follows clone setup.py:18-23 "
                "and requirements.txt:1-5; mujoco-py's Linux builder imports Cython.Distutils.old_build_ext "
                "(builder.py:19); discover_mujoco() reads MUJOCO_PY_MUJOCO_PATH (mujoco_py/utils.py:61-80) and the "
                "Linux builder requires the MuJoCo bin directory to be in LD_LIBRARY_PATH already "
                "(builder.py:70-79,116-124; sim.lock.json:77-79). The builder includes "
                "NumPy headers (builder.py:208-217), builds the generated extension (builder.py:242-256) and "
                "links the headless CPU build (builder.py:267-275). numpy<2 is a deployment compatibility "
                "constraint.",
                "The binding exposes no snapshot or restore operation because it declares no checkpoint profile "
                "(driver.py:76-82,98-101; MHS/sdk/src/mhs/bridge/gymnasium.py:2326-2334). The clone's reset_model "
                "calls set_state (quadrotor_plus_hover.py:221-224) and mujoco-py's MjSim exposes get_state "
                "(mjsim.pyx:247-257), but the package configures no json_state_v1 checkpoint profile, so the "
                "bridge publishes snapshot_restore false.",
                "no wall-clock pacing: realtime_factor 0, one tick is the model timestep 0.01 s "
                "(quadrotor_plus.xml:8) times the registered frame_skip 5 (gym_multirotor/__init__.py:11)",
                "The binding exposes no viewer or render capability. The observation is an 18-value state vector "
                "with no camera frame (quadrotor_plus_hover.py:95-116; host.py:25-31; "
                "MHS/sdk/src/mhs/bridge/gymnasium.py:3142-3151); the step also returns native diagnostics in info "
                "(quadrotor_plus_hover.py:75-85), so 'only' applies to the observation field, not to the whole "
                "step result.",
                "the sim backend runs in the SDK isolated simulator host; the e-stop is that host's built-in halt "
                "(the host refuses to advance the simulation), not an upstream function, and the simulated state "
                "stays readable. The host also contains mujoco-py's one-time cymj compile and the environment "
                "construction",
                "The model represents a generic plus-configuration quadrotor (README.md:33-37; "
                "quadrotor_plus.xml:1-8,23-76). The binding claims no validation against a named physical unit.",
            ],
        },
    }
