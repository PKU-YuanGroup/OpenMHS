"""OpenMHS driver for gh.paddlepaddle/metagym: the ``bandits-v0`` environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives
``cap.world.step.v1`` and its limit from the environment's action space.  ``Bandits`` exposes
``spaces.Discrete(arms)`` (``metagym/bandits/bandits_env.py:21``) and ``observation_space = None``
(``:24``), so the step input is ``{"ticks", "action": {"index": 0 .. arms - 1}}``; the registered
``bandits-v0`` environment passes ``arms=50`` and ``max_steps=1000`` (``metagym/bandits/__init__.py:18-23``).
``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.

The device is simulated (R0): there is no hardware backend, no e-stop path to a machine and no
operator-required limit.  ``fidelity`` is the FAKE backend's contract (F0: a pure Python analytic
stand-in that runs none of the upstream's draws); ``fidelity_by_backend["sim"]`` is the real
simulator's own complete contract (F0: the upstream analytic bandit model, engine ``numpy.random``,
determinism ``none``, and ``timestep_ms`` 0 because the source states no step or frame-skip
interval).  ``Bandits`` draws from numpy's global random generator rather than a per-environment
generator and defines no seed method of its own, so the sim contract claims no determinism; the
bridge's seed input reaches only the inherited ``gym.Env`` generator, but the class's own task and
reward draws are not tied to it.

``backends["fake"]`` is ``.fake:FakeBandits``, a pure Python standard-library stand-in: the fake gate
has no gym, and importing this module does not import the clone.  The fake starts with a fixed
placeholder gain table because the upstream ``reset()`` raises until ``set_task`` has run; that
difference is one of the fidelity ``gaps``.  ``env_module = "metagym.bandits"`` names the module whose
import runs ``register`` for ``bandits-v0`` (``metagym/bandits/__init__.py:15-24``).  The ``sim``
backend is ``open_sim``: it imports that module and constructs ``Bandits(arms=50, max_steps=1000)``,
the class and kwargs the registration names (``metagym/bandits/__init__.py:18-23``), then calls
``sample_task`` and ``set_task`` the way the quick start does (``metagym/bandits/README.md:37-44``)
so a later ``reset`` has a gain table.  The factory constructs that class itself.
``observation_space`` is ``None`` (``metagym/bandits/bandits_env.py:24``), and ``gym==0.25.2``'s
``gym.make`` wraps the instance in a checker that rejects a space that is not a ``gym.spaces.Space``
(the previous sim run's G3 error).  Every constant and rule cites a line of the clone at
``ca724c22fd0c2ade8ec905edc688a1befdf98a3c``.  This package is model-authored and unreviewed; the
check run here is the fake backend.
"""

from mhs.driver import Fact, GymnasiumDriver

BANDITS_ENV = "metagym/bandits/bandits_env.py"
BANDITS_INIT = "metagym/bandits/__init__.py"


def open_sim(**_options):
    """Construct the registered ``bandits-v0`` class and install one task from ``sample_task``.

    Importing ``metagym.bandits`` runs ``register`` (``metagym/bandits/__init__.py:15-24``).
    The entry point is ``metagym.bandits:Bandits`` with ``arms=50`` and ``max_steps=1000``
    (``:18-23``); those are the constructor arguments, not the defaults ``arms=10`` and
    ``max_steps=5000`` (``metagym/bandits/bandits_env.py:14-15``).  ``gym.make`` is not called.
    ``Bandits`` sets ``observation_space = None`` (``:24``), and the ``gym==0.25.2`` pin's
    ``make`` wraps that instance in a checker which raises ``observation space does not inherit
    from gym.spaces.Space`` (the previous sim run).  The object this returns is the class the
    registration builds, before that wrapper.  ``reset`` raises until ``set_task`` has stored a
    gain table (``metagym/bandits/bandits_env.py:62-64``).  The quick start samples a task and
    calls ``set_task`` before ``reset`` (``metagym/bandits/README.md:37-44``); ``sample_task()``
    with no arguments uses the method defaults Classical, mean 0.50 and dev 0.05
    (``metagym/bandits/bandits_env.py:33-36``).
    """
    import metagym.bandits

    env = metagym.bandits.Bandits(arms=50, max_steps=1000)
    env.set_task(env.sample_task())
    return env


