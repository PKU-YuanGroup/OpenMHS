# Facts and tags for gh.jkoba0512/genesis_humanoid_rl

Every fact cites its source at commit `32e5bd1a1e516bf4caedcb31f1a8ee366f2efebc`: `vendor_doc` (a text file of the
clone such as README.md, an asset README or a training log) or `upstream_code` (a code file of the clone with a
line). The same facts are written into `driver.py` (`facts = [...]`); the reference file is generated from the
driver, not from this page. OpenMHS SDK, spec and schema citations under `MHS/` use OpenMHS main at `a110d4c8`.

| fact | source | ref |
|---|---|---|
| The environment imports Env and spaces from gymnasium | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:8 |
| HumanoidWalkingEnv subclasses gymnasium.Env | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:24 |
| The constructor sets render_mode, simulation_fps, control_freq, episode_length and target_velocity before gs.init() | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:41-47 |
| The constructor calls gs.init() without arguments and suppresses only a RuntimeError containing 'Genesis already initialized' | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:49-54 |
| reset accepts seed and options | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:71-73 |
| reset loads the Unitree G1 from assets/robots/g1/g1_29dof.urdf and spawns it at (0, 0, 1.0) | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:98-105 |
| The scene is built and the robot is grounded and stepped ten times before the spaces are set | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:110-139 |
| The action space is Box(low=-1.0, high=1.0, shape=(num_joints,), dtype=np.float32) | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:129-131 |
| The observation space is an unbounded Box of 3 + 4 + 3 * num_joints + 1 values: base position (3), orientation quaternion (4), joint positions, joint velocities, previous action and target velocity (1) | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:133-139 |
| The constructor defaults are simulation_fps=100, control_freq=20, episode_length=1000 and target_velocity=1.0 | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:35-38 |
| The scene sets show_viewer=False and uses dt=1.0/simulation_fps with 10 substeps | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:78-84 |
| Each control step advances simulation_fps // control_freq scene steps | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:169-171 |
| step clips the action to [-1.0, 1.0] and adds action * 0.1 to the current joint positions before position control | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:152-166 |
| An episode is truncated when current_step >= episode_length | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:184 |
| The episode terminates when the base height is below 0.3, abs(x) > 10.0 or abs(y) > 5.0, or the base height is above 2.0 | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:303-320 |
| The reward adds a forward-velocity term capped at 2.0 times target_velocity, a stability term weighted 0.5 and a height term around 0.8 weighted 0.3, and subtracts energy and smoothness penalties capped at 10.0 and 2.0 with weight 0.1 | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:236-279 |
| The observation concatenates base position (3), quaternion (4), joint positions, joint velocities, previous action and target velocity (1) | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:210-220 |
| reset returns (observation, {}) | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:148 |
| reset creates a new Genesis scene and adds the ground plane and the robot on every call | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:77-95 |
| The environment computes project_root from four directories above its own file and inserts it on sys.path | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:17-21 |
| render() has no drawing body, including in 'human' mode | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:325-329 |
| The environment's close is a no-op | upstream_code | src/genesis_humanoid_rl/environments/humanoid_env.py:331-334 |
| SB3HumanoidEnv constructs a HumanoidWalkingEnv and resets it once before copying its spaces | upstream_code | src/genesis_humanoid_rl/environments/sb3_wrapper.py:34-48 |
| SB3HumanoidEnv.reset seeds numpy when a seed is given and then resets the wrapped environment | upstream_code | src/genesis_humanoid_rl/environments/sb3_wrapper.py:62-65 |
| HumanoidWalk-v0 is the unused default env_id in make_humanoid_env; the factory directly constructs SB3HumanoidEnv. The pinned Python tree has no registration for that ID | upstream_code | src/genesis_humanoid_rl/environments/sb3_wrapper.py:131-154 |
| The project requires Python >=3.10,<3.11 and depends on genesis-world, stable-baselines3 and gymnasium | upstream_code | pyproject.toml:6-12 |
| The build system is setuptools and the project declares no package data for robot_grounding or the G1 assets | upstream_code | pyproject.toml:38-40 |
| The project's lock records the project itself as an editable install | upstream_code | uv.lock:364 |
| The README installs the project with uv sync | vendor_doc | README.md:40 |
| The upstream training log records 'Training failed: Genesis already initialized.' after one environment was built | vendor_doc | training_simple.log:184-188 |
| The upstream training log records an already-initialized error in a vector-env constructor | vendor_doc | training_simple.log:229-239 |
| The G1 asset README lists the g1_29dof model with 6*2 leg, 3 waist and 7*2 arm joints | vendor_doc | assets/robots/g1/README.md:20 |
| The README describes the project as a full 35-DOF humanoid robot simulation | vendor_doc | README.md:14 |

