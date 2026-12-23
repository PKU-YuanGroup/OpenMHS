# Facts and tags for gh.clvrai/furniture

Every fact cites its source at commit `ed4a905e7beb1daf3af7717d979e0ba93421077a`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md) or `upstream_code` (`path/in/clone.py:LINE`). References under `MHS/` use
OpenMHS main at `cee7e0bd`. Furniture source lines describe upstream behavior, installed dependency source lines
dependency behavior, and `sim.lock.json` the deployment settings. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| FurnitureGym builds the concrete environment with make_env(name, config) and copies its observation_space and action_space | upstream_code | furniture/env/furniture_gym.py:16-33 |
| FurnitureGym.reset returns the wrapped observation only; step returns the wrapped (observation, reward, done, info) tuple | upstream_code | furniture/env/furniture_gym.py:52-65 |
| IKEASawyer-v0 is registered with entry_point furniture.env.furniture_gym:FurnitureGym and kwargs id IKEASawyer-v0, name FurnitureSawyerEnv, furniture_name swivel_chair_0700, background Industrial and port 1050 | upstream_code | furniture/env/__init__.py:32-43 |
| The action space is a Dict with one member default, a Box of shape (dof,) bounded by low -1 and high 1 per element | upstream_code | furniture/env/furniture.py:294-310 |
| For control_type ik the Sawyer dof is 3 + 3 + 1 + 1 for move, rotate, select and connect | upstream_code | furniture/env/furniture_sawyer.py:60-64 |
| object_ob is a Box of shape (3 + 4) * n_objects: position 3 and quaternion 4 per object | upstream_code | furniture/env/furniture.py:230-237 |
| The Sawyer ik observation space adds a robot_ob Box of shape 3 + 4 + 3 + 3 + 2 for pos, quat, velp, velr and gripper | upstream_code | furniture/env/furniture_sawyer.py:44-48 |
| object_ob, object_ob_all and robot_ob default to True | upstream_code | furniture/config/furniture.py:230-246 |
| swivel_chair_0700 declares three bodies: 1_chair_base, 2_chair_column and 3_chair_seat | upstream_code | furniture/env/models/assets/objects/swivel_chair_0700.xml:19-47 |
| The furniture part count is len(self.mujoco_objects), the children of the loaded furniture XML | upstream_code | furniture/env/furniture.py:2001-2002 |
| _get_obs concatenates each object's position and quaternion into object_ob | upstream_code | furniture/env/furniture.py:1362-1379 |
| The Sawyer _get_obs builds robot_ob from gripper_qpos, eef_pos, eef_quat, eef_velp and eef_velr for a non-qpos observation | upstream_code | furniture/env/furniture_sawyer.py:103-153 |
| max_episode_steps defaults to 2000 | upstream_code | furniture/config/furniture.py:164-168 |
| _after_step marks the episode terminal when the episode length reaches max_episode_steps or the episode failed; _step also marks success when all required parts are connected | upstream_code | furniture/env/furniture.py:440-480 |
| The reward is success_reward + touch_reward + pick_reward + ctrl_penalty, and ctrl_penalty is -ctrl_penalty_coef times the sum of the squared actions | upstream_code | furniture/env/furniture.py:524-550 |
| ctrl_penalty_coef defaults to 1e-3 | upstream_code | furniture/config/furniture.py:290-295 |
| control_freq defaults to 10 | upstream_code | furniture/config/furniture.py:72 |
| _do_simulation takes _model_timestep from sim.model.opt.timestep and _control_timestep from 1.0 / control_freq, then runs int(control_timestep / model_timestep) physics steps per environment step | upstream_code | furniture/env/furniture.py:2849-2881 |
| The environment seeds its numpy RandomState with config.seed at construction, and reset draws the furniture placement randomness from it | upstream_code | furniture/env/furniture.py:72 |
| FurnitureGym uses create_parser, whose construction seed defaults to 123 | upstream_code | furniture/env/furniture_gym.py:23-27; furniture/config/__init__.py:25-35 |
| When config.unity is set the environment creates a UnityInterface for rendering | upstream_code | furniture/env/furniture.py:174-182 |
| The prerequisites are Python 3.7, MuJoCo 2.0 and Unity 2018.4.23f1 | vendor_doc | docs/installation.md:3-7 |
| setup.py install_requires lists gym, mujoco-py, numpy, scipy and the other upstream dependencies | upstream_code | setup.py:11-31 |
| Importing furniture.env eagerly imports the classes listed at furniture/env/__init__.py:9-15 and registers IKEASawyer-v0 at :33-43 | upstream_code | furniture/env/__init__.py:9-43 |
| FurnitureGym parses the process command line with create_parser and parse_known_args in its constructor | upstream_code | furniture/env/furniture_gym.py:23-24 |
| FurnitureGym exposes get_env_state but not set_env_state, so the wrapper has no state restore pair | upstream_code | furniture/env/furniture_gym.py:40-44 |
| The Sawyer IK controller opens the process-global DIRECT client with p.connect(p.DIRECT) and no client id, then requests real-time simulation | upstream_code | furniture/env/controllers/sawyer_ik_controller.py:104-125 |
| The environment builds its simulator with mujoco_py.MjSim after loading the MJCF through load_model_from_xml | upstream_code | furniture/env/furniture.py:1837-1838 |
| Each control period runs int(control_timestep / model_timestep) integrations. An ordinary Sawyer IK step runs three control periods | upstream_code | furniture/env/furniture.py:2854-2879,2977-2980 |
| close only disconnects Unity and destroys the MuJoCo viewer; there is no upstream pause or stop | upstream_code | furniture/env/furniture.py:686-692 |
| The clone's prerequisites name MuJoCo 2.0 and download mujoco200_linux.zip, an x86_64 archive, and instruct the user to put the library on LD_LIBRARY_PATH | vendor_doc | docs/installation.md:6-21 |
| setup.py pins pybullet==1.9.5 | upstream_code | setup.py:26 |
| The clone documents Python 3.7 and warns that pybullet may not work with Python 3.8 or higher | vendor_doc | docs/installation.md:3-5 |
| The Sawyer IK path imports pybullet and calls connect, resetSimulation, loadURDF, setRealTimeSimulation, setJointMotorControl2, resetJointState, getLinkState, getBasePositionAndOrientation and calculateInverseKinematics | upstream_code | furniture/env/controllers/sawyer_ik_controller.py:9-14,104-250 |
| The constructor's own switches default to unity=True and record_vid=True | upstream_code | furniture/config/furniture.py:20-23,147-148 |
| The environment creates a UnityInterface only when config.unity is set and constructs a VideoRecorder when config.record_vid is set | upstream_code | furniture/env/furniture.py:143-155,174-182 |
| The VideoRecorder constructor creates the ./videos directory | upstream_code | furniture/util/video_recorder.py:19-32 |
| The README's installation is pip install -e . | vendor_doc | README.md:47-52 |
| setup.py uses find_packages() and declares no package_data or include_package_data, so a normal install omits the MJCF and STL data files | upstream_code | setup.py:10-31 |
| The environment assets are data files under furniture/env/models/assets and are loaded from paths relative to the package | upstream_code | furniture/env/furniture.py:1816-1838 |

