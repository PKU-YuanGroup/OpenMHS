"""OpenMHS driver for gh.dimikout3/marsexplorer: the Mars Explorer grid-world environment (Gymnasium family).

The card's family helper fits the interface: ``Explorer`` is a legacy ``gym.Env`` and the Gymnasium bridge accepts
the legacy four-tuple ``(observation, reward, done, info)`` of ``step`` and the one-value ``reset`` of the clone
(``mars-explorer/mars_explorer/envs/explorer.py:38-92``, ``:207-216``).  The environment is registered as
``explorer-v01`` when ``mars_explorer`` is imported (``mars-explorer/mars_explorer/__init__.py:1-6``), so
``env_module`` names that package and the bridge imports it before ``gym.make``.  ``cap.world.step.v1`` takes
``{ticks, action}`` with ``action.index`` bounded by ``Discrete(4)`` (0 to 3); ``cap.world.reset.v1`` takes
``{seed, options}`` and ``cap.world.seed.v1`` takes ``{seed}``.  The bridge's ``autoreset`` is on, so a step after a
terminal state starts the next episode (the environment itself ends the episode; the wrapper starts the next one).
The device is simulated (R0): there is no hardware backend, no stop path to a machine and no operator-required limit.

The upstream is installed from the pinned tree itself: ``README.md:25`` and ``setup.sh:3`` install it with
``pip install -e mars-explorer``, and ``mars-explorer/setup.py:3-15`` is that nested project.  ``setup.py:14`` sets
``py_modules=[]`` with no ``packages``, so a non-editable wheel publishes no ``mars_explorer`` module; the driver
therefore adds the gate's mounted tree at ``/src/mars-explorer`` to the import path with ``site.addsitedir``, the
same operation that editable install's ``.pth`` file performs.  The upstream declares legacy ``gym``, ``numpy`` and
``pygame`` (``setup.py:8-12``) and its utilities import ``matplotlib.pyplot`` without declaring it
(``mars-explorer/mars_explorer/utils/randomMapGenerator.py:1-2``).

The ``fake`` backend is the package's own pure Python grid world; the gate cannot import the upstream stack there.
The class-level ``fidelity`` describes that fake (F0), and ``fidelity_by_backend["sim"]`` describes the real
environment the registration builds, so the endpoint on the real simulator does not publish the fake's contract.
The real environment was not installed, imported or run in this workspace; the orchestrator's run is the check.
"""

import site

from mhs.driver import Fact, GymnasiumDriver

EXPLORER = "mars-explorer/mars_explorer/envs/explorer.py"
SETTINGS = "mars-explorer/mars_explorer/envs/settings.py"
REGISTRY = "mars-explorer/mars_explorer/__init__.py"
SETUP = "mars-explorer/setup.py"
GENERATOR = "mars-explorer/mars_explorer/utils/randomMapGenerator.py"
LIDAR = "mars-explorer/mars_explorer/utils/lidarSensor.py"
VIEWER = "mars-explorer/mars_explorer/render/viewer.py"

#: The upstream's own install (README.md:25, setup.sh:3) is ``pip install -e mars-explorer``: the project is the
#: nested ``mars-explorer`` directory, not the archive root.  setup.py:14 ``py_modules=[]`` (with no ``packages``)
#: makes a non-editable wheel metadata-only, so the source directory is the import path an editable install leaves.
#: The gate mounts the pinned export at /src; ``site.addsitedir`` is the same operation a ``.pth`` file performs for
#: that editable install (it appends the real source directory; no file is copied, aliased or re-implemented).  A
#: missing mount is ignored by ``site.addsitedir``.
_SOURCE = "/src/mars-explorer"
site.addsitedir(_SOURCE)


