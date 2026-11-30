# Facts and tags for gh.ian-chuang/manipulator-mujoco

Every fact cites its source at commit `f2d7d776a74034387e825dec6a13a91b1e1f493e`: `upstream_code` is a line of the
clone.  The same facts are written into `driver.py` (`facts = [...]`); the reference files are generated from the
driver, not from this page.

## What this package serves

The card lists two Gymnasium entry symbols: `manipulator_mujoco.envs:AuboI5Env` (`manipulator_mujoco/envs/aubo_i5_env.py:13`)
and `manipulator_mujoco.envs:UR5eEnv` (`manipulator_mujoco/envs/ur5e_env.py:13`).  This package implements the first,
`AuboI5Env`, because the card's model entries are the AG95 assets and this is the environment that composes the
Aubo i5 arm with the AG95 gripper (`manipulator_mujoco/envs/aubo_i5_env.py:44-51`).  `UR5eEnv` is the second
environment, registered as `manipulator_mujoco/UR5eEnv-v0` (`manipulator_mujoco/__init__.py:12-18`); it was not
implemented (one device per package).  The card also lists `assets/robots/ag95/scene.xml` and `ag95.xml`.  The
environment attaches the AG95 robot model (`ag95.xml`) to the Aubo i5 arm; the standalone `ag95/scene.xml` (a
temporary scene with a hanging box and a tendon, `assets/robots/ag95/scene.xml:28-40`) is not loaded by either
environment.  The Aubo i5 model used by the environment is `assets/robots/aubo_i5/aubo_i5.xml`
(`manipulator_mujoco/robots/aubo_i5.py:4-7`).

## Facts