Limits: the driver declares none. The only bound is the environment's action space, which the bridge derives from
the live environment (`Dict.default`: eight elements from -1 to 1, source `upstream_code`, ref
`furniture/env/furniture.py:298-310`), plus the bridge's own `ticks` bound (1 to `max_ticks`, 10000 by default) and,
on the fake, the non-negative `seed` of the reset and seed classes. Fake exposes its reset and seed inputs. Sim
retains a non-negative reset seed input for the class contract, ignores that value, and returns 0
(`MHS/sdk/src/mhs/driver/families.py:1968-1974`); `FurnitureGym.reset` takes no seed or options
(`furniture/env/furniture_gym.py:52-57`), so the process profile declares no reset keyword. The device is simulated
(R0), so no limit is `operator_required`; there is no `site-limits.example.json`.
`cap.world.step.v1` is declared long-running with a 12,540 ms execution budget (`STEP_MAX_DURATION_MS` in
`driver.py`) because the first step may perform the bridge's implicit reset
(`MHS/sdk/src/mhs/bridge/gymnasium.py:3425-3428`), which rebuilds the MJCF model and settles the parts
(`furniture/env/furniture.py:1812-1838,1406-1434,1560-1566`). The value is ten times the 1,254 ms longest world
step of the end-to-end checks of 2026-12-01 through the public launcher. The SDK declares actions per class, so
the budget also applies to the fake backend's step. It changes no physics, observation, reward or action and is not
an upstream duration or a safety limit.

