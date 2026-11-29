"""OpenMHS driver for gh.greg-lund/gym-social-navigation: the SocialNavEnv gym environment.

``GymnasiumDriver`` is configuration only.  ``env_id`` names the registered training environment and the bridge derives
the whole contract from ``SocialNavEnv``'s spaces: ``cap.world.step.v1`` takes ``{ticks, action}`` with
``action.index`` bounded by the 10-value ``Discrete`` action list, ``cap.world.reset.v1`` takes ``{seed, options}`` and
``cap.world.seed.v1`` takes ``{seed}``.  The device is simulated (R0): there is no hardware backend and no
operator-required limit.

The upstream package imports ``gym``, ``numpy`` and ``matplotlib`` and reads the ETH pedestrian data files under
``gym_social_navigation/envs/data``.  The ``fake`` backend is this package's pure Python model of the class
(``fake.py``) and does not import the clone.  The ``sim`` backend is ``make_sim_env``.  Importing
``gym_social_navigation`` registers ``social-nav-train-env-v0`` with ``kwargs`` ``test=False``
(``gym_social_navigation/__init__.py:1-7``).  ``setup.py:5-8`` ships only ``*.csv`` and ``*.npy``, so a
non-editable install omits the ``.txt`` traces.  ``SocialNavEnv`` joins those traces onto the directory of its
own file (``social_nav_env.py:40-41``) and loads them with ``np.loadtxt`` (``social_nav_env.py:75``).
``make_sim_env`` therefore executes the pinned ``social_nav_env.py`` and calls ``SocialNavEnv(test=False)``,
the class and kwargs the registration names.  The loaded module is not inserted into the import table, and
the import path is left unchanged.  That sim path was not run here.

The class-level ``fidelity`` is the FAKE backend's own contract: ``fake.py`` is a pure Python kinematic stand-in
(F0) that never calls the upstream step.  The REAL simulator's complete contract is
``fidelity_by_backend["sim"]``: the pinned ``SocialNavEnv`` is a NumPy Dubins-car kinematic model over recorded
pedestrian traces, with no physics engine and no seed control (F0).  The two backends therefore publish different
engines, determinism and gaps.

This package is model-authored and unreviewed (``driver.lock.json``).  Every fact cites a line of the clone at the
pinned commit bdc8e72c0f7f738ebe99b6966b1c37af26a342af.
"""

import importlib.util
from pathlib import Path

from mhs.driver import Fact, GymnasiumDriver

ENV = "gym_social_navigation/envs/social_nav_env.py"
REGISTRATION = "gym_social_navigation/__init__.py"
_CLONE = Path("robots") / "greg-lund" / "gym-social-navigation"
_ENV_REL = Path("gym_social_navigation") / "envs" / "social_nav_env.py"
_TRAIN_REL = Path("gym_social_navigation") / "envs" / "data" / "train" / "biwi_eth_train.txt"


def _checkout() -> Path:
    """The pinned tree whose env module sits beside the ETH ``.txt`` traces.

    ``setup.py:5-8`` enables ``include_package_data`` and lists only ``*.csv`` and ``*.npy``, so the wheel
    omits the traces.  ``social_nav_env.py:40-41`` joins each file onto the directory of this module, and
    ``social_nav_env.py:75`` loads it with ``np.loadtxt``.  The worktree keeps the clone at
    ``robots/greg-lund/gym-social-navigation``; ``/src`` is the same commit when the install left the export
    there.
    """
    here = Path(__file__).resolve()
    candidates = [Path("/src")]
    candidates.extend(parent / _CLONE for parent in here.parents)
    candidates.append(Path.cwd() / _CLONE)
    seen: set[Path] = set()
    for root in candidates:
        try:
            key = root.resolve()
        except OSError:
            continue
        if key in seen:
            continue
        seen.add(key)
        try:
            if (root / _ENV_REL).is_file() and (root / _TRAIN_REL).is_file():
                return key
        except OSError:
            continue
    raise FileNotFoundError(
        f"{_TRAIN_REL.as_posix()} is not under /src or {_CLONE.as_posix()} (social_nav_env.py:40-44)")


