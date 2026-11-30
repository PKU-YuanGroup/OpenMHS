"""OpenMHS driver for gh.openai/multiagent-particle-envs: the simple particle world (a Gymnasium family driver).

The card's entry symbols are ``multiagent.envs:SimpleEnv`` and ``multiagent.envs:SimpleSpeakerListenerEnv``.  Those
names occur only in the two ``gym.register`` calls of ``multiagent/__init__.py``; the clone has no
``multiagent/envs.py`` module at the pinned commit, so the registered entry points cannot be imported.  The class the
documented factory ``make_env.py`` actually builds is ``multiagent.environment:MultiAgentEnv`` (``make_env.py:32-44``),
and that class is named as ``native`` so gate G7 can check the fake against the real surface.  The resulting
``G7.NOT_AN_ENTRY_SYMBOL`` warning is recorded in ``RESULT.json``.

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
contract from the environment's spaces.  This package serves the single-agent ``simple.py`` scenario, i.e. the world
``MultiagentSimple-v0`` was meant to register: one movable, silent agent and one immovable landmark.  The action
space is ``Discrete(world.dim_p * 2 + 1)`` with ``world.dim_p = 2``, so ``cap.world.step.v1`` takes ``{ticks,
action}`` with ``action.index`` 0 to 4; ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1``
``{seed}``.  The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no
operator-required bound.

The upstream imports the legacy gym and numpy (``multiagent/environment.py:1-5`` and ``setup.py:12``).  The ``fake``
backend is this package's pure Python re-implementation of the ``simple.py`` world in ``fake.py`` and never imports
the clone; the ``sim`` backend loads the upstream's own factory below.  The real environment cannot be reached
through ``gym.make``: importing ``multiagent`` registers the two ids (``multiagent/__init__.py:9-21``) but their
entry module ``multiagent.envs`` does not exist, and the import also prompts on stdin unless
``SUPPRESS_MA_PROMPT`` is ``1`` (``multiagent/__init__.py:31-32``).  The README points users at ``make_env.py`` for
the usable constructor (``README.md:21``), and the README's own install is ``pip install -e .`` (``README.md:14``);
``make_env.py`` is a top-level module that ``setup.py``'s ``find_packages()`` does not install (``setup.py:9``).
The ``sim`` backend is therefore the callable ``_build_sim_env``.  The locked deployment supplies the pinned source
tree (``sim.lock.json``).  The factory checks that ``make_env.py`` and ``multiagent/scenarios/simple.py`` are files
under one searched root and that the loaded ``make_env.py`` path matches.  It does not check the git commit and does
not verify that the loaded file's ``multiagent`` imports come from that tree.  It calls ``make_env('simple')``
(``make_env.py:32-44``) and returns the real
``MultiAgentEnv`` in ``_OneAgentView``, which only takes element 0 of the one-agent lists and passes the declared
Discrete index as the one-hot vector the default ``discrete_action_input=False`` branch reads
(``multiagent/environment.py:30-31`` and ``:173-175``; the upstream's own ``InteractivePolicy`` builds that vector at
``multiagent/policy.py:33-40``).  Every constant and rule in ``facts`` cites a line of the clone at the pinned commit
83ba4d1aeb00282f7c4acd6912435b3ca642c227.  This package is model-authored and unreviewed: the fake is checked here
and the orchestrator's ``--backend sim`` run is the check of the real environment.
"""

import importlib.util
import os
from pathlib import Path

from mhs.driver import DriverFailed, Fact, GymnasiumDriver

REGISTRATION = "multiagent/__init__.py"
ENVIRONMENT = "multiagent/environment.py"
CORE = "multiagent/core.py"
SIMPLE = "multiagent/scenarios/simple.py"
MAKE_ENV = "make_env.py"
POLICY = "multiagent/policy.py"
README = "README.md"
SETUP = "setup.py"
SCENARIOS = "multiagent/scenarios/__init__.py"
MULTI_DISCRETE = "multiagent/multi_discrete.py"

