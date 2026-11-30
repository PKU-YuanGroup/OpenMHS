# Facts and tags for gh.aisenginn/evogym_data_generation

Every fact cites its source at commit `91c05ab7a793f86e099c21d377f183c95c9990cd`. The same facts are written into
`driver.py` (`facts = [...]`); the generated `reference.json`/`REFERENCE.md` come from the driver, not from this page.
The driver serves the registered `Walker-v0` environment (`evogym.envs.walk:WalkingFlat`), the first confirmed
entry symbol of the card.

| fact | source | ref |
|---|---|---|
| The repository is built on Evogym, a simulation environment for evolutionary robotics and soft robots | vendor_doc | README.md:7 |
| The package requires Python >=3.7 and <3.11 | upstream_code | pyproject.toml:40 |
| The package depends on gymnasium and numpy<2.0.0 | upstream_code | pyproject.toml:46-49 |
| Installation builds the CMake extension evogym.simulator_cpp from evogym/simulator | upstream_code | setup.py:61-65 |
| Importing evogym.envs runs the module-level register(...) calls that create the environment ids | upstream_code | evogym/envs/__init__.py:13-20 |
| WalkingFlat is the concrete environment class of evogym.envs.walk | upstream_code | evogym/envs/walk.py:15 |
| Walker-v0 is registered with entry point evogym.envs.walk:WalkingFlat and max_episode_steps=500 | upstream_code | evogym/envs/__init__.py:16-20 |
| WalkingFlat requires a robot body ndarray as its first constructor argument | upstream_code | evogym/envs/walk.py:17-27 |
| WalkingFlat loads the Walker-v0 world and adds the robot body at position (1, 1) | upstream_code | evogym/envs/walk.py:26-27 |
| The number of action values is the number of actuator indices of the robot | upstream_code | evogym/envs/walk.py:33 |
| num_robot_points is the size of the robot's position array | upstream_code | evogym/envs/walk.py:34 |
| The action space is Box(low=0.6, high=1.6, shape=(num_actuators,)) | upstream_code | evogym/envs/walk.py:36 |
| The observation space is Box(low=-100.0, high=100.0, shape=(2 + num_robot_points,)) | upstream_code | evogym/envs/walk.py:37 |
| The environment's step forwards the robot action to the base step as a one-entry robot dictionary | upstream_code | evogym/envs/walk.py:45 |
| EvoGymBase.step clips every actuator value to [0.6, 1.6] before setting it | upstream_code | evogym/envs/base.py:54-57 |
| The observation concatenates the robot's centre-of-mass velocity with its relative point positions | upstream_code | evogym/envs/walk.py:51-54 |
| get_relative_pos_obs subtracts the point centre and flattens the coordinate array | upstream_code | evogym/envs/base.py:260-262 |
| The reward is the change of the robot's centre-of-mass x between the previous and the new step | upstream_code | evogym/envs/walk.py:56-59 |
| An unstable simulation subtracts 3.0 from the reward | upstream_code | evogym/envs/walk.py:62-64 |
| The goal is met when the centre-of-mass x exceeds 99 voxel sizes and adds 1.0 to the reward | upstream_code | evogym/envs/walk.py:67-69 |
| WalkingFlat.step returns five values and always reports truncated=False | upstream_code | evogym/envs/walk.py:72 |
| WalkingFlat.reset calls the base reset and returns the observation with an empty info dict | upstream_code | evogym/envs/walk.py:74-84 |
| EvoGymBase.reset ignores its seed and options arguments and resets the simulator | upstream_code | evogym/envs/base.py:65-69 |
| BenchmarkBase.VOXEL_SIZE is 0.1 | upstream_code | evogym/envs/base.py:384 |
| The simulator sets physics_updates_per_step to 30 | upstream_code | evogym/simulator/SimulatorCPP/Sim.cpp:23 |
| Sim::step returns before incrementing sim_time when an update reports instability | upstream_code | evogym/simulator/SimulatorCPP/Sim.cpp:105-114 |
| Each physics update integrates 0.0001 s with the RK4 integrator | upstream_code | evogym/simulator/SimulatorCPP/Environment.cpp:190 |
| The C++ physics loop has no active random source: its only rand() perturbations are commented out | upstream_code | evogym/simulator/SimulatorCPP/Environment.cpp:175-183 |
| EvoSim.reset reverts the simulation to snapshot 0 | upstream_code | evogym/sim.py:245-249 |
| The project's own test samples a 5x5 robot and constructs an environment with gym.make(env_name, body=body) | upstream_code | tests/screen_free/test_baseline_envs.py:29-30 |
| The Walker-v0 example supplies a body from sample_robot((5,5)) | upstream_code | examples/gym_test.py:8-9 |
| The voxel types define H_ACT as 3 and V_ACT as 4 | upstream_code | evogym/utils.py:8-15 |
| EvoViewer initializes its viewer lazily in _init_viewer | upstream_code | evogym/viewer.py:413-419 |
| EvoGymBase constructs an EvoViewer in its constructor but does not render there | upstream_code | evogym/envs/base.py:35-41 |
| WalkingFlat render_mode defaults to None | upstream_code | evogym/envs/walk.py:21 |

