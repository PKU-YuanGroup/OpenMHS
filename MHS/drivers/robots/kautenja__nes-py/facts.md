# Facts and tags for gh.kautenja/nes-py

Every fact cites its source at commit `8d27b099f24a57afaac7339fab7ec0f1f96a59c8`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md) or `upstream_code` (`path/in/clone.py:LINE`). The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| NESEnv is a Gymnasium environment (class NESEnv(gym.Env)) | upstream_code | nes_py/nes_env.py:48 |
| The action space is Discrete(256), a bitmap of button press values for the 8 NES buttons | upstream_code | nes_py/nes_env.py:68-69 |
| The observation space is Box(low=0, high=255, shape=SCREEN_SHAPE_24_BIT, dtype=uint8) | upstream_code | nes_py/nes_env.py:61-66 |
| The default observation and the rgb_array render are the zero-copy (240, 256, 3) uint8 RGB screen view | vendor_doc | docs/ml-observation-fast-paths.md:5-6 |
| The metadata declares the render modes rgb_array and human and render_fps 60 | upstream_code | nes_py/nes_env.py:52-55 |
| reset accepts an optional seed and options, calls super().reset(seed=seed) and the native reset, and returns the screen and info | upstream_code | nes_py/nes_env.py:264-291 |
| step refuses to run in a done environment, advances the emulator by one frame, and returns the screen, reward, terminated, truncated and info | upstream_code | nes_py/nes_env.py:313-334 |
| The base hooks return reward 0, no termination and no truncation unless a subclass overrides them | upstream_code | nes_py/nes_env.py:336-351 |
| The reward range is unbounded from -inf to inf | upstream_code | nes_py/nes_env.py:57-58 |
| seed() is deprecated in favour of reset(seed=...) | upstream_code | nes_py/nes_env.py:243-260 |
| close closes the native emulator and any viewer | upstream_code | nes_py/nes_env.py:374-385 |
| render returns the screen in rgb_array mode | upstream_code | nes_py/nes_env.py:415-416 |
| dump_state and load_state carry an opaque native snapshot and restore it | upstream_code | nes_py/nes_env.py:214-225 |
| get_action_meanings returns ['NOOP'] for the base class | upstream_code | nes_py/nes_env.py:452-454 |
| NESEnv(rom_path, render_mode=None) is the constructor; render_mode defaults to None | upstream_code | nes_py/nes_env.py:71 |
| render returns None when render_mode is None; human mode is what creates the ImageViewer | upstream_code | nes_py/nes_env.py:395-412 |
| create_smb1_instance builds NESEnv from rom_file_abs_path('super-mario-bros-1.nes') | upstream_code | nes_py/tests/test_nes_env.py:42-45 |
| rom_file_abs_path joins the tests directory with games/<filename> | upstream_code | nes_py/tests/rom_file_abs_path.py:16-20 |
| The installed wheel excludes nes_py/tests, so the test ROMs are not in the installed package | upstream_code | pyproject.toml:64 |

Limits: the driver declares none. The only bounds are derived by the bridge from the environment itself:
`cap.world.step.v1` takes `ticks` from 1 to `max_ticks` (10000 by default) and the action field `action.index` from
0 to 255 from the fake's `Discrete(256)` action space; the reset and seed inputs are non-negative integers. The
device is simulated (R0), so no limit is `operator_required` and no site-limits overlay is needed.

Fidelity contracts (`driver.py`). The class-level `fidelity` describes the FAKE backend: engine
`analytic:FakeNESEnv (pure Python stand-in, no NES emulator core)`, level F0 (it has no emulated CPU, PPU, mapper,
memory or audio dynamics), determinism `seeded` with `seed_control` `parameter` (the fake accepts a seed at any time
and always returns the same start frame), timestep 16.67 ms copied from the upstream metadata's declared `render_fps`
60 (`nes_py/nes_env.py:52-54`) as placeholder test data, `realtime_factor` 0, clock `lockstep`, reset `full`, no
snapshot and restore. Its gaps say what the fake leaves out, that it returns a 24 x 32 x 3 downscale of the real
240 x 256 x 3 frame, and that it was never compared with the upstream environment.

`fidelity_by_backend = {"sim": {...}}` describes the REAL simulator served by `make_sim_env`: engine
`nes_emu:NES::Emulator` (the clone's C++ emulator core; `nes_emu/include/nes_emu/emulator.hpp:23-26`,
`nes_emu/src/nes_emu/emulator.cpp:115-120`), level F0 (it advances digital CPU/PPU cycles,
`nes_emu/src/nes_emu/emulator.cpp:80-90` and `:115-120`; no forces, contacts, actuators or sensors), determinism
`none` with `seed_control` `parameter` (`reset` accepts a seed at any time, `nes_py/nes_env.py:264` and `:278`,
while the native reset at `:285` ignores it and the emulator has no random source; the served reset only resets the
CPU and PPU, `nes_emu/include/nes_emu/emulator.hpp:132`, and the bridge's state hash counts the episode and tick,
`MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1396 and :1862`, so no replay equality is claimed), timestep `0` (the source states
one step is one `frame_advance` of 29781 CPU cycles, `nes_py/nes_env.py:313-317`, `nes_py/_native.pyx:440-445`,
`nes_emu/include/nes_emu/emulator.hpp:30-31` and `:134-135`, but no CPU clock frequency or wall-clock duration;
`render_fps` 60 at `nes_py/nes_env.py:54` is the playback/render rate at `nes_py/play.py:87`, not the step),
`realtime_factor` 0 (no sleep or wall-clock pacing, `nes_py/nes_env.py:313-334`), clock `lockstep` (only reset and
step advance it), reset `partial` (a fresh environment starts with `_has_backup` false, `nes_py/nes_env.py:117`, so
reset calls the native reset, `nes_py/nes_env.py:282-285`; that reset only resets the CPU and PPU,
`nes_emu/include/nes_emu/emulator.hpp:132`, and leaves the main-bus RAM and mapper state,
`nes_emu/include/nes_emu/main_bus.hpp:85-90` and `:143-146`) and `snapshot_restore` false (the bridge serves
snapshots only for an explicit checkpoint profile, `MHS/sdk/src/mhs/bridge/gymnasium.py:1013-1015`; NESEnv's
`dump_state`/`load_state`, `nes_py/nes_env.py:214-225`, are not configured as its getter/setter). Its gaps state
the absence of dynamics, the base class's zero reward and no termination (`nes_py/nes_env.py:336-351`), the
unstated wall-clock step duration with `timestep_ms` 0, the lack of wall-clock pacing, the seed's non-effect on the
native reset and the episode-counting state hash, the partial reset, that snapshot/restore is not served, and that
no physical NES or other device was compared or validated (F3 is not claimed).

The sim backend passes the absolute path of `nes_py/tests/games/super-mario-bros-1.nes`
(`nes_py/tests/test_nes_env.py:42-45`); the installed wheel omits that file (`pyproject.toml:64`). The fake still
accepts an optional path and does not read it.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the frame
state stays readable.

Tags: nes, emulator, reinforcement-learning, simulation, gymnasium
