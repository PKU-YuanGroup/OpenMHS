# Facts and tags for gh.jerome-graves/yertle

Every fact cites the clone at commit `9d04e2d2c1da07d5845807bd36b242b1d0eff843`. Line numbers under `MHS/` refer
to OpenMHS main at `75188b9a`. The same facts are written into `driver.py` (`facts = [...]`); the reference file is
generated from the driver, not from this page. The fake's numbers marked `# placeholder` are test data and appear in
no fact, limit or reference.

| fact | source | ref |
|---|---|---|
| YertleEnv is a Gymnasium environment for the Yertle quadruped that loads simulation/yertle.urdf in PyBullet and exposes the standard Gymnasium API | upstream_code | learning/yertle_env.py:1-4 |
| The module resolves simulation/yertle.urdf from the repository root beside the learning package | upstream_code | learning/yertle_env.py:47-49 |
| YertleEnv subclasses gym.Env | upstream_code | learning/yertle_env.py:126 |
| The constructor defaults config and render_mode to None | upstream_code | learning/yertle_env.py:131 |
| The upstream smoke test constructs YertleEnv directly instead of using gymnasium.make | upstream_code | learning/smoke_test.py:18 |
| The README's own run installs the two requirement files and runs python -m learning.smoke_test from the checkout | vendor_doc | README.md:122-125 |
| The root pyproject.toml declares [project] yertle and its dependencies but has no [build-system] and no package list | upstream_code | pyproject.toml:1-16 |
| The robot has 12 actuated joints: the four leg prefixes lf, rf, lb and rb times the three segments shoulder, thigh and shin | upstream_code | learning/yertle_env.py:47-51 |
| The action space is one residual per actuated joint: a Box with low -1.0 and high 1.0 | upstream_code | learning/yertle_env.py:150-151 |
| The default action_scale is 0.4 rad | upstream_code | learning/yertle_env.py:83-84 |
| A step adds the scaled action residual to DEFAULT_STANCE and clips each target to the joint soft limits | upstream_code | learning/yertle_env.py:278-281 |
| The standing pose is shoulder 0.0, thigh -0.6 and shin 0.9 rad, repeated for the four legs | upstream_code | learning/yertle_env.py:65-71 |
| The per-joint soft limits are shoulder -45 to 45 degrees, thigh -90 to 20 degrees and shin 13 to 90 degrees | upstream_code | learning/yertle_env.py:56-63 |
| The observation space is a 48-dimensional Box of unbounded floats | upstream_code | learning/yertle_env.py:153-156 |
| The observation concatenates base linear velocity, base angular velocity, projected gravity, the velocity command, joint positions relative to the stance, joint velocities times 0.1 and the previous action | upstream_code | learning/yertle_env.py:332-343 |
| The default command ranges are vx 0.15 to 0.35 m/s, vy -0.1 to 0.1 m/s and yaw -0.4 to 0.4 rad/s | upstream_code | learning/yertle_env.py:91-95 |
| The simulation steps at 1/240 s and the control loop runs four physics steps per environment step (60 Hz), and an episode is 12 s | upstream_code | learning/yertle_env.py:78-81 |
| The maximum number of environment steps is int(episode_seconds / (sim_timestep * control_decimation)) | upstream_code | learning/yertle_env.py:140 |
| A step sets truncated when the step count reaches the maximum | upstream_code | learning/yertle_env.py:297-299 |
| The termination thresholds are 0.08 m base height and 0.7 rad tilt (about 40 degrees) | upstream_code | learning/yertle_env.py:97-99 |
| A step reports terminated when the base height is below min_base_height or the tilt exceeds max_tilt | upstream_code | learning/yertle_env.py:378-381 |
| The reward uses exponential kernels for linear and yaw velocity tracking, a forward-progress term clipped to +-0.5 and penalties on energy, action rate, orientation and height | upstream_code | learning/yertle_env.py:355-376 |
| A fall subtracts 5.0 from the reward | upstream_code | learning/yertle_env.py:380-381 |
| reset(seed) replaces the numpy generator, samples a new velocity command, resets the joints to DEFAULT_STANCE and returns (observation, {}) | upstream_code | learning/yertle_env.py:247-268 |
| reset accepts the keyword-only seed and options | upstream_code | learning/yertle_env.py:247 |
| Domain randomisation is on by default: base-mass scale 0.85 to 1.15, foot friction 0.6 to 1.2, observation noise 0.02 and random pushes every 150 steps of 0.25 m/s | upstream_code | learning/yertle_env.py:114-120 |
| The environment connects a PyBullet GUI client only when render_mode is human and a DIRECT (headless) client otherwise | upstream_code | learning/yertle_env.py:166-171 |
| The reset path calls PyBullet without a client id | upstream_code | learning/yertle_env.py:174-178 |
| step clips residual actions to [-1, 1], scales and adds them to DEFAULT_STANCE, clips the resulting targets to the joint soft limits, runs control_decimation physics steps, and returns the Gymnasium five-tuple | upstream_code | learning/yertle_env.py:278-299 |
| render() returns a 640 by 480 RGB array when render_mode is rgb_array | upstream_code | learning/yertle_env.py:385-394 |
| If its stored client is still connected, close() disconnects it and clears the stored ID | upstream_code | learning/yertle_env.py:397-400 |

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the environment
(`Box(-1, 1, (12,))`: `action.values` per element from -1 to 1, source `upstream_code`, ref
`learning/yertle_env.py:151`), and `ticks` (1 to `max_ticks`, 10000 by default). The device is simulated (R0), so no
limit is `operator_required`.

