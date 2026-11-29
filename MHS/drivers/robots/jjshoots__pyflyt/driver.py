"""OpenMHS driver for gh.jjshoots/pyflyt: the PyFlyt/QuadX-Hover-v4 simulator.

The card names a Gymnasium family driver.  A ``GymnasiumDriver`` is configuration only: ``env_id`` selects the
registered environment and the bridge derives the contract from the environment's spaces.  For
``PyFlyt/QuadX-Hover-v4`` the default action space is a four-element ``Box`` (angular-rate setpoints and thrust)
and the default observation space is a 21-element ``Box`` (angular velocity, quaternion, linear velocity, linear
position, previous action and four motor throttles).  The device is simulated (R0): there is no hardware backend, no
physical e-stop path and no operator-required limit.

The ``fake`` backend is this package's own pure Python stand-in (``fake.py``), so the local gate can run without
importing PyFlyt.  A backend name that ``backends`` does not list (``sim``) is served by ``gymnasium.make(env_id)``
(``GymnasiumDriver.open_native``) after the bridge imports ``env_module``.  ``PyFlyt.gym_envs`` registers
``PyFlyt/QuadX-Hover-v4`` at import (``PyFlyt/gym_envs/__init__.py:8-11``); ``pyproject.toml`` declares no
``gymnasium.envs`` entry point, so the id is absent until that import.  The upstream tests do the same import before
``gym.make`` (``tests/test_gym_envs.py:12``).  That path needs the upstream package and was not run here.  This
package is model-authored and unreviewed; it is checked on the fake backend only.

The class-level ``fidelity`` is the FAKE backend's contract: ``fake.py`` is a pure Python kinematic stand-in and
never calls PyFlyt or PyBullet, so its level is F0.  ``fidelity_by_backend["sim"]`` is the REAL upstream
simulator's contract: ``QuadXHoverEnv`` builds a PyBullet ``Aviary`` and advances it with ``stepSimulation``, so
its level is F1.  The comments of those two mappings cite every value to a line of the clone at the pinned commit
9095d41f6fc5f07fe711346b747b4f7fd475b424; the SDK bridge is cited where the state hash is bridge-owned, and
the upstream defaults and step arithmetic are also cited in ``facts``.
"""

from mhs.driver import Fact, GymnasiumDriver

HOVER = "PyFlyt/gym_envs/quadx_envs/quadx_hover_env.py"
BASE = "PyFlyt/gym_envs/quadx_envs/quadx_base_env.py"
AVIARY = "PyFlyt/core/aviary.py"