Fidelity contract of the fake (`driver.py`, `fidelity = {...}`): engine `gym:IKEASawyer-v0`, level F0 (the package's
kinematic fake, not MuJoCo), determinism `seeded` with `seed_control` `none` because `FurnitureGym.reset` takes no
seed and the clone seeds its numpy RandomState only at construction (`furniture.py:72`, default 123 at
`config/furniture.py:324`), timestep 100 ms (one environment step is one control period, 1 / control_freq with
`control_freq` 10 at `config/furniture.py:72` and `furniture.py:2855`; the MuJoCo physics timestep is not stated in
the clone and `base.xml:3-5` sets only `impratio` and `cone`), `realtime_factor` 0, clock `lockstep`, reset `full`, no
snapshot and restore. The gaps say what is not modelled.

Fidelity contract of the real simulator (`fidelity_by_backend["sim"]`): engine `mujoco:mujoco-py 2.1.2.14 with
MuJoCo 2.1.0`, level F1 (rigid-body dynamics with contacts), determinism `none` with `seed_control` `none`,
`timestep_ms` 300 (the nominal control-call period), `realtime_factor` 0, clock `lockstep`, reset `full`, no
snapshot and restore. The constructor's numpy RandomState (`furniture/env/furniture.py:72`) feeds furniture
placement and robot-pose jitter (`furniture/env/furniture.py:336-357`;
`furniture/env/models/tasks/placement_sampler.py:109-135`; `furniture/env/furniture.py:1761-1769`) and is passed into
the placement task (`furniture/env/furniture.py:2022-2030`); later resets consume the continuing stream
(`furniture/env/furniture.py:1412-1434,1520-1525`;
`furniture/config/furniture.py:128-133,169-199`). Reset accepts no seed (`furniture/env/furniture_gym.py:52-57`).
The global NumPy initial-state draw is dormant with `load_init_states=None` (`furniture/env/furniture.py:1433-1434`;
`furniture/config/furniture.py:128-133`). Furniture and background selection are fixed here
(`furniture/env/furniture.py:1412-1421,1655-1663`), resizing is off (`furniture/config/furniture.py:189-199`), and
the attach-time robot reset is off (`furniture/config/furniture.py:169-174`). An unstable step can invoke reset and
consume its draws (`furniture/env/furniture.py:2889-2897`). Terminal `info.episode_time` uses wall time
(`furniture/env/furniture.py:469-478`). These sources support the seed rule without establishing replay across the
full MuJoCo and PyBullet path.

The 300 ms step period is nominal: each 100 ms control period is 1 / control_freq
(`furniture/config/furniture.py:71-73`), and the recorded MuJoCo 2.1.0 archive's
`mujoco210/bin/libmujoco210.so`, `mj_defaultOption`, initializes `mjOption.timestep` to 0.002 s
(`sim.lock.json:109-115`), so one control period is 50 integrations
(`furniture/env/furniture.py:2854-2879`; installed `mujoco_py/mjsim.pyx:68,115-129`) and an ordinary step is 150
integrations because the Sawyer ik step repeats the period three times (`furniture/env/furniture.py:2977-2980`); a
successful attach adds three additional integrations: two in `_connect` and one in `_step`
(`furniture/env/furniture.py:880-914,426-436`). An unstable step invokes reset inside the loop and consumes its
draws (`furniture/env/furniture.py:2889-2897`).

