"""OpenMHS driver for gh.kautenja/gym-super-mario-bros: the SuperMarioBros-v0 NES environment.

A GymnasiumDriver is configuration only: ``env_id`` names the registered environment and the bridge derives the
whole contract from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with the action
``{index}`` bounded by the NES joypad ``Discrete(256)``; ``cap.world.reset.v1`` takes ``{seed, options}`` and
``cap.world.seed.v1`` ``{seed}``.  The device is simulated (R0): there is no hardware backend, no e-stop path to a
machine and no operator-required limit.

The ``fake`` backend is this package's pure Python stand-in (fake.py): this module never imports the clone.  A
backend name that ``backends`` does not list (``sim``) is served by ``gymnasium.make(env_id, **env_kwargs)``
(GymnasiumDriver.open_native).  ``SuperMarioBros-v0`` is registered only when ``gym_super_mario_bros`` is imported
(README.md:50-51): ``gym_super_mario_bros/__init__.py:11`` loads ``_registration``, and that module's body calls
``_register_mario_env('SuperMarioBros-v0')`` (``_registration.py:93``), which calls
``gym.envs.registration.register`` (``_registration.py:33-35``).  ``env_module`` names that package so the bridge
imports it before ``gymnasium.make``.  The registration passes no kwargs (``_registration.py:93``) and the
constructor's ``render_mode`` defaults to None (``smb_env.py:39``), so the sim path does not open a window.  That
path needs the upstream package, its native emulator and the bundled ROM, and was not run here.

The class-level ``fidelity`` is the fake backend's own F0 contract; ``fidelity_by_backend['sim']`` is the real
environment's contract, which cites the nes-py step and metadata the pinned clone runs through.  Every Fact cites
a line of the clone at commit 7ba17c778e1df8240fd1cf99dbe5238d0e9b93aa.  This package is model-authored and
unreviewed: it is checked on the fake backend only.
"""

from mhs.driver import Fact, GymnasiumDriver

SMB_ENV = "gym_super_mario_bros/smb_env.py"
REGISTRATION = "gym_super_mario_bros/_registration.py"
TEST_SMV = "gym_super_mario_bros/tests/test_smv_env.py"
DECODE_TARGET = "gym_super_mario_bros/_roms/decode_target.py"


