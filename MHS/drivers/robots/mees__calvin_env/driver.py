"""OpenMHS driver for gh.mees/calvin_env: the CALVIN PyBullet table-top environment (a Gymnasium family driver).

``PlayTableSimEnv`` is a legacy Gym environment: ``reset(robot_obs, scene_obs)`` returns one observation and
``step(action)`` returns the four-value ``(obs, reward, done, info)`` tuple, with ``reward`` always 0 and ``done``
always False (play_table_env.py:170-174 and :222-243).  The class defines no ``action_space``.
``Robot.apply_action`` accepts the four public dictionaries and, when the action is not a dictionary, a length-7
relative sequence (robot.py:245-291 and :281-283).  The fake publishes no action space, so those dictionaries pass
through unchanged and an invalid gripper command is a device fault.  The sim factory assigns a NumPy ``float64``
Box of shape ``(7,)`` with infinite bounds for that sequence.  The class action table stays empty.  ``make_bridge``
constructs, on sim, a bridge that supplies the membership limiting the gripper element to exactly -1 or 1
(robot.py:295).  The first six components are scaled and not clipped (robot.py:228-237).  The
dataset replay script steps the same sequence (``data["rel_actions"]``, reset_env_rendered_episode.py:58).  A
GymnasiumDriver is configuration only, so this package narrows the reset contract to the seed the legacy ``seed()``
method supports.  Its one method is the family's bridge hook ``make_bridge``, which constructs the sim bridge.

The device is a simulator (R0): there is no hardware backend and no physical stop.  The
``fake`` backend is the package's own pure Python kinematic stand-in for the class named by ``native`` (F0); the
``sim`` backend builds the real upstream environment.  calvin_env registers no gym/gymnasium id: its package
``__init__`` holds metadata only (``calvin_env/__init__.py:1-10``), so ``env_id`` is None and the class declares a
``backends["sim"]`` factory.  ``pip install .`` installs the packages ``find_packages()`` returns and no
``package_data`` (``setup.py:40-42``), so the factory takes the upstream configuration and assets from the pinned
checkout the gate mounts (the checkout the README clones and installs, ``README.md:5-12``) and builds the installed
``PlayTableSimEnv`` from the upstream ``config_data_collection`` configuration with the replay script's headless
environment configuration (``calvin_env/scripts/reset_env_rendered_episode.py:35-37``); ``use_egl`` keeps the
configuration's ``true`` (``conf/env/play_table_env.yaml:11``).  The constructor's last statement logs
``get_git_commit_hash(Path(calvin_env.__file__))`` (``calvin_env/envs/play_table_env.py:72``), which opens
``git.Repo(search_parent_directories=True)`` on the installed package and reads its index and HEAD
(``calvin_env/utils/utils.py:113-119``); a wheel or editable tree installed from a ``git archive`` has no
repository above it, so that lookup raises after the world, robot and cameras are built.  The factory calls the
upstream constructor on the object and catches only that missing-repository exception; it creates no repository,
changes no ``sys.path`` or ``sys.modules`` and copies nothing.  It then sets ``action_space`` on that instance to a
NumPy-backed ``float64`` Box of shape ``(7,)`` with infinite bounds, so the bridge passes a float vector into
``relative_to_absolute``.  The simulation itself is the real pybullet model.

``fidelity`` describes the fake (kinematic, F0).  ``fidelity_by_backend["sim"]`` describes the real PyBullet model
(F1), so the sim endpoint does not publish the fake's contract (spec 05-fidelity FID-002).  Every fact cites a line of
the clone at the pinned commit 797142c588c21e76717268b7b430958dbd13bf48.  This package is model-authored and
unreviewed (``reviewed_by`` stays null).  ``sim.lock.json`` is the record of the gate on the real simulator.
"""

import os
from pathlib import Path

from mhs.bridge.gymnasium import GymnasiumBridge
from mhs.driver import Fact, GymnasiumDriver