The served config disables Unity and recording (`env_kwargs`) and uses `render=False`, `visual_ob=False`,
`depth_ob=False`, and `segmentation_ob=False` (`furniture/config/furniture.py:247-284`). This backend produces no
frame observation or public render capability. Upstream still provides a MuJoCo renderer and viewer
(`furniture/env/furniture.py:74-77,174-182,600-626,653-684,1344-1359`; `MHS/sdk/docs/sim-host.md:120-122`). The
public observations expose object poses and Sawyer gripper and end-effector state read from the simulator
(`furniture/env/furniture.py:1344-1387`; `furniture/env/furniture_sawyer.py:103-153`); the gripper MJCF defines force
and torque sensors, but those channels are outside the public observation
(`furniture/env/models/assets/grippers/two_finger_gripper.xml:65-68`). The chair uses cylinder and box collision
geometry beside its visual meshes (`furniture/env/models/assets/objects/swivel_chair_0700.xml:19-25,36-38,47-50`);
assembly aligns connectors, alters collision masks and activates weld constraints
(`furniture/env/furniture.py:866-904,2761-2776`).

The initial reset constructs the model and IK client. Later resets of the same furniture reuse them, reset simulation
data, place and settle the parts, initialize and synchronize the robot, and clear episode bookkeeping
(`furniture/env/furniture.py:318-357,1414-1437,1520-1540,1606-1653,1812-1884`); `FurnitureGym.reset()` returns just
the observation (`furniture/env/furniture_gym.py:52-57`). PyBullet supplies Sawyer IK joint commands. MuJoCo
integrates them and supplies the observation and reward inputs (`furniture/env/furniture.py:438-449,482-532`;
`furniture/env/furniture_sawyer.py:66-84`). The binding exposes no snapshot of either engine (`driver.py:392`;
`MHS/sdk/docs/sim-host.md:116-119`; `MHS/sdk/src/mhs/bridge/gymnasium.py:2326-2334`;
`furniture/env/controllers/sawyer_ik_controller.py:51-97,177-217`;
`furniture/env/furniture.py:2861-2879,2959-2996`). The controller requests real-time mode on its `DIRECT` client
(`furniture/env/controllers/sawyer_ik_controller.py:104-125`); the call alone does not demonstrate independent
wall-clock advancement. The exposed MuJoCo world is command-driven and has no wall-clock pacing. Reset includes
settling integrations and step calls the native integration loop
(`furniture/env/furniture.py:1534-1540,1639-1641,2857-2879,2977-2980`). The simulated scene contains a Sawyer arm
with a two-finger gripper and the three `swivel_chair_0700` parts
(`furniture/env/furniture.py:1889-1902`; `furniture/env/__init__.py:33-43`;
`furniture/env/models/assets/objects/swivel_chair_0700.xml:19-62`). No hardware comparison is evidenced.

The sim backend is `.host:make_env` in the SDK isolated simulator host. It imports `furniture.env` (registration at
`furniture/env/__init__.py:9-15,33-43`) and returns `gym.make("IKEASawyer-v0", unity=False, record_vid=False)`; the
package isolates upstream command-line parsing and the default PyBullet client in the SDK child. The child is
launched with its script as its only argument (`MHS/sdk/src/mhs/bridge/sim_host.py:726`), so `FurnitureGym` uses
parser defaults (`furniture/env/furniture_gym.py:23-27`) before the registration and factory keyword overrides. The
Sawyer IK controller opens the process-global PyBullet `DIRECT` client with no client id and requests real-time mode
(`furniture/env/controllers/sawyer_ik_controller.py:104-125`). `unity=False` skips the Unity interface
(`furniture/config/furniture.py:20-23`; `furniture/env/furniture.py:174-182`) and `record_vid=False` skips the
`VideoRecorder` whose constructor creates `./videos` (`furniture/config/furniture.py:147-148`;
`furniture/env/furniture.py:143-155`; `furniture/util/video_recorder.py:19-32`); neither changes physics,
observations, rewards or actions. The host's stop is the built-in halt, not an upstream function; the environment
has no pause and `close` only disconnects Unity and destroys a viewer (`furniture/env/furniture.py:686-692`).

