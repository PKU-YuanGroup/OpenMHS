# Facts and scope for gh.rohanpsingh/learninghumanoidwalking

Facts cite the read-only source at commit `cd8c6557beadb9d25045624fb50eeb487b0e8fdd`. The table matches the Fact declarations in driver.py and the generated reference.json.

| Fact | Source | Ref |
|---|---|---|
| The project description is training a humanoid robot for locomotion using reinforcement learning | vendor_doc | `pyproject.toml:4` |
| The declared simulation dependencies are dm-control>=1.0.24 and mujoco==3.4.0 | upstream_code | `pyproject.toml:9-12` |
| The repository layout labels envs/common/mujoco_env.py as the MuJoCo simulation wrapper and models/ as the MuJoCo model files | vendor_doc | `README.md:25-32` |
| MujocoEnv is the superclass for all MuJoCo environments | upstream_code | `envs/common/mujoco_env.py:13-14` |
| MujocoEnv refuses a relative model path, opens the model with mujoco.MjSpec.from_file, compiles it and creates the mujoco.MjData it owns | upstream_code | `envs/common/mujoco_env.py:16-26` |
| MujocoEnv.reset restores the data with mujoco.mj_resetData and returns the subclass's reset_model observation | upstream_code | `envs/common/mujoco_env.py:113-116` |
| BaseHumanoidEnv is the shared humanoid environment base on top of MujocoEnv | upstream_code | `envs/common/base_humanoid_env.py:19` |
| BaseHumanoidEnv.step smooths the policy action, runs robot.step and returns the observation, the summed reward, done and the reward dictionary | upstream_code | `envs/common/base_humanoid_env.py:199-227` |
| JvrcWalkEnv is the concrete JVRC walking environment and builds its XML through the jvrc builder | upstream_code | `envs/jvrc/jvrc_walk.py:13-21` |
| The jvrc builder loads its MJCF from models/jvrc_mj_description/xml/scene.xml | upstream_code | `envs/jvrc/gen_xml.py:8` |
| The jvrc builder removes every motor whose joint is not listed in LEG_JOINTS | upstream_code | `envs/jvrc/gen_xml.py:79-82` |
| The served MJCF scene is named 'jvrc1 scene' and includes jvrc1.xml | upstream_code | `models/jvrc_mj_description/xml/scene.xml:1-3` |
| The model compiles angles in radians and resolves meshes from ../meshes | upstream_code | `models/jvrc_mj_description/xml/jvrc1.xml:4` |
| The model sets option timestep 0.001 s, 50 iterations, the Newton solver, a dense Jacobian and pyramidal friction cones | upstream_code | `models/jvrc_mj_description/xml/jvrc1.xml:8` |
| The default motor class sets ctrllimited="false" and forcelimited="false" | upstream_code | `models/jvrc_mj_description/xml/jvrc1.xml:10-13` |
| The root body PELVIS_S is placed at 0 0 1.4 and carries the free joint root | upstream_code | `models/jvrc_mj_description/xml/jvrc1.xml:162-163` |
| The R_HIP_P hinge has range -2.0944 to 0.785398 rad and armature 0.1925 | upstream_code | `models/jvrc_mj_description/xml/jvrc1.xml:172` |
| The L_KNEE hinge has range 0 to 2.61799 rad and armature 0.1305 | upstream_code | `models/jvrc_mj_description/xml/jvrc1.xml:221` |
| The actuator section has one motor for each leg, waist, neck, arm and thumb joint and no motor for the distal finger joints | upstream_code | `models/jvrc_mj_description/xml/jvrc1.xml:451-492` |
| Ten equality constraints couple the five distal finger joints of each hand to its thumb | upstream_code | `models/jvrc_mj_description/xml/jvrc1.xml:436-448` |
| The sensor section reads force and torque at both feet and both hands and a gyro and accelerometer at the imu site | upstream_code | `models/jvrc_mj_description/xml/jvrc1.xml:494-510` |
| H1Env is a Unitree H1 standing environment | upstream_code | `envs/h1/h1_env.py:11-12` |
| The JVRC model submodule's LICENSE states BSD 2-Clause | vendor_doc | `models/jvrc_mj_description/LICENSE:1` |

## Served contract and limits

The package serves the raw JVRC1 scene models/jvrc_mj_description/xml/scene.xml through MujocoDriver, not the
JvrcWalkEnv task layer. The model contains 34 torque motors, 51 qpos values and 50 qvel values; the free joint uses
seven position values and six velocity values. H1Env, the other environments, PD control, policy observations,
rewards, termination and generated reduced XML are outside this package.

