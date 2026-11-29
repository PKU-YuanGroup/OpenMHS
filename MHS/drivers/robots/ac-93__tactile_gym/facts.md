# Facts and tags for gh.ac-93/tactile_gym

Every fact cites `upstream_code` at commit `28417ebaf52ac325200c4fbd351cd13c6a466f7d`, a path from the clone root.
The same facts are written into `driver.py` (`facts = [...]`); the reference file is generated from the driver, not
from this page.

| fact | source | ref |
|---|---|---|
| Importing `tactile_gym.rl_envs` runs the module-level `register` call (line 1 imports it from `gym.envs.registration`, lines 3-6 register `edge_follow-v0`), so importing the module makes the id available to `gym.make` | upstream_code | `tactile_gym/rl_envs/__init__.py:1-6` |
| `edge_follow-v0` is registered with entry point `tactile_gym.rl_envs.exploration.edge_follow.edge_follow_env:EdgeFollowEnv` | upstream_code | `tactile_gym/rl_envs/__init__.py:3-6` |
| `EdgeFollowEnv` computes a simulation time step of 1/240 s, a control rate of 1/10 s and a velocity action repeat of `floor(control_rate / sim_time_step)` | upstream_code | `tactile_gym/rl_envs/exploration/edge_follow/edge_follow_env.py:32-37` |
| The `EdgeFollowEnv` constructor's default `max_steps` is 250 | upstream_code | `tactile_gym/rl_envs/exploration/edge_follow/edge_follow_env.py:25` |
| The termination distance to the goal is 0.01 m | upstream_code | `tactile_gym/rl_envs/exploration/edge_follow/edge_follow_env.py:67` |
| The `mg400` branch sets the TCP limits x -0.150 to +0.150, y -0.11 to +0.11, z -0.1 to +0.1, roll and pitch 0 to 0 and yaw -pi to +pi | upstream_code | `tactile_gym/rl_envs/exploration/edge_follow/edge_follow_env.py:71-79` |
| `min_action` and `max_action` are -0.25 and 0.25 | upstream_code | `tactile_gym/rl_envs/exploration/edge_follow/edge_follow_env.py:140` |
| The action space is a `Box` with `low=min_action`, `high=max_action` and shape `(act_dim,)` | upstream_code | `tactile_gym/rl_envs/exploration/edge_follow/edge_follow_env.py:168-174` |
| `get_act_dim` returns 2 when `movement_mode` is `xy` | upstream_code | `tactile_gym/rl_envs/exploration/edge_follow/edge_follow_env.py:478-480` |
| The oracle observation concatenates the TCP position, the TCP linear velocity, the goal position and the edge angle | upstream_code | `tactile_gym/rl_envs/exploration/edge_follow/edge_follow_env.py:454-475` |
| The dense reward is `-((1.0 * goal_dist) + (10.0 * edge_dist) + (1.0 * yaw_dist))` with `yaw_dist` 0 | upstream_code | `tactile_gym/rl_envs/exploration/edge_follow/edge_follow_env.py:440-451` |
| The edge angle is drawn uniformly from -pi to pi on every reset | upstream_code | `tactile_gym/rl_envs/exploration/edge_follow/edge_follow_env.py:237-240` |
| The edge length is 0.105 for `mg400`/`magician` and 0.175 for the other arms, and the edge height is 0.035 | upstream_code | `tactile_gym/rl_envs/exploration/edge_follow/edge_follow_env.py:208-216` |
| `reset` returns the starting observation | upstream_code | `tactile_gym/rl_envs/exploration/edge_follow/edge_follow_env.py:333-336` |
| The observation space for `observation_mode` `oracle` is a `Dict` with one `Box` from -inf to +inf whose shape is the oracle observation shape | upstream_code | `tactile_gym/rl_envs/base_tactile_env.py:76-91` |
| `step` returns `(observation, reward, done, {})`, the legacy Gym API four-tuple, not the Gymnasium five-tuple | upstream_code | `tactile_gym/rl_envs/base_tactile_env.py:166-185` |
| `seed` sets the environment RNG through `gym.utils.seeding.np_random` | upstream_code | `tactile_gym/rl_envs/base_tactile_env.py:61-64` |
| `close` disconnects PyBullet and destroys the OpenCV windows | upstream_code | `tactile_gym/rl_envs/base_tactile_env.py:69-74` |
| `BaseTactileEnv` imports `pybullet` and `pybullet_utils.bullet_client` | upstream_code | `tactile_gym/rl_envs/base_tactile_env.py:4-5` |
| With `show_gui` false, `BaseTactileEnv` connects a PyBullet `BulletClient` in `DIRECT` mode | upstream_code | `tactile_gym/rl_envs/base_tactile_env.py:50-59` |
| `load_environment` sets gravity to `(0, 0, -9.81)` and the PyBullet `fixedTimeStep` to `self._sim_time_step` | upstream_code | `tactile_gym/rl_envs/base_tactile_env.py:125-130` |
| `Robot.step_sim` calls `self._pb.stepSimulation` once per simulation step | upstream_code | `tactile_gym/robots/arms/robot.py:131-141` |
| `apply_action` repeats a velocity command for `velocity_action_repeat` calls to `step_sim` | upstream_code | `tactile_gym/robots/arms/robot.py:180-183` |
| `BaseTactileEnv` sets `reset_limit` to 1000 | upstream_code | `tactile_gym/rl_envs/base_tactile_env.py:33-35` |
| `reset` resets the task and the robot pose and returns the starting observation; when `reset_counter` reaches `reset_limit` it calls `full_reset`, which calls `resetSimulation` | upstream_code | `tactile_gym/rl_envs/exploration/edge_follow/edge_follow_env.py:311-343` |