This deployment replaces the documented licensed MuJoCo 2.0 runtime (`docs/installation.md:6-21`) with the public
MuJoCo 2.1.0 Linux x86_64 archive and pins the otherwise unpinned `mujoco-py` (`setup.py:23`; `requirements.txt:12`)
to 2.1.2.14 (`sim.lock.json` under `environment.assets` and `environment.resolved`; installed
`mujoco_py/version.py:3-13`). The native library and binding change (installed `mujoco_py/builder.py:204-217` links
`libmujoco210`). Furniture still loads MJCF through `load_model_from_xml` (`furniture/env/models/base.py:112-115`)
and constructs `mujoco_py.MjSim` (`furniture/env/furniture.py:1837-1838`). The fidelity contract applies to this
deployment. The deployment uses the editable fallback and imports the pinned source export on `PYTHONPATH` so its
package-relative MJCF and STL files remain reachable (`sim.lock.json:49-51,108` and its `notes` at `:138`;
`furniture/env/models/__init__.py:8-11`; `furniture/env/models/base.py:104-115`). The README documents
`pip install -e .` (`README.md:47-52`) and `setup.py` uses setuptools packaging without package-data declarations
(`setup.py:4-31`).

The run used Python 3.10 on `linux/amd64` under emulation, with display disabled (`sim.lock.json:6-7,48,138`; the
sim run result at `:38,54-55` records `python` `3.10`, `platform` `linux/amd64` and `display` false). The Linux
x86_64 asset dictates the amd64 target. Python 3.10 is the deployment interpreter, with the substituted PyBullet
wheel matching it (installed `pybullet-3.2.7.dist-info/WHEEL:4-5`). The selected upstream configuration skips both
Unity and viewer/frame creation (`furniture/env/furniture.py:74-77,174-182,1344-1359,1841-1851`).

`sim.lock.json` under `environment.run_env` records the run environment.
`MUJOCO_PY_MUJOCO_PATH=/assets/mujoco/mujoco210` selects the unpacked native asset, and
`LD_LIBRARY_PATH=/assets/mujoco/mujoco210/bin` satisfies the binding's Linux library-path check (installed
`mujoco_py/utils.py:61-80`; `builder.py:70-79`). `MUJOCO_PY_FORCE_CPU=1` selects the CPU/OSMesa extension and
bypasses NVIDIA autodetection (installed `mujoco_py/builder.py:26-46,75-79,267-281`). CPU selection is automatic
when NVIDIA libraries are absent, so the override fixes the build choice and is not needed to turn rendering off.

`sim.lock.json` under `environment.system_packages` and `environment.install` records the system packages: the CPU
OpenGL/GLEW/OSMesa linkage packages (`libgl1`, `libegl1`, `libgles2`, `libosmesa6`, `libglew2.2`,
`libgl1-mesa-dev`, `libglew-dev`, `libosmesa6-dev`), GLFW and viewer support (`libglfw3`, `libglfw3-dev`),
`patchelf`, OpenMP (`libgomp1`), GLU/GLUT/X and OpenCV runtime or build support (`libglu1-mesa-dev`,
`freeglut3-dev`, `libxmu-dev`, `libxi-dev`, `libx11-dev`, `libxext-dev`, `libglib2.0-0`, `libsm6`, `libxext6`,
`libxrender1`), and FFmpeg availability (`ffmpeg`). The viewer, encoder and build-fallback packages are deployment
inputs; this does not claim each is used by `reset` or `step`. The binding can create a build lock and write the
generated extension in the simulator environment on import (installed
`mujoco_py/builder.py:92-111,204-222,225-256,267-281`), which the record marks writable (`sim.lock.json` under
`environment.writable_env`), and `imageio_ffmpeg` looks for FFmpeg in the order environment variable, bundled
binary, conda binary, then system `ffmpeg` (installed `imageio_ffmpeg/_utils.py:13-18,38-65`). The upstream install
docs list the apt packages (`docs/installation.md:32-42,67`).

