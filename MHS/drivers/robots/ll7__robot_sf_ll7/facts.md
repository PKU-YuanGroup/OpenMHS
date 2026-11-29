# Facts and tags for gh.ll7/robot_sf_ll7

Every fact cites its source at commit `53721be3248600e08641a9816d094b605e3c93e4`. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| Robot SF registers the single-robot environment under the env id "robot" with RobotEnv as its class, and calls it the primary supported training/evaluation environment | upstream_code | robot_sf/gym_env/env_registry.py:165-174 |
| register_env stores the catalog entry on the module-level _REGISTRY and does not call gymnasium.register | upstream_code | robot_sf/gym_env/env_registry.py:94-116 |
| The catalog names make_robot_env as the factory for the env id robot | upstream_code | robot_sf/gym_env/env_registry.py:169 |
| make_robot_env defaults debug to false | upstream_code | robot_sf/gym_env/environment_factory.py:529 |
| create_robot_env selects RobotEnv when image observations are off and returns that instance | upstream_code | robot_sf/gym_env/environment_factory.py:262-268 |
| make_robot_env builds the environment with EnvironmentFactory.create_robot_env and returns that instance | upstream_code | robot_sf/gym_env/environment_factory.py:672-688 |
| BaseEnv constructs a SimulationView only when debug or record_video is set | upstream_code | robot_sf/gym_env/base_env.py:249-250 |
| RobotEnv is the Gymnasium environment facade and the public environment API for simulation episodes | upstream_code | robot_sf/gym_env/robot_env.py:526-531 |
| The default DifferentialDriveSettings sets max_linear_speed 2.0, max_angular_speed 1.0, max_linear_accel 1.0 and max_angular_accel 1.0 | upstream_code | robot_sf/robot/differential_drive.py:29-44 |
| The linear speed is clipped to min_linear_speed, which is 0.0 when allow_backwards is false | upstream_code | robot_sf/robot/differential_drive.py:103-108 |
| The action space is a Box over commanded linear and angular accelerations, with low [-max_linear_decel, -max_angular_accel] and high [max_linear_accel, max_angular_accel] | upstream_code | robot_sf/robot/differential_drive.py:335-343 |
| The robot observation space is a Box with low [min_linear_speed, -max_angular_speed] and high [max_linear_speed, max_angular_speed]: the linear and angular speed | upstream_code | robot_sf/robot/differential_drive.py:315-323 |
| Commanded accelerations are clipped to the acceleration bounds, integrated over the timestep, and the resulting speeds are clipped to min_linear_speed..max_linear_speed and -max_angular_speed..max_angular_speed | upstream_code | robot_sf/robot/differential_drive.py:181-193 |
| The default simulation timestep is time_per_step_in_secs 0.1 s and the default simulation duration is sim_time_in_secs 200.0 s | upstream_code | robot_sf/sim/sim_config.py:257-261 |
| max_sim_steps is the ceiling of sim_time_limit divided by the timestep | upstream_code | robot_sf/robot/robot_state.py:63-68 |
| A simulation step increments the timestep, adds the timestep to the elapsed time and sets is_timeout at max_sim_steps | upstream_code | robot_sf/robot/robot_state.py:120-130 |
| is_terminal is true when the route is complete, the time limit expired or the robot collided with a pedestrian, obstacle or robot | upstream_code | robot_sf/robot/robot_state.py:70-82 |
| RobotEnv.step returns (observation, reward, terminated, truncated, info) and always reports truncated False | upstream_code | robot_sf/gym_env/robot_env.py:1264-1270 |
| RobotEnv.reset applies the seed through global_reset_seed and _apply_reset_seed and forwards seed and options to gymnasium Env.reset | upstream_code | robot_sf/gym_env/robot_env.py:1272-1284 |
| The environment action space is the robot factory's action space, and its observation space is fused_sensor_space of the robot observation, a target sensor and a LiDAR sensor | upstream_code | robot_sf/gym_env/env_util.py:363-378 |
| The default LiDAR scanner has max_scan_dist 10.0 and num_rays 272 | upstream_code | robot_sf/sensor/range_sensor.py:146-148 |
| The fused observation space is a Dict of drive_state and rays Box members | upstream_code | robot_sf/sensor/sensor_fusion.py:71-89 |
| RobotEnv.step calls simulator.step_once and then state.step | upstream_code | robot_sf/gym_env/robot_env.py:1161-1164 |
| oracle_force_trace_enabled defaults to false | upstream_code | robot_sf/sim/sim_config.py:277 |
| When the oracle force trace is off, Simulator.step_once calls pysf_sim.compute_forces | upstream_code | robot_sf/sim/simulator.py:2068-2070 |
| robot_sf imports pysocialforce.Simulator as PySFSimulator | upstream_code | robot_sf/sim/simulator.py:33 |
| The pedestrian simulator is constructed as PySFSimulator | upstream_code | robot_sf/sim/simulator.py:618-632 |
| pysocialforce.Simulator.compute_forces sums the registered forces | upstream_code | fast-pysf/pysocialforce/simulator.py:308-314 |
| make_forces registers DesiredForce, SocialForce and ObstacleForce, and adds the group forces when enable_group is set | upstream_code | fast-pysf/pysocialforce/simulator.py:90-111 |
| SocialForce.__call__ calls the social_force function decorated with @njit(fastmath=True) | upstream_code | fast-pysf/pysocialforce/forces.py:227-247 |
| A missing obstacle-force law resolves to DEFAULT_OBSTACLE_FORCE_LAW | upstream_code | fast-pysf/pysocialforce/config.py:201-202 |
| DEFAULT_OBSTACLE_FORCE_LAW is legacy_shifted_gradient_v1 | upstream_code | fast-pysf/pysocialforce/config.py:132-139 |
| ObstacleForce.__call__ returns before a kernel when there are no obstacles; the legacy law calls all_obstacle_forces | upstream_code | fast-pysf/pysocialforce/forces.py:445-466 |
| all_obstacle_forces is decorated with @njit(fastmath=True, nogil=True) | upstream_code | fast-pysf/pysocialforce/forces.py:545-546 |
| PedRobotForceConfig.is_active defaults to true | upstream_code | robot_sf/ped_npc/ped_robot_force.py:21-24 |
| PedRobotForce.__call__ calls ped_robot_force, which is decorated with @numba.njit(fastmath=True) | upstream_code | robot_sf/ped_npc/ped_robot_force.py:59-82 |
| make_robot_env defaults peds_have_obstacle_forces to true | upstream_code | robot_sf/gym_env/environment_factory.py:520-524 |
| _make_ped_forces keeps ObstacleForce unless peds_have_obstacle_forces is false, and appends PedRobotForce when prf_config.is_active | upstream_code | robot_sf/sim/simulator.py:283-312 |
| The default pedestrian model is social_force_default | upstream_code | robot_sf/sim/sim_config.py:294 |
| For a non-HSFM pedestrian model, _step_pedestrians calls pysf_sim.peds.step | upstream_code | robot_sf/sim/simulator.py:1534-1548 |
| PedState.step advances pedestrians by one integration step | upstream_code | fast-pysf/pysocialforce/scene.py:371-384 |
| SceneConfig defaults enable_group to true and integration_scheme to semi_implicit_euler | upstream_code | fast-pysf/pysocialforce/config.py:409-415 |
| RobotState.reset sets the collision flags false and returns sensors.next_obs | upstream_code | robot_sf/robot/robot_state.py:106-114 |
| RobotState.step sets the collision flags from the occupancy collision properties and returns sensors.next_obs | upstream_code | robot_sf/robot/robot_state.py:127-133 |
| The occupancy module documents Numba-jitted circle helpers and says it is not an occupancy grid | upstream_code | robot_sf/nav/occupancy.py:1-12 |
| is_obstacle_collision calls circle_collides_any_lines, and is_pedestrian_collision calls _circle_collides_any_points when pedestrian coordinates are an ndarray | upstream_code | robot_sf/nav/occupancy.py:301-341 |
| get_obstacle_lines returns an ndarray of obstacle segments | upstream_code | robot_sf/sim/simulator.py:2093-2100 |
| use_occupancy_grid defaults to false | upstream_code | robot_sf/gym_env/env_config.py:80 |
| _build_occupancy_grid returns None unless use_occupancy_grid and grid_config are both set | upstream_code | robot_sf/gym_env/robot_env.py:731-750 |
| RobotEnv.step updates the occupancy grid only when occupancy_grid is not None | upstream_code | robot_sf/gym_env/robot_env.py:1172-1173 |
| The default LiDAR scan_noise is [0.005, 0.002] | upstream_code | robot_sf/sensor/range_sensor.py:149 |
| range_postprocessing draws np.random.random and says scan_noise [0.0, 0.0] is what a caller passes for deterministic output | upstream_code | robot_sf/sensor/range_sensor.py:656-680 |
| raycast is decorated with @numba.njit(nogil=True) | upstream_code | robot_sf/sensor/range_sensor.py:567-568 |
| global_reset_seed restores the process random and numpy state after the reset and names scan_noise [0.0, 0.0] for a deterministic step checker | upstream_code | robot_sf/gym_env/env_util.py:63-84 |
| _apply_reset_seed rebuilds the crowd from the episode seed | upstream_code | robot_sf/gym_env/robot_env.py:695-705 |
| DifferentialDriveMotion.move updates pose from wheel-speed odometry of the integrated acceleration | upstream_code | robot_sf/robot/differential_drive.py:140-156 |
| BaseEnv.close releases the simulation view and closes the Gymnasium environment | upstream_code | robot_sf/gym_env/base_env.py:90-101 |
| first_step_sec measures the cold first step after reset | upstream_code | docs/performance_notes.md:90-93 |
| The performance notes name FastPysf compilation, JIT overhead on first use, as a known bottleneck | upstream_code | docs/performance_notes.md:281-286 |

