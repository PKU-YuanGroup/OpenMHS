"""OpenMHS driver for gh.kautenja/nes-py: the NESEnv environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: the bridge derives the contract from the environment's spaces.
``cap.world.step.v1`` takes ``{ticks, action}`` with the action ``{index}`` bounded by the environment's
``Discrete(256)`` button bitmap, ``cap.world.reset.v1`` takes ``{seed, options}`` and ``cap.world.seed.v1``
``{seed}``.  The environment is simulated (R0): there is no hardware backend, no path to a machine and no
operator-required limit.

The upstream ``NESEnv`` is not registered with Gymnasium: callers construct ``NESEnv(rom_path, render_mode=None)``
(``nes_py/nes_env.py:71``).  The ``sim`` backend does that with the clone's SMB1 test ROM.  The ``fake`` backend is
the package's own pure Python stand-in (see fake.py) and does not import the clone.  This workspace checks the fake
backend; the sim factory runs only when that backend is opened.

The class-level ``fidelity`` attribute is the FAKE backend's contract (spec 05-fidelity FID-002): a pure Python
stand-in, not the emulator.  ``fidelity_by_backend["sim"]`` is the real simulator's complete contract, served by
``make_sim_env``: the clone's C++ emulator core.  Every fact cites a line of the clone at the pinned commit
(8d27b099f24a57afaac7339fab7ec0f1f96a59c8); contract values cite the clone where it states them or the SDK bridge
where the bridge owns the behavior, and the gaps say what the source does not state.  This package is model-authored
and unreviewed.
"""

from pathlib import Path

from mhs.driver import Fact, GymnasiumDriver

NES_ENV = "nes_py/nes_env.py"
OBS_DOC = "docs/ml-observation-fast-paths.md"
#: ``create_smb1_instance`` loads this file (nes_py/tests/test_nes_env.py:42-45, rom_file_abs_path.py:16-20).
_ROM_REL = Path("nes_py") / "tests" / "games" / "super-mario-bros-1.nes"
#: The pinned checkout's workspace location; an exported pinned tree may instead be mounted at ``/src``.
_CLONE_REL = Path("robots") / "kautenja" / "nes-py"


def _test_rom() -> str:
    """Absolute path of the SMB1 ROM the upstream tests pass to ``NESEnv``.

    ``create_smb1_instance`` calls ``NESEnv(rom_file_abs_path('super-mario-bros-1.nes'))``
    (``nes_py/tests/test_nes_env.py:42-45``).  That helper joins the tests directory with
    ``games/<name>`` (``nes_py/tests/rom_file_abs_path.py:16-20``).  A non-editable wheel excludes
    ``nes_py/tests`` (``pyproject.toml:64``), so the file is read from the pinned checkout: ``/src``
    when the run exports the commit there, otherwise ``robots/kautenja/nes-py`` beside this package.
    """
    workspace = Path(__file__).resolve().parents[4]
    for clone in (Path("/src"), workspace / _CLONE_REL):
        candidate = clone / _ROM_REL
        if candidate.is_file():
            return str(candidate.resolve())
    raise FileNotFoundError(
        f"{_ROM_REL.as_posix()} is not under /src or {_CLONE_REL.as_posix()}; the installed wheel excludes "
        "nes_py/tests (pyproject.toml:64)")


def make_sim_env(**_options):
    """Build the real ``NESEnv`` the way the clone's application tests do.

    ``render_mode=None`` is the constructor default (``nes_py/nes_env.py:71``).  ``render`` then returns
    without creating an ``ImageViewer`` (``nes_py/nes_env.py:395-396``).  The import stays inside this
    function so the fake backend does not import the clone.
    """
    from nes_py.nes_env import NESEnv

    return NESEnv(_test_rom(), render_mode=None)


