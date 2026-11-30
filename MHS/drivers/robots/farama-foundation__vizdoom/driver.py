"""OpenMHS driver for gh.farama-foundation/vizdoom: the ``VizdoomBasic-v1`` Gymnasium environment.

ViZDoom ships Gymnasium environments registered under the ``vizdoom.gymnasium_wrapper`` package; this package
serves the basic scenario.  A ``GymnasiumDriver`` is configuration only: ``env_id`` names the registered
environment, and the bridge derives the contract from the environment's spaces.  For ``VizdoomBasic-v1`` the
action space is a ``Discrete`` over the combinations of the scenario's three binary buttons with at most one
button pressed, and the observation is a ``Dict`` with the screen image and the game variables (AMMO2).

The device is a simulated game (R0).  There is no hardware backend, no native stop and no operator-required
bound: the only bound is the action space, which the bridge derives from the environment.

``native`` is the card's second confirmed entry symbol, ``VizdoomEnv``: it defines ``reset``, ``step``, ``close``
and the spaces, while the registered entry point ``VizdoomScenarioEnv`` only resolves the scenario config path and
inherits that class.

The ``fake`` backend is the package's own analytic stand-in (fake.py).  A backend name that ``backends`` does not
list (``sim``) is not built by ``GymnasiumDriver.open_native``, which returns ``None``
(``MHS/sdk/src/mhs/driver/families.py:2153-2157``).  ``GymnasiumBridge`` imports ``env_module`` and calls
``gym.make`` (``MHS/sdk/src/mhs/bridge/gymnasium.py:2135-2152``).  That call serves upstream ``VizdoomScenarioEnv``
directly, with ``basic.cfg`` and ``max_buttons_pressed=1`` from the registration and the constructor defaults
``frame_skip=1`` and ``render_mode=None`` (``gymnasium_wrapper/__init__.py:26-34``,
``gymnasium_wrapper/gymnasium_env_defns.py:32-62``).  The subclass defines ``__init__`` only and does not override
``reset``, ``step``, or observation collection.  The Gymnasium wrapper calls ``set_window_visible(False)`` unless
``window_visible`` is passed (``gymnasium_wrapper/base_gymnasium_env.py:150-153``); the binding then sets the
hidden-window and no-X flags (``src/lib/ViZDoomGame.cpp:802-805``).  The controller initializes window hiding off
(``src/lib/ViZDoomController.cpp:132-133``).  The package was run on its real simulator through the public
launcher at default limits twice on 2026-11-30, before and after the corrections.  The later run reached CL3
with the optional SAFE-028 check failing (the stop is software only) while the latch works.  ``sim.lock.json``
is the record of the gate on the real simulator.

The class-level ``fidelity`` attribute describes the fake (F0).  ``fidelity_by_backend["sim"]`` is the contract of
the real ViZDoom environment (F1), so the sim endpoint does not publish the fake's contract (spec 05-fidelity
FID-002).  Every fact cites a line of the clone at the pinned commit
26a9958970a3b1069325cf9e00c4119a69664128.  ``reviewed_by`` stays null.
"""

from mhs.driver import Fact, GymnasiumDriver

BASE = "gymnasium_wrapper/base_gymnasium_env.py"
REGISTRY = "gymnasium_wrapper/__init__.py"
SCENARIO = "scenarios/basic.cfg"
CONSTS = "include/ViZDoomConsts.h"
TIMESTEP_MS = 1000.0 / 35.0


