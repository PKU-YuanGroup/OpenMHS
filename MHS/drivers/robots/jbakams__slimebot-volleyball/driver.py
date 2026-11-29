"""OpenMHS driver for gh.jbakams/slimebot-volleyball: the 1-vs-1 VolleyBotEnv (a Gymnasium family driver).

The upstream environment is the legacy ``gym.Env`` subclass ``VolleyBotEnv`` in
``slimebot-volleyball/1_vs_1/environments/volleybot.py:679``.  It is a simulator: a 3D slime-volleyball game
whose physics comes from slimevolleygym and whose optional Webots view is only a visualization.  The device is
simulated (R0), so there is no hardware backend, no e-stop path to a machine and no operator-required limit.

A GymnasiumDriver is configuration only.  The bridge derives the contract from the environment's spaces:
``cap.world.step.v1`` takes ``{ticks, action}`` with ``action.values`` a five-element binary array from
``spaces.MultiBinary(5)`` (volleybot.py:744), ``cap.world.reset.v1`` takes ``{seed, options}`` and
``cap.world.seed.v1`` ``{seed}``.  ``volleybot.py:18`` imports ``register`` and never calls it, so there is no
``env_id`` for ``gym.make``.  The ``sim`` backend is ``make_sim_env``: it executes the real ``volleybot.py``
(volleybot.py:13-22 imports no module from this repository) and returns ``VolleyBotEnv()``
(``evaluation.py:73``).  The factory does not wrap the instance and does not change the import path.

The ``fake`` backend is a pure Python stand-in (fake.py).  The fake gate does not import the clone.  The fake is
a reduced model, not the upstream game; the class-level ``fidelity`` is the fake's F0 contract and its gaps name
every reduction.  ``fidelity_by_backend["sim"]`` is the real simulator's separate F1 contract.  The package is
model-authored and unreviewed.  The fake backend is checked here; the orchestrator's ``--backend sim`` run is
the real-upstream check.

Every Fact cites a line of the clone at the pinned commit
0733b0ad1f9d1f62ba8b5717f69edf6b0cb1544a.  The fake's numbers are test data and never appear in these Facts.
"""

import importlib.util
import os
from pathlib import Path

from mhs.driver import Fact, GymnasiumDriver

VOLLEYBOT = "slimebot-volleyball/1_vs_1/environments/volleybot.py"
TEAM_VOLLEYBOT = "slimebot-volleyball/2_vs_2/environments/team_volleybot.py"
EVALUATION = "slimebot-volleyball/1_vs_1/controllers/evaluation/evaluation.py"
#: Relative to the clone root.  ``1_vs_1`` is not an identifier, so the file is not a dotted package path from
#: the clone root.  evaluation.py:23 imports it as ``environments.volleybot`` after evaluation.py:4-6 appends that
#: directory; this driver does not.
_VOLLEYBOT_REL = Path(VOLLEYBOT)
_CLONE = Path("robots/jbakams/slimebot-volleyball")
_MODULE_NAME = "environments.volleybot"


def _volleybot_file() -> Path:
    """The pinned ``volleybot.py`` (the file ``evaluation.py:23`` imports as ``environments.volleybot``)."""
    roots: list[Path] = [Path("/src"), Path.cwd()]
    for entry in os.environ.get("PYTHONPATH", "").split(os.pathsep):
        if entry:
            roots.append(Path(entry))
    here = Path(__file__).resolve()
    roots.extend(parent / _CLONE for parent in here.parents)
    seen: set[str] = set()
    for root in roots:
        key = os.path.normcase(str(root))
        if key in seen:
            continue
        seen.add(key)
        candidate = root / _VOLLEYBOT_REL
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            continue
    raise FileNotFoundError(
        f"{_VOLLEYBOT_REL.as_posix()} is not under /src, PYTHONPATH, or the pinned clone {_CLONE.as_posix()}")


