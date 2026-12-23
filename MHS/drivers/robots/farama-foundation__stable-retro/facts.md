# Facts and tags for gh.farama-foundation/stable-retro

Every fact cites its source at commit `e2fdb2a6d39f942d21d5b7f4b3b9929808739eab`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md) or `upstream_code` (`path/in/clone.py:LINE`). The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page. References under
`MHS/` use line numbers from OpenMHS main at `a110d4c8`.

| fact | source | ref |
|---|---|---|
| RetroEnv is a gymnasium.Env subclass that provides a Gym interface to classic video games | upstream_code | stable_retro/retro_env.py:16-21 |
| The environment metadata declares the render modes human and rgb_array and 60.0 video frames per second | upstream_code | stable_retro/retro_env.py:23 |
| The constructor defaults to Actions.FILTERED restricted actions, one player, Observations.IMAGE and render_mode human | upstream_code | stable_retro/retro_env.py:31-36 |
| The buttons of a game come from the emulator core metadata and their count is num_buttons | upstream_code | stable_retro/retro_env.py:128-130 |
| With the default restricted-actions mode the action space is MultiBinary(num_buttons * players) | upstream_code | stable_retro/retro_env.py:154-155 |
| The observation space is Box(low=0, high=255) with the shape of the screen or RAM buffer and dtype uint8 | upstream_code | stable_retro/retro_env.py:157-167 |
| The observation is an RGB image from the emulator screen by default; obs_type RAM returns the RAM buffer instead | upstream_code | stable_retro/retro_env.py:180-188 |
| The default observations are RGB images of the game, and RAM values can be viewed instead | vendor_doc | docs/python.md:35 |
| step advances one emulator frame and returns (observation, reward, bool(done), False, dict(info)) | upstream_code | stable_retro/retro_env.py:236-257 |
| reset accepts seed and options and seeds gymnasium's RNG with super().reset(seed=seed); it restores the initial state, presses no buttons, advances the emulator once and returns (observation, {}) | upstream_code | stable_retro/retro_env.py:259-285 |
| Reward and done come from the game data (current_reward and is_done) and info is lookup_all | upstream_code | stable_retro/retro_env.py:366-373 |
| The screen is cropped to the game's crop_info rectangle and optionally rotation-corrected | upstream_code | stable_retro/retro_env.py:333-351 |
| close deletes the emulator and closes the viewer | upstream_code | stable_retro/retro_env.py:304-309 |
| stable_retro.make() checks the ROM file path and returns RetroEnv(game, state, inttype=inttype, **kwargs) | upstream_code | stable_retro/__init__.py:56-72 |
| make() defaults inttype to Integrations.DEFAULT and passes it to get_romfile_path before it constructs RetroEnv | upstream_code | stable_retro/__init__.py:59-64 |
| get_file_path reads inttype.paths | upstream_code | stable_retro/data/__init__.py:318-326 |
| Integrations.STABLE searches the stable catalog | upstream_code | stable_retro/data/__init__.py:99-127 |
| With fresh defaults, Integrations.DEFAULT searches the same catalog | upstream_code | stable_retro/data/__init__.py:41-127 |
| The README says ROMs are not included and must be obtained and imported, and names one non-commercial Airstriker Genesis ROM included for testing | vendor_doc | README.md:115-132 |
| The emulators are deterministic, so playback of a recorded button sequence gives the same output each time | vendor_doc | docs/python.md:51 |
| The emulator constructor refuses to create a second live emulator in one process | upstream_code | src/retro.cpp:37-39 |
| RetroEnv.__init__ creates the single process-global emulator for the environment | upstream_code | stable_retro/retro_env.py:124 |

Limits: the driver declares none. The only action bound is the environment's own action space, which the Gymnasium
bridge derives at runtime from `MultiBinary(num_buttons * players)`; the button count comes from the emulator core
metadata of the chosen game (`retro_env.py:128-130`, `:154-155`), so no static number is a bound of this device. The
fake's three buttons and 60-element screen are test data, marked `# placeholder` in `fake.py`; its action space is not
copied into a Fact, a Limit or the reference. The gate's derived `action.values` limit is sourced from the fake's own
space for the acceptance run only; the sim backend's space is the real one the host reports.

Fidelity contract: the class-level `fidelity` describes the default backend, the pure Python fake. It is F0 (a
placeholder that loads no libretro core, ROM, savestate or game data; `fake.py:1-20`), deterministic with a parameter
seed the fake accepts and every reset returning the same fixed stand-in frame, timestep 1000/60 ms from the 60.0
frames per second metadata (`retro_env.py:23`) and one frame per step (`retro_env.py:237`), `realtime_factor` 0, clock
`lockstep`, reset `full`, no snapshot and restore. Its gaps say the fake models no console dynamics, core, game data,
ROM, rendering or savestate, that its 60-element flat screen and three buttons are test data, that the seed seeds
gymnasium's RNG rather than the emulator (`retro_env.py:261-267`), and that it was never compared with the upstream
emulator.

