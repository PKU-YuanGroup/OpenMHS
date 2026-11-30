# Facts and tags for gh.isri-aist/robomanipbaselines

Every fact cites its source at commit `8535948420f8f9bc979fdb31ed049d1c82b906b2`: `upstream_code` is a code, XML
model or comment line of the clone.  The same facts are written into `driver.py` (`facts = [...]`); the reference file
is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| MujocoUR5eCableEnv is registered as robo_manip_baselines/MujocoUR5eCableEnv-v0 with entry point robo_manip_baselines.envs.mujoco:MujocoUR5eCableEnv | upstream_code | robo_manip_baselines/envs/__init__.py:5-8 |
| The package imports robo_manip_baselines.envs at package import, so importing the package runs the registrations | upstream_code | robo_manip_baselines/__init__.py:1-2 |
| The documented common installation is pip install -e . | vendor_doc | doc/install.md:8 |
| setup() passes only the distribution name and the version loaded from version.py, with no package data | upstream_code | setup.py:11-14 |
| The setuptools packages.find table includes only robo_manip_baselines and its Python subpackages | upstream_code | pyproject.toml:129-130 |
| The class subclasses MujocoUR5eEnvBase and passes the scene env_ur5e_cable.xml and the init qpos [pi, -pi/2, -0.75*pi, -0.25*pi, pi/2, pi/2] followed by eight zeros | upstream_code | robo_manip_baselines/envs/mujoco/ur5e/MujocoUR5eCableEnv.py:9-32 |
| The scene is loaded relative to the class module file as ../../assets/mujoco/envs/ur5e/env_ur5e_cable.xml | upstream_code | robo_manip_baselines/envs/mujoco/ur5e/MujocoUR5eCableEnv.py:16-19 |
| MujocoEnvBase subclasses gymnasium.envs.mujoco:MujocoEnv and calls it with the model path, frame_skip 8, the observation space, 640x480 rendering and the default camera config | upstream_code | robo_manip_baselines/envs/mujoco/MujocoEnvBase.py:11-38 |
| setup_camera creates one OffScreenViewer of width 640 and height 480 for every camera in the model | upstream_code | robo_manip_baselines/envs/mujoco/MujocoEnvBase.py:52-65 |
| _get_info renders each camera's rgb_array and depth_array into info['rgb_images'] and info['depth_images'] on every step | upstream_code | robo_manip_baselines/envs/mujoco/MujocoEnvBase.py:103-126 |
| The scene declares the front, left and right fixed cameras | upstream_code | robo_manip_baselines/envs/assets/mujoco/envs/ur5e/env_ur5e_cable.xml:17-19 |
| The UR5e body model declares the hand camera | upstream_code | robo_manip_baselines/envs/assets/mujoco/robots/ur5e/ur5e_integrated_body.xml:162 |
| The scene sets the MuJoCo timestep to 0.004 s | upstream_code | robo_manip_baselines/envs/assets/mujoco/envs/ur5e/env_ur5e_common.xml:3 |
| MujocoEnvBase sets sim_timestep to 0.004 s and frame_skip to 8, so one environment step advances 0.032 s | upstream_code | robo_manip_baselines/envs/mujoco/MujocoEnvBase.py:12-13 |
| The observation space is a Dict of three Box spaces: joint_pos (7), joint_vel (7) and wrench (6), each unbounded (-inf, inf) | upstream_code | robo_manip_baselines/envs/mujoco/ur5e/MujocoUR5eEnvBase.py:25-31 |
| The observation concatenates six arm joint positions and velocities with one normalized gripper value (rad2deg of the mean gripper qpos, divided by 45 and multiplied by 255), a three-axis force and a three-axis torque | upstream_code | robo_manip_baselines/envs/mujoco/ur5e/MujocoUR5eEnvBase.py:84-125 |
| step runs do_simulation(action, frame_skip) and returns (observation, reward, terminated=False, truncated=False, info); a TimeLimit wrapper would be the only truncation | upstream_code | robo_manip_baselines/envs/mujoco/MujocoEnvBase.py:82-97 |
| reset_model restores init_qpos and init_qvel and returns the observation, so the environment reset has a fixed start pose and does not draw a random one | upstream_code | robo_manip_baselines/envs/mujoco/MujocoEnvBase.py:163-165 |
| MujocoEnvBase sets world_random_scale to None | upstream_code | robo_manip_baselines/envs/mujoco/MujocoEnvBase.py:42 |
| modify_world adds np.random uniform noise only when world_random_scale is set | upstream_code | robo_manip_baselines/envs/mujoco/ur5e/MujocoUR5eCableEnv.py:107-118 |
| The cable reward is 1 when the position of every cable_B* body is at or below the first pole's geom centre plus 1 cm, the cable_end body meets both the x and the y threshold, and a cable segment crosses the line between the two poles with the required orientation; otherwise it is 0 | upstream_code | robo_manip_baselines/envs/mujoco/ur5e/MujocoUR5eCableEnv.py:48-105 |
| The UR5e model defines six arm joint actuators and one gripper tendon actuator | upstream_code | robo_manip_baselines/envs/assets/mujoco/robots/ur5e/ur5e_integrated_specific_config.xml:4-14 |
| The arm actuator ctrlrange is -6.2831 to 6.2831 and the limited elbow ctrlrange is -3.1415 to 3.1415 | upstream_code | robo_manip_baselines/envs/assets/mujoco/robots/ur5e/ur5e_integrated_shared_config.xml:6-11 |
| The gripper actuator ctrlrange is 0 to 255 | upstream_code | robo_manip_baselines/envs/assets/mujoco/robots/ur5e/ur5e_integrated_specific_config.xml:13 |
| The scene includes the UR5e shared and specific configurations and the cable configuration | upstream_code | robo_manip_baselines/envs/assets/mujoco/envs/ur5e/env_ur5e_cable.xml:9-12 |
| The upstream pins gymnasium 1.0.0 and mujoco 3.1.6 | upstream_code | pyproject.toml:33-34 |

