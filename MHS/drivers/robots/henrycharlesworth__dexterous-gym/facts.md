# Facts and tags for gh.henrycharlesworth/dexterous-gym

Every fact cites its source at commit `dd047ad7f47ba78e2a4e2642e39bc0c0b778e594`. Line numbers under `MHS/` refer to
OpenMHS main at `cee7e0bd`. The same facts are written into `driver.py` (`facts = [...]`); the reference file is
generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| EggHandOver-v0 is registered with entry point dexterous_gym.envs.egg_hand_over:EggHandOver, max_episode_steps 75 and reward_type 'dense' | upstream_code | dexterous_gym/__init__.py:6-11 |
| The EggHandOver model file is dexterous_gym/envs/hand/egg_handover.xml | upstream_code | dexterous_gym/envs/egg_hand_over.py:6-7 |
| EggHandOver constructs TwoHandsEnv with moving_hands False, two_objects False and target_rotation 'xyz' | upstream_code | dexterous_gym/envs/egg_hand_over.py:17-20 |
| TwoHandsEnv has 40 actions when moving_hands is False and 52 when it is True | upstream_code | dexterous_gym/core/two_hands_env.py:54-57 |
| The action space is Box(-1.0, 1.0, shape=(n_actions,), dtype float32) | upstream_code | dexterous_gym/core/two_hand_robot_env.py:45 |
| Each action component is mapped to the actuator control range as centre + action*range and clipped to the range | upstream_code | dexterous_gym/core/two_hands_env.py:67-73 |
| step clips the action, applies it, advances the simulator and returns (observation, reward, done, info) with done hard-coded False | upstream_code | dexterous_gym/core/two_hand_robot_env.py:76-88 |
| The observation dictionary carries observation, achieved_goal and desired_goal | upstream_code | dexterous_gym/core/two_hands_env.py:261-263 |
| The achieved goal is the object's 7-element joint position and quaternion | upstream_code | dexterous_gym/core/two_hands_env.py:75-82 |
| The observation and both goal spaces are unbounded Box spaces | upstream_code | dexterous_gym/core/two_hand_robot_env.py:59-63 |
| A reset restores the initial simulator state, randomises the object's orientation and runs 10 zero-action simulation steps | upstream_code | dexterous_gym/core/two_hands_env.py:133-165 |
| RobotEnv.reset samples a new goal and returns the observation | upstream_code | dexterous_gym/core/two_hand_robot_env.py:90-102 |
| The default goal position ranges are x 0.96-1.04, y 0.81-0.89 (hand 1) or 0.60-0.68 (hand 2) and z 0.20-0.26 | upstream_code | dexterous_gym/envs/egg_hand_over.py:8-9 |
| The target rotation is a uniformly random axis-angle with angle in [-pi, pi] and axis components in [-1, 1] | upstream_code | dexterous_gym/core/two_hands_env.py:206-209 |
| The EggHandOver default success thresholds are 0.01 m for position and 0.1 rad for rotation | upstream_code | dexterous_gym/envs/egg_hand_over.py:13-14 |
| The dense reward is exp(-(dist_multiplier*d_pos + d_rot)); the sparse reward is success - 1.0 | upstream_code | dexterous_gym/envs/egg_hand_over.py:22-29 |
| The default dist_multiplier is 20.0 | upstream_code | dexterous_gym/envs/egg_hand_over.py:14 |
| The simulator timestep is 0.002 s | upstream_code | dexterous_gym/envs/hand/egg_handover.xml:4 |
| n_substeps defaults to 20 simulation steps per call to step | upstream_code | dexterous_gym/core/two_hands_env.py:20 |
| dt is the model timestep times the number of substeps | upstream_code | dexterous_gym/core/two_hand_robot_env.py:65-67 |
| The seed is drawn with gym.utils.seeding.np_random | upstream_code | dexterous_gym/core/two_hand_robot_env.py:72-74 |
| The package imports register from gym.envs.registration | upstream_code | dexterous_gym/__init__.py:1 |
| The README lists mujoco-py and gym as the two requirements | vendor_doc | README.md:5 |
| The EggHandOver model path is built from the installed module's own directory | upstream_code | dexterous_gym/envs/egg_hand_over.py:6-7 |
| The model's meshdir is ../stls/hand and its texturedir is ../textures | upstream_code | dexterous_gym/envs/hand/egg_handover.xml:3 |
| EggHandOver is a gym.GoalEnv through TwoHandsEnv and RobotEnv | upstream_code | dexterous_gym/core/two_hand_robot_env.py:20 |
| RobotEnv imports mujoco_py and raises DependencyNotInstalled when it is missing | upstream_code | dexterous_gym/core/two_hand_robot_env.py:13-16 |
| RobotEnv loads the model with mujoco_py.load_model_from_path and builds mujoco_py.MjSim(model, nsubsteps=n_substeps) | upstream_code | dexterous_gym/core/two_hand_robot_env.py:29-30 |
| The native reset signature is reset(self), with no seed or options keyword | upstream_code | dexterous_gym/core/two_hand_robot_env.py:90 |
| The constructor calls self.seed() with no argument | upstream_code | dexterous_gym/core/two_hand_robot_env.py:39 |
| close only drops an existing viewer; the environment has no native pause or stop | upstream_code | dexterous_gym/core/two_hand_robot_env.py:104-108 |
| setup.py installs find_packages() and the package data hand/*, stls/hand/* and textures/* | upstream_code | setup.py:10-15 |
| The README records the last tested environment stack as gym=0.15.3 and mujoco-py=2.0.2.13 | vendor_doc | README.md:9-15 |
| EggHandOver-v0 registers max_episode_steps=75 | upstream_code | dexterous_gym/__init__.py:6-11 |

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the environment
(`Box(-1, 1, shape=(40,))`: `action.values` has 40 elements, each from -1 to 1, with no source and the ref
`action_space of the fake backend .fake:FakeEggHandOver`), and `ticks` (1 to `max_ticks`, 10000 by default). The device
is simulated (R0), so no limit is `operator_required`.

Fidelity contract of the fake (`driver.py`, `fidelity = {...}`): engine `gym:EggHandOver-v0`, level F0 (an analytic
kinematic stand-in, no rigid-body dynamics), determinism `seeded` with `seed_control` `parameter`, timestep 40 ms
(model timestep 0.002 s at `egg_handover.xml:4` times the default 20 substeps at `two_hands_env.py:20`),
`realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore. The gaps say what is not modelled (no
MuJoCo, no contacts, no actuators or noise, the fake was not compared with upstream, the legacy Gym API difference
and the list observations).

Fidelity contract of the real simulator (`driver.py`, `fidelity_by_backend["sim"]`): engine
`mujoco:mujoco-py 2.1.2.14 with MuJoCo 2.1.0`, level F1. The engine value cites the installed binding's
`mujoco_py/version.py:3-13` and `builder.py:204-217`, the archive's `include/mujoco.h:36-37`, and `sim.lock.json`
`environment.resolved` and `environment.assets`. MuJoCo resolves contacts using the model's collision geometry and
configured friction, and the hands use force-limited position actuators; contact and actuator fidelity against
physical Shadow hands is unverified (`dexterous_gym/envs/hand/egg_handover.xml:8,25-33,343-352`,
`dexterous_gym/envs/hand/shared_two.xml:10-24,429-471`, `dexterous_gym/core/two_hands_env.py:67-73`). Determinism is
`none` with `seed_control` `none`: the constructor initializes the environment's NumPy `RandomState` from OS
entropy; reset draws the egg's starting rotation and the goal's position and rotation from that same generator,
including fresh rotation draws on a retry; the Python step path applies the supplied action, advances MuJoCo and
reads state and reward without drawing from the environment or space RNGs; native replay equivalence is unverified
(`dexterous_gym/core/two_hand_robot_env.py:39-44,72-102,183-187`;
`dexterous_gym/core/two_hands_env.py:67-82,133-165,183-209,228-263`; `dexterous_gym/envs/egg_hand_over.py:22-29`;
installed `gym/utils/seeding.py:10-18,44-55` and `gym/spaces/space.py:9-24`; installed
`mujoco_py/mjsim.pyx:115-129`). Timestep 40 ms is the model timestep 0.002 s at `egg_handover.xml:4` times the
default 20 substeps at `two_hands_env.py:20`. `realtime_factor` 0, clock `lockstep`: ordinary advancement is
command-driven through step and reset (`two_hand_robot_env.py:76-102`), and a successful reset integrates ten
settling calls of 20 physics substeps (`two_hands_env.py:159-165`;
`MHS/sdk/src/mhs/bridge/gymnasium.py:3412-3460`). Reset is `full`: the environment restores its saved `MjSimState`,
forwards the model, randomizes the egg orientation, settles and samples a goal (`two_hand_robot_env.py:39-43,90-102`;
`two_hands_env.py:133-165,183-209`); the saved state carries time, qpos, qvel, act and UDD state
(`mujoco_py/mjsim.pyx:247-276`), Gym clears the wrapper's step counter (`gym/wrappers/time_limit.py:23-25`) and the
RNG stream continues. No snapshot and restore: protocol snapshot and restore are unavailable on this isolated host
profile, and the environment uses `MjSim.get_state()` and `set_state()` internally for episode reset
(`two_hand_robot_env.py:39-43`; `two_hands_env.py:133-135`; `MHS/sdk/docs/sim-host.md:116-119`).

Its gaps state the reset seed compatibility and options rejection, contact and actuator fidelity, no wall-clock
pacing, the `TimeLimit(75)` mapping, the legacy 4-tuple step, the absent protocol snapshots, the built-in halt, the
absence of a camera frame and touch-sensor output, and the CPU OSMesa build.

Sim backend: `.host:make_env` runs in the SDK isolated simulator host. The child imports `dexterous_gym` (the
module body registers `EggHandOver-v0` at `dexterous_gym/__init__.py:1,6-11`) and returns
`gym.make("EggHandOver-v0")`; the registration's `reward_type='dense'` and `TimeLimit(75)` apply (`:6-11`;
installed `gym/envs/registration.py:90-100` and `gym/wrappers/time_limit.py:14-25`). The
environment loads its model from its installed package directory (`dexterous_gym/envs/egg_hand_over.py:6-7`,
`dexterous_gym/envs/hand/egg_handover.xml:3`) and builds `mujoco_py.MjSim` at
`dexterous_gym/core/two_hand_robot_env.py:29-30`. `setup.py:10-15` installs the model, mesh and texture data in a
normal wheel, so no editable install is needed. The environment has no native stop; `close` only drops a viewer
(`dexterous_gym/core/two_hand_robot_env.py:104-108`), so the host profile declares the built-in halt.

Sim installation: `setup.py:4-16` declares package data and no dependency list. The Python 3.10 deployment installs
the upstream package with `pip install .` and supplies Gym, `mujoco-py`, `Cython<3` and `numpy==1.26.4` separately
(`sim.lock.json` `environment.install`, `environment.constraints` and `environment.resolved`). Cython builds `cymj`
using the legacy build extension, and the build compiles against NumPy headers (installed
`mujoco_py/builder.py:16-19,204-219,234-249`). The Cython and NumPy pins are deployment choices.

The README lists Gym 0.15.3 as last tested (`README.md:9-15`). This Python 3.10 deployment selects Gym 0.17.2 for
its `GoalEnv`, `gym.envs.robotics.rotations`, and legacy reset and step interfaces (`sim.lock.json`
`environment.python`, `environment.constraints` and `environment.resolved`; installed Gym `__init__.py:7-9`,
`core.py:165-171`, `wrappers/time_limit.py:14-25` and `utils/seeding.py:10-18,44-55`;
`dexterous_gym/core/two_hand_robot_env.py:20,72-102`; `dexterous_gym/core/two_hands_env.py:2`). The installed
`GoalEnv.reset()` checks the three observation keys, `TimeLimit.reset()` clears the episode counter and forwards the
native reset, and Gym initializes the environment RNG as described above. Reset, seed-stream and trajectory
equivalence with Gym 0.15.3 are unverified.

The upstream README lists `mujoco-py` 2.0.2.13 in its last-tested stack (`README.md:9-15`). That binding targets
MuJoCo 2.0. This deployment selects `mujoco-py` 2.1.2.14 for the supplied public MuJoCo 2.1.0 archive
(`sim.lock.json` `environment.resolved` and `environment.assets`; installed `mujoco_py/version.py:3-5` and
`builder.py:204-217`). It loads the same pinned MJCF (`dexterous_gym/core/two_hand_robot_env.py:29-30,76-88`) and
runs both reset settling and control transitions on MuJoCo 2.1.0 (`dexterous_gym/core/two_hands_env.py:133-165`).
Numerical equivalence with MuJoCo 2.0 is unverified.

The deployment runs `linux/amd64` under emulation to use the selected MuJoCo 2.1.0 Linux x86-64 binary
(`robots/openai/mujoco-py/README.md:29-34`; `sim.lock.json` `environment.platform`, `environment.assets` and
`notes`).

The hosted reset and step run without Xvfb. Viewer creation is deferred to native `render()`, which the served
observation path does not call (`dexterous_gym/core/two_hand_robot_env.py:29-32,76-102,110-129`;
`MHS/sdk/docs/sim-host.md:120-122`); the record omits `environment.display`, whose only supported value is `xvfb`
(`MHS/schema/sim-lock.schema.json:25`).

The record sets `MUJOCO_PY_MUJOCO_PATH=/assets/mujoco/mujoco210` and
`LD_LIBRARY_PATH=/assets/mujoco/mujoco210/bin` (`sim.lock.json` `environment.run_env`). The binding discovers the
native installation through the first setting and requires its `bin` directory in the second before loading the
extension (installed `mujoco_py/utils.py:61-80` and `builder.py:70-79,116-124`).

The system package list includes compiler, GL/OSMesa, GLEW and GLFW packages and `patchelf` (`sim.lock.json`
`environment.system_packages`). The OSMesa builder links `GL`, `OSMesa` and the MuJoCo archive's `glewosmesa`
(installed `mujoco_py/builder.py:152-159,204-217,234-249,267-282`; the archive's `bin/libglewosmesa.so`). The binding
imports Python `glfw`, which loads a GLFW shared library (installed `mujoco_py/__init__.py:2-6`, `mujoco_py/mjviewer.py:1-3`,
`glfw/__init__.py:40-43`, `glfw/library.py:261-263`); the record does not identify which GLFW copy loaded. The record
lists deployment packages, including development packages whose individual necessity the gate does not establish.

The deployment makes `/env` writable because importing `mujoco_py` takes a build lock in its installed package and
may build the Cython extension there (`sim.lock.json` `environment.writable_env`; installed
`mujoco_py/builder.py:92-111,234-256`).

Safety: simulated R0 device. The fake backend's e-stop is the runtime's software latch; after it no step or reset is
accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state stays
readable. On the sim backend the stop is the isolated host's built-in halt: the SDK host fences new step and reset
calls and confirms the halt once the fence is set and the current world call has finished; a safety reset clears the
fence without rewinding the simulation (`MHS/sdk/docs/sim-host.md:124-151`). That is not an upstream function; the
environment's `close` only drops a viewer (`two_hand_robot_env.py:104-108`).

Coverage: this package serves the first card entry symbol, `EggHandOver-v0` only. The other card entry symbols
(`BlockHandOver`, `PenHandOver`, `EggCatchUnderarm` and `BlockCatchUnderarm`) are NOT COVERED; each needs a package
with its own `env_id`, `native` and fake.

Tags: dexterous-gym, hand-manipulation, mujoco, reinforcement-learning, simulation, gym.
