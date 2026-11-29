"""OpenMHS driver for gh.skim0119/gym-softrobot: the OctoMuscleCrawl-v0 environment (Gymnasium family).

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the contract from
the action and observation spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` where ``action`` is
``{"values": [...]}`` with ``n_arms * n_channels`` entries in ``[-1, 1]``, ``cap.world.reset.v1`` takes
``{seed, options}`` and ``cap.world.seed.v1`` takes ``{seed}``.  One real step calls ``advance``, which takes
``max(1, ceil(duration / time_step))`` substeps (``phase_simulation.py:299-302``) of the Position Verlet
timestepper assigned at ``phase_simulation.py:123``.  ``cap.world.step.v1`` is long-running with
``max_duration_ms`` 600000.  That number is the binding's execution budget (CORE-100): when it passes, the
server records ``unknown`` while the native call runs on, because this synchronous bridge cannot interrupt it
(SAFE-017).  It is not a wall-clock bound of the simulator, and it is not the caller's response deadline
(CORE-103).  The device is simulated (R0): no hardware backend exists, no e-stop reaches a machine and no
operator-required limit is declared.

The gate runs without the upstream stack (gymnasium, numpy, PyElastica, COOMM and the other dependencies in
pyproject.toml:20-29), so the ``fake`` backend is the package's own pure-Python point-mass surrogate in fake.py.  A
backend name that ``backends`` does not list (``sim``) is served by ``gymnasium.make(env_id)`` through
``GymnasiumDriver.open_native`` after importing ``env_module``.  Importing ``gym_softrobot`` runs the module-level
``register(...)`` call for ``OctoMuscleCrawl-v0`` (``gym_softrobot/__init__.py:1``, ``:27-30``); the upstream example
imports the package for that reason before ``gym.make`` (``examples/octopus_crawling/replay_policy.py:18`` and
``README.md:70-73``).  ``sim.lock.json`` records that upstream path's run on the real simulator.  The class-level
``fidelity`` therefore describes the FAKE backend (F0, kinematic/analytic) and its gaps say what it does not model;
``fidelity_by_backend["sim"]`` is the REAL simulator's complete contract (F1, PyElastica Cosserat-rod dynamics with
contact) and does not inherit the fake's engine, determinism note or gaps.

This package is model-authored and unreviewed.  Every Fact cites a text file of the clone at the pinned commit
e4a73ed86191747f4d0af56e612a6e339e952448.
"""

from mhs.driver import Action, Fact, GymnasiumDriver

ENV = "gym_softrobot/envs/octopus/muscle_crawl_env.py"
CONFIG = "gym_softrobot/envs/octopus/crawling_simulation/config.py"
PHASE = "gym_softrobot/envs/octopus/crawling_simulation/phase_simulation.py"
MUSCLE = "gym_softrobot/envs/octopus/crawling_simulation/muscle_simulation.py"
DOC = "docs/envs/octopus_muscle.md"
REGISTER = "gym_softrobot/__init__.py"

#: One ``env.step`` calls ``advance(control_dt)`` (``muscle_crawl_env.py:103``). ``advance`` takes
#: ``max(1, ceil(duration / time_step))`` substeps (``phase_simulation.py:299-302``) of the Position Verlet
#: timestepper assigned at ``phase_simulation.py:123`` (``self.timestepper = ea.PositionVerlet()``). The defaults
#: are ``time_step = 3.0e-4`` s and ``control_dt = 1/60`` s (``config.py:94-95``), so that count is 56. The
#: upstream states no wall-clock duration; the muscle-crawl page only says the full model can be expensive
#: (``docs/envs/octopus_muscle.md:192``). ``max_duration_ms`` is this binding's execution budget (CORE-100,
#: MHS/spec/core.md), not a duration the simulator guarantees. The caller's response deadline is ``deadline_ms``,
#: which the endpoint caps at 600000 ms (CORE-103); that ceiling is a different bound. When this budget passes,
#: the server records ``unknown`` while the native call runs on, because this synchronous bridge cannot interrupt
#: it (SAFE-017, MHS/spec/04-safety.md). The declaration stays 600000 and does not shorten the integration. The
#: action stays non-cancellable, as the class constraint is.
STEP_MAX_DURATION_MS = 600_000


