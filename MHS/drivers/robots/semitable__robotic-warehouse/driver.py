"""OpenMHS driver for gh.semitable/robotic-warehouse: the RWARE tiny one-agent environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
``cap.world.*`` contract from the environment's spaces.  The registered ``rware-tiny-1ag-v2`` has a Tuple of one
``Discrete(5)`` action space per agent and a Tuple of one flattened ``Box`` observation per agent, so
``cap.world.step.v1`` takes ``{ticks, action: {items: [index]}}``, ``cap.world.reset.v1`` takes ``{seed, options}``
and ``cap.world.seed.v1`` takes ``{seed}``.  The device is simulated (R0): there is no hardware backend and no
operator-required limit.

The gate does not install or import ``rware`` for the fake backend (it needs gymnasium, numpy, networkx and pyglet),
so the ``fake`` backend is this package's pure Python ``FakeWarehouse`` (fake.py).  The ``sim`` backend is the
package's factory for the real environment: ``_build_sim_warehouse`` imports the registered class
``rware.warehouse:Warehouse`` (the registration entry point at rware/__init__.py:24-26), constructs it with the tiny
one-agent layout arguments the registration supplies (rware/__init__.py:27-38) and wraps it so the per-agent reward
list of ``Warehouse.step`` (rware/warehouse.py:946) becomes the one scalar the Gymnasium bridge carries.  The
registered layout has exactly one agent, so element 0 is that scalar.  ``env_module = "rware"`` remains the
registration-on-import fact for the ``gymnasium.make(env_id)`` fallback a backend the ``backends`` map does not list
would use (rware/__init__.py:3-24); the ``sim`` backend does not need it because its factory builds the class
directly.  The real upstream was not installed, imported or run here: the gate checks the fake, and the
orchestrator's ``--backend sim`` run is what imports the installed ``rware``.  The class-level ``fidelity`` is the
fake backend's own contract (F0): a pure Python discrete grid-world stand-in with no continuous dynamics, no physical
timestep and no wall-clock pacing.  The real simulator's complete contract is ``fidelity_by_backend["sim"]`` (F0): the
upstream ``Warehouse`` is a discrete grid-world state machine in Python/NumPy with no physics engine.  The two
backends publish different contracts even though both model the same grid world.  Every constant and rule cites a
line of the clone at the pinned commit 96fbc64e3eae5fee915e0d390f864fa06ddccd47.  This package is model-authored and
unreviewed: it is checked on the fake backend here.
"""

from mhs.driver import Fact, GymnasiumDriver

WAREHOUSE = "rware/warehouse.py"
REGISTRATION = "rware/__init__.py"


class _SingleAgentReward:
    """The registered one-agent environment, returning its reward list element as the bridge's scalar.

    ``Warehouse.step`` builds ``rewards = np.zeros(self.n_agents)`` and returns ``list(rewards)`` as the second
    element of its five-tuple (rware/warehouse.py:878 and 946).  The Gymnasium bridge carries one ``number`` reward
    (``cap.world.step.v1`` output) and converts it with ``float(...)``, so a list is not accepted.  The registered
    tiny layout has ``n_agents`` 1 (rware/__init__.py:19,31; the ``sim`` factory passes ``n_agents=1`` at
    driver.py:77), which makes element 0 the whole reward.  Everything else
    is forwarded to the real environment object.
    """

    def __init__(self, env):
        self._env = env

    def __getattr__(self, name):
        return getattr(self._env, name)

    def reset(self, **kwargs):
        return self._env.reset(**kwargs)

    def step(self, action):
        observation, rewards, terminated, truncated, info = self._env.step(action)
        return observation, float(rewards[0]), terminated, truncated, info

    def close(self):
        return self._env.close()