The sim backend serves the real upstream environment in the SDK isolated simulator host (`isolated_process_v1`,
`.host:make_env`). Its contract is `fidelity_by_backend["sim"]`: engine Stable Retro 1.0.1 `RetroEnv` over the
vendored Genesis Plus GX core, reporting base version `v1.7.4` (`stable_retro/VERSION.txt:1`,
`pyproject.toml:36-37`, `cores/genesis.json:2-4`, `cores/genesis/libretro/libretro.c:1818-1825`; the version may
carry a Git suffix under `cores/genesis/Makefile.libretro:37-39`), level F1. It claims no determinism (`kind: none`,
`seed_control: none`): reset passes `seed` to Gymnasium and attempts to restore the bundled `Level1` savestate before
advancing one neutral frame (`stable_retro/data/stable/Airstriker-Genesis-v0/metadata.json:2`,
`stable_retro/retro_env.py:259-267,353-362`), and protocol replay equality is unverified. Its timestep is
16.6881545 ms, the Genesis NTSC frame period (262 lines x 3420 M-cycles / 53693175 Hz;
`cores/genesis/core/vdp_ctrl.c:225`, `cores/genesis/core/system.h:60-65`,
`cores/genesis/libretro/libretro.c:1830-1838`). `realtime_factor` is 0, clock `lockstep`, reset `full` (a full
episode reset to the bundled `Level1` savestate, followed by one neutral frame and a scenario-data reset; `seed`
goes to Gymnasium and `options` is unused; `metadata.json:2`, `retro_env.py:80-97,259-285,353-362`), and
`snapshot_restore` is false. Its gaps say the model is Genesis console emulation with joypad input and an RGB
framebuffer and publishes no physical contact, actuator, or sensor model
(`cores/genesis/libretro/libretro.c:2283-2293,2335-2336`, `cores/genesis.json:2-7`,
`retro_env.py:241-252,333-351`); one OpenMHS tick calls `RetroEnv.step` once and advances one Genesis frame without
frame skip, with an Airstriker NTSC frame period of about 16.688 ms (`retro_env.py:236-255`, `src/retro.cpp:47-49`,
`src/emulator.cpp:206-213`, `cores/genesis/libretro/libretro.c:2283-2293`); there is no wall-clock pacing, each
commanded step advances the core synchronously, and construction and reset also advance frames
(`src/retro.cpp:37-49`, `src/emulator.cpp:206-213`, `retro_env.py:124-126,249-255,263-267`); this backend serves
only the bundled `Airstriker-Genesis-v0` (`host.py:30-38`, `README.md:129-132`,
`stable_retro/data/stable/Airstriker-Genesis-v0/rom.md`; the tracked file is a Genesis ROM and its SHA-1 matches
`rom.sha:1`); the emulator exposes native savestates but the isolated host profile does not expose protocol
checkpoint or restore (`src/retro.cpp:51-59,486-494`, `MHS/sdk/docs/sim-host.md:93-98`); and the e-stop is the
host's built-in halt, not an upstream function.

The factory calls the package's own `stable_retro.make("Airstriker-Genesis-v0", ...)` with
`inttype=stable_retro.data.Integrations.STABLE` (`host.py`). The factory selects `Integrations.STABLE` explicitly to use
the bundled stable integration. In a fresh default configuration, `DEFAULT` resolves to the same integration
(`stable_retro/data/__init__.py:41-73,94-127`; `stable_retro/retro_env.py:34,39-44`). The sim runs without a display
(`sim.lock.json`, display setting); the factory passes `rgb_array`, so reset and step skip the human viewer
(`retro_env.py:254-255,282-301`). The sim run builds a clean, case-sensitive export on `linux/amd64`
(`CMakeLists.txt:166-176` probes the uppercase `Makefile` before the libretro subdirectory, the pin tracks a lowercase
`cores/fbneo/makefile` whose first recipe targets MinGW at `:80-81`, and the libretro build links the three tracked
x86-64 zlib objects (`zutil.o`, `trees.o`, `inftrees.o`) through `Makefile.common:292-298` and
`Makefile:525-529,744-757`); see `sim.lock.json` for the platform and install record. The recorded run uses `pip install
.` on Python 3.11 with `source_path: false` and `editable: false`. The clone's `pyproject.toml:1-9` declares
`[build-system]` and `[project]`, and `setup.py:98-100` builds `stable_retro._retro`; see `sim.lock.json` for the
install. No `source-path.txt` is present or appropriate. The sim install adds `numpy<2`. `RetroEnv` imports NumPy
directly (`retro_env.py:6-8`), while upstream's project dependencies omit it (`pyproject.toml:20-24`). See
`sim.lock.json` for the install and resolved environment. The sim install constrains NumPy to `<2` for compatibility
with the vendored pybind11 2.11.1 NumPy C API used to create the RGB array (`src/retro.cpp:62-67`,
`third-party/pybind11/include/pybind11/detail/common.h:12-14`,
`third-party/pybind11/include/pybind11/numpy.h:265-278,1065-1076`); see `sim.lock.json` for the constraint and resolved
version. See `sim.lock.json` for the complete system-package list (`CMakeLists.txt:87-95,306-320,360-367` for Zlib,
pkg-config/libzip and Cap'n Proto; `third-party/libzip/CMakeLists.txt:123-128` for optional BZip2;
`cores/ds/Makefile:81-83` and `cores/ds/src/libretro/libretro-common/include/glsym/rglgen_headers.h:72-73` for the x86
OpenGL link and headers). The host exists because the emulator is a process-global singleton: its constructor refuses a
second live emulator (`src/retro.cpp:37-39`) and `RetroEnv.__init__` creates it (`retro_env.py:124`) until `close`
deletes it (`retro_env.py:304-309`).

Safety: simulated R0 device. The fake backend's e-stop is the runtime's software latch (no native stop exists); after
it no step or reset is accepted until `mhs.safety.reset` clears it, and the fake's state stays readable. The sim
backend's e-stop is the SDK simulation host's built-in halt: the host refuses to advance the simulation, which is not
an upstream function; no step or reset reaches the emulator until `mhs.safety.reset`, and the state stays readable. No
hardware is involved.

Tags: retro, emulator, reinforcement-learning, simulation, gymnasium
