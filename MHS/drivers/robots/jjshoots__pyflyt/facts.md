# Facts and tags for gh.jjshoots/pyflyt

Every fact cites the upstream clone at commit `9095d41f6fc5f07fe711346b747b4f7fd475b424`. The same facts are
written into `driver.py` (`facts = [...]`); `reference.json` is generated from the driver, not from this page. The
Fidelity section below also cites upstream lines for the two contracts; those citations are comments in `driver.py`
and are not entries in the facts table.

| fact | source | ref |
|---|---|---|
| PyFlyt/QuadX-Hover-v4 is registered with entry point PyFlyt.gym_envs.quadx_envs.quadx_hover_env:QuadXHoverEnv | upstream_code | PyFlyt/gym_envs/__init__.py:8-11 |
| The PyFlyt.gym_envs module body calls register for PyFlyt/QuadX-Hover-v4 when the module is imported, so the id exists only after that import | upstream_code | PyFlyt/gym_envs/__init__.py:3-11 |
| The hover action is [vp, vq, vr, T]: angular velocity setpoints and thrust | upstream_code | PyFlyt/gym_envs/quadx_envs/quadx_hover_env.py:15 |
| The flight-mode-0 action space is a four-element Box with low [-pi, -pi, -pi, 0.0] and high [pi, pi, pi, 0.8] | upstream_code | PyFlyt/gym_envs/quadx_envs/quadx_base_env.py:80-103 |
| The quaternion attitude space has 13 elements and the combined observation space has 13 + 4 + 4 = 21 elements | upstream_code | PyFlyt/gym_envs/quadx_envs/quadx_base_env.py:62-115 |
| The hover observation concatenates body angular velocity (3), quaternion orientation (4), body linear velocity (3), ground linear position (3), the previous action (4) and the auxiliary state | upstream_code | PyFlyt/gym_envs/quadx_envs/quadx_hover_env.py:96-115 |
| The Aviary state is body angular velocity, ground angular position, body linear velocity and ground linear position | upstream_code | PyFlyt/core/aviary.py:335-351 |
| The QuadX auxiliary state is the throttle of each motor | upstream_code | PyFlyt/core/drones/quadx.py:536 |
| Motors.get_states returns the throttle level of each motor | upstream_code | PyFlyt/core/abstractions/motors.py:97-104 |
| The hover environment defaults to flight_mode 0, flight_dome_size 3.0, max_duration_seconds 10.0, quaternion angle_representation and agent_hz 40 | upstream_code | PyFlyt/gym_envs/quadx_envs/quadx_hover_env.py:30-40 |
| max_steps is int(agent_hz * max_duration_seconds) and env_step_ratio is int(120 / agent_hz) | upstream_code | PyFlyt/gym_envs/quadx_envs/quadx_base_env.py:117-123 |
| The episode truncates when step_count exceeds max_steps | upstream_code | PyFlyt/gym_envs/quadx_envs/quadx_base_env.py:255-259 |
| The episode terminates with reward -100.0 when the drone touches the floor or leaves the flight dome | upstream_code | PyFlyt/gym_envs/quadx_envs/quadx_base_env.py:261-271 |
| Each step starts with reward -0.1; the dense hover reward adds 1.0 and subtracts the distance to [0, 0, 1], the roll-pitch angle and 0.01 times the square of the yaw rate | upstream_code | PyFlyt/gym_envs/quadx_envs/quadx_hover_env.py:117-138 |
| The base step sets reward to -0.1 before running the controllers | upstream_code | PyFlyt/gym_envs/quadx_envs/quadx_base_env.py:283-300 |
| reset passes the seed to gymnasium.Env.reset and stabilises the Aviary for 10 steps | upstream_code | PyFlyt/gym_envs/quadx_envs/quadx_base_env.py:152-216 |
| Aviary physics_hz defaults to 240 and physics_period is 1/physics_hz | upstream_code | PyFlyt/core/aviary.py:156-164 |
| Aviary.step advances updates_per_step = physics_hz / min(control_hz) physics steps | upstream_code | PyFlyt/core/aviary.py:287-290 |
| The QuadX control loop defaults to control_hz 120 | upstream_code | PyFlyt/core/drones/quadx.py:22-28 |
| The observation space is a Box with -inf/inf bounds and dtype float64 | upstream_code | PyFlyt/gym_envs/quadx_envs/quadx_base_env.py:73-115 |

## Limits

The driver declares no `Limit` of its own. The action bounds are derived by the Gymnasium bridge from the fake
environment's action space (a `Box` with low `[-pi, -pi, -pi, 0.0]` and high `[pi, pi, pi, 0.8]`); the bridge gives
that bound no source and the ref `action_space of the fake backend .fake:FakeQuadXHoverEnv`. The `ticks` range (1
to 10000) is the bridge's step bound, not a device limit. This is a simulated R0 package and there is no
operator-required bound.

## Fidelity

`driver.py` declares two contracts with `fidelity_by_backend`. The class-level `fidelity` is the FAKE backend's
contract. `fake.py` is a pure Python kinematic stand-in that integrates positions and attitudes directly
(`fake.py:122-175`) and never calls PyFlyt or PyBullet, so its level is F0, its engine is
`analytic:FakeQuadXHoverEnv (pure Python kinematic stand-in; PyFlyt and PyBullet not called)`, its timestep is 25 ms
(copied from the upstream step defaults), determinism is `seeded` with `seed_control` `parameter` (the fake records
the seed but uses no RNG), `realtime_factor` 0, `clock` `lockstep`, `reset` `full` and no snapshot/restore. Its gaps
name the absence of dynamics, contacts, motor and sensor models, the upstream random stream and stabilisation, and
that it was never compared with PyFlyt.

