"""OpenMHS driver for gh.proroklab/vectorizedmultiagentsimulator: the VMAS balance scenario behind its Gymnasium wrapper.

VMAS is a vectorized multi-agent simulator (README.md:26) whose environment factory builds an ``Environment`` from a
scenario and can return it through one of its wrappers (vmas/make_env.py:80-101).  This package serves the
``vmas.simulator.environment.gym.gymnasium:GymnasiumWrapper`` (the card's second entry symbol) for the balance
scenario as a simulated R0 world: ``cap.world.step.v1`` takes ``{ticks, action}`` with a Dict action, one Box per
agent, ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The bridge derives the
action limits from the environment's action space; the wrapper converts the VMAS spaces with shimmy
(vmas/simulator/environment/gym/gymnasium.py:43-44).

The gate cannot import the clone, torch or gym where the fake runs (see fake.py), so the ``fake`` backend is the
package's own pure Python balance stand-in.  Nothing in the clone calls ``gym.register`` or ``gymnasium.register``:
``vmas.make_env`` builds the ``Environment`` and, when ``wrapper`` is None, returns that object
(vmas/make_env.py:80-101).  ``gym.make('vmas:balance')`` therefore raises ``NameNotFound``.  The ``sim`` backend is
``_build_sim_env``, which calls ``vmas.make_env`` for the balance scenario and returns that ``Environment``.
``Environment.step`` accepts a dict keyed by agent name (vmas/simulator/environment/environment.py:354-366).  The
published Box has shape ``(action_size,)`` (environment.py:487) while ``step`` requires ``(num_envs, action_size)``
(environment.py:376-384); with ``num_envs=1`` the wrapper adds that leading 1 and does not change the numbers or the
keys.  The balance reward is the same tensor for every agent (vmas/scenarios/balance.py:223-241); the wrapper returns
that one number.  ``GymnasiumWrapper.step`` is not used: it requires a sequence (vmas/simulator/environment/gym/base.py:94-109).
The import stays inside the factory, so the fake backend never loads the clone.  The sim entry is a callable, so the
lock's string map (fake only) is still what G2 compares.  The package is model-authored and unreviewed; this workspace
checks the fake backend, and the orchestrator's ``--backend sim`` run is the evidence for the real environment.

The class-level ``fidelity`` describes the ``fake`` backend: a pure-Python placeholder Euler stand-in that never takes
VMAS's step, so it is F0.  ``fidelity_by_backend["sim"]`` is the real simulator's complete contract: the step is VMAS's
own PyTorch force/contact solver (``World.step``), F1 rigid-body dynamics with contacts, a native reset seeded by
``Environment._seed`` (no hash-level replay claim because the bridge's state hash includes an episode counter),
100 ms per ``World`` step, no wall-clock pacing, full reset, no snapshot/restore, and no comparison with a physical
device.
"""

from mhs.driver import Fact, GymnasiumDriver

README = "README.md"
INIT = "vmas/__init__.py"
MAKE_ENV = "vmas/make_env.py"
ENV = "vmas/simulator/environment/environment.py"
BASE = "vmas/simulator/environment/gym/base.py"
WRAPPER = "vmas/simulator/environment/gym/gymnasium.py"
BALANCE = "vmas/scenarios/balance.py"
CORE = "vmas/simulator/core.py"
HOLONOMIC = "vmas/simulator/dynamics/holonomic.py"


def _one_env_batch(value):
    """``(action_size,)`` to ``(1, action_size)``.  The values are not changed.

    ``get_agent_action_space`` publishes a Box of shape ``(action_size,)`` (environment.py:487).  ``Environment.step``
    requires ``(num_envs, action_size)`` (environment.py:376-384).  This factory builds ``num_envs=1``.
    """
    shape = getattr(value, "shape", None)
    if shape is not None and len(shape) == 1:
        return value.reshape((1, int(shape[0])))
    return value


def _python_number(value):
    """One element of a length-1 tensor, as a Python number.  A plain number is returned unchanged."""
    item = getattr(value, "item", None)
    if callable(item):
        try:
            value = item()
        except (TypeError, ValueError):
            pass
    return value


