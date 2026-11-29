# Facts and tags for gh.farama-foundation/highwayenv

Every fact cites its source at commit `2a268f348f10f4d1ac83f96bc8a53d2fa50dd3b0` (`upstream_code`: a line of the
clone). The same facts are written into `driver.py` (`facts = [...]`); the reference file is generated from the
driver, not from this page.

| fact | source | ref |
|---|---|---|
| highway-v0 registers highway_env.envs.highway_env:HighwayEnv | upstream_code | highway_env/__init__.py:46-49 |
| Importing highway_env runs _register_highway_envs() at module scope, so the ids exist in gymnasium's registry only after that import | upstream_code | highway_env/__init__.py:193 |
| The package FAQ says a gymnasium NameNotFound means HighwayEnv was not imported yet, and that importing it registers the environments | vendor_doc | docs/faq.md:8-17 |
| The action space is DiscreteMetaAction with five meta-actions: 0 LANE_LEFT, 1 IDLE, 2 LANE_RIGHT, 3 FASTER and 4 SLOWER | upstream_code | highway_env/envs/common/action.py:204 |
| The action space is Discrete(len(actions)), five when both lateral and longitudinal actions are enabled | upstream_code | highway_env/envs/common/action.py:252-253 |
| The Kinematics observation has the features presence, x, y, vx and vy and observes five vehicles by default | upstream_code | highway_env/envs/common/observation.py:166-172 |
| The Kinematics observation space is Box(-inf, inf, shape=(vehicles_count, len(features))), a (5, 5) array in the default configuration | upstream_code | highway_env/envs/common/observation.py:207-213 |
| The default configuration has 4 lanes, 50 vehicles, 1 controlled vehicle and an episode duration of 40 s | upstream_code | highway_env/envs/highway_env.py:35-39 |
| The simulation runs at 15 Hz and the policy at 1 Hz | upstream_code | highway_env/envs/common/abstract.py:114-115 |
| Each policy step adds 1 / policy_frequency to the simulated time | upstream_code | highway_env/envs/common/abstract.py:276 |
| One policy step runs int(simulation_frequency // policy_frequency) = 15 substeps of 1 / simulation_frequency = 1/15 s each | upstream_code | highway_env/envs/common/abstract.py:289-309 |
| Vehicle.step integrates a modified bicycle model with a first-order steering response over dt | upstream_code | highway_env/vehicle/kinematics.py:132-155 |
| IDMVehicle.act applies the MOBIL lane-change policy and the IDM longitudinal acceleration | upstream_code | highway_env/vehicle/behavior.py:93-137 |
| Collisions are geometric: handle_collisions sets crashed and an impact offset when vehicle rectangles intersect; no contact forces are integrated | upstream_code | highway_env/vehicle/objects.py:95-123 |
| real_time_rendering defaults to False | upstream_code | highway_env/envs/common/abstract.py:125 |
| An open pygame viewer throttles with clock.tick(simulation_frequency) when real_time_rendering is true | upstream_code | highway_env/envs/common/graphics.py:174-178 |
| The episode terminates when the ego vehicle has crashed, or when offroad_terminal is set and the vehicle is off the road | upstream_code | highway_env/envs/highway_env.py:141-147 |
| The episode is truncated when the simulated time reaches the configured duration | upstream_code | highway_env/envs/highway_env.py:149-151 |
| The reward weights are collision_reward -1, right_lane_reward 0.1 and high_speed_reward 0.4, with reward_speed_range [20, 30] and normalize_reward set | upstream_code | highway_env/envs/highway_env.py:42-49 |
| With normalize_reward the weighted reward is mapped from [collision_reward, high_speed_reward + right_lane_reward] to [0, 1] and multiplied by the on-road term | upstream_code | highway_env/envs/highway_env.py:110-120 |
| Vehicles of the default configuration are created at 25 m/s | upstream_code | highway_env/envs/highway_env.py:81-86 |
| The straight road network is built with speed_limit 30 m/s | upstream_code | highway_env/envs/highway_env.py:61-64 |
| The environment resets itself in AbstractEnv.__init__ | upstream_code | highway_env/envs/common/abstract.py:91 |
| reset(seed, options) forwards the seed to gym.Env.reset and rebuilds the spaces and the scene | upstream_code | highway_env/envs/common/abstract.py:234-249 |
| highway-fast-v0 is the same environment with simulation_frequency 5, 3 lanes, 20 vehicles and a duration of 30 s | upstream_code | highway_env/envs/highway_env.py:162-175 |
| The repository registers exit-v0 and exit-v1 (ExitEnv and ConnectedLaneExitEnv) before highway-v0 | upstream_code | highway_env/__init__.py:36-43 |
| The repository registers intersection-v0, intersection-v1 and intersection-v2 around IntersectionEnv | upstream_code | highway_env/__init__.py:55-67 |

## The contract and the fidelity

The bridge derives the contract from the environment's spaces, so the driver declares no parameter and no limit of
its own: `cap.world.step.v1` takes `{ticks, action}` with `action.index` bounded by the five meta-actions (0 to 4,
`highway_env/envs/common/action.py:204` and `:252-253`, the span cited by `action_space_ref`), `cap.world.reset.v1`
takes `{seed, options}` and `cap.world.seed.v1` takes `{seed}`. The task card's other entry symbols are
`ExitEnv`/`ConnectedLaneExitEnv` (`exit-v0`/`exit-v1`), `HighwayEnvFast` (`highway-fast-v0`) and `IntersectionEnv`
(`intersection-v0`); this package implements `HighwayEnv` (`highway-v0`), the base environment.

The package publishes two fidelity contracts. The class-level `fidelity` is the FAKE backend's contract (the gate
serves it): engine `analytic:FakeHighwayEnv`, level `F0`, seeded by Python's `random.Random`, one tick per policy step
of 1 s, realtime_factor 0, clock lockstep, full reset and no snapshot/restore; its `gaps` name the road network, the
clone's bicycle and IDM/MOBIL models, the (5, 5) observation array (the fake returns 25 flat numbers), rendering and
the reward values it leaves out. `fidelity_by_backend["sim"]` is the REAL simulator's contract: engine
`highway_env:Vehicle.step` (the clone's own modified bicycle kinematics, IDM/MOBIL behaviour and geometric collision
checks, not an external physics engine; `highway_env/vehicle/kinematics.py:132-155`,
`highway_env/vehicle/behavior.py:93-137`, `highway_env/vehicle/objects.py:95-123`), level `F0`, determinism `none`
with seed control by parameter from `reset(seed)` seeding gymnasium's `np_random`
(`highway_env/envs/common/abstract.py:234`; `highway_env/envs/highway_env.py:61-65`; the draws are at
`highway_env/vehicle/kinematics.py:76-104` and `highway_env/vehicle/behavior.py:66-69`), `timestep_ms`
1000/15 = 66.666... ms (the 1/15 s simulation substep; one `cap.world.step.v1` tick is one policy step of 1 s = 15
substeps, `abstract.py:276` and `:289-309`), `realtime_factor` 0 (no sleep; only an open pygame viewer is throttled,
`abstract.py:125` and `envs/common/graphics.py:174-178`), clock `lockstep`, full reset (`abstract.py:234-251`;
`highway_env.py:55-57`) and no snapshot/restore (the clone defines no `get_state`/`set_state`). Its `gaps` say the
simulator has no rigid-body or contact physics, no actuator/sensor/noise model and no physical-device comparison, and
that no determinism is claimed (the clone states no determinism guarantee): the reset also samples `info["action"]`
from the action space's unseeded generator
(`abstract.py:248`; `action.py:252-253`), and the served bridge's state hash includes an episode counter that increments
on every reset (`MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397`, `:1862`), so successive resets of one endpoint with the
same seed do not produce identical state hashes. The clone states no real-time pacing factor either.

The `sim` path imports `env_module = "highway_env"` before `gymnasium.make("highway-v0")`: importing the package runs
`_register_highway_envs()` (`highway_env/__init__.py:193`), which registers the id at `:46-49`, and the package
FAQ says exactly this import is what avoids the `NameNotFound` error (`docs/faq.md:8-17`). The sim backend needs the
upstream package and its declared dependencies; `sim.lock.json` records the orchestrator's run.

Installation: `pip install .` installs the
dependencies declared at `pyproject.toml:29-37` (gymnasium, farama-notifications, numpy, pygame-ce, matplotlib,
pandas and noise). The sim environment uses `gymnasium==1.3.0` and `pygame-ce==2.5.7`, matching the versions in
the clone's `uv.lock:881-883` and `:2440-2446` at the pinned commit.

Tags: highway, autonomous-driving, traffic-simulation, reinforcement-learning, simulation, gymnasium