def _build_sim_warehouse(**_options):
    """Build ``rware.warehouse:Warehouse`` as the tiny one-agent registration does (``sim`` backend only).

    The registration at rware/__init__.py:24-39 names ``entry_point="rware.warehouse:Warehouse"`` (line 26) and
    supplies the constructor arguments below.  Importing ``rware.warehouse`` also runs ``rware/__init__.py``, whose
    top-level ``register`` calls publish ``rware-tiny-1ag-v2`` (rware/__init__.py:3-24), but the factory builds the
    class directly so no gymnasium wrapper or env checker sits between the bridge and the environment.  The module
    is imported here, never at driver import time: the fake backend runs where ``rware`` is not installed.
    """
    from rware.warehouse import RewardType, Warehouse

    return _SingleAgentReward(Warehouse(
        column_height=8,                       # rware/__init__.py:28
        shelf_rows=1,                          # rware/__init__.py:29; tiny is (1, 3) at rware/__init__.py:8
        shelf_columns=3,                       # rware/__init__.py:30
        n_agents=1,                            # rware/__init__.py:31; one agent
        msg_bits=0,                            # rware/__init__.py:32
        sensor_range=1,                        # rware/__init__.py:33
        request_queue_size=1,                  # rware/__init__.py:34; int(1 * 1)
        max_inactivity_steps=None,             # rware/__init__.py:35
        max_steps=500,                         # rware/__init__.py:36
        reward_type=RewardType.INDIVIDUAL,     # rware/__init__.py:37
    ))


