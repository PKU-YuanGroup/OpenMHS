"""OpenMHS driver for gh.mattchantk/gym-maze: the ``maze-v0`` sample environment (a Gymnasium family driver).

A GymnasiumDriver is configuration only: ``env_id`` names the environment and the bridge derives the
whole contract from the environment's spaces.  ``cap.world.step.v1`` takes ``{ticks, action}`` with
``action`` ``{index}`` bounded by ``Discrete(4)`` (0 to 3), ``cap.world.reset.v1`` takes ``{seed,
options}`` and ``cap.world.seed.v1`` ``{seed}``.  The device is simulated (R0): there is no hardware
backend, no e-stop path to a machine and no operator-required limit.

``maze-v0`` is registered to ``MazeEnvSample5x5`` with ``max_episode_steps=2000``
(``gym_maze/__init__.py:4-8``).  The upstream class uses the legacy gym API: ``reset()`` returns the
observation only and ``step(action)`` returns ``(observation, reward, done, info)``
(``gym_maze/envs/maze_env.py:88-97``).  The Gymnasium bridge accepts both shapes, which is why the
card's ``GymnasiumDriver`` fits this environment without a direct Driver.

The fake gate does not import the clone or its gym, pygame and numpy dependencies (``setup.py:12``).
The ``fake`` backend is the package's own pure Python re-implementation of the upstream grid rules
(see ``fake.py``).  A backend name that ``backends`` does not list (``sim``) is left to the bridge.
It imports ``env_module`` (``gym_maze``), whose module body runs ``register(...)`` for ``maze-v0``
(``gym_maze/__init__.py:1-8``), then calls ``make(env_id)`` in whichever registry holds the id.
No constructor kwargs are supplied, so ``MazeEnvSample5x5`` keeps its default ``enable_render=True``
(``gym_maze/envs/maze_env.py:111-112``) and ``MazeView2D`` creates the pygame display
(``gym_maze/envs/maze_view_2d.py:34-36``).  That path needs the upstream package and display support;
it is not exercised by the fake gate.

``fidelity`` is the FAKE backend's contract: a pure-Python analytic stand-in with no gym, pygame or
numpy, so it is F0 and its engine and gaps say what it leaves out.  ``fidelity_by_backend["sim"]``
is the real ``maze-v0`` environment's own contract: the fixed 5x5 sample maze stepped by
``MazeView2D.move_robot``, also F0 (kinematic grid transitions, no physics).  Every environment value
cites a line of the clone at the pinned commit (83176811b49b5538a6213520612f44fb1bc49114); the one
bridge-owned mapping in the truncation gap is named as SDK behavior.  The upstream states no timestep
or frame-skip constant, which the sim gaps say.  This package is model-authored
and unreviewed: the fake gate checks the fake contract, and the sim contract was written from the
pinned source and the recorded simulator run (``sim.lock.json``) without a new container run here.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "gym_maze/envs/maze_env.py"
VIEW = "gym_maze/envs/maze_view_2d.py"
REG = "gym_maze/__init__.py"


class MazeSample5x5(GymnasiumDriver):
    device_id = "gym-maze-5x5"
    env_id = "maze-v0"
    #: Importing gym_maze runs register(...) at gym_maze/__init__.py:1-8 in the legacy gym registry.
    env_module = "gym_maze"
    native = "gym_maze.envs:MazeEnvSample5x5"
    backends = {"fake": ".fake:FakeMazeEnvSample5x5"}
    display_name = "gym-maze maze-v0 (5x5 sample maze)"
    vendor, model = "Matthew T.K. Chan", "gym-maze 0.4"
    tags = ["maze", "grid-world", "reinforcement-learning", "simulation", "gym"]
    facts = [
        Fact("MazeEnvSample5x5 loads the pre-generated maze file maze2d_5x5.npy, a 5x5 world",
             source="upstream_code", ref=f"{ENV}:111-112"),
        Fact("The action space is Discrete(2*len(maze_size)), so the 5x5 sample maze has four "
             "integer actions", source="upstream_code", ref=f"{ENV}:44"),
        Fact("ACTION lists the four directions N, S, E, W", source="upstream_code", ref=f"{ENV}:14"),
        Fact("An integer action is an index into ACTION; step calls move_robot with that direction",
             source="upstream_code", ref=f"{ENV}:73-77"),
        Fact("If the destination is blocked, move_robot does not move the robot",
             source="upstream_code", ref=f"{VIEW}:97-103"),
        Fact("is_open requires the destination to be inside the grid and allows the move when either "
             "side of the shared wall is open", source="upstream_code", ref=f"{VIEW}:442-453"),
        Fact("The observation space is a two-element Box of integers from 0 to maze_size-1",
             source="upstream_code", ref=f"{ENV}:46-49"),
        Fact("The entrance is cell (0, 0) and the goal is the last cell, maze_size - (1, 1)",
             source="upstream_code", ref=f"{VIEW}:39-43"),
        Fact("reset puts the robot back at the entrance, sets state to zeros(2), clears "
             "steps_beyond_done, sets done False and returns the state", source="upstream_code",
             ref=f"{ENV}:92-97"),
        Fact("A step gives reward 1 and done True at the goal, otherwise reward "
             "-0.1/(maze_size[0]*maze_size[1]) and done False", source="upstream_code",
             ref=f"{ENV}:79-84"),
        Fact("step returns the legacy four-tuple (state, reward, done, info) and has no truncated flag",
             source="upstream_code", ref=f"{ENV}:88-90"),
        Fact("MazeEnv.seed seeds a numpy random generator and returns [seed]", source="upstream_code",
             ref=f"{ENV}:69-71"),
        Fact("reset takes no arguments and returns the fixed zero state; it does not draw from the "
             "generator set by seed", source="upstream_code", ref=f"{ENV}:92-97"),
        Fact("step moves the robot on the fixed maze data and does not draw from a random generator",
             source="upstream_code", ref=f"{ENV}:73-90"),
        Fact("maze-v0 is registered to MazeEnvSample5x5 with max_episode_steps=2000",
             source="upstream_code", ref=f"{REG}:4-8"),
        Fact("Importing gym_maze runs that registration: line 1 imports register from gym.envs.registration "
             "and lines 4-8 register maze-v0 in the legacy gym registry",
             source="upstream_code", ref=f"{REG}:1-8"),
        Fact("MazeEnvSample5x5 defaults enable_render to True and passes it through to MazeEnv",
             source="upstream_code", ref=f"{ENV}:111-112"),
        Fact("MazeView2D always calls pygame.init and pygame.display.set_caption, and calls "
             "pygame.display.set_mode only when enable_render is true",
             source="upstream_code", ref=f"{VIEW}:14-36"),
        Fact("The upstream package declares gym, pygame and numpy as install requirements",
             source="upstream_code", ref="setup.py:12"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the maze state is kept and stays readable")
    #: The FAKE backend's contract (the gate serves this backend).  The fake is a pure-Python analytic
    #: grid stand-in (``fake.py``): it never imports or steps the upstream environment, so its level is
    #: F0 and its engine and gaps name what it leaves out.  The real simulator's own contract is
    #: ``fidelity_by_backend["sim"]`` below and does not inherit these gaps.
    fidelity = {
        # Not the upstream environment.  The real engine path is MazeEnv.step -> MazeView2D.move_robot
        # (maze_env.py:73-90; maze_view_2d.py:92-107).
        "engine": "analytic:FakeMazeEnvSample5x5 (pure-Python grid stand-in, no gym, pygame or numpy)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "exact",
            "seed_control": "none",
            "notes": "the fake's sample maze and start cell are fixed and every step is a deterministic "
                     "grid transition; its seed() stores a Python random.Random, but reset and step never "
                     "draw from it, so a seed is echoed and does not change a trajectory. The bridge's "
                     "state_hash also counts the episode, so two runs compare from a fresh world or "
                     "from the same episode ordinal.",
        },
        "timestep_ms": 0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake is a pure-Python grid transition over the shipped 5x5 wall "
            "layout; it calls no gym environment, no physics engine and no numpy, so one tick is one "
            "cell transition and timestep_ms is 0 (an event-driven analytic model)",
            "no wall-clock pacing and no rendering: the fake has no pygame viewer and no rgb_array "
            "image; cap.world.render.v1 stays unbound",
            "the fake re-implements the MazeEnv and MazeView2D grid rules and embeds the shipped 5x5 "
            "wall layout as test data; it was not compared with a run of the upstream environment "
            "(gym, pygame and numpy are not imported where the gate runs)",
            "the raw MazeEnv.step returns a legacy four-tuple and never truncates (maze_env.py:88-90); "
            "the fake emulates the 2000-step TimeLimit that gym.make adds to maze-v0 "
            "(gym_maze/__init__.py:7), so the bridge reports truncated at 2000 ticks",
            "only the fixed 5x5 sample environment is modelled, not the random, portal or loop "
            "variants, and the observation is a plain two-element list rather than the upstream's "
            "numpy coordinate array (the int64 observation Box at maze_env.py:46-49)",
            "snapshot and restore are not offered: the upstream MazeEnv exposes reset, step, seed and "
            "render but no get_state or set_state (maze_env.py:69-106), and the fake mirrors the state "
            "entry points it serves",
            "no physical device is modelled or validated: F3 is not claimed",
        ],
    }
    #: The SIM backend's own contract.  ``sim`` is the real upstream environment: the bridge imports
    #: ``gym_maze`` (its register calls at gym_maze/__init__.py:1-8) and calls ``gym.make('maze-v0')``,
    #: which builds ``MazeEnvSample5x5`` (gym_maze/envs/maze_env.py:109-112) on the shipped fixed
    #: ``maze2d_5x5.npy`` maze (maze_view_2d.py:24-31).  Every environment value below cites the pinned
    #: source, not the fake's re-implementation; the bridge-owned four-tuple mapping in the truncation
    #: gap is named as SDK behavior.
    #: * engine: ``MazeEnv.step`` (maze_env.py:73-90) calls ``MazeView2D.move_robot``
    #:   (maze_view_2d.py:97-103), which adds a COMPASS offset (maze_view_2d.py:286-291) when
    #:   ``Maze.is_open`` (maze_view_2d.py:442-453) allows it.  The library is numpy (maze_env.py:1;
    #:   maze_view_2d.py:3); no physics engine is imported or stepped.
    #: * fidelity_level F0: positions are modelled directly as grid cells, with no forces, contacts or
    #:   dynamics (maze_env.py:73-90; maze_view_2d.py:97-103).
    #: * determinism exact, seed_control none: the sample maze is a fixed file (maze_env.py:111-112);
    #:   ``MazeEnv.seed`` installs ``np_random`` through gym.utils.seeding (maze_env.py:69-71), and the
    #:   constructor calls it with no seed (maze_env.py:56), but reset (maze_env.py:92-97) and step
    #:   (maze_env.py:73-90) never draw from it, so a seed is echoed and does not change a trajectory.
    #: * timestep_ms 0: step takes only an action and attempts one cell move (a blocked move changes
    #:   nothing); the source states no timestep or frame-skip constant (maze_env.py:73-90) and the
    #:   pygame clock is never ticked (maze_view_2d.py:16), so 0 is the event-driven value and the gaps
    #:   say the source states none.
    #: * realtime_factor 0 and clock lockstep: only step and reset change the state; step and reset
    #:   contain no sleep or clock tick (maze_env.py:73-97; maze_view_2d.py:16 is never ticked), and the
    #:   source states no wall-clock pacing.
    #: * reset full: ``MazeView2D.reset_robot`` returns the robot to the entrance
    #:   (maze_view_2d.py:109-113) and ``MazeEnv.reset`` restores state, steps_beyond_done and done
    #:   (maze_env.py:92-97); gym.make adds the registered TimeLimit (gym_maze/__init__.py:4-8).
    #: * snapshot_restore false: the public lifecycle is seed, reset, step, is_game_over and render
    #:   (maze_env.py:69-106), with no get_state/set_state pair and no checkpoint profile configured.
    fidelity_by_backend = {
        "sim": {
            "engine": "analytic:gym_maze.envs.MazeEnvSample5x5 (numpy grid transitions, no physics engine)",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "exact",
                "seed_control": "none",
                "notes": "the served maze-v0 uses the fixed shipped 5x5 sample maze (maze_env.py:111-112); "
                         "MazeEnv.seed installs np_random through gym.utils.seeding (maze_env.py:69-71), and the "
                         "constructor calls it with no seed (maze_env.py:56), but reset (maze_env.py:92-97) and "
                         "step (maze_env.py:73-90) never draw from it, so a seed is echoed and does not change a "
                         "trajectory. The bridge's state_hash also counts the episode, so two runs compare from a "
                         "fresh world or from the same episode ordinal.",
            },
            "timestep_ms": 0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "absence of dynamics: one step attempts one grid-cell move and a blocked move changes nothing "
                "(maze_env.py:73-90; maze_view_2d.py:97-103); no forces, contacts, actuators or sensors are "
                "simulated. timestep_ms 0 is the event-driven value: the pinned source states no timestep or "
                "frame-skip constant (no time, sleep or clock tick in maze_env.py:73-106 or "
                "maze_view_2d.py:92-113; the pygame clock at maze_view_2d.py:16 is never ticked), so one step "
                "has no simulated duration",
                "no wall-clock pacing: realtime_factor 0; step contains no sleep or clock tick "
                "(maze_env.py:73-90; the pygame clock at maze_view_2d.py:16 is never ticked), so the source "
                "states no pacing",
                "the served deployment is gym.make('maze-v0') around MazeEnvSample5x5 with the shipped fixed "
                "5x5 sample maze (maze_env.py:111-112; gym_maze/__init__.py:4-8); the random, portal and loop "
                "variants are not served",
                "the observation is the two-element numpy coordinate array returned as state "
                "(maze_env.py:46-49, :86 and :90, :94 and :97), not an image; the served call supplies no "
                "kwargs, so the default enable_render=True (maze_env.py:111-112) reaches MazeView2D, which "
                "creates the pygame display when enable_render is true (maze_view_2d.py:34-36), but the "
                "served contract binds no cap.world.render.v1",
                "the registered environment is wrapped with max_episode_steps=2000 (gym_maze/__init__.py:7); "
                "the recorded legacy gym 0.23.1 TimeLimit folds that cap into the four-tuple as done=True on "
                "the 2000th step (info['TimeLimit.truncated'] is true unless the goal ended the episode then), "
                "while MazeEnv.step itself never truncates (maze_env.py:88-90); the bridge's legacy four-tuple "
                "path maps done to terminated and leaves truncated false (SDK mhs/bridge/gymnasium.py:1663-1664), "
                "so the MHS truncated flag is not set and the cap is visible as terminated plus the info flag "
                "in the world state",
                "snapshot and restore are not offered: the upstream class's public lifecycle is seed, reset, "
                "step, is_game_over and render (maze_env.py:69-106) with no get_state/set_state pair, and no "
                "checkpoint profile is configured for this backend, so mhs.snapshot/mhs.restore stay unsupported",
                "no physical device is modelled or compared with the simulator: F3 is not claimed",
            ],
        },
    }
