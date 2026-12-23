"""OpenMHS driver for gh.clvrai/furniture: the IKEA furniture-assembly Gym environment (simulated, R0).

The card's entry symbol is ``furniture.env.furniture_gym:FurnitureGym``, the legacy Gym wrapper that constructs the
concrete environment with ``make_env(name, config)`` and exposes its ``observation_space`` and ``action_space``
(``furniture/env/furniture_gym.py:16-33``).  This package serves the registered ``IKEASawyer-v0`` environment
(``furniture/env/__init__.py:32-43``) as a ``GymnasiumDriver``: the bridge accepts both the gymnasium and the legacy
gym API, derives ``cap.world.step.v1`` from the action space (the wrapper's ``Dict`` with a ``default`` ``Box`` of
per-element bounds -1 to 1, ``furniture/env/furniture.py:294-310``) and reports the four-tuple step result as
``(observation, reward, terminated, truncated, info)`` (``furniture/env/furniture_gym.py:52-65``).  The device is
simulated (R0): there is no hardware backend, no e-stop path to a machine and no operator-required limit.

Why a package fake and not the upstream simulator: the clone needs Python 3.7, MuJoCo 2.0 and Unity 2018.4.23f1
(``docs/installation.md:3-7``), and package code never imports the clone.  The fake backend is a pure-Python F0
stand-in that mirrors the wrapper's public ``reset``, ``step`` and ``close``; it models the action and observation
shapes and a placeholder kinematic response, not MuJoCo contact, assembly, reward or rendering.

The ``sim`` backend is the real upstream environment (``backends["sim"] = ".host:make_env"``), built and driven in the
SDK isolated simulator host (``isolated_process_v1``).  The package isolates upstream command-line parsing and the
default PyBullet client in the SDK child (``furniture/env/furniture_gym.py:23-27``;
``furniture/env/controllers/sawyer_ik_controller.py:104-125``).  The child is launched with its script as its only
argument (``MHS/sdk/src/mhs/bridge/sim_host.py:726``), so ``FurnitureGym`` uses parser defaults before the
registration and factory keyword overrides.  The host's stop is its built-in halt, not an upstream function: the
upstream ``close`` only disconnects Unity and destroys a viewer (``furniture/env/furniture.py:686-692``).

This deployment replaces the documented licensed MuJoCo 2.0 runtime (``docs/installation.md:6-21``) with the public
MuJoCo 2.1.0 Linux x86_64 archive (``sim.lock.json`` under ``environment.assets``) and pins the otherwise unpinned
``mujoco-py`` (``setup.py:23``; ``requirements.txt:12``) to 2.1.2.14 (``sim.lock.json`` under
``environment.resolved``; installed ``mujoco_py/version.py:3-13``).  The native library and binding change (installed
``mujoco_py/builder.py:204-217`` links ``libmujoco210``).  Furniture still loads MJCF through
``load_model_from_xml`` (``furniture/env/models/base.py:112-115``) and constructs ``mujoco_py.MjSim``
(``furniture/env/furniture.py:1837-1838``).  The fidelity contract applies to this deployment.

The deployment uses the editable fallback and imports the pinned source export on ``PYTHONPATH`` so its
package-relative MJCF and STL files remain reachable (``sim.lock.json:49-51,108`` and its ``notes`` at ``:138``;
``furniture/env/models/__init__.py:8-11``; ``furniture/env/models/base.py:104-115``).  The README documents
``pip install -e .`` (``README.md:47-52``) and ``setup.py`` uses setuptools packaging without package-data
declarations (``setup.py:4-31``).

The run used Python 3.10 on ``linux/amd64`` under emulation, with display disabled (``sim.lock.json:6-7,48,138``;
the sim run result at ``:38,54-55`` records ``python`` ``3.10``, ``platform`` ``linux/amd64`` and ``display`` false).
The Linux x86_64 asset dictates the amd64 target.  Python 3.10 is the deployment interpreter, with the substituted
PyBullet wheel matching it (installed ``pybullet-3.2.7.dist-info/WHEEL:4-5``).
The selected upstream configuration skips both Unity and viewer/frame creation
(``furniture/env/furniture.py:74-77,174-182,1344-1359,1841-1851``).

``sim.lock.json`` under ``environment.run_env`` records the run environment.
``MUJOCO_PY_MUJOCO_PATH=/assets/mujoco/mujoco210`` selects the unpacked native asset, and
``LD_LIBRARY_PATH=/assets/mujoco/mujoco210/bin`` satisfies the binding's Linux library-path check (installed
``mujoco_py/utils.py:61-80``; ``builder.py:70-79``).  ``MUJOCO_PY_FORCE_CPU=1`` selects the CPU/OSMesa extension and
bypasses NVIDIA autodetection (installed ``mujoco_py/builder.py:26-46,75-79,267-281``).  CPU selection is automatic
when NVIDIA libraries are absent, so the override fixes the build choice and is not needed to turn rendering off.

``sim.lock.json`` under ``environment.system_packages`` and ``environment.install`` records the system packages: the
CPU OpenGL/GLEW/OSMesa linkage packages (``libgl1``, ``libegl1``, ``libgles2``, ``libosmesa6``, ``libglew2.2``,
``libgl1-mesa-dev``, ``libglew-dev``, ``libosmesa6-dev``), GLFW and viewer support (``libglfw3``,
``libglfw3-dev``), ``patchelf``, OpenMP (``libgomp1``), GLU/GLUT/X and OpenCV runtime or build support
(``libglu1-mesa-dev``, ``freeglut3-dev``, ``libxmu-dev``, ``libxi-dev``, ``libx11-dev``, ``libxext-dev``,
``libglib2.0-0``, ``libsm6``, ``libxext6``, ``libxrender1``), and FFmpeg availability (``ffmpeg``).  The viewer,
encoder and build-fallback packages are deployment inputs; this does not claim each is used by ``reset`` or ``step``.
The binding can create a build lock and write the generated extension in the simulator environment on import
(installed ``mujoco_py/builder.py:92-111,204-222,225-256,267-281``), which the record marks writable
(``sim.lock.json`` under ``environment.writable_env``), and ``imageio_ffmpeg`` looks for FFmpeg in the order
environment variable, bundled binary, conda binary, then system ``ffmpeg`` (installed
``imageio_ffmpeg/_utils.py:13-18,38-65``).  The upstream install docs list the apt packages
(``docs/installation.md:32-42,67``).

``sim.lock.json`` under ``environment.constraints``, ``environment.resolved`` and ``environment.install`` records the
pins: ``gym==0.23.1`` serves the legacy observation-only reset and four-value step API
(``furniture/env/furniture_gym.py:52-65``; installed ``gym/wrappers/order_enforcing.py:11-19``);
``Cython==0.29.37`` supplies the build API used by ``mujoco-py``, including
``Cython.Distutils.old_build_ext`` (installed ``mujoco_py/builder.py:16-20,234-249``; installed
``mujoco_py-2.1.2.14.dist-info/METADATA:16-21``), a binding build dependency beyond Furniture's declared
requirements; ``numpy==1.26.4`` is the selected NumPy 1.x runtime and build baseline, and ``scipy==1.15.3`` supplies
the eager interpolation import and accepts that NumPy version on Python 3.10 (``furniture/env/furniture.py:10-13``;
``furniture/env/controllers/arm_controller.py:9-11``; installed ``mujoco_py/builder.py:208-217``; installed
``scipy-1.15.3.dist-info/METADATA:964-965``); ``moviepy==1.0.3`` supplies the unconditional ``moviepy.editor`` import
even when recording is disabled (``furniture/env/furniture.py:30-34``; ``furniture/util/video_recorder.py:7``), with
``imageio==2.38.0``, ``imageio-ffmpeg==0.8.1`` and ``decorator==4.4.2`` satisfying that installed MoviePy's ImageIO,
FFmpeg-helper and decorator ranges (installed ``moviepy-1.0.3.dist-info/METADATA:26-34``);
``opencv-python==4.10.0.84`` is a NumPy-1-compatible deployment pin for a declared dependency; MoviePy attempts to
import ``cv2`` for resizing during editor import and tries Pillow if that import raises ``ImportError``
(``setup.py:24``; ``furniture/util/pytorch.py:278-280``; installed ``moviepy/editor.py:46-48``; installed
``moviepy/video/fx/all/__init__.py:9-17``; installed ``moviepy/video/fx/resize.py:3-26``; installed
``opencv_python-4.10.0.84.dist-info/METADATA:39-44``), and Furniture's own direct ``cv2`` use is a utility path
outside the served reset and step; ``glfw==2.11.0`` satisfies the binding's GLFW dependency even though the served
configuration creates no viewer (``setup.py:17``; ``furniture/env/furniture.py:659-684``; installed
``mujoco_py-2.1.2.14.dist-info/METADATA:16-21``; installed ``mujoco_py/__init__.py:2-5``).

The fallback installs the dependencies needed by the registered backend.  The ``openvr==1.26.7`` constraint is scoped
to install resolution, a deployment choice that makes the full install attempt fail fast (``sim.lock.json`` under
``environment.constraints``, ``environment.resolved`` and ``environment.install``).  The fallback does not install
OpenVR or ``ipdb``, both declared by the clone (``setup.py:21,25``; the record's ``environment.install``).  OpenVR's import
is in the manual VR path, outside construction, reset and step
(``furniture/env/furniture.py:2239-2241``; ``furniture/util/triad_openvr/triad_openvr.py:3``).

The deployment sets ``unity=False`` (``furniture/config/furniture.py:20-23``;
``furniture/env/furniture.py:174-182``) so no Unity binary or window is used and ``record_vid=False``
(``furniture/config/furniture.py:147-148``) so the constructor does not create the ``./videos`` directory of
``VideoRecorder`` (``furniture/env/furniture.py:143-155``; ``furniture/util/video_recorder.py:19-32``); neither switch
changes physics, observations, rewards or actions.  ``setup.py:26`` pins ``pybullet==1.9.5``, which the Sawyer IK
path imports (``sawyer_ik_controller.py:9-14``); the clone's own prerequisites say Python 3.7 and warn that pybullet
may not work with Python 3.8 or higher (``docs/installation.md:3-5``), so the Python 3.10 deployment uses
``pybullet==3.2.7`` (installed ``pybullet-3.2.7.dist-info/WHEEL:4-5``; ``sim.lock.json`` under
``environment.resolved``), which keeps the calls that controller makes
(``sawyer_ik_controller.py:104-250``).  That substitution is listed as a sim fidelity gap.

The ``fidelity`` attribute is the fake backend's contract; ``fidelity_by_backend["sim"]`` is the real MuJoCo
environment's contract (spec 05-fidelity FID-002).  Furniture source references use the pinned commit
``ed4a905e7beb1daf3af7717d979e0ba93421077a``.  References under ``MHS/`` use OpenMHS main at ``cee7e0bd``.
Furniture source lines describe upstream behavior, installed dependency source lines dependency behavior, and
``sim.lock.json`` the deployment settings.  This package is model-authored and unreviewed: the fake is checked in
this workspace and the sim backend is the orchestrator's execution, not a pass claimed here.
"""