ENV = "calvin_env/envs/play_table_env.py"
ROBOT = "calvin_env/robot/robot.py"
SCENE = "calvin_env/scene/play_table_scene.py"
ENV_CONF = "conf/env/play_table_env.yaml"
PANDA_CONF = "conf/robot/panda.yaml"
STATIC_CAMERA_CONF = "conf/cameras/cameras/static.yaml"
GRIPPER_CAMERA_CONF = "conf/cameras/cameras/gripper.yaml"
TACTILE_CAMERA_CONF = "conf/cameras/cameras/tactile.yaml"
DATA_COLLECTION_CONF = "conf/config_data_collection.yaml"
HEADLESS_SCRIPT = "calvin_env/scripts/reset_env_rendered_episode.py"
UTILS = "calvin_env/utils/utils.py"
#: The pinned clone, relative to the OpenMHS tree root (the gate mounts it read-only beside the export).
CLONE = Path("robots/mees/calvin_env")
CONFIG_NAME = "config_data_collection"
SETUP = "setup.py"
DATA = Path("data")
DATA_MARKER = DATA / "franka_panda" / "panda_longer_finger.urdf"


def _clone_root() -> Path:
    """The pinned checkout that holds ``conf/`` and ``data/``.

    ``setup.py:40-42`` installs only the packages ``find_packages()`` returns and no ``package_data``, so the
    installed distribution has neither the Hydra configuration nor the URDF/mesh assets.  The gate mounts the
    checkout read-only at the card's ``local_path``; the export at ``/src`` is the same tree when an editable
    install mounts it.  The driver's own parents lead to the tree root, so this search is the same in the gate and
    in a checkout.
    """
    roots: list[Path] = [Path("/src"), Path.cwd()]
    for entry in os.environ.get("PYTHONPATH", "").split(os.pathsep):
        if entry:
            roots.append(Path(entry))
    here = Path(__file__).resolve()
    roots.extend(parent / CLONE for parent in here.parents)
    seen: set[str] = set()
    for root in roots:
        # Absolute but not symlink-resolved: the mounted path is the path the gate reads, and a host-side alias
        # (a firmlink or a bind-mount synonym) may not exist inside the gate container.
        root = Path(os.path.abspath(root))
        key = os.path.normcase(str(root))
        if key in seen:
            continue
        seen.add(key)
        try:
            if ((root / DATA_COLLECTION_CONF).is_file()
                    and (root / ENV_CONF).is_file()
                    and (root / DATA_MARKER).is_file()):
                return root
        except OSError:
            continue
    raise FileNotFoundError(
        f"the pinned checkout ({CLONE.as_posix()}) with {DATA_COLLECTION_CONF}, {ENV_CONF} and "
        f"{DATA_MARKER.as_posix()} is not under /src, PYTHONPATH, the working directory or the driver's tree; "
        "the real environment needs its configuration and assets")


def _compose_config(root: Path):
    """Compose the upstream data-collection configuration with an absolute ``data_path``.

    ``PlayTableScene`` keeps an absolute ``data_path`` as given and otherwise joins a relative one to
    ``Path(__file__).parents[2]`` (``calvin_env/scene/play_table_scene.py:32-35``), which for the installed
    distribution is site-packages; ``setup.py:40-42`` installs no ``data/``, so the checkout's absolute path is the
    one the scene and the robot URDF search use.

    The composed nodes are read-only (Hydra 1.3 composes in struct mode), so callers must copy them rather than
    mutate them.
    """
    import hydra
    from hydra.core.global_hydra import GlobalHydra

    global_hydra = GlobalHydra.instance()
    if global_hydra.is_initialized():
        global_hydra.clear()
    hydra.initialize_config_dir(config_dir=str((root / "conf").resolve()), version_base=None)
    return hydra.compose(config_name=CONFIG_NAME,
                         overrides=[f"data_path={(root / DATA).resolve().as_posix()}"])