class QuadXHover(GymnasiumDriver):
    device_id = "quadx-hover"
    env_id = "PyFlyt/QuadX-Hover-v4"
    env_module = "PyFlyt.gym_envs"    # importing it runs register(...) at PyFlyt/gym_envs/__init__.py:8-11
    native = "PyFlyt.gym_envs.quadx_envs.quadx_hover_env:QuadXHoverEnv"
    backends = {"fake": ".fake:FakeQuadXHoverEnv"}
    display_name = "PyFlyt QuadX Hover (Gymnasium environment)"
    vendor, model = "jjshoots", "PyFlyt/QuadX-Hover-v4"
    tags = ["pyflyt", "quadx", "uav", "quadrotor", "hover", "gymnasium", "simulation"]
    facts = [
        Fact("PyFlyt/QuadX-Hover-v4 is registered with entry point "
             "PyFlyt.gym_envs.quadx_envs.quadx_hover_env:QuadXHoverEnv", source="upstream_code",
             ref="PyFlyt/gym_envs/__init__.py:8-11"),
        Fact("The PyFlyt.gym_envs module body calls register for PyFlyt/QuadX-Hover-v4 when the module is imported, "
             "so the id exists only after that import", source="upstream_code",
             ref="PyFlyt/gym_envs/__init__.py:3-11"),
        Fact("The hover action is [vp, vq, vr, T]: angular velocity setpoints and thrust", source="upstream_code",
             ref=f"{HOVER}:15"),
        Fact("The flight-mode-0 action space is a four-element Box with low [-pi, -pi, -pi, 0.0] and high "
             "[pi, pi, pi, 0.8]", source="upstream_code", ref=f"{BASE}:80-103"),
        Fact("The quaternion attitude space has 13 elements and the combined observation space has "
             "13 + 4 + 4 = 21 elements", source="upstream_code", ref=f"{BASE}:62-115"),
        Fact("The hover observation concatenates body angular velocity (3), quaternion orientation (4), body linear "
             "velocity (3), ground linear position (3), the previous action (4) and the auxiliary state",
             source="upstream_code", ref=f"{HOVER}:96-115"),
        Fact("The Aviary state is body angular velocity, ground angular position, body linear velocity and ground "
             "linear position", source="upstream_code", ref=f"{AVIARY}:335-351"),
        Fact("The QuadX auxiliary state is the throttle of each motor", source="upstream_code",
             ref="PyFlyt/core/drones/quadx.py:536"),
        Fact("Motors.get_states returns the throttle level of each motor", source="upstream_code",
             ref="PyFlyt/core/abstractions/motors.py:97-104"),
        Fact("The hover environment defaults to flight_mode 0, flight_dome_size 3.0, max_duration_seconds 10.0, "
             "quaternion angle_representation and agent_hz 40", source="upstream_code", ref=f"{HOVER}:30-40"),
        Fact("max_steps is int(agent_hz * max_duration_seconds) and env_step_ratio is int(120 / agent_hz)",
             source="upstream_code", ref=f"{BASE}:117-123"),
        Fact("The episode truncates when step_count exceeds max_steps", source="upstream_code", ref=f"{BASE}:255-259"),
        Fact("The episode terminates with reward -100.0 when the drone touches the floor or leaves the flight dome",
             source="upstream_code", ref=f"{BASE}:261-271"),
        Fact("Each step starts with reward -0.1; the dense hover reward adds 1.0 and subtracts the distance to "
             "[0, 0, 1], the roll-pitch angle and 0.01 times the square of the yaw rate", source="upstream_code",
             ref=f"{HOVER}:117-138"),
        Fact("The base step sets reward to -0.1 before running the controllers", source="upstream_code",
             ref=f"{BASE}:283-300"),
        Fact("reset passes the seed to gymnasium.Env.reset and stabilises the Aviary for 10 steps",
             source="upstream_code", ref=f"{BASE}:152-216"),
        Fact("Aviary physics_hz defaults to 240 and physics_period is 1/physics_hz", source="upstream_code",
             ref=f"{AVIARY}:156-164"),
        Fact("Aviary.step advances updates_per_step = physics_hz / min(control_hz) physics steps",
             source="upstream_code", ref=f"{AVIARY}:287-290"),
        Fact("The QuadX control loop defaults to control_hz 120", source="upstream_code",
             ref="PyFlyt/core/drones/quadx.py:22-28"),
        Fact("The observation space is a Box with -inf/inf bounds and dtype float64", source="upstream_code",
             ref=f"{BASE}:73-115"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's contract (spec 05-fidelity section 2.3, F0; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  ``fake.py`` integrates positions and attitudes directly and never calls PyFlyt or PyBullet.  The
    #: REAL simulator's complete contract is ``fidelity_by_backend["sim"]`` below and does not inherit this engine,
    #: determinism note or these gaps.
    fidelity = {
        # Not the upstream engine: the real step is PyBullet (PyFlyt/core/aviary.py:47 and :516).
        "engine": "analytic:FakeQuadXHoverEnv (pure Python kinematic stand-in; PyFlyt and PyBullet not called)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset records reset(seed) (fake.py:115-120) and cap.world.seed.v1 stores the "
                     "seed for the next reset, but its kinematics use no RNG: the same seed and actions repeat a "
                     "fixed trajectory, and the seed does not select a different start state. The upstream "
                     "simulator's own seeded contract is separate (fidelity_by_backend['sim'])",
        },
        # fake.py:87-88 copies this step duration from the upstream defaults: agent_hz 40, env_step_ratio 3,
        # updates_per_step 2 and physics_hz 240 give 3 * 2 / 240 s = 0.025 s.
        "timestep_ms": 25.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake integrates positions and attitudes directly (fake.py:122-175); it "
            "never calls PyFlyt or PyBullet and models no rigid-body forces, contacts, drag, motor thrust curve, "
            "wind, sensor or camera. The real simulator is a PyBullet quadrotor (aviary.py:47 and :516)",
            "the four auxiliary observation values are the commanded throttle repeated (fake.py:147), not the "
            "upstream motor states computed by the first-order motor model (motors.py:130-138)",
            "the fake does not reproduce the upstream np_random stream, the ten Aviary stabilisation steps "
            "(quadx_base_env.py:212-216) or the PyBullet observation values; it was never compared with a PyFlyt "
            "run",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by the declared timestep only",
            "snapshot and restore are not offered: the fake's served methods are reset, step and close "
            "(fake.py:115-178), like the upstream environment, which exposes no get_state or set_state",
        ],
    }
    #: The REAL simulator's complete contract (spec 05-fidelity section 2.3, F1).  The sim backend is the family
    #: default: ``gymnasium.make("PyFlyt/QuadX-Hover-v4")`` builds ``QuadXHoverEnv`` after ``PyFlyt.gym_envs``
    #: registers it (PyFlyt/gym_envs/__init__.py:8-11).  Every value below cites the pinned upstream line that states
    #: it (and the SDK bridge where the state hash is bridge-owned); where the clone states nothing, the gaps say so
    #: rather than invent a value.
    fidelity_by_backend = {
        "sim": {
            # Engine: Aviary inherits bullet_client.BulletClient (PyFlyt/core/aviary.py:47) and a step advances
            # PyBullet with stepSimulation (PyFlyt/core/aviary.py:516).
            "engine": "pybullet:PyFlyt.Aviary(QuadX)",
            # F1: PyBullet integrates the quadrotor body with gravity and floor contacts, which terminate the
            # episode (quadx_base_env.py:261-271); contacts are collected in aviary.py:522-525.  The first-order
            # motor model and motor noise drawn from the reset-seeded generator (motors.py:130-138) are modelled,
            # but there is no sensor model and no camera by default (quadx_base_env.py:182-186; quadx.py:200-212),
            # so F2 is not claimed.
            "fidelity_level": "F1",
            "determinism": {
                # reset(seed) calls gymnasium.Env.reset(seed=seed) (quadx_base_env.py:159), which seeds
                # self.np_random; begin_reset passes that Generator to Aviary (quadx_base_env.py:189-197), and
                # Aviary keeps it when no seed is given (aviary.py:107-117).  Motor noise draws from it
                # (motors.py:133-138).  The reset signature accepts seed (quadx_base_env.py:137-139;
                # quadx_hover_env.py:70-83), and cap.world.seed.v1 stores a seed for the next reset, so
                # seed_control is parameter.  The kind is none: no determinism guarantee is claimed, because the
                # clone never calls setPhysicsEngineParameter, so PyBullet's deterministic-overlap and solver
                # options are unset; the Gymnasium bridge state hash includes the episode and tick counters
                # (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1395 and :1862).
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset(seed) calls gymnasium.Env.reset(seed=seed) (quadx_base_env.py:159) and passes the "
                         "resulting np_random Generator to Aviary (quadx_base_env.py:189-197); Aviary keeps that "
                         "generator when it is given one (aviary.py:107-117), and the motor model draws its noise "
                         "from it (motors.py:133-138). cap.world.seed.v1 stores the seed for the next reset, so "
                         "seed_control is parameter. The kind is none: no determinism guarantee is claimed, "
                         "because the clone never calls setPhysicsEngineParameter (searched PyFlyt/core and "
                         "PyFlyt/gym_envs), so PyBullet's deterministic-overlap and solver options are unset; "
                         "the Gymnasium bridge state hash "
                         "includes the episode and tick counters "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1395 and :1862), and no same-seed trajectory "
                         "comparison was run",
            },
            # The physics timestep is 1000/240 ms = 4.1667 ms (FID-015): Aviary defaults to physics_hz 240
            # (aviary.py:79) and sets physics_period = 1/physics_hz (aviary.py:161-164); the upstream documentation
            # states PyFlyt steps physics at 240 Hz, the default for a PyBullet environment
            # (docs/_sources/documentation/core/aviary.md.txt:153).  One environment step: agent_hz 40
            # (quadx_hover_env.py:30-40) gives env_step_ratio = int(120/agent_hz) = 3 (quadx_base_env.py:122-123);
            # Aviary.step runs updates_per_step = int(physics_hz / min(control_hz)) = 240/120 = 2 physics steps
            # (aviary.py:287-290, :510-516; quadx.py:27-28).  3 * 2 / 240 s = 0.025 s is the control period of one
            # environment step, not the timestep; one bridge tick is one environment step.
            "timestep_ms": 1000.0 / 240.0,
            # Aviary.step sleeps only in its render branch (aviary.py:482-490), and the hover environment's
            # render_mode defaults to None (quadx_hover_env.py:38), so the served simulator is not wall-clock paced.
            "realtime_factor": 0,
            # Only step and reset advance the simulation (quadx_base_env.py:273-305; quadx_hover_env.py:70-83);
            # there is no background clock.
            "clock": "lockstep",
            # reset disconnects the previous Aviary, clears the episode counters and builds a new Aviary
            # (quadx_base_env.py:159-197), then runs ten settling steps (quadx_base_env.py:202-216);
            # QuadXHoverEnv.reset calls both halves (quadx_hover_env.py:70-83).
            "reset": "full",
            # The served methods are reset, step and close (quadx_hover_env.py:70-83; quadx_base_env.py:131-135 and
            # :273); the environment exposes no get_state/set_state.
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics with contacts, not F2: Aviary is a PyBullet BulletClient (aviary.py:47) and "
                "a step calls stepSimulation (aviary.py:516); floor contacts are collected (aviary.py:522-525) and "
                "terminate the episode (quadx_base_env.py:261-271). The clone sets no contact friction, restitution, "
                "contact stiffness or solver parameters (the cf2x URDF has collision geometry at "
                "PyFlyt/models/vehicles/cf2x/cf2x.urdf:31-36 but no surface parameters), so contact response is the "
                "PyBullet default; the motor is a first-order throttle lag with Gaussian noise (motors.py:130-138) "
                "and has no voltage, current or propeller-efficiency model; there is no sensor model and the camera "
                "is built only when use_camera is true (quadx.py:200-212; quadx_base_env.py:182-186), so F2 is not "
                "claimed",
                "the observation is the simulator's ground-truth state (quadx_hover_env.py:96-115), not a sensor "
                "model; the served begin_reset passes no wind_type, so Aviary's default None means no wind field "
                "(quadx_base_env.py:189-197; aviary.py:265-269)",
                "timestep_ms is the 1000/240 ms PyBullet physics step (about 4.1667 ms): Aviary defaults to "
                "physics_hz 240 (aviary.py:79) and sets physics_period = 1/physics_hz (aviary.py:161-164), and the "
                "upstream documentation states PyFlyt steps physics at 240 Hz, the PyBullet default "
                "(docs/_sources/documentation/core/aviary.md.txt:153). Aviary.step runs updates_per_step = "
                "int(240/120) = 2 stepSimulation calls (aviary.py:287-290, :510-516; quadx.py:27-28), and "
                "QuadXHoverEnv.step runs env_step_ratio = int(120/40) = 3 Aviary steps (quadx_base_env.py:122-123, "
                ":290-296), so one bridge tick (one environment step) is 3 * 2 / 240 s = 25 ms; the 25 ms control "
                "period is not the timestep",
                "no wall-clock pacing: Aviary.step sleeps only in its render branch (aviary.py:482-490) and the "
                "served render_mode is None (quadx_hover_env.py:38); realtime_factor is 0",
                "reset is full: begin_reset disconnects the previous Aviary, clears the episode counters and "
                "constructs a new Aviary (quadx_base_env.py:159-197), and end_reset runs ten settling steps "
                "(quadx_base_env.py:202-216)",
                "snapshot and restore are not offered: the served methods are reset, step and close "
                "(quadx_hover_env.py:70-83; quadx_base_env.py:131-135 and :273) and the environment exposes no "
                "get_state/set_state",
                "no determinism claim and no stated wall-clock duration for a step or reset: the reset seed reaches "
                "gymnasium's np_random and the motor noise (quadx_base_env.py:159,189-197; aviary.py:107-117; "
                "motors.py:133-138), but the clone never calls setPhysicsEngineParameter (searched PyFlyt/core and "
                "PyFlyt/gym_envs), so PyBullet's deterministic-overlap and solver options are unset; the Gymnasium "
                "bridge state hash includes the episode and tick counters "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1395 and :1862), and no same-seed trajectory was run or "
                "compared. The clone states no wall-clock duration for a step or reset",
                "the environment is a PyBullet quadrotor model, not a physical vehicle: no physical device was "
                "compared, so F3 is not claimed",
                "the fake backend is a separate F0 kinematic stand-in (analytic:FakeQuadXHoverEnv) and was not "
                "compared with this simulator",
            ],
        },
    }
