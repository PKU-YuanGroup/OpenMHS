"""OpenMHS driver for gh.confeitohs/arcle: the ARCLE RawARCEnv-v0 environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
whole contract from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with an action shaped
by the environment's Dict action space -- a ``selection`` Box of 0/1 over the grid and an ``operation`` Discrete --
``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The device is simulated (R0):
there is no hardware backend, no native stop and no operator-required limit.

The ``fake`` backend is the package's own pure Python RawARCEnv (fake.py).  The ``sim`` backend is the real upstream:
``_build_sim_env`` imports ``arcle.envs``, whose ``register(...)`` calls create the id (arcle/envs/__init__.py:5-10),
and builds ``ARCLE/RawARCEnv-v0`` with ``gymnasium.make`` and the constructor defaults (arcle/envs/arcenv.py:17).
The returned environment is wrapped only to keep the bridge's view of the action space faithful to the upstream
construction: ``spaces.Box(0, 1, (self.H, self.W))`` (arcle/envs/base.py:134-138) is built from one scalar 0/1 pair,
but gymnasium stores one pair per cell, so the bridge would publish 900 per-cell limits and the conformance suite's
256-element SAFE-014 probe budget would skip.  The wrapper publishes the same single 0..1 bound (the runtime applies
a scalar limit to every cell; the package fake already does the same) and reshapes the bridge's flat 900-value
selection list back to the (30, 30) ``int8`` array the color operation uses as a mask
(arcle/actions/color.py:71-77).  It changes no action value, bound or environment behaviour.  The upstream tree is
installed editable because a normal Poetry wheel cannot package the Mini-ARC submodule's absolute
``flask/bin/python3`` symlink (pyproject.toml:9-10, arcle/arcs/Mini-ARC/flask/pyvenv.cfg:1); the gate reads the pinned
tree at /src.

The class-level ``fidelity`` describes the fake; ``fidelity_by_backend["sim"]`` is the real Gymnasium environment's
contract (spec 05-fidelity FID-002).  Every fact cites a line of the clone at the pinned commit
(311be9db018ed5f17fff2f7891251f965ea7aa2e).  This package is model-authored and unreviewed; no hardware was attached.
"""

from mhs.driver import Fact, GymnasiumDriver

ARCENV = "arcle/envs/arcenv.py"
BASE = "arcle/envs/base.py"


class Box:
    """The upstream selection space's single scalar 0..1 bound, with its shape and dtype.

    The upstream calls ``spaces.Box(0, 1, (self.H, self.W), dtype=np.int8)``
    (arcle/envs/base.py:134-138).  Gymnasium broadcasts the scalar pair to one
    stored pair per cell; this view publishes the same single bound once, so the
    bridge's runtime applies it to every element instead of emitting 900
    per-element limits (the package fake's Box does the same).
    """

    def __init__(self, space):
        self.low = 0
        self.high = 1
        self.shape = tuple(int(item) for item in space.shape)
        self.dtype = getattr(space, "dtype", None)


class Dict:
    """The upstream Dict action space with the selection Box replaced by :class:`Box`."""

    def __init__(self, space):
        self.spaces = {key: (Box(sub) if key == "selection" else sub)
                       for key, sub in space.spaces.items()}


class _SimEnv:
    """Delegating wrapper around the upstream ``RawARCEnv``; it adapts only the bridge's action view.

    reset, step, close and every other attribute are the upstream object's.
    The wrapper's ``action_space`` is :class:`Dict`; the upstream environment's
    own action_space is not touched.  Because the view keeps a scalar 0..1
    bound, the bridge sends the selection as a flat list, which step restores
    to the (H, W) int8 ndarray the color operation uses as a mask
    (arcle/actions/color.py:71-77).  No action value changes.
    """

    def __init__(self, env):
        self._env = env
        self.action_space = Dict(env.action_space)
        self.observation_space = env.observation_space

    def reset(self, seed=None, options=None):
        return self._env.reset(seed=seed, options=options)

    def step(self, action):
        selection = action.get("selection")
        if isinstance(selection, (list, tuple)):
            import numpy

            space = self._env.action_space.spaces["selection"]
            action = dict(action)
            action["selection"] = numpy.asarray(selection, dtype=space.dtype).reshape(space.shape)
        return self._env.step(action)

    def close(self):
        return self._env.close()

    def __getattr__(self, name):
        return getattr(self._env, name)