def _load_social_nav():
    """Execute the pinned ``social_nav_env.py`` and return that module.

    ``gym_social_navigation/__init__.py:3-7`` registers ``social-nav-train-env-v0`` with entry point
    ``gym_social_navigation.envs:SocialNavEnv``.  Importing the installed package runs that registration, but
    ``setup.py:5-8`` does not ship ``data/train/*.txt``, and ``SocialNavEnv.__init__`` accepts only ``test``
    (``social_nav_env.py:8``) and joins each trace onto ``dirname(__file__)`` (``:40-41``).  Loading this
    file by its path makes ``__file__`` the checkout file, where those traces are.  The module object is
    that file.  It is not inserted into the import table, it is not an alias of ``gym_social_navigation``,
    and the import path is left unchanged.  The file imports ``gym``, ``matplotlib.pyplot`` and ``numpy``
    (``social_nav_env.py:1-4``) and defines ``SocialNavEnv`` (``:6``).
    """
    path = (_checkout() / _ENV_REL).resolve()
    spec = importlib.util.spec_from_file_location("social_nav_env", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load the pinned {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    loaded = getattr(module, "__file__", None)
    if loaded is None or Path(loaded).resolve() != path:
        raise ImportError(f"loaded {loaded}, not the pinned {path}")
    return module


def make_sim_env(**_options):
    """Build the training environment the registration names (``__init__.py:3-7``).

    The entry point is ``gym_social_navigation.envs:SocialNavEnv`` with ``kwargs`` ``test=False``.  The
    registration sets no ``max_episode_steps``.  This calls that class with that flag.  The constructor
    reads ``data/train/*.txt`` (``social_nav_env.py:35-44``, ``:75``) and calls ``reset`` (``:65``).
    ``render`` is not called; it is the method that draws with pyplot (``social_nav_env.py:296-317``).
    The returned object is the upstream instance.
    """
    return _load_social_nav().SocialNavEnv(test=False)


class SocialNav(GymnasiumDriver):
    device_id = "social-nav"
    env_id = "social-nav-train-env-v0"
    env_module = "gym_social_navigation"         # importing it runs register(...) at __init__.py:1-12
    env_kwargs = {"test": False}                 # registration kwargs at gym_social_navigation/__init__.py:3-7
    autoreset = True                             # a step after a terminal state starts a new episode
    native = "gym_social_navigation.envs:SocialNavEnv"
    backends = {"fake": ".fake:FakeSocialNavEnv", "sim": make_sim_env}
    display_name = "Social Navigation Gym environment (social-nav-train-env-v0)"
    vendor, model = "greg-lund", "gym_social_navigation 0.0.1"
    tags = ["social-navigation", "pedestrian", "dubins-car", "reinforcement-learning", "simulation", "gym"]
    facts = [
        Fact("The package registers social-nav-train-env-v0 with kwargs test=False and social-nav-test-env-v0 with "
             "kwargs test=True; both use the entry point gym_social_navigation.envs:SocialNavEnv",
             source="upstream_code", ref=f"{REGISTRATION}:3-12"),
        Fact("Importing gym_social_navigation runs gym.envs.registration.register for both environment ids",
             source="upstream_code", ref=f"{REGISTRATION}:1-12"),
        Fact("setup includes package data for csv and npy files only",
             source="upstream_code", ref="setup.py:5-8"),
        Fact("The constructor joins each pedestrian file onto the directory of this module",
             source="upstream_code", ref=f"{ENV}:40-41"),
        Fact("parse_data loads each pedestrian file with np.loadtxt",
             source="upstream_code", ref=f"{ENV}:74-75"),
        Fact("The environment uses data from the ETH Pedestrian dataset", source="vendor_doc", ref="README.md:3"),
        Fact("The test flag selects the data/val files; otherwise the data/train files are used",
             source="upstream_code", ref=f"{ENV}:31-38"),
        Fact("The robot keeps 3 previous states per agent, tracks at most 4 agents within a 10-unit proximity radius, "
             "uses 4 path points and requires a normalised start-goal distance of at least 0.45",
             source="upstream_code", ref=f"{ENV}:11-18"),
        Fact("The maximum robot velocity is 0.75 m/s, velocity is discretised by 0.25 m/s and the fixed steering "
             "angle is 30 degrees", source="upstream_code", ref=f"{ENV}:12-14"),
        Fact("An episode lasts 60 s", source="upstream_code", ref=f"{ENV}:19"),
        Fact("The dataset timestep is 0.4 s and the episode time is divided by it to give the step limit",
             source="upstream_code", ref=f"{ENV}:51-52"),
        Fact("The observation space is a Box of 3 + 2*num_agents*(agent_hist+1) + 2*num_path_points values with "
             "low 0 and high 1", source="upstream_code", ref=f"{ENV}:55-58"),
        Fact("The action list has three left actions, four straight actions (including speed 0) and three right "
             "actions; the action space is Discrete(len(actions))",
             source="upstream_code", ref=f"{ENV}:59-60"),
        Fact("The reward weights are alpha 3.5 for the change in path distance and beta 5 for the change in goal "
             "distance; the goal reward is 10, the collision penalty 20 and the out-of-bounds penalty 15",
             source="upstream_code", ref=f"{ENV}:22-26"),
        Fact("The goal threshold is 0.05 and the collision distance is 0.30",
             source="upstream_code", ref=f"{ENV}:27-28"),
        Fact("A reset picks a random dataset, a random start time and a random start and goal position",
             source="upstream_code", ref=f"{ENV}:192-205"),
        Fact("Step moves the pose with the fixed steering angle and timestep, then computes the reward from the "
             "change in goal distance and path distance", source="upstream_code", ref=f"{ENV}:224-263"),
        Fact("A collision ends the episode with -collision_penalty, reaching the goal with goal_reward, the time "
             "limit with the current reward and leaving the unit square with -out_of_bounds_penalty",
             source="upstream_code", ref=f"{ENV}:266-292"),
        Fact("The class derives from gym.Env", source="upstream_code", ref=f"{ENV}:1-6"),
        Fact("The observation and action spaces are gym.spaces.Box and gym.spaces.Discrete",
             source="upstream_code", ref=f"{ENV}:58-60"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; the fidelity_by_backend paragraph of
    #: MHS/sdk/docs/driver-authoring.md).  ``fake.py`` is a pure Python stand-in: it re-implements the 43-value
    #: observation, the 10-value action list and the kinematic pose update but never calls the upstream
    #: ``SocialNavEnv.step`` (social_nav_env.py:219-294), so its level is F0.  The real simulator's complete
    #: contract is ``fidelity_by_backend["sim"]`` below and does not inherit this engine, determinism note or gaps.
    fidelity = {
        # Not the upstream environment: the real step is SocialNavEnv.step (social_nav_env.py:219-294).
        "engine": "analytic:FakeSocialNavEnv (pure Python kinematic Dubins-car stand-in; upstream "
                  "SocialNavEnv.step not called)",
        "fidelity_level": "F0",
        "determinism": {
            # The fake reseeds Python's random.Random from reset(seed) (fake.py:144-148).  Upstream reset() takes no
            # seed and draws from numpy's global generator (social_nav_env.py:186-205).
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "reset(seed) reseeds the fake's Python random.Random (fake.py:144-148), which draws the fake's "
                     "synthetic start, goal and trace; upstream reset() takes no seed or options "
                     "(social_nav_env.py:186) and draws from numpy's global generator "
                     "(social_nav_env.py:117-121, :138, :192 and :200), so one seed does not replay both. "
                     "cap.world.seed.v1 stores the seed for the fake's next reset, so seed_control is parameter",
        },
        # The fake copies the upstream dataset timestep 0.4 s (social_nav_env.py:51) and applies it once per step.
        "timestep_ms": 400.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: the fake is a pure Python kinematic Dubins-car stand-in that never calls "
            "SocialNavEnv.step (social_nav_env.py:219-294); it models no forces, contacts, friction, actuators, "
            "sensors or noise, and there is no physics engine",
            "the pedestrian trace in the fake is synthetic two-agent test data, not the ETH Pedestrian dataset "
            "(README.md:3) the clone loads with np.loadtxt (social_nav_env.py:74-75); the real trace is not modelled",
            "the fake reproduces the 43-value observation layout but draws its start and goal from a narrow safe band "
            "instead of the clone's full unit square (social_nav_env.py:117-121), and no rendering was run",
            "no wall-clock pacing: realtime_factor 0, ticks advance simulated time by timestep_ms (0.4 s) only",
            "the driver sets autoreset=True: a step after a terminal state resets the world and starts a new "
            "episode, whereas upstream SocialNavEnv requires an explicit reset() and keeps the terminal state "
            "(social_nav_env.py:294)",
            "upstream reset() takes no seed or options (social_nav_env.py:186), so the fake's seed/options parameters "
            "and the bridge's seed control do not exist on the upstream environment",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
            "no physical device is modelled and the fake was not compared with the upstream environment or a "
            "physical device",
        ],
    }
    #: The REAL simulator's complete contract.  ``make_sim_env`` executes the pinned
    #: ``gym_social_navigation/envs/social_nav_env.py`` and constructs the registered ``SocialNavEnv(test=False)``
    #: (gym_social_navigation/__init__.py:3-7).  Every value below cites the upstream line that states it; where
    #: the clone states nothing, the gaps say so instead of inventing a value.
    fidelity_by_backend = {
        "sim": {
            # Engine: SocialNavEnv.step moves the pose with the fixed steering angle and the dataset timestep
            # (social_nav_env.py:224-241); numpy is the only numerical library and there is no physics engine.
            "engine": "custom:gym_social_navigation.envs.SocialNavEnv (NumPy Dubins-car kinematic update; no "
                      "physics engine)",
            # F0: positions and state transitions are modelled directly (social_nav_env.py:224-241); there are no
            # forces, contacts, friction, actuator, sensor or noise dynamics (see gaps), so F1/F2 are not claimed.
            "fidelity_level": "F0",
            "determinism": {
                # reset(self) takes no seed or options (social_nav_env.py:186) and draws the dataset, time, start
                # and goal from numpy's global generator (social_nav_env.py:117-121, :138, :192 and :200).  The
                # bridge accepts cap.world.seed.v1 / reset seed for compatibility, but the environment never reads it.
                "kind": "none",
                "seed_control": "none",
                "notes": "SocialNavEnv.reset(self) takes no seed or options (social_nav_env.py:186) and draws the "
                         "dataset, start time, start, goal and heading from numpy's global generator with "
                         "np.random.randint, np.random.random and np.random.normal (social_nav_env.py:117-121, "
                         ":138, :192 and :200); no seeding code exists, so cap.world.seed.v1 and the reset seed "
                         "cannot select or replay a run. The bridge stores a pending seed for the next reset, but "
                         "SocialNavEnv.reset() accepts no keyword and the value cannot seed the np.random global "
                         "generator that reset draws from",
            },
            # self.timestep = 0.4 s is the dataset discretisation used by every pose update
            # (social_nav_env.py:51 and :224-241), and step increments self.time by one (social_nav_env.py:247).
            "timestep_ms": 400.0,
            # step sleeps nowhere (social_nav_env.py:219-294); the only pause is render's plt.pause(0.05)
            # (social_nav_env.py:317), and render is not part of the served step.  No wall-clock pacing is declared.
            "realtime_factor": 0,
            # Only step advances the dataset time (social_nav_env.py:247); reset sets it (social_nav_env.py:199-203)
            # and nothing runs on a background clock.
            "clock": "lockstep",
            # reset replaces the dataset, time, start, goal, path and pose history (social_nav_env.py:186-208).
            "reset": "full",
            # The clone defines reset (social_nav_env.py:186), step (:219) and render (:296) and no get_state/set_state.
            "snapshot_restore": False,
            "gaps": [
                "no physics engine and no dynamics beyond the kinematic pose update: SocialNavEnv.step moves the "
                "pose directly with the fixed 30-degree steering angle and the 0.4 s dataset timestep "
                "(social_nav_env.py:14, :51 and :224-241); it models no forces, contact dynamics, friction, "
                "actuator, sensor or noise dynamics, and the only contact is the collision distance test "
                "(social_nav_env.py:266-275)",
                "pedestrians replay the ETH Pedestrian dataset traces loaded with np.loadtxt "
                "(social_nav_env.py:67-109; README.md:3); they do not react to the robot, and the robot's only "
                "interaction with them is the collision-distance check in step (social_nav_env.py:266-275) and the "
                "start-clearance check in reset (social_nav_env.py:128-135)",
                "no wall-clock pacing: realtime_factor 0; step increments self.time by one dataset timestep "
                "(social_nav_env.py:51 and :247). The render method's plt.pause(0.05) (social_nav_env.py:317) is "
                "not part of step and cap.world.render.v1 is unbound",
                "no seed control: reset(self) takes no seed or options (social_nav_env.py:186) and draws the "
                "dataset, start time, start, goal and heading from numpy's global generator "
                "(social_nav_env.py:117-121, :138, :192 and :200), so the bridge's cap.world.seed.v1 and the reset "
                "seed do not control or replay a run",
                "the driver sets autoreset=True, so a step after a terminal state resets the real environment and "
                "starts a new episode; upstream SocialNavEnv.step requires an explicit reset() and keeps the "
                "terminal state (social_nav_env.py:219-294)",
                "rendering with matplotlib pyplot (social_nav_env.py:296-317) is not part of the served step; "
                "cap.world.render.v1 is unbound and no camera or display is modelled",
                "snapshot_restore is false: the clone defines reset (social_nav_env.py:186), step (:219) and render "
                "(:296) and no get_state/set_state",
                "no physical device is modelled or was compared: F3 is not claimed",
            ],
        },
    }