Limits: the driver declares none.  The bridge derives the step action bounds from the action space of the backend
that is selected: the fake's own space (`fake.py:91-94`), which reproduces the seven actuator `ctrlrange` values
above, and on sim the space Gymnasium 1.0.0 builds from the MJCF actuator ranges
(`ur5e_integrated_shared_config.xml:6-11`, `ur5e_integrated_specific_config.xml:4-14`); `cap.world.seed.v1` and the
reset seed have the catalogue's integer schema bounds.  The device is simulated (R0), so no limit is `operator_required`.

Sim path (`driver.py`): `backends["sim"]` is `_build_sim_env`, which imports `robo_manip_baselines.envs.mujoco`,
constructs the registered `MujocoUR5eCableEnv` (`robo_manip_baselines/envs/__init__.py:5-8`) and returns
`_InfoEnvelopeEnv` around it.  `robo_manip_baselines/__init__.py:1-2` imports `envs` at package import, so the
registration runs as a user of the package would run it.  The install is editable because `doc/install.md:8` documents
`pip install -e .`, `setup.py:11-14` declares no package data and `pyproject.toml:129-130` finds only Python packages;
a non-editable wheel omits `robo_manip_baselines/envs/assets`, while the constructor loads
`../../assets/mujoco/envs/ur5e/env_ur5e_cable.xml` relative to its own module file
(`MujocoUR5eCableEnv.py:16-19`).  The gate mounts the pinned tree read-only at `/src`; the environment does not write
into it.

`_InfoEnvelopeEnv` delegates `action_space`, `observation_space`, `reset`, `step` and `close` to the upstream object
(before the upstream `close` it removes the `None` placeholder that `setup_camera` leaves in the renderer's viewer
table, `MujocoEnvBase.py:67-69`, on which Gymnasium's close fails) and changes only the representation of the large
arrays in `info`: each one is a lossless zlib-compressed base64
envelope with its dtype, shape and raw C-order bytes.  The upstream arrays are the per-camera rgb and depth renders
(`MujocoEnvBase.py:103-126`); their pixel values are unchanged, and no observation, reward, action, space or physics
value is touched.  The compression only makes the state document the bridge hashes smaller; it is reversible and
the same samples are carried.

Fidelity contract (`driver.py`, `fidelity = {...}`): engine `mujoco:robo_manip_baselines/MujocoUR5eCableEnv-v0`,
level F0 (the fake is kinematic: no contacts, cable, actuator or sensor model), determinism `seeded` with
`seed_control` `parameter`, timestep 32 ms (`sim_timestep` 0.004 s x `frame_skip` 8), `realtime_factor` 0, clock
`lockstep`, reset `full`, no snapshot and restore.  The gaps say what is not modelled, including NOT COVERED: the
four 640x480 camera RGB/depth images in the upstream info dictionary.  The served cable scene has no tactile plugin
sensor and emits no tactile intensity map (`ur5e_integrated_specific_config.xml:17-20`,
`MujocoEnvBase.py:73-80,128-155`).

The real simulator's contract (`fidelity_by_backend["sim"]`): engine MuJoCo 3.1.6 (`pyproject.toml:33-34`), level
F1 (rigid-body dynamics with contacts, `env_ur5e_common.xml:3`, `env_ur5e_cable.xml:37-64`; not validated against a
physical arm or cable), determinism `seeded` with `seed_control` `parameter` (the seed reaches Gymnasium's reset, the
reset restores the fixed `init_qpos`/`init_qvel`, `MujocoEnvBase.py:163-165`, the served paths draw no random
number, and the `np.random` branch of `modify_world` is off because `world_random_scale` is None,
`MujocoEnvBase.py:42`), timestep 32 ms, `realtime_factor` 0, clock `lockstep`, reset `full`, no protocol snapshot or
restore.  Its gaps name the unvalidated contact/actuator/cable model, the zlib-compressed base64 info envelopes of
the four 640x480 camera images and the lack of wall-clock pacing.

The open question of OpenMHS issue 30 that applies is the one about the control period (FID-015): one protocol tick
is one environment control call of 32 ms, composed of eight 4 ms MuJoCo physics steps (`MujocoEnvBase.py:12-13`,
`env_ur5e_common.xml:3`), and `timestep_ms` names the control period.  The question about a model without contact
resolution does not apply: the scene resolves contacts.

Safety: simulated R0 device.  The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state
stays readable.

Tags: ur5e, cable, manipulation, mujoco, reinforcement-learning, simulation, gymnasium
