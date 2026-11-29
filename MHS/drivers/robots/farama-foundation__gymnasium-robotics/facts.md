# Facts and tags for gh.farama-foundation/gymnasium-robotics

Every fact cites its source at commit `b8da02a89191daf8f004e7f7510ff655f7a90100`; all of them are
`upstream_code` lines of the clone. The same facts are written into `driver.py` (`facts = [...]`); the
reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| Importing `gymnasium_robotics` runs `register_robotics_envs()` at module scope, which registers `FetchSlide-v4` with `gymnasium.register` | upstream_code | gymnasium_robotics/__init__.py:1264 |
| FetchSlide-v4 is registered with entry point `gymnasium_robotics.envs.fetch.slide:MujocoFetchSlideEnv` and `max_episode_steps=50` | upstream_code | gymnasium_robotics/__init__.py:33-38 |
| The action space is `Box(-1.0, 1.0, (4,), float32)`: the Cartesian displacement dx, dy, dz of the end effector and a gripper command | upstream_code | gymnasium_robotics/envs/fetch/slide.py:53 |
| The action vector has four entries, created with `n_actions=4` | upstream_code | gymnasium_robotics/envs/fetch/fetch_env.py:69 |
| The position control is scaled by 0.05 before it is applied to the simulation | upstream_code | gymnasium_robotics/envs/fetch/fetch_env.py:92 |
| A control step applies the same action for 20 simulator substeps of 0.002 s, a control frequency of 25 Hz (a 40 ms control step) | upstream_code | gymnasium_robotics/envs/fetch/slide.py:49 |
| On reset the gripper starts at global (x,y,z) = [1, 0.75, 0.41] m and the robot base is fixed at [0.405, 0.48, 0] | upstream_code | gymnasium_robotics/envs/fetch/slide.py:132 |
| The puck has a fixed height z = 0.42 m; its initial x,y offset from the gripper is drawn uniformly from [-0.1, 0.1] m until the 2D Euclidean distance is greater than 0.1 m | upstream_code | gymnasium_robotics/envs/fetch/slide.py:134 |
| The target is drawn by adding an offset uniformly in [-0.3, 0.3] m to the initial gripper x,y and its height is 0.42 m | upstream_code | gymnasium_robotics/envs/fetch/slide.py:137 |
| The constructor sets `target_offset` [0.4, 0, 0], `target_range` 0.3, `obj_range` 0.1 and `distance_threshold` 0.05 | upstream_code | gymnasium_robotics/envs/fetch/slide.py:181-184 |
| The sparse reward is -1 until the puck is within 0.05 m of the target and 0 then; the dense reward is the negative Euclidean distance | upstream_code | gymnasium_robotics/envs/fetch/slide.py:115-117 |
| The episode is truncated at `max_episode_steps` (50 by default) and never terminated: the task is continuing | upstream_code | gymnasium_robotics/envs/fetch/slide.py:142-143 |
| The observation array is 25 values of the gripper and puck state | upstream_code | gymnasium_robotics/envs/fetch/slide.py:67 |
| The desired goal and the achieved goal are each a 3-dimensional array (3,) of the puck position | upstream_code | gymnasium_robotics/envs/fetch/slide.py:97-105 |
| The gripper is locked in a closed configuration because the puck does not need to be grasped | upstream_code | gymnasium_robotics/envs/fetch/slide.py:47 |
| The observation space is a Dict of `desired_goal`, `achieved_goal` and `observation` Boxes whose shapes are copied from the reset observation | upstream_code | gymnasium_robotics/envs/robot_env.py:88-98 |

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the environment
(`Box(-1.0, 1.0, (4,), float32)`: `action.values` per element from -1 to 1, with the source `upstream_code` and the ref
`gymnasium_robotics/envs/robot_env.py:87`), and `ticks` (1 to `max_ticks`, 10000 by default). The device is simulated
(R0), so no limit is `operator_required`.