from mhs.driver import Action, Fact, GymnasiumDriver

GYM = "furniture/env/furniture_gym.py"
ENV = "furniture/env/furniture.py"
SAWYER = "furniture/env/furniture_sawyer.py"
INIT = "furniture/env/__init__.py"
CONFIG = "furniture/config/furniture.py"
IK = "furniture/env/controllers/sawyer_ik_controller.py"
BASE = "furniture/env/models/assets/base.xml"
CHAIR = "furniture/env/models/assets/objects/swivel_chair_0700.xml"

#: ``cap.world.step.v1`` execution budget (CORE-100).  The bridge implicitly resets on the first step when the
#: endpoint has not already reset the world (``MHS/sdk/src/mhs/bridge/gymnasium.py:3425-3428``); that reset builds
#: the MJCF model, the PyBullet IK client and settles the furniture
#: (``furniture/env/furniture.py:1812-1838,1406-1434,1560-1566``).  The 12,540 ms value is ten times the 1,254 ms
#: longest world step of the end-to-end checks of 2026-12-01 through the public launcher; it is the binding's
#: execution budget, not an upstream duration or a safety limit.  The SDK declares actions per class, so the budget
#: also applies to the fake backend's step.
STEP_MAX_DURATION_MS = 12_540

#: The isolated-host bounds are package choices, not upstream numbers.  ``FurnitureGym.reset`` takes no ``seed`` or
#: ``options`` (``furniture/env/furniture_gym.py:52-57``), so ``reset_kwargs`` is empty.  The stop and read-back are
#: the SDK host's built-in halt, not an upstream attribute: the environment has no pause or stop, and ``close`` only
#: disconnects Unity and destroys a viewer (``furniture/env/furniture.py:686-692``).
_HOST = {
    "mode": "isolated_process_v1",
    "reset_kwargs": [],
    "stop": {"builtin": "halt"},
    "readback": {"builtin": "halt"},
    "source_refs": [],
}