class VizdoomBasic(GymnasiumDriver):
    device_id = "vizdoom-basic"
    device_kind = "world.sim"
    env_id = "VizdoomBasic-v1"
    #: The id is created by the module-level ``register`` call, so the bridge must import this module before
    #: ``gymnasium.make`` (gymnasium_wrapper/__init__.py:30-34).
    env_module = "vizdoom.gymnasium_wrapper"
    native = "vizdoom.gymnasium_wrapper.base_gymnasium_env:VizdoomEnv"
    backends = {"fake": ".fake:FakeVizdoomBasicEnv"}
    display_name = "ViZDoom Basic (Gymnasium)"
    vendor, model = "Farama Foundation", "ViZDoom Basic"
    tags = ["vizdoom", "doom", "gymnasium", "reinforcement-learning", "visual-rl", "simulation"]
    facts = [
        Fact("VizdoomScenarioEnv is defined as a subclass of VizdoomEnv", source="upstream_code",
             ref="gymnasium_wrapper/gymnasium_env_defns.py:32"),
        Fact("VizdoomBasic-v1 is registered with scenario_config_file basic.cfg and max_buttons_pressed 1",
             source="upstream_code", ref=f"{REGISTRY}:30-33"),
        Fact("The registration runs at module import, so gymnasium.make finds VizdoomBasic-v1 only after "
             "vizdoom.gymnasium_wrapper is imported", source="upstream_code", ref=f"{REGISTRY}:30-34"),
        Fact("The wrapper hides the Doom window by default with set_window_visible(False) unless window_visible "
             "is passed", source="upstream_code", ref=f"{BASE}:150-153"),
        Fact("The basic scenario declares three binary buttons: MOVE_LEFT, MOVE_RIGHT and ATTACK",
             source="upstream_code", ref=f"{SCENARIO}:30-35"),
        Fact("With max_buttons_pressed above zero the binary action space is Discrete(len(button_map)), where "
             "button_map holds the button combinations whose pressed count is at most max_buttons_pressed",
             source="upstream_code", ref=f"{BASE}:448-454"),
        Fact("The wrapper forces the screen format to RGB24 when the config selects neither RGB24 nor GRAY8, and "
             "records the channel count: 3 unless the format is GRAY8", source="upstream_code",
             ref=f"{BASE}:173-193"),
        Fact("The screen observation space is a uint8 Box of [screen height, screen width, channels]",
             source="upstream_code", ref=f"{BASE}:493-503"),
        Fact("The basic scenario renders at RES_320X240", source="upstream_code", ref=f"{SCENARIO}:14"),
        Fact("The observation dictionary always carries the screen and carries depth, labels, automap, audio, "
             "notifications and gamevariables only when they are enabled", source="upstream_code",
             ref=f"{BASE}:294-315"),
        Fact("The game variables are a float32 array with one element per available game variable",
             source="upstream_code", ref=f"{BASE}:553-560"),
        Fact("The only game variable enabled by the basic scenario is AMMO2", source="upstream_code",
             ref=f"{SCENARIO}:38"),
        Fact("step returns terminated from the game's episode-finished flag and truncated from its episode-timeout "
             "flag when treat_episode_timeout_as_truncation is true", source="upstream_code",
             ref=f"{BASE}:231-242"),
        Fact("On a terminal step there is no game state and the wrapper returns a zero observation instead",
             source="upstream_code", ref=f"{BASE}:316-324"),
        Fact("The basic scenario sets the living reward to -1", source="upstream_code", ref=f"{SCENARIO}:11"),
        Fact("The basic scenario finishes an episode after an episode_timeout of 300 tics", source="upstream_code",
             ref=f"{SCENARIO}:26-27"),
        Fact("The basic scenario starts an episode after episode_start_time 14 tics", source="upstream_code",
             ref=f"{SCENARIO}:23-24"),
        Fact("A reset seeds DoomGame with an unsigned 32-bit integer drawn from Gymnasium's generator",
             source="upstream_code", ref=f"{BASE}:280-284"),
        Fact("The upstream seed test passes seed 1993 to a helper that compares up to ten identically sampled "
             "actions and can exit early", source="upstream_code",
             ref="tests/test_gymnasium_wrapper.py:331-418"),
        Fact("The basic scenario selects PLAYER mode (scenarios/basic.cfg:40), init leaves that mode synchronous "
             "(src/lib/ViZDoomGame.cpp:88-89), and the engine blocks in the tic-message loop until a tic request "
             "arrives", source="upstream_code", ref="src/vizdoom/src/viz_message_queue.cpp:93-129"),
        Fact("The native binding provides file save/load and read-only state getters. This endpoint has no "
             "configured protocol snapshot/restore: checkpoint_by_backend defaults to empty and this class does "
             "not set it (MHS/sdk/src/mhs/driver/families.py:1923-1925); make_bridge passes that backend's "
             "checkpoint config into the bridge (MHS/sdk/src/mhs/driver/families.py:2186-2190); snapshot_supported "
             "is true only when a checkpoint profile is configured "
             "(MHS/sdk/src/mhs/bridge/gymnasium.py:2206-2214)", source="upstream_code",
             ref="src/lib_python/ViZDoomPythonModule.cpp:661-665"),
        Fact("The default ViZDoom tic rate is 35 tics per second and the default frame time is 1/35 s",
             source="upstream_code", ref=f"{CONSTS}:34-37"),
        Fact("The default frame_skip is 1, so one step advances one frame", source="upstream_code",
             ref=f"{BASE}:67"),
    ]
    safe_state = ("the simulation is frozen: after an e-stop the runtime latch rejects every step and reset "
                  "until mhs.safety.reset clears it, and the last observation stays readable")
    #: The fidelity contract of the model as deployed (spec 05-fidelity section 2).  The model is analytic: it
    #: repeats the contract around the game (spaces, reward, timeout), not the game itself.
    fidelity = {
        "engine": "vizdoom:VizdoomBasic-v1",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) fixes the fake's start state and the dynamics are a fixed counter, so one seed "
                     "and one action sequence repeat the fake's trajectory; upstream seeds DoomGame from "
                     "Gymnasium's generator and this fake uses Python's random.Random, so a seed does not give "
                     "the same trajectory on the two",
        },
        "timestep_ms": TIMESTEP_MS,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "no Doom dynamics: no map, monster, hit detection, damage, weapon, movement physics or death model. "
            "The fake is an analytic stand-in (F0) whose actions only move a marker and decrement ammo, and "
            "terminated is always false",
            "the fake observation is smaller than the device's: an 8 x 8 x 3 screen and a one-element "
            "gamevariables array, where the real screen is 240 x 320 x 3 (basic.cfg:14) and AMMO2 is one "
            "game variable (basic.cfg:38)",
            "the 14-tic episode_start_time (basic.cfg:24) and ViZDoom's per-tic living-reward accounting are "
            "simplified: the fake pays one living reward per step and truncates after 300 steps (basic.cfg:27)",
            "no rendering is implemented and no snapshot or restore is offered; the upstream environment exposes "
            "no get_state/set_state either",
            "the fake was never compared with upstream ViZDoom: the compiled engine extension and gymnasium were "
            "not importable where the gate ran, and the sim backend (gymnasium.make) was not run",
        ],
    }
    #: The real simulator's contract, selected only when the bridge opens ``VizdoomBasic-v1`` itself.  The class
    #: ``fidelity`` above stays the fake's contract; this entry overrides it for ``--backend sim``.  Player side
    #: thrust changes velocity and movement advances position, including blocked moves and wall sliding, so the
    #: level is F1.  One default step is one 1/35 s engine tic.  Reset starts a new episode and clears episode
    #: accounting (gymnasium_wrapper/base_gymnasium_env.py:273-292; src/lib/ViZDoomGame.cpp:143-149,194-202).  The
    #: configured start is 14 engine tics (scenarios/basic.cfg:23-24; src/lib/ViZDoomController.cpp:1238-1242).
    fidelity_by_backend = {
        "sim": {
            "engine": "vizdoom 1.3.1 ZDoom-based Doom engine through VizdoomBasic-v1 "
                      "(CMakeLists.txt:6; README.md:10; gymnasium_wrapper/__init__.py:26-34). "
                      "Player side thrust changes velocity (src/vizdoom/src/p_user.cpp:1661-1667) and movement "
                      "copies that velocity and advances position, including a blocked move and wall sliding "
                      "(src/vizdoom/src/p_mobj.cpp:1785-1788; src/vizdoom/src/p_mobj.cpp:1902-1949; "
                      "src/vizdoom/src/p_map.cpp:2108-2123)",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "seeded",
                "seed_control": "parameter",
                "notes": "reset draws an unsigned 32-bit value from Gymnasium's generator and calls DoomGame.set_seed "
                         "before init or new_episode (gymnasium_wrapper/base_gymnasium_env.py:279-292). set_seed seeds "
                         "the controller generator (src/lib/ViZDoomGame.cpp:606; src/lib/ViZDoomController.cpp:572-575). "
                         "Draws from that generator feed startup and restart (src/lib/ViZDoomController.cpp:1177-1187; "
                         "src/lib/ViZDoomController.cpp:1390-1395; src/lib/ViZDoomController.cpp:397-399). The engine "
                         "installs the seed (src/vizdoom/src/d_main.cpp:2196-2209; src/vizdoom/src/viz_main.cpp:125-130) "
                         "and reseeds every registered game stream (src/vizdoom/src/g_level.cpp:466-475; "
                         "src/vizdoom/src/m_random.cpp:241-247), including the map ACS stream "
                         "(src/vizdoom/src/p_acs.cpp:86; src/vizdoom/src/p_acs.cpp:3224-3231) and the firing stream "
                         "(src/vizdoom/src/p_pspr.cpp:82; src/vizdoom/src/p_pspr.cpp:927-940). The upstream seed test "
                         "passes seed 1993 to a helper that executes up to ten identically sampled actions and can exit "
                         "early (tests/test_gymnasium_wrapper.py:405-418; tests/test_gymnasium_wrapper.py:331-345; "
                         "tests/test_gymnasium_wrapper.py:351-381). Movement uses fixed-point positions "
                         "(src/vizdoom/src/p_mobj.cpp:1734-1736; src/vizdoom/src/p_mobj.cpp:1902-1912). A saved "
                         "eight-step run on two fresh endpoints agreed on observations and state hashes. world.seed "
                         "queues the seed for the next reset without an explicit seed, and a reset with an explicit "
                         "seed leaves the queued seed pending. world.reset(seed=...) supplies that seed directly "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:3215-3224; MHS/sdk/src/mhs/bridge/gymnasium.py:3581-3596).",
            },
            "timestep_ms": TIMESTEP_MS,
            "realtime_factor": 0,
            "clock": "lockstep",
            # full reset: a new episode and cleared counters (base_gymnasium_env.py:273-292;
            # ViZDoomGame.cpp:143-149 and :194-202). The configured start is 14 engine tics
            # (scenarios/basic.cfg:23-24; ViZDoomController.cpp:1238-1242).
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "Basic uses game-rule wall collisions and hitscan damage against a randomly placed stationary "
                "target (src/vizdoom/src/p_mobj.cpp:1912-1927; src/vizdoom/src/p_pspr.cpp:927-940; "
                "scenarios/basic.wad SCRIPTS lump lines 44-55). Observations are the rendered screen and AMMO2 "
                "(scenarios/basic.cfg:14; scenarios/basic.cfg:38). Optional depth, labels, automap, object, sector, "
                "audio and notification buffers default off (src/lib/ViZDoomController.cpp:100-118), and the wrapper "
                "adds depth, labels, automap, audio, notifications and gamevariables only when they are enabled "
                "(gymnasium_wrapper/base_gymnasium_env.py:294-315). "
                "Physical actuator dynamics, sensor noise, and physical-device validation are gaps.",
                "one protocol tick advances one engine tic: the registered constructor forwards frame_skip, whose "
                "default is 1, into make_action (gymnasium_wrapper/gymnasium_env_defns.py:38; "
                "gymnasium_wrapper/gymnasium_env_defns.py:55-61; gymnasium_wrapper/base_gymnasium_env.py:67; "
                "gymnasium_wrapper/base_gymnasium_env.py:232), and the native call advances that many tics "
                "(src/lib/ViZDoomController.cpp:284-317). The default rate is 35 tics per second, so timestep_ms "
                "is 1000/35 (include/ViZDoomConsts.h:34-37).",
                "No wall-clock pacing in the default PLAYER endpoint. A tic request advances the controlled clock, "
                "and human-render pacing is disabled by the default render_mode=None "
                "(scenarios/basic.cfg:40; src/lib/ViZDoomGame.cpp:88-89; "
                "src/vizdoom/src/viz_message_queue.cpp:93-129; src/vizdoom/src/viz_main.cpp:149-159; "
                "src/vizdoom/src/viz_main.cpp:184-191; src/vizdoom/src/viz_main.cpp:259-263; "
                "gymnasium_wrapper/gymnasium_env_defns.py:38-41; gymnasium_wrapper/base_gymnasium_env.py:240-242; "
                "gymnasium_wrapper/base_gymnasium_env.py:381-399).",
                "This endpoint has no configured protocol snapshot/restore. The native binding provides file "
                "save/load and read-only state getters (src/lib_python/ViZDoomPythonModule.cpp:661-665). No "
                "checkpoint profile is declared, so protocol snapshots stay unsupported "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:2206-2214).",
                "on a terminal step the game has no state and the wrapper publishes zero arrays instead of the last "
                "frame (gymnasium_wrapper/base_gymnasium_env.py:316-324)",
            ],
        },
    }
