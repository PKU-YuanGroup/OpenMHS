"""OpenMHS driver for gh.farama-foundation/stable-retro: the RetroEnv Gymnasium environment.

``stable_retro.retro_env:RetroEnv`` is a ``gymnasium.Env`` (``retro_env.py:16``) that turns an emulated classic
console game into a reinforcement-learning environment.  A ``GymnasiumDriver`` is configuration only: the bridge
derives ``cap.world.step.v1`` (``{ticks, action}``), ``cap.world.reset.v1`` (``{seed, options}``) and
``cap.world.seed.v1`` (``{seed}``) from the environment's spaces, so the driver declares no parameters, writes or
limits of its own.  The device is simulated (R0): there is no hardware backend and no stop path to a machine.

Stable Retro registers no Gymnasium environment id; the documented factory is ``stable_retro.make(game)``
(``stable_retro/__init__.py:56-72``).  The upstream also cannot exist twice in one process: the emulator constructor
refuses a second live emulator (``src/retro.cpp:37-39`` reads the single static ``Emulator::isLoaded()``), and
``RetroEnv.__init__`` creates it (``stable_retro/retro_env.py:124``) until ``close`` deletes it
(``stable_retro/retro_env.py:304-309``).  The ``sim`` backend is therefore ``.host:make_env``, built and driven by
the SDK's isolated simulator host (``isolated_process_v1``): every driver gets its own child process, so two
environments never share the process-global emulator.  The host factory imports the installed package and returns
``stable_retro.make("Airstriker-Genesis-v0", inttype=stable_retro.data.Integrations.STABLE,
render_mode="rgb_array")``, the package's own included test ROM (``README.md:129-130``) and the constructor's own
headless render mode (``retro_env.py:23``, ``:36``).  The sim runs without a display (``sim.lock.json``, display
setting).  The factory passes ``rgb_array``, so reset and step skip the human viewer (``retro_env.py:254-255,
282-301``).  The factory selects ``Integrations.STABLE`` explicitly to use the bundled stable integration.  In a
fresh default configuration, ``DEFAULT`` resolves to the same integration (``stable_retro/data/__init__.py:41-73,
94-127``; ``stable_retro/retro_env.py:34,39-44``).  The host's built-in halt is the e-stop: the host refuses to
advance the simulation; that refusal is not an upstream function (``MHS/sdk/docs/sim-host.md:26-42,100-106``).

The sim run builds a clean, case-sensitive export on ``linux/amd64``.  See ``sim.lock.json`` for the platform and
install record.  The recorded run uses ``pip install .`` on Python 3.11 with ``source_path: false`` and ``editable:
false``.  The clone's ``pyproject.toml:1-9`` declares ``[build-system]`` and ``[project]``, and ``setup.py:98-100``
builds ``stable_retro._retro``; see ``sim.lock.json`` for the install.  No ``source-path.txt`` is present or
appropriate.  The sim install adds ``numpy<2``.  ``RetroEnv`` imports NumPy directly (``retro_env.py:6-8``), while
upstream's project dependencies omit it (``pyproject.toml:20-24``).  See ``sim.lock.json`` for the install and resolved
environment.  The sim install constrains NumPy to ``<2`` for compatibility with the vendored pybind11 2.11.1 NumPy C API
used to create the RGB array (``src/retro.cpp:62-67``, ``third-party/pybind11/include/pybind11/detail/common.h:12-14``,
``third-party/pybind11/include/pybind11/numpy.h:265-278,1065-1076``).  See ``sim.lock.json`` for the constraint and
resolved version.  See ``sim.lock.json`` for the complete system-package list (``CMakeLists.txt:87-95,306-320,360-367``;
``third-party/libzip/CMakeLists.txt:123-128``; ``cores/ds/Makefile:81-83`` and
``cores/ds/src/libretro/libretro-common/include/glsym/rglgen_headers.h:72-73``).

The acceptance run serves the package's own pure Python fake (``.fake:FakeRetroEnv``) in this process and the real
upstream in the isolated host.  The fake loads no emulator core, ROM, savestate or game data, so its fidelity
contract is F0; the real emulator's contract is published separately in ``fidelity_by_backend["sim"]`` (F1).  The
fake backend keeps the runtime's software latch; the sim backend's stop is the host's halt.

Every upstream constant and rule cites a line of the clone at the pinned commit
(e2fdb2a6d39f942d21d5b7f4b3b9929808739eab).  References under ``MHS/`` use line numbers from OpenMHS main at
``a110d4c8``.  This package is model-authored and unreviewed: the fake backend is checked in this workspace and the
sim backend is the orchestrator's execution.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "stable_retro/retro_env.py"
INIT = "stable_retro/__init__.py"
DATA = "stable_retro/data/__init__.py"
README = "README.md"
RETRO_CPP = "src/retro.cpp"

#: Sim-host bounds are package choices, not upstream numbers.  ``reset(seed, options)`` is the native signature
#: (retro_env.py:259).  Both reset keywords are retained: the SDK advertises ``seeded`` on the hosted step, reset and
#: seed bindings from the presence of ``seed`` and needs to derive those labels from the selected fidelity contract
#: (MHS/sdk/src/mhs/bridge/gymnasium.py:2054-2059,2927-2974; MHS/sdk/src/mhs/driver/families.py:1766-1768); a
#: package-only change to ``fidelity_by_backend`` leaves them in place.  The sim stop is the SDK host's built-in
#: halt, not an attribute of the environment: RetroEnv has no pause, and close only deletes the emulator and closes
#: the viewer (retro_env.py:304-309; MHS/sdk/docs/sim-host.md:26-42,100-106).  The fake backend is not hosted and
#: keeps the software latch.
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": ["seed", "options"],
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [],
}


class StableRetro(GymnasiumDriver):
    device_id = "stable-retro"
    #: stable-retro registers no gymnasium.make id; the sim backend is the package's own factory
    #: stable_retro.make(game) (stable_retro/__init__.py:56-72), called in the isolated host.
    env_id = None
    native = "stable_retro.retro_env:RetroEnv"
    backends = {"fake": ".fake:FakeRetroEnv", "sim": ".host:make_env"}
    #: The sim bounds are package choices.  They leave room for a cold import, the Genesis core and ROM load, and
    #: the one-frame reset; a step is one emulator frame.  The fake backend has no process profile.
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 600.0, "step_timeout_s": 60.0, "reset_timeout_s": 120.0,
                "close_timeout_s": 60.0, "stop_timeout_s": 5.0, "settle_timeout_s": 60.0},
    }
    display_name = "Stable Retro (Gymnasium console emulation)"
    vendor, model = "Farama Foundation", "RetroEnv"
    tags = ["retro", "emulator", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("RetroEnv is a gymnasium.Env subclass that provides a Gym interface to classic video games",
             source="upstream_code", ref=f"{ENV}:16-21"),
        Fact("The environment metadata declares the render modes human and rgb_array and 60.0 video frames per second",
             source="upstream_code", ref=f"{ENV}:23"),
        Fact("The constructor defaults to Actions.FILTERED restricted actions, one player, Observations.IMAGE and "
             "render_mode human", source="upstream_code", ref=f"{ENV}:31-36"),
        Fact("The buttons of a game come from the emulator core metadata and their count is num_buttons",
             source="upstream_code", ref=f"{ENV}:128-130"),
        Fact("With the default restricted-actions mode the action space is MultiBinary(num_buttons * players)",
             source="upstream_code", ref=f"{ENV}:154-155"),
        Fact("The observation space is Box(low=0, high=255) with the shape of the screen or RAM buffer and dtype "
             "uint8", source="upstream_code", ref=f"{ENV}:157-167"),
        Fact("The observation is an RGB image from the emulator screen by default; obs_type RAM returns the RAM "
             "buffer instead", source="upstream_code", ref=f"{ENV}:180-188"),
        Fact("The default observations are RGB images of the game, and RAM values can be viewed instead",
             source="vendor_doc", ref="docs/python.md:35"),
        Fact("step advances one emulator frame and returns (observation, reward, bool(done), False, dict(info))",
             source="upstream_code", ref=f"{ENV}:236-257"),
        Fact("reset accepts seed and options and seeds gymnasium's RNG with super().reset(seed=seed); it restores "
             "the initial state, presses no buttons, advances the emulator once and returns (observation, {})",
             source="upstream_code", ref=f"{ENV}:259-285"),
        Fact("Reward and done come from the game data (current_reward and is_done) and info is lookup_all",
             source="upstream_code", ref=f"{ENV}:366-373"),
        Fact("The screen is cropped to the game's crop_info rectangle and optionally rotation-corrected",
             source="upstream_code", ref=f"{ENV}:333-351"),
        Fact("close deletes the emulator and closes the viewer", source="upstream_code", ref=f"{ENV}:304-309"),
        Fact("stable_retro.make() checks the ROM file path and returns RetroEnv(game, state, inttype=inttype, "
             "**kwargs)", source="upstream_code", ref=f"{INIT}:56-72"),
        Fact("make() defaults inttype to Integrations.DEFAULT and passes it to get_romfile_path before it constructs "
             "RetroEnv", source="upstream_code", ref=f"{INIT}:59-64"),
        Fact("get_file_path reads inttype.paths", source="upstream_code", ref=f"{DATA}:318-326"),
        Fact("Integrations.STABLE searches the stable catalog", source="upstream_code", ref=f"{DATA}:99-127"),
        Fact("With fresh defaults, Integrations.DEFAULT searches the same catalog", source="upstream_code",
             ref=f"{DATA}:41-127"),
        Fact("The README says ROMs are not included and must be obtained and imported, and names one "
             "non-commercial Airstriker Genesis ROM included for testing",
             source="vendor_doc", ref=f"{README}:115-132"),
        Fact("The emulators are deterministic, so playback of a recorded button sequence gives the same output each "
             "time", source="vendor_doc", ref="docs/python.md:51"),
        Fact("The emulator constructor refuses to create a second live emulator in one process",
             source="upstream_code", ref=f"{RETRO_CPP}:37-39"),
        Fact("RetroEnv.__init__ creates the single process-global emulator for the environment",
             source="upstream_code", ref=f"{ENV}:124"),
    ]
    safe_state = ("The fake backend's e-stop is the runtime software latch: it refuses step and reset after an "
                  "e-stop until mhs.safety.reset clears it, and the fake keeps its state readable. On the sim "
                  "backend the SDK simulation host refuses to advance the simulation (built-in halt); that refusal "
                  "is not an upstream function. No step or reset reaches the emulator until mhs.safety.reset, and "
                  "the simulated state stays readable.")
    #: The fidelity contract of the default (fake) backend: a pure Python stand-in that does not run the emulator.
    #: The real libretro environment the sim backend opens is F1; its contract is published separately in
    #: ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "custom:stable-retro RetroEnv fake (libretro core not loaded)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset accepts seed and is deterministic: every reset returns the same fixed "
                     "stand-in frame. Upstream, reset(seed) seeds gymnasium's RNG (retro_env.py:261) while the "
                     "emulator state comes from the game's savestate (retro_env.py:263-267), and the emulators are "
                     "deterministic for the same actions (docs/python.md:51)",
        },
        # The fake advances one placeholder frame per step; the upstream metadata declares 60.0 frames per second
        # (retro_env.py:23, :237).
        "timestep_ms": 1000.0 / 60.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "kinematic placeholder: the libretro emulator core, ROM, savestate, game data and scenario rules are "
            "not loaded or run, so none of the emulated console's dynamics, collision, scoring or termination is "
            "modelled (retro_env.py:366-373)",
            "the fake returns a flat 60-element uint8 stand-in for an RGB frame; the real screen shape depends on "
            "the emulator core and the game's crop_info (retro_env.py:157-161, 333-351)",
            "the fake's three buttons, score, lives and termination tick are test data (# placeholder in "
            "fake.py), not a game's scenario rules",
            "the seed seeds gymnasium's RNG, not the emulator (retro_env.py:261-267); the fake mirrors a fixed "
            "state and does not draw a random start state",
            "snapshot and restore are not offered: RetroEnv exposes no get_state/set_state, so the bridge reports "
            "snapshot_restore false",
            "no wall-clock pacing: simulated time advances only when a step command arrives (realtime_factor 0)",
            "the fake was never compared with the upstream emulator; the upstream environment was not run here",
        ],
    }
    #: The contract of the real upstream the sim backend opens: the libretro emulator, not the fake.  Selected by
    #: ``fidelity_by_backend``; the class-level contract above stays the default fake's.
    fidelity_by_backend = {
        "sim": {
            # Stable Retro 1.0.1 (stable_retro/VERSION.txt:1; pyproject.toml:36-37) over the vendored Genesis Plus
            # GX core, which reports base version v1.7.4 (cores/genesis.json:2-4;
            # cores/genesis/libretro/libretro.c:1818-1825); the version can carry a Git suffix
            # (cores/genesis/Makefile.libretro:37-39).
            "engine": ("Stable Retro 1.0.1 RetroEnv over the vendored Genesis Plus GX core, reporting base "
                       "version v1.7.4"),
            "fidelity_level": "F1",
            # Reset passes seed to Gymnasium and attempts to restore the bundled Level1 savestate before advancing
            # one neutral frame (stable_retro/retro_env.py:259-267; src/retro.cpp:58-59;
            # stable_retro/data/stable/Airstriker-Genesis-v0/metadata.json:2); protocol replay equality is unverified.
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "Reset passes seed to Gymnasium and attempts to restore the bundled Level1 savestate before "
                         "advancing one neutral frame. Protocol replay equality is unverified.",
            },
            # Airstriker's JUE header at 0x1f0 selects USA/NTSC (cores/genesis/core/loadrom.c:1035-1055,1095-1099);
            # the core frame rate is 53693175 / 262 / 3420 (cores/genesis/core/system.h:60-65;
            # cores/genesis/core/vdp_ctrl.c:225; cores/genesis/libretro/libretro.c:1830-1838), so one frame is
            # 1000 * 262 * 3420 / 53693175 = 16.6881545 ms.
            "timestep_ms": 1000.0 * 262 * 3420 / 53693175,
            "realtime_factor": 0,
            "clock": "lockstep",
            # Full episode reset to the bundled Level1 savestate, followed by one neutral frame and a scenario-data
            # reset; seed goes to Gymnasium and options is unused
            # (stable_retro/data/stable/Airstriker-Genesis-v0/metadata.json:2;
            # stable_retro/retro_env.py:80-97,259-285,353-362).
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "Genesis console emulation with joypad input and an RGB framebuffer. The backend publishes no "
                "physical contact, actuator, or sensor model (cores/genesis/libretro/libretro.c:2283-2293,"
                "2335-2336; cores/genesis.json:2-7; stable_retro/retro_env.py:241-252,333-351)",
                "One OpenMHS tick calls RetroEnv.step once and advances one Genesis frame without frame skip. The "
                "Airstriker NTSC frame period is about 16.688 ms (stable_retro/retro_env.py:236-255; src/retro.cpp:"
                "47-49; src/emulator.cpp:206-213; cores/genesis/libretro/libretro.c:2283-2293)",
                "No wall-clock pacing. During an episode, each commanded step advances the core synchronously. "
                "Construction and reset also advance frames (src/retro.cpp:37-49; src/emulator.cpp:206-213; "
                "stable_retro/retro_env.py:124-126,249-255,263-267)",
                "This backend serves only the bundled Airstriker-Genesis-v0 (host.py:30-38; README.md:129-132; "
                "stable_retro/data/stable/Airstriker-Genesis-v0/rom.md)",
                "The emulator exposes native savestates. The isolated host profile does not expose protocol "
                "checkpoint or restore (src/retro.cpp:51-59,486-494; MHS/sdk/docs/sim-host.md:93-98)",
                "the sim backend runs in the SDK isolated simulator host; the e-stop is that host refusing to "
                "advance the simulation (built-in halt), not an upstream stop (MHS/sdk/docs/sim-host.md:26-42,"
                "100-106)",
            ],
        },
    }