def _load_volleybot():
    """Execute the real ``volleybot.py`` and return that module object.

    ``volleybot.py:13-22`` imports the standard library, ``gym``, ``numpy`` and ``cv2`` only, so the file does not
    need its directory imported as a package.  The module object is that file (the name ``evaluation.py:23`` uses,
    ``environments.volleybot``).  It is not inserted into the import table, it is not an alias or a stand-in, and
    the import path is left unchanged.  ``register`` is imported at ``volleybot.py:18`` and never called.
    """
    path = _volleybot_file().resolve()
    spec = importlib.util.spec_from_file_location(_MODULE_NAME, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load the pinned {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    loaded = getattr(module, "__file__", None)
    if loaded is None or Path(loaded).resolve() != path:
        raise ImportError(f"loaded {loaded}, not the pinned {path}")
    return module


def make_sim_env(**_options):
    """Build the real ``VolleyBotEnv()`` the evaluation controller constructs (evaluation.py:73).

    There is no ``env_id``: ``register`` is imported at ``volleybot.py:18`` and never called.  The constructor
    defaults are ``training=False`` and ``update=False`` (``volleybot.py:728``).  The returned instance is the
    upstream object: no wrapper, and no change to its spaces, physics, observations or rewards.  Webots stays off
    when ``controller`` cannot be imported (``volleybot.py:24-29``).
    """
    return _load_volleybot().VolleyBotEnv()


class SlimebotVolleyball(GymnasiumDriver):
    device_id = "slimebot-volleyball"
    device_kind = "world.sim"
    mode = "simulated"
    risk = "R0"
    native = "environments.volleybot:VolleyBotEnv"
    #: ``sim`` is a callable, so the locked string backends stay ``{"fake": ".fake:FakeVolleyBotEnv"}``.
    backends = {"fake": ".fake:FakeVolleyBotEnv", "sim": make_sim_env}
    display_name = "Slimebot Volleyball 1-vs-1 (Gym simulation)"
    vendor, model = "jbakams", "Slimebot Volleyball 1-vs-1"
    tags = ["slimebot", "volleyball", "3d", "multiagent", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("Slimebot-volleyball is a 3D version of slime volleyball, implemented on top of slimevolleygym and "
             "using Webots as a simulator for visualization", source="vendor_doc", ref="README.md:3"),
        Fact("The README calls the project a gym-like environment and says gym must be installed", source="vendor_doc",
             ref="README.md:26"),
        Fact("The README says the same physics as slimevolleygym is used, so the environment can run in a CMD "
             "without Webots", source="vendor_doc", ref="README.md:30"),
        Fact("The Webots Supervisor import is optional: outside Webots the import fails and WEBOTS_MODE is False",
             source="upstream_code", ref=f"{VOLLEYBOT}:24-29"),
        Fact("The game settings are TIMESTEP = 1/30 s, NUDGE = 0.1, FRICTION = 1.0, INIT_DELAY_FRAMES = 30, "
             "GRAVITY = -9.8*2*1.5 and MAXLIVES = 5", source="upstream_code", ref=f"{VOLLEYBOT}:36-41"),
        Fact("The non-pixel action space is spaces.MultiBinary(5) and the observation space is a Box with 18 values "
             "bounded by +-np.finfo(np.float32).max", source="upstream_code", ref=f"{VOLLEYBOT}:744-752"),
        Fact("The episode limit is t_limit = 3000", source="upstream_code", ref=f"{VOLLEYBOT}:732"),
        Fact("An episode is done when t reaches t_limit or when either agent's life is <= 0", source="upstream_code",
             ref=f"{VOLLEYBOT}:823-829"),
        Fact("The observation is [agent x, y, z, vx, vy, vz, ball x, y, z, vx, vy, vz, opponent x, y, z, vx, vy, vz] "
             "divided by 10.0", source="upstream_code", ref=f"{VOLLEYBOT}:369-374"),
        Fact("Action values 0 to 4 select forward, backward, jump, right and left when they are greater than 0",
             source="upstream_code", ref=f"{VOLLEYBOT}:420-455"),
        Fact("The caller's action controls agent_right and the baseline policy controls agent_left unless "
             "otherAction is supplied", source="upstream_code", ref=f"{VOLLEYBOT}:805-815"),
        Fact("Game.reset starts the ball at x=0, y=width/4-1.5, z=0 with vx uniform in [-20, 20], vy uniform in "
             "[10, 25] and vz uniform in [-10, 10]; the agents start at -width/4 and width/4 at height 1.5",
             source="upstream_code", ref=f"{VOLLEYBOT}:588-604"),
        Fact("A ball at the floor scores for the opposite side: checkEdges returns -1 when x <= 0 and 1 otherwise, "
             "and the game negates that for the right agent's reward", source="upstream_code",
             ref=f"{VOLLEYBOT}:225-235"),
        Fact("The README lists the observation shape as 18 for 1 vs 1 and 30 for 2 vs 2", source="vendor_doc",
             ref="README.md:39-40"),
        Fact("TeamVolleyBot uses the same MultiBinary(5) action space and a Box observation with 30 values",
             source="upstream_code", ref=f"{TEAM_VOLLEYBOT}:967-977"),
        Fact("volleybot.py imports register from gym.envs.registration", source="upstream_code",
             ref=f"{VOLLEYBOT}:18"),
        Fact("volleybot.py imports logging, math, gym, numpy, cv2, deque and sleep, and no module from this "
             "repository", source="upstream_code", ref=f"{VOLLEYBOT}:13-22"),
        Fact("The evaluation controller appends the 1_vs_1 directory to sys.path and imports environments.volleybot",
             source="upstream_code", ref=f"{EVALUATION}:4-23"),
        Fact("The evaluation controller constructs VolleyBotEnv with no arguments", source="upstream_code",
             ref=f"{EVALUATION}:73"),
        Fact("VolleyBotEnv subclasses gym.Env and its constructor takes training and update, both defaulting to "
             "False", source="upstream_code", ref=f"{VOLLEYBOT}:679-728"),
        Fact("SETTING UP installs an unpinned gym and opencv-python into a Python 3.7 virtualenv",
             source="vendor_doc", ref="SETTING UP.md:10-20"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's contract (the gate serves this backend).  The fake is a placeholder particle model, not
    #: the upstream ``Game.step``: it never integrates the upstream's own dynamics, so the level is F0 (05-fidelity
    #: section 2.3).  The real simulator's complete contract is ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "analytic:FakeVolleyBotEnv (placeholder particle model, no upstream Game.step physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset(seed) reseeds Python's random.Random and its placeholder dynamics are "
                     "deterministic, so the fake repeats a trajectory for the same seed and actions; upstream "
                     "VolleyBotEnv.seed uses gym.utils.seeding.np_random and Game.reset draws from that numpy "
                     "generator (volleybot.py:765-769 and :588-604), so one seed does not give the same trajectory "
                     "as the clone",
        },
        # 1000/30 ms copies the upstream TIMESTEP = 1/30 s (volleybot.py:36) only as the fake's fixed step; the
        # fake does not integrate the upstream dynamics (F0).
        "timestep_ms": 1000.0 / 30.0,
        # The fake does not pace to the wall clock.
        "realtime_factor": 0,
        # The fake advances only when its step is called.
        "clock": "lockstep",
        # The fake reset restores all of its own state.
        "reset": "full",
        # FakeVolleyBotEnv defines reset, seed and step and no get_state/set_state.
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake is a kinematic placeholder, not the upstream Game.step "
            "(volleybot.py:621-661); it moves the agents and ball with a simplified gravity and velocity step, "
            "the five binary actions, wall bounces and the floor-contact score, but has no collision impulses, "
            "no friction and no curved fence",
            "timestep_ms 1000/30 copies TIMESTEP = 1/30 s (volleybot.py:36) as test data; the fake's step is not "
            "the upstream integration",
            "the fake uses Python's random.Random(seed) and returns Python float lists; the clone uses "
            "gym.utils.seeding.np_random (volleybot.py:765-769) and numpy arrays (volleybot.py:369-374), so a "
            "seed does not reproduce the clone's trajectory",
            "the baseline opponent is static on the left half instead of BaselinePolicy; the observation order "
            "and the /10.0 scaling follow RelativeState.getObservation (volleybot.py:369-374)",
            "reset options are accepted by the family bridge but have no effect in the fake",
            "no rendering, no Webots Supervisor, no pixel observations and no 2-vs-2 TeamVolleyBot (30 values)",
            "the fake was not compared with an upstream run: the gate environment has no gym, opencv or Webots "
            "module (numpy is present, but the clone also needs gym), and only the family contract is checked",
            "the episode ends at t_limit 3000 or when a side loses 5 lives; scoring and lives are reduced to the "
            "floor-contact rule",
            "no wall-clock pacing: realtime_factor 0",
        ],
    }
    #: The sim backend's own contract.  The sim factory executes the pinned ``volleybot.py`` and returns the real
    #: ``VolleyBotEnv()``; this entry replaces the fake contract for that backend.
    #:
    #: ``engine``: the upstream steps its own particle dynamics, not an external physics library: Game.step
    #: (volleybot.py:621-661) calls Particle.applyAcceleration/move (volleybot.py:186-193, :173-184),
    #: Agent.update (volleybot.py:474-519), Particle.bounce (volleybot.py:275-315), checkEdges
    #: (volleybot.py:195-255) and limitSpeed (volleybot.py:317-337).  README.md:3 and README.md:30 say the physics
    #: is slimevolleygym-derived; Webots is visualization only (volleybot.py:24-29).
    #:
    #: ``fidelity_level`` F1: velocities are integrated under gravity and contacts exchange momentum, but no
    #: actuator, sensor or noise model exists, so F2 is not claimed.
    #:
    #: ``determinism``: VolleyBotEnv.seed calls gym.utils.seeding.np_random(seed) and rebuilds Game with that
    #: generator (volleybot.py:765-769); Game.reset draws the initial ball velocities from it
    #: (volleybot.py:588-604).  The served step passes no otherAction, so BaselinePolicy.predict returns
    #: self.env.action_space.sample() (volleybot.py:560-565, :805-815), whose RNG seed() does not seed; the same
    #: seed therefore does not repeat a trajectory, and the run is statistical.  cap.world.seed.v1 stores the
    #: seed for the next reset, so seed_control is parameter.
    #: ``timestep_ms``: TIMESTEP = 1/30 s (volleybot.py:36) is added to every position and velocity
    #: (volleybot.py:180-193, :461-478); VolleyBotEnv.step calls Game.step once (volleybot.py:817), so one bridge
    #: tick is one engine step.  ``realtime_factor`` 0 and ``clock`` lockstep: outside Webots step does not sleep
    #: (sleep is imported at :22 and never called); supervisor.step(TIME_STEP) runs only in WEBOTS_MODE
    #: (volleybot.py:795-799), and Webots is an optional import (volleybot.py:24-29).  ``reset`` full:
    #: init_game_state sets t and ret to 0, calls Game.reset, which rebuilds the ball, both agents and the delay
    #: screen, and calls world.setup() when update is false (volleybot.py:853-870, :588-604).  ``snapshot_restore``
    #: false: VolleyBotEnv defines seed/reset/step (volleybot.py:765, :787, :866) and no get_state/set_state, and
    #: the driver declares no checkpoint profile, so the family bridge has no snapshot support.
    fidelity_by_backend = {
        "sim": {
            "engine": "custom:slimevolleygym-derived particle dynamics (VolleyBotEnv Game.step, "
                      "volleybot.py:621-661)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "statistical",
                "seed_control": "parameter",
                "notes": "VolleyBotEnv.seed calls gym.utils.seeding.np_random(seed) and rebuilds Game with that "
                         "generator (volleybot.py:765-769); Game.reset draws the ball's uniform velocities from it "
                         "(volleybot.py:588-604). The served step passes no otherAction, so BaselinePolicy.predict "
                         "returns self.env.action_space.sample() (volleybot.py:560-565, :805-815), an RNG that "
                         "seed() does not seed: the same seed does not repeat a trajectory, and the opponent's "
                         "actions vary within the MultiBinary(5) action space (volleybot.py:744). cap.world.seed.v1 "
                         "stores a seed for the next reset, so seed_control is parameter, but the run is "
                         "statistical, not reproducible. The fake backend uses Python's random.Random and is a "
                         "different contract.",
            },
            # TIMESTEP = 1/30 s (volleybot.py:36), used by Particle and Agent movement (volleybot.py:180-193,
            # :461-478); VolleyBotEnv.step calls Game.step once (volleybot.py:817), so one bridge tick is one
            # engine step.
            "timestep_ms": 1000.0 / 30.0,
            # Outside Webots step does not sleep (sleep is imported at :22 and never called);
            # supervisor.step(TIME_STEP) is only in the WEBOTS_MODE branch (volleybot.py:795-799; TIME_STEP = 32
            # at :46), and Webots is an optional import (volleybot.py:24-29).
            "realtime_factor": 0,
            # Simulated time advances only inside VolleyBotEnv.step/Game.step (volleybot.py:787-851); there is no
            # background clock.
            "clock": "lockstep",
            # init_game_state sets t and ret to 0, calls Game.reset, rebuilding the ball, both agents and the delay
            # screen, and calls world.setup() when update is false (volleybot.py:853-870, :588-604).
            "reset": "full",
            # VolleyBotEnv defines seed, step and reset (volleybot.py:765, :787, :866) and no get_state/set_state;
            # this driver declares no checkpoint profile, so the family bridge has no snapshot support.
            "snapshot_restore": False,
            "gaps": [
                "contact fidelity is not claimed: Particle.bounce exchanges momentum with a custom impulse "
                "(volleybot.py:275-315) and checkEdges reflects at the walls, floor and fence with a "
                "multiplicative FRICTION (volleybot.py:195-255); there is no general rigid-body contact solver, "
                "no rotational dynamics and no friction model beyond that constant",
                "actuator and sensor fidelity are not claimed: the five binary actions map directly to desired "
                "velocities (Agent.setAction, volleybot.py:420-455) and Agent.update (volleybot.py:474-519); the "
                "observation is the exact state divided by 10 (RelativeState.getObservation, "
                "volleybot.py:369-374). There is no actuator model, sensor model or noise model, so F2 is not "
                "claimed",
                "no Webots visualization or supervisor synchronization: the Supervisor import is optional "
                "(volleybot.py:24-29), and the scene draws and supervisor.step(TIME_STEP) run only when "
                "WEBOTS_MODE is true (volleybot.py:795-799); the served non-Webots environment returns no image "
                "and advances no Webots clock (from_pixels is False, volleybot.py:711)",
                "no wall-clock pacing: realtime_factor 0 and clock lockstep; outside Webots nothing sleeps in step "
                "(volleybot.py:787-851), and supervisor.step(TIME_STEP) is the only clock advance and only in "
                "WEBOTS_MODE (volleybot.py:795-799). The pinned source states no wall-clock step duration or "
                "realtime factor for the non-Webots path; its only Webots clock constant is TIME_STEP = 32 "
                "(volleybot.py:46), used at :799 only when WEBOTS_MODE is true",
                "no snapshot/restore: VolleyBotEnv defines seed, step and reset (volleybot.py:765, :787, :866) and "
                "no get_state/set_state; the driver declares no checkpoint profile, so the family bridge offers "
                "no mhs.snapshot/mhs.restore",
                "determinism is not seeded: VolleyBotEnv.seed seeds Game's numpy generator (volleybot.py:765-769), "
                "and Game.reset draws the ball's initial velocities from it (volleybot.py:588-604), but the served "
                "step passes no otherAction, so BaselinePolicy.predict samples self.env.action_space "
                "(volleybot.py:560-565, :805-815), an RNG that seed() does not seed; the same seed therefore does "
                "not repeat a trajectory",
                "the simulator does not model a physical device: no physical volleyball or robot was compared "
                "with it, so F3 is not claimed",
            ],
        },
    }