class RwareTiny(GymnasiumDriver):
    device_id = "rware-tiny-1ag"
    env_id = "rware-tiny-1ag-v2"
    env_module = "rware"                          # importing it runs the register call (rware/__init__.py:3-24)
    native = "rware.warehouse:Warehouse"
    backends = {"fake": ".fake:FakeWarehouse", "sim": _build_sim_warehouse}
    display_name = "RWARE tiny warehouse with one agent"
    vendor, model = "Semitable", "rware-tiny-1ag-v2"
    tags = ["rware", "warehouse", "multi-robot", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("Importing rware runs the module-level registration: rware/__init__.py imports register from "
             "gymnasium (line 3) and its top-level loop calls register(id=f\"rware-{size}-{agents}ag{diff}-v2\", "
             "entry_point=\"rware.warehouse:Warehouse\", ...) at line 24, so importing rware makes "
             "rware-tiny-1ag-v2 available to gymnasium.make", source="upstream_code", ref=f"{REGISTRATION}:3-24"),
        Fact("The normal registration loop registers rware-{size}-{agents}ag{diff}-v2 with entry_point "
             "rware.warehouse:Warehouse for the tiny, small, medium and large layouts, the default, easy and hard "
             "difficulties and 1 to 19 agents; for tiny, 1 agent and the default difficulty the id is "
             "rware-tiny-1ag-v2", source="upstream_code", ref=f"{REGISTRATION}:7-39"),
        Fact("The registered tiny layout uses column_height 8, shelf_rows 1, shelf_columns 3, n_agents 1, "
             "msg_bits 0, sensor_range 1, request_queue_size 1, max_inactivity_steps None, max_steps 500 and "
             "individual rewards", source="upstream_code", ref=f"{REGISTRATION}:27-38"),
        Fact("The Action enum has five actions: NOOP=0, FORWARD=1, LEFT=2, RIGHT=3 and TOGGLE_LOAD=4",
             source="upstream_code", ref=f"{WAREHOUSE}:31-36"),
        Fact("The action space is a Tuple with one Discrete(len(Action)) per agent, which is a Tuple of one "
             "Discrete(5) for the registered one-agent layout", source="upstream_code", ref=f"{WAREHOUSE}:255-260"),
        Fact("The Direction enum has four values: UP=0, DOWN=1, LEFT=2 and RIGHT=3", source="upstream_code",
             ref=f"{WAREHOUSE}:39-44"),
        Fact("The default observation space is built by _use_fast_obs: it flattens each per-agent sub-space of the "
             "slow observation space into a Box and returns a Tuple with one Box per agent", source="upstream_code",
             ref=f"{WAREHOUSE}:505-522"),
        Fact("The sensor window of an agent has (1 + 2 * sensor_range) ** 2 cells, which is a 3x3 window at the "
             "registered sensor_range 1", source="upstream_code", ref=f"{WAREHOUSE}:432-437"),
        Fact("The grid height is (column_height + 1) * shelf_rows + 2 and its width is (2 + 1) * shelf_columns + 1; "
             "the goals are the two cells in the middle of the last row", source="upstream_code",
             ref=f"{WAREHOUSE}:294-306"),
        Fact("A reset recreates the shelves, spawns the agents at random grid locations with random directions and "
             "samples the request queue from the shelves using np_random", source="upstream_code",
             ref=f"{WAREHOUSE}:757-799"),
        Fact("step maps each tuple element to an Action and a forward move of an agent carrying a shelf into a "
             "standing shelf is cancelled to NOOP", source="upstream_code", ref=f"{WAREHOUSE}:804-844"),
        Fact("The registration names entry_point rware.warehouse:Warehouse (line 26) and gives the constructor "
             "arguments it uses (lines 27-38); the sim backend builds that class with those arguments",
             source="upstream_code", ref=f"{REGISTRATION}:24-38"),
        Fact("Warehouse.__init__ takes shelf_columns, column_height, shelf_rows, n_agents, msg_bits, sensor_range, "
             "request_queue_size, max_inactivity_steps, max_steps and reward_type as required arguments",
             source="upstream_code", ref=f"{WAREHOUSE}:146-157"),
        Fact("Warehouse.step returns a five-tuple whose reward element is list(rewards), one reward per agent; the "
             "registered layout has one agent, so the sim backend returns element 0 as the bridge's scalar reward",
             source="upstream_code", ref=f"{WAREHOUSE}:944-946"),
        Fact("A requested shelf delivered to a goal is replaced in the request queue by a uniformly sampled shelf "
             "that is not currently requested", source="upstream_code", ref=f"{WAREHOUSE}:905-918"),
        Fact("With RewardType.INDIVIDUAL the agent that delivers a requested shelf to a goal receives +1",
             source="upstream_code", ref=f"{WAREHOUSE}:919-924"),
        Fact("The episode reports done when max_inactivity_steps or max_steps is reached; truncated is always False",
             source="upstream_code", ref=f"{WAREHOUSE}:936-942"),
        Fact("The environment metadata declares the render modes human and rgb_array at 10 frames per second",
             source="upstream_code", ref=f"{WAREHOUSE}:141-143"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fake backend's own contract (FID-002).  fake.py re-implements the clone's discrete state machine and
    #: never calls the upstream Warehouse.step (warehouse.py:804-946), so the level is F0 and the gaps say what the
    #: stand-in leaves out.  The real simulator's complete contract is ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        # Not the upstream environment: upstream steps Warehouse.step (warehouse.py:804-946).
        "engine": "analytic:FakeWarehouse (pure Python stand-in; upstream Warehouse.step not called)",
        "fidelity_level": "F0",
        "determinism": {
            # The fake reseeds Python's random.Random (fake.py:148-174).  Upstream reset(seed) calls
            # gymnasium.Env.reset(seed=seed) (warehouse.py:758-760) and samples from numpy's np_random
            # (warehouse.py:781-800).  cap.world.seed.v1 stores the seed for the next reset.
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset(seed) or cap.world.seed.v1 seeds Python's random.Random, which then draws "
                     "the agent location, direction and request queue (fake.py:148-174); upstream reset(seed) seeds "
                     "numpy's np_random through gymnasium (warehouse.py:758-760) and draws the same quantities from "
                     "it (warehouse.py:781-800), so one seed gives a different trajectory on the two. The fake's "
                     "transitions themselves are deterministic, and cap.world.seed.v1 stores the seed for the next "
                     "reset, so seed_control is parameter",
        },
        # A tick is one discrete transition.  Upstream states no simulated duration: the only timing constant is
        # render_fps 10 for the renderer (warehouse.py:141-143).
        "timestep_ms": 0.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake re-implements the discrete grid-world transitions in pure Python and "
            "never calls the upstream Warehouse.step (warehouse.py:804-946); positions, headings, shelf pick-up "
            "and delivery and episode counters are assigned directly, with no continuous dynamics, forces, "
            "contacts, actuators or sensors (upstream assigns the same quantities directly at warehouse.py:883-891)",
            "the fake samples the agent location and direction and the request queue with Python's random.Random "
            "while upstream draws them from numpy's np_random (warehouse.py:758-760 and 781-800), so one seed gives "
            "different agent positions on the two, and the fake was not compared with a run of the upstream "
            "environment",
            "no wall-clock pacing: realtime_factor 0 and there is no physical timestep, so timestep_ms is 0 and "
            "one tick advances one discrete transition (warehouse.py:933-946); a receipt reports tick, not "
            "simulated milliseconds",
            "the fake has no multi-agent collision graph (networkx at warehouse.py:823-876), rendering "
            "(warehouse.py:948-956) or gymnasium wrapper chain; it implements only the registered one-agent tiny "
            "layout (rware/__init__.py:26-38)",
            "the Gymnasium bridge carries one scalar reward while upstream Warehouse.step returns one reward per "
            "agent as a list (warehouse.py:946); the registered layout has one agent (rware/__init__.py:31), so "
            "both the fake and the sim backend return that single value as a float",
            "snapshot and restore are not offered: the fake has no get_state or set_state, as Warehouse defines "
            "reset, step, render and close (warehouse.py:757, :804, :948 and :958) and no get_state or set_state",
            "no physical warehouse or robot is modelled and the fake was not validated against one: F3 is not "
            "claimed",
        ],
    }
    #: The sim backend's complete contract.  The factory builds the registered ``rware.warehouse:Warehouse``
    #: (rware/__init__.py:24-38) and steps it directly.  Each value cites the pinned upstream line or, where the
    #: bridge owns the behaviour, the SDK line; a value the source does not state is named as not stated in ``gaps``.
    #: engine: Warehouse (warehouse.py:140) is a pure Python/NumPy discrete grid world; the imports are gymnasium,
    #: seeding, networkx and numpy only (warehouse.py:5-8), and Warehouse.step (warehouse.py:804-946) resolves moves
    #: through a networkx directed graph (warehouse.py:823-876); the source names no physics engine.
    #: fidelity_level F0: positions, headings, load state and counters are assigned directly
    #: (warehouse.py:883-891 and :929-946), and delivery and its reward are assigned directly too
    #: (warehouse.py:903-927), with no continuous dynamics, forces or contacts.
    #: determinism none with seed_control parameter: reset(seed) calls gymnasium.Env.reset(seed=seed)
    #: (warehouse.py:758-760), which seeds np_random; the agent locations, directions and request queue are drawn
    #: from it (warehouse.py:781-800) and a delivered shelf's replacement request too (warehouse.py:916).
    #: cap.world.seed.v1 stores the seed for the next reset (MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436,
    #: :1796-1797), so the seed can be set at any time.  No determinism claim is made: the Gymnasium bridge's state
    #: hash counts an incrementing episode and tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397, :1862), so two
    #: seeded resets of one endpoint do not produce identical state hashes.
    #: timestep_ms 0: upstream states no simulated timestep; one step is one discrete transition that increments the
    #: counters by one (warehouse.py:933-946), and metadata render_fps 10 is the render rate only
    #: (warehouse.py:141-143).
    #: realtime_factor 0 and clock lockstep: Warehouse.step does not sleep or pace to the wall clock
    #: (warehouse.py:804-946); the only time.sleep is commented out in __main__ (warehouse.py:1051), and only the
    #: commands reset (warehouse.py:757) and step (warehouse.py:804-946) advance the state.
    #: reset full: reset rebuilds the shelves, agents, request queue and counters (warehouse.py:757-802).
    #: snapshot_restore false: the Gymnasium bridge serves protocol snapshots only with an explicit json_state_v1
    #: checkpoint profile (MHS/sdk/src/mhs/bridge/gymnasium.py:991-1015), and this driver declares no
    #: checkpoint_by_backend; Warehouse defines reset, step, render, close and seed (warehouse.py:757, :804, :948,
    #: :958 and :962) and no get_state or set_state.
    fidelity_by_backend = {
        "sim": {
            "engine": "custom:rware.warehouse:Warehouse (pure Python/NumPy discrete grid world; no physics engine)",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset(seed) calls gymnasium.Env.reset(seed=seed) (warehouse.py:758-760), which seeds "
                         "np_random; the agent locations, directions and request queue are drawn from it "
                         "(warehouse.py:781-800), and a delivered shelf's replacement request is drawn from it too "
                         "(warehouse.py:916). The transitions have no other random source, and cap.world.seed.v1 "
                         "stores the seed for the next reset (MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436, "
                         ":1796-1797), so seed_control is parameter. No determinism claim is made: the bridge's "
                         "state hash counts an incrementing episode and tick (MHS/sdk/src/mhs/bridge/gymnasium.py:"
                         "1388-1397, :1862), so two seeded resets of one endpoint do not produce identical state "
                         "hashes.",
            },
            "timestep_ms": 0.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "no continuous physics: Warehouse.step is a discrete grid-world transition that assigns positions, "
                "headings, shelf pick-up (warehouse.py:883-895) and delivery (warehouse.py:903-927) directly and "
                "resolves moves and collisions through a networkx directed graph (warehouse.py:823-876); it models "
                "no forces, contact dynamics, friction, actuator dynamics or sensor noise, and observations are an "
                "abstract sensor window (warehouse.py:691-719), not a physical sensor model",
                "no simulated timestep is stated: a tick is one discrete transition and the episode counters "
                "increment by one (warehouse.py:933-946), so timestep_ms is 0; metadata render_fps 10 is the "
                "render rate (warehouse.py:141-143), not a physics timestep",
                "no wall-clock pacing (realtime_factor 0): Warehouse.step does not sleep or pace "
                "(warehouse.py:804-946); the only time.sleep is commented out in __main__ (warehouse.py:1051)",
                "the Gymnasium bridge carries one scalar reward while Warehouse.step returns list(rewards) with "
                "one reward per agent (warehouse.py:946); the served tiny layout is built with n_agents 1 "
                "(driver.py:77, matching the registered rware-tiny-1ag-v2 at rware/__init__.py:19,25,31), so "
                "element 0 is the whole reward",
                "snapshot_restore is false: the Gymnasium bridge serves protocol snapshots only with an explicit "
                "json_state_v1 checkpoint profile (MHS/sdk/src/mhs/bridge/gymnasium.py:991-1015), and this driver "
                "declares no checkpoint_by_backend; Warehouse defines reset (warehouse.py:757), step (:804), "
                "render (:948), close (:958) and seed (:962) and no get_state or set_state",
                "no determinism claim: reset(seed) seeds numpy's np_random (warehouse.py:758-760) and the served "
                "draws use it (warehouse.py:781-800 and :916), but the Gymnasium bridge's state hash includes an "
                "incrementing episode counter and the tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397, :1862), "
                "so successive seeded resets of one endpoint do not produce identical state hashes; exact replay, "
                "cross-build equality and the upstream RNG/step determinism were not tested here",
                "the source names no physics engine, simulated timestep or wall-clock pacing constant: the engine "
                "string names the implementation class and the timing fields are 0 because the upstream states no "
                "duration; no value is invented",
                "no physical warehouse, robot or sensor is modelled or was compared: the model is a grid "
                "abstraction and the source states no validation against a physical device, so F3 is not claimed",
            ],
        },
    }
