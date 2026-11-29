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
``README.md:70-73``).  That upstream path was not run here.  The fidelity contract therefore describes the fake as
deployed (F0, kinematic/analytic) and its gaps say what it does not model.

This package is model-authored and unreviewed; it is checked on the fake backend only.  Every Fact cites a text file
of the clone at the pinned commit e4a73ed86191747f4d0af56e612a6e339e952448.
"""

from mhs.driver import Action, Fact, GymnasiumDriver

ENV = "gym_softrobot/envs/octopus/muscle_crawl_env.py"
CONFIG = "gym_softrobot/envs/octopus/crawling_simulation/config.py"
PHASE = "gym_softrobot/envs/octopus/crawling_simulation/phase_simulation.py"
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
        Fact("advance integrates max(1, ceil(duration / time_step)) substeps of the configured timestepper",
             source="upstream_code", ref=f"{PHASE}:299-302"),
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
        Fact("reset(seed) seeds the environment random generator and returns the observation with an info dict that "
             "reports time", source="upstream_code", ref=f"{ENV}:87-95"),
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
    #: Fidelity of the model as deployed: the fake is a kinematic point-mass surrogate, not the upstream elastica
    #: simulation.  The constants that remain are the upstream control interval and the lockstep clock.
    fidelity = {
        "engine": "gymnasium:OctoMuscleCrawl-v0",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) or cap.world.seed.v1 reseeds the fake's Python random.Random; the fake then "
                     "integrates deterministically.  The upstream environment uses numpy's generator, so the same "
                     "seed does not reproduce the same trajectory across the two implementations",
        },
        "timestep_ms": 1000.0 / 60.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "F0 kinematic/analytic surrogate: the fake integrates a point-mass central body with a hand-written "
            "force map; there are no Cosserat rods, no PyElastica or COOMM, and no contact, friction, suction or "
            "muscle dynamics, so forces and contacts are not modelled",
            "the action-to-force map is test data: the fake averages channels 0, 1, 2, 3, 4, 7 and 8 as one muscle "
            "command and channels 5 and 6 as suction, the index list at muscle_crawl_env.py:83-85, and does not "
            "apply the upstream TM, LM and OM stresses",
            "the six-value observation is the surrogate body's displacement and velocity, not the elastica sphere "
            "pose; arm shape, muscle activation and suction state are not modelled",
            "the fake was not compared with the upstream environment: gym_softrobot needs gymnasium, numpy, "
            "PyElastica and COOMM (pyproject.toml:20-29) and was not importable where the gate ran; the sim "
            "backend was not run",
            "the fake does not render: render() returns None, while the upstream rgb_array renderer needs "
            "matplotlib",
            "snapshot and restore are not offered: the environment exposes no get_state/set_state pair",
            "no wall-clock pacing: realtime_factor 0, only steps advance simulated time by timestep_ms",
            "one upstream step calls advance(control_dt) (muscle_crawl_env.py:103), which takes "
            "max(1, ceil(duration / time_step)) substeps (phase_simulation.py:299-302) of the Position Verlet "
            "timestepper (phase_simulation.py:123); max_duration_ms 600000 is that binding's execution budget "
            "(CORE-100), not a wall-clock bound of the simulator: when it passes, the server records unknown "
            "and this synchronous bridge cannot interrupt the native call (SAFE-017)",
        ],
    }