`sim.lock.json` under `environment.constraints`, `environment.resolved` and `environment.install` records the pins:
`gym==0.23.1` serves the legacy observation-only reset and four-value step API
(`furniture/env/furniture_gym.py:52-65`; installed `gym/wrappers/order_enforcing.py:11-19`); `Cython==0.29.37`
supplies the build API used by `mujoco-py`, including `Cython.Distutils.old_build_ext` (installed
`mujoco_py/builder.py:16-20,234-249`; installed `mujoco_py-2.1.2.14.dist-info/METADATA:16-21`), a binding build
dependency beyond Furniture's declared requirements; `numpy==1.26.4` is the selected NumPy 1.x runtime and build
baseline, and `scipy==1.15.3` supplies the eager interpolation import and accepts that NumPy version on Python 3.10
(`furniture/env/furniture.py:10-13`; `furniture/env/controllers/arm_controller.py:9-11`; installed
`mujoco_py/builder.py:208-217`; installed `scipy-1.15.3.dist-info/METADATA:964-965`); `moviepy==1.0.3` supplies the
unconditional `moviepy.editor` import even when recording is disabled (`furniture/env/furniture.py:30-34`;
`furniture/util/video_recorder.py:7`), with `imageio==2.38.0`, `imageio-ffmpeg==0.8.1` and `decorator==4.4.2`
satisfying that installed MoviePy's ImageIO, FFmpeg-helper and decorator ranges (installed
`moviepy-1.0.3.dist-info/METADATA:26-34`); `opencv-python==4.10.0.84` is a NumPy-1-compatible deployment pin for a
declared dependency; MoviePy attempts to import `cv2` for resizing during editor import and tries Pillow if that
import raises `ImportError` (`setup.py:24`; `furniture/util/pytorch.py:278-280`; installed
`moviepy/editor.py:46-48`; installed `moviepy/video/fx/all/__init__.py:9-17`; installed
`moviepy/video/fx/resize.py:3-26`; installed `opencv_python-4.10.0.84.dist-info/METADATA:39-44`), and Furniture's
own direct `cv2` use is a utility path outside the served reset and step; `glfw==2.11.0` satisfies the binding's
GLFW dependency even though the served configuration creates no viewer (`setup.py:17`;
`furniture/env/furniture.py:659-684`; installed `mujoco_py-2.1.2.14.dist-info/METADATA:16-21`; installed
`mujoco_py/__init__.py:2-5`).

The fallback installs the dependencies needed by the registered backend. The `openvr==1.26.7` constraint is scoped to
install resolution, a deployment choice that makes the full install attempt fail fast (`sim.lock.json` under
`environment.constraints`, `environment.resolved` and `environment.install`). The fallback does not install OpenVR or
`ipdb`, both declared by the clone (`setup.py:21,25`; the record's `environment.install`). OpenVR's import is in the manual
VR path, outside construction, reset and step
(`furniture/env/furniture.py:2239-2241`; `furniture/util/triad_openvr/triad_openvr.py:3`). The clone's
`setup.py:26` pins `pybullet==1.9.5` and the clone's own prerequisites name Python 3.7 and warn that pybullet may
not work with Python 3.8 or higher (`docs/installation.md:3-5`); the Python 3.10 deployment uses `pybullet==3.2.7`
(installed `pybullet-3.2.7.dist-info/WHEEL:4-5`; `sim.lock.json` under `environment.resolved`), which provides the
calls the Sawyer IK controller makes (`furniture/env/controllers/sawyer_ik_controller.py:104-250`). Numerical
equivalence with MuJoCo 2.0 and pybullet 1.9.5 is unverified.

Safety: simulated R0 device. On fake the e-stop is the runtime's software latch; on sim it is the SDK isolated host's
built-in halt, which refuses to advance the simulation. After either stop no step or reset is accepted until
`mhs.safety.reset` clears the latch, and the state stays readable. Neither stop is an upstream function. No hardware
was attached and no hardware run is claimed.

Tags: ikea, furniture-assembly, sawyer, gym, mujoco, manipulation, reinforcement-learning, simulation