def _sim_action_space():
    """NumPy-backed ``float64`` Box of shape ``(7,)`` with infinite bounds, for the sim instance only.

    ``relative_to_absolute`` copies the vector and multiplies the position and orientation slices in place
    (``calvin_env/robot/robot.py:228-233``).  A Python list of JSON numbers becomes an integer array, and that
    multiply fails.  A float64 Box makes the bridge convert the vector to floats
    (``MHS/sdk/src/mhs/bridge/gymnasium.py:2854-2860``).  Infinite bounds publish no finite box limits.  The gripper
    membership stays the declared limit (``robot.py:295``).  The class defines no action space.  The non-dictionary
    sequence begins at ``robot.py:281``.  The fake publishes no action space of its own.
    """
    import numpy as np

    class Box:
        """A Box the bridge recognises by name, with NumPy ``low`` and ``high``."""

    space = Box()
    space.shape = (7,)
    space.dtype = np.float64
    space.low = np.full((7,), -np.inf, dtype=np.float64)
    space.high = np.full((7,), np.inf, dtype=np.float64)
    return space


def make_sim_env(**_options):
    """Build the installed real ``PlayTableSimEnv`` from the pinned configuration and assets.

    The upstream registers no gym id, so this is the package's sim factory.  It composes the same Hydra
    configuration the replay script's headless environment configuration uses
    (``reset_env_rendered_episode.py:35-37``) and calls the upstream constructor with that configuration's three
    arguments: ``show_gui=False`` (no window), ``use_vr=False`` (no shared-memory server) and ``use_scene_info=True``.
    ``use_egl`` stays as configured
    (``conf/env/play_table_env.yaml:11``).  The composed node is in struct mode, which refuses ``pop`` (the last
    run failed with "DictConfig in struct mode does not support pop full_key: env._target_"); ``OmegaConf.to_container``
    copies and resolves the node into a plain mapping, from which the Hydra ``_target_``/``_recursive_`` keys are then
    removed without changing the loaded configuration.  The constructor's last statement logs
    ``get_git_commit_hash(Path(calvin_env.__file__))`` (``play_table_env.py:72``), which opens
    ``git.Repo(search_parent_directories=True)`` (``utils.py:113-119``); the installed tree is built from a
    ``git archive`` and has no repository above it, so that provenance lookup raises after the world, robot and
    cameras are built.  The object is held and its own ``__init__`` is called, so only that missing-repository
    exception is caught; no repository, copy, alias or ``sys.path``/``sys.modules`` entry is created.  After
    construction the factory assigns ``action_space`` to a NumPy-backed float64 Box of shape ``(7,)`` with infinite
    bounds, the relative sequence ``apply_action`` already accepts (robot.py:281-283), so the bridge converts the
    vector to floats.  The space has no finite bounds.  It does not wrap the instance, replace ``step`` or ``reset``,
    or change what a legal action means.  The physics, rendering, observations and rewards are the upstream ones.
    """
    import git
    import hydra
    from omegaconf import OmegaConf

    root = _clone_root()
    cfg = _compose_config(root)
    composed = OmegaConf.to_container(cfg.env, resolve=True)
    if not isinstance(composed, dict):
        raise TypeError(f"{CONFIG_NAME}'s env node did not compose to a mapping")
    target = str(composed.pop("_target_"))
    composed.pop("_recursive_", None)
    composed.pop("_convert_", None)
    kwargs = dict(composed)
    kwargs.update(show_gui=False, use_vr=False, use_scene_info=True)
    cls = hydra.utils.get_class(target)
    env = cls.__new__(cls)
    try:
        env.__init__(**kwargs)
    except (git.exc.InvalidGitRepositoryError, git.exc.NoSuchPathError):
        # The only such lookup is the constructor's last statement; the robot, scene and cameras are already built.
        if getattr(env, "robot", None) is None or getattr(env, "scene", None) is None:
            raise
    env.action_space = _sim_action_space()
    return env


class _SimMembershipBridge(GymnasiumBridge):
    """The stock bridge, plus the gripper membership on the sim sequence only.

    The class action table is empty.  A backend with no length-7 ``float64`` box, including the fake, keeps
    the open action object.  The sim factory assigns that box for the non-dictionary sequence
    (``calvin_env/robot/robot.py:281-283``).  Its bounds are infinite, so the stock bridge derives no finite
    limit.  ``apply_action`` asserts the gripper is ``-1`` or ``1`` (``robot.py:295``); this method adds only
    that membership.
    """

    def action_limits(self):
        limits = super().action_limits()
        space = getattr(self._env, "action_space", None)
        shape = tuple(getattr(space, "shape", ()) or ())
        dtype = getattr(space, "dtype", None)
        dtype_name = getattr(dtype, "name", None) or getattr(dtype, "__name__", None)
        if shape != (7,) or dtype_name != "float64" or not hasattr(space, "low") or not hasattr(space, "high"):
            return limits
        limits = dict(limits)
        limits["action.values[6]"] = {
            "allowed": [-1, 1],
            "source": "upstream_code",
            "ref": f"{ROBOT}:295",
        }
        return limits