Fidelity contract: the class-level `fidelity` describes the packaged fake, which is a stand-in with no dynamics:
engine `analytic:yertle-interface-stand-in`, level **F0**, one control step of 16.67 ms, determinism `seeded` with
`seed_control` `parameter`, `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore. Its gaps
say that the fake models no contact, friction, servo, inertia override or fall, and that it uses Python's
`random.Random` while upstream draws from numpy's `default_rng`. The package supplies no measured fake-to-PyBullet
comparison.

`fidelity_by_backend["sim"]` publishes the real PyBullet contract instead: engine `pybullet 3.2.7`
(`sim.lock.json:45`), level **F1** (rigid-body dynamics with contacts), determinism `none` with `seed_control`
`parameter` (the reset seed path is `learning/yertle_env.py:247-250`), `timestep_ms` 16.667 ms (the control period:
one SDK tick calls `YertleEnv.step` once and integrates four 4.167 ms physics steps, `learning/yertle_env.py:78-80`,
`:291-292`), `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot. Its gaps say that the model uses mesh
contacts, isotropic inertia estimates and PyBullet position control, that observations use simulator base and joint
state, projected gravity and additive Gaussian noise, that the package supplies no physical-device validation, that
randomisation uses numpy's `default_rng` and replay equality is unverified, that there is no snapshot or wall-clock
pacing, and that `render_mode=None` opens a DIRECT client and serves no rendering.

Sim backend: `YertleEnv` is not registered with `gymnasium.make`; the only registrations in the clone are the Isaac Lab
entries in `isaac_lab/__init__.py:10-57`, whose entry point is the external `isaaclab.envs` package. The card's own
entry symbol is `learning.yertle_env:YertleEnv` (`learning/yertle_env.py:126`), and the upstream smoke test constructs
it directly (`learning/smoke_test.py:18`). The card's `pip install .`
(`MHS/drivers/robots/jerome-graves__yertle/task.json:39`) cannot build this flat-layout tree: `pyproject.toml:1-16` is a
`[project]` table with dependencies but no package list and no `[build-system]`. The checkout has multiple top-level
directories, including `learning/`, `isaac_lab/` and `simulation/`. The recorded install uses the pinned checkout on
`PYTHONPATH` after the editable build fails (`sim.lock.json:28-34,54`). The checkout layout preserves
`simulation/yertle.urdf` beside `learning/` (`learning/yertle_env.py:47-49`); the README's own run is from the checkout
(`README.md:122-125`), and the clone is packaged (`pyproject.toml:1-28`). The `sim` backend is `.host:make_env`: the
isolated simulator host imports `learning` from that checkout and returns `YertleEnv()` with the constructor defaults
(`learning/yertle_env.py:131-134`), the upstream class unchanged. The recorded run uses Linux/arm64 and Python 3.10
(`sim.lock.json`). The default `render_mode=None` opens a headless PyBullet DIRECT client
(`learning/yertle_env.py:131-134,166-172`). The child is used because `p.connect(p.DIRECT)` and the later PyBullet calls
without a client id use one process-wide client (`learning/yertle_env.py:166-171`, `:174-178`). The e-stop is the host's
built-in halt: the SDK's `builtin:halt` fences new step and reset calls and confirms after any in-flight call finishes
(`MHS/sdk/docs/sim-host.md:100-107`); the native class exposes `close()` for disconnect
(`learning/yertle_env.py:126-400`). The recorded install resolves NumPy 1.26.4, PyBullet 3.2.7 and Gymnasium 1.0.0. Its
constraints are `numpy<2`, `pybullet==3.2.7` and `gymnasium==1.0.0` (`sim.lock.json:28-45`).

Safety: simulated R0 device. The e-stop is the runtime's software latch on the fake backend and the isolated host's
built-in halt on the sim backend; after it no step or reset is accepted until `mhs.safety.reset` clears the latch,
and the environment state stays readable.

Tags: quadruped, locomotion, reinforcement-learning, simulation, gymnasium, pybullet