Configuration: `env_id = "FetchSlide-v4"` is the pre-registered environment and `env_kwargs` is empty because the
registration supplies `reward_type="sparse"` (`gymnasium_robotics/__init__.py:22-38`). `env_module = "gymnasium_robotics"`
is imported by the bridge before `gymnasium.make(env_id)` on the sim backend, because the module body calls
`register_robotics_envs()` at `gymnasium_robotics/__init__.py:1264` and that function registers `FetchSlide-v4` at
`:33-38`. The fake backend is built directly from `.fake:FakeFetchSlideEnv` (`driver.py:backends`) and ignores
`env_module`.

Fidelity contracts (`driver.py`): the class-level `fidelity` is the FAKE backend's contract and the sim backend has
its own entry in `fidelity_by_backend`. The fake is `analytic:FakeFetchSlideEnv`, a pure Python kinematic stand-in
that never calls `mujoco.mj_step` (`gymnasium_robotics/envs/robot_env.py:341`), so its level is F0; its step is one
40 ms control period copied from `gymnasium_robotics/envs/fetch/slide.py:49`, determinism is `seeded` with
`seed_control` `parameter` through Python's `random.Random`, `realtime_factor` 0, clock `lockstep`, reset `full`, no
snapshot and restore, and its gaps say that dynamics are absent and that it was not compared with the upstream
environment. The sim backend is `engine` MuJoCo (`gymnasium_robotics/envs/robot_env.py:293-294` loads it and `:341`
steps it; the model is `gymnasium_robotics/envs/assets/fetch/slide.xml`, with its path at
`gymnasium_robotics/envs/fetch/slide.py:9`), level F1 (rigid-body contacts for the floor,
table and puck and the table and puck friction, `gymnasium_robotics/envs/assets/fetch/slide.xml:11`, `:19` and `:24`),
determinism `seeded`
with `seed_control` `parameter` through `reset(seed)` -> `BaseRobotEnv.reset` (`robot_env.py:177`) ->
`GoalEnv.reset` (`core.py:31`) -> Gymnasium `Env.reset`, which seeds `np_random`; the object
(`fetch_env.py:389-391`) and target (`fetch_env.py:155-159`) are drawn from it, and the served step path
(`robot_env.py:114-152`, `fetch_env.py:295-360`) makes no random draw. `cap.world.seed.v1` stores the seed for the
next reset (`MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436`, `:1796-1802`); the MHS state hash also includes the
bridge's episode counter (`MHS/sdk/src/mhs/bridge/gymnasium.py:1391-1397`), so a second reset on the same endpoint
changes the hash even when the native trajectory repeats, and a fresh endpoint with the same seed and actions is
the replayable case. `timestep_ms` 2.0 is the model's physics timestep (`slide.xml:4`) with a 40 ms control period
(20 substeps, `slide.py:178` and `:49`, `robot_env.py:338` and `:341`), `realtime_factor` 0, clock `lockstep`, reset
`full` (`fetch_env.py:375-402` resets `mjData` and restores the initial time/qpos/qvel; `robot_env.py:181` resamples
the goal), and no snapshot and restore (no `checkpoint_by_backend`; the environment defines `step`, `reset` and
`close`, not `get_state`/`set_state`; `MHS/sdk/src/mhs/bridge/gymnasium.py:996-997`, `:1013`). Its gaps say that
contacts are rigid-body only with no soft-body, adhesion or contact-deformation model, that the model defines no
actuators and no `<sensor>` elements and no noise model (so F2 is not claimed) and that the gripper is blocked closed
(`slide.py:177`), that the physics parameters are those of the FetchSlide model with no physical comparison (so no
F3 validation is claimed), that there is no wall-clock pacing, that snapshot/restore is not offered, and that the
pinned source does not state MuJoCo's contact solve is bit-reproducible (no replay comparison of the sim backend was
run).

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state
stays readable.

Tags: fetch, fetch-slide, mujoco, robotics, reinforcement-learning, simulation, gymnasium
