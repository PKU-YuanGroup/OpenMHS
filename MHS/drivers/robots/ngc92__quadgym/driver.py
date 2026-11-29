"""OpenMHS driver for gh.ngc92/quadgym: the QuadrotorStabilizeAttitude-MotorCommands-v0 environment.

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
contract from the environment object.  ``cap.world.step.v1`` takes ``{ticks, action}`` with ``action.values`` the four
motor commands bounded by the base class's ``Box(0, 1, (4,))``, ``cap.world.reset.v1`` takes ``{seed, options}`` and
``cap.world.seed.v1`` ``{seed}``.  The device is simulated (R0): there is no hardware backend, no e-stop path to a
machine and no operator-required limit.

The fake check does not import the upstream package (it needs the legacy ``gym`` package and numpy, ``setup.py:5``),
so the ``fake`` backend is the package's own pure Python implementation of the rotational dynamics (fake.py) and
ignores ``env_module``.  A backend name that ``backends`` does not list (``sim``) is served by ``make(env_id)`` after
the bridge imports ``env_module``.  Importing ``gym_quadrotor`` runs ``register(...)`` for this id
(``gym_quadrotor/__init__.py:5``, ``:19-23``) in the legacy ``gym`` registry, and the bridge makes the id in whichever
registry holds it.  That path needs the upstream package and was not run here.

The class-level ``fidelity`` is the fake backend's contract (F0: a pure-Python stand-in, not the upstream step).
``fidelity_by_backend["sim"]`` is the real simulator's contract (F1: the clone's own fixed-step numpy integration
``gym_quadrotor.dynamics.simulate_quadrotor``).  Every value in both contracts cites a line of the clone at the
pinned commit (f7eb2fecaad5fcfbf2b8a5b9ef3062b809b64b99), or the SDK bridge for behavior the clone leaves to it;
this package is model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

ATTITUDE = "gym_quadrotor/envs/attitude_env.py"
BASE = "gym_quadrotor/envs/base.py"
DYNAMICS = "gym_quadrotor/dynamics/dynamics.py"
COORDINATES = "gym_quadrotor/dynamics/coordinates.py"
REWARD = "gym_quadrotor/envs/reward.py"
REGISTER = "gym_quadrotor/__init__.py"


class QuadrotorAttitude(GymnasiumDriver):
    device_id = "quadrotor-attitude"
    env_id = "QuadrotorStabilizeAttitude-MotorCommands-v0"
    #: Importing gym_quadrotor runs register(...) at gym_quadrotor/__init__.py:5 and :19-23.
    env_module = "gym_quadrotor"
    native = "gym_quadrotor.envs:CopterStabilizeAttitudeEnv"
    backends = {"fake": ".fake:FakeCopterStabilizeAttitudeEnv"}
    action_space_ref = f"{BASE}:18"
    display_name = "Quadgym QuadrotorStabilizeAttitude-MotorCommands-v0"
    vendor, model = "ngc92", "QuadrotorStabilizeAttitude-MotorCommands-v0"
    tags = ["quadrotor", "attitude-control", "flight-dynamics", "reinforcement-learning", "simulation", "gymnasium"]
    fidelity_level = "F0"
    facts = [
        Fact("The action space is Box(0, 1, (4,)): four motor commands between zero and one",
             source="upstream_code", ref=f"{BASE}:18"),
        Fact("The observation is [roll, pitch, wrapped yaw, roll rate, pitch rate, yaw rate] as a float array",
             source="upstream_code", ref=f"{ATTITUDE}:42-47"),
        Fact("The observation space is Box(0, 1, (6,)), which does not bound the state; the source carries a TODO "
             "to fix it", source="upstream_code", ref=f"{ATTITUDE}:8-12"),
        Fact("A step clips the action to [0, 1], sets each desired rotor speed to sqrt(action) times "
             "max_rotor_speed, integrates one 0.02 s step and returns the state, reward, done and info",
             source="upstream_code", ref=f"{BASE}:43-52"),
        Fact("The default maximum rotor speed is 500.0", source="upstream_code",
             ref="gym_quadrotor/dynamics/copter.py:19"),
        Fact("Rotor speeds approach the desired speed with gamma = 1 - 0.5**(dt / rotor_speed_half_time) and are "
             "clamped at zero", source="upstream_code", ref=f"{DYNAMICS}:86-90"),
        Fact("The default rotor_speed_half_time is 1/16 s", source="upstream_code",
             ref="gym_quadrotor/dynamics/copter.py:20"),
        Fact("The attitude reward is -angle_factor * angle_error - angvel_factor * sum(angular_velocity^2), with "
             "angle_error = pitch^2 + roll^2 + yaw^2", source="upstream_code", ref=f"{REWARD}:24-30"),
        Fact("The environment uses AttitudeReward(1.0, attitude_error_transform=np.sqrt), so the angle term is the "
             "square root of the squared angle error", source="upstream_code", ref=f"{ATTITUDE}:19"),
        Fact("The target band is 1 degree and the in-target bonus is 0.5", source="upstream_code",
             ref=f"{ATTITUDE}:16-17"),
        Fact("The bonus is added separately for roll, pitch and yaw when each absolute error is below the target",
             source="upstream_code", ref=f"{ATTITUDE}:34-39"),
        Fact("Roll and pitch are clipped at pi/4; when clipping happens the reward is reduced by the boundary "
             "penalty 1.0", source="upstream_code", ref=f"{ATTITUDE}:18-26"),
        Fact("A reset randomises roll and pitch within 20 degrees and the angular velocity within 2.0, sets yaw "
             "uniformly in [-0.3, 0.3], places the copter at altitude 1 and halves the yaw rate",
             source="upstream_code", ref=f"{ATTITUDE}:49-55"),
        Fact("The environment step never signals done: _step_copter always returns False", source="upstream_code",
             ref=f"{ATTITUDE}:29"),
        Fact("The environment id is registered with max_episode_steps=500, so gym.make wraps it in a 500-step "
             "TimeLimit", source="upstream_code", ref=f"{REGISTER}:19-23"),
        Fact("Importing gym_quadrotor runs that registration: line 5 imports register from gym.envs.registration "
             "and lines 19-23 register QuadrotorStabilizeAttitude-MotorCommands-v0, so gym.make finds the id only "
             "after the package is imported", source="upstream_code", ref=f"{REGISTER}:5-23"),
        Fact("The legacy seed() calls gym.utils.seeding.np_random and returns [seed]", source="upstream_code",
             ref=f"{BASE}:39-41"),
        Fact("Body angular velocity is mapped to Euler-angle rates through the 3x3 matrix of the roll and pitch "
             "angles", source="upstream_code", ref=f"{COORDINATES}:176-180"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fake backend's contract (spec 05-fidelity FID-002/FID-005).  The fake re-implements the equations in
    #: pure Python; it never calls the upstream step ``simulate_quadrotor`` (dynamics.py:76-100), so it is an F0
    #: stand-in (driver-authoring.md, "Fakes and backends").  ``timestep_ms`` 20.0 copies base.py:49; it is the
    #: upstream integration constant, not a claim that the fake runs the upstream code.
    fidelity = {
        "engine": "analytic:FakeCopterStabilizeAttitudeEnv (pure-Python reimplementation; not the upstream "
                  "simulate_quadrotor)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the bridge's reset seed, or a seed stored by cap.world.seed.v1 for the next reset, makes the "
                     "fake repeat a trajectory for the same actions: the fake seeds Python's random.Random and "
                     "draws its initial state from it. The upstream simulator seeds a numpy RandomState through "
                     "gym.utils.seeding.np_random (base.py:39-41) and draws its reset state from it "
                     "(attitude_env.py:49-55), so one seed gives different trajectories on the fake and the "
                     "simulator",
        },
        "timestep_ms": 20.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of the upstream's own dynamics step: the fake re-implements the rotational equations in pure "
            "Python and never calls gym_quadrotor.dynamics.simulate_quadrotor (dynamics.py:76-100); it is an F0 "
            "stand-in and its Euler integration can diverge from the upstream numpy step",
            "timestep_ms 20.0 copies the upstream integration constant (base.py:49) as the fake's fixed step; the "
            "fake does not integrate through the upstream step",
            "no contacts, collision, ground, aerodynamic or wind model: the upstream models none either "
            "(README.md:3-6), positions and linear velocity are fixed and absent from the fake's state "
            "(attitude_env.py:27), and there is no sensor or noise model",
            "the fake draws initial states with Python's random.Random; the upstream simulator uses a numpy "
            "RandomState from gym.utils.seeding.np_random (base.py:39-41), so one seed does not replay both",
            "the fake applies the registration's 500-step truncation directly (__init__.py:19-23); the upstream "
            "TimeLimit wrapper is not present when the fake object is served",
            "the observation space is the upstream Box(0, 1, (6,)), which does not bound the actual state (TODO at "
            "attitude_env.py:8); the fake copies it and observations are published as numbers, not checked "
            "against it",
            "the fake has no renderer; the upstream environment constructs an OpenGL renderer (base.py:20-26)",
            "no wall-clock pacing: realtime_factor 0 and clock lockstep, so only step calls advance simulated "
            "time by the 20 ms integration step; the upstream states no wall-clock rate",
            "snapshot and restore are not offered: the fake has reset and step and no get_state/set_state, and "
            "the package declares no checkpoint profile",
            "the fake was not compared with the upstream environment (gym and numpy are not installed where the "
            "gate runs), so trajectories can differ, and no physical device is modelled",
        ],
    }
    #: The real simulator's contract, selected by ``--backend sim``: an omitted ``backends["sim"]`` is the
    #: Gymnasium family's own ``gym.make(env_id)`` backend, and ``env_module`` registers the id
    #: (``__init__.py:5`` and ``:19-23``).  Each value cites the upstream line at the pinned commit, or the SDK
    #: bridge for behavior the clone leaves to it; the class-level ``fidelity`` above is the fake's and is not
    #: inherited into this complete entry.
    #:
    #: engine: the clone's custom numpy step ``simulate_quadrotor`` (dynamics.py:76-100), called with dt 0.02 at
    #: base.py:49; its fixed-step updates of position, velocity, angular velocity and attitude are lines 86-100.
    #: fidelity_level: F1, rigid-body rotational dynamics with a rotor-speed lag and no contacts
    #: (README.md:3-6); contact fidelity is a gap and F2 is not claimed because no sensor or noise model exists.
    #: determinism: ``seed()`` seeds a numpy RandomState through ``gym.utils.seeding.np_random`` (base.py:39-41)
    #: and reset draws roll, pitch, angular velocity and yaw from it (attitude_env.py:49-55); the bridge calls
    #: ``env.seed(seed)`` before the legacy reset when the native reset takes no seed
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:1805-1811) and ``cap.world.seed.v1`` stores the seed for the next
    #: reset (same file, :1427-1436), so seed_control is parameter.  The bridge's state hash also counts the
    #: episode and tick (same file, :1388-1397) and the episode increments on every reset, so identical state
    #: hashes from a reset endpoint are not established; determinism is declared none, not seeded.
    #: timestep_ms: one ``simulate_quadrotor(..., 0.02)`` per step call (base.py:49); the metadata's
    #: video.frames_per_second 50 (base.py:13-16) is the rendering rate, not the physics step.
    #: realtime_factor 0, clock lockstep: the step calls the integrator and returns without sleeping
    #: (base.py:43-52); no background clock advances the state.  reset full: reset replaces DynamicsState and
    #: draws a new initial state (base.py:66-71; attitude_env.py:49-55).  snapshot_restore false: the upstream
    #: has reset and step and no set_state, and the bridge serves snapshots only with an explicit
    #: checkpoint_by_backend profile (MHS/sdk/src/mhs/bridge/gymnasium.py:1013-1015), which this driver does not
    #: declare.
    fidelity_by_backend = {
        "sim": {
            "engine": "custom:gym_quadrotor.dynamics.simulate_quadrotor (numpy fixed-step integration)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "the upstream seed path is complete: seed(seed) reseeds a numpy RandomState through "
                         "gym.utils.seeding.np_random (base.py:39-41), the bridge calls env.seed(seed) before the "
                         "legacy reset when the native reset takes no seed "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1805-1811), and reset draws roll, pitch, the "
                         "angular velocity and the yaw from that state (attitude_env.py:49-55), so the native "
                         "observation trajectory repeats for one seed. cap.world.seed.v1 stores the seed for the "
                         "next reset (MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436), so seed_control is "
                         "parameter. The bridge's state hash counts the episode and tick "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397) and the episode increments on every "
                         "reset, so the same seed and actions on a reset endpoint do not reproduce the earlier "
                         "state hashes; determinism is declared none, not seeded. The fake backend uses Python's "
                         "random.Random and is a different contract",
            },
            "timestep_ms": 20.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "contact, collision, ground and external wind effects are not modelled: README.md:3-6 restricts "
                "the simulation to flight physics and says no environment (obstacles, wind) is considered; the "
                "step integrates only the rotor and rigid-body equations (dynamics.py:76-100), whose aerodynamics "
                "is limited to the quadratic rotor thrust and the linear translational and rotational drag of "
                "dynamics.py:23-28, :36-40 and :58-60, so contact fidelity is not claimed",
                "the linear position and velocity are integrated (dynamics.py:96-97) but immediately reset to "
                "(0, 0, 1) and zero by ensure_fixed_position (attitude_env.py:27; base.py:154-163); the served "
                "observation is angular only (attitude_env.py:42-47), so translational and contact dynamics are "
                "not observable",
                "the actuator model is the first-order rotor-speed lag (dynamics.py:86-90) with the CopterParams "
                "defaults (copter.py:8-20); there is no motor voltage/current, battery or blade-flapping model, "
                "and no sensor or noise model is present because _get_state returns the state directly "
                "(attitude_env.py:42-47), so F2 is not claimed; the aerodynamic model is limited to the rotor "
                "thrust and drag terms of dynamics.py:23-28, :36-40 and :58-60",
                "no physical device was compared or validated: the physical parameters are the upstream defaults "
                "(copter.py:8-20) and there is no F3 validation record",
                "the upstream states no clock mode or realtime factor: step calls simulate_quadrotor and returns "
                "without sleeping (base.py:43-52), and metadata's video.frames_per_second 50 (base.py:13-16) is "
                "a rendering rate, not wall-clock pacing; clock lockstep and realtime_factor 0 describe the served "
                "call pattern ('not paced'), not a measured rate",
                "snapshot and restore are not offered: the upstream exposes reset (base.py:66-71) and step "
                "(base.py:43-52) and no set_state method; the bridge serves protocol snapshots only with an "
                "explicit checkpoint_by_backend profile (MHS/sdk/src/mhs/bridge/gymnasium.py:1013-1015), and "
                "this driver declares none",
                "the observation space is Box(0, 1, (6,)) (attitude_env.py:12), which does not bound the actual "
                "state (TODO at attitude_env.py:8); observations are published as numbers, not checked against it",
                "the served environment is gym.make(env_id) with the registration's 500-step TimeLimit "
                "(__init__.py:19-23); the environment step itself never signals done (attitude_env.py:29), so the "
                "stop is the wrapper's, not the environment's. On the legacy gym four-tuple the bridge maps that "
                "wrapper done flag to terminated, not truncated "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1659-1665)",
                "determinism is declared none, not seeded: the upstream seed controls the numpy RandomState "
                "(base.py:39-41) and the native reset draws from it (attitude_env.py:49-55), but the bridge's "
                "state hash counts the episode and tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397) and "
                "the episode increments on every reset, so the same seed and actions from a reset endpoint are "
                "not established to reproduce the earlier state hashes; no replay test was run",
            ],
        },
    }