The model's motors disable control and force limiting and declare no ctrlrange. action.ctrl is operator_required;
a step setting controls is refused until site-limits.json supplies an envelope. site-limits.example.json is
illustrative operator data, not an upstream bound. A step without an action retains the current controls.

## Fidelity and safety

fidelity_by_backend selects analytic:jvrc1-motor-fake at F0 for the fake and mujoco:jvrc1 scene at F1 for the sim
backend. The fake resets to the model-default root pose [0, 0, 1.4, 1, 0, 0, 0] and zero hinge positions. The fake
applies placeholder acceleration from motor controls, using each joint's distinct qpos and qvel addresses. A zero
motor control is not a zero-position target. Mass matrices, gravity, damping, coupled motion, meshes, contacts,
constraints, tendons and sensors are omitted on the fake.

The sim backend imports the real mujoco module and loads the same scene: the scene includes jvrc1.xml
(`models/jvrc_mj_description/xml/scene.xml:3`), whose option sets the 1 ms timestep
(`models/jvrc_mj_description/xml/jvrc1.xml:8`), and it resolves its meshes from `../meshes`
(`models/jvrc_mj_description/xml/jvrc1.xml:4`). `cap.world.step.v1` ticks are those 1 ms physics steps; the upstream
environment's 25 ms control period (`envs/jvrc/configs/base.yaml:2`) is not served. No wall-clock pacing. Each
command tick advances one 1 ms MuJoCo physics step (`models/jvrc_mj_description/xml/jvrc1.xml:8`,
`MHS/sdk/src/mhs/bridge/mujoco.py:546-570`). The bridge's reset restores the model defaults through `mj_resetData`
plus `mj_forward` (`MHS/sdk/src/mhs/bridge/mujoco.py:522-529`), so it resets to the MJCF qpos0; the upstream
`MujocoEnv.reset` starts from `mj_resetData` (`envs/common/mujoco_env.py:113-116`) but its `reset_model` sets the
nominal pose (`envs/common/base_humanoid_env.py:247-269`). Determinism is `none` / `none`: reset accepts a seed for
the class contract and does not use it, and the bridge is configured with seed 0
(`MHS/sdk/src/mhs/driver/families.py:2175-2184`); the reset returns that configured seed
(`MHS/sdk/src/mhs/bridge/mujoco.py:522-529`). The endpoint serves no `cap.world.seed.v1`
(`MHS/sdk/src/mhs/bridge/mujoco.py:439-462`). A fresh-endpoint comparison on 2026-11-29 (reset seed 20261129, eight
steps) matched as one trajectory. `snapshot_restore` is true: `pyproject.toml:12` pins `mujoco==3.4.0`, and the
bridge selects and executes the integration checkpoint (`MHS/sdk/src/mhs/bridge/mujoco.py:608-653,785-812`). The
native model defines ideal force, torque, gyro and accelerometer channels
(`models/jvrc_mj_description/xml/jvrc1.xml:494-511`). The served endpoint does not publish those channels
(`MHS/sdk/src/mhs/bridge/mujoco.py:467-478,488-506`). The bridge serves no camera and opens no window. No upstream
trajectory comparison with JvrcWalkEnv or hardware execution was performed where this package was written. The
lockstep software stop freezes stepping; a safety reset releases the latch without stepping or resetting the world.
State remains readable.

## Sim backend install

The card's only install command is `pip install .` (`task.json:71`). `pyproject.toml:11` requires
`intel-openmp>=2025.2.1`, and the upstream lock pins intel-openmp 2025.2.1 with only a manylinux_2_28_x86_64 and a
win_amd64 wheel (`uv.lock:532-533`, `uv.lock:538-540`); there is no aarch64 wheel, which is the last run's reported
install failure. `work/sim-fix/robots__rohanpsingh__learninghumanoidwalking/platform.txt` therefore selects
linux/amd64, and `constraints.txt` holds the locked intel-openmp 2025.2.1. The same lock resolves dm-control 1.0.24
(`uv.lock:154-157`) with mujoco 3.4.0 (`uv.lock:930-931`), the project's exact pin (`pyproject.toml:12`), so
constraints.txt pins dm-control 1.0.24 too. Python stays 3.10 (`pyproject.toml:7` requires >=3.10). The JVRC model
submodule (`.gitmodules:1-3`) is checked out at its gitlink, so the meshes are ordinary files and no lfs or asset
input is needed.

The parent and the selected JVRC model submodule each carry BSD-2-Clause licences. The submodule is read at the
parent's gitlink bfb2bf25966ddfe0d0248385ef7e2586963c86a0 and has its own attribution and redistribution terms.

Tags: humanoid, jvrc1, mujoco, simulation, reinforcement-learning, world
