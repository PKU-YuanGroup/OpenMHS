"""OpenMHS driver for gh.riiswa/planning-multi-robot-gym: the PlanningMultiRobot-v0 Gymnasium environment.

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the whole contract
from the environment's spaces.  The action space is a Dict of the two Box arrays ``vR`` and ``vL`` (one wheel-speed
value per robot, each bounded by the environment's ``max_velocity``), so ``cap.world.step.v1`` takes
``{ticks, action: {vR: [...], vL: [...]}}``.  ``cap.world.reset.v1`` takes ``{seed, options}`` and
``cap.world.seed.v1`` takes ``{seed}``.  The device is simulated (R0): there is no hardware backend, no hardware stop
and no operator-required limit.

The gate environment does not have gymnasium or pygame installed, and package code never imports the clone, so the
``fake`` backend is the package's own pure Python simulation (fake.py).  A backend name that ``backends`` does not
list (``sim``) is served by ``gymnasium.make(env_id)`` (GymnasiumDriver.open_native) after the bridge imports
``env_module``.  Importing ``planning_multi_robot_gym`` runs the module-level ``register`` call
(``planning_multi_robot_gym/__init__.py:5-8``); the upstream usage example imports the package before ``make``
(``README.md:24-27``).  The registration passes no kwargs, so the constructor defaults apply
(``planning_multi_robot_env.py:26-41``), including ``render_mode`` None.  That path needs the upstream environment
and was not run here; the fidelity gaps and RESULT.json notes say so.

The class-level ``fidelity`` is the contract of the FAKE backend, the pure-Python stand-in in fake.py: it re-implements
the kinematic step instead of running the upstream code, so its level is F0.  ``fidelity_by_backend["sim"]`` is the
real simulator's own contract, built by ``gymnasium.make(env_id)``: the upstream environment is also a kinematic
(analytic) model with no physics engine, so it is F0 as well, with its own engine, determinism, timing and gaps (spec
05-fidelity FID-002; MHS/sdk/docs/driver-authoring.md, "Choosing the shape").  Every upstream value cites a line of the
clone at the pinned commit dbb4eb5ab82e4143d1d567095eacae7bdb390b0b; bridge behavior cites the SDK.  This package is
model-authored and unreviewed: it is checked on the fake backend only, and the sim backend was not run here.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "planning_multi_robot_gym/planning_multi_robot_env.py"
REGISTRATION = "planning_multi_robot_gym/__init__.py"


class PlanningMultiRobotGym(GymnasiumDriver):
    device_id = "planning-multi-robot"
    env_id = "PlanningMultiRobot-v0"
    #: Importing the package runs register(...) at planning_multi_robot_gym/__init__.py:5-8.  The upstream usage
    #: example imports it before make (README.md:24-27).
    env_module = "planning_multi_robot_gym"
    native = "planning_multi_robot_gym:PlanningMultiRobotEnv"
    backends = {"fake": ".fake:FakePlanningMultiRobotEnv"}
    display_name = "Planning Multi-Robot Gym"
    vendor, model = "riiswa", "PlanningMultiRobot-v0"
    tags = ["multi-robot", "planning", "obstacle-avoidance", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("The environment simulates the movements of multiple robots in an environment with barriers and a "
             "target, and the goal is to navigate the robots to the target while avoiding collisions",
             source="vendor_doc", ref="README.md:5"),
        Fact("The action space is a Dict of two Box arrays named vR and vL, each with one value per robot and each "
             "element bounded by -max_velocity and +max_velocity", source="upstream_code", ref=f"{ENV}:85-90"),
        Fact("The observation is a Dict with vR, vL and theta (one value per robot), robot_positions "
             "(n_robots x 2), future_target_position (2) and future_obstacle_positions ((n_barriers - 1) x 2)",
             source="upstream_code", ref=f"{ENV}:92-113"),
        Fact("The play field corners are x from -4.0 to 4.0 and y from -3.0 to 3.0",
             source="upstream_code", ref=f"{ENV}:80"),
        Fact("A reset draws each barrier position uniformly between the play-field bounds and each barrier "
             "velocity from a normal distribution with standard deviation barrier_velocity_range",
             source="upstream_code", ref=f"{ENV}:154-162"),
        Fact("A reset draws the target index uniformly from 0 to n_barriers - 1",
             source="upstream_code", ref=f"{ENV}:164"),
        Fact("A reset places robot i at x = left play-field corner - 0.5, y = -2.0 + 0.8 * i, with theta 0.0",
             source="upstream_code", ref=f"{ENV}:166"),
        Fact("Barriers move by their velocity times dt on every step, and a velocity component is reversed when "
             "the barrier passes the matching play-field edge", source="upstream_code", ref=f"{ENV}:170-181"),
        Fact("The wheel spacing of the differential-drive model is twice robot_radius",
             source="upstream_code", ref=f"{ENV}:68"),
        Fact("The pose model moves straight when the wheel speeds are equal, rotates in place when they are "
             "opposite, and follows an arc otherwise", source="upstream_code", ref=f"{ENV}:183-212"),
        Fact("A step limits each wheel's speed change to max_acceleration * dt, then integrates the pose over dt",
             source="upstream_code", ref=f"{ENV}:222-238"),
        Fact("The future obstacle and target positions are predicted by advancing a copy of the barriers "
             "steps_ahead_to_plan steps without moving the simulation state",
             source="upstream_code", ref=f"{ENV}:129-144"),
        Fact("A robot closer than barrier_radius + robot_radius to the target barrier earns reach_target_reward "
             "and a new target is drawn; the same distance to another barrier or another robot earns "
             "collision_penalty", source="upstream_code", ref=f"{ENV}:250-264"),
        Fact("An episode is terminated only when reset_when_target_reached is true and a robot reached the target; "
             "truncated is always false", source="upstream_code", ref=f"{ENV}:269"),
        Fact("The info dictionary reports n_robots, max_acceleration, max_velocity, barrier_radius, robot_radius, "
             "dt and tau", source="upstream_code", ref=f"{ENV}:115-124"),
        Fact("The environment is registered as PlanningMultiRobot-v0 with entry point "
             "planning_multi_robot_gym:PlanningMultiRobotEnv", source="upstream_code", ref=f"{REGISTRATION}:5-8"),
        Fact("Importing planning_multi_robot_gym runs the module-level register call that registers "
             "PlanningMultiRobot-v0", source="upstream_code", ref=f"{REGISTRATION}:5"),
        Fact("The environment metadata declares the render modes rgb_array and human with render_fps 30",
             source="upstream_code", ref=f"{ENV}:24"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's contract (the gate serves this backend).  fake.py is a pure-Python stand-in that
    #: re-implements the upstream kinematics instead of running the upstream step, so its level is F0 (spec
    #: 05-fidelity FID-002/FID-005; MHS/sdk/docs/driver-authoring.md, "Choosing the shape").  The real simulator's
    #: contract is ``fidelity_by_backend["sim"]`` and does not inherit these gaps.  timestep_ms copies the upstream
    #: default dt of 0.1 s (planning_multi_robot_env.py:37) as the fake's step duration.
    fidelity = {
        # Not the upstream environment: fake.py re-implements the model with Python lists and random.Random.
        "engine": "analytic:FakePlanningMultiRobotEnv (pure-Python stand-in; no upstream code and no physics engine)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset(seed), including a seed stored by cap.world.seed.v1, reseeds Python's "
                     "random.Random, and the fake's step is deterministic, so one seed repeats a fake trajectory. "
                     "Upstream reset calls gymnasium Env.reset(seed=seed) and draws with numpy's np_random "
                     "(planning_multi_robot_env.py:152-164), so the same seed does not repeat the simulator's "
                     "trajectory",
        },
        "timestep_ms": 100.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake integrates the upstream's planar differential-drive kinematics directly "
            "in Python (planning_multi_robot_env.py:183-212); there are no forces, contacts, friction, wheel slip, "
            "actuator dynamics, sensor model or noise",
            "the fake is a re-implementation, not the upstream step: it uses Python lists and random.Random where "
            "the simulator uses numpy arrays and gymnasium's np_random (planning_multi_robot_env.py:129-164), so a "
            "seed does not replay the same trajectory on the two",
            "collisions are distance tests between circles (planning_multi_robot_env.py:252-262) that only change "
            "the reward; the fake does not resolve contacts",
            "the fake copies the upstream default dt of 0.1 s (planning_multi_robot_env.py:37) as its timestep; it "
            "was not compared with the simulator",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms only",
            "no physical device is modelled and the fake was not compared with one",
            "the info member predict_position is a Python callable (planning_multi_robot_env.py:119) and is omitted "
            "from the JSON state",
            "no rendering: the fake reports render_mode None and returns no frame; cap.world.render.v1 stays "
            "unbound",
            "snapshot and restore are not offered: the fake exposes no get_state or set_state",
        ],
    }
    #: The SIM backend's own contract: ``gymnasium.make(env_id)`` (GymnasiumDriver.open_native); the registration
    #: passes no kwargs, so the constructor defaults apply (planning_multi_robot_gym/__init__.py:5-8;
    #: planning_multi_robot_env.py:26-41).  Every value below cites the upstream line at the pinned commit, except
    #: the bridge behavior, which cites the SDK.
    #: engine: the environment steps with its own pure-Python kinematic model, not a physics library; the module
    #: imports no physics engine (planning_multi_robot_env.py:1-12), the pose is integrated in _predict_position
    #: with the math module (planning_multi_robot_env.py:183-212) and step calls it (:231-246).
    #: fidelity_level F0: positions, durations and state transitions are modelled directly; there is no force or
    #: contact integration (planning_multi_robot_env.py:214-269; MHS/spec/05-fidelity.md section 2.3).
    #: determinism seeded: reset calls super().reset(seed=seed) (planning_multi_robot_env.py:152) and every draw
    #: uses self.np_random (planning_multi_robot_env.py:154-164); a reached target is redrawn from the same
    #: generator (planning_multi_robot_env.py:264).  No other randomness feeds step.  cap.world.seed.v1 stores the
    #: seed for the next reset, so seed_control is parameter.  The Gymnasium bridge's state hash also includes its
    #: episode counter and tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397), so identical hashes compare runs
    #: with the same reset/step count (two fresh endpoints, for example); the native trajectory itself repeats
    #: from the seed.
    #: timestep_ms 100.0: dt defaults to 0.1 s (planning_multi_robot_env.py:37); step moves the barriers and
    #: integrates the robot pose over self.dt (planning_multi_robot_env.py:170-181 and :231-238), and the served
    #: make call passes no kwarg that overrides dt.  The second _predict_position call (:239-246) only fills
    #: robot.path for rendering over self.tau; it does not advance the state.
    #: realtime_factor 0 and clock lockstep: step does not sleep and advances simulated time only when called
    #: (planning_multi_robot_env.py:214-269).  metadata render_fps 30 (planning_multi_robot_env.py:24) paces only
    #: the human renderer (planning_multi_robot_env.py:301-306); the source states no frame-skip constant.
    #: reset full: reset rebuilds the barriers, target and robots (planning_multi_robot_env.py:152-168).
    #: snapshot_restore false: the class serves reset, step, render and close (planning_multi_robot_env.py:146,
    #: :214, :280 and :312) with no get_state or set_state.
    fidelity_by_backend = {
        "sim": {
            "engine": "analytic:planning_multi_robot_gym.PlanningMultiRobotEnv (pure-Python differential-drive "
                      "kinematics with the math module; no physics engine)",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "seeded",
                "seed_control": "parameter",
                "notes": "reset(seed) calls gymnasium Env.reset (planning_multi_robot_env.py:152), which seeds "
                         "self.np_random; every reset draw and the target redraw use it "
                         "(planning_multi_robot_env.py:154-164 and :264). No other randomness feeds step, so one "
                         "seed and action sequence repeat the native trajectory. cap.world.seed.v1 stores the seed "
                         "for the next reset, so seed_control is parameter. The Gymnasium bridge's state hash also "
                         "includes its episode counter and tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397), so "
                         "identical hashes compare runs with the same reset/step count (two fresh endpoints, for "
                         "example), not an extra reset of one endpoint",
            },
            "timestep_ms": 100.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "absence of dynamics: step integrates planar differential-drive kinematics directly "
                "(planning_multi_robot_env.py:183-212 and :214-269); there is no physics engine and no force, "
                "contact, friction, wheel-slip or actuator integration. A wheel-speed change is only clamped to "
                "max_acceleration*dt (planning_multi_robot_env.py:222-229)",
                "contact fidelity is not modelled: a collision is a distance test between circles "
                "(planning_multi_robot_env.py:252-262) that changes only the reward, and reaching the target "
                "barrier also redraws the target index (planning_multi_robot_env.py:263-264); there is no contact "
                "response or collision geometry beyond the radii (planning_multi_robot_env.py:66-68)",
                "no sensor or noise model: the observation is built from exact internal state: the current robot "
                "state plus barrier positions advanced steps_ahead_to_plan (planning_multi_robot_env.py:129-144), "
                "with no measurement, noise or sensor model",
                "no wall-clock pacing: realtime_factor 0; step advances simulated time by dt, the default 0.1 s "
                "(planning_multi_robot_env.py:37 and :231-238), and does not sleep "
                "(planning_multi_robot_env.py:214-269). metadata render_fps 30 (planning_multi_robot_env.py:24) "
                "paces only the human renderer (planning_multi_robot_env.py:301-306), and the source states no "
                "frame-skip constant or wall-clock step duration; those values are not stated, not invented",
                "the served deployment is gymnasium.make('PlanningMultiRobot-v0') with no make kwargs, so the "
                "constructor defaults apply (planning_multi_robot_gym/__init__.py:5-8; "
                "planning_multi_robot_env.py:26-41): render_mode is None (planning_multi_robot_env.py:30), render "
                "returns no frame (planning_multi_robot_env.py:281-310), and the bridge leaves "
                "cap.world.render.v1 unbound",
                "snapshot and restore are not offered: the upstream lifecycle is reset, step, render and close "
                "(planning_multi_robot_env.py:146, :214, :280 and :312) with no get_state or set_state",
                "the info member predict_position is a Python callable (planning_multi_robot_env.py:119) and is "
                "not JSON data; the bridge's strict conversion (MHS/sdk/src/mhs/bridge/gymnasium.py:1371-1376; "
                "MHS/sdk/src/mhs/bridge/base.py:427-457) drops the whole info mapping, so the served info object "
                "is empty on this backend",
                "no physical device is modelled (the clone describes a simulation only, README.md:3) and the "
                "pinned source contains no validation record against one (searched README.md and "
                "planning_multi_robot_gym/); F3 is not claimed",
            ],
        },
    }