## Limits

The driver declares no limit of its own. The only bound is the action space, which the Gymnasium bridge derives from
the environment: `Box(low=-1.0, high=1.0, shape=(num_joints,), dtype=np.float32)`
(`src/genesis_humanoid_rl/environments/humanoid_env.py:129-131`) gives `action.values` a per-element minimum of -1.0
and maximum of 1.0, and the bridge's `ticks` input is 1 to `max_ticks` (10000 by default). The device is simulated
(R0), so no limit is `operator_required`.

## Fidelity contract

`driver.py` `fidelity` describes the fake backend: engine `analytic:pure Python kinematic stand-in (no Genesis)`,
level F0, determinism `seeded` with `seed_control` `parameter`, timestep 50 ms, `realtime_factor` 0, clock
`lockstep`, reset `full`, no snapshot and restore. The 50 ms is the control period of the environment the fake
stands in for: `simulation_fps // control_freq` = 5 scene steps (`humanoid_env.py:169-171`) of
`dt = 1.0/simulation_fps` = 10 ms each (`humanoid_env.py:80`).

`fidelity_by_backend["sim"]` is the real environment's contract: engine `genesis 1.4.5` (the engine name is
cited at `humanoid_env.py:7`; the deployed version is recorded by `sim.lock.json` at `environment.resolved` and
the pin at `environment.constraints`), level F1 (rigid-body dynamics with contacts; the environment builds a
Genesis scene with a ground plane and the G1 URDF, `humanoid_env.py:77-110`), determinism `none` (the SDK queues a
seed for the next reset that omits an explicit seed, and the native reset passes it to Gymnasium; the reset seed
reaches Gymnasium, with no demonstrated seed path into Genesis scene creation or stepping,
`MHS/sdk/src/mhs/bridge/gymnasium.py:3215-3224`, `3606-3626`; `humanoid_env.py:71-75`), timestep 50 ms,
`realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore.

The gaps say what is not modelled or not available: no rendering (the run record has no Xvfb setting; the factory uses
the upstream `render_mode=None` default (`humanoid_env.py:34`) and scene construction sets `show_viewer=False`
(`:78-90`); `render()` has no drawing body, including in `human` mode, `:325-329`); no wall-clock pacing (one control
tick advances five 10 ms Genesis scene steps, each configured with 10 substeps, `humanoid_env.py:35-36`, `:78-83`,
`:168-195`); no snapshot/restore; a contact and actuator gap (the G1 URDF supplies foot collision geometry and the
environment leaves contact settings to Genesis defaults; actions command joint-position offsets; the reward uses a
base-height penalty as a proxy for foot contact, `assets/robots/g1/g1_29dof.urdf:195-232`, `:375-412`,
`humanoid_env.py:78-110`, `:152-166`, `:281-286`); no modeled sensor (observations use simulator state directly; the
environment exposes no modeled IMU, camera, contact-force channel, or measurement noise, `humanoid_env.py:197-222`); a
simulated Unitree G1 with no validation against a physical device (`humanoid_env.py:94-110`; this declaration); full
reset creates a new scene, reloads and settles the robot, and resets episode state, and the environment does not
explicitly destroy the previous scene (`humanoid_env.py:71-148`; child shutdown `MHS/sdk/docs/sim-host.md:84-91`); and
the host's built-in halt as the e-stop (the host fences new `step` and `reset` calls, confirms halt after any in-flight
world call has settled, and leaves the last published observation readable when one exists,
`MHS/sdk/docs/sim-host.md:100-124`, `MHS/sdk/src/mhs/bridge/gymnasium.py:2809-2817`). The stop is not an upstream
function; `HumanoidWalkingEnv.close` is a no-op (`humanoid_env.py:331-334`).

The run uses the record-pinned Genesis 1.4.5 on Linux/arm64 and the environment lets Genesis select the backend
(`humanoid_env.py:51`). Upstream locks Genesis at 0.2.1 and its Taichi dependency at 1.7.3 (`uv.lock:426-457`), and the
lock lists no Linux/arm64 wheel for Taichi 1.7.3 (`uv.lock:1823-1836`); any observed CPU selection is attributed to the
deployment record. Each close wait is a host bound, not an upstream duration: the SDK host waits separately for world
idle, the close reply and child exit, each bounded at 10 s, and if the child is still alive after the 10 s exit wait,
sends SIGTERM; if it is still alive after a separate 10 s grace period, sends SIGKILL
(`MHS/sdk/src/mhs/bridge/sim_host.py:893-916`, `:957-974`; `MHS/sdk/docs/sim-host.md:130-135`).

One real step advances five Genesis scene steps (`humanoid_env.py:168-177`) through the host, and the host collects
after every world call (`MHS/sdk/docs/sim-host.md:130-135`); the step keeps the class's 5,000 ms execution bound
(`MHS/spec/capabilities.json:421-423`).

## Mock strategy

The card prefers the upstream simulator. The `sim` backend is `.host:make_env`: the SDK isolated simulator host
(`MHS/sdk/docs/sim-host.md`) starts one child process per driver, imports `host.py`, constructs the real
`HumanoidWalkingEnv` with its constructor defaults (`humanoid_env.py:24`, `:32-39`) and calls its own `reset()` once
so `action_space` and `observation_space` exist before the bridge derives the contract
(`humanoid_env.py:61-67`, `:128-139`; `SB3HumanoidEnv.__init__` resets once for the same reason,
`sb3_wrapper.py:43-48`). The constructor calls `gs.init()` without arguments and suppresses only a `RuntimeError`
containing `Genesis already initialized` (`humanoid_env.py:49-54`); the binding chooses process isolation, one
child per driver, and the clone's training log records an already-initialized error in a vector-env constructor
(`training_simple.log:184-188`, `:229-239`). The endpoint process never imports Genesis. The clone has packaging
(`pyproject.toml:1-7`, `:38-40`). The run installs it editable, as recorded in `sim.lock.json` under
`environment.install`, so the upstream module's own path calculation (`humanoid_env.py:17-21`, `:98`) reaches
`robot_grounding` and the G1 assets in the checkout. No `source-path.txt` is used. The editable project install
supplies the declared dependencies (`pyproject.toml:7-26`), with no extra requirements in this run;
`sim.lock.json` records the install, constraints and resolved versions under `environment.install`,
`environment.constraints` and `environment.resolved`. The sim run uses Linux/arm64 and Python 3.10, recorded in
`sim.lock.json` under `environment.platform` and `environment.python`; the upstream requires Python
`>=3.10,<3.11` (`pyproject.toml:6`).
The environment is returned unchanged; no wrapper, monkeypatch, path injection or different task is used. The fake
backend is the package's pure Python `FakeHumanoidWalkingEnv` (`fake.py`) and is not hosted.

## Safety

Simulated R0 device. There is no hardware backend and no e-stop path to a machine; the e-stop is the runtime's
software latch. For the fake backend the simulation stops advancing when the latch is engaged; for the sim backend
the SDK host's built-in halt fences new `step` and `reset` calls, confirms halt after any in-flight world call has
settled, and leaves the last published observation readable when one exists (`MHS/sdk/docs/sim-host.md:100-124`;
`MHS/sdk/src/mhs/bridge/gymnasium.py:2809-2817`). In both cases no step or reset is accepted until
`mhs.safety.reset` clears the latch (a simulator needs no operator for that).

Tags: humanoid, unitree-g1, genesis, reinforcement-learning, simulation, gymnasium
