"""OpenMHS driver for gh.vitchyr/multiworld: the GoalGridworld-v0 environment (a Gymnasium family driver).

``multiworld`` registers ``GoalGridworld-v0`` as a legacy Gym ``GoalEnv`` (gym.envs.registration, not
gymnasium), so the environment's ``reset()`` has no seed argument and ``step()`` returns the four-tuple
``(observation, reward, done, info)``.  ``mhs.bridge.gymnasium.GymnasiumBridge`` accepts exactly those legacy
shapes (it falls back to the four-tuple and to a seedless reset), so the card's ``GymnasiumDriver`` helper is the
right shape: this class is configuration only and the bridge derives the contract from the environment's spaces.

The selected entry symbol is the card's first one, ``multiworld.envs.gridworlds.goal_gridworld:GoalGridworld``.
A backend this class does not list (``sim``) is ``gym.make(env_id)`` after ``env_module`` is imported
(``GymnasiumDriver.open_native``).  ``env_module`` is ``multiworld.envs.gridworlds``: that module's body imports
``register`` from ``gym.envs.registration`` and calls it for ``GoalGridworld-v0``
(``multiworld/envs/gridworlds/__init__.py:1-5``).  Importing it also loads ``multiworld``, whose package init
imports the pygame environments (``multiworld/__init__.py:2``), and that module imports ``pygame``
(``multiworld/envs/pygame/pick_and_place.py:6``, ``multiworld/envs/pygame/pygame_viewer.py:1``).  ``setup.py``
declares none of those dependencies.  The card's MuJoCo Sawyer entry symbols (push, door, pick-and-place, reach)
are not covered by this package: they need mujoco-py and the MuJoCo 2.1 binaries, and every one of them is an
actuated robot arm rather than a simulated grid world.  The card's risk floor is R0 and the device is simulated
(no hardware backend).

The fake backend is a pure Python re-implementation of the upstream class (the gate never installs or imports the
clone), with the same public members: ``reset``, ``step``, ``move_agent``, ``from_s``, ``to_s``, ``get_obs``,
``imagine_obs`` and ``compute_reward``.  It keeps the real observation size (a 10 x 10 x 1 grid flattened to 100
floats).  The class-level ``fidelity`` block below is the FAKE backend's contract, because the gate and
``reference.json`` are generated on that backend; ``fidelity_by_backend["sim"]`` is the REAL upstream
simulator's own contract.  The family's ``sim`` backend builds the registered ``GoalGridworld-v0`` with
``gym.make`` after importing ``env_module`` (``multiworld/envs/gridworlds/__init__.py:1-5``).  The two contracts
are deliberately different: the fake is a stand-in and the sim backend is the upstream environment.  The package
is model-authored and unreviewed; it was checked on the fake backend only here.
"""

from mhs.driver import Fact, GymnasiumDriver

GRIDWORLD = "multiworld/envs/gridworlds/goal_gridworld.py"
GRIDWORLD_REGISTRATION = "multiworld/envs/gridworlds/__init__.py"


