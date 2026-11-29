# Facts and tags for gh.tau-intelligence/mujoco-drones-gym

Every fact cites its source at commit `ca170dc6760d422e47ef46fb3af46f8cd20410eb` as `upstream_code`
(`path/in/clone.py:LINE`). The same facts are written into `driver.py` (`facts = [...]`); the reference files are
generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| HoverAviary is the single-drone hover task: hover at height 1.0 and remain stable | upstream_code | multi_drone_mujoco/envs/hover_aviary.py:3 |
| The action is a 4-element normalized RPM command in [-1, 1] | upstream_code | multi_drone_mujoco/envs/hover_aviary.py:5 |
| The action space is a Box with low -1 and high 1 for each of the 4 motors | upstream_code | multi_drone_mujoco/envs/hover_aviary.py:51-53 |
| The observation is 12 values: position (3), roll-pitch-yaw (3), linear velocity (3) and angular velocity (3) | upstream_code | multi_drone_mujoco/envs/hover_aviary.py:68-73 |
| The default simulation frequency is 240 Hz and the default control frequency is 48 Hz | upstream_code | multi_drone_mujoco/envs/hover_aviary.py:22-23 |
| The control period is 1/ctrl_freq and the physics step is 1/sim_freq; the environment runs sim_freq/ctrl_freq physics sub-steps per control step | upstream_code | multi_drone_mujoco/envs/base_aviary.py:350-354 |
| The default initial position is [0.0, 0.0, 0.1] | upstream_code | multi_drone_mujoco/envs/hover_aviary.py:33-34 |
| EPISODE_LEN_SEC is 10 s | upstream_code | multi_drone_mujoco/envs/hover_aviary.py:32 |
| The episode truncates when step_counter / SIM_FREQ reaches the episode length | upstream_code | multi_drone_mujoco/envs/hover_aviary.py:113-115 |
| The episode terminates when the altitude is below 0 or above 3 m, or when the absolute roll or pitch exceeds pi/2 | upstream_code | multi_drone_mujoco/envs/hover_aviary.py:105-110 |
| The reward is -(height error) - 0.1*(xy error) - 0.05*abs(velocity) - 0.05*(abs(roll) + abs(pitch)), plus 1 when both errors are below 0.05 and -100 when terminated | upstream_code | multi_drone_mujoco/envs/hover_aviary.py:83-95 |
| The info dict reports the position and the absolute height error | upstream_code | multi_drone_mujoco/envs/hover_aviary.py:117-121 |
| reset(seed, options) delegates the seed to the Gymnasium base class, restores the initial position and orientation, zeroes step_counter and last_clipped_action, and returns the observation and info | upstream_code | multi_drone_mujoco/envs/base_aviary.py:490-524 |
| step preprocesses the action, runs the physics sub-steps, increments step_counter by SIM_STEPS_PER_CTRL and returns observation, reward, terminated, truncated and info | upstream_code | multi_drone_mujoco/envs/base_aviary.py:528-598 |
| With the MuJoCo physics mode each simulation sub-step advances the model with mujoco.mj_step | upstream_code | multi_drone_mujoco/envs/base_aviary.py:577-579 |
| The package's runtime dependencies are gymnasium>=0.29.0, mujoco>=3.0.0 and numpy>=1.21.0; no hardware transport is declared | upstream_code | setup.py:13-15 |
| The tests construct HoverAviary with no arguments | upstream_code | multi_drone_mujoco/tests/test_envs.py:63 |
| The README constructs HoverAviary with ctrl_freq 48 | upstream_code | README.md:67 |
| HoverAviary defaults gui and record to false and target_height to 1.0, and leaves initial_xyzs None so the start pose is [[0.0, 0.0, 0.1]] | upstream_code | multi_drone_mujoco/envs/hover_aviary.py:18-34 |
| CF2 meshes are read from MJ_DRONES_CF2_ASSETS, or from assets/cf2 beside the imported module when that variable is unset | upstream_code | multi_drone_mujoco/envs/base_aviary.py:22-28 |
| The generated XML names cf2_0.obj through cf2_6.obj and cf2_collision_0.obj through cf2_collision_31.obj under that mesh directory | upstream_code | multi_drone_mujoco/envs/base_aviary.py:111-121 |
| The constructor compiles that XML with mujoco.MjModel.from_xml_string | upstream_code | multi_drone_mujoco/envs/base_aviary.py:419-429 |
| render_mode is human when gui is true and otherwise stays the passed value, which defaults to None | upstream_code | multi_drone_mujoco/envs/base_aviary.py:368 |
| base_aviary imports mujoco.viewer at module scope | upstream_code | multi_drone_mujoco/envs/base_aviary.py:15 |
| mujoco.viewer.launch_passive runs only when render_mode is human | upstream_code | multi_drone_mujoco/envs/base_aviary.py:1064-1066 |
| A recording directory is created only when record is true | upstream_code | multi_drone_mujoco/envs/base_aviary.py:442-448 |
| Package discovery includes names matching multi_drone_mujoco* | upstream_code | pyproject.toml:35-36 |
| setup() installs find_packages() and does not set package_data | upstream_code | setup.py:5-28 |
| Importing the package loads BaseAviary, which loads the mesh path at import time | upstream_code | multi_drone_mujoco/__init__.py:11 |

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the environment
(`Box` of four elements from -1 to 1); the source in the reference is the fake stand-in's `action_space`, and the
bridge's `ticks` input is bounded by `max_ticks` (10000 by default). The device is simulated (R0), so no limit is
`operator_required`.

