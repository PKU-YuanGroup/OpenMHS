# Facts and tags for gh.ian-chuang/homestri-ur5e-rl

Every fact cites its source at commit `89b7e23cc5acbd9a164222fa548cb0113684523e`. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The repository is a MuJoCo Gymnasium environment for manipulating flexible objects with a UR5e robot arm and a Robotiq 2F-85 gripper | vendor_doc | README.md:3 |
| The repository combines a MuJoCo simulation of the arm, gripper and flexible cable with Gymnasium integration and a graphical environment view | vendor_doc | README.md:11-13 |
| The repository declares the dependencies gymnasium-robotics, mujoco, gymnasium and pynput | upstream_code | setup.py:7-12 |
| The package registers the environment id BaseRobot-v0 with entry point homestri_ur5e_rl.envs.base_robot:BaseRobot | upstream_code | homestri_ur5e_rl/__init__.py:3-6 |
| The README installs the repository with pip install -e . | vendor_doc | README.md:48-50 |
| setup.py installs find_packages() and declares no package data or include_package_data | upstream_code | setup.py:3-13 |
| BaseRobot is a subclass of the repository's MujocoEnv | upstream_code | homestri_ur5e_rl/envs/base_robot/base_robot_env.py:24 |
| The BaseRobot constructor defaults are model_path ../assets/base_robot/scene.xml and frame_skip=40 | upstream_code | homestri_ur5e_rl/envs/base_robot/base_robot_env.py:34-40 |
| The observation space is a Box with low=-inf, high=inf, shape=(28,) and dtype float64 | upstream_code | homestri_ur5e_rl/envs/base_robot/base_robot_env.py:46 |
| The action space is a Box with low=-1.0, high=1.0, shape=(7,) and dtype float64 | upstream_code | homestri_ur5e_rl/envs/base_robot/base_robot_env.py:65 |
| The MuJoCo model uses the implicitfast integrator, angles in radians and a timestep of 0.002 s | upstream_code | homestri_ur5e_rl/envs/assets/base_robot/scene.xml:2-6 |
| The initial joint configuration sets shoulder_lift, elbow and wrist_1 to -pi/2 and wrist_2 to pi/2 | upstream_code | homestri_ur5e_rl/envs/base_robot/base_robot_env.py:216-223 |
| Each step runs the operational-space controller with action[:6], writes action[6] to the seventh control channel and calls do_simulation(ctrl, n_frames=1) once per frame_skip iteration | upstream_code | homestri_ur5e_rl/envs/base_robot/base_robot_env.py:275-296 |
| step returns the observation with reward 0.0, terminated=False, truncated=False and an empty info dictionary | upstream_code | homestri_ur5e_rl/envs/base_robot/base_robot_env.py:301-303 |
| The observation concatenates the robot qpos and qvel returned by robot_get_obs | upstream_code | homestri_ur5e_rl/envs/base_robot/base_robot_env.py:305-311 |
| reset_model restores init_qpos and init_qvel with set_state and returns the observation | upstream_code | homestri_ur5e_rl/envs/base_robot/base_robot_env.py:313-319 |
| MujocoEnv.reset accepts seed and options and calls gymnasium's super().reset(seed=seed) before the model reset | upstream_code | homestri_ur5e_rl/envs/mujoco/mujoco_env.py:145-160 |
| The gripper actuator robot0:2f85:fingers_actuator is a general actuator with ctrlrange 0 to 255 and forcerange -5 to 5 | upstream_code | homestri_ur5e_rl/envs/assets/base_robot/scene.xml:404-408 |
| The README states that the repository is not actively maintained and is experimental | vendor_doc | README.md:27 |

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the environment
(`action.values` with seven elements between -1.0 and 1.0, no source, ref
`action_space of the fake backend .fake:FakeBaseRobot`), and `ticks` (1 to `max_ticks`, 10000 by default). The device
is simulated (R0), so no limit is `operator_required`.

Fidelity contract (`driver.py`, `fidelity = {...}`): engine `gymnasium:BaseRobot-v0`, level F0 for the checked fake
backend (kinematic, no MuJoCo dynamics), determinism `seeded` with `seed_control` `parameter`, timestep 80 ms
(frame_skip 40 at base_robot_env.py:37 times 0.002 s at scene.xml:6), `realtime_factor` 0, clock `lockstep`, reset
`full`, no snapshot and restore. The gaps say that the fake is not MuJoCo, that the controller, gripper and cable are
not modelled, that there is no wall-clock pacing, that the fake was not compared with upstream, and that no physical
UR5e was modelled or validated.