class MarsExplorer(GymnasiumDriver):
    device_id = "mars-explorer"
    env_id = "explorer-v01"
    #: Importing mars_explorer runs the register(...) call at mars_explorer/__init__.py:3-6; the bridge imports it
    #: before gym.make, then makes the id in the legacy gym registry that holds it.
    env_module = "mars_explorer"
    native = "mars_explorer.envs:Explorer"
    backends = {"fake": ".fake:FakeExplorer"}
    action_space_ref = f"{EXPLORER}:32"
    #: A terminal step (out of bounds, collision, 95 percent explored or the step limit) ends an episode; the bridge
    #: starts the next episode on the following step instead of refusing it.  The environment itself never autoresets
    #: (explorer.py:185-197); this is the bridge wrapper's configuration, kept on so one command stream can continue
    #: after an episode ends.
    autoreset = True
    display_name = "Mars Explorer v0.1 (grid-world exploration)"
    vendor, model = "dimikout3", "mars_explorer 0.0.1"
    tags = ["mars", "exploration", "grid-world", "lidar", "reinforcement-learning", "simulation", "gym"]
    facts = [
        Fact("The gym environment explorer-v01 is registered with entry point mars_explorer.envs:Explorer when "
             "mars_explorer is imported", source="upstream_code", ref=f"{REGISTRY}:1-6"),
        Fact("Explorer subclasses the legacy gym.Env", source="upstream_code", ref=f"{EXPLORER}:12"),
        Fact("The action space is Discrete(4): four integer actions 0, 1, 2 and 3", source="upstream_code",
             ref=f"{EXPLORER}:32"),
        Fact("The observation space is a Box with minimum 0 and maximum 1", source="upstream_code",
             ref=f"{EXPLORER}:33"),
        Fact("The default map is 21 by 21 cells", source="upstream_code", ref=f"{SETTINGS}:5"),
        Fact("Action 0 moves one cell on the first axis, action 1 the opposite way, action 2 one cell on the second "
             "axis and action 3 the opposite way", source="upstream_code", ref=f"{EXPLORER}:111-120"),
        Fact("A move outside the map sets out_of_bounds and a move into an obstacle sets collision",
             source="upstream_code", ref=f"{EXPLORER}:128-141"),
        Fact("The step reward is the number of newly explored cells minus the movement cost", source="upstream_code",
             ref=f"{EXPLORER}:178-182"),
        Fact("The default movement cost is 0.2", source="upstream_code", ref=f"{SETTINGS}:7"),
        Fact("The episode ends when timeStep is greater than max_steps", source="upstream_code",
             ref=f"{EXPLORER}:187"),
        Fact("The default max_steps is 400", source="upstream_code", ref=f"{SETTINGS}:25"),
        Fact("The episode ends with bonus_reward when more than 95 percent of the map is explored",
             source="upstream_code", ref=f"{EXPLORER}:189-191"),
        Fact("The default bonus_reward is 400", source="upstream_code", ref=f"{SETTINGS}:26"),
        Fact("A collision or an out-of-bounds move ends the episode with collision_reward or out_of_bounds_reward",
             source="upstream_code", ref=f"{EXPLORER}:192-197"),
        Fact("The default collision_reward and out_of_bounds_reward are -400", source="upstream_code",
             ref=f"{SETTINGS}:27-28"),
        Fact("The lidar scans 32 channels with a range of 6 cells", source="upstream_code",
             ref=f"{SETTINGS}:31-32"),
        Fact("The default initial position is [0, 0]", source="upstream_code", ref=f"{SETTINGS}:4"),
        Fact("The default configuration places 12 obstacles with margins [1, 1] and obstacle size [2, 2]",
             source="upstream_code", ref=f"{SETTINGS}:12-23"),
        Fact("reset() takes no arguments and returns the initial observation", source="upstream_code",
             ref=f"{EXPLORER}:38-92"),
        Fact("step() returns the legacy four-tuple (observation, reward, done, info)", source="upstream_code",
             ref=f"{EXPLORER}:207-216"),
        Fact("reset() has no seed parameter and the class defines no seed() method", source="upstream_code",
             ref=f"{EXPLORER}:38"),
        Fact("Obstacle positions are drawn with numpy's global random generator (np.random.randint)",
             source="upstream_code", ref=f"{GENERATOR}:71-72"),
        Fact("The lidar resolution default is 200 samples", source="upstream_code", ref=f"{LIDAR}:6-7"),
        Fact("setup.py declares gym>=0.9.6, numpy>=1.19.2 and pygame>=2.0.0 and sets py_modules=[] with no "
             "packages", source="upstream_code", ref=f"{SETUP}:8-14"),
        Fact("The upstream README installs the nested project with pip install -e mars-explorer",
             source="upstream_code", ref="README.md:25"),
        Fact("setup.sh installs the nested project with pip install -e mars-explorer", source="upstream_code",
             ref="setup.sh:3"),
        Fact("randomMapGenerator.py and lidarSensor.py import matplotlib.pyplot at module import", source="upstream_code",
             ref=f"{GENERATOR}:1-2"),
        Fact("lidarSensor.py and randomMapGenerator.py use np.int, which NumPy removed in 1.24", source="upstream_code",
             ref=f"{LIDAR}:26"),
        Fact("The clone's conda environment pins Python 3.8.5, numpy 1.19.2 and matplotlib 3.3.2",
             source="upstream_code", ref="setup/enviroment.yml:38-57"),
        Fact("The clone's conda environment pins legacy gym 0.17.3", source="upstream_code",
             ref="setup/enviroment.yml:103"),
        Fact("Viewer.__init__ calls pygame.display.set_mode", source="upstream_code", ref=f"{VIEWER}:15"),
        Fact("render() constructs the Viewer on its first call; reset() and step() never do", source="upstream_code",
             ref=f"{EXPLORER}:100-106"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the last observation and grid state are kept and stay readable")
    #: The contract of the package's fake (pure Python grid world), not of the upstream simulator.  The fake copies
    #: the upstream's constants and rules but replaces numpy's global generator with Python's random.Random
    #: (fake.py), draws no rendered frame and integrates no physics, so F0 is the honest level.
    fidelity = {
        "engine": "analytic:mars-explorer pure Python grid-world fake",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "none",
            "seed_control": "none",
            "notes": "FakeExplorer.reset() takes no seed, like Explorer.reset() (explorer.py:38), and draws its map "
                     "with Python's random.Random (fake.py), so two resets do not repeat a trajectory; "
                     "cap.world.seed.v1 only records a seed for the next reset and the fake does not consume it.",
        },
        "timestep_ms": 0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the fake is a pure Python re-implementation of the grid world (fake.py), not the upstream simulator; "
            "it uses Python's random.Random and plain loops instead of numpy's global generator and vectorised "
            "lidar, so its random stream differs from upstream's",
            "kinematic grid world only: one step is one discrete move to a neighbouring cell, with no forces, "
            "velocities, contacts, actuator, sensor or noise dynamics (explorer.py:111-141, :207-216; F0)",
            "there is no rendering and no pygame viewer: the fake returns no rendered frame and "
            "cap.world.render.v1 is not bound (viewer.py:15 is reached only from render(), explorer.py:100-106)",
            "no wall-clock pacing and no fixed timestep: one step is one control transition, so timestep_ms is 0",
            "snapshot and restore are not offered: the fake exposes no get_state/set_state pair",
            "no physical device is modelled and the fake was never compared with the upstream environment",
        ],
    }
    #: The contract of the real environment that the registration builds (explorer-v01 -> mars_explorer.envs:Explorer,
    #: __init__.py:3-6).  It is the upstream grid world, still F0: one step attempts a move to an adjacent cell and the
    #: map is drawn from numpy's global RNG with no seed (explorer.py:38, randomMapGenerator.py:71-72, :38-39); reset()
    #: rebuilds the full map, lidar, position and trajectories (explorer.py:38-92), and there is no get_state/set_state
    #: pair (explorer.py:17-221).
    fidelity_by_backend = {
        "sim": {
            "engine": "gym:explorer-v01",
            "fidelity_level": "F0",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "The map generator draws obstacle positions and sizes from numpy's global RNG in the "
                         "default no-rows/no-columns branch (randomMapGenerator.py:69-72, :30, :38-39; "
                         "settings.py:15-16); Explorer never reads the inherited np_random generator "
                         "(explorer.py:17-221) and reset() takes no seed (explorer.py:38), so cap.world.seed.v1 "
                         "records a seed for the next reset but does not control the map and the same seed alone "
                         "does not reproduce a reset.",
            },
            "timestep_ms": 0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "One step attempts a move to an adjacent cell. A blocked or out-of-bounds attempt leaves position "
                "unchanged and ends the episode. Lidar is geometric ray casting, with no force, contact, actuator "
                "or sensor-noise dynamics (mars-explorer/mars_explorer/envs/explorer.py:111-141,155-173,185-197; "
                "mars-explorer/mars_explorer/utils/lidarSensor.py:20-68)",
                "the map layout that the lidar scans is drawn from numpy's global RNG (randomMapGenerator.py:71-72, "
                ":38-39) and reset() accepts no seed (explorer.py:38); the MHS seed is recorded for the next reset "
                "but is not used to draw the map, so cap.world.seed.v1 alone does not reproduce a trajectory",
                "no wall-clock pacing and no fixed timestep: one step advances timeStep by one control transition "
                "(explorer.py:164-173, :207-216), so timestep_ms is 0 (an event-driven analytic model)",
                "the observation is the 21 x 21 x 1 explored map and render() is a separate pygame viewer "
                "(mars-explorer/mars_explorer/envs/explorer.py:33,78-81,100-108; "
                "mars-explorer/mars_explorer/envs/settings.py:5); the bridge serializes that box as nested lists "
                "under values (441 numbers), not as a rendered frame "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:1525-1530); cap.world.render.v1 is not in the generated "
                "action list (REFERENCE.md:27-91), so the pygame viewer is not served",
                "snapshot and restore are not offered: Explorer exposes no get_state/set_state pair "
                "(explorer.py:17-221)",
                "no physical device is modelled and the model was never validated against one",
            ],
        },
    }