class OctoMuscleCrawl(GymnasiumDriver):
    device_id = "octo-muscle-crawl"
    env_id = "OctoMuscleCrawl-v0"
    #: Importing the package runs register(id="OctoMuscleCrawl-v0", ...) at gym_softrobot/__init__.py:27-30.
    #: The crawling example imports it before gym.make for the same reason (examples/octopus_crawling/replay_policy.py:18).
    env_module = "gym_softrobot"
    native = "gym_softrobot.envs.octopus:OctoMuscleCrawlEnv"
    backends = {"fake": ".fake:FakeOctoMuscleCrawlEnv"}
    #: The fake copies ``spaces.Box(low=-1.0, high=1.0, shape=(n_arms, n_channels))``.
    action_space_ref = f"{ENV}:52-57"
    display_name = "gym-softrobot OctoMuscleCrawl-v0 (eight-arm soft crawler)"
    vendor, model = "skim0119", "gym-softrobot"
    tags = ["octopus", "soft-robot", "cosserat", "crawling", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("OctoMuscleCrawl-v0 registers the environment gym_softrobot.envs.octopus:OctoMuscleCrawlEnv",
             source="upstream_code", ref=f"{REGISTER}:27-30"),
        Fact("Importing gym_softrobot runs that module-level register call; the crawling example imports the "
             "package before gym.make('OctoMuscleCrawl-v0')",
             source="upstream_code", ref="examples/octopus_crawling/replay_policy.py:18"),
        Fact("The default configuration has 8 arms", source="upstream_code", ref=f"{CONFIG}:23"),
        Fact("OctopusMuscleConfig sets n_channels to 9", source="upstream_code", ref=f"{CONFIG}:163-164"),
        Fact("The action space is a Box from -1.0 to 1.0 with shape (n_arms, n_channels)",
             source="upstream_code", ref=f"{ENV}:52-57"),
        Fact("The observation space is a Box with shape (6,)", source="upstream_code", ref=f"{ENV}:58-63"),
        Fact("The observation is the central body's displacement from its reset pose (3 values) followed by its "
             "translational velocity (3 values)", source="vendor_doc", ref=f"{DOC}:123-130"),
        Fact("One step advances the simulation by one control interval, control_dt", source="upstream_code",
             ref=f"{ENV}:103"),
        Fact("advance takes max(1, ceil(duration / time_step)) substeps, sets step_dt = duration / substeps and "
             "calls the configured timestepper for each substep", source="upstream_code", ref=f"{PHASE}:299-302"),
        Fact("The simulation imports PyElastica as elastica", source="upstream_code", ref=f"{PHASE}:8"),
        Fact("The elastica simulator collection is a BaseSystemCollection with Constraints, Forcing, Damping, "
             "CallBacks and Contact", source="upstream_code", ref=f"{PHASE}:43-50"),
        Fact("Each rod receives a COOMM ApplyMuscleActuations forcing and a SuckerActuation spring-damper",
             source="upstream_code", ref=f"{MUSCLE}:44-66"),
        Fact("Rod-plane contact uses anisotropic friction and the sphere gets a YSurfaceBallwGravity ground contact",
             source="upstream_code", ref=f"{PHASE}:179-238"),
        Fact("OctoMuscleCrawlEnv defines reset, step, render and close and no get_state or set_state method",
             source="upstream_code", ref=f"{ENV}:87-171"),
        Fact("The default control interval control_dt is 1/60 s", source="upstream_code", ref=f"{CONFIG}:95"),
        Fact("The default horizon is the number of control intervals in episode_duration_s",
             source="upstream_code", ref=f"{ENV}:47-49"),
        Fact("The default episode duration is five cycles of T_L = 2.4 s, 12 s", source="upstream_code",
             ref=f"{CONFIG}:93-101"),
        Fact("The default episode is 720 steps at 60 Hz", source="vendor_doc", ref=f"{DOC}:151-153"),
        Fact("The per-step reward is forward progress along -z divided by base_length minus lateral_penalty times "
             "the absolute lateral deviation divided by base_length", source="upstream_code", ref=f"{ENV}:107-110"),
        Fact("base_length is 0.45 m", source="upstream_code", ref=f"{CONFIG}:29"),
        Fact("lateral_penalty is 0.5", source="upstream_code", ref=f"{CONFIG}:106"),
        Fact("A non-finite simulation sets terminated and reaching the horizon sets truncated",
             source="upstream_code", ref=f"{ENV}:111-112"),
        Fact("reset(seed) calls gymnasium Env.reset(seed), builds a new muscle simulation from the config and "
             "returns the observation with an info dict that reports time", source="upstream_code",
             ref=f"{ENV}:87-95"),
        Fact("The simulation assigns the Position Verlet timestepper", source="upstream_code",
             ref=f"{PHASE}:123"),
        Fact("The default physics timestep is 3.0e-4 s", source="upstream_code", ref=f"{CONFIG}:94"),
        Fact("The robot is a rigid central sphere of radius 0.09 m with arms of length 0.45 m, base radius 0.02 m "
             "and 15 elements", source="upstream_code", ref=f"{CONFIG}:28-33"),
        Fact("Gravity acts in the negative y direction with -9.80665 m/s^2", source="upstream_code",
             ref=f"{CONFIG}:53"),
        Fact("Rod-rod contact is disabled by default", source="upstream_code", ref=f"{CONFIG}:87"),
        Fact("The environment supports an rgb_array render mode", source="upstream_code", ref=f"{ENV}:33"),
        Fact("The full model is intentionally detailed and can be expensive", source="vendor_doc", ref=f"{DOC}:192"),
    ]
    #: Declaring the step action publishes ``long_running`` and ``max_duration_ms``. The family keeps the bridge
    #: step input schema for a declared step action, including its field descriptions and the required ``action``.
    actions = {
        "cap.world.step.v1": Action(
            name="step",
            long_running=True,
            cancellable=False,
            max_duration_ms=STEP_MAX_DURATION_MS,
        ),
    }
    safe_state = ("the simulation stops advancing: after an e-stop no step, reset or seed is accepted until "
                  "mhs.safety.reset clears the latch, and the last observation stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the ``fidelity_by_backend``
    #: paragraph).  ``fake.py`` is a pure Python point-mass stand-in: it never calls PyElastica, COOMM or the
    #: upstream environment.  The REAL simulator's complete contract is ``fidelity_by_backend["sim"]`` below and
    #: does not inherit this engine, determinism note or these gaps.
    #: ``timestep_ms`` 1000/60 copies the upstream control interval (config.py:95); the fake advances one
    #: placeholder step per bridge tick and runs no physics substeps (fake.py:207-227).
    fidelity = {
        "engine": "analytic:FakeOctoMuscleCrawlEnv (pure Python point-mass stand-in, no PyElastica or COOMM)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) or cap.world.seed.v1 reseeds the fake's Python random.Random (fake.py:193-204) "
                     "and draws the per-arm thrust bias (fake.py:102-103); after that the fake integrates "
                     "deterministically. The upstream environment seeds gymnasium's np_random in reset "
                     "(muscle_crawl_env.py:91) and builds the PyElastica simulation from the config at :92, but the "
                     "fake's RNG and state are its own, so one seed does not reproduce an upstream trajectory on "
                     "the fake",
        },
        "timestep_ms": 1000.0 / 60.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake integrates a point-mass central body with a hand-written force map "
            "(fake.py:91-159); it never calls PyElastica, COOMM or the upstream environment, and there are no "
            "Cosserat rods, contact, friction, suction or muscle dynamics, so forces and contacts are not modelled",
            "the action-to-force map is test data: the fake averages channels 0, 1, 2, 3, 4, 7 and 8 as one muscle "
            "command and channels 5 and 6 as suction, the index list at muscle_crawl_env.py:83-85, and does not "
            "apply the upstream TM, LM and OM stresses (muscle_simulation.py:61-66)",
            "the fake's gains, drag, start bias and strain scale are placeholder test data (fake.py:40-46 and "
            ":99-104), not calibrated values",
            "the six-value observation is the surrogate body's displacement and velocity, not the elastica sphere "
            "pose; arm shape, muscle activation and suction state are not modelled (docs/envs/octopus_muscle.md:132)",
            "the fake was not compared with the upstream environment: gym_softrobot needs gymnasium, numpy, "
            "PyElastica and COOMM (pyproject.toml:20-29) and was not importable where the fake gate ran; the sim "
            "backend is a separate implementation",
            "the fake does not render: render() returns None (fake.py:229-230), while the upstream rgb_array "
            "renderer needs matplotlib (muscle_crawl_env.py:123-168)",
            "snapshot and restore are not offered: the environment exposes no get_state/set_state pair "
            "(muscle_crawl_env.py:87-171)",
            "no wall-clock pacing: realtime_factor 0, only steps advance simulated time by timestep_ms",
            "one upstream step calls advance(control_dt) (muscle_crawl_env.py:103), which takes "
            "max(1, ceil(duration / time_step)) substeps of the Position Verlet timestepper "
            "(phase_simulation.py:123 and :299-302); max_duration_ms 600000 is that binding's execution budget "
            "(CORE-100), not a wall-clock bound of the simulator: when it passes, the server records unknown "
            "and this synchronous bridge cannot interrupt the native call (SAFE-017)",
        ],
    }
    #: The REAL simulator's complete contract (MHS-005 section 2.3 F1; driver-authoring.md, the
    #: ``fidelity_by_backend`` paragraph).  ``sim`` is the Gymnasium family default:
    #: ``gymnasium.make("OctoMuscleCrawl-v0")`` after importing ``env_module`` (registered at
    #: gym_softrobot/__init__.py:27-30).  Every value below cites the upstream line that states it.
    #: ``engine`` PyElastica: the clone imports ``elastica as ea`` (phase_simulation.py:8), the simulator inherits
    #: the Elastica collections (phase_simulation.py:43-50), assigns ``ea.PositionVerlet``
    #: (phase_simulation.py:123) and advances it with ``self.timestepper.step`` (phase_simulation.py:302).
    #: ``fidelity_level`` F1: the step integrates the eight Cosserat rods and the rigid sphere with gravity,
    #: rod-plane anisotropic friction and sphere-plane contact (phase_simulation.py:179-238; config.py:35-37 and
    #: :51).  Muscle actuation is an idealised COOMM BatchMuscle force model and suction a spring-damper
    #: (muscle_simulation.py:12 and :44-66), and the observation has no sensor or noise model
    #: (phase_simulation.py:312-320), so F2 is not claimed.
    #: ``determinism`` none/parameter: reset(seed) calls gymnasium Env.reset(seed=seed) (muscle_crawl_env.py:91)
    #: and builds PhaseOctopusMuscleSimulation from the config (muscle_crawl_env.py:92).  The served simulation
    #: path draws no random number: the simulator is built from the config defaults (phase_simulation.py:150-285)
    #: and the policy from its default parameters (phase_simulation.py:162), so the seed does not change the
    #: trajectory and cap.world.seed.v1 stores the seed for the next reset (seed_control parameter).  No MHS
    #: determinism is claimed because the Gymnasium bridge's state hash includes an incrementing episode counter
    #: and the tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397 and :1862), so successive resets with the same
    #: seed do not produce identical state hashes on one endpoint.
    #: ``timestep_ms`` 1000/60/56 = 0.297619 ms is the integration step the Position Verlet timestepper actually
    #: receives: one environment step calls advance(control_dt) (muscle_crawl_env.py:103) with control_dt = 1/60 s
    #: (config.py:95), and advance takes max(1, ceil(duration / time_step)) = 56 substeps of
    #: step_dt = duration / substeps (phase_simulation.py:299-302); the configured time_step = 3.0e-4 s
    #: (config.py:94) is only the subdivision target.  The 1/60 s control period and the 56-step repeat are in the
    #: gaps because the fidelity object is closed (MHS-005 FID-015).
    #: ``realtime_factor`` 0 and ``clock`` lockstep: step calls advance and returns without sleeping
    #: (muscle_crawl_env.py:97-121), and simulated time advances only inside advance
    #: (phase_simulation.py:294-302).  render_fps 60 (muscle_crawl_env.py:33) is metadata, not pacing.
    #: ``reset`` full: reset rebuilds the simulation, zeroes the step counter and previous progress and returns
    #: the new observation (muscle_crawl_env.py:87-95).
    #: ``snapshot_restore`` false: OctoMuscleCrawlEnv defines reset, step, render and close and no get_state or
    #: set_state (muscle_crawl_env.py:87-171).
    fidelity_by_backend = {
        "sim": {
            "engine": "pyelastica:elastica.PositionVerlet",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset(seed) calls gymnasium Env.reset(seed=seed) (muscle_crawl_env.py:91), which seeds "
                         "the environment's np_random, and then builds PhaseOctopusMuscleSimulation from the config "
                         "(muscle_crawl_env.py:92). The served simulation path draws no random number: the "
                         "simulator is built from the config defaults (phase_simulation.py:150-285) and the "
                         "policy from its default parameters (phase_simulation.py:162), so the seed does not "
                         "change the trajectory, and cap.world.seed.v1 stores the seed for the next reset. No MHS "
                         "determinism is claimed: the Gymnasium bridge's state hash includes an incrementing "
                         "episode counter and the tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397 and :1862), "
                         "so successive resets with the same seed do not produce identical state hashes on one "
                         "endpoint; no upstream trajectory was run or compared here.",
            },
            "timestep_ms": 1000.0 / 60.0 / 56.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F1 dynamic soft-body simulation with contact: the eight arms are elastic Cosserat rods "
                "(phase_simulation.py:198-207; docs/envs/octopus_muscle.md:57-59) stepped by PositionVerlet "
                "(phase_simulation.py:123 and :302) with rod-plane anisotropic friction and sphere-plane contact "
                "(phase_simulation.py:179-238; config.py:35-37 and :51). The observation is the simulation's ideal "
                "sphere displacement and translational velocity (phase_simulation.py:312-320) and the source "
                "defines no sensor or measurement-noise model, so F2 is not claimed",
                "rod-rod contact is disabled by default (config.py:87), so the arms do not collide with one "
                "another; the per-arm rod-sphere connection is a BaseSphereTether contact pair "
                "(phase_simulation.py:211-219), the rod and sphere interact with the ground plane through "
                "AnisotropicFriction and YSurfaceBallwGravity (phase_simulation.py:179-238), and no rod-rod "
                "contact pair is created",
                "the observation is the six-value sphere displacement and translational velocity "
                "(muscle_crawl_env.py:58-63; phase_simulation.py:312-320); arm shape, muscle activation and "
                "suction state are not observed (docs/envs/octopus_muscle.md:132), and no sensor or "
                "measurement-noise model is simulated",
                "muscle forces use the idealised COOMM BatchMuscle model (muscle_simulation.py:12 and :61-66; "
                "docs/envs/octopus_muscle.md:68-86) and suction a spring-damper SuckerActuation "
                "(muscle_simulation.py:44-59; docs/envs/octopus_muscle.md:88-93); no electro-mechanical, tendon "
                "or delayed actuator dynamics are modelled, and the stiffness and damping coefficients are config "
                "defaults (config.py:38-48), not measured values",
                "timestep_ms 0.297619 is the integration step the Position Verlet timestepper actually receives: "
                "one environment step advances control_dt = 1/60 s (muscle_crawl_env.py:103; config.py:95) in "
                "max(1, ceil(duration / time_step)) = 56 substeps of step_dt = duration / substeps "
                "(phase_simulation.py:299-302), each passed to timestepper.step (phase_simulation.py:302); "
                "(1/60)/56 s = 0.000297619 s = 0.297619 ms, slightly below the configured time_step = 3.0e-4 s "
                "(config.py:94), which is only the subdivision target. One cap.world.step.v1 tick is that 1/60 s "
                "control interval of 56 physics steps, not one 0.297619 ms physics step",
                "no wall-clock pacing: realtime_factor 0; step calls advance and returns without sleeping "
                "(muscle_crawl_env.py:97-121), and the source states no wall-clock duration for a step; the full "
                "model can be expensive (docs/envs/octopus_muscle.md:192)",
                "snapshot and restore are not offered: OctoMuscleCrawlEnv defines reset, step, render and close "
                "(muscle_crawl_env.py:87-171) and no get_state or set_state pair",
                "no MHS determinism claim: reset(seed) seeds gymnasium's np_random (muscle_crawl_env.py:91) and "
                "then builds the simulation from the config (muscle_crawl_env.py:92), and the served simulation "
                "path draws no random number (phase_simulation.py:150-285 and :162), so the native trajectory "
                "repeats for one seed and identical actions; but the Gymnasium bridge's state hash includes an "
                "incrementing episode counter and the tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397 and "
                ":1862), so successive resets with the same seed do not produce identical state hashes on one "
                "endpoint and no replay hash equality is claimed. Cross-build and numba/PyElastica bit-identical "
                "repeatability were not tested",
                "no physical octopus or soft robot was compared with this simulator, and no measured geometry, "
                "material or actuator values were validated: F3 is not claimed",
            ],
        },
    }