The `sim` backend is the real upstream: `env_module = "evogym.envs"` imports the registration
(`evogym/envs/__init__.py:13-20`) and `env_kwargs = {"body": ...}` supplies the constructor-required robot body
(`evogym/envs/walk.py:17-27`); the bridge then calls `gymnasium.make("Walker-v0", body=...)`, as the project's own
test does (`tests/screen_free/test_baseline_envs.py:29-30`). The body is a fixed 5x5 voxel array with one horizontal
actuator, the shape the upstream test samples (its actuator count is the deployment choice) and the same body the fake
already stands in for; the Walker-v0 world JSON remains the environment's own (`evogym/envs/walk.py:26`).

Limits: the driver declares no `Limit`. The `cap.world.step.v1` action bounds are derived by the bridge from the
fake environment's `Box(0.6, 1.6, shape=(num_actuators,))` on the default gate and from the live simulator's own
space on the sim backend. The numeric range copies `walk.py:36`, but the actuator count belongs to the fixed 5x5
deployment body. There is no `action_space_ref`; on the fake the bridge records the bounds as fake-derived, without an
upstream source, while the sim backend's bounds come from the live environment. The upstream code also clips values
to the same numeric range (`base.py:55`). The device is simulated at R0, so no limit is `operator_required` and no
`site-limits.example.json` is shipped.