class _BalanceEnv:
    """The real balance ``Environment``, with the two conversions the bridge needs.

    ``Environment.step`` takes a dict of actions keyed by agent name (environment.py:354-366) and, when
    ``terminated_truncated`` is set, returns obs, rewards, terminated, truncated and infos (environment.py:300-303).
    Rewards are a dict of the same tensor for every agent (balance.py:223-241).  ``cap.world.step.v1`` carries one
    number and reads terminated and truncated with ``bool``.  The action dict is not rebuilt as a list: each value
    only gains the leading batch axis of 1 that ``step`` requires.  Observations and info are the objects
    ``Environment.step`` returned.
    """

    def __init__(self, env):
        self._env = env

    def __getattr__(self, name):
        return getattr(self._env, name)

    def reset(self, **kwargs):
        return self._env.reset(**kwargs)

    def step(self, action):
        batched = {name: _one_env_batch(value) for name, value in action.items()}
        obs, rews, terminated, truncated, info = self._env.step(batched)
        shared = rews[self._env.agents[0].name]
        return obs, float(_python_number(shared)), bool(_python_number(terminated)), bool(_python_number(truncated)), info


def _build_sim_env(**_options):
    """Build the balance ``Environment`` for the ``sim`` backend.

    The import is inside the factory so the fake backend never imports VMAS.  ``vmas/__init__.py:32`` lists
    ``balance``.  ``make_env`` loads that scenario, constructs an ``Environment`` and returns it when ``wrapper`` is
    None (vmas/make_env.py:80-101).  ``device`` defaults to ``"cpu"`` and ``continuous_actions`` to True
    (vmas/make_env.py:17-18).  ``dict_spaces`` defaults to False, which publishes a Tuple (environment.py:432-435);
    True publishes the Dict keyed by agent name (environment.py:437-441) that ``step`` accepts.  ``num_envs`` is 1
    so the added batch axis matches ``Environment.step`` (environment.py:378-380).  ``terminated_truncated`` defaults
    to False (vmas/make_env.py:26); True makes ``step`` return the five-tuple (environment.py:300-303).  No render
    call is made: pyglet is imported only inside ``Environment.render`` (environment.py:823).
    """
    from vmas import make_env

    env = make_env(
        scenario="balance",
        num_envs=1,
        device="cpu",
        continuous_actions=True,
        dict_spaces=True,
        terminated_truncated=True,
        wrapper=None,
    )
    return _BalanceEnv(env)