`fidelity_by_backend["sim"]` is the REAL simulator's complete contract; every value cites the pinned source line
(and the SDK bridge where the state hash is bridge-owned):

- engine `pybullet:PyFlyt.Aviary(QuadX)`: `Aviary` inherits `bullet_client.BulletClient`
  (`PyFlyt/core/aviary.py:47`) and a step advances PyBullet with `stepSimulation` (`PyFlyt/core/aviary.py:516`).
- level F1: PyBullet rigid-body dynamics with gravity and floor contacts (`PyFlyt/core/aviary.py:516`, `:522-525`;
  `PyFlyt/gym_envs/quadx_envs/quadx_base_env.py:261-271`). The first-order motor model and motor noise drawn from the
  reset-seeded generator (`PyFlyt/core/abstractions/motors.py:130-138`) are modelled, but there is no sensor model and
  the camera is built only when `use_camera` is true (`PyFlyt/core/drones/quadx.py:200-212`;
  `PyFlyt/gym_envs/quadx_envs/quadx_base_env.py:182-186`), so F2 is not claimed. Contact parameters are PyBullet
  defaults because the clone sets none (the cf2x URDF has collision geometry at
  `PyFlyt/models/vehicles/cf2x/cf2x.urdf:31-36` without surface parameters), and the motor model has no voltage,
  current or propeller-efficiency dynamics; those are the F1 contact/actuator gaps.
- determinism `none`, `seed_control` `parameter`: `reset(seed)` calls `gymnasium.Env.reset(seed=seed)`
  (`PyFlyt/gym_envs/quadx_envs/quadx_base_env.py:159`) and passes the resulting `np_random` generator to `Aviary`
  (`quadx_base_env.py:189-197`); `Aviary` keeps a supplied generator (`PyFlyt/core/aviary.py:107-117`) and the motor
  noise draws from it (`motors.py:133-138`). The reset signature accepts a seed
  (`quadx_base_env.py:137-139`; `PyFlyt/gym_envs/quadx_envs/quadx_hover_env.py:70-83`) and `cap.world.seed.v1`
  stores a seed for the next reset, so `seed_control` is parameter. The kind is `none`: no determinism guarantee is
  claimed, because the clone never
  calls `setPhysicsEngineParameter` (searched `PyFlyt/core` and `PyFlyt/gym_envs`), so PyBullet's
  deterministic-overlap and solver options are unset; the Gymnasium bridge state hash includes the episode and tick
  counters (`MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1395` and `:1862`), and no same-seed trajectory was run or
  compared. The clone states no bit-identical replay guarantee.
- timestep `1000 / 240` ms (about 4.1667 ms): `Aviary` defaults to `physics_hz` 240
  (`PyFlyt/core/aviary.py:79`) and sets `physics_period = 1 / physics_hz` (`aviary.py:161-164`); the upstream
  documentation states PyFlyt steps physics at 240 Hz, the default for a PyBullet environment
  (`docs/_sources/documentation/core/aviary.md.txt:153`). The hover defaults set `agent_hz` 40
  (`quadx_hover_env.py:30-40`), so `env_step_ratio = int(120 / agent_hz) = 3` (`quadx_base_env.py:122-123`);
  `Aviary.step` runs `updates_per_step = int(physics_hz / min(control_hz)) = 240 / 120 = 2` physics steps
  (`PyFlyt/core/aviary.py:287-290`, `:510-516`; `PyFlyt/core/drones/quadx.py:27-28`). One environment step (one
  bridge tick) is `3 * 2 / 240 s = 25 ms`; the 25 ms control period is not the timestep (FID-015).
- `realtime_factor` 0 and `clock` `lockstep`: `Aviary.step` sleeps only in its render branch
  (`aviary.py:482-490`) and the served `render_mode` defaults to `None` (`quadx_hover_env.py:38`); only step and
  reset advance the simulation (`quadx_base_env.py:273-305`; `quadx_hover_env.py:70-83`).
- `reset` `full`: `begin_reset` disconnects the previous `Aviary`, clears the episode counters and constructs a new
  `Aviary` (`quadx_base_env.py:159-197`), then `end_reset` runs ten settling steps (`quadx_base_env.py:202-216`).
- `snapshot_restore` false: the served methods are reset, step and close (`quadx_hover_env.py:70-83`;
  `quadx_base_env.py:131-135` and `:273`) and the environment exposes no `get_state`/`set_state`.
- gaps: F1 contact/actuator fidelity (no contact parameters in the clone, a first-order motor only), no sensor model
  and no camera by default (`quadx_hover_env.py:96-115` is the simulator's ground-truth state, not a sensor), the
  served `begin_reset` passes no `wind_type` so `Aviary`'s default `None` means no wind field
  (`quadx_base_env.py:189-197`; `aviary.py:265-269`), no wall-clock pacing, no determinism claim (the seed path is
  not a whole-path replay guarantee; the bridge hash includes the episode and tick and PyBullet's deterministic-overlap
  option is unset), no stated wall-clock step or reset duration, no physical device compared (so F3 is not claimed),
  and the fake backend is a separate F0 kinematic stand-in that was not compared with this simulator.

## Safety

This is a simulated R0 device. The e-stop is the runtime's software latch: after it no step or reset is accepted
until `mhs.safety.reset` clears the latch, and the environment state stays readable. There is no physical stop path
and no hardware backend.

## Tags

pyflyt, quadx, uav, quadrotor, hover, gymnasium, simulation