def _build_sim_env(**_options):
    """Build the registered ``ARCLE/RawARCEnv-v0`` (arcle/envs/__init__.py:5-10) and adapt the bridge's action view."""
    import gymnasium

    import arcle.envs  # noqa: F401 - importing it runs the register(...) calls of arcle/envs/__init__.py:5-10

    return _SimEnv(gymnasium.make("ARCLE/RawARCEnv-v0"))


class RawARC(GymnasiumDriver):
    device_id = "arcle-raw"
    env_id = "ARCLE/RawARCEnv-v0"
    env_module = "arcle.envs"
    native = "arcle.envs.arcenv:RawARCEnv"
    backends = {"fake": ".fake:FakeRawARCEnv", "sim": _build_sim_env}
    display_name = "ARCLE RawARCEnv-v0 (ARC grid environment)"
    vendor, model = "confeitohs", "ARCLE/RawARCEnv-v0"
    tags = ["arc", "arc-agi", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("RawARCEnv's constructor defaults are data_loader ARCLoader(), max_grid_size (30, 30), colors 10 and "
             "max_trial -1", source="upstream_code", ref=f"{ARCENV}:17"),
        Fact("The observation space is a Dict of trials_remain, terminated, input, input_dim, grid and grid_dim",
             source="upstream_code", ref=f"{BASE}:121-131"),
        Fact("The state document carries trials_remain (max_trial), terminated 0, the zero-padded input and grid, "
             "input_dim and grid_dim", source="upstream_code", ref=f"{BASE}:155-166"),
        Fact("The action space is a Dict of a selection Box constructed from scalar bounds 0 and 1 over the (H, W) "
             "grid and an operation Discrete over the operation count", source="upstream_code", ref=f"{BASE}:134-138"),
        Fact("The color operation uses action['selection'] as the (H, W) mask of the grid, so the selection must be "
             "a two-dimensional ndarray", source="upstream_code", ref="arcle/actions/color.py:71-77"),
        Fact("RawARCEnv's operations are ten color operations (0-9), resize_to_answer (10) and submit (11)",
             source="upstream_code", ref=f"{ARCENV}:26-41"),
        Fact("The reward is 1 only when the last operation is submit and the visible grid equals the answer; "
             "otherwise it is 0", source="upstream_code", ref=f"{ARCENV}:51-58"),
        Fact("step applies the operation, increments action_steps, updates info steps and returns the state, "
             "reward, terminated, truncated and info", source="upstream_code", ref=f"{ARCENV}:60-76"),
        Fact("A submit decrements trials_remain, terminates when the grid equals the answer, and terminates when "
             "trials_remain reaches 0", source="upstream_code", ref=f"{BASE}:172-183"),
        Fact("reset passes seed and options to gym.Env.reset, accepts prob_index, subprob_index, adaptation and "
             "reset_on_submit, and draws the problem from the data loader", source="upstream_code",
             ref=f"{BASE}:69-108"),
        Fact("The reset info carries the zero-padded input and answer with their dimensions", source="upstream_code",
             ref=f"{BASE}:145-153"),
        Fact("Importing arcle.envs registers ARCLE/RawARCEnv-v0 with entry point arcle.envs.arcenv:RawARCEnv and "
             "without max_episode_steps", source="upstream_code", ref="arcle/envs/__init__.py:5-10"),
        Fact("reset calls gym.Env.reset(seed=...) but then draws the sub-problem with the global numpy random "
             "generator", source="upstream_code", ref=f"{BASE}:98-104"),
        Fact("Loader.pick uses the global numpy random generator when its rng is None, so reset(seed) does not "
             "select the problem index", source="upstream_code", ref="arcle/loaders/loader.py:45-51"),
        Fact("RawARCEnv.step returns self.truncated", source="upstream_code", ref=f"{ARCENV}:76"),
        Fact("reset sets self.truncated to False", source="upstream_code", ref=f"{BASE}:73"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The class-level fidelity contract describes the fake backend (spec 05-fidelity section 2).  The remaining
    #: fields are written out so the whole contract reads in one place.
    fidelity = {
        "engine": "custom:RawARCEnv pure-Python fake (no physics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake seeds Python's random.Random from reset(seed) or cap.world.seed.v1 and its synthetic "
                     "problem table is deterministic, so the same seed and action sequence repeat a fake trajectory; "
                     "this does not describe the real environment (see fidelity_by_backend['sim'])",
        },
        "timestep_ms": 0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "discrete ARC grid transitions only: no physics, dynamics or continuous time, so timestep_ms is 0 "
            "(the event-driven analytic value) and each tick is one operation",
            "no wall-clock pacing: realtime_factor 0 and ticks never sleep",
            "the fake uses a small synthetic problem table in place of the ARCLoader datasets; the loader, the "
            "pygame/ANSI rendering and the dataset split are not modelled",
            "the fake uses Python lists and random.Random where upstream uses numpy int8 arrays and the global "
            "numpy random generator",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
            "no physical device is modelled and the model was never validated against one",
        ],
    }
    #: The real environment's contract (spec 05-fidelity FID-002).  Importing arcle.envs registers the id
    #: (arcle/envs/__init__.py:5-10); gymnasium.make builds arcle.envs.arcenv:RawARCEnv with its constructor defaults
    #: (arcle/envs/arcenv.py:17).
    fidelity_by_backend = {
        "sim": {
            "engine": "gymnasium:ARCLE/RawARCEnv-v0",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "reset(seed) reaches gym.Env.reset (arcle/envs/base.py:70) and sets np_random, but the "
                         "problem index and the sub-problem are drawn uniformly from numpy's global random "
                         "generator (arcle/loaders/loader.py:49-53 when its rng is None, arcle/envs/base.py:99 "
                         "and :104), which reset(seed) does not seed, so a seed does not reproduce the initial "
                         "problem; the transition model itself is deterministic. Two seeded runs on fresh "
                         "endpoints differed (measured 2026-11-29)",
            },
            "timestep_ms": 0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "no physics or continuous time: each tick applies one discrete ARC operation to the 30x30 int8 grid "
                "(arcle/envs/arcenv.py:17, :60-76; arcle/envs/base.py:126, :129), so timestep_ms is 0 (event-driven "
                "analytic) and realtime_factor is 0 (no wall-clock pacing)",
                "The reset seed does not control default problem or sub-problem selection. With both indices unspecified, "
                "each is drawn from NumPy's global RNG (arcle/loaders/loader.py:47-53, arcle/envs/base.py:87-106)",
                "the default loader is ARCLoader(train=True) (arcle/envs/arcenv.py:17, arcle/loaders/loader.py:66-70) "
                "and reads the training split under arcle/arcs/ARC/data/training (arcle/loaders/loader.py:72-87); "
                "the evaluation split is only loaded with a non-default ARCLoader(train=False)",
                "snapshot and restore are not offered: RawARCEnv/AbstractARCEnv define no get_state or set_state "
                "(arcle/envs/arcenv.py:16-76, arcle/envs/base.py:69-118)",
                "rendering is not exercised: render_mode defaults to None (arcle/envs/arcenv.py:17) and no window "
                "is opened unless the caller passes render_mode='human' (arcle/envs/base.py:185-188)",
                "no physical device is modelled and the model was never validated against one",
            ],
        },
    }