Sim backend inputs: `env_module = "homestri_ur5e_rl"` because the id is registered by the package import
(`homestri_ur5e_rl/__init__.py:1-6`), as the clone's own test imports it first
(`scripts/test_base_robot_env.py:1-2`). `driver.py` declares
`fidelity_by_backend = {"sim": {...}}` for the real MuJoCo environment: engine `mujoco 3.2.7` for the recorded
deployment (`sim.lock.json:32,49`; `setup.py:9` requires `mujoco` and states no version). Engine identity is
`MjModel.from_xml_path` and `mj_step` (`mujoco_env.py:384,405`). Level F1 (rigid-body dynamics with contacts; the
controller computes joint torques from the mass matrix and site Jacobian at
operational_space_controller.py:98-104, :144-150). Determinism `none`/`none`: `MujocoEnv.reset` passes the seed
to Gymnasium (`mujoco_env.py:145-155`) before the fixed `init_qpos`/`init_qvel` restore
(`base_robot_env.py:313-319`); the inspected physics reset and step do not use that generator
(`mujoco_env.py:391-400`; `base_robot_env.py:270-303`). One fresh-endpoint trajectory matched. The MHS Gymnasium
bridge includes the episode counter in the state hash (`MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1760, :2226`).
`timestep_ms` is 80, the control period: one tick is one control call that integrates `frame_skip` 40 physics
steps of 0.002 s (`scene.xml:6`, `base_robot_env.py:37`, `:275-296`, `mujoco_env.py:402-405`). There is no
`timing_by_backend` entry for sim. The stock family publishes no operating notes for an untimed backend, so
the sim gaps name both numbers. The physics steps inside a tick are not counted and the step output counts
control ticks, because the served scene enables warmstart and leaves numerical autoreset at MuJoCo's default
(`scene.xml:6-8`; MuJoCo 3.2.7 `src/engine/engine_io.c:161` sets `disableflags` to 0), and `mj_step` calls
`mj_checkPos`, `mj_checkVel` and `mj_checkAcc`, which call `mj_resetData` and set `data.time` to 0 on a bad
position, velocity or acceleration (`src/engine/engine_forward.c:52-98`, `:1069-1076`,
`src/engine/engine_io.c:1900`). The period is nominal because that engine can reset its own clock. The
control call does not end early: `base_robot_env.py:275-296` runs all `frame_skip` 40 iterations and each
`do_simulation` requests `n_frames=1`, `mujoco_env.py:402-405` passes that `n_frames` to `mj_step` as
`nstep`, and MuJoCo 3.2.7's Python binding loops through every `nstep` even if numerical autoreset rewinds
`data.time` (`python/mujoco/functions.cc:88-90`). `base_robot_env.py:301-303` returns both episode-end
flags false. A multi-tick request ends on success when the requested control calls finish. Registration
sets no episode step limit (`homestri_ur5e_rl/__init__.py:1-6`), and the untimed bridge stops further ticks
only once an episode has already ended (`MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3277`). The
fake backend keeps its 80 ms step.
`realtime_factor` 0, `lockstep`, full reset, no snapshot (no `get_state`, mujoco_env.py:394-400); gaps for the
unvalidated contacts/actuators/sensors/cable, the gripper `ctrlrange` 0..255 against the action space [-1, 1]
(scene.xml:404-408, base_robot_env.py:65, :294), the constant zero reward (base_robot_env.py:301-303), no pacing,
the cable included at `scene.xml:14` whose `wire.xml:56-63` constants have undisclosed measurement and calibration
provenance, the editable-install deployment, and that one eight-step trajectory matched while physical UR5e,
gripper and cable validation is unreported. Package inputs: `editable.txt` because the README installs
with `pip install -e .` (README.md:48-50) and a non-editable wheel from `find_packages()` (setup.py:6) omits the
`envs/mujoco` and `utils` modules and the assets that base_robot_env.py:11, :41-44 imports and loads;
`sim.lock.json` constrains `mujoco==3.2.7` and `numpy<2`; the controller calls
`mujoco.mj_fullM` (utils/mujoco_utils.py:33-36), but the pinned source states no version requirement. No
`requirements.txt`, `python.txt`,
`platform.txt`, `display.txt`, `writable-env.txt`, `lfs.txt`, `assets.json` or `run-env.json` entry: the environment
opens no window at construction (`MujocoRenderer.__init__` only stores its arguments, mujoco_rendering.py:610-627),
loads only clone files, and the declared dependencies are installed from setup.py:7-12.

On 2026-10-30 the original gate was fake-only and the sim backend was not run. The first simulator run was
recorded on 2026-11-28. On 2026-11-29 deepseek-v4.1-flash:1017 re-verified the sim fidelity values (9 kept,
8 corrected, 0 turned into gaps, 1 citation moved to the executing controller lines). An independent review
that day found 4 values unsupported, and grok-4.7 applied the first correction round, including
`timing_by_backend["sim"]` with `native_autoreset` false. The confirmation review of 2026-11-29 held this
package. The earlier review identified the unsupported `native_autoreset=False` declaration: the locked
MuJoCo 3.2.7 engine can reset its own clock during a control call, so that flag does not establish
physics-tick accounting. grok-4.7 applied the second round on 2026-11-29 by removing
`timing_by_backend["sim"]`. The package now declares the 80 ms control period, 40 physics steps of 2 ms.
The present `sim.lock.json` is the record of the simulator run made after those corrections. The question
of `timestep_ms` when a tick is a control call is filed as OpenMHS issue 30 and is not decided. The package
declares what recorded packages on main declare (F1, with the stated gap that contacts, friction, the
Robotiq 2F-85 actuator model and the flexible cable are not validated against a physical UR5e, gripper or
cable; the 80 ms control period, with the 2 ms physics step and the 40 steps named in the sim gaps), which
leaves FID-015's sentence "timestep_ms MUST name the physics timestep" unmet. The model grok-4.7 applied
this third round on 2026-11-29. The proposed MuJoCo 3.2.7 lines `engine_io.c:146`, `:1726`, `:1814-1816`
and `engine_forward.c:45-89`, `:975-981` do not state the option defaults, the clock reset, the reset
entry point or the numerical-check caller, so `engine_io.c:161`, `:1900` and `engine_forward.c:52-98`,
`:1069-1076` stay. The sim gaps no longer say that numerical autoreset ends a control call early. No
`_fill_model` override was present.

Safety: simulated R0 device. The e-stop is the runtime's software latch; after it no step or reset is accepted until
`mhs.safety.reset` clears the latch, and the state stays readable. No hardware backend exists.

Tags: homestri, ur5e, robotiq-2f85, mujoco, gymnasium, simulation, reinforcement-learning