## Limits

The driver declares no `Limit`. The only bound the bridge enforces is the environment's action space, which it
derives from the fake's `Box(-0.25, 0.25, shape=(2,))` (`action.values` with source `upstream_code` and the ref
`tactile_gym/rl_envs/exploration/edge_follow/edge_follow_env.py:140`). `ticks` is bounded by
`GymnasiumDriver.max_ticks` (10000 by default). The TCP limits at `edge_follow_env.py:71-79` are limits of the
simulated robot controller, not of this interface, so they are stated as a Fact and not as a Limit. The device is
simulated (R0), so no limit is `operator_required` and there is no operator overlay (`site-limits.example.json`).

## Risk

The device is `mode = "simulated"` and `risk = "R0"`. The package has no hardware backend and never touches a
robot. The R0 classification follows MHS/spec/04-safety.md section 2.1: isolated simulation stepping has no physical
effect, and that section says it corrects the earlier placement of simulation stepping among the R1 examples, which
this package had followed until 2026-11-28. The card's `safety.risk_floor` is R0. Because the driver is
simulated, no independent physical stop exists and none is claimed: an e-stop is the runtime's software latch, after
which no step or reset is accepted until `mhs.safety.reset` clears the latch, and the last state stays readable. The
e-stop is not a hardware safety function and nothing here was tested on hardware.

## Fidelity