class CalvinPlayTable(GymnasiumDriver):
    device_id = "calvin_env"
    device_kind = "world.sim"
    mode = "simulated"
    risk = "R0"
    native = "calvin_env.envs.play_table_env:PlayTableSimEnv"
    #: ``sim`` is a callable, so the locked string backends stay the package-relative fake entry (gate G2 compares
    #: only an all-string mapping, and driver.lock.json is not this round's to change).
    backends = {"fake": ".fake:FakePlayTableSimEnv", "sim": make_sim_env}
    env_id = None  # no gym/gymnasium id is registered in the clone (calvin_env/__init__.py:1-10)
    #: No class action table.  The fake publishes no action space, so the step action stays the open object and the
    #: four public dictionaries pass through (robot.py:245-291).  The sim bridge supplies the gripper membership.
    display_name = "CALVIN PlayTableSimEnv (PyBullet table-top environment)"
    vendor, model = "Mees", "CALVIN PlayTableSimEnv"
    tags = ["calvin", "simulation", "pybullet", "gym", "manipulation", "reinforcement-learning", "world"]
    facts = [
        Fact("PlayTableSimEnv is a gym.Env subclass", source="upstream_code", ref=f"{ENV}:27"),
        Fact("calvin_env registers no gym or gymnasium environment id; its package __init__ holds only version and "
             "author metadata", source="upstream_code", ref="calvin_env/__init__.py:1-10"),
        Fact("The README clones the repository recursively and installs the checkout with pip install -e .",
             source="vendor_doc", ref="README.md:5-12"),
        Fact("setup.py installs only the packages find_packages returns and declares no package_data",
             source="upstream_code", ref=f"{SETUP}:40-42"),
        Fact("PlayTableScene keeps an absolute data_path as given and otherwise joins a relative one to "
             "Path(__file__).parents[2]", source="upstream_code", ref=f"{SCENE}:21-35"),
        Fact("The constructor takes bullet_time_step and control_freq (default 30) and sets action_repeat to "
             "int(bullet_time_step // control_freq)", source="upstream_code", ref=f"{ENV}:28-53"),
        Fact("The play_table_env configuration sets bullet_time_step 240.0 and control_freq 30",
             source="upstream_code", ref=f"{ENV_CONF}:5-12"),
        Fact("initialize_bullet sets the physics timestep to 1.0 / bullet_time_step", source="upstream_code",
             ref=f"{ENV}:126"),
        Fact("initialize_bullet connects a DIRECT pybullet client, and the use_egl branch loads the eglRenderer "
             "plugin into it", source="upstream_code", ref=f"{ENV}:94-113"),
        Fact("The physics engine parameter deterministicOverlappingPairs is set to 1", source="upstream_code",
             ref=f"{ENV}:123"),
        Fact("reset(robot_obs, scene_obs) resets the scene and robot, advances one physics step and returns get_obs()",
             source="upstream_code", ref=f"{ENV}:170-174"),
        Fact("seed(seed) sets np_random with gym.utils.seeding.np_random and returns [seed]", source="upstream_code",
             ref=f"{ENV}:176-179"),
        Fact("step(action) applies robot.apply_action(action), advances physics action_repeat times, steps the scene "
             "and returns obs, 0, False, info", source="upstream_code", ref=f"{ENV}:222-243"),
        Fact("get_camera_obs renders every camera to an rgb and a depth array", source="upstream_code",
             ref=f"{ENV}:181-189"),
        Fact("get_obs returns the camera observations and the robot and scene state observations", source="upstream_code",
             ref=f"{ENV}:191-196"),
        Fact("get_state_obs returns robot_obs from Robot.get_observation() and scene_obs from PlayTableScene.get_obs()",
             source="upstream_code", ref=f"{ENV}:198-213"),
        Fact("get_info returns robot_info and, when use_scene_info is set, scene_info", source="upstream_code",
             ref=f"{ENV}:215-220"),
        Fact("serialize returns the robot and scene state, and reset_from_storage loads a pickle file; there is no "
             "get_state/set_state pair", source="upstream_code", ref=f"{ENV}:245-264"),
        Fact("The constructor logs get_git_commit_hash(Path(calvin_env.__file__)) after the environment is loaded and "
             "the cameras are built", source="upstream_code", ref=f"{ENV}:72"),
        Fact("get_git_commit_hash opens git.Repo(search_parent_directories=True) on the package's parent, reads "
             "repo.index.diff(None) and returns repo.head.object.hexsha", source="upstream_code",
             ref=f"{UTILS}:113-119"),
        Fact("The replay script's headless environment configuration composes config_data_collection and "
             "instantiates cfg.env with show_gui=False, use_vr=False and use_scene_info=True",
             source="upstream_code", ref=f"{HEADLESS_SCRIPT}:35-37"),
        Fact("config_data_collection selects no_cameras, calvin_scene_D and panda_longer_finger",
             source="upstream_code", ref=f"{DATA_COLLECTION_CONF}:12-16"),
        Fact("The play_table_env configuration keeps use_egl true and show_gui false", source="upstream_code",
             ref=f"{ENV_CONF}:7-11"),
        Fact("Robot.get_observation returns the tcp position, the tcp orientation, the gripper opening width, the "
             "seven arm joint states and the gripper action", source="upstream_code", ref=f"{ROBOT}:181-212"),
        Fact("Robot.apply_action accepts the dict types joint_rel, joint_abs, cartesian_rel and cartesian_abs, plus "
             "a raw relative action array", source="upstream_code", ref=f"{ROBOT}:245-291"),
        Fact("A sequence of length 7 is a relative cartesian action passed to relative_to_absolute",
             source="upstream_code", ref=f"{ROBOT}:281-283"),
        Fact("The relative action scales default to max_rel_pos 0.02 and max_rel_orn 0.05", source="upstream_code",
             ref=f"{ROBOT}:33-34"),
        Fact("relative_to_absolute multiplies the relative position by max_rel_pos and the relative orientation by "
             "max_rel_orn", source="upstream_code", ref=f"{ROBOT}:228-237"),
        Fact("The gripper action must be -1 or 1", source="upstream_code", ref=f"{ROBOT}:293-295"),
        Fact("The configured gripper joint limits are 0 to 0.04", source="upstream_code", ref=f"{PANDA_CONF}:12"),
        Fact("The panda configuration sets euler_obs true, so the tcp orientation is three Euler angles",
             source="upstream_code", ref=f"{PANDA_CONF}:22"),
        Fact("The static camera is configured at 200 by 200 pixels", source="upstream_code",
             ref=f"{STATIC_CAMERA_CONF}:7-8"),
        Fact("The gripper camera is configured at 84 by 84 pixels", source="upstream_code",
             ref=f"{GRIPPER_CAMERA_CONF}:7-8"),
        Fact("The tactile camera is configured at 120 by 160 pixels", source="upstream_code",
             ref=f"{TACTILE_CAMERA_CONF}:3-4"),
        Fact("PlayTableScene.get_obs concatenates door, button, switch, light and movable-object states",
             source="upstream_code", ref=f"{SCENE}:152-160"),
        Fact("get_env loads the dataset's merged Hydra configuration and instantiates the environment",
             source="upstream_code", ref=f"{ENV}:267-286"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the world state is kept and stays readable")
    #: The upstream reset takes the initial scene and robot observations, not a seed or options.  The bridge's legacy
    #: path passes a seed to seed() before reset.  On sim the scene keeps the constructor RNG
    #: (play_table_env.py:57-60,176-179).  Options are not forwarded, so the contract advertises only the seed.
    _RESET_INPUTS = {
        "seed": {"type": "integer", "minimum": 0,
                 "description": "Seed passed to the legacy seed() method before reset. On sim, the scene retains "
                                "its constructor RNG."},
    }
    #: The fake's contract: a kinematic stand-in that does not integrate the upstream physics, so F0.  The real
    #: PyBullet model is described by fidelity_by_backend["sim"] below.  timestep_ms is the nominal control period the
    #: fake mirrors: action_repeat 8 physics ticks at 1/240 s from the configuration
    #: (conf/env/play_table_env.yaml:5-12, play_table_env.py:53 and :126), i.e. 1/30 s; the fake's tick loop does no
    #: physics.
    fidelity = {
        "engine": "analytic:kinematic",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the upstream seed() feeds gym.utils.seeding.np_random and the fake seeds Python's random.Random; "
                     "one implementation repeats a scene draw for one seed, but the two generators differ, so a seed "
                     "does not give the same trajectory on the fake and on a pybullet run",
        },
        "timestep_ms": 1000.0 / 30.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "kinematic/analytic F0: no pybullet rigid-body dynamics, contacts, inverse kinematics, motors or sensors: "
            "the fake advances a kinematic tcp pose and a small scene state, so objects never move and contacts are "
            "not computed",
            "the camera arrays are 4x4 RGB and 4x4 depth placeholders; the configured static camera is 200x200 and "
            "the gripper camera 84x84 (conf/cameras/cameras/static.yaml:7-8 and gripper.yaml:7-8), so NOT COVERED: "
            "the full-resolution rgb and depth camera arrays",
            "the scene model is one door, one button, one switch, one light and three movable poses, not the configured "
            "CALVIN scene objects; scene_obs is a simplified flat list",
            "the upstream reset(robot_obs, scene_obs) inputs are not exposed by the bridge's legacy reset path: only a "
            "seed reaches the environment, and reset options are not forwarded",
            "the fake was never compared with a pybullet run: the real environment is described separately by "
            "fidelity_by_backend['sim'] and was not executed in this session",
            "snapshot and restore are not offered: the environment exposes no get_state or set_state",
        ],
    }
    #: The real simulator's contract (F1).  Commands advance physics during both reset and step
    #: (play_table_env.py:170-174, play_table_scene.py:131-144, play_table_env.py:235-239).  The served DIRECT,
    #: non-VR path bypasses the paced VR branch (play_table_env.py:82-113,222-243).  realtime_factor stays 0.
    #: timestep_ms is the nominal control period 1000/30 ms: one protocol tick is one env.step of action_repeat 8
    #: physics steps of 1/240 s (conf/env/play_table_env.yaml:5-12, play_table_env.py:53,126,235-243).  There is no
    #: timing_by_backend entry.  The stock family publishes no operating notes for this untimed backend, so the
    #: timing, reset and checkpoint facts are in the gaps.
    fidelity_by_backend = {
        "sim": {
            "engine": "pybullet:PlayTableSimEnv",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "The scene samples object poses using the constructor's generator. Later seed() calls "
                         "only replace the environment's generator. On 2026-11-30, observations and hashes matched "
                         "for one reset and eight steps across two fresh endpoints.",
            },
            "timestep_ms": 1000.0 / 30.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "partial",
            "snapshot_restore": False,
            "gaps": [
                "PyBullet integrates rigid bodies with contacts and friction "
                "(calvin_env/envs/play_table_env.py:129-136,235-239; data/blocks/block_blue_small.urdf:4-11,22-26). "
                "The arm and gripper use position control with configured force limits "
                "(conf/robot/panda.yaml:6-7,17; calvin_env/robot/robot.py:299-329). Physical validation is absent.",
                "The deployed simulator uses PyBullet 3.2.7 (sim.lock.json:68). requirements.txt:13 names PyBullet "
                "without a version. The engine is pybullet:PlayTableSimEnv "
                "(calvin_env/envs/play_table_env.py:17-18,27).",
                "One protocol tick is one control call of approximately 33.333 ms, comprising eight physics steps "
                "of approximately 4.167 ms each (conf/env/play_table_env.yaml:5-12; "
                "calvin_env/envs/play_table_env.py:53,126,235-243). The physics steps inside a tick are not counted "
                "and the step output counts control calls, because the bridge dispatches one env.step per protocol "
                "tick and reads no physics clock (MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3296,3467-3468). "
                "PlayTableSimEnv.step always returns done False (play_table_env.py:243), so the call itself does "
                "not end early; a multi-tick request stops the remaining ticks when the episode is already "
                "terminated or truncated, and a cancellation between ticks raises before the next call "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282). Reset also integrates physics "
                "(play_table_env.py:170-174; calvin_env/scene/play_table_scene.py:131-144), and those steps are "
                "not protocol ticks.",
                "no cameras: config_data_collection selects no_cameras (conf/config_data_collection.yaml:12), so "
                "the constructor builds an empty camera list (calvin_env/envs/play_table_env.py:66-71) and "
                "get_camera_obs returns empty rgb_obs and depth_obs (play_table_env.py:181-189). The unused camera "
                "configurations are static 200x200 (conf/cameras/cameras/static.yaml:7-8), gripper 84x84 "
                "(conf/cameras/cameras/gripper.yaml:7-8) and tactile 120x160 "
                "(conf/cameras/cameras/tactile.yaml:3-4); those arrays are NOT COVERED",
                "no wall-clock pacing: the served DIRECT, non-VR path bypasses the paced VR branch and calls "
                "stepSimulation in a loop without sleeping (play_table_env.py:82-113,222-243)",
                "The bridge does not forward recorded robot or scene observations. Reset restores the configured "
                "robot pose, resamples movable objects, and leaves the last gripper command recorded "
                "(calvin_env/envs/play_table_env.py:170-174; calvin_env/robot/robot.py:143-146,202-208; "
                "calvin_env/scene/play_table_scene.py:91-109,131-144; "
                "MHS/sdk/src/mhs/bridge/gymnasium.py:3581). The button keeps its press-edge history across reset "
                "(calvin_env/scene/objects/button.py:40-62).",
                "The driver configures no protocol checkpoint. Upstream offers dictionary serialization and "
                "pickle-based reload (calvin_env/envs/play_table_env.py:245-264). The bridge publishes no "
                "checkpoint without an explicit profile (MHS/sdk/src/mhs/bridge/gymnasium.py:2186).",
                "PlayTableSimEnv defines no action_space or observation_space. The served action is the length-7 "
                "relative sequence apply_action already accepts (robot.py:281-283). The factory assigns a "
                "NumPy-backed float64 Box of shape (7,) with infinite bounds on the constructed instance and does "
                "not wrap step or reset. The first six components are scaled and not clipped (robot.py:228-237), "
                "so they have no finite limit. The gripper must be -1 or 1 (robot.py:295). Observations stay an "
                "open object",
                "the constructor's final provenance log is skipped: get_git_commit_hash opens git.Repo on the "
                "installed package (play_table_env.py:72, utils.py:113-119), and a wheel installed from a git "
                "archive has no repository above it, so the factory catches only that missing-repository exception "
                "after the world is built; it creates no repository and reports no commit hash",
            ],
        },
    }

    def make_bridge(self, native):
        """Construct the bridge. On sim, that bridge supplies the gripper membership.

        The stock hook builds every other backend.  On sim this method only constructs
        ``_SimMembershipBridge``.  It does not vary the class action table and it publishes
        no operating notes.
        """
        if self.backend != "sim":
            return super().make_bridge(native)
        cls = type(self)
        target = dict(cls.backends or {}).get(self.backend)
        name = target if isinstance(target, str) else getattr(target, "__qualname__", type(target).__name__)
        origin = None if native is None else f"the {self.backend} backend {name}"
        ref = cls.action_space_ref if isinstance(cls.action_space_ref, str) else None
        return _SimMembershipBridge(
            env=native, env_id=cls.env_id, seed=cls.seed, device_id=self.device_id,
            autoreset=cls.autoreset, max_ticks=cls.max_ticks, env_origin=origin, action_space_ref=ref,
            frame_min_samples=cls.frame_min_samples)