class FurnitureAssembly(GymnasiumDriver):
    """The IKEASawyer-v0 environment behind the FurnitureGym wrapper, on the package fake or the real MuJoCo sim."""

    device_id = "ikea-furniture-sawyer"
    device_kind = "world.sim"
    resource_id = "world"
    mode, risk = "simulated", "R0"
    env_id = "IKEASawyer-v0"
    #: The sim path skips the Unity interface (config.unity defaults to True, furniture/config/furniture.py:20-23)
    #: and the video recorder (config.record_vid defaults to True, config/furniture.py:147-148), whose constructor
    #: would create ./videos (furniture/util/video_recorder.py:19-32).  Both are the upstream's own constructor
    #: switches and change no physics, observation, reward or action; the fake backend ignores this configuration.
    env_kwargs = {"unity": False, "record_vid": False}
    native = "furniture.env.furniture_gym:FurnitureGym"
    backends = {"fake": ".fake:FakeFurnitureGym", "sim": ".host:make_env"}
    #: Sim-host bounds are package choices, not upstream numbers.  ``start_timeout_s`` covers the import of
    #: ``mujoco_py`` and its one-time cymj compile under linux/amd64 emulation; the first reset builds the MJCF model
    #: (``furniture/env/furniture.py:1812-1838``), the Sawyer IK controller and the PyBullet client
    #: (``furniture/env/controllers/sawyer_ik_controller.py:104-125``), and settles the furniture
    #: (``furniture/env/furniture.py:1560-1566``), so ``reset_timeout_s`` is larger than the step bound.  The ``cymj``
    #: build links MuJoCo, GLEW/OSMesa/OpenGL and OpenMP, and patches the resulting shared library with ``patchelf``
    #: (installed ``mujoco_py/builder.py:154-159,204-222,267-281``).  The lock also records viewer, encoder and
    #: fallback-build dependencies (``sim.lock.json:8-50``).  The binding can write the build lock and the generated
    #: extension into the simulator environment on import (installed
    #: ``mujoco_py/builder.py:92-111,204-222,225-256,267-281``), which the record marks writable
    #: (``sim.lock.json`` under ``environment.writable_env``).  The fake backend has no process profile and keeps its
    #: in-process software latch.
    process_by_backend = {
        "sim": {**_HOST, "start_timeout_s": 1800.0, "step_timeout_s": 60.0, "reset_timeout_s": 600.0,
                "close_timeout_s": 120.0, "stop_timeout_s": 5.0, "settle_timeout_s": 60.0},
    }
    #: The step action is declared long-running because the first call may perform the bridge's implicit reset; the
    #: binding keeps the simulator family's derived step input, including the required ``action``.  The budget is
    #: ``STEP_MAX_DURATION_MS`` above; the action stays non-cancellable because the class constraint is.
    actions = {
        "cap.world.step.v1": Action(name="step", long_running=True, cancellable=False,
                                    max_duration_ms=STEP_MAX_DURATION_MS),
    }
    action_space_ref = f"{ENV}:298-310"
    fidelity_level = "F0"
    display_name = "IKEA Furniture Assembly IKEASawyer-v0 (Gym simulation, simulated)"
    vendor, model = "CLVR Lab, USC", "IKEASawyer-v0 / FurnitureGym"
    tags = ["ikea", "furniture-assembly", "sawyer", "gym", "mujoco", "manipulation",
            "reinforcement-learning", "simulation"]
    facts = [
        Fact("FurnitureGym is the Gym wrapper: its constructor builds the concrete environment with "
             "make_env(name, config) and copies the environment's observation_space and action_space",
             source="upstream_code", ref=f"{GYM}:16-33"),
        Fact("FurnitureGym.reset calls the wrapped environment's reset and returns the observation only, and "
             "FurnitureGym.step returns the wrapped (observation, reward, done, info) tuple",
             source="upstream_code", ref=f"{GYM}:52-65"),
        Fact("IKEASawyer-v0 is registered with entry_point furniture.env.furniture_gym:FurnitureGym and kwargs "
             "id IKEASawyer-v0, name FurnitureSawyerEnv, furniture_name swivel_chair_0700, background Industrial "
             "and port 1050", source="upstream_code", ref=f"{INIT}:32-43"),
        Fact("The action space is a Dict with one member named default, a Box of shape (dof,) bounded by "
             "low -1 and high 1 per element", source="upstream_code", ref=f"{ENV}:294-310"),
        Fact("For control_type ik the Sawyer dof is 3 + 3 + 1 + 1 for move, rotate, select and connect",
             source="upstream_code", ref=f"{SAWYER}:60-64"),
        Fact("When object_ob is enabled, object_ob is a Box of shape (3 + 4) * n_objects: position 3 and "
             "quaternion 4 per object", source="upstream_code", ref=f"{ENV}:230-237"),
        Fact("When robot_ob is enabled, the Sawyer ik observation space adds a Box of shape "
             "3 + 4 + 3 + 3 + 2 for pos, quat, velp, velr and gripper", source="upstream_code",
             ref=f"{SAWYER}:44-48"),
        Fact("object_ob, object_ob_all and robot_ob default to True", source="upstream_code",
             ref=f"{CONFIG}:230-246"),
        Fact("The swivel_chair_0700 furniture model declares three bodies: 1_chair_base, 2_chair_column and "
             "3_chair_seat", source="upstream_code", ref=f"{CHAIR}:19-47"),
        Fact("The furniture part count is len(self.mujoco_objects), the children of the loaded furniture XML",
             source="upstream_code", ref=f"{ENV}:2001-2002"),
        Fact("_get_obs concatenates each object's position and quaternion into object_ob", source="upstream_code",
             ref=f"{ENV}:1362-1379"),
        Fact("The Sawyer _get_obs builds robot_ob from gripper_qpos, eef_pos, eef_quat, eef_velp and eef_velr "
             "for a non-qpos observation", source="upstream_code", ref=f"{SAWYER}:103-153"),
        Fact("max_episode_steps defaults to 2000", source="upstream_code", ref=f"{CONFIG}:164-168"),
        Fact("_after_step marks the episode terminal when the episode length reaches max_episode_steps or the "
             "episode failed, and _step also marks success when all required parts are connected",
             source="upstream_code", ref=f"{ENV}:440-480"),
        Fact("The reward is success_reward + touch_reward + pick_reward + ctrl_penalty, and ctrl_penalty is "
             "-ctrl_penalty_coef times the sum of the squared actions", source="upstream_code",
             ref=f"{ENV}:524-550"),
        Fact("ctrl_penalty_coef defaults to 1e-3", source="upstream_code", ref=f"{CONFIG}:290-295"),
        Fact("control_freq defaults to 10", source="upstream_code", ref=f"{CONFIG}:72"),
        Fact("_do_simulation sets _model_timestep from sim.model.opt.timestep and _control_timestep from "
             "1.0 / control_freq, then runs int(control_timestep / model_timestep) physics steps per environment "
             "step", source="upstream_code", ref=f"{ENV}:2849-2881"),
        Fact("The environment seeds its numpy RandomState with config.seed at construction, and reset draws the "
             "furniture placement randomness from that generator", source="upstream_code", ref=f"{ENV}:72"),
        Fact("FurnitureGym uses create_parser, whose construction seed defaults to 123 "
             "(furniture/env/furniture_gym.py:23-27)",
             source="upstream_code", ref="furniture/config/__init__.py:25-35"),
        Fact("When config.unity is set the environment creates a UnityInterface for rendering", source="upstream_code",
             ref=f"{ENV}:174-182"),
        Fact("The prerequisites are Python 3.7, MuJoCo 2.0 and Unity 2018.4.23f1", source="vendor_doc",
             ref="docs/installation.md:3-7"),
        Fact("setup.py install_requires lists gym, mujoco-py, numpy, scipy and the other upstream dependencies",
             source="upstream_code", ref="setup.py:11-31"),
        Fact("Importing furniture.env eagerly imports the classes listed at furniture/env/__init__.py:9-15 and "
             "registers IKEASawyer-v0 at :33-43", source="upstream_code", ref=f"{INIT}:9-43"),
        Fact("FurnitureGym parses the process command line with create_parser and parse_known_args in its constructor",
             source="upstream_code", ref=f"{GYM}:23-24"),
        Fact("FurnitureGym exposes get_env_state but not set_env_state, so the wrapper has no state restore pair",
             source="upstream_code", ref=f"{GYM}:40-44"),
        Fact("The Sawyer IK controller opens the process-global DIRECT client with p.connect(p.DIRECT) and no "
             "client id, then requests real-time simulation", source="upstream_code", ref=f"{IK}:104-125"),
        Fact("The environment builds its simulator with mujoco_py.MjSim after loading the MJCF through "
             "load_model_from_xml", source="upstream_code", ref=f"{ENV}:1837-1838"),
        Fact("Each control period runs int(control_timestep / model_timestep) integrations "
             "(furniture/env/furniture.py:2854-2879). An ordinary Sawyer IK step runs three control periods",
             source="upstream_code", ref=f"{ENV}:2977-2980"),
        Fact("close only disconnects Unity and destroys the MuJoCo viewer; there is no upstream pause or stop",
             source="upstream_code", ref=f"{ENV}:686-692"),
        Fact("The clone's prerequisites name MuJoCo 2.0 and download mujoco200_linux.zip, an x86_64 archive, and "
             "instruct the user to put the library on LD_LIBRARY_PATH", source="vendor_doc",
             ref="docs/installation.md:6-21"),
        Fact("setup.py pins pybullet==1.9.5", source="upstream_code", ref="setup.py:26"),
        Fact("The clone documents Python 3.7 and warns that pybullet may not work with Python 3.8 or higher",
             source="vendor_doc", ref="docs/installation.md:3-5"),
        Fact("The Sawyer IK path imports pybullet", source="upstream_code", ref=f"{IK}:9-14"),
        Fact("The Sawyer IK controller calls connect, resetSimulation, loadURDF, setRealTimeSimulation, "
             "setJointMotorControl2, resetJointState, getLinkState, getBasePositionAndOrientation and "
             "calculateInverseKinematics", source="upstream_code", ref=f"{IK}:104-250"),
        Fact("The README's installation is pip install -e .", source="vendor_doc", ref="README.md:47-52"),
        Fact("The constructor's own switch for the Unity interface defaults to unity=True",
             source="upstream_code", ref="furniture/config/furniture.py:20-23"),
        Fact("The constructor's own switch for video recording defaults to record_vid=True",
             source="upstream_code", ref="furniture/config/furniture.py:147-148"),
        Fact("The environment constructs a VideoRecorder when config.record_vid is set",
             source="upstream_code", ref="furniture/env/furniture.py:143-155"),
        Fact("The environment creates a UnityInterface only when config.unity is set",
             source="upstream_code", ref="furniture/env/furniture.py:174-182"),
        Fact("The VideoRecorder constructor creates the ./videos directory", source="upstream_code",
             ref="furniture/util/video_recorder.py:19-32"),
        Fact("setup.py uses find_packages() and declares no package_data or include_package_data, so a normal "
             "install omits the MJCF and STL data files", source="upstream_code", ref="setup.py:10-31"),
        Fact("The environment assets are data files under furniture/env/models/assets and are loaded from paths "
             "relative to the package", source="upstream_code", ref=f"{ENV}:1816-1838"),
    ]
    safe_state = ("the simulation stops advancing: no step or reset is accepted after an e-stop until "
                  "mhs.safety.reset clears the latch; the environment state is kept and stays readable. On sim the "
                  "stop is the SDK isolated host's built-in halt, which refuses to advance the simulation; it is not "
                  "an upstream function. On fake it is the runtime software latch.")
    #: FurnitureGym.reset takes no options either (furniture/env/furniture_gym.py:52-57), so the reset input the
    #: bridge serves is only the seed it records; `options` is left out of the schema and is refused.
    _RESET_INPUTS = {
        "seed": {"type": "integer", "minimum": 0,
                 "description": "Seed recorded in the receipt; FurnitureGym.reset takes no seed, so it does not "
                                "reseed the wrapped environment"},
    }
    #: The fake backend's fidelity contract (spec 05-fidelity FID-002).  The package's fake is the F0 kinematic
    #: stand-in; the real MuJoCo environment is the sim backend and publishes its own contract in
    #: ``fidelity_by_backend["sim"]`` below.
    fidelity = {
        "engine": "gym:IKEASawyer-v0",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "none",
            "notes": "FurnitureGym.reset takes no seed (furniture/env/furniture_gym.py:52-57); the clone seeds its "
                     "numpy RandomState with config.seed only at construction (furniture/env/furniture.py:72, "
                     "default 123 at furniture/config/furniture.py:324), so cap.world.seed.v1 and the reset seed are "
                     "recorded by the bridge but cannot reseed the wrapped environment.  The fake starts from a fixed "
                     "placeholder state and repeats exactly, but it does not share a random stream with upstream.",
        },
        #: One environment step is one control period, 1 / control_freq = 0.1 s (furniture.py:2855).  The MuJoCo
        #: physics timestep is not stated in the clone (base.xml:4 sets only impratio and cone), so the physics
        #: timestep is not published here; the step runs int(control_timestep / model_timestep) physics steps
        #: (furniture.py:2878).
        "timestep_ms": 100.0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "the package serves an F0 kinematic stand-in, not the MuJoCo furniture-assembly environment: no "
            "rigid-body dynamics, contacts, weld/equality constraints, inverse kinematics, gripper or furniture "
            "placement are modelled, and the assembly reward and success flag are not computed",
            "the fake returns the real low-dimensional observation lengths for the registered environment "
            "(object_ob 21 = (3 + 4) * 3 for the three swivel_chair_0700 bodies, robot_ob 15 = 3 + 4 + 3 + 3 + 2 "
            "for Sawyer ik) but every value is a placeholder; the camera_ob, depth_ob and segmentation_ob arrays "
            "are not returned because visual_ob defaults to False (furniture/config/furniture.py:248-252)",
            "the fake accepts only the registered environment's 8-element Sawyer ik action (3 + 3 + 1 + 1, "
            "furniture_sawyer.py:60-64); the other agents, control types and action sizes are not served",
            "the seed of cap.world.reset/cap.world.seed does not reach the wrapper: FurnitureGym.reset takes no "
            "seed (furniture_gym.py:52-57), so determinism.seed_control is 'none'",
            "one cap.world.step.v1 tick is one environment step (one control period of 100 ms from control_freq 10, "
            "furniture/config/furniture.py:72 and furniture.py:2855); the MuJoCo physics timestep and the number of "
            "physics iterations per control step are not stated in the clone (base.xml:4), so only the control "
            "period is published",
            "the wrapper's step returns a four-tuple and reports done as terminated (furniture/env/furniture_gym.py:"
            "59-65); the fake reaches done only at the 2000-step horizon and never succeeds",
            "no wall-clock pacing: realtime_factor 0, only commands advance the state",
            "snapshot_restore is false: FurnitureGym exposes get_env_state but no set_state/get_state pair for the "
            "Gymnasium bridge",
            "no Unity rendering and no MuJoCo viewer: the package exposes no cap.world.render.v1 and the "
            "UnityInterface path (furniture/env/furniture.py:174-182) was not run",
            "the fake was never compared with the upstream MuJoCo/Unity environment; the sim backend opens the real "
            "environment in the isolated host and publishes its own contract in fidelity_by_backend['sim']; no "
            "physical device is modelled and nothing was validated against hardware",
        ],
    }
    #: The real MuJoCo environment's contract (spec 05-fidelity section 2.1, FID-002).  This deployment replaces the
    #: documented licensed MuJoCo 2.0 runtime (``docs/installation.md:6-21``) with the public MuJoCo 2.1.0 Linux
    #: x86_64 archive and pins the otherwise unpinned ``mujoco-py`` (``setup.py:23``; ``requirements.txt:12``) to
    #: 2.1.2.14 (``sim.lock.json`` under ``environment.assets`` and ``environment.resolved``; installed
    #: ``mujoco_py/version.py:3-13``); the installed ``mujoco_py/builder.py:204-217`` links ``libmujoco210``.  The
    #: native library and binding change, while Furniture still loads MJCF through ``load_model_from_xml``
    #: (``furniture/env/models/base.py:112-115``) and constructs ``mujoco_py.MjSim``
    #: (``furniture/env/furniture.py:1837-1838``).  The engine steps the model
    #: (``furniture/env/furniture.py:2877-2879``) and resolves contacts, weld equalities and mesh geometry; the
    #: contact and weld code supports the rigid-body model classification.  The fidelity level is F1: rigid-body
    #: dynamics with contacts, not a physical robot.  The fidelity contract applies to this deployment.
    fidelity_by_backend = {
        "sim": {
            "engine": "mujoco:mujoco-py 2.1.2.14 with MuJoCo 2.1.0",
            "fidelity_level": "F1",
            "determinism": {
                "kind": "none",
                "seed_control": "none",
                "notes": "The constructor's numpy RandomState (furniture/env/furniture.py:72) feeds furniture "
                         "placement and robot-pose jitter (furniture/env/furniture.py:336-357; "
                         "furniture/env/models/tasks/placement_sampler.py:109-135; "
                         "furniture/env/furniture.py:1761-1769) and is passed into the placement task "
                         "(furniture/env/furniture.py:2022-2030); later resets consume the continuing stream "
                         "(furniture/env/furniture.py:1412-1434,1520-1525; furniture/config/furniture.py:128-133,"
                         "169-199). Reset accepts no seed (furniture/env/furniture_gym.py:52-57). The global NumPy "
                         "initial-state draw is dormant with load_init_states=None "
                         "(furniture/env/furniture.py:1433-1434; furniture/config/furniture.py:128-133). Furniture and "
                         "background selection are fixed here (furniture/env/furniture.py:1412-1421,1655-1663), "
                         "resizing is off (furniture/config/furniture.py:189-199), and the attach-time robot reset is "
                         "off (furniture/config/furniture.py:169-174). An unstable step can invoke reset and consume "
                         "its draws (furniture/env/furniture.py:2889-2897). Terminal info.episode_time uses wall time "
                         "(furniture/env/furniture.py:469-478). These sources support the seed rule without "
                         "establishing replay across the full MuJoCo and PyBullet path.",
            },
            #: ``timestep_ms`` 300.0 is the nominal control-call period: the Sawyer ik step repeats the 0.1 s
            #: control period three times (action_repeat 3 at furniture/env/furniture.py:166-172, looped at
            #: :2977-2980).  Each control period is 1 / control_freq = 0.1 s (furniture.py:2854-2855 with
            #: control_freq 10 at config/furniture.py:71-73); the recorded MuJoCo 2.1.0 archive's
            #: ``mujoco210/bin/libmujoco210.so``, ``mj_defaultOption``, initializes ``mjOption.timestep`` to
            #: 0.002 s (``sim.lock.json:109-115``), which gives the integration counts in the timing gap below.
            "timestep_ms": 300.0,
            "realtime_factor": 0,
            "clock": "lockstep",
            "reset": "full",
            "snapshot_restore": False,
            "gaps": [
                "deployment substitution: this deployment replaces the documented licensed MuJoCo 2.0 runtime "
                "(docs/installation.md:6-21) with the public MuJoCo 2.1.0 Linux x86_64 archive and pins the otherwise "
                "unpinned mujoco-py (setup.py:23; requirements.txt:12) to 2.1.2.14 (sim.lock.json under "
                "environment.assets and environment.resolved; installed mujoco_py/version.py:3-13); the native library "
                "and binding change (installed mujoco_py/builder.py:204-217 links libmujoco210). Furniture still loads "
                "MJCF through load_model_from_xml (furniture/env/models/base.py:112-115) and constructs "
                "mujoco_py.MjSim (furniture/env/furniture.py:1837-1838); numerical equivalence with MuJoCo 2.0 is "
                "unverified",
                "deployment substitution: setup.py:26 pins pybullet==1.9.5, while the clone's own prerequisites "
                "name Python 3.7 and warn that pybullet may not work with Python 3.8 or higher "
                "(docs/installation.md:3-5); the Python 3.10 deployment installs pybullet 3.2.7 (installed "
                "pybullet-3.2.7.dist-info/WHEEL:4-5; sim.lock.json under environment.resolved), which provides the "
                "calls the Sawyer IK controller makes (furniture/env/controllers/sawyer_ik_controller.py:104-250). "
                "The IK client is the same process-global DIRECT client either way, but numerical equivalence with "
                "pybullet 1.9.5 is unverified",
                "The served config disables Unity and recording (env_kwargs) and uses render=False, visual_ob=False, "
                "depth_ob=False, and segmentation_ob=False (furniture/config/furniture.py:247-284). This backend "
                "produces no frame observation or public render capability. Upstream still provides a MuJoCo renderer "
                "and viewer (furniture/env/furniture.py:74-77,174-182,600-626,653-684,1344-1359; "
                "MHS/sdk/docs/sim-host.md:120-122)",
                "video recording is disabled with record_vid=False (env_kwargs; furniture/config/furniture.py:"
                "147-148), so the constructor does not create the ./videos directory of VideoRecorder "
                "(furniture/env/furniture.py:143-155; furniture/util/video_recorder.py:19-32). Recording is not "
                "part of the physics, observation, reward or action contract and the upstream switch is the one "
                "the environment itself parses",
                "the 300 ms step period is nominal: each 100 ms control period is 1 / control_freq "
                "(furniture/config/furniture.py:71-73), and the recorded MuJoCo 2.1.0 archive's "
                "mujoco210/bin/libmujoco210.so, mj_defaultOption, initializes mjOption.timestep to 0.002 s "
                "(sim.lock.json:109-115), so one control period is 50 integrations "
                "(furniture/env/furniture.py:2854-2879; installed mujoco_py/mjsim.pyx:68,115-129) and "
                "an ordinary step is 150 integrations because the Sawyer ik step repeats the period three times "
                "(furniture/env/furniture.py:2977-2980); a successful attach adds three additional integrations: two "
                "in _connect and one in _step (furniture/env/furniture.py:880-914,426-436). An unstable step invokes "
                "reset inside the loop and consumes its draws (furniture/env/furniture.py:2889-2897)",
                "The initial reset constructs the model and IK client. Later resets of the same furniture reuse "
                "them, reset simulation data, place and settle the parts, initialize and synchronize the robot, and "
                "clear episode bookkeeping (furniture/env/furniture.py:318-357,1414-1437,1520-1540,1606-1653,"
                "1812-1884). FurnitureGym.reset() returns just the observation at furniture/env/furniture_gym.py:"
                "52-57",
                "the first cap.world.step.v1 can perform the bridge's implicit reset "
                "(MHS/sdk/src/mhs/bridge/gymnasium.py:3425-3428), which builds the MJCF model and settles the parts "
                "before the step; the binding declares a 12,540 ms execution budget (STEP_MAX_DURATION_MS in this "
                "driver), ten times the 1,254 ms longest step of the end-to-end checks of 2026-12-01, which changes no "
                "physics, observation, reward or action",
                "snapshot_restore is false: FurnitureGym exposes get_env_state but not set_env_state "
                "(furniture/env/furniture_gym.py:40-44), so the bridge has no wrapper state restore pair; the "
                "underlying MjSim state is not advertised",
                "the environment is the legacy Gym API: reset returns the observation alone and step returns the "
                "four-tuple (observation, reward, done, info) (furniture/env/furniture_gym.py:52-65; "
                "furniture/env/furniture.py:364-385); the bridge maps done to terminated and truncated is false",
                "The chair uses cylinder and box collision geometry beside its visual meshes "
                "(furniture/env/models/assets/objects/swivel_chair_0700.xml:19-25,36-38,47-50). Assembly aligns "
                "connectors, alters collision masks and activates weld constraints "
                "(furniture/env/furniture.py:866-904,2761-2776)",
                "The public observations expose object poses and Sawyer gripper and end-effector state read from "
                "the simulator (furniture/env/furniture.py:1344-1387; furniture/env/furniture_sawyer.py:103-153). "
                "The gripper MJCF defines force and torque sensors, but those channels are outside the public "
                "observation (furniture/env/models/assets/grippers/two_finger_gripper.xml:65-68)",
                "PyBullet supplies Sawyer IK joint commands. MuJoCo integrates them and supplies the observation "
                "and reward inputs (furniture/env/furniture.py:438-449,482-532; "
                "furniture/env/furniture_sawyer.py:66-84). The binding exposes no snapshot of either engine "
                "(driver.py:392; MHS/sdk/docs/sim-host.md:116-119; "
                "MHS/sdk/src/mhs/bridge/gymnasium.py:2326-2334; "
                "furniture/env/controllers/sawyer_ik_controller.py:51-97,177-217; "
                "furniture/env/furniture.py:2861-2879,2959-2996). The controller requests real-time mode on its "
                "DIRECT client (furniture/env/controllers/sawyer_ik_controller.py:104-125); the call alone does "
                "not demonstrate independent wall-clock advancement",
                "the e-stop is the SDK isolated host's built-in halt, not an upstream function: the host refuses to "
                "advance the simulation, while close only disconnects Unity and destroys a viewer "
                "(furniture/env/furniture.py:686-692; MHS/sdk/docs/sim-host.md, 'The built-in halt')",
                "The exposed MuJoCo world is command-driven and has no wall-clock pacing. Reset includes settling "
                "integrations and step calls the native integration loop "
                "(furniture/env/furniture.py:1534-1540,1639-1641,2857-2879,2977-2980)",
                "The simulated scene contains a Sawyer arm with a two-finger gripper and the three "
                "swivel_chair_0700 parts (furniture/env/furniture.py:1889-1902; furniture/env/__init__.py:33-43; "
                "furniture/env/models/assets/objects/swivel_chair_0700.xml:19-62). No hardware comparison is "
                "evidenced",
            ],
        },
    }