The class-level `fidelity` is the **fake** backend's contract (the gate serves that backend): engine
`analytic:FakeEdgeFollowEnv (pure Python 2-D kinematic stand-in, no PyBullet)`, level F0 (kinematic, no dynamics),
determinism `seeded` with `seed_control` `parameter`, `timestep_ms` 100.0 (one control interval of 1/10 s; the fake
has no physics substeps), `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot/restore. Its gaps state
that the fake is a 2-D kinematic stand-in with no PyBullet dynamics, arm IK, contacts or tactile sensor, that its
`random.Random` stream differs from upstream's numpy generator (`base_tactile_env.py:61-64`,
`edge_follow_env.py:237-240`), and that only the oracle observation is modelled.

`fidelity_by_backend["sim"]` is the real upstream simulator's own complete contract: engine `pybullet`
(`base_tactile_env.py:4-5,50-56`; `robots/arms/robot.py:131-141`), level F1 (rigid-body dynamics with contacts:
gravity and the fixed timestep at `base_tactile_env.py:125-130`, the plane and table URDFs at `:131-139`, the arm
and tactile sensor URDFs at `robots/arms/robot.py:102-110`, and the edge URDF at
`edge_follow_env.py:218-229`), determinism `none` with `seed_control` `parameter` (`base_tactile_env.py:61-64`;
`edge_follow_env.py:237-240,311`): the seed controls the edge-angle draw, but the pinned source does not set a
deterministic-overlap or single-thread PyBullet option (the only `setPhysicsEngineParameter` call is
`base_tactile_env.py:128-130`; searched `base_tactile_env.py`, `edge_follow_env.py` and
`robots/arms/robot.py`) and the bridge state hash counts the episode and tick, so identical state hashes from the
same seed are not established; `timestep_ms` 1000/240 (about 4.1667 ms), the PyBullet `fixedTimeStep` set from
`edge_follow_env.py:33` at
`base_tactile_env.py:128-130`, while one bridge tick is one `EdgeFollowEnv.step` at the 1/10 s control rate,
implemented as 24 PyBullet physics steps of 1/240 s (`edge_follow_env.py:32-37`;
`robots/arms/robot.py:180-183`); `realtime_factor` 0 and clock `lockstep` (the step loop calls `stepSimulation`
without sleeping: `robots/arms/robot.py:131-141,180-183`; the source states no realtime factor or clock mode); reset
`partial` (`edge_follow_env.py:311-336`, because it calls `resetSimulation` only every `reset_limit` 1000 resets
(`base_tactile_env.py:33-35`, `edge_follow_env.py:316-343`)), so the PyBullet simulation clock and caches persist
across episodes; and no snapshot/restore (no `get_state`/`set_state` pair;
`base_tactile_env.py:61-74,166-185`). Its gaps state that contact and friction parameters and the tactile sensor
were not validated, that the arm uses fixed-gain PyBullet motors (`robots/arms/mg400/mg400.py:26-28`) and beyond
those motors there is no actuator or noise dynamics, that the served `oracle` observation omits the tactile and
camera images, that no deterministic replay is established, that the declared timestep is the 1000/240 ms physics
step while one bridge tick is the 100 ms control period, and that the upstream source states no wall-clock step
duration. `sim.lock.json` records the orchestrator's 2026-11-28 run of this backend; the package's own gate still
checks only the fake.

## Deployment configuration

`env_kwargs` passes `env_modes`: the class's own `env_modes_default` at `edge_follow_env.py:13-20` (`xy`,
`TCP_velocity_control`, `fixed_height`, `oracle`, `dense`, `mg400`) plus `tactile_sensor_name: tactip`, which the
constructor reads at `edge_follow_env.py:59` but the default dict omits; the demo sets that key at
`examples/demo_edge_env.py:23`. This is deployment configuration, not a Fact and not a bound. The fake implements the
`xy` action dimension (2) and the oracle observation space of this configuration.

`env_module = "tactile_gym.rl_envs"` names the module whose import runs the module-level registration at
`tactile_gym/rl_envs/__init__.py:1-6`; the bridge imports it only when it builds the environment itself with
`gym.make`, never for the package's `fake` backend entry, so the fake backend is unchanged.

## Install pins

The registration is written against the legacy `gym` package, not Gymnasium: `tactile_gym/rl_envs/__init__.py:1`
imports `gym.envs.registration`, `tactile_gym/rl_envs/base_tactile_env.py:2` imports `gym`, `:61-64` calls
`gym.utils.seeding.np_random` and expects its `(np_random, seed)` return, and `:166-185` returns the legacy
`(observation, reward, done, info)` four-tuple. `requirements.txt:7` allows `stable_baselines3>=1.0`, but the sim
path never imports it: `stable_baselines3` appears only in `tactile_gym/sb3_helpers/train_agent.py:7`, while the
registration (`tactile_gym/rl_envs/__init__.py:1-6`) and the environment
(`tactile_gym/rl_envs/base_tactile_env.py:2,61-64,166-185`) use legacy `gym` directly. The constraints pin
`stable-baselines3==1.2.0` (inside the declared range; its metadata requires `gym>=0.17` with no upper bound, so it
pulls legacy `gym` and lets the next pin choose the version) and `gym==0.23.1` (the legacy release whose sdist builds
under the gate's setuptools; 1.8.0 instead pins `gym==0.21.0` exactly). `gym==0.21.0` cannot be installed here: its
sdist declares the invalid extra `opencv-python>=3.` and the gate's setuptools refuses it (last install log).
`gym==0.23.1` still returns the `(np_random, seed)` pair (`base_tactile_env.py:61-64`) and the four-tuple step
(`:166-185`), and its sdist builds under the gate's setuptools (the same run's chemistrygym install log builds it).
`requirements.txt:1` and `:5` leave numpy and OpenCV unpinned; the constraints keep numpy on 1.x and OpenCV at
4.11.0.86, the 4.x release whose wheel accepts numpy 1.x (4.12 and later require numpy 2), matching the 2023-01-24
commit. Each dependency constraint has a `# why:` citation explaining the pin.

## Other entry symbols

The card lists five environment classes. This package implements the first, `EdgeFollowEnv` (`edge_follow-v0`); the
other four are not implemented (one device per package, as the playbook says):

| symbol | class file:line |
|---|---|
| `SurfaceFollowAutoEnv` (`surface_follow-v0`) | `tactile_gym/rl_envs/exploration/surface_follow/surface_follow_auto/surface_follow_auto_env.py:15` |
| `SurfaceFollowGoalEnv` (`surface_follow-v1`) | `tactile_gym/rl_envs/exploration/surface_follow/surface_follow_goal/surface_follow_goal_env.py:15` |
| `ObjectRollEnv` (`object_roll-v0`) | `tactile_gym/rl_envs/nonprehensile_manipulation/object_roll/object_roll_env.py:23` |
| `ObjectPushEnv` (`object_push-v0`) | `tactile_gym/rl_envs/nonprehensile_manipulation/object_push/object_push_env.py:25` |

The observation modes `tactile`, `visual`, `visuotactile` and their `*_and_feature` variants
(`base_tactile_env.py:76-113`) would carry camera images and tactile arrays. They are not modelled by the fake: the
deployed configuration is `observation_mode: oracle`, and the fake serves only the 10-value oracle vector. The
tactile, visual and `extended_feature` arrays are NOT COVERED by this package.

## Tags

`tactile`, `edge-follow`, `pybullet`, `robot-arm`, `exploration`, `reinforcement-learning`, `simulation`, `gymnasium`