class NESPy(GymnasiumDriver):
    device_id = "nes-py"
    native = "nes_py.nes_env:NESEnv"
    backends = {"fake": ".fake:FakeNESEnv", "sim": make_sim_env}
    display_name = "nes-py NES environment"
    vendor, model = "Kautenja", "nes-py"
    tags = ["nes", "emulator", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("NESEnv is a Gymnasium environment (class NESEnv(gym.Env))", source="upstream_code",
             ref=f"{NES_ENV}:48"),
        Fact("The action space is Discrete(256), a bitmap of button press values for the 8 NES buttons",
             source="upstream_code", ref=f"{NES_ENV}:68-69"),
        Fact("The observation space is Box(low=0, high=255, shape=SCREEN_SHAPE_24_BIT, dtype=uint8)",
             source="upstream_code", ref=f"{NES_ENV}:61-66"),
        Fact("The default observation and the rgb_array render are the zero-copy (240, 256, 3) uint8 RGB "
             "screen view", source="vendor_doc", ref=f"{OBS_DOC}:5-6"),
        Fact("The metadata declares the render modes rgb_array and human and render_fps 60", source="upstream_code",
             ref=f"{NES_ENV}:52-55"),
        Fact("reset accepts an optional seed and options, calls super().reset(seed=seed) and the native reset, "
             "and returns the screen and info", source="upstream_code", ref=f"{NES_ENV}:264-291"),
        Fact("step refuses to run in a done environment, advances the emulator by one frame, and returns the "
             "screen, reward, terminated, truncated and info", source="upstream_code", ref=f"{NES_ENV}:313-334"),
        Fact("The base hooks return reward 0, no termination and no truncation unless a subclass overrides them",
             source="upstream_code", ref=f"{NES_ENV}:336-351"),
        Fact("The reward range is unbounded from -inf to inf", source="upstream_code", ref=f"{NES_ENV}:57-58"),
        Fact("seed() is deprecated in favour of reset(seed=...)", source="upstream_code", ref=f"{NES_ENV}:243-260"),
        Fact("close closes the native emulator and any viewer", source="upstream_code", ref=f"{NES_ENV}:374-385"),
        Fact("render returns the screen in rgb_array mode", source="upstream_code", ref=f"{NES_ENV}:415-416"),
        Fact("dump_state and load_state carry an opaque native snapshot and restore it", source="upstream_code",
             ref=f"{NES_ENV}:214-225"),
        Fact("get_action_meanings returns ['NOOP'] for the base class", source="upstream_code",
             ref=f"{NES_ENV}:452-454"),
        Fact("NESEnv(rom_path, render_mode=None) is the constructor; render_mode defaults to None",
             source="upstream_code", ref=f"{NES_ENV}:71"),
        Fact("render returns None when render_mode is None; human mode is what creates the ImageViewer",
             source="upstream_code", ref=f"{NES_ENV}:395-412"),
        Fact("create_smb1_instance builds NESEnv from rom_file_abs_path('super-mario-bros-1.nes')",
             source="upstream_code", ref="nes_py/tests/test_nes_env.py:42-45"),
        Fact("rom_file_abs_path joins the tests directory with games/<filename>",
             source="upstream_code", ref="nes_py/tests/rom_file_abs_path.py:16-20"),
        Fact("The installed wheel excludes nes_py/tests, so the test ROMs are not in the installed package",
             source="upstream_code", ref="pyproject.toml:64"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the frame state is kept and stays readable")
    #: The FAKE backend's contract (spec 05-fidelity section 2): a pure Python stand-in, not the upstream emulator.
    #: Its engine and gaps say what it is and what it leaves out.  The real simulator's complete contract is
    #: ``fidelity_by_backend["sim"]`` below; this mapping is what the default (fake) reference publishes.
    fidelity = {
        # The fake is a direct kinematic stand-in (fake.py) and never calls the upstream emulator core
        # (nes_emu/src/nes_emu/emulator.cpp:115-122).
        "engine": "analytic:FakeNESEnv (pure Python stand-in, no NES emulator core)",
        "fidelity_level": "F0",
        "determinism": {
            # FakeNESEnv.reset accepts a seed at any time, stores it and always returns the same start frame.
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "FakeNESEnv.reset(seed=...) stores the seed and returns the same blank start frame, then the "
                     "fake advances deterministically. The upstream reset also accepts a seed at any time "
                     "(nes_env.py:264-278) but its native reset ignores it (nes_env.py:285); the fake does not "
                     "emulate that emulator.",
        },
        # One fake tick is one placeholder frame.  1000/60 copies the upstream metadata's declared render_fps 60
        # (nes_env.py:52-54) as test data; the fake does not emulate a frame or its duration (fake.py:16-18).
        "timestep_ms": 1000.0 / 60.0,
        # The fake never sleeps or paces against the wall clock.
        "realtime_factor": 0,
        # Only reset and step change the fake state.
        "clock": "lockstep",
        # FakeNESEnv.reset returns the blank start frame.
        "reset": "full",
        # The bridge publishes snapshots only for an explicit checkpoint profile; the fake declares none.
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake is a pure Python stand-in, not the upstream C++ emulator core; it does "
            "not emulate the CPU, PPU, mappers, RAM, controllers or audio, and it returns reward 0 with terminated "
            "and truncated false like the base NESEnv hooks (nes_env.py:336-351); it was not compared with the "
            "upstream environment",
            "the fake returns a 24 x 32 x 3 uint8 stand-in for the real 240 x 256 x 3 NES frame "
            "(docs/ml-observation-fast-paths.md:5-6); the resolution is scaled down to keep receipts small",
            "one fake tick advances one placeholder frame; timestep_ms copies the upstream metadata's render_fps 60 "
            "(nes_env.py:54) as test data and is not a measured or emulated frame duration; no wall-clock pacing is "
            "applied (realtime_factor 0)",
            "snapshot and restore are not offered: the bridge needs an explicit checkpoint profile or "
            "get_state/set_state, and the fake declares neither; the upstream NESEnv has dump_state/load_state "
            "(nes_env.py:214-225), but the bridge does not use them",
            "the upstream constructor requires a .nes ROM (nes_env.py:71); the fake accepts an optional path and "
            "does not read it",
            "no physical device is modelled and nothing was validated against one",
        ],
    }
    #: The REAL simulator's complete contract, served by ``make_sim_env`` (the upstream ``NESEnv``).  It replaces
    #: the fake contract for that backend (shallow merge).  Values cite the clone at the pinned commit where it
    #: states them and the SDK bridge where the served bridge owns the behavior; the gaps say what is not stated.
    fidelity_by_backend = {
        "sim": {
            # NESEnv.step calls NativeEmulator.frame_advance (nes_env.py:317), which calls NES::Emulator::step
            # (nes_py/_native.pyx:440-445; nes_emu/src/nes_emu/emulator.cpp:115-120); the class is Emulator in
            # namespace NES (nes_emu/include/nes_emu/emulator.hpp:23-26).
            "engine": "nes_emu:NES::Emulator",
            # F0: step advances digital CPU and PPU cycles (nes_emu/src/nes_emu/emulator.cpp:80-90 and :115-120);
            # no forces, contacts, actuators or sensors are modelled.
            "fidelity_level": "F0",
            "determinism": {
                # reset accepts a seed at any time (nes_env.py:264 and :278), and cap.world.seed.v1 stores it
                # for the next reset (MHS/sdk/src/mhs/bridge/gymnasium.py:1425-1436); seed() also seeds Gymnasium's
                # generator (nes_env.py:243-262).  The emulator itself has no random source, but the served reset
                # is not a full state reset and the bridge hash counts the episode, so no replay equality is
                # established (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1396 and :1862).
                "kind": "none",
                "seed_control": "parameter",
                "notes": "cap.world.seed.v1 stores a seed for the next reset, so seed_control is parameter, but "
                         "the seed does not select or repeat a native trajectory: reset(seed=...) seeds "
                         "Gymnasium's generator through super().reset (nes_env.py:278), the native reset at "
                         "nes_env.py:285 (emulator.hpp:132) does not read it, and the emulator has no random "
                         "source. The native reset resets only the CPU and PPU and leaves bus RAM and mapper "
                         "state, and the bridge's state hash counts the episode and tick "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1396 and :1862), so no seeded replay equality is "
                         "claimed.",
            },
            # step calls frame_advance once (nes_env.py:313-317; nes_py/_native.pyx:440-445), which runs one
            # emulator frame of 29781 CPU cycles (nes_emu/include/nes_emu/emulator.hpp:30-31 and :134-135).
            # The pinned source states no CPU clock frequency, so it states no wall-clock step duration.
            # metadata.render_fps 60 (nes_env.py:54) paces the play loop (nes_py/play.py:87), not the emulator
            # step; timestep_ms is 0 and the gaps say why.  NESEnv.step applies no frame skip.
            "timestep_ms": 0.0,
            # Nothing in step or the emulator sleeps or paces to the wall clock (nes_env.py:313-334;
            # emulator.cpp:115-120).
            "realtime_factor": 0,
            # Only reset (nes_env.py:264-291) and step (nes_env.py:297-317) advance the emulator; there is no
            # background thread.
            "clock": "lockstep",
            # A fresh served NESEnv initializes _has_backup to false (nes_env.py:117), so reset calls the native
            # reset (nes_env.py:282-285).  That reset only resets the CPU and PPU
            # (nes_emu/include/nes_emu/emulator.hpp:131-132) and leaves the main-bus RAM
            # (nes_emu/include/nes_emu/main_bus.hpp:85-90 and :143-146) and mapper state, so reset is partial.
            "reset": "partial",
            # The gymnasium bridge serves snapshots only for an explicit checkpoint_by_backend profile
            # (MHS/sdk/src/mhs/bridge/gymnasium.py:1013-1015), and this driver declares none.  NESEnv's
            # dump_state/load_state (nes_env.py:214-225) are not configured as the bridge checkpoint getter/setter.
            "snapshot_restore": False,
            "gaps": [
                "absence of dynamics (F0): the emulator advances the 6502 CPU and PPU by CPU cycles, either cycle "
                "by cycle or with instruction batching when the mapper permits "
                "(nes_emu/src/nes_emu/emulator.cpp:80-90 and :115-120); it models digital console state, not "
                "forces, contacts, actuators, sensors or noise",
                "the base NESEnv is not a game: _get_reward returns 0 and _get_terminated/_get_truncated return "
                "False unless a subclass overrides them (nes_env.py:336-351), so a step carries no game reward or "
                "terminal signal",
                "the pinned source does not state the wall-clock step duration: one step is one frame of 29781 "
                "CPU cycles (nes_emu/include/nes_emu/emulator.hpp:30-31 and :134-135; nes_env.py:317; "
                "nes_py/_native.pyx:440-445), but no CPU clock frequency is stated (searched nes_py/ and nes_emu/ "
                "for Hz, MHz and clock), and metadata render_fps 60 (nes_env.py:54) is the playback/render rate "
                "used by nes_py/play.py:87, not the emulator step. timestep_ms is 0 rather than inferring "
                "1000/60 ms",
                "no wall-clock pacing: step calls frame_advance once and returns (nes_env.py:313-334; "
                "nes_py/_native.pyx:440-445); realtime_factor 0 and clock lockstep describe this deployment. The "
                "source states no wall-clock duration for a step",
                "the seed does not reset the emulator: reset(seed=...) seeds Gymnasium's generator "
                "(nes_env.py:278) while the native reset at nes_env.py:285 ignores it; the emulator has no random "
                "source, but the native reset only resets the CPU and PPU (emulator.hpp:132) and leaves bus RAM "
                "and mapper state, and the bridge's state hash counts the episode and tick "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1396 and :1862), so a seeded trajectory is not established",
                "reset is partial: NESEnv.reset calls the native reset when no backup is armed (nes_env.py:117 and "
                ":282-285), and that reset only resets the CPU and PPU (nes_emu/include/nes_emu/emulator.hpp:132); "
                "it does not clear the main-bus RAM (nes_emu/include/nes_emu/main_bus.hpp:85-90 and :143-146) or "
                "mapper state, so after a step a reset does not return the emulator to its constructor state",
                "snapshot and restore are not served: the gymnasium bridge publishes a snapshot only for an "
                "explicit checkpoint_by_backend profile (MHS/sdk/src/mhs/bridge/gymnasium.py:1013-1015), and this "
                "driver declares none; NESEnv exposes dump_state/load_state (nes_env.py:214-225) but they are not "
                "configured as the bridge checkpoint getter/setter",
                "no physical NES console, cartridge or other device is modelled or compared, and F3 validation "
                "against a physical device was not performed",
            ],
        },
    }