#: The pinned clone, relative to the OpenMHS tree root.  ``editable.txt`` mounts the exported tree at ``/src``.
CLONE = Path("robots/openai/multiagent-particle-envs")
SOURCE_ROOT = Path("/src")


def _sim_source_root() -> Path:
    """A directory that contains ``make_env.py`` and ``multiagent/scenarios/simple.py``.

    The gate's ``/src`` mount is searched first, then the checkout beside this package.  A filename match is not a
    commit check, and it does not prove that ``make_env.py``'s ``multiagent`` imports come from the same directory.
    The locked deployment supplies the pinned tree (``sim.lock.json``).
    """
    roots: list[Path] = [SOURCE_ROOT, Path.cwd()]
    for entry in os.environ.get("PYTHONPATH", "").split(os.pathsep):
        if entry:
            roots.append(Path(entry))
    here = Path(__file__).resolve()
    roots.extend(parent / CLONE for parent in here.parents)
    seen: set[str] = set()
    for root in roots:
        key = str(root)
        if key in seen:
            continue
        seen.add(key)
        try:
            if (root / MAKE_ENV).is_file() and (root / "multiagent" / "scenarios" / "simple.py").is_file():
                return root.resolve()
        except OSError:
            continue
    raise DriverFailed("MHS.DEVICE.NOT_READY",
                       f"the pinned multiagent tree (make_env.py and multiagent/scenarios/simple.py) is not under "
                       f"{SOURCE_ROOT} or {CLONE.as_posix()}")