Fidelity contract (`driver.py`): the class-level `fidelity` is the **fake** backend's contract (F0). `fake.py` is a
pure Python kinematic stand-in, not MuJoCo: engine `analytic:FakeHoverAviary (pure Python kinematic stand-in, no
MuJoCo)`, `timestep_ms` 4.1667 ms copied from the upstream physics step (1/240 s, `base_aviary.py:354`; one fake tick
integrates with the 1/48 s control period, `fake.py`), `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot
and restore, and `seeded`/`parameter` determinism (the fake stores the seed and draws no random number). Its gaps say
what the stand-in leaves out: no rigid-body contacts, thrust/torque actuator, ground effect, drag, downwash, wind,
obstacles or sensors; placeholder gains; and no comparison with the upstream simulator.

`fidelity_by_backend["sim"]` is the **real simulator's** complete contract (F1). Engine `mujoco:HoverAviary
(Physics.MJC, mujoco.mj_step)` (`hover_aviary.py:21`, `base_aviary.py:550-551` and `:579`); the generated XML gives
the drone a freejoint, inertial and collision cylinder (`base_aviary.py:177-179`) over a floor plane (`:255`), so F1's
rigid-body contacts are present, while the actuator map is fixed and no sensor or noise model is read, so F2 is not
claimed. Determinism `none` with
`seed_control` `parameter`: `reset(seed)` delegates to Gymnasium at `base_aviary.py:490-492` and `cap.world.seed.v1`
stores the seed for the next reset (`MHS/sdk/src/mhs/bridge/gymnasium.py:1435`, `:1796-1799`), the start pose is fixed
at `hover_aviary.py:33-34` and the step makes no random draw (`base_aviary.py:528-598`), but the pinned source states no
determinism or seed guarantee and the Gymnasium bridge's state hash counts an incrementing episode and the tick
(`MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397`, `:1862`), so successive seeded resets of one endpoint do not produce
identical state hashes; no repeat or replay comparison was run. `timestep_ms` 4.1667 ms is the physics step
`model.opt.timestep` from the `<option timestep>` at `base_aviary.py:220`, set from `SIM_TIMESTEP = 1/sim_freq` at
`base_aviary.py:354` with the default 240 at `hover_aviary.py:22`, passed at `base_aviary.py:427` and compiled at
`:429`; one `cap.world.step.v1` tick is one control step of 5 physics sub-steps, 1/48 s (`base_aviary.py:352-353`,
`:540`, `:585`). `realtime_factor` 0 (no wall-clock pacing; step never sleeps, `base_aviary.py:528-598`, and the pinned
source states no realtime factor), clock `lockstep` (`base_aviary.py:579`), reset `full` (`base_aviary.py:490-524`), no
snapshot and restore (no `get_state`/`set_state`; `base_aviary.py:490`, `:528`, `:1139`; the driver declares no
`checkpoint_by_backend`). Its gaps say what the real simulator does not model: simplified actuator and sensor
fidelity (fixed rotor coefficients at `base_aviary.py:34-55`, force application at `:604-648`, MuJoCo contacts, no
actuator dynamics beyond the fixed thrust/torque map, no actuator or sensor noise, and the ideal XML sensors at
`:198-203` are not read); the served `Physics.MJC`/no-obstacles defaults leave out ground effect, drag, downwash and
wind; no camera image, lidar or IMU observation is served (`hover_aviary.py:68-73`, `base_aviary.py:297`); the start
pose is fixed and no start-state distribution or domain randomisation is part of the served deployment;
there is no wall-clock pacing; one `cap.world.step.v1` tick is a 1/48 s control step of five 1/240 s physics steps; no
snapshot/restore is offered; no determinism is established; and no physical device was compared, so F3 is not claimed.

The envs package re-exports the environment classes (`multi_drone_mujoco/envs/__init__.py:1-7`) and the upstream
README constructs `HoverAviary` directly (`README.md:67`). Nothing in the clone calls `register`, so `env_id` stays
None. `backends["sim"]` is `_build_sim_env`, which calls `HoverAviary()` the way `multi_drone_mujoco/tests/test_envs.py:63`
does. Before that import, when `MJ_DRONES_CF2_ASSETS` is unset, the factory records the checkout directory that holds
`cf2_0.obj`, `cf2_6.obj`, `cf2_collision_0.obj` and `cf2_collision_31.obj`. `base_aviary.py:25-28` is the hook that
reads that variable once, at import, instead of `assets/cf2` beside the imported module. `pyproject.toml:35-36`
discovers packages matching `multi_drone_mujoco*` and declares no package data, and `setup.py:5-28` is
`find_packages()` with no `package_data`, so those `.obj` files are not part of the installed distribution. `gui` and
`record` stay false (`hover_aviary.py:24-25`), so `render_mode` is None (`base_aviary.py:368`) and
`mujoco.viewer.launch_passive` is not called (`base_aviary.py:1064-1066`). The fake backend is still
`.fake:FakeHoverAviary` and does not import the clone.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch, and the state stays readable.

Tags: mujoco, quadcopter, hover, reinforcement-learning, simulation, gymnasium