class GoalGridworldDriver(GymnasiumDriver):
    device_id = "goal_gridworld"
    env_id = "GoalGridworld-v0"
    #: Importing it runs register(...) for GoalGridworld-v0 (multiworld/envs/gridworlds/__init__.py:1-5).
    env_module = "multiworld.envs.gridworlds"
    native = "multiworld.envs.gridworlds.goal_gridworld:GoalGridworld"
    backends = {"fake": ".fake:FakeGoalGridworld"}
    display_name = "Multiworld GoalGridworld-v0 (10 x 10 goal grid)"
    vendor, model = "Vitchyr Pong", "GoalGridworld-v0"
    tags = ["multiworld", "goal-gridworld", "gridworld", "goal-conditioned", "reinforcement-learning",
            "simulation", "gym"]
    facts = [
        Fact("The ACTIONS list defines five actions, in order (-1, 0), (0, 1), (1, 0), (0, -1) and (0, 0)",
             source="upstream_code", ref=f"{GRIDWORLD}:13"),
        Fact("The action space is Discrete(nA), where nA is the length of the ACTIONS list",
             source="upstream_code", ref=f"{GRIDWORLD}:39-45"),
        Fact("Importing multiworld.envs.gridworlds runs register from gym.envs.registration and registers "
             "GoalGridworld-v0 with entry point multiworld.envs.gridworlds.goal_gridworld:GoalGridworld and no "
             "keyword arguments",
             source="upstream_code", ref=f"{GRIDWORLD_REGISTRATION}:1-5"),
        Fact("The constructor's default grid is 10 rows by 10 columns", source="upstream_code",
             ref=f"{GRIDWORLD}:35-36"),
        Fact("The observation space is a Dict with the members observation, achieved_goal and desired_goal; each "
             "member is a Box of shape (rows, columns, 1) with low 0 and high 1",
             source="upstream_code", ref=f"{GRIDWORLD}:46-49"),
        Fact("A reset draws the agent cell and the goal cell from one random permutation of all grid cells, so "
             "the two cells are distinct, and starts the step count at 0", source="upstream_code",
             ref=f"{GRIDWORLD}:69-76"),
        Fact("move_agent adds the action's offset to the agent row and column and keeps the old cell when the "
             "move would leave the grid", source="upstream_code", ref=f"{GRIDWORLD}:88-102"),
        Fact("An episode ends after 41 steps: the step count is incremented and done becomes true when the count "
             "is greater than 40", source="upstream_code", ref=f"{GRIDWORLD}:104-115"),
        Fact("The reward is the negative sum of squared differences between the achieved and desired flattened "
             "observations", source="upstream_code", ref=f"{GRIDWORLD}:176-177"),
        Fact("The achieved observation image is 1 at the agent cell and 0.2 at each in-bounds diagonal neighbour",
             source="upstream_code", ref=f"{GRIDWORLD}:128-138"),
        Fact("The desired observation image is 0.2 at every in-bounds cell of the goal's 3 x 3 neighbourhood and "
             "1 at the goal cell itself", source="upstream_code", ref=f"{GRIDWORLD}:140-151"),
        Fact("The step info carries success 0, the step count and the done flag", source="upstream_code",
             ref=f"{GRIDWORLD}:113-125"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the grid state is kept and stays readable")
    #: The FAKE backend's contract (the gate and reference.json are generated on this backend; spec 05-fidelity
    #: section 2).  The fake is a pure-Python stand-in and calls neither the upstream reset() nor the upstream step(),
    #: so its level is F0 and its engine is the stand-in, not the upstream environment.  The real simulator's
    #: contract is fidelity_by_backend["sim"] below and does not inherit these gaps.
    fidelity = {
        "engine": "analytic:FakeGoalGridworld (pure-Python stand-in; upstream GoalGridworld.step is not called)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake backend seeds Python's random.Random from reset(seed); one seed and one action "
                     "sequence repeat the state hashes.  Upstream reset() takes no seed and draws from the global "
                     "numpy generator (goal_gridworld.py:71), so this seed control is a property of the fake, not "
                     "of the upstream class",
        },
        "timestep_ms": 0.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake is an event-driven analytic grid stand-in, not the upstream environment: one tick is one "
            "move on a 10 x 10 grid, so timestep_ms is 0 and there are no dynamics, forces, contacts, actuator, "
            "sensor or noise models",
            "no wall-clock pacing: realtime_factor 0, only step commands advance the episode",
            "the fake re-implements the upstream class in pure Python and was not compared with the upstream "
            "environment; it uses Python's random.Random for the reset, upstream uses the unseeded global numpy "
            "generator",
            "no rendering: the upstream render() method needs OpenCV and writes a PNG outside the package, so the "
            "fake omits render and the observation grid is the only visual output",
        ],
    }
    #: The REAL simulator's own contract.  Every value below is supported by the pinned source, or by this package's
    #: SDK-side configuration where the field is bridge-owned (snapshot_restore); a value the source does not state
    #: is listed in gaps, not invented.  The sim backend is the family default: it imports env_module and builds
    #: GoalGridworld-v0 with gym.make (multiworld/envs/gridworlds/__init__.py:1-5).
    fidelity_by_backend = {
        "sim": {
            # The class is the environment: a pure-Python analytic grid over numpy arrays
            # (goal_gridworld.py:22, :128-151).  Its step is its own Python code (goal_gridworld.py:104-125); no
            # physics engine or library is stepped.
            "engine": "custom:multiworld.envs.gridworlds.goal_gridworld:GoalGridworld (pure-Python analytic "
                      "grid world; no physics engine)",
            # F0: a step adds an action offset to one cell (goal_gridworld.py:88-102 and :104-115); no rigid-body
            # dynamics, contacts, actuators or sensors.
            "fidelity_level": "F0",
            # reset() takes no seed argument (goal_gridworld.py:66) and draws from numpy's global generator
            # (goal_gridworld.py:71 and :83); the bridge's legacy-gym reset path may call gym's per-environment
            # seed(), which stores self.np_random, but reset() and step() never read it.  No upstream line states a
            # seed control, so the honest claim is none.
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "upstream reset() takes no seed argument (goal_gridworld.py:66) and draws the agent and "
                         "goal cells from numpy's global generator (goal_gridworld.py:71) and the episode number "
                         "at goal_gridworld.py:83; the bridge's legacy-gym reset path may call gym's per-environment "
                         "seed() (which stores self.np_random), but reset() and step() never read that generator, so "
                         "cap.world.seed.v1 and the reset seed are recorded but do not repeat a trajectory.  The "
                         "Gymnasium bridge's state hash also counts an incrementing episode "
                         "(MHS/sdk/src/mhs/bridge/gymnasium.py:1394 and :1862), so no seeded or distributional "
                         "claim is made",
            },
            # The upstream states no physics timestep and no frame-skip constant: one step applies one action
            # offset (or keeps the old cell when the move would leave the grid) and increments the count
            # (goal_gridworld.py:88-102 and :104-115).  0.0 is the event-driven value required for that model,
            # not a measured or stated interval.
            "timestep_ms": 0.0,
            # step returns immediately (goal_gridworld.py:104-125); the class contains no sleep or wall clock.
            "realtime_factor": 0,
            # Only reset or step changes the state (goal_gridworld.py:69-86 and :104-125); no autonomous loop.
            "clock": "lockstep",
            # reset rebuilds state, count, agent, goal, init_state, lastaction and the episode number and returns
            # a fresh observation (goal_gridworld.py:69-86).
            "reset": "full",
            # This package configures no checkpoint_by_backend profile, so the Gymnasium bridge serves no
            # snapshot/restore route (MHS/sdk/src/mhs/bridge/gymnasium.py:992-998 and :1013-1015); the class also
            # defines reset (goal_gridworld.py:66) and step (:104) and no get_state/set_state pair.
            "snapshot_restore": False,
            "gaps": [
                "the pinned source states no physics timestep or frame-skip constant (searched goal_gridworld.py:"
                "1-200 for a time, dt, timestep or frame-skip name; there is none): one step applies one action "
                "offset and increments the count (goal_gridworld.py:88-102 and :104-115), so timestep_ms is 0.0 "
                "as MHS-005's event-driven analytic value and ticks do not map to simulated seconds",
                "no dynamics: positions are cell transitions (goal_gridworld.py:88-102 and :104-115); there are "
                "no forces, contacts, actuators, sensors or noise models",
                "no wall-clock pacing: realtime_factor 0; step returns immediately (goal_gridworld.py:104-125), "
                "the class contains no sleep or clock, and the Gymnasium bridge's step path adds no pacing "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1453-1510)",
                "the reset seed does not control the draws: reset() takes no seed argument (goal_gridworld.py:66) "
                "and draws the agent and goal from numpy's global generator (goal_gridworld.py:71 and :83); the "
                "bridge's legacy-gym reset path may call gym's per-environment seed(), but reset() and step() never "
                "read self.np_random, so a reset seed does not repeat a trajectory",
                "the observation space is a Dict of three Box members of shape (rows, columns, 1) "
                "(goal_gridworld.py:46-50) while reset() and step() return each image flattened to 100 floats "
                "(goal_gridworld.py:79-80, :118-119 and :124-125); no image artifact is served",
                "render() needs OpenCV and writes a PNG to the hard-coded RENDER_DIR (goal_gridworld.py:19 and "
                ":180-200), and this driver serves no render capability",
                "snapshot and restore are not offered: this package configures no checkpoint_by_backend profile, "
                "so the Gymnasium bridge's checkpoint route is not configured "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:992-998 and :1013-1015); the class also defines reset "
                "(goal_gridworld.py:66) and step (:104) and no get_state/set_state",
                "no physical device is modelled or was compared: this is an F0 grid world, not F3, and no "
                "measured robot was checked against it",
            ],
        },
    }