class VMASBalance(GymnasiumDriver):
    device_id = "vmas-balance"
    env_id = "vmas:balance"
    native = "vmas.simulator.environment.gym.gymnasium:GymnasiumWrapper"
    #: ``fake`` is this package's stand-in.  ``sim`` calls ``vmas.make_env`` (vmas/make_env.py:80-101) and returns
    #: the real balance ``Environment``.  The sim entry is a callable, so the lock's string entry (``fake`` only)
    #: is still what G2 compares.
    backends = {"fake": ".fake:FakeVMASBalance", "sim": _build_sim_env}
    display_name = "VMAS balance scenario behind the Gymnasium wrapper"
    vendor, model = "ProrokLab", "VMAS balance"
    tags = ["vmas", "multi-agent", "reinforcement-learning", "simulation", "gymnasium", "balance"]
    facts = [
        Fact("VMAS describes itself as a vectorized differentiable simulator designed for efficient MARL benchmarking",
             source="upstream_code", ref=f"{README}:26"),
        Fact("make_env loads the named scenario, constructs an Environment and returns the requested wrapper, or the "
             "Environment itself when wrapper is None", source="upstream_code", ref=f"{MAKE_ENV}:80-101"),
        Fact("The published scenario list includes the name balance", source="upstream_code", ref=f"{INIT}:32"),
        Fact("make_env defaults device to cpu and continuous_actions to True", source="upstream_code",
             ref=f"{MAKE_ENV}:17-18"),
        Fact("make_env defaults dict_spaces to False and terminated_truncated to False", source="upstream_code",
             ref=f"{MAKE_ENV}:22-26"),
        Fact("get_action_space returns a Tuple of per-agent spaces when dict_spaces is false and a Dict keyed by "
             "agent name when dict_spaces is true", source="upstream_code", ref=f"{ENV}:431-441"),
        Fact("A continuous agent action space is a Box whose shape is the agent's action size", source="upstream_code",
             ref=f"{ENV}:474-488"),
        Fact("Environment.step accepts a dict of actions keyed by agent name", source="upstream_code",
             ref=f"{ENV}:354-366"),
        Fact("Environment.step requires each action tensor to have shape (num_envs, action_size)",
             source="upstream_code", ref=f"{ENV}:376-384"),
        Fact("With terminated_truncated set, the step result is obs, rewards, terminated, truncated and infos",
             source="upstream_code", ref=f"{ENV}:300-303"),
        Fact("The balance reward returns the same ground_rew + pos_rew tensor for every agent",
             source="upstream_code", ref=f"{BALANCE}:223-241"),
        Fact("GymnasiumWrapper.step converts its action with _action_list_to_tensor, which requires one action per "
             "agent in a sequence", source="upstream_code", ref=f"{BASE}:94-109"),
        Fact("The Gymnasium wrapper requires gymnasium and shimmy and raises ImportError when either is absent",
             source="upstream_code", ref=f"{WRAPPER}:14-23"),
        Fact("The Gymnasium wrapper serves one vectorized environment only: it asserts num_envs == 1 and "
             "terminated_truncated", source="upstream_code", ref=f"{WRAPPER}:36-42"),
        Fact("GymnasiumWrapper.reset(seed, options) seeds the wrapped Environment and resets environment 0; options is "
             "accepted and not used", source="upstream_code", ref=f"{WRAPPER}:65-75"),
        Fact("GymnasiumWrapper.step converts the per-agent action list, steps the wrapped Environment and returns "
             "obs, rewards, terminated, truncated and info", source="upstream_code", ref=f"{WRAPPER}:51-63"),
        Fact("GymnasiumWrapper converts the wrapped Environment's observation and action spaces with shimmy's "
             "_convert_space", source="upstream_code", ref=f"{WRAPPER}:43-44"),
        Fact("The balance scenario defaults to 3 agents and constructs agent_0, agent_1 and agent_2 with "
             "u_multiplier=0.7", source="upstream_code", ref=f"{BALANCE}:17-39"),
        Fact("An Agent uses Holonomic dynamics by default and takes its action size from the dynamics' "
             "needed_action_size", source="upstream_code", ref=f"{CORE}:929-937"),
        Fact("Holonomic.needed_action_size is 2, so each balance agent has a two-value action", source="upstream_code",
             ref=f"{HOLONOMIC}:9-12"),
        Fact("The default Agent action range u_range is 1.0", source="upstream_code", ref=f"{CORE}:851"),
        Fact("The balance observation concatenates agent position, velocity, package-relative position, "
             "line-relative position, package-goal offset, package velocity, line velocity, line angular velocity and "
             "line rotation", source="upstream_code", ref=f"{BALANCE}:245-256"),
        Fact("World's default simulation timestep dt is 0.1 s", source="upstream_code", ref=f"{CORE}:1095"),
        Fact("The balance scenario constructs the World with gravity (0.0, -0.05) and y_semidim 1 and does not "
             "override dt", source="upstream_code", ref=f"{BALANCE}:33"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the world state is kept and stays readable")
    #: The fake backend's contract (the gate serves this backend).  ``fake.py`` is a pure-Python placeholder Euler
    #: stand-in that never calls VMAS's ``World.step`` (vmas/simulator/core.py:1972-2006 and :2860-2908), so it is
    #: F0: analytic state transitions with no dynamics.  The real simulator's contract is
    #: ``fidelity_by_backend["sim"]``; that entry replaces this one for the sim backend and does not inherit these
    #: gaps.
    fidelity = {
        # Not the VMAS PyTorch solver: the fake integrates its own placeholder Euler step (fake.py:105-126).
        "engine": "analytic:FakeVMASBalance (pure-Python placeholder Euler step; no VMAS PyTorch dynamics)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) reseeds the fake's Python random.Random, which draws the start state "
                     "(fake.py:84-103), and the fake step is deterministic, so the same seed and actions repeat its "
                     "trajectory. Upstream _seed seeds torch, numpy and Python random "
                     "(vmas/simulator/environment/environment.py:311-323), but the fake does not run the upstream "
                     "step, so one seed does not replay a VMAS trajectory here",
        },
        # The fake's placeholder Euler step uses DT_S = 0.1 s (fake.py:33), copied from the upstream World dt
        # default 0.1 s (vmas/simulator/core.py:1095); the fake does not call World.step.
        "timestep_ms": 100.0,
        # The fake step does not sleep; only commands advance its state (fake.py:105-126).
        "realtime_factor": 0,
        "clock": "lockstep",
        # reset(seed) rebuilds every fake scalar and list from the seeded generator (fake.py:84-103).
        "reset": "full",
        # The fake exposes reset and step only, like the served Environment (environment.py:113 and :325); it has no
        # get_state/set_state.
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake applies a placeholder Euler velocity/position increment (fake.py:105-126) "
            "and never calls VMAS's World.step (vmas/simulator/core.py:1972-2006 and :2860-2908); it has no "
            "contact, collision, friction, gravity, joint or actuator forces, so F1 is not claimed for the stand-in",
            "not the upstream PyTorch engine: the fake's start states, transitions and rewards are placeholder test "
            "data (fake.py:27-40) and were never compared with a VMAS run",
            "one scalar reward: the balance reward is the same tensor for every agent "
            "(vmas/scenarios/balance.py:223-241) while cap.world.step.v1 carries a single number; the fake returns "
            "the sum of its placeholder per-agent rewards (fake.py:120-126)",
            "action shape: GymnasiumWrapper.step takes a list of per-agent actions "
            "(vmas/simulator/environment/gym/base.py:94-109) while the bridge sends the Dict action keyed by agent "
            "name (vmas/simulator/environment/environment.py:354-366); the fake accepts both (fake.py:128-144) and "
            "has no vectorized batch dimension",
            "reset: the wrapper calls Environment.reset_at(index=0) "
            "(vmas/simulator/environment/gym/gymnasium.py:65-75); the fake resets its whole scalar state "
            "(fake.py:84-103) and has no vectorized batch dimension",
            "no rendering, lidar, communication channel or snapshot/restore: the fake declares none "
            "(fake.py:62-164), and the served Environment has no get_state/set_state "
            "(vmas/simulator/environment/environment.py:113-130 and :325-400)",
            "timestep_ms 100 is the fake's placeholder DT_S = 0.1 s (fake.py:33), copied from the upstream World dt "
            "default 0.1 s (vmas/simulator/core.py:1095); the fake does not integrate that step",
            "the fake was not compared with the upstream simulator and no physical device is modelled: F3 is not "
            "claimed",
        ],
    }
    #: The real simulator's complete contract.  The sim factory calls ``vmas.make_env(scenario="balance",
    #: num_envs=1, device="cpu", continuous_actions=True, dict_spaces=True, terminated_truncated=True,
    #: wrapper=None)`` (vmas/make_env.py:14-29 and :80-101), so the served object is the real ``Environment``
    #: (vmas/simulator/environment/environment.py:50) for the balance scenario.  Every value below cites the
    #: upstream line that states it, or the SDK bridge line for behavior the clone leaves to the bridge; where
    #: the clone states nothing, the gaps say so instead of inventing a value.
    fidelity_by_backend = {
        "sim": {
            # The step is World.step (vmas/simulator/core.py:1972): VMAS's own PyTorch force/contact solver.  It
            # applies agent forces, friction, gravity and collision forces, then integrates with semi-implicit
            # Euler sub-steps (core.py:1995-2006, :2104-2197, :2294-2771 and :2860-2908).  No separate physics
            # library.
            "engine": "pytorch:vmas.simulator.core.World.step (custom force/contact solver, semi-implicit Euler "
                      "integration)",
            # F1: the served step integrates the rigid-body state with contacts and friction (core.py:1972-2006 and
            # :2860-2908) at the declared timestep.  Contact and actuator fidelity remain gaps, and no actuator,
            # sensor or noise model is claimed, so F2 is not claimed.
            "fidelity_level": "F1",
            "determinism": {
                # The native reset is seeded and the step draws no randomness, but the Gymnasium bridge hashes an
                # episode counter that reset increments, so the served state hashes are not equal across resets;
                # no hash-level determinism kind is claimed.
                "kind": "none",
                "seed_control": "parameter",
                "notes": "Environment.reset(seed) calls _reset (vmas/simulator/environment/environment.py:113-130 "
                         "and :216-217), which calls _seed and seeds torch, numpy and Python random "
                         "(environment.py:311-323); the balance reset then draws the goal, line and package "
                         "positions from that generator (vmas/scenarios/balance.py:86-153). cap.world.seed.v1 "
                         "stores the seed for the next reset, so seed_control is parameter. The balance Agent "
                         "leaves u_noise at its default 0 (vmas/simulator/core.py:850) and obs_noise at None "
                         "(vmas/simulator/core.py:849), so _set_action adds no noise (environment.py:707-718) "
                         "and the balance step makes no random draw (vmas/scenarios/balance.py:223-258); one seed "
                         "and action sequence repeat a trajectory on this CPU deployment. The served bridge's "
                         "state hash also includes an incrementing episode counter "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1391-1397) that reset increments (:1862), so two "
                         "resets of one endpoint with the same seed can return different state hashes for identical "
                         "native trajectories; hash-level replay is not established and the kind is none",
            },
            # World dt defaults to 0.1 s (vmas/simulator/core.py:1095) and substeps to 1 (core.py:1096), so _sub_dt
            # is 0.1 s (core.py:1123-1125), used by the integrator (core.py:2871 and :2880); balance constructs
            # World without overriding either (vmas/scenarios/balance.py:33).
            "timestep_ms": 100.0,
            # Environment.step advances one World.step and returns (environment.py:393-398); it does not sleep.  The
            # only sleep in the clone is a road_traffic pause (vmas/scenarios/road_traffic.py:2416), not the balance
            # scenario.
            "realtime_factor": 0,
            # Time advances only in World.step, called by Environment.step (environment.py:393-398; core.py:1972).
            "clock": "lockstep",
            # Environment.reset resets the scenario world and the step counter for every environment
            # (environment.py:113-130 and :204-220); ``_BalanceEnv.reset`` above forwards to it.
            "reset": "full",
            # The driver declares no checkpoint_by_backend, and the served Environment has reset (environment.py:113)
            # and step (:325) but no get_state/set_state (searched the file); the bridge serves no snapshot/restore.
            "snapshot_restore": False,
            "gaps": [
                "F1 rigid-body dynamics, not F2: contact response is VMAS's own force solver (core.py:2104-2197 and "
                ":2294-2771) with the fixed defaults of the World constructor (core.py:1097-1106), not a validated "
                "contact engine; the balance action is the agent's force scaled by u_multiplier 0.7 "
                "(vmas/scenarios/balance.py:35-40; environment.py:707 and dynamics/holonomic.py:15). The served "
                "balance agents leave u_noise 0 and obs_noise None and declare no sensors (core.py:849-850; "
                "balance.py:35-40), so no actuator, sensor or noise model is active and actuator, sensor and noise "
                "fidelity are not claimed",
                "the served deployment is make_env(scenario='balance', num_envs=1, device='cpu', "
                "continuous_actions=True, dict_spaces=True, terminated_truncated=True, wrapper=None) "
                "(vmas/make_env.py:14-29 and :80-101); the Environment constructor's defaults are num_envs 32 "
                "(vmas/simulator/environment/environment.py:69) and device cpu (:70), and the batched worlds are not "
                "deployed here",
                "no physical device was compared: F3 validation is not claimed",
                "no wall-clock pacing: realtime_factor 0; Environment.step advances one World.step and does not "
                "sleep (environment.py:393-398); the only sleep in the clone is a road_traffic pause "
                "(vmas/scenarios/road_traffic.py:2416), not the balance scenario",
                "snapshot and restore are not offered on this backend: the driver declares no checkpoint_by_backend, "
                "and the pinned Environment defines reset (environment.py:113-130) and step (:325-400) but no "
                "get_state/set_state (searched vmas/simulator/environment/environment.py); the bridge therefore "
                "publishes snapshot_restore false",
                "the pinned source states no wall-clock duration for a reset or a step (searched "
                "vmas/simulator/environment/environment.py and vmas/scenarios/balance.py; the only sleep in the clone "
                "is the road_traffic pause at vmas/scenarios/road_traffic.py:2416), so no wall-clock step duration is "
                "claimed",
                "no rendered, camera, lidar or communication observation is served: the driver never calls "
                "Environment.render (environment.py:752), and the balance scenario declares no camera, lidar, sensor "
                "or communication channel (balance.py:16-84 and :243-258; World dim_c defaults to 0 at core.py:1102)",
                "the reference file is generated on the fake backend, so the action limits it shows are the fake's "
                "placeholder Box (fake.py:43-71), not evidence of the served simulator's action space; the real "
                "continuous action space is a Dict of one Box per agent with shape (action_size,) and u_range 1.0 "
                "(environment.py:431-441 and :474-488; core.py:851)",
                "the pinned reset is seeded (environment.py:113-130, :216-217 and :311-323; balance.py:86-153) and "
                "the balance step draws no random numbers (balance.py:223-258), but the served bridge's state hash "
                "includes an incrementing episode counter (MHS/sdk/src/mhs/bridge/gymnasium.py:1391-1397) that reset "
                "increments (:1862), so two resets of one endpoint with the same seed can produce different state "
                "hashes for identical native trajectories; hash-level replay is not established and determinism.kind "
                "is none",
            ],
        },
    }
