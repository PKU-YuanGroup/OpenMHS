# Facts and tags for gh.hewlettpackard/sustain-cluster

Every fact cites its source at commit `3f6ea95cb835b89ba50b0ef76d66d14b8037643e`: `vendor_doc` (a text file of the
clone such as README.md) or `upstream_code` (`path/in/clone.py:LINE`). The same facts are written into `driver.py`
(`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| TaskSchedulingEnv subclasses gymnasium.Env: it is the Gymnasium interface of the benchmark | upstream_code | envs/task_scheduling_env.py:18 |
| The number of datacenters is read from the cluster manager (self.num_dcs = len(...)) | upstream_code | envs/task_scheduling_env.py:51 |
| One simulation step advances the clock by 15 minutes (pd.Timedelta(minutes=15)) | upstream_code | envs/task_scheduling_env.py:37 |
| In single-action mode with deferral disabled, the action space is Discrete(num_dcs) | upstream_code | envs/task_scheduling_env.py:90-92 |
| With deferral disabled, an agent action 0..N-1 is shifted by one and assigned to datacenter 1..N | upstream_code | envs/task_scheduling_env.py:280-282 |
| The aggregated observation dimension is 4 time features + 5 aggregated task features + 5 features per datacenter | upstream_code | envs/task_scheduling_env.py:81-86 |
| The time features are the sine and cosine of the day of year and of the hour of day | upstream_code | envs/task_scheduling_env.py:188-195 |
| The per-task features are origin datacenter id, cores, GPUs, duration and minutes to the SLA deadline | upstream_code | envs/task_scheduling_env.py:209-220 |
| The datacenter features are available/total cores, GPUs and memory, carbon intensity/1000 and price/100 | upstream_code | envs/task_scheduling_env.py:197-207 |
| reset(seed) increments the episode count, seeds Python's random generator and the cluster manager, and returns (observation, info) | upstream_code | envs/task_scheduling_env.py:226-252 |
| step returns (observation, reward, terminated, truncated, info) after advancing the clock and loading the next tasks | upstream_code | envs/task_scheduling_env.py:370-386 |
| An episode is done and truncated when current_time reaches end_time | upstream_code | envs/task_scheduling_env.py:375-376 |
| The reward is 0.0 when the environment is constructed without a reward function | upstream_code | envs/task_scheduling_env.py:360-362 |
| The shipped simulation config enables single_action_mode and disable_defer_action | upstream_code | configs/env/sim_config.yaml:16-17 |
| The README documents a Gymnasium-compatible environment interface for RL agents | vendor_doc | README.md:124 |
| The README documents the simulation timestep as 15 minutes | vendor_doc | README.md:194 |
| The constructor takes a cluster manager, a start and end time, a reward function and an optional sim_config | upstream_code | envs/task_scheduling_env.py:28-30 |
| train_SAC_agent.make_env is the upstream factory: it loads the shipped YAML, builds the cluster manager and the composite reward, and passes the simulation section as sim_config | upstream_code | train_SAC_agent.py:63-95 |
| The shipped workload path is the pickle named in the simulation config | upstream_code | configs/env/sim_config.yaml:9 |
| When that path already exists, the cluster manager loads it with pandas.read_pickle and does not extract the zip | upstream_code | simulation/cluster_manager.py:358-362 |
| The README says the pickle is distributed inside the sibling zip in the same directory, and the loader extracts that zip only when the pickle path is absent | vendor_doc | README.md:846-848 |
| The transmission-cost matrix is opened from data/network_cost relative to the working directory | upstream_code | utils/transmission_cost_loader.py:16-20 |
| DC_Config stores dc_config_file as an absolute path, so a relative config is resolved from the working directory at construction | upstream_code | utils/dc_config_reader.py:20 |

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the environment
(`Discrete(num_dcs)`: `action.index` from 0 to `num_dcs - 1`, with no source and the ref
`action_space of the fake backend .fake:FakeTaskSchedulingEnv`) plus the bridge's `ticks` 1 to 10000. The device is
simulated (R0), so no limit is `operator_required`. The fake's five datacenters, its start time, its task sizes and its
resource totals are test data marked `# placeholder` in `fake.py`; they are not facts and not limits.

Fidelity contract (`driver.py`). The class-level `fidelity = {...}` is the FAKE backend's contract: engine
`analytic:FakeTaskSchedulingEnv` (the pure-Python stand-in of `fake.py`, which never runs the upstream step), level
F0, determinism `seeded` with `seed_control` `parameter` (the fake reseeds Python's `random.Random` at `fake.py:106-114`),
timestep 900000 ms copied from `envs/task_scheduling_env.py:37` (also `configs/env/sim_config.yaml:7`), `realtime_factor`
0, clock `lockstep`, reset `full`, no snapshot and restore. Its gaps say that the fake models one fixed
five-datacenter test configuration with placeholder tasks and does not run `DatacenterClusterManager`, `SustainDC`,
the workload trace, the reward engine or the energy, battery, carbon, weather and thermal models, and that it was
not compared with the simulator.

`fidelity_by_backend["sim"]` is the REAL simulator's own contract: engine
`custom:sustain-cluster:DatacenterClusterManager/SustainDC` (pandas workload replay and analytic models, no physics
engine; the served step is `envs/task_scheduling_env.py:359` -> `simulation/cluster_manager.py:186, :248-251` ->
`envs/sustaindc/sustaindc_env.py:362`), level F0 (analytic scheduler and state transitions, no rigid-body dynamics,
contacts, actuators or sensors), determinism `none` with `seed_control` `parameter` (the native trajectory is seeded:
reset seeds gymnasium's `env.np_random` and Python's `random` at `envs/task_scheduling_env.py:239-240`, passes the
seed to `DatacenterClusterManager.reset` at `:242`, which seeds numpy and each `SustainDC` at
`simulation/cluster_manager.py:103-113, :122`, and `SustainDC.reset` seeds numpy, Python and torch at
`envs/sustaindc/sustaindc_env.py:246-256, :277` and seeds its managers at `:307-316`; but no seeded MHS determinism
is claimed because the Gymnasium bridge's state hash includes the incrementing episode counter and the tick at
`MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397` and reset increments the episode at `:1862`, so successive seeded
resets of one endpoint do not return identical hashes; `cap.world.seed.v1` stores the seed for the next reset at
`MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436`, so `seed_control` stays `parameter`), timestep 900000 ms (15
minutes, `envs/task_scheduling_env.py:37, :372`; the model's step interval, with no physics integrator inside it),
`realtime_factor` 0 (the step never sleeps), clock `lockstep` (only reset or step advances `current_time`), reset
`full` (`envs/task_scheduling_env.py:226-252`), no snapshot and restore (no `get_state`/`set_state`; the driver
configures no checkpoint, `MHS/sdk/src/mhs/driver/families.py:1794`). Its gaps say
there are no contacts, forces, actuators or sensor models; the randomness is a seeded task-origin draw and coherent
noise added to the weather trace at reset (`utils/workload_utils.py:41`; `utils/managers.py:424-435`), that noise
enters the plant as an exogenous ambient temperature, and there is no measurement or process-noise model; the
datacenter plant, battery, HVAC, weather, carbon and price models
are analytic (`envs/sustaindc/datacenter_model.py:507-566`; `envs/sustaindc/dc_gym.py:184-244`;
`envs/sustaindc/battery_model.py:12-103`; `envs/sustaindc/battery_env.py:183-244`;
`utils/managers.py:161-193, :232-299, :355-435, :463-484, :500-567`); the workload is the pinned Alibaba 2020 pandas
pickle inside the shipped zip (`README.md:846-848`; `simulation/cluster_manager.py:358-362`), with task origins drawn
from numpy's global generator (`utils/workload_utils.py:41`) and task CPU/GPU/memory requests coming from the pickle
row scaled by the fixed `task_scale=5` (`utils/workload_utils.py:77-82`), while the `scale=1` call does not execute
the size draws at `utils/workload_utils.py:91-94` (`simulation/cluster_manager.py:156-164`); the MHS state hash is
not repeatable across successive seeded resets of one endpoint (`MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397,
:1862`); there is no wall-clock pacing and the source states no wall-clock duration for reset or a step; there is no
snapshot/restore; and no physical device was modelled or compared (F3 is not claimed). The sim backend builds that
stack through the same constructors as `train_SAC_agent.make_env` (`train_SAC_agent.py:63-95`) and reads the workload
zip in place (`simulation/cluster_manager.py:358-362`, `README.md:846-848`). The workspace that wrote this file did
not install or run the upstream, so neither backend was compared with a live cluster.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state
stays readable.

Tags: sustain-cluster, datacenter, scheduling, energy, carbon, reinforcement-learning, simulation, gymnasium