## Limits

The driver declares no `Limit`. The action envelope is the action space, which `GymnasiumDriver` derives from the
backend environment at load time: the fake's action space is a `Box` over two commanded accelerations, in the same
order and with the same bounds as `DifferentialDriveSettings`. The four settings defaults in the table are
configuration defaults, not a device bound: a deployment may configure different acceleration, speed and
reverse-driving settings, and the published envelope then comes from that configured environment's action space. No
catalogue class or safety limit is narrowed by this package, and the device is simulated (R0), so no limit is
`operator_required`. `max_duration_ms` on `cap.world.step.v1` is the binding's execution budget, described under
Step duration. It is not a `Limit` and not a duration the simulator states.

## Fidelity contract

`fidelity` in `driver.py` is the fake backend: engine `robot_sf:RobotEnv-kinematic`, level `F0`, determinism
`seeded` with `seed_control` `parameter`, timestep 100 ms (`time_per_step_in_secs` 0.1 s,
`robot_sf/sim/sim_config.py:260`), `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore.
The fake gaps say what that placeholder leaves out: no pedestrians, obstacles, contacts or collisions, a reduced
observation (8 constant rays instead of the default 272), a simple unicycle Euler integration instead of
wheel-speed odometry, no reward model, no wall-clock pacing and no rendering, recording or telemetry. The fake was
never compared with the upstream environment. Its level is F0 because that stand-in has no dynamics.

`fidelity_by_backend["sim"]` is the real simulator's own contract. Each value is cited at the pinned commit:

| field | value | why |
|---|---|---|
| engine | `pysocialforce.Simulator` | class at `fast-pysf/pysocialforce/simulator.py:276`, imported at `robot_sf/sim/simulator.py:33`, constructed at `:618`, `compute_forces` at `fast-pysf/pysocialforce/simulator.py:308-314`, called from `step_once` at `robot_sf/sim/simulator.py:2070` |
| fidelity_level | `F1` | pedestrians are integrated under the registered social forces (`robot_sf/sim/simulator.py:2070` and `:1548`). Contact and the robot actuator are gaps, not claims. F0 would say this deployment has no dynamics |
| determinism | `statistical`, `seed_control` `parameter` | default `scan_noise` is `[0.005, 0.002]` (`robot_sf/sensor/range_sensor.py:149`) and `range_postprocessing` draws `np.random.random` (`:656-680`). `global_reset_seed` restores the process RNG after reset (`robot_sf/gym_env/env_util.py:63-84`). `_apply_reset_seed` rebuilds the crowd (`robot_sf/gym_env/robot_env.py:695-705`). That seed does not repeat a later scan |
| timestep_ms | `100` | `time_per_step_in_secs` 0.1 s, `robot_sf/sim/sim_config.py:260` |
| realtime_factor | `0` | `make_robot_env` defaults `debug` false (`environment_factory.py:529`); `BaseEnv` builds a `SimulationView` only when `debug` or `record_video` is set (`base_env.py:249-250`); `step_once` does not sleep (`simulator.py:2034-2091`) |
| clock | `lockstep` | simulated time advances from `RobotEnv.step` |
| reset | `full` | `RobotEnv.reset` calls `simulator.reset_state` and `state.reset` (`robot_env.py:1272-1293`) |
| snapshot_restore | `false` | the served lifecycle is `step`, `reset` and `close` (`robot_env.py:1127`, `:1272`, `base_env.py:90`) |

The sim gaps state the non-claims: geometric collision flags rather than an impulse solver, a kinematic robot, disk
social-force integration rather than a rigid multibody engine, the raster occupancy grid left off
(`env_config.py:80`), default LiDAR noise, no wall-clock pacing, and no snapshot. Both contracts say that
`max_duration_ms` 600000 is the binding's execution budget and not a duration of either backend.

## Step duration

`cap.world.step.v1` is long-running and not cancellable, with `max_duration_ms` 600000. That value is the binding's
execution budget (CORE-100, `MHS/spec/core.md`). It is not a duration the simulator states, and it is not the
caller's response deadline: CORE-103 caps `deadline_ms` at `hello.limits.max_command_deadline_ms` (600000), which
bounds only the wait for a response. When the execution budget passes, the server records `unknown` while the
native call continues (SAFE-017, `MHS/spec/04-safety.md`). This synchronous Gymnasium bridge cannot interrupt that
call.

`RobotEnv.step` calls `simulator.step_once` and then `state.step` (`robot_sf/gym_env/robot_env.py:1162` and
`:1164`). `oracle_force_trace_enabled` defaults to false (`robot_sf/sim/sim_config.py:277`), so `step_once` calls
`pysf_sim.compute_forces` (`robot_sf/sim/simulator.py:2070`). `compute_forces` sums the registered forces
(`fast-pysf/pysocialforce/simulator.py:308-314`). `make_forces` always registers `SocialForce`
(`fast-pysf/pysocialforce/simulator.py:100-105`), and `SocialForce.__call__` calls `@njit(fastmath=True)
social_force` (`fast-pysf/pysocialforce/forces.py:227-247`). `make_robot_env` defaults
`peds_have_obstacle_forces` to true (`environment_factory.py:524`), and `PedRobotForceConfig.is_active` defaults
to true (`robot_sf/ped_npc/ped_robot_force.py:24`), so `_make_ped_forces` keeps `ObstacleForce` and appends
`PedRobotForce` (`robot_sf/sim/simulator.py:285-312`). `PedRobotForce.__call__` calls `@numba.njit(fastmath=True)
ped_robot_force` (`ped_robot_force.py:67` and `:82`). A missing obstacle-force law resolves to
`legacy_shifted_gradient_v1` (`fast-pysf/pysocialforce/config.py:139` and `:201-202`); when obstacles are present,
that law calls `@njit all_obstacle_forces` (`forces.py:456-466` and `:545`). None of these decorators pass
`cache=True`. The default pedestrian model is `social_force_default` (`sim_config.py:294`), so
`_step_pedestrians` then calls `pysf_sim.peds.step` (`simulator.py:1548`, `scene.py:371`).

`RobotState.step` then reads the continuous-occupancy collision properties (`robot_state.py:127-129`). Those call
the Numba circle helpers (`occupancy.py:1-12` and `:301-341`). `get_obstacle_lines` returns an ndarray
(`simulator.py:2093-2100`). `RobotState.reset` sets the same flags false and returns `next_obs` without reading
those properties (`robot_state.py:106-114`). `reset_state` (`simulator.py:1848`) does not call `compute_forces`.

The raster occupancy grid is not on this path. `use_occupancy_grid` defaults to false (`env_config.py:80`),
`_build_occupancy_grid` returns None unless that flag and `grid_config` are both set (`robot_env.py:740-750`), and
`RobotEnv.step` updates a grid only when `occupancy_grid` is not None (`robot_env.py:1172-1173`). `raycast` is
also `@numba.njit` (`range_sensor.py:567`), and both `RobotState.reset` and `RobotState.step` return
`sensors.next_obs` (`robot_state.py:114` and `:133`), so that kernel is not unique to the first step.

`docs/performance_notes.md:90-93` measures `first_step_sec` as the cold first step after reset.
`docs/performance_notes.md:286` names FastPysf compilation, JIT overhead on first use. The source states no
wall-clock duration. Seen on the real simulator on 2026-11-28 in the container of `sim.lock.json` (linux/arm64,
2 cores): reset 0.04 s, the first step 4.13 s, then 0.23 s, 0.01 s and 0.01 s. With the class bound of 5000 ms
that first step can end `unknown`. These numbers are one run on one machine, not a bound.

## Safety

Simulated R0 device. The e-stop is the runtime's software latch (a simulator has no native stop to engage); after it
no step or reset is accepted until `mhs.safety.reset` clears the latch, and the world state stays readable. No
hardware backend, stop path or operator bound is claimed.

Tags: social-navigation, robot, pedestrian, gymnasium, simulation