Fidelity contract (`driver.py`): the class-level `fidelity = {...}` describes the fake: engine
`analytic:evogym Walker-v0 fake`, level F0, determinism `exact` with `seed_control` `none` because the upstream reset
ignores seed and options, timestep 3 ms (30 RK4 updates of 0.0001 s), `realtime_factor` 0, clock `lockstep`, reset
`full`, no snapshot and restore. The gaps say that the fake is a kinematic F0 stand-in with no soft-body physics,
uses four placeholder material points (an observation whose size is not the device's), uses a fixed 5x5 body, and is
not the upstream environment. `fidelity_by_backend["sim"]` describes the real simulator: engine
`custom:evogym.simulator_cpp`, level F1. The bodies are not rigid: the solver integrates deformable voxel
point-mass and spring dynamics and resolves collisions (`Environment.cpp:186-201`,
`PhysicsEngine.cpp:500-513`). Determinism is `none` (commented-out perturbations at `Environment.cpp:175-183`,
reset ignores the seed at `base.py:65-69`, `EvoSim.reset` reverts to snapshot 0 at `evogym/sim.py:245-249`; the
eight-step fresh-endpoint comparison on 2026-11-29 matched, and same-endpoint resets change the episode component
of the hash, `bridge/gymnasium.py:1752-1761,2225-2228`). `timestep_ms` is the nominal 3 ms control period: one
tick is one control call of 30 RK4 updates of 0.1 ms (`Sim.cpp:23`, `Environment.cpp:190`). The physics steps
inside a tick are not counted and the step output counts control ticks, because `get_time()` returns the
engine's `sim_time` of completed transitions: an unstable call can end early, before that clock increments, and
then advances less than the nominal period, and the period is nominal because the engine sets that clock itself
and can reset it to an earlier snapshot, including 0 on reset (`Sim.cpp:105-114`, `Sim.cpp:126-129`,
`Sim.cpp:135-136`, `Environment.cpp:186-201`, `PythonBindings.cpp:35-38`, `base.py:150-157`,
`evogym/sim.py:245-249`). A multi-tick request can end on success, when the requested calls complete or the goal
is met, when WalkingFlat terminates for instability, or at the step limit. The served endpoint can truncate
on the 500th control call, because WalkingFlat.step returns truncated=False internally (`walk.py:72`) and the
SDK gym.make path applies the registered Gymnasium TimeLimit, which sets truncated=True at 500 in its in-memory
elapsed-step check. The pinned registration sets max_episode_steps=500 (`evogym/envs/__init__.py:16-19`) and the
pinned step does not apply that limit; the TimeLimit wrapper is not in the pinned tree. The stock Gymnasium
family publishes no operating notes for an untimed backend. Reset is `partial`:
it rewinds point positions, velocities and simulator time to snapshot zero, and actuator equilibrium state is
outside the snapshot (`evogym/sim.py:245-249`, `Sim.cpp:126-129`, `Environment.cpp:239-260`,
`PhysicsEngine.cpp:99-115`). No exposed snapshot/restore. With `render_mode=None`, the served reset and step path
does not initialize the viewer (`walk.py:17-22`, `base.py:35-41,54-69`). The fixed voxel body uses the pinned
solver's spring, collision and actuator parameters; actuation changes spring equilibrium lengths; physical robot
validation is absent (`Environment.cpp:186-196,225-236`, `PhysicsEngine.cpp:74-95,99-115`).

On 2026-11-17 the original gate was fake-only. It was authored by deepseek-v4.1-flash:1017 (run
retriage-drivers-1-037) and reviewed as a model by gpt-6.1-sol; no simulator was run. On 2026-11-28T20:26:08-0800
the first simulator run, a joint Walker-v0 hello, drive and MCP for mhs://localhost/evogym_walker_v0, completed.
On 2026-11-29T09:01:34-0800 a rerun of that joint report completed for the same endpoint. Those earlier records
predate the fidelity corrections. On 2026-11-29 deepseek-v4.1-flash:1017 re-verified the sim
fidelity values: that pass kept 13, corrected 4 (timestep_ms 3.0 to the 0.1 ms physics step with the 3 ms control
period in the timing gap, determinism.kind exact to none, and the matching determinism note), and turned 0 into
gaps. An independent review the same day found 7 values unsupported, and a model (grok-4.7) applied that first
correction round. The confirmation review of 2026-11-29 held this package for Q2 of OpenMHS issue 30, which is
not decided: `timestep_ms` when a tick is a control call. The contact-free Q1 proposal, the level of a model
without contact resolution, does not apply, because these deformable bodies resolve collisions
(`Environment.cpp:186-201`); the related F1 classification question is separate, because the F1 row names
rigid-body dynamics with contacts and this solver integrates deformable point-mass and spring dynamics while
resolving collisions. The package declares what recorded packages on main declare, F1 with that gap and the
nominal 3 ms control period, with the 0.1 ms physics step and the 30 updates named in the gaps. That leaves
FID-015's sentence "timestep_ms MUST name the physics timestep" unmet. A model (grok-4.7) applied this second
round. The present `sim.lock.json` is the record of the simulator run made after those corrections (checked_at
2026-11-29). It is not either joint report and it is not pre-correction evidence. A later confirmation review
did not object to the fidelity level or the tick interval. It found the family subclass's `_fill_model` override
and the history that called that lock pre-correction and blurred Q1 with the collision-resolving bodies; the
override is removed, the timing stays in the sim gaps, and the stock family publishes no operating notes for an
untimed backend. The remaining defects were the served timing gap, which stopped at the pinned step's
truncated=False, and the history that called the 2026-11-29T09:01:34-0800 joint run the first simulator run.
A model (grok-4.7) applied this third round: the sim gaps state that the served endpoint can truncate on the
500th control call, and that joint run is labeled a rerun of the report that starts 2026-11-28T20:26:08-0800.

Safety: simulated R0 device. The e-stop is the runtime's software latch; no native stop exists. After it, no step or
reset is accepted until `mhs.safety.reset` clears the latch, and the state stays readable. No hardware backend is
declared.

Tags: evogym, soft-robot, walker, locomotion, reinforcement-learning, simulation, gymnasium
