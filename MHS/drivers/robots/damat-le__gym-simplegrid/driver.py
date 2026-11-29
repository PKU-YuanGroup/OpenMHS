"""OpenMHS driver for gh.damat-le/gym-simplegrid: the SimpleGrid-4x4-v0 grid world (a Gymnasium family driver).

A ``GymnasiumDriver`` is configuration only: ``env_id`` names the registered environment and the bridge derives the
whole contract from the environment's spaces.  ``SimpleGridEnv`` navigates a grid from a start cell to a goal cell;
the action space is ``Discrete(4)`` (0 up, 1 down, 2 left, 3 right, ``simple_grid.py:22-42``) and the observation
space is ``Discrete(nrow * ncol)``, the flattened cell index (``simple_grid.py:43`` and ``grid.py:89``).  The bridge
serves ``cap.world.step.v1`` as ``{ticks, action}`` with ``action.index`` bounded by that space,
``cap.world.reset.v1`` as ``{seed, options}`` (the environment's ``start_loc`` and ``goal_loc``) and
``cap.world.seed.v1`` as ``{seed}``.  The device is simulated (R0): there is no hardware backend, no e-stop path to a
machine and no operator-required limit.

The package serves the pre-registered ``SimpleGrid-4x4-v0`` entry (``gym_simplegrid/__init__.py:28-33``), so the
``obstacle_map`` that the generic ``SimpleGrid-v0`` requires is supplied by the registration itself.  The gate cannot
import gym_simplegrid (it needs gymnasium, numpy and matplotlib), so the ``fake`` backend is the package's own pure
Python implementation of the same state machine.  A backend name that ``backends`` does not list (``sim``) is served
by ``gymnasium.make(env_id)`` through ``GymnasiumDriver.open_native`` after importing ``env_module``; importing
``gym_simplegrid`` runs the module-level ``register(...)`` calls at ``gym_simplegrid/__init__.py:21-41``, and the
upstream integration test imports the package for exactly that reason before ``gym.make``
(``tests/test_integration.py:3-7``).  That path needs the upstream package and was not run here (README.md).

The class-level ``fidelity`` attribute is the fake backend's own contract (F0): ``fake.py`` is a pure Python
stand-in that never calls the upstream transition.  The real simulator's complete contract is
``fidelity_by_backend["sim"]`` (F0): ``SimpleGridEnv`` steps a discrete grid state machine in Python/NumPy and no
physics engine is involved.  The two backends therefore publish different contracts even though both model the same
grid world.  Every constant and rule cites a line of the clone at the pinned commit
(6ded2fcf684727b27b5569688cad6f92bc3bc52b).  This package is model-authored and unreviewed; the fake-backend gate is
the check that ran in this workspace.
"""

from mhs.driver import Fact, GymnasiumDriver

ENV = "gym_simplegrid/envs/simple_grid.py"
INIT = "gym_simplegrid/__init__.py"
GRID = "gym_simplegrid/grid.py"


