"""OpenMHS driver for gh.farama-foundation/minigrid: the BlockedUnlockPickup environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the whole contract
from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action ``{index}`` bounded by
``Discrete(7)`` (the seven MiniGrid actions of ``minigrid/core/actions.py``), ``cap.world.reset.v1`` takes
``{seed, options}`` and ``cap.world.seed.v1`` ``{seed}``.  The environment is simulated (R0): there is no hardware
backend, no e-stop path to a machine and no operator-required limit.

The card is a driver pack: the repository holds one environment class per file and the card lists five entry symbols.
This package covers the first of them, ``minigrid.envs:BlockedUnlockPickupEnv``, registered as
MiniGrid-BlockedUnlockPickup-v0 (minigrid/__init__.py:17-20); facts.md names the other four classes as not covered.

The gate's ``fake`` backend is the package's own pure Python MiniGrid world (fake.py).  A backend name that
``backends`` does not list (``sim``) is served by ``gymnasium.make(env_id)`` (GymnasiumDriver.open_native); the id is
registered only when the package is imported, so ``env_module = "minigrid"`` makes the bridge import it first
(minigrid/__init__.py:1134 runs the registration at :17-20).  The upstream needs numpy, gymnasium and pygame-ce
(pyproject.toml:27); the sim path was not run here, its evidence is the orchestrator's run.

The class-level ``fidelity`` attribute is the fake backend's own contract (F0): fake.py is a pure Python stand-in and
never calls the upstream transition.  The real simulator's complete contract is ``fidelity_by_backend["sim"]`` (F0):
``MiniGridEnv`` steps a turn-based grid world in Python/NumPy and no physics engine is involved.  Every upstream
constant and rule cites a line of the clone at the pinned commit (b34a5755dbef71e3f1662552259a94b255c1a8bb); the
bridge-owned seed and state-hash behaviour cites MHS/sdk/src/mhs/bridge/gymnasium.py.  This package is
model-authored and unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

ENVFILE = "minigrid/envs/blockedunlockpickup.py"
BASE = "minigrid/minigrid_env.py"
ROOMGRID = "minigrid/core/roomgrid.py"
CONSTANTS = "minigrid/core/constants.py"
ACTIONS = "minigrid/core/actions.py"


class BlockedUnlockPickup(GymnasiumDriver):
    device_id = "minigrid-blocked-unlock-pickup"
    env_id = "MiniGrid-BlockedUnlockPickup-v0"
    env_module = "minigrid"    # importing it runs register_minigrid_envs() at minigrid/__init__.py:1134 (:17-20)
    native = "minigrid.envs:BlockedUnlockPickupEnv"
    backends = {"fake": ".fake:FakeBlockedUnlockPickupEnv"}
    display_name = "MiniGrid BlockedUnlockPickup (MiniGrid-BlockedUnlockPickup-v0)"
    vendor, model = "Farama Foundation", "MiniGrid-BlockedUnlockPickup-v0"
    tags = ["minigrid", "gridworld", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("BlockedUnlockPickupEnv is registered as MiniGrid-BlockedUnlockPickup-v0 with the entry point "
             "minigrid.envs:BlockedUnlockPickupEnv", source="upstream_code", ref="minigrid/__init__.py:17-20"),
        Fact("The module body calls register_minigrid_envs() when minigrid is imported, so the registered id exists "
             "only after that import", source="upstream_code", ref="minigrid/__init__.py:1134"),
        Fact("The seven actions are left 0, right 1, forward 2, pickup 3, drop 4, toggle 5 and done 6",
             source="upstream_code", ref=f"{ACTIONS}:6-20"),
        Fact("The action space is Discrete(len(actions)), i.e. Discrete(7)", source="upstream_code",
             ref=f"{BASE}:63"),
        Fact("The observation space is a Dict of image = Box(low=0, high=255, shape=(agent_view_size, "
             "agent_view_size, 3), dtype=uint8), direction = Discrete(4) and the mission space", source="upstream_code",
             ref=f"{BASE}:72-83"),
        Fact("agent_view_size defaults to 7", source="upstream_code", ref=f"{BASE}:42"),
        Fact("The direction is 0 right, 1 down, 2 left, 3 up (DIR_TO_VEC), and the direction string map is "
             "'>', 'V', '<', '^'", source="upstream_code", ref=f"{CONSTANTS}:48-57"),
        Fact("Each tile is encoded as (OBJECT_IDX, COLOR_IDX, STATE) and the door STATE is 0 open, 1 closed, "
             "2 locked", source="upstream_code", ref=f"{ENVFILE}:41-47"),
        Fact("OBJECT_TO_IDX maps unseen 0, empty 1, wall 2, floor 3, door 4, key 5, ball 6, box 7, goal 8, lava 9, "
             "agent 10; COLOR_TO_IDX maps red 0, green 1, blue 2, purple 3, yellow 4, grey 5", source="upstream_code",
             ref=f"{CONSTANTS}:20-37"),
        Fact("step increments step_count and then branches on the action: left decrements the direction, right "
             "increments it, forward moves when the front cell is empty or can be overlapped, pickup and drop move "
             "an object, toggle activates the front cell, and the done action does nothing",
             source="upstream_code", ref=f"{BASE}:525-582"),
        Fact("The episode is truncated when step_count reaches max_steps", source="upstream_code",
             ref=f"{BASE}:587-588"),
        Fact("The success reward is 1 - 0.9 * (step_count / max_steps)", source="upstream_code", ref=f"{BASE}:245"),
        Fact("BlockedUnlockPickupEnv ends the episode when the agent picks up the target box, with the success "
             "reward", source="upstream_code", ref=f"{ENVFILE}:107-115"),
        Fact("The room grid is (room_size - 1) * num_rows + 1 high and (room_size - 1) * num_cols + 1 wide",
             source="upstream_code", ref=f"{ROOMGRID}:89-90"),
        Fact("BlockedUnlockPickupEnv uses two rooms of size 6 (num_rows 1, num_cols 2, so a 6 x 11 grid) and "
             "max_steps = 16 * room_size**2 when it is not given", source="upstream_code",
             ref=f"{ENVFILE}:72-83"),
        Fact("The generated grid puts a box in the right room, a locked door between the rooms, a ball that blocks "
             "the door, a key in the left room and the agent in the left room", source="upstream_code",
             ref=f"{ENVFILE}:89-105"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the world state is kept and stays readable")
    #: The fake backend's own contract (FID-002).  fake.py re-implements the grid transitions in plain Python and
    #: never calls the upstream step, so the level is F0 and the gaps say what the stand-in leaves out.  The real
    #: simulator's complete contract is ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        # Not the upstream environment: upstream steps MiniGridEnv.step (minigrid/minigrid_env.py:525-595).
        "engine": "analytic:FakeBlockedUnlockPickupEnv (pure Python stand-in; upstream MiniGridEnv.step not called)",
        "fidelity_level": "F0",
        "determinism": {
            # The fake reseeds Python's random.Random (fake.py:118-120).  Upstream reset(seed) calls
            # gymnasium.Env.reset(seed=seed) (minigrid/minigrid_env.py:125) and draws from numpy's generator
            # (minigrid/minigrid_env.py:247-310).  cap.world.seed.v1 stores the seed for the next reset.
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake reseeds Python's random.Random from reset(seed); upstream reset(seed) seeds numpy's "
                     "generator through gymnasium.Env.reset (minigrid/minigrid_env.py:125) and draws the world from "
                     "it (minigrid/minigrid_env.py:247-310), so the same seed gives different worlds on the two. "
                     "cap.world.seed.v1 stores the seed for the next reset, so seed_control is parameter",
        },
        # A tick is one turn.  Upstream states no simulated duration: the only timing constant is render_fps 10
        # for the human renderer (minigrid/minigrid_env.py:31 and :787).
        "timestep_ms": 0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake re-implements the grid transitions in plain Python (fake.py) and never "
            "calls the upstream step (minigrid/minigrid_env.py:525-595); no rigid-body dynamics, contacts, "
            "actuators, sensors or noise are modelled",
            "the world is one fixed 6 x 11 two-room layout (fake.py:167-186) instead of the upstream freshly "
            "generated RoomGrid (minigrid/envs/blockedunlockpickup.py:89-105); it was never compared with a run of "
            "the upstream environment (the upstream needs numpy, gymnasium and pygame-ce, which the gate does not "
            "have)",
            "the image is encoded with the clone's constants (7 x 7 x 3, OBJECT_TO_IDX/COLOR_TO_IDX/STATE_TO_IDX), "
            "but the agent's view is fully visible: no view-slicing occlusion (process_vis) and no partial "
            "observability behind walls is modelled (minigrid/minigrid_env.py:597-640)",
            "the fake draws the mission colour from Python's random.Random while upstream draws the box colour from "
            "numpy's seeded generator (minigrid/envs/blockedunlockpickup.py:93 and :105), so the text has the same "
            "form but a different colour for a seed",
            "the clone exposes no get_state/set_state (it has a state hash only, minigrid/minigrid_env.py:159-169), "
            "so snapshot and restore are not offered and determinism is 'seeded', not 'exact'",
            "no simulated timestep is modelled: a tick is one turn, timestep_ms is 0, and no wall-clock pacing is "
            "claimed (realtime_factor 0)",
            "rendering is not modelled and no physical device is modelled; nothing was validated against a device",
        ],
    }
    #: The sim backend's complete contract.  The upstream steps itself in MiniGridEnv.step
    #: (minigrid/minigrid_env.py:525-595), a turn-based Python/NumPy grid world with no physics engine; the class is
    #: a gymnasium.Env (minigrid/minigrid_env.py:24).  F0: positions and state transitions are modelled directly, so
    #: the level table claims no rigid-body dynamics or contacts (MHS/spec/05-fidelity.md section 2.3).
    #: determinism none: reset calls gymnasium.Env.reset(seed=seed) (minigrid/minigrid_env.py:125), which seeds
    #: self.np_random, and every _gen_grid draw uses it (minigrid/envs/blockedunlockpickup.py:89-105;
    #: minigrid/minigrid_env.py:247-310; minigrid/core/roomgrid.py:123-179,313-329); step draws no random number
    #: (minigrid/minigrid_env.py:525-595).  cap.world.seed.v1 stores the seed for the next reset
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436,1796-1802).  No seeded determinism is claimed: the bridge
    #: state_hash counts the episode and tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1394) and reset increments the
    #: episode (:1862), so successive resets or a second session on one endpoint do not compare.
    #: timestep_ms 0: upstream states no simulated timestep; a tick is one turn and the only timing constant is
    #: metadata render_fps 10 for the human renderer (minigrid/minigrid_env.py:31 and :787).  realtime_factor 0 and
    #: clock lockstep: MiniGridEnv.step advances the world synchronously and contains no sleep or clock tick
    #: (minigrid/minigrid_env.py:525-595); the only clock tick is in the human renderer (:43,744,787), which the
    #: served render_mode None does not call.
    #: reset full: reset regenerates the grid and clears carrying and step_count (minigrid/minigrid_env.py:119-157).
    #: snapshot_restore false: the clone has hash() (minigrid/minigrid_env.py:159-169), no get_state/set_state.
    fidelity_by_backend = {
        "sim": {
            "engine": "custom:minigrid.MiniGridEnv (Python/NumPy turn-based grid world; no physics engine)",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset calls gymnasium.Env.reset(seed=seed) (minigrid/minigrid_env.py:125), which seeds "
                         "self.np_random, and every _gen_grid draw uses it "
                         "(minigrid/envs/blockedunlockpickup.py:89-105; minigrid/minigrid_env.py:247-310; "
                         "minigrid/core/roomgrid.py:123-179,313-329); step draws no random number "
                         "(minigrid/minigrid_env.py:525-595). cap.world.seed.v1 stores the seed for the next reset "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436,1796-1802), so seed_control is parameter. "
                         "No seeded determinism is claimed: the bridge state_hash counts the episode and tick "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1394) and reset increments the episode (:1862), so "
                         "successive resets or a second session on one endpoint do not produce identical "
                         "state_hash sequences",
            },
            "timestep_ms": 0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "no physics: MiniGridEnv.step is a turn-based grid transition (minigrid/minigrid_env.py:525-595) "
                "and models no rigid-body dynamics, contacts, gravity, actuators, sensors or noise; positions and "
                "state transitions are set directly",
                "no simulated timestep is stated: a tick is one turn and timestep_ms is 0; the only timing constant "
                "is metadata render_fps 10 for the human renderer (minigrid/minigrid_env.py:31 and :787), which "
                "does not define simulated time",
                "no wall-clock pacing (realtime_factor 0): step advances the world synchronously and contains no "
                "sleep or clock tick (minigrid/minigrid_env.py:525-595); only reset and step touch step_count "
                "(minigrid/minigrid_env.py:149,528), and the only clock tick is the human renderer "
                "(minigrid/minigrid_env.py:43,744,787), which the served render_mode None does not call",
                "rendering (human or rgb_array) is not part of the served step: the step returns the 7 x 7 x 3 "
                "encoded image with the upstream view slicing and process_vis occlusion "
                "(minigrid/minigrid_env.py:597-642), and no camera or display is modelled",
                "snapshot_restore is false: the clone defines hash() (minigrid/minigrid_env.py:159-169) and no "
                "get_state/set_state",
                "no physical device is modelled or was compared: the simulator has no hardware counterpart, so F3 "
                "is not claimed",
            ],
        },
    }
