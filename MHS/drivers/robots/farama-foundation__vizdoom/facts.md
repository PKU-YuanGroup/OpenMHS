# Facts and tags for gh.farama-foundation/vizdoom

Every fact cites its source at commit `26a9958970a3b1069325cf9e00c4119a69664128`. The same facts are written into
`driver.py` (`facts = [...]`); `reference.json` is generated from the driver, not from this page.

`VizdoomBasic-v1` is the Gymnasium environment for the basic scenario (`scenarios/basic.cfg`). A reset seeds
DoomGame, starts an episode and returns the first observation; a step advances one frame (one tic by default) and
returns the reward, the terminated flag from the game and the truncated flag from the game's timeout. The
observation is a dictionary: the screen image plus the game variables (AMMO2), and the other buffers only when
the config enables them.

| fact | source | ref |
|---|---|---|
| VizdoomScenarioEnv is defined as a subclass of VizdoomEnv | upstream_code | gymnasium_wrapper/gymnasium_env_defns.py:32 |
| VizdoomBasic-v1 is registered with scenario_config_file basic.cfg and max_buttons_pressed 1 | upstream_code | gymnasium_wrapper/__init__.py:30-33 |
| The registration runs at module import, so gymnasium.make finds VizdoomBasic-v1 only after vizdoom.gymnasium_wrapper is imported | upstream_code | gymnasium_wrapper/__init__.py:30-34 |
| The wrapper hides the Doom window by default with set_window_visible(False) unless window_visible is passed | upstream_code | gymnasium_wrapper/base_gymnasium_env.py:150-153 |
| The basic scenario declares three binary buttons: MOVE_LEFT, MOVE_RIGHT and ATTACK | upstream_code | scenarios/basic.cfg:30-35 |
| With max_buttons_pressed above zero the binary action space is Discrete(len(button_map)), where button_map holds the button combinations whose pressed count is at most max_buttons_pressed | upstream_code | gymnasium_wrapper/base_gymnasium_env.py:448-454 |
| The wrapper forces the screen format to RGB24 when the config selects neither RGB24 nor GRAY8, and records the channel count: 3 unless the format is GRAY8 | upstream_code | gymnasium_wrapper/base_gymnasium_env.py:173-193 |
| The screen observation space is a uint8 Box of [screen height, screen width, channels] | upstream_code | gymnasium_wrapper/base_gymnasium_env.py:493-503 |
| The basic scenario renders at RES_320X240 | upstream_code | scenarios/basic.cfg:14 |
| The observation dictionary always carries the screen and carries depth, labels, automap, audio, notifications and gamevariables only when they are enabled | upstream_code | gymnasium_wrapper/base_gymnasium_env.py:294-315 |
| The game variables are a float32 array with one element per available game variable | upstream_code | gymnasium_wrapper/base_gymnasium_env.py:553-560 |
| The only game variable enabled by the basic scenario is AMMO2 | upstream_code | scenarios/basic.cfg:38 |
| step returns terminated from the game's episode-finished flag and truncated from its episode-timeout flag when treat_episode_timeout_as_truncation is true | upstream_code | gymnasium_wrapper/base_gymnasium_env.py:231-242 |
| On a terminal step there is no game state and the wrapper returns a zero observation instead | upstream_code | gymnasium_wrapper/base_gymnasium_env.py:316-324 |
| The basic scenario sets the living reward to -1 | upstream_code | scenarios/basic.cfg:11 |
| The basic scenario finishes an episode after an episode_timeout of 300 tics | upstream_code | scenarios/basic.cfg:26-27 |
| The basic scenario starts an episode after episode_start_time 14 tics | upstream_code | scenarios/basic.cfg:23-24 |
| A reset seeds DoomGame with an unsigned 32-bit integer drawn from Gymnasium's generator | upstream_code | gymnasium_wrapper/base_gymnasium_env.py:280-284 |
| The upstream seed test passes seed 1993 to a helper that compares up to ten identically sampled actions and can exit early | upstream_code | tests/test_gymnasium_wrapper.py:331-418 |
| The basic scenario selects PLAYER mode (scenarios/basic.cfg:40), init leaves that mode synchronous (src/lib/ViZDoomGame.cpp:88-89), and the engine blocks in the tic-message loop until a tic request arrives | upstream_code | src/vizdoom/src/viz_message_queue.cpp:93-129 |
| The native binding provides file save/load and read-only state getters. This endpoint has no configured protocol snapshot/restore: checkpoint_by_backend defaults to empty and this class does not set it (MHS/sdk/src/mhs/driver/families.py:1923-1925); make_bridge passes that backend's checkpoint config into the bridge (MHS/sdk/src/mhs/driver/families.py:2186-2190); snapshot_supported is true only when a checkpoint profile is configured (MHS/sdk/src/mhs/bridge/gymnasium.py:2206-2214) | upstream_code | src/lib_python/ViZDoomPythonModule.cpp:661-665 |
| The default ViZDoom tic rate is 35 tics per second and the default frame time is 1/35 s | upstream_code | include/ViZDoomConsts.h:34-37 |
| The default frame_skip is 1, so one step advances one frame | upstream_code | gymnasium_wrapper/base_gymnasium_env.py:67 |

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the
environment (`Discrete(4)` for `VizdoomBasic-v1`: `action.index` 0 to 3, with no source and ref
`action_space of the fake backend .fake:FakeVizdoomBasicEnv`), and `ticks` (1 to `max_ticks`, 10000 by default). The
device is simulated (R0), so no limit is `operator_required`.