| fact | source | ref |
|---|---|---|
| AuboI5Env is declared as a gymnasium.Env subclass | upstream_code | manipulator_mujoco/envs/aubo_i5_env.py:13 |
| AuboI5Env is registered as manipulator_mujoco/AuboI5Env-v0 with entry point manipulator_mujoco.envs:AuboI5Env | upstream_code | manipulator_mujoco/__init__.py:4-10 |
| Importing manipulator_mujoco runs the module-level register(...) calls that create both environment ids; the module imports gymnasium's register and makes the two registration calls | upstream_code | manipulator_mujoco/__init__.py:1-18 |
| The second environment of the package is registered as manipulator_mujoco/UR5eEnv-v0 with entry point manipulator_mujoco.envs:UR5eEnv | upstream_code | manipulator_mujoco/__init__.py:12-18 |
| The README installs the repository in editable mode with pip install -e . | vendor_doc | README.md:37-40 |
| setup.py installs find_packages() and declares no package_data or include_package_data | upstream_code | setup.py:1-11 |
| AuboI5 builds its model path from the directory of its own module and ../assets/robots/aubo_i5/aubo_i5.xml | upstream_code | manipulator_mujoco/robots/aubo_i5.py:4-7 |
| AG95 builds its model path from the directory of its own module and ../assets/robots/ag95/ag95.xml | upstream_code | manipulator_mujoco/robots/ag95.py:4-7 |
| Arm reads that model with dm_control.mjcf.from_path | upstream_code | manipulator_mujoco/robots/arm.py:9 |
| Gripper reads that model with dm_control.mjcf.from_path | upstream_code | manipulator_mujoco/robots/gripper.py:5 |
| The environment module imports mujoco.viewer at module scope, whose module body imports glfw | upstream_code | manipulator_mujoco/envs/aubo_i5_env.py:4 |
| The observation space is a Box of shape (6,) with -inf and +inf float64 bounds | upstream_code | manipulator_mujoco/envs/aubo_i5_env.py:22-24 |
| The action space is a Box of shape (6,) with every element bounded by -0.1 and 0.1 (float64) | upstream_code | manipulator_mujoco/envs/aubo_i5_env.py:27-29 |
| The environment builds a StandardArena, a mocap Target, an AuboI5 arm, an AG95 gripper attached to the arm and a box with 0.02 m half-extents attached as a free body, then creates the physics | upstream_code | manipulator_mujoco/envs/aubo_i5_env.py:39-67 |
| The environment builds its physics from the assembled MJCF model with dm_control.mjcf.Physics.from_mjcf_model | upstream_code | manipulator_mujoco/envs/aubo_i5_env.py:67 |
| AuboI5Env hands the OSC min_effort -150.0, max_effort 150.0, kp 300, ko 300, kv 30, vmax_xyz 1.0 and vmax_abg 2.0 | upstream_code | manipulator_mujoco/envs/aubo_i5_env.py:70-81 |
| OperationalSpaceController.run calls get_fullM for the controlled degrees of freedom before the task-space command | upstream_code | manipulator_mujoco/controllers/operational_space_controller.py:67-72 |
| get_fullM allocates the dense joint-space inertia and fills it with mjlib.mj_fullM(model, M, data.qM) | upstream_code | manipulator_mujoco/utils/mujoco_utils.py:17-19 |
| The operational-space controller computes the task-space command and adds gravity compensation before passing the joint effort to the effort controller | upstream_code | manipulator_mujoco/controllers/operational_space_controller.py:91-103 |
| The joint effort controller clips every commanded effort to [min_effort, max_effort] and writes it to the joints' qfrc_applied | upstream_code | manipulator_mujoco/controllers/joint_effort_controller.py:28-32 |
| The arena sets the physics timestep to 0.002 s on the MJCF option | upstream_code | manipulator_mujoco/arenas/standard.py:10 |
| The environment stores the physics model's opt.timestep as its own step interval | upstream_code | manipulator_mujoco/envs/aubo_i5_env.py:84 |
| The Aubo i5 model bounds each of its six joints to -3.04 to 3.04 rad | upstream_code | manipulator_mujoco/assets/robots/aubo_i5/aubo_i5.xml:60-101 |
| The AG95 model gives its joints and the fingers actuator a joint range and ctrlrange of 0 to 0.943 and a forcerange of -5 to 5 | upstream_code | manipulator_mujoco/assets/robots/ag95/ag95.xml:6-13 |
| The AG95 fingers_actuator is a general actuator driven by the split tendon of the two outer knuckle joints | upstream_code | manipulator_mujoco/assets/robots/ag95/ag95.xml:132-148 |
| The ag95/scene.xml file includes ag95.xml and adds a free box with 0.015 m half-extents tied to an anchor by a spatial tendon limited to 0 to 0.02 m | upstream_code | manipulator_mujoco/assets/robots/ag95/scene.xml:6-40 |
| reset(seed, options) calls super().reset(seed=seed), sets the six arm joints to the qpos [0, 0, 1.5707, 0, 1.5707, 0], places the mocap target at [0.5, 0, 0.04] with quaternion [0, 0, 0, 1] and returns the observation and the info dict from _get_info() | upstream_code | manipulator_mujoco/envs/aubo_i5_env.py:96-109 |
| _get_obs returns np.zeros(6) and _get_info returns an empty dict | upstream_code | manipulator_mujoco/envs/aubo_i5_env.py:88-94 |
| step(action) does not read its action argument: it takes the current mocap target pose, runs the OSC toward it and steps the physics once | upstream_code | manipulator_mujoco/envs/aubo_i5_env.py:111-121 |
| step returns the observation, reward 0, terminated False, truncated False and the info dict | upstream_code | manipulator_mujoco/envs/aubo_i5_env.py:127-133 |
| Neither registered environment id sets max_episode_steps; the two register calls pass only id and entry_point and both max_episode_steps lines are commented out | upstream_code | manipulator_mujoco/__init__.py:4-18 |
| render returns physics.render() when render_mode is rgb_array, and close closes the viewer if one was launched | upstream_code | manipulator_mujoco/envs/aubo_i5_env.py:135-178 |

## Limits

The driver declares no limit of its own.  The only bounds are derived by the Gymnasium bridge from the
environment's spaces and from `max_ticks`:

- `cap.world.step.v1` input `action.values` is bounded per element by -0.1 to 0.1.  The served fake limit
  has no source and the ref `action_space of the fake backend .fake:FakeAuboI5Env` (main's projection, the
  existing bounds).  The upstream action Box is low=-0.1, high=0.1, shape (6,), float64 at
  `manipulator_mujoco/envs/aubo_i5_env.py:27-29`; that source-backed citation is the Fact and the sim fidelity
  gap.  The stock family publishes one `action_space_ref` for every backend, so the attribute is unset and a
  served sim limit names the sim backend's action space with no source.
- `cap.world.step.v1` input `ticks` is an integer from 1 to 10000 (`GymnasiumDriver.max_ticks`).
- `cap.world.reset.v1` input `seed` is a non-negative integer; `options` is an object the environment accepts and
  ignores (`manipulator_mujoco/envs/aubo_i5_env.py:96-97`).

The observation space is unbounded (-inf/+inf, `aubo_i5_env.py:22-24`) and is not a writable field.  There is no
numeric command that needs an operator bound, so no limit is `operator_required` and there is no
`site-limits.example.json`.

## Safety

The device is a simulation: `mode = "simulated"`, no hardware backend, no physical e-stop.  The risk stays R1, above
the card's R0 floor.  Nothing in the package touches a physical Aubo i5, AG95 or MuJoCo device.  `AuboI5Env` has no
pause or stop.  `close` only closes a viewer (`manipulator_mujoco/envs/aubo_i5_env.py:173-178`), and `step` always
runs the operational-space controller and one physics step (`manipulator_mujoco/envs/aubo_i5_env.py:111-121`).  The
sim backend runs in the SDK isolated simulator host (`isolated_process_v1`) so the e-stop can reach a stop.  That
stop is the host's built-in halt (`MHS/sdk/docs/sim-host.md:26-42,100-106`): the host refuses to advance the
simulation, and the read-back is true only after in-flight work settles.  It is not an upstream function.  After
the halt, no step or reset reaches the environment until `mhs.safety.reset` clears the halt flag and the host
fence, and the simulated state stays readable.  The safety reset does not rewind the simulation.  The fake backend
is not hosted.  Its e-stop is the runtime software latch (native null), the stop contract published before the sim
host was added.  No hardware run was made.

## Mock path