class SimpleGrid(GymnasiumDriver):
    device_id = "simplegrid"
    env_id = "SimpleGrid-4x4-v0"
    #: Importing the package runs the register(...) calls at gym_simplegrid/__init__.py:21-41; the upstream integration
    #: test imports it before gym.make for the same reason (tests/test_integration.py:3-7).
    env_module = "gym_simplegrid"
    #: The bridge's configured seed for the first episode (GymnasiumDriver.seed); the environment itself has no
    #: default seed.  Placeholder configuration, not a device parameter.
    seed = 21
    native = "gym_simplegrid.envs:SimpleGridEnv"
    backends = {"fake": ".fake:FakeSimpleGridEnv"}
    display_name = "gym-simplegrid SimpleGrid-4x4-v0 (grid world, simulated)"
    vendor, model = "damat-le", "SimpleGrid-4x4-v0"
    tags = ["simplegrid", "grid-world", "navigation", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("MOVES maps action 0 to up, 1 to down, 2 to left and 3 to right, and the action space is "
             "Discrete(4)", source="upstream_code", ref=f"{ENV}:22-42"),
        Fact("The observation space is Discrete(nrow * ncol), one integer per grid cell", source="upstream_code",
             ref=f"{ENV}:43"),
        Fact("An observation is the flattened cell index row * ncol + col", source="upstream_code",
             ref=f"{GRID}:89"),
        Fact("A grid cell is free when it holds 0 and an obstacle when it holds 1", source="upstream_code",
             ref=f"{GRID}:28-29"),
        Fact("GridModel.is_free returns False for a cell outside the grid", source="upstream_code",
             ref=f"{GRID}:69-71"),
        Fact("A step moves the agent to the target cell when it is in bounds and free, and leaves it in place "
             "otherwise", source="upstream_code", ref=f"{ENV}:90-96"),
        Fact("The reward is +1.0 on the goal, -0.1 for a valid non-goal cell and -1.0 for an invalid move",
             source="upstream_code", ref=f"{ENV}:140-144"),
        Fact("The episode terminates when the agent reaches the goal", source="upstream_code", ref=f"{ENV}:105"),
        Fact("The episode truncates when step_count is at least max_steps and the goal was not reached on that "
             "step", source="upstream_code", ref=f"{ENV}:108-112"),
        Fact("step returns (observation, reward, terminated, truncated, info)", source="upstream_code",
             ref=f"{ENV}:114"),
        Fact("The reset info carries agent_xy and step_count", source="upstream_code", ref=f"{ENV}:149-150"),
        Fact("reset(seed) calls super().reset(seed=seed), so the sampled positions come from the environment's "
             "numpy generator", source="upstream_code", ref=f"{ENV}:68"),
        Fact("A reset without a start_loc or goal_loc option samples a free cell with GridModel.sample_valid_xy",
             source="upstream_code", ref=f"{ENV}:167-168"),
        Fact("The start_loc and goal_loc options accept a flat integer index or a (row, col) pair, and an invalid "
             "start or goal raises ValueError", source="upstream_code", ref=f"{ENV}:158-174"),
        Fact("SimpleGrid-4x4-v0 is registered with entry point gym_simplegrid.envs:SimpleGridEnv, kwargs "
             "obstacle_map=MAP_4x4 and max_episode_steps=200", source="upstream_code", ref=f"{INIT}:28-33"),
        Fact("The upstream integration test imports gym_simplegrid (which runs the register calls at "
             "gym_simplegrid/__init__.py:21-41) before gym.make('SimpleGrid-4x4-v0')", source="upstream_code",
             ref="tests/test_integration.py:3-7"),
        Fact("MAP_4x4 has four rows of four cells: 0000, 0101, 0001 and 1000", source="upstream_code",
             ref=f"{INIT}:5"),
        Fact("The environment declares the render modes human, rgb_array and ansi with render_fps 8",
             source="upstream_code", ref=f"{ENV}:20"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The fake backend's own contract (FID-002).  fake.py re-implements the clone's discrete state machine and
    #: never calls the upstream SimpleGridEnv.step (simple_grid.py:82-114), so the level is F0 and the gaps say what
    #: the stand-in leaves out.  The real simulator's complete contract is ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        # Not the upstream environment: upstream steps SimpleGridEnv.step (simple_grid.py:82-114).
        "engine": "analytic:FakeSimpleGridEnv (pure Python stand-in; upstream SimpleGridEnv.step not called)",
        "fidelity_level": "F0",
        "determinism": {
            # The fake reseeds Python's random.Random (fake.py:151-156).  Upstream reset(seed) calls
            # gymnasium.Env.reset(seed=seed) (simple_grid.py:68) and samples from numpy's generator
            # (simple_grid.py:167-168, grid.py:160).  cap.world.seed.v1 stores the seed for the next reset.
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake reseeds Python's random.Random from reset(seed); upstream reset(seed) seeds numpy's "
                     "generator through gymnasium.Env.reset (simple_grid.py:68) and samples the start and goal from "
                     "it (simple_grid.py:167-168, grid.py:160), so one seed gives different positions on the two. "
                     "After reset the transition is deterministic, and cap.world.seed.v1 stores the seed for the "
                     "next reset, so seed_control is parameter",
        },
        # A tick is one cell transition.  Upstream states no simulated duration: the only timing constant is
        # render_fps 8 for the renderer (simple_grid.py:20).
        "timestep_ms": 0.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake re-implements the clone's discrete grid transition in plain Python and "
            "never calls the upstream SimpleGridEnv.step (simple_grid.py:82-114); no forces, contacts, friction, "
            "actuators, sensors or noise are modelled, and a step changes the cell directly",
            "the fake samples the start and goal with Python's random.Random while upstream samples them from "
            "numpy's generator (simple_grid.py:68, :167-168 and grid.py:160), so one seed gives different positions "
            "on the two, and the fake was not compared with the upstream environment",
            "the fake models the 200-step TimeLimit that gymnasium.make adds to SimpleGrid-4x4-v0 "
            "(gym_simplegrid/__init__.py:28-33) itself, because the bridge drives an environment object and does not "
            "call gymnasium.make; the upstream SimpleGridEnv class alone does not truncate when max_steps is None "
            "(simple_grid.py:108-112)",
            "no simulated timestep is modelled: a tick is one cell transition, timestep_ms is 0, and no wall-clock "
            "pacing is claimed (realtime_factor 0)",
            "rendering is not modelled: the fake has no renderer and the upstream render modes "
            "(simple_grid.py:20 and :116-128) need matplotlib; cap.world.render.v1 is unbound",
            "the clone exposes no get_state/set_state (the served surface is reset, step, render and close, "
            "simple_grid.py:57-131), so snapshot and restore are not offered",
            "no physical device is modelled and the fake was not validated against one",
        ],
    }
    #: The sim backend's complete contract.  The bridge imports ``env_module`` and then
    #: ``gymnasium.make("SimpleGrid-4x4-v0")`` builds the real ``SimpleGridEnv`` (gym_simplegrid/__init__.py:28-33),
    #: which steps itself in ``SimpleGridEnv.step`` (simple_grid.py:82-114): a discrete grid state machine with no
    #: physics engine (the class documents itself as a pure state-machine implementation, simple_grid.py:12-14, and
    #: a step sets the cell directly, :90-96).  F0: positions and state transitions are modelled directly, so the
    #: level table claims no rigid-body dynamics or contacts (MHS/spec/05-fidelity.md section 2.3).
    #: determinism none/parameter: reset calls gymnasium.Env.reset(seed=seed) (simple_grid.py:68), which seeds
    #: self.np_random, and the start and goal are sampled from it (simple_grid.py:167-168, grid.py:160); the step has
    #: no randomness.  The native trajectory therefore repeats for one seed, but the Gymnasium bridge includes an
    #: incrementing episode counter in its state hash (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397,1862), so
    #: successive resets of one endpoint do not produce the same state hash; no whole-path replay equality is
    #: claimed.  cap.world.seed.v1 stores the seed for the next reset, so seed_control is parameter.  No upstream
    #: trajectory was run or compared here.
    #: timestep_ms 0: upstream states no simulated timestep; a tick is one state transition and the only timing
    #: constant is render_fps 8 (simple_grid.py:20, default at :33), used only by the human renderer's
    #: ``plt.pause(1 / self.fps)`` (renderer.py:101-102), which does not define simulated time.  realtime_factor 0
    #: and clock lockstep: the served step path does not render or sleep, and only a step command advances the state
    #: (simple_grid.py:82-114).
    #: reset full: reset sets start, goal, agent, step_count, reward and last_action (simple_grid.py:68-80).
    #: snapshot_restore false: the clone defines reset (simple_grid.py:57), step (:82), render (:116) and close
    #: (:130), and no get_state/set_state.
    fidelity_by_backend = {
        "sim": {
            "engine": "custom:gym_simplegrid.envs.SimpleGridEnv (Python/NumPy discrete grid state machine; no "
                      "physics engine)",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset calls gymnasium.Env.reset(seed=seed) (simple_grid.py:68), which seeds "
                         "self.np_random; _parse_loc_option samples the start and goal from that generator with "
                         "GridModel.sample_valid_xy (simple_grid.py:167-168, grid.py:160), and the step has no "
                         "randomness. The native start/goal and transitions therefore repeat for one seed, but the "
                         "Gymnasium bridge includes an incrementing episode counter in its state hash "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397,1862), so successive resets of one "
                         "endpoint do not produce the same state hash; no whole-path replay equality is claimed. "
                         "cap.world.seed.v1 stores the seed for the next reset, so seed_control is parameter. No "
                         "upstream trajectory was run or compared here.",
            },
            "timestep_ms": 0.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "no physics: SimpleGridEnv.step is a discrete cell transition (simple_grid.py:82-114) and models "
                "no forces, contacts, friction, gravity, actuators, sensor dynamics or noise; positions and state "
                "transitions are set directly (simple_grid.py:90-96; the class calls itself a pure state machine at "
                ":14)",
                "no simulated timestep is stated: a tick is one state transition and timestep_ms is 0; the only "
                "timing constant is render_fps 8 (simple_grid.py:20, default at :33), used only by the human "
                "renderer's plt.pause(1 / self.fps) (renderer.py:101-102), which does not define simulated time",
                "no wall-clock pacing (realtime_factor 0): the state advances only when cap.world.step.v1 is "
                "applied; no clock or sleep advances it (simple_grid.py:82-114)",
                "rendering (human, rgb_array or ansi, simple_grid.py:20 and :116-128) is not part of the served "
                "step: the bridge leaves cap.world.render.v1 unbound "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1450-1451), so the renderer's output and any camera or display "
                "are not served",
                "snapshot_restore is false: the clone defines reset (simple_grid.py:57), step (:82), render (:116) "
                "and close (:130), and no get_state/set_state",
                "episodes truncate after 200 steps through the TimeLimit wrapper that gymnasium.make adds for "
                "SimpleGrid-4x4-v0 (gym_simplegrid/__init__.py:28-33); the unwrapped SimpleGridEnv alone does not "
                "truncate when max_steps is None (simple_grid.py:108-112)",
                "no physical device is modelled or was compared: the simulator has no hardware counterpart, so F3 "
                "is not claimed",
                "no determinism claim: the reset seed seeds numpy's generator and controls the sampled start and "
                "goal (simple_grid.py:68 and :167-168), but the Gymnasium bridge's state hash counts the episode and "
                "tick (MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397,1862), so identical state hashes from the same "
                "seed on successive resets of one endpoint are not established; no upstream trajectory was run or "
                "compared",
            ],
        },
    }