class SuperMarioBros(GymnasiumDriver):
    device_id = "super-mario-bros"
    env_id = "SuperMarioBros-v0"
    #: Importing the package runs ``_register_mario_env('SuperMarioBros-v0')`` (_registration.py:93).
    env_module = "gym_super_mario_bros"
    native = "gym_super_mario_bros.smb_env:SuperMarioBrosEnv"
    backends = {"fake": ".fake:FakeSuperMarioBrosEnv"}
    display_name = "Gymnasium Super Mario Bros. (NES emulator)"
    vendor, model = "Christian Kauten", "SuperMarioBros-v0"
    tags = ["super-mario-bros", "nes", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("The project is a Gymnasium environment for Super Mario Bros., Super Mario Bros. 2 (Lost Levels), "
             "Super Mario Bros. 2 (USA) and Super Mario Bros. 3 on the NES, running through the nes-py emulator",
             source="vendor_doc", ref="README.md:20-24"),
        Fact("By default the environments use the full NES action space of 256 discrete actions",
             source="vendor_doc", ref="README.md:50-53"),
        Fact("The legal reward range is -15 to 15", source="upstream_code", ref=f"{SMB_ENV}:32-33"),
        Fact("A step's reward is the sum of the progress, time, score, coins, powerup, completion and death "
             "components; the info dictionary also reports the unclipped and the clipped total",
             source="upstream_code", ref=f"{SMB_ENV}:564-577"),
        Fact("The death reward component is -25 while Mario is dying or dead",
             source="upstream_code", ref=f"{SMB_ENV}:415-421"),
        Fact("The completion reward component is 50, paid once when the flag is reached",
             source="upstream_code", ref=f"{SMB_ENV}:450-456"),
        Fact("The game is over when the life counter is 0xff (255), the value it holds when no lives are left",
             source="upstream_code", ref=f"{SMB_ENV}:277-281"),
        Fact("A full-game environment terminates on game over; a single-stage environment also terminates on "
             "dying, dead or flag reached", source="upstream_code", ref=f"{SMB_ENV}:579-583"),
        Fact("The info dictionary reports area, coins, enemy types, flag_get, is_dead, is_dying, is_game_over, "
             "is_stage_over, is_world_over, left_x_pos, level, life, player_state, powerup_level, score, stage, "
             "status, status_value, time, world, x_pos, x_pos_max, y_pixel, y_pos and y_viewport",
             source="upstream_code", ref=f"{SMB_ENV}:585-616"),
        Fact("A reset returns a two-item tuple and a step returns a five-item tuple (observation, reward, "
             "terminated, truncated, info)", source="upstream_code", ref=f"{TEST_SMV}:68-80"),
        Fact("The documented 1-1 opening info has 0 coins, 2 lives, world 1, score 0, stage 1, time 400 and "
             "x_pos 40", source="upstream_code", ref=f"{TEST_SMV}:81-90"),
        Fact("The registered time limit is 9999999 steps", source="upstream_code", ref=f"{REGISTRATION}:7"),
        Fact("SuperMarioBros-v0 is registered as a Super Mario Bros. environment",
             source="upstream_code", ref=f"{REGISTRATION}:92-93"),
        Fact("You must import gym_super_mario_bros before trying to make an environment, because Gymnasium "
             "environments are registered at runtime",
             source="vendor_doc", ref="README.md:50-51"),
        Fact("The registered entry point is gym_super_mario_bros:SuperMarioBrosEnv and the environment is marked "
             "nondeterministic", source="upstream_code", ref=f"{REGISTRATION}:33-42"),
        Fact("A target world is 1 to 8 (1 to 13 for Lost Levels) and a target stage is 1 to 4",
             source="upstream_code", ref=f"{DECODE_TARGET}:31-41"),
    ]
    safe_state = ("a step or reset is refused once the runtime's e-stop latch is engaged; the world state is kept "
                  "and stays readable, and the latch is cleared only by mhs.safety.reset")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend paragraph).
    #: The fake is this package's pure Python stand-in (fake.py), not the NES emulator: it assigns positions and
    #: state transitions directly and never steps a ROM.  The bridge derives the lockstep clock and the seeded
    #: determinism; they are written out so the contract reads in one place.  The REAL simulator's complete
    #: contract is ``fidelity_by_backend["sim"]`` below and does not inherit this engine, level, timing or gaps.
    fidelity = {
        # Not the registered environment and not nes-py: the stand-in's own analytic engine.
        "engine": "analytic:FakeSuperMarioBrosEnv (pure Python stand-in, no NES emulator)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) or cap.world.seed.v1 fixes the fake's starting offset and the fake then advances "
                     "deterministically; upstream registers nondeterministic=True (_registration.py:41), so the "
                     "upstream emulator's own random number generator is not claimed to follow this seed",
        },
        # The fake's tick is a placeholder counter, not an emulator frame; it has no frame clock.
        "timestep_ms": 0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics (F0): no forces, contacts, emulated CPU/PPU or game rules are integrated; the fake "
            "assigns positions and state transitions directly and never calls the NES emulator",
            "the fake's tick is a placeholder counter, not an emulator frame; timestep_ms is 0 because the "
            "stand-in has no frame clock",
            "the fake is a compact stand-in for the NES/nes-py emulator, not the emulator: it models the "
            "reset/step interface, the 256-action space, a monotone horizontal position and the in-game clock, "
            "not the game rules, collisions, enemies or level geometry",
            "the real observation is the emulator's NES screen, a uint8 array of shape 240 x 256 x 3 (nes-py "
            "_native.pyx:21-22,31 and nes_env.py:61-65 at commit 8d27b099f24a57afaac7339fab7ec0f1f96a59c8); the "
            "fake returns a 2 x 2 x 3 uint8 stand-in of the same type and rank",
            "no wall-clock pacing and no rendering: realtime_factor 0 and the fake has no render()",
            "no physical device is modelled and the fake was never validated against one",
            "snapshot and restore are not offered: the bridge requires get_state/set_state, which the upstream "
            "class does not expose (the emulator's own save_state/load_state is not that interface)",
        ],
    }
    #: The REAL simulator's complete contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend
    #: paragraph).  The ``sim`` backend is the registered environment served by GymnasiumDriver.open_native:
    #: gymnasium.make("SuperMarioBros-v0") builds SuperMarioBrosEnv, which subclasses nes-py's NESEnv
    #: (smb_env.py:3,29) and passes it the SMB1 ROM path (smb_env.py:57-59).  NESEnv is nes-py's native NES
    #: emulator, derived from SimpleNES (nes-py README.md:29-31, nes-py LICENSING.md:24 at commit
    #: 8d27b099f24a57afaac7339fab7ec0f1f96a59c8; nes-py CHANGELOG.md:245 records the replacement of LaiNES;
    #: nes-py nes_env.py:49 is a stale LaiNES docstring).  pyproject.toml:38-41 requires nes-py>=9.0.1.  Every value
    #: below cites the line that states it; a value the pinned clone does not state is named in ``gaps`` instead of
    #: invented.
    #: engine: NESEnv.step calls self._env.frame_advance(action) (nes-py nes_env.py:297-317), the native emulator
    #: derived from SimpleNES; the engine is not a rigid-body physics engine.
    #: fidelity_level F0: the emulator executes the ROM's game logic frame by frame, but there is no rigid-body
    #: physics, force model or contact solver; MHS-005 defines F1 as rigid-body dynamics with contacts, so F1 is
    #: not claimed and the absence of physical dynamics is a gap.  F2 is not claimed because no actuator, sensor
    #: or noise model is exposed.
    #: determinism: reset(seed) seeds only gymnasium's np_random (nes-py nes_env.py:278); the emulator is restored
    #: from the constructor backup (nes-py nes_env.py:282-283; the backup is taken at smb_env.py:77-82) or reset
    #: (nes-py nes_env.py:285), and the registration declares nondeterministic=True (_registration.py:41), so no
    #: seeded or exact replay is claimed.  The bridge's state hash also includes its episode counter
    #: (MHS/sdk/src/mhs/bridge/gymnasium.py:1391-1397), so a repeated reset on one endpoint would not repeat the
    #: hash sequence even when the emulator frame sequence is deterministic.
    #: timestep_ms: the engine advances one NES frame per frame_advance call (nes-py _native.pyx:440-445); NESEnv.step
    #: calls it at least once (nes-py nes_env.py:317) and metadata declares render_fps 60 (nes-py nes_env.py:52-55),
    #: so the nominal frame interval is 1000/60 ms.  SuperMarioBrosEnv's _did_step may advance extra frames while
    #: Mario is busy, dying or the world ends (smb_env.py:538-562, calls at :343, :381, :388), so one step is at
    #: least one frame and not a fixed duration.
    #: realtime_factor 0: the served step has no sleep or wall-clock pacing (nes-py nes_env.py:297-334); render_fps
    #: 60 is the nominal frame rate, and only the interactive player paces with it (nes_py/play.py:87, not served).
    #: clock lockstep: only step advances the emulator (nes-py nes_env.py:317); reset restores the backup (:282-283).
    #: reset full: reset restores the complete constructor backup (smb_env.py:77-82; nes-py nes_env.py:282-283).
    #: snapshot_restore false: the package configures no checkpoint_by_backend JSON profile, and NESEnv's
    #: dump_state/load_state (nes-py nes_env.py:214-225) is an opaque native snapshot, not the JSON state that
    #: profile requires (MHS/sdk/src/mhs/bridge/gymnasium.py:1013-1015).
    fidelity_by_backend = {
        "sim": {
            "engine": "nes-py:NESEnv (native NES emulator derived from SimpleNES)",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "reset(seed) seeds only gymnasium's np_random (nes-py nes_env.py:278); the emulator is "
                         "restored from the constructor backup (nes-py nes_env.py:282-283, taken at "
                         "smb_env.py:77-82) or reset (nes-py nes_env.py:285), so the seed does not select a start "
                         "state. The registration declares nondeterministic=True (_registration.py:41), and the "
                         "bridge's state hash includes its episode counter, so no seeded or exact replay is "
                         "claimed. The fake backend's seeded contract is separate.",
            },
            "timestep_ms": 1000.0 / 60.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "F0: the emulator executes the ROM's game logic, but there is no rigid-body physics, force model "
                "or contact solver; motion and collision response are the emulated NES ROM's tile/sprite rules, "
                "not physical dynamics (nes-py nes_env.py:297-317; _native.pyx:440-445)",
                "no actuator, sensor or noise model is exposed: the action is the 8-button joypad bitmap "
                "(nes-py nes_env.py:68-69) and the observation is the emulator screen (nes-py nes_env.py:61-66), "
                "so F2 is not claimed",
                "no physical device is modelled and nothing was validated against one: F3 is not claimed",
                "one NESEnv.step call advances at least one NES frame (nes-py nes_env.py:317) at the declared "
                "60 fps (nes-py nes_env.py:52-55), but _did_step may advance extra frames while Mario is busy, "
                "dying or the world ends (smb_env.py:538-562, calls at :343, :381, :388), so a step's simulated "
                "duration is at least one frame and is not a fixed multiple of timestep_ms",
                "the pinned source does not state a frame duration itself; 1000/60 ms is the nominal frame "
                "interval from the nes-py dependency's render_fps 60 (nes-py nes_env.py:54), required at "
                "pyproject.toml:38-41 and pinned to 9.0.1 by sim.lock.json. The emulator's fixed frame is 29781 "
                "CPU cycles (nes-py nes_emu/include/nes_emu/emulator.hpp:31) and the source states no CPU clock, "
                "so the frame duration is nominal, not measured",
                "no wall-clock pacing: realtime_factor 0; the served step has no sleep (nes-py nes_env.py:297-334), "
                "and render_fps 60 is a nominal frame rate, not a pacing loop on this path (the interactive "
                "player paces at nes_py/play.py:87, not served)",
                "no rendering is served on this path: the registration passes no kwargs and render_mode defaults "
                "to None (smb_env.py:39; _registration.py:93), so no window is opened",
                "snapshot and restore are not offered: the package configures no checkpoint_by_backend JSON "
                "profile, and NESEnv's dump_state/load_state (nes-py nes_env.py:214-225) is an opaque native "
                "snapshot, not the JSON state that profile requires",
                "the seed reaches only gymnasium's RNG and the registration declares the environment "
                "nondeterministic (_registration.py:41), so no replay claim is made",
            ],
        },
    }