class Bandits(GymnasiumDriver):
    device_id = "metagym-bandits"
    env_id = "bandits-v0"
    #: Importing metagym.bandits runs register(...) at metagym/bandits/__init__.py:15-24.
    env_module = "metagym.bandits"
    native = "metagym.bandits:Bandits"
    backends = {"fake": ".fake:FakeBandits", "sim": open_sim}
    display_name = "MetaGym Bandits (bandits-v0)"
    vendor, model = "PaddlePaddle", "bandits-v0"
    tags = ["bandits", "meta-reinforcement-learning", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("Bandits is a gym.Env whose action space is spaces.Discrete(arms) and whose observation space is "
             "None", source="upstream_code", ref=f"{BANDITS_ENV}:12-24"),
        Fact("The constructor takes arms and max_steps and asserts that both are greater than 1",
             source="upstream_code", ref=f"{BANDITS_ENV}:13-31"),
        Fact("sample_task supports the Classical, Uniform and Gaussian distribution settings, with default "
             "mean 0.50 and dev 0.05", source="upstream_code", ref=f"{BANDITS_ENV}:33-55"),
        Fact("set_task stores task_config as exp_gains and asserts that its shape is (K,)",
             source="upstream_code", ref=f"{BANDITS_ENV}:57-60"),
        Fact("reset raises an exception unless set_task set exp_gains first; a successful reset sets steps to 0 "
             "and need_reset to False", source="upstream_code", ref=f"{BANDITS_ENV}:62-67"),
        Fact("step raises unless reset was called, indexes exp_gains by the action, draws a Bernoulli reward "
             "with that expected gain, and reports steps and expected_gain in info",
             source="upstream_code", ref=f"{BANDITS_ENV}:69-75"),
        Fact("An episode is done when steps reaches max_steps, and a done episode requires a reset before the "
             "next step", source="upstream_code", ref=f"{BANDITS_ENV}:76-78"),
        Fact("step returns the legacy Gymnasium 4-tuple (observation, reward, done, info)",
             source="upstream_code", ref=f"{BANDITS_ENV}:80"),
        Fact("expected_upperbound returns max_steps multiplied by the largest expected gain",
             source="upstream_code", ref=f"{BANDITS_ENV}:82-83"),
        Fact("The module imports numpy's global random generator", source="upstream_code",
             ref=f"{BANDITS_ENV}:7"),
        Fact("step draws its Bernoulli reward from numpy's global random generator", source="upstream_code",
             ref=f"{BANDITS_ENV}:73"),
        Fact("The class body defines __init__, reset, step, sample_task, set_task and expected_upperbound, and "
             "defines no seed method", source="upstream_code", ref=f"{BANDITS_ENV}:12-83"),
        Fact("The registered bandits-v0 environment passes arms=50 and max_steps=1000",
             source="upstream_code", ref=f"{BANDITS_INIT}:18-23"),
        Fact("Importing metagym.bandits imports register from gym.envs.registration and registers "
             "bandits-v0 with entry point metagym.bandits:Bandits",
             source="upstream_code", ref=f"{BANDITS_INIT}:15-24"),
        Fact("bandits_env.py imports pygame at module scope, on the import that registers bandits-v0",
             source="upstream_code", ref=f"{BANDITS_ENV}:6"),
        Fact("The quick start imports metagym.bandits, makes bandits-v0, samples a task, calls set_task "
             "and then reset", source="vendor_doc", ref="metagym/bandits/README.md:30-44"),
    ]
    safe_state = ("the simulation stops advancing: no step, reset or seed is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the gain table and step counter stay readable")
    #: The FAKE backend's contract (spec 05-fidelity section 2): ``fake.py`` is a pure Python analytic
    #: stand-in and does not run the upstream class.  F0: no dynamics, contact, actuator, sensor or noise
    #: model.  The real simulator's own complete contract is ``fidelity_by_backend["sim"]`` below; it
    #: replaces this object field for field for that backend and does not inherit these gaps.
    fidelity_level = "F0"
    fidelity = {
        # Not the upstream model and not numpy.random: fake.py uses Python's random.Random.
        "engine": "analytic:FakeBandits (pure Python bandit stand-in; no numpy.random and no gym)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "none",
            "seed_control": "none",
            "notes": "the fake draws its task and Bernoulli rewards from a fixed-seed Python random.Random "
                     "(FAKE_SEED in fake.py); its reset() takes no seed and cap.world.seed.v1 only records the "
                     "next seed, so a supplied seed does not control it and the fake is not claimed replayable. "
                     "The real simulator uses numpy's global random generator instead "
                     "(metagym/bandits/bandits_env.py:7 and :73).",
        },
        "timestep_ms": 0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "partial",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake is an analytic bandit model only, with no rigid-body dynamics, "
            "contacts, actuator, sensor or noise model; a tick is one draw of a Bernoulli reward with the "
            "selected arm's expected gain (metagym/bandits/bandits_env.py:72-73), not a physics step",
            "the upstream states no timestep or frame-skip constant (metagym/bandits/bandits_env.py:69-80): "
            "timestep_ms 0 and realtime_factor 0, so a fake tick advances no simulated time",
            "no wall-clock pacing: realtime_factor 0",
            "reset is partial: reset() restarts the step counter but keeps the gain table and the random "
            "stream (metagym/bandits/bandits_env.py:62-67)",
            "the fake starts with a fixed placeholder gain table because the upstream reset() raises until "
            "set_task has run (metagym/bandits/bandits_env.py:62-64); the fake also uses Python's random.Random "
            "instead of numpy's global generator",
            "the fake implements only the methods Bandits itself defines (metagym/bandits/bandits_env.py:12-83); "
            "inherited gym.Env helpers (for example close, render and seed) are omitted",
            "no physical device is modelled and the fake was never validated against one",
            "snapshot and restore are not offered: the fake has no get_state/set_state, matching Bandits "
            "(metagym/bandits/bandits_env.py:12-83)",
        ],
    }
    #: The SIM backend's complete contract, served by ``open_sim``: the registered ``bandits-v0`` class
    #: ``metagym.bandits:Bandits`` (metagym/bandits/__init__.py:18-23), constructed with arms=50 and
    #: max_steps=1000 and given one task by sample_task/set_task (metagym/bandits/README.md:37-44).
    #: Every value below cites its upstream line at the pinned commit.
    #: ``engine``: there is no physics engine.  A step is the upstream's own analytic bandit model, and
    #: its only library step is numpy's global random generator: bandits_env.py:7 imports
    #: ``from numpy import random`` and bandits_env.py:73 draws the Bernoulli reward with
    #: ``random.random()``; the served Classical task draw uses the same generator at
    #: bandits_env.py:46 (the Uniform and Gaussian branches at :50 and :52 are not served).
    #: ``fidelity_level`` F0: an analytic bandit model with no rigid-body dynamics or contacts
    #: (metagym/bandits/bandits_env.py:69-80), so F1 is not claimed (MHS/spec/05-fidelity.md section 2.3).
    #: ``determinism`` none: the class defines no seed method of its own and reset() takes no seed
    #: (metagym/bandits/bandits_env.py:12-83 and :62); the file imports gym.utils.seeding at :10 but never
    #: calls it, so nothing selects a seed; the served Classical task draw and the reward draw come from
    #: numpy's global generator (bandits_env.py:46 and :73) and a run does not repeat.  The bridge's
    #: cap.world.seed.v1 can seed only the inherited gym.Env generator, which Bandits never draws from,
    #: so seed_control is none.
    #: ``timestep_ms`` 0: the upstream states no timestep or frame-skip constant (bandits_env.py:69-80); a
    #: tick is one event-driven Bernoulli draw, not a fixed interval, and no interval is invented here.
    #: ``realtime_factor`` 0 and ``clock`` lockstep: step advances by one draw and returns
    #: (metagym/bandits/bandits_env.py:69-80); the class contains no sleep or wall-clock pacing.
    #: ``reset`` partial: reset() sets steps to 0 and need_reset to False but keeps exp_gains and the
    #: numpy random stream (metagym/bandits/bandits_env.py:62-67); it does not draw a new task.
    #: ``snapshot_restore`` false: the class defines __init__, reset, step, sample_task, set_task and
    #: expected_upperbound (metagym/bandits/bandits_env.py:12-83) and no get_state/set_state.
    fidelity_by_backend = {
        "sim": {
            "engine": "analytic:metagym.bandits:Bandits (numpy.random global generator; no physics engine)",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "the class defines no seed method of its own and reset() takes no seed "
                         "(metagym/bandits/bandits_env.py:12-83 and :62); the file imports gym.utils.seeding at :10 "
                         "but never calls it; sample_task's served Classical branch draws the task from numpy's "
                         "global generator (:46) and step draws the Bernoulli reward from it (:73), so the same "
                         "actions from a fresh run do not repeat and cap.world.seed.v1 cannot control a run. The "
                         "source states no seeding call.",
            },
            "timestep_ms": 0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "absence of dynamics: an analytic bandit model only, with no rigid-body dynamics, contacts, "
                "actuator or sensor model and no physical noise model; the step's only randomness is the "
                "Bernoulli reward draw with the selected arm's expected gain "
                "(metagym/bandits/bandits_env.py:72-73), which is not a physics step, so F1 is not claimed",
                "the source states no timestep or frame-skip constant (metagym/bandits/bandits_env.py:69-80): "
                "timestep_ms 0 does not mean an instantaneous step, it means upstream defines no fixed interval; "
                "a tick advances no simulated time",
                "no wall-clock pacing: the class contains no sleep (metagym/bandits/bandits_env.py:12-83), so "
                "realtime_factor 0 and clock lockstep; only commands advance the world",
                "reset is partial: reset() sets steps to 0 and need_reset to False but keeps exp_gains and the "
                "numpy random stream (metagym/bandits/bandits_env.py:62-67); the served sim factory installs one "
                "sample_task() task through set_task before the first reset "
                "(metagym/bandits/README.md:37-44) and a reset draws no new task",
                "determinism is none: the class defines no seed method of its own and reset() takes no seed "
                "(metagym/bandits/bandits_env.py:12-83 and :62), and the file imports gym.utils.seeding at :10 but "
                "never calls it; the served Classical task draw and the reward draw use numpy's global generator "
                "(bandits_env.py:46 and :73), so the same actions from a fresh run do not repeat; the bridge's "
                "seed input is applied only to the inherited gym.Env generator on the next reset, which Bandits "
                "never draws from, so cap.world.seed.v1 does not control a run",
                "the observation is empty: observation_space is None (metagym/bandits/bandits_env.py:24) and "
                "step returns None as its observation (metagym/bandits/bandits_env.py:80), so the served world "
                "state carries an empty object",
                "snapshot and restore are not offered: Bandits defines no get_state/set_state "
                "(metagym/bandits/bandits_env.py:12-83)",
                "no physical device is modelled or compared and F3 validation is not claimed",
            ],
        },
    }