The card's `mock_strategy.preferred` is `upstream-sim`.  The `fake` backend is the package's own pure Python
stand-in (`fake.py`) for the public API of `AuboI5Env`: `reset`, `step`, `render`, `close`, the observation space,
the action space, a tick counter and the upstream all-zero observation.  It integrates no dynamics and was never
compared with the upstream environment.  The `sim` backend is `.host:make_env`.  The host child imports
`manipulator_mujoco` (the import runs the two `register(...)` calls at `manipulator_mujoco/__init__.py:1-18`) and
calls `gymnasium.make("manipulator_mujoco/AuboI5Env-v0")`.  The endpoint does not import the environment.  The
sim backend uses the halt profile.  The fake backend has no process profile.  The 120 s reset bound is a package
choice on completion of the existing physics reset and the arm and mocap placement
(`manipulator_mujoco/envs/aubo_i5_env.py:67` constructs the physics; `:96-109` uses that object's reset context).
It is not an upstream bound.

## Sim backend inputs

- `backends["sim"] = ".host:make_env"`: the host child imports `manipulator_mujoco` so the import-time `register(...)`
  calls at `manipulator_mujoco/__init__.py:1-18` run, then calls `gymnasium.make("manipulator_mujoco/AuboI5Env-v0")`.
- Editable install, as the README documents (`README.md:37-40`): `setup.py:1-11` installs `find_packages()` and
  declares no package data, so a non-editable wheel omits `manipulator_mujoco/assets`; `AuboI5` and `AG95` build
  their XML paths from `os.path.dirname(__file__)` (`manipulator_mujoco/robots/aubo_i5.py:4-7`,
  `manipulator_mujoco/robots/ag95.py:4-7`) and open them with `dm_control.mjcf.from_path`
  (`manipulator_mujoco/robots/arm.py:9`, `manipulator_mujoco/robots/gripper.py:5`), and the environment compiles
  that model at `manipulator_mujoco/envs/aubo_i5_env.py:67`.
- `fidelity_by_backend = {"sim": {...}}`: engine `mujoco 3.1.6` with dm_control 1.0.20, the recorded deployment
  (`sim.lock.json:32-33,44,56`); `requirements.txt:1-4` names those dependencies without versions.  Level F1
  (rigid-body dynamics with contacts).  Determinism `none` / `none`: reset forwards the seed to Gymnasium and then
  sets a fixed qpos and target (`manipulator_mujoco/envs/aubo_i5_env.py:96-109`); step ignores the action, runs the
  OSC and one MuJoCo step, and returns the constant zeros(6) observation (`:111-133`); the controller path has no
  random draw (`manipulator_mujoco/controllers/operational_space_controller.py:54-104`).  A saved measurement agreed
  at all nine points and cannot distinguish the native arm trajectory through that constant observation.  Timestep
  2 ms (`manipulator_mujoco/arenas/standard.py:10`, stored at `:84`), `realtime_factor` 0, `lockstep`, full reset,
  `snapshot_restore` false.  The methods at `aubo_i5_env.py:88-178` include no state getter or setter, and protocol
  snapshots require a json_state_v1 checkpoint profile
  (`MHS/sdk/src/mhs/bridge/gymnasium.py:2187-2192,2206-2214`).  Gaps cover the unvalidated contacts and actuator,
  the ignored action, the constant observation, no pacing, the editable install of the omitted wheel assets, no
  rendering (`render_mode` is None at `:20`) and the host stop (built-in halt, not an upstream function; `close`
  only closes the viewer at `:173-178`).
- Dependency pins: `mujoco==3.1.6` because `get_fullM` calls `mjlib.mj_fullM(model, M, data.qM)`
  (`manipulator_mujoco/utils/mujoco_utils.py:17-19`) from `OperationalSpaceController.run`
  (`manipulator_mujoco/controllers/operational_space_controller.py:67-72`) on every step
  (`manipulator_mujoco/envs/aubo_i5_env.py:111-121`); the call needs the pre-3.10 `mj_fullM(m, dst, M)` signature and
  `mjData.qM`, which MuJoCo 3.17.0 (the unconstrained resolve) no longer has.  `dm-control==1.0.20` is the release
  whose MJCF wrapper is the MuJoCo 3.1.6 one (its metadata accepts `mujoco>=3.1.6`); `gymnasium==1.4.0` is the
  register/Env API the clone uses (`manipulator_mujoco/__init__.py:2-18`,
  `manipulator_mujoco/envs/aubo_i5_env.py:5,96-133`); `numpy==1.26.4` is the 1.x release `requirements.txt:3` bounds
  (`numpy<2.0.0`); `glfw==2.11.0` is the library `mujoco.viewer` imports at
  `manipulator_mujoco/envs/aubo_i5_env.py:4`.
- No extra requirements distribution: `setup.py:7-10` installs every requirement `requirements.txt:1-4` names.
  No `python.txt` (Python 3.10 has the pinned wheels), no `platform.txt` (the 3.1.6 wheel has a cp310
  manylinux2014 aarch64 build), no `display.txt` (`render_mode` stays None, so `launch_passive` at
  `manipulator_mujoco/envs/aubo_i5_env.py:149-154` is not called), no writable environment (the upstream only reads
  its assets), no `apt.txt`, no `lfs.txt` (the models are ordinary tracked blobs), no asset download and no
  run-time variable.

## Fidelity

The class-level contract in `driver.py` describes the fake as deployed: engine
`gymnasium:manipulator_mujoco/AuboI5Env-v0`, level F0 (kinematic stand-in, no dynamics), determinism `seeded` with
`seed_control: parameter`, timestep 2 ms (`manipulator_mujoco/arenas/standard.py:10`), `realtime_factor` 0, clock
`lockstep`, reset `full`, no snapshot/restore.  `fidelity_by_backend["sim"]` is the real environment's contract:
engine `mujoco 3.1.6` with dm_control 1.0.20 (`sim.lock.json:32-33,44,56`), level F1 (rigid-body dynamics with
contacts), determinism `none` / `none`, the same 2 ms timestep, lockstep clock, full reset, no snapshot, and gaps
for the unvalidated contacts and actuator, the ignored action (`manipulator_mujoco/envs/aubo_i5_env.py:111-121`),
the constant zeros(6) observation, no wall-clock pacing, the editable install of the omitted wheel assets, no
rendering and the host stop.  The methods at `aubo_i5_env.py:88-178` include no checkpoint getter or setter
(`MHS/sdk/src/mhs/bridge/gymnasium.py:2187-2192,2206-2214`).  Only the sim backend runs in the SDK isolated
simulator host.  Its e-stop is that host's built-in halt.  The fake e-stop is the runtime software latch.

## History

2026-10-30, the original fake-only gate, recorded in `RESULT.json`.  It passed on the fake backend (evidence
`contract_checked`, never an MHS-Device level).  No hardware was attached and the sim backend was not run.  The
package lock records `authored_by` deepseek-v4.1-flash:1017, run wB2-066, date 2026-10-29, and `reviewed_by` null.
The same notes record the claude-opus-5-5 review of 2026-10-30 and the gpt-6 metadata reviews of 2026-11-02.

2026-11-30, the first simulator run.  deepseek-v4.1-flash:1017 authored the sim fidelity values in the s8-20261128
simulator-fix loop: that loop's authorisation names this model, and the package's sim-fix notes are the round that
published `fidelity_by_backend`.  `reviewed_by` stays null.  The saved joint report of the same day served the device,
completed reset and eight steps, and agreed at all nine measurement points.  The constant zeros(6) observation cannot
distinguish the native arm trajectory.

2026-11-30, the first correction round, the grok-4.7 halt fix.  The first line of the package's fix1 log names
grok-4.7.  The sim backend keeps `isolated_process_v1` and `builtin:halt`.  The saved run after that fix confirms
the e-stop with native `builtin:halt` and reports no SAFE-028 failure.  The fake backend keeps the earlier software
latch (native null).

2026-11-30, the second correction round.  An independent Codex review found 5 items unsupported.  grok-4.7 applied
the corrections (`reviewed_by` stays null).  Neither open question of OpenMHS issue 30 applies.  The question of the
level of a model without contact resolution does not apply, because the served model integrates rigid-body dynamics
with contacts.  The question of `timestep_ms` when a tick is a control call of several physics steps does not apply,
because one protocol tick is one physics step of 2 ms (`manipulator_mujoco/arenas/standard.py:10`,
`manipulator_mujoco/envs/aubo_i5_env.py:84,121`).

2026-11-30, the confirmation review after the second correction round.  It did not object to the fidelity level or
to the tick interval.  It held the package for defects of the package itself: the shared safe-state description led
with the sim host and dropped main's fake readback and reset details, the November 2 history kept a private
archive path, and the shared `action_space_ref` changed the served fake limit's provenance.  Neither open question
of OpenMHS issue 30 applies.  The question of the level of a model without contact resolution does not apply,
because the served model integrates rigid-body dynamics with contacts.  The question of `timestep_ms` when a tick
is a control call of several physics steps does not apply, because one protocol tick is one physics step of 2 ms
(`manipulator_mujoco/arenas/standard.py:10`, `manipulator_mujoco/envs/aubo_i5_env.py:84,121`).

2026-11-30, grok-4.7 applied this third round (`reviewed_by` stays null).  The shared `safe_state` is again main's
fake description: the simulation stops advancing, no step or reset is accepted until `mhs.safety.reset` clears the
latch, and the environment state is kept and stays readable.  The host halt details stay in the sim gap.  The
November 2 metadata decision stays and the machine-local archive path is gone.  `action_space_ref` is unset, so
the served fake limit is again main's projection (no source, the fake backend's action space, bounds -0.1 to 0.1).
The source-backed citation of the upstream Box at `manipulator_mujoco/envs/aubo_i5_env.py:27-29` stays in the Fact
and the sim gap.  The present `sim.lock.json` is the record of the simulator run made after the corrections
(`checked_at` 2026-11-30).

Tags: aubo-i5, ag95, manipulation, mujoco, gymnasium, simulation, reinforcement-learning
