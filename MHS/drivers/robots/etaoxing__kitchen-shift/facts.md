# Facts and tags for gh.etaoxing/kitchen-shift

Every fact cites its source at commit `6d0928000d4843df43791d3efd9e58af72c3acac`. The same facts are written into
`driver.py` (`facts = [...]`); `reference.json` and `REFERENCE.md` are generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| Kitchen_v0 is a gym.Env subclass described as a kitchen manipulation environment in MuJoCo | upstream_code | kitchen_shift/kitchen_v0.py:37-38 |
| The environment imports dm_control, mujoco, gym and numpy | upstream_code | kitchen_shift/kitchen_v0.py:15-24 |
| The robot has 9 degrees of freedom and the object state has 21 | upstream_code | kitchen_shift/kitchen_v0.py:63-64 |
| The default control mode is 'absvel' | upstream_code | kitchen_shift/kitchen_v0.py:42 |
| In the absvel control mode the action dimension is 9 | upstream_code | kitchen_shift/kitchen_v0.py:107-108 |
| The action space is gym.spaces.Box(-1.0, 1.0, shape=(action_dim,)) | upstream_code | kitchen_shift/kitchen_v0.py:129 |
| act_mid is zeros(action_dim) and act_amp is 2.0 * ones(action_dim) | upstream_code | kitchen_shift/kitchen_v0.py:130-131 |
| The action is clipped to [-1, 1] and then mapped to act_mid + a * act_amp | upstream_code | kitchen_shift/kitchen_v0.py:222-225 |
| The observation dict has the keys robot_qp, robot_qv, obj_qp and obj_qv | upstream_code | kitchen_shift/kitchen_v0.py:178-183 |
| The observation arrays are cast to float32 | upstream_code | kitchen_shift/kitchen_v0.py:189-191 |
| The observation space is a Dict of Box spaces bounded by -inf and inf, shaped by the observation dict | upstream_code | kitchen_shift/kitchen_v0.py:133-137 |
| step returns the observation dict, reward 0.0, done False and an empty info dict | upstream_code | kitchen_shift/kitchen_v0.py:215-220 |
| reset restores the simulator and returns the observation; objects_done_set selects elements whose goal pose is restored | upstream_code | kitchen_shift/kitchen_v0.py:293-305 |
| seed(seed) creates the environment's numpy random generator and returns [seed] | upstream_code | kitchen_shift/kitchen_v0.py:361-363 |
| The MuJoCo model timestep is 0.002 s | upstream_code | kitchen_shift/assets/kitchen.xml:16 |
| The default frame_skip is 40 | upstream_code | kitchen_shift/kitchen_v0.py:44 |
| kitchen-v0 is registered as a gym environment with max_episode_steps=280 | upstream_code | kitchen_shift/__init__.py:6-10 |
| Importing kitchen_shift runs the register(...) call for kitchen-v0 before it imports worldgen | upstream_code | kitchen_shift/__init__.py:1-26 |
| The constructor derives its assets directory from __file__ and takes no model path argument | upstream_code | kitchen_shift/kitchen_v0.py:40-49 |
| The constructor reads assets/kitchen.xml next to kitchen_v0.py | upstream_code | kitchen_shift/kitchen_v0.py:72-74 |
| load_sim writes a temporary MJCF into that assets directory and loads it with dm_control | upstream_code | kitchen_shift/kitchen_v0.py:139-143 |
| reset restores the simulator, then reset_model restores init_qpos/init_qvel and integrates 10 physics steps | upstream_code | kitchen_shift/kitchen_v0.py:293-318 |
| The constructor creates a DMRenderer for the default camera 6 | upstream_code | kitchen_shift/kitchen_v0.py:147-151 |
| The upstream requirements name dm-control, gym, lxml, matplotlib, numpy, opencv-python and tqdm | upstream_code | requirements.txt:1-7 |

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the environment
(`Box(-1, 1, shape=(9,))`: `action.values` from -1 to 1 for all nine elements, source `upstream_code`, ref
`kitchen_shift/kitchen_v0.py:129`), and `ticks` (1 to `max_ticks`, 10000 by default). The device is simulated (R0),
so no limit is `operator_required` and there is no site overlay.

Fidelity contract (`driver.py`): the class-level `fidelity` describes the fake: engine `mujoco:kitchen-v0`, level
F0 (the fake is not MuJoCo), determinism `seeded` with `seed_control` `parameter`, timestep 80 ms (the default
`frame_skip` of 40 at the model's 0.002 s timestep, `kitchen_v0.py:44` and `assets/kitchen.xml:16`),
`realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore. Its gaps say what is not modelled: the
MuJoCo physics, the robot controller and observation noise, the object goal poses, rendering, worldgen, and any
comparison with the upstream simulator.

`fidelity_by_backend["sim"]` describes the real environment: engine `mujoco:kitchen-v0`, level F1 (MuJoCo
rigid-body dynamics with explicit position actuators, floor contact geometry and calibrated joint and object
observation perturbations, and no physical Franka validation record), determinism `seeded` with `seed_control`
`parameter` (`seed` reseeds gym's numpy generator, `kitchen_v0.py:361-363`; reset restores init_qpos/init_qvel and
integrates ten physics steps, `:293-318` and `adept_envs/franka_robot.py:263-282`; observations are drawn from that
generator, `kitchen_v0.py:173-176` and `adept_envs/franka_robot.py:150-188`), physics timestep 2 ms
(`assets/kitchen.xml:16`) with decimation 40 (`kitchen_v0.py:44`, `adept_envs/franka_robot.py:242-248`), an 80 ms
control period, `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore.
`timing_by_backend["sim"]` counts those physics ticks (`model.opt.timestep`, `data.time`, `reset_clock` `restart`,
at most 10 reset ticks). Its gaps name the explicit actuators, the floor plane and the observation perturbations,
the 40-tick control call, the always-zero reward and the 280-step limit recorded as terminated
(`kitchen_v0.py:215-220`, `kitchen_shift/__init__.py:6-10`), the 10 settling steps of reset, the unbound rendering,
the single registered task and the lack of wall-clock pacing (`kitchen_v0.py:200-205`,
`adept_envs/franka_robot.py:242-260`).

Sim path (`driver.py`): `env_module = "kitchen_shift"` names the module whose import runs the module-level
`register(...)` call for `kitchen-v0` (`kitchen_shift/__init__.py:1-12`), so `GymnasiumDriver.open_native` can call
`gym.make("kitchen-v0")`; the legacy `gym` package is the registry holder. The clone is installed editable
(`README.md:12-13`): `setup.py:6` packages only the top-level `kitchen_shift` and `setup.py:3-8` declares no
package data, while `kitchen_shift/__init__.py:26` imports `kitchen_shift.mujoco.worldgen`,
`kitchen_shift/kitchen_v0.py:27-29` imports `kitchen_shift.adept_envs`, and the constructor opens
`kitchen_shift/assets/kitchen.xml` beside itself (`:72-74`) and `adept_envs/franka_config.xml` (`:95-96`). The
constructor also writes a temporary MJCF into that same assets directory (`kitchen_v0.py:139-143`, with
`self.model_dir` at `:72`), so `writable-env.txt` makes this run's own `/src` export writable for the gate. The
fake backend never imports `env_module` and is unchanged.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state
stays readable.

Tags: kitchen, manipulation, mujoco, franka, reinforcement-learning, simulation, gym