Fidelity contract (`driver.py`, `fidelity = {...}`): the class-level contract describes the fake backend: engine
`vizdoom:VizdoomBasic-v1`, level F0 (analytic: a ticking counter and an ammo counter, no Doom dynamics), determinism
`seeded` with `seed_control` `parameter`, timestep 28.57 ms (`include/ViZDoomConsts.h:34-37`: 35 tics per second,
one tic per default step), `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore. The gaps say
what is not modelled, that the fake returns an 8 x 8 x 3 screen where the real one is 240 x 320 x 3, and that it was
not compared with upstream.

`fidelity_by_backend = {"sim": {...}}` is the real environment's contract, so the sim endpoint does not publish the
fake's F0 contract. The engine is vizdoom 1.3.1, a ZDoom-based Doom engine, through `VizdoomBasic-v1`
(`CMakeLists.txt:6`, `README.md:10`, `gymnasium_wrapper/__init__.py:26-34`). The level is F1: player side thrust
changes velocity (`src/vizdoom/src/p_user.cpp:1661-1667`) and movement copies that velocity and advances position,
including a blocked move and wall sliding (`src/vizdoom/src/p_mobj.cpp:1785-1788`, `:1902-1949`,
`src/vizdoom/src/p_map.cpp:2108-2123`). Determinism is
`seeded` with `seed_control` `parameter`. `world.seed` queues the seed for the next reset without an explicit seed,
and a reset with an explicit seed leaves the queued seed pending. `world.reset(seed=...)`
supplies that seed directly (`MHS/sdk/src/mhs/bridge/gymnasium.py:3215-3224`, `:3581-3596`). The wrapper then draws an
unsigned 32-bit value and calls `DoomGame.set_seed` before init or new_episode
(`gymnasium_wrapper/base_gymnasium_env.py:279-292`). `set_seed` seeds the controller generator
(`src/lib/ViZDoomGame.cpp:606`, `src/lib/ViZDoomController.cpp:572-575`). Draws from that generator feed startup and
restart (`src/lib/ViZDoomController.cpp:1177-1187`, `:1390-1395`, `:397-399`). The engine installs the seed
(`src/vizdoom/src/d_main.cpp:2196-2209`, `src/vizdoom/src/viz_main.cpp:125-130`) and reseeds every registered game
stream (`src/vizdoom/src/g_level.cpp:466-475`, `src/vizdoom/src/m_random.cpp:241-247`), including the map ACS stream
(`src/vizdoom/src/p_acs.cpp:86`, `:3224-3231`) and the firing stream (`src/vizdoom/src/p_pspr.cpp:82`, `:927-940`).
The upstream seed test passes seed 1993 to a helper that executes up to ten identically sampled actions and can exit
early (`tests/test_gymnasium_wrapper.py:405-418`, `:331-345`, `:351-381`). Movement uses fixed-point positions
(`src/vizdoom/src/p_mobj.cpp:1734-1736`, `:1902-1912`). A saved eight-step run on two fresh endpoints agreed on
observations and state hashes. The timestep is 28.57 ms (`1000/35`): the registered constructor forwards
`frame_skip`, default 1, into `make_action` (`gymnasium_wrapper/gymnasium_env_defns.py:38`, `:55-61`,
`gymnasium_wrapper/base_gymnasium_env.py:67`, `:232`), and the native call advances that many tics
(`src/lib/ViZDoomController.cpp:284-317`, `include/ViZDoomConsts.h:34-37`). One protocol tick advances one engine
tic. `realtime_factor` is 0 and the clock is `lockstep`. The scenario selects `PLAYER`
(`scenarios/basic.cfg:40`); init leaves that mode synchronous (`src/lib/ViZDoomGame.cpp:88-89`); the engine blocks
in the tic-message loop until a tic request arrives (`src/vizdoom/src/viz_message_queue.cpp:93-129`). Command-driven
time replaces the wall clock in that mode (`src/vizdoom/src/viz_main.cpp:149-159`, `:184-191`, `:259-263`).
Human-render pacing is disabled by the default `render_mode=None` (`gymnasium_wrapper/gymnasium_env_defns.py:38-41`,
`gymnasium_wrapper/base_gymnasium_env.py:240-242`, `:381-399`). Reset is `full`: it starts a new episode and clears
episode accounting (`gymnasium_wrapper/base_gymnasium_env.py:273-292`, `src/lib/ViZDoomGame.cpp:143-149`,
`:194-202`). The configured start advances 14 engine tics (`scenarios/basic.cfg:23-24`,
`src/lib/ViZDoomController.cpp:1238-1242`). There is no protocol snapshot/restore. The native binding provides file
save/load and read-only state getters (`src/lib_python/ViZDoomPythonModule.cpp:661-665`). `checkpoint_by_backend`
defaults to empty and this class does not set it (`MHS/sdk/src/mhs/driver/families.py:1923-1925`); `make_bridge`
passes that backend's checkpoint config into the bridge (`MHS/sdk/src/mhs/driver/families.py:2186-2190`);
`snapshot_supported` is true only when a checkpoint profile is configured
(`MHS/sdk/src/mhs/bridge/gymnasium.py:2206-2214`). The gaps name the scenario's game-rule wall collisions
and hitscan damage against a randomly placed stationary target (`scenarios/basic.wad` SCRIPTS lump lines 44-55 set
speed 0 and health 1), the one-tic step, the absence of wall-clock pacing, the absence of a protocol snapshot, and
the zero observation on a terminal step (`gymnasium_wrapper/base_gymnasium_env.py:316-324`). `GymnasiumBridge`
imports the registration module and calls `gym.make` (`MHS/sdk/src/mhs/bridge/gymnasium.py:2135-2152`);
`GymnasiumDriver.open_native` returns `None` for this backend (`MHS/sdk/src/mhs/driver/families.py:2153-2157`).
The factory serves `VizdoomScenarioEnv` directly. The subclass defines `__init__` only and does not override
`reset`, `step`, or observation collection (`gymnasium_wrapper/gymnasium_env_defns.py:32-62`). The wrapper hides
the window (`gymnasium_wrapper/base_gymnasium_env.py:150-153`); the binding then sets the hidden-window and no-X
flags (`src/lib/ViZDoomGame.cpp:802-805`). The controller initializes window hiding off
(`src/lib/ViZDoomController.cpp:132-133`).

## History

2026-10-30, the original fake-only gate, recorded in `RESULT.json:9`. It passed on the fake backend
(`python3 -m mhs.driver check MHS/drivers/robots/farama-foundation__vizdoom --backend fake`, evidence
`contract_checked`, never an MHS-Device level). No hardware was attached and the sim backend was not run. The
package lock records `authored_by` deepseek-v4.1-flash:1017, run wC-014, and `reviewed_by` null. The same notes
record the claude-opus-5-5 review of 2026-10-30 and the gpt-6 metadata reviews of 2026-11-02 and 2026-11-04.

2026-11-30, the first simulator run. Claude Fable 5.2 authored the sim fidelity values. `reviewed_by` stays null.
The package was run on its real simulator through the public launcher at default limits twice on 2026-11-30,
before and after the corrections. The later run reached CL3 with the optional SAFE-028 check failing (the stop
is software only) while the latch works. `sim.lock.json` is the record of the gate on the real simulator and of
the simulator run made after the corrections.

2026-11-30, the first review and correction round. A read-only review by GPT-6 (Codex) checked 15 sim fidelity
values and found 9 unsupported as cited (`reviewed_by` stays null). grok-4.7 applied that correction round. The
confirmation review of 2026-11-30 accepted with notes. It did not hold the package and did not object to the
fidelity level or to the tick interval; the remaining defects were citation wording. No separate second
correction round changed the package before that confirmation. Neither open question of OpenMHS issue 30 applies
to this package. The question of the level of a model without contact resolution does not apply, because the
model resolves game contacts. The question of `timestep_ms` when a tick is a control call of several physics
steps does not apply, because one protocol tick advances one engine tic.

2026-11-30, grok-4.7 applied this third round (`reviewed_by` stays null). The position update and the
`P_SlideMove` calls are cited, the disabled optional buffer defaults are cited beside the wrapper's observation
assembly, a queued seed applies on the next reset without an explicit seed, and the snapshot fact cites the SDK
checkpoint configuration and capability check.

Safety: simulated R0 game. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch, and the last observation stays readable.

Tags: vizdoom, doom, gymnasium, reinforcement-learning, visual-rl, simulation