def _build_sim_env(**_options):
    """Build the real ``MultiAgentEnv`` through the upstream's own documented factory.

    ``make_env.py`` is the constructor ``README.md:21`` names; it loads ``simple.py`` with ``scenarios.load`` and
    builds ``MultiAgentEnv(world, scenario.reset_world, scenario.reward, scenario.observation)`` (``make_env.py:32-44``).
    It is a top-level module, not a package, and ``setup.py:9`` installs only ``find_packages()``.  On the locked
    deployment the supplied source tree is the tree this factory searches (``sim.lock.json``).  The factory checks
    the filenames ``make_env.py`` and ``multiagent/scenarios/simple.py`` and that the loaded ``make_env.py`` path
    matches.  It does not check the commit and does not verify the origin of that file's ``multiagent`` imports.
    The loaded module object is that ``make_env.py`` file: it is not copied, aliased, subclassed or patched, it is
    not inserted into ``sys.modules``, and no module attribute is assigned.  ``run-env.json`` sets
    ``SUPPRESS_MA_PROMPT=1`` for the ``input()`` guard at ``multiagent/__init__.py:31-32``.  The returned object is
    the real environment;
    ``_OneAgentView`` only changes the per-agent list shape the bridge reads.
    """
    root = _sim_source_root()
    path = (root / MAKE_ENV).resolve()
    spec = importlib.util.spec_from_file_location("_mhs_pinned_make_env", path)
    if spec is None or spec.loader is None:
        raise DriverFailed("MHS.DEVICE.NOT_READY", f"cannot load the pinned {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    loaded = Path(getattr(module, "__file__", "")).resolve()
    if loaded != path:
        raise DriverFailed("MHS.DEVICE.NOT_READY", f"the sim backend loaded {loaded}, not the pinned {path}")
    return _OneAgentView(module.make_env("simple"))


class _OneAgentView:
    """The one-agent shape the bridge reads from the simple world (``make_env.py:32-44``).

    ``MultiAgentEnv.action_space`` and ``observation_space`` are per-agent lists (``multiagent/environment.py:39-69``),
    and ``step``/``reset`` return per-agent lists (``:80-116``).  The simple scenario has exactly one agent
    (``multiagent/scenarios/simple.py:9``), so element 0 is that agent's value; nothing else is changed.  The real
    action space stays the upstream ``Discrete(5)`` of ``multiagent/environment.py:43-45``.  The default
    ``discrete_action_input=False`` branch indexes a five-element vector (``multiagent/environment.py:30-31`` and
    ``:173-175``), so the declared integer is passed as the one-hot vector the upstream's own ``InteractivePolicy``
    builds (``multiagent/policy.py:33-40``); the fake keeps the other, integer branch
    (``multiagent/environment.py:161-167``) and the difference is a fidelity gap.
    """

    def __init__(self, env):
        self._env = env
        self.action_space = env.action_space[0]
        self.observation_space = env.observation_space[0]

    def reset(self, seed=None, options=None):
        # upstream reset takes no seed or options (multiagent/environment.py:106) and draws from numpy's global
        # generator (multiagent/scenarios/simple.py:34-38); the keywords are accepted for the bridge only.
        observations = self._env.reset()
        return observations[0], {}

    def step(self, action):
        index = int(action)
        if not self.action_space.contains(index):
            raise ValueError(f"action {index} is outside the upstream action space")
        vector = [0.0] * int(self.action_space.n)
        vector[index] = 1.0
        observations, rewards, dones, info = self._env.step([vector])
        return observations[0], float(rewards[0]), bool(dones[0]), info


class ParticleSimple(GymnasiumDriver):
    device_id = "multiagent-simple"
    env_id = "MultiagentSimple-v0"
    native = "multiagent.environment:MultiAgentEnv"
    #: ``sim`` is a callable, so the locked string backends stay the package-relative fake entry (gate G2 compares
    #: only an all-string mapping, and driver.lock.json is not this round's to change).
    backends = {"fake": ".fake:FakeSimpleEnv", "sim": _build_sim_env}
    display_name = "OpenAI Multi-Agent Particle Environment (simple world)"
    vendor, model = "OpenAI", "MultiagentSimple-v0 (simple.py scenario)"
    tags = ["multiagent", "particle-environment", "reinforcement-learning", "simulation", "gym"]
    facts = [
        Fact("The clone registers MultiagentSimple-v0 with entry point multiagent.envs:SimpleEnv and "
             "max_episode_steps=100", source="upstream_code", ref=f"{REGISTRATION}:9-15"),
        Fact("The clone registers MultiagentSimpleSpeakerListener-v0 with entry point "
             "multiagent.envs:SimpleSpeakerListenerEnv and max_episode_steps=100", source="upstream_code",
             ref=f"{REGISTRATION}:17-21"),
        Fact("The registered entry module is the string multiagent.envs and the clone at the pin has no "
             "multiagent/envs.py", source="upstream_code", ref=f"{REGISTRATION}:11"),
        Fact("Importing multiagent calls input() unless SUPPRESS_MA_PROMPT is 1", source="upstream_code",
             ref=f"{REGISTRATION}:31-32"),
        Fact("The README says to install the checkout with pip install -e .", source="vendor_doc", ref=f"{README}:14"),
        Fact("The README says to build the environment the way make_env.py does", source="vendor_doc",
             ref=f"{README}:21"),
        Fact("setup.py installs find_packages() and declares gym and numpy-stl", source="upstream_code",
             ref=f"{SETUP}:9-12"),
        Fact("make_env builds a MultiAgentEnv from a scenario's make_world, reset_world, reward and observation "
             "callbacks", source="upstream_code", ref=f"{MAKE_ENV}:32-44"),
        Fact("The scenarios loader uses imp.load_source", source="upstream_code", ref=f"{SCENARIOS}:1-7"),
        Fact("MultiAgentEnv imports MultiDiscrete at module load", source="upstream_code",
             ref=f"{ENVIRONMENT}:5"),
        Fact("multi_discrete imports gym.spaces.prng", source="upstream_code", ref=f"{MULTI_DISCRETE}:7"),
        Fact("MultiAgentEnv builds each observation space with spaces.Box(..., dtype=np.float32)",
             source="upstream_code", ref=f"{ENVIRONMENT}:69"),
        Fact("The simple scenario has one movable agent that is silent and does not collide, and one landmark "
             "that does not move or collide", source="upstream_code", ref=f"{SIMPLE}:9-19"),
        Fact("The world has two position dimensions, a 0.1 s timestep and damping 0.25", source="upstream_code",
             ref=f"{CORE}:90-96"),
        Fact("The physical action space of a movable agent is Discrete(world.dim_p * 2 + 1)",
             source="upstream_code", ref=f"{ENVIRONMENT}:43-49"),
        Fact("discrete_action_input defaults to False, whose comment describes the action as a one-hot "
             "N-dimensional vector", source="upstream_code", ref=f"{ENVIRONMENT}:30-31"),
        Fact("With discrete_action_input true, action 1 sets the x force to -1, 2 to +1, 3 sets the y force to "
             "-1 and 4 to +1", source="upstream_code", ref=f"{ENVIRONMENT}:164-167"),
        Fact("With discrete_action_input false and discrete_action_space true, the x force is "
             "action[0][1] - action[0][2] and the y force is action[0][3] - action[0][4]", source="upstream_code",
             ref=f"{ENVIRONMENT}:173-175"),
        Fact("When discrete_action_input is false, InteractivePolicy builds the 5-element vector and puts 1.0 at "
             "the selected index", source="upstream_code", ref=f"{POLICY}:24-40"),
        Fact("The physical action is multiplied by a sensitivity of 5.0 when agent.accel is None",
             source="upstream_code", ref=f"{ENVIRONMENT}:178-181"),
        Fact("A reset draws the agent and landmark positions uniformly from -1 to +1 and zeroes their velocities",
             source="upstream_code", ref=f"{SIMPLE}:32-39"),
        Fact("The observation concatenates the agent velocity with each landmark position relative to the agent",
             source="upstream_code", ref=f"{SIMPLE}:45-50"),
        Fact("The reward is the negative squared distance between the agent and the first landmark",
             source="upstream_code", ref=f"{SIMPLE}:41-43"),
        Fact("The world integrates velocity with damping and force/mass*dt, then position with velocity*dt",
             source="upstream_code", ref=f"{CORE}:158-169"),
        Fact("An agent's mass is 1.0 and its motor noise is None", source="upstream_code",
             ref=f"{CORE}:47-69"),
        Fact("The world applies action noise only when u_noise is set", source="upstream_code",
             ref=f"{CORE}:138"),
        Fact("MultiAgentEnv.step returns per-agent observation, reward and done lists plus an info dict",
             source="upstream_code", ref=f"{ENVIRONMENT}:80-104"),
        Fact("MultiAgentEnv.reset calls the scenario reset callback and returns a list of per-agent observations",
             source="upstream_code", ref=f"{ENVIRONMENT}:106-116"),
        Fact("A missing done callback makes every done flag False", source="upstream_code",
             ref=f"{ENVIRONMENT}:132-135"),
        Fact("The observation space is a Box from -inf to +inf with shape (obs_dim,) for each agent",
             source="upstream_code", ref=f"{ENVIRONMENT}:67-69"),
        Fact("make_env without benchmark passes no done callback to MultiAgentEnv", source="upstream_code",
             ref=f"{MAKE_ENV}:40-44"),
        Fact("make_env does not apply the registration's max_episode_steps=100 TimeLimit", source="upstream_code",
             ref=f"{MAKE_ENV}:40-44"),
        Fact("The README says the code base is an archive and that the maintained version is PettingZoo",
             source="vendor_doc", ref=f"{README}:1-5"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fidelity contract of the model as deployed (spec 05-fidelity FID-002).  The bridge derives the engine,
    #: determinism kind and lockstep clock; they are written out so the whole contract reads in one place.
    fidelity = {
        "engine": "gym:MultiagentSimple-v0 (fake: simple.py single-agent world)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) and cap.world.seed.v1 fix the fake's initial state, after which its integration "
                     "is deterministic; upstream draws the initial positions from numpy's global generator "
                     "(simple.py:34-38) and has no env seed parameter, so one seed gives different trajectories on "
                     "the fake and upstream",
        },
        "timestep_ms": 100.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake serves the single-agent simple.py scenario only: one movable silent agent and one immovable "
            "landmark; communication, the speaker-listener registration and the other scenarios of the clone are "
            "not modelled",
            "the clone has no multiagent/envs.py, so the two registered ids cannot be constructed at the pinned "
            "commit; the fake stands in for make_env('simple'), and the real environment is the sim backend whose "
            "own contract is fidelity_by_backend['sim']",
            "the upstream default discrete_action_input is False and its step expects a 5-element action vector, "
            "while its action_space is Discrete(5); the fake applies the discrete_action_input=True mapping of "
            "environment.py:164-167 so the declared integer action is meaningful",
            "the fake draws positions with Python's random.Random and integrates Python floats; upstream draws "
            "from numpy's global generator and returns float32 arrays, so one seed does not reproduce an upstream "
            "trajectory",
            "the fake returns the Gymnasium (observation, info) reset pair and a five-value step tuple; upstream "
            "returns a list of per-agent observations and a four-value step tuple, and the bridge normalizes both",
            "the class's reset options object is accepted but has no effect: the simple scenario's reset_world "
            "takes no options",
            "no rigid-body dynamics, contacts, friction, actuator, sensor or noise model: the fake integrates the "
            "simple momentum equations directly and the simple scenario disables collisions; the agent has no "
            "motor noise and the fake adds none",
            "no rendering, viewers, render.modes or PassiveEnvChecker, and no wall-clock pacing (realtime_factor 0)",
            "the fake has never been compared with the upstream environment; the sim backend's real run is the "
            "orchestrator's check",
            "snapshot and restore are not offered: the upstream class and the fake expose no get_state/set_state",
            "no physical device is modelled and the model was never validated against one",
        ],
    }
    #: The real environment's contract, cited value by value:
    #: engine: setup.py:3-5 names the distribution multiagent version 0.0.1; make_env.py:32-44 builds MultiAgentEnv
    #: (multiagent/environment.py:9), whose World.step integrates the state (multiagent/core.py:117-131);
    #: fidelity_level F1: the pinned model integrates equations of motion. integrate_state applies damping and
    #: force/mass*dt, then position += velocity*dt, once per world.step (core.py:158-169 and :128;
    #: environment.py:90). Gaps qualify the level (FID-007). The bodies are point masses (position and velocity
    #: only, scalar mass; core.py:7-9,47-51) and no contacts are resolved (simple.py:12,18 sets collide False;
    #: core.py:180-182 returns [None, None]). The first gap states both omissions;
    #: determinism none: reset() takes no seed (multiagent/environment.py:106) and draws from numpy's global
    #: generator (multiagent/scenarios/simple.py:34-38); the wrapper accepts the bridge's seed keyword and ignores it
    #: (driver.py:136-140);
    #: timestep_ms 100: one tick is one control call that integrates one physics step of world.dt 0.1 s
    #: (1 x 100 ms; multiagent/environment.py:90; multiagent/core.py:93-94,128,158-169).  No timing_by_backend
    #: entry and no physics-clock declaration: World stores dt and no elapsed clock (multiagent/core.py:90-96,117-169)
    #: and MultiAgentEnv.time is set to 0 and never advanced (multiagent/environment.py:36).  The stock family
    #: publishes profile operating notes and step-capability timing notes only from a timing descriptor
    #: (MHS/sdk/src/mhs/driver/families.py:1975-1989), so this untimed backend publishes neither and the sim gaps
    #: carry the 1 x 100 ms disclosure;
    #: realtime_factor 0 and clock lockstep: the class only advances in step() (multiagent/environment.py:80-104;
    #: multiagent/core.py:117-131), and GymnasiumDriver._derived_fidelity sets clock lockstep
    #: (MHS/sdk/src/mhs/driver/families.py:2153-2155);
    #: reset full: reset calls the scenario reset callback (multiagent/environment.py:106-116), which resets every
    #: position and velocity (multiagent/scenarios/simple.py:24-39);
    #: snapshot_restore false: the class body defines no get_state/set_state (multiagent/environment.py:9-283), and
    #: the bridge supports snapshots only with a configured checkpoint
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:1234-1237);
    #: gaps: each entry names the source lines it qualifies; the last entry is the evidence caveat.  The sim factory
    #: builds the upstream ``MultiAgentEnv`` through ``make_env('simple')`` (make_env.py:32-44); it is not gym.make
    #: and does not apply the registration's TimeLimit (__init__.py:14).
    fidelity_by_backend = {
        "sim": {
            "engine": "multiagent 0.0.1:MultiAgentEnv (simple.py scenario, built by the upstream make_env factory)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "MultiAgentEnv.reset() takes no seed and draws positions from numpy's global generator "
                         "(environment.py:106; scenarios/simple.py:34-38); the wrapper accepts the bridge's seed "
                         "keyword but does not use it (driver.py:136-140), so no seed controls a trajectory",
            },
            "timestep_ms": 100.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "Of rigid-body dynamics with contacts, the bodies are point masses and no contacts are resolved: "
                "integrate_state applies damping and force/mass*dt once per step at dt 0.1 s (100 ms) to a "
                "position-velocity state with scalar mass (core.py:7-9,47-51,93-94,158-169), and collide is False "
                "on the agent and the landmark so get_collision_force returns [None, None] "
                "(simple.py:12,18; core.py:180-182).",
                "One tick is one control call that integrates one physics step of 100 ms (1 x 100 ms), so the "
                "control period is 100 ms and timestep_ms names that physics timestep: MultiAgentEnv.step calls "
                "world.step once (environment.py:90), World.step calls integrate_state once (core.py:128), and "
                "integrate_state applies dt 0.1 s once (core.py:93-94,158-169). Those physics steps are not "
                "counted and the step output counts control ticks, because World stores dt and no elapsed physics "
                "clock (core.py:90-96,117-169) and MultiAgentEnv.time is set to 0 and never advanced "
                "(environment.py:36), so no physics-clock declaration is added; the stock Gymnasium family "
                "publishes profile operating notes and step-capability timing notes only from a timing descriptor "
                "(MHS/sdk/src/mhs/driver/families.py:1975-1989) and this untimed backend publishes neither.",
                "the sim backend builds MultiAgentEnv through the upstream's own make_env('simple') factory "
                "(make_env.py:32-44), not through gym.make: the registered entry points name the absent module "
                "multiagent.envs (multiagent/__init__.py:9-21)",
                "the wrapper returns element 0 of the one-agent step/reset lists (environment.py:80-116; "
                "simple.py:9) and passes the declared Discrete(5) index as the one-hot vector the default "
                "discrete_action_input=False branch reads (environment.py:30-31,173-175; policy.py:33-40); the "
                "fake applies the other, integer branch (environment.py:161-167), so indices 1-4 drive opposite "
                "signs on the fake and the real environment",
                "make_env does not apply the registration's max_episode_steps=100 TimeLimit (__init__.py:14; "
                "make_env.py:40-44), so the real environment never truncates and truncated is always False",
                "the simple scenario disables collisions (simple.py:12,18), so the collision-force branch returns "
                "[None, None] before the contact computation (core.py:143-155,180-196); there is no actuator, "
                "sensor or noise model and the agent's u_noise is None (core.py:47-69), so the action-force noise "
                "term is 0.0 (core.py:138)",
                "the world integrates with a fixed 0.1 s timestep and damping 0.25 (core.py:93-96,158-169); the "
                "sim path does not call render() (environment.py:200-263), imports no renderer because the renderer "
                "is imported lazily inside render() (environment.py:218-221,225-227,247-249), and has no wall-clock "
                "pacing: the class advances only in step() (environment.py:80-104; core.py:117-131)",
                "no snapshot/restore: the upstream class body defines no get_state/set_state "
                "(environment.py:9-283)",
                "the real environment was not opened where this file was written; the orchestrator's "
                "--backend sim run is the check",
            ],
        },
    }
