# Facts and tags for gh.eanswer/tactilesimulation

Every fact cites the clone at commit `0c42783a8b5cc7abe1a9fa3e6aa65e4aeb8eb670`. The same facts are written into
`driver.py` (`facts = [...]`); the reference files are generated from the driver, not from this page. The package
serves the **TactilePush-v1** environment; the card's other three environments (StableGrasp-v1, TactileRotation-v1,
Insertion-v3) are separate environments of the same family and are not covered by this one `env_id`.

| fact | source | ref |
|---|---|---|
| TactilePush-v1 is registered with entry point envs.tactile_push_env:TactilePushEnv and max_episode_steps=100 | upstream_code | envs/__init__.py:9-13 |
| Importing envs executes the gym.register calls, so TactilePush-v1 exists only after that import | upstream_code | envs/__init__.py:1-13 |
| The constructor resolves the model path to envs/assets/pusher/pusher.xml | upstream_code | envs/tactile_push_env.py:22-23 |
| RedMaxTorchEnv builds redmax.Simulation from the model path | upstream_code | envs/redmax_torch_env.py:33 |
| The pusher model declares ground and general-primitive contacts and a 13x10 rect_array tactile sensor | upstream_code | envs/assets/pusher/pusher.xml:49-62 |
| The model actuates the planar base (2 DOF), the base rotation (1 DOF) and the translational object joint (3 DOF), so its control vector has six entries | upstream_code | envs/assets/pusher/pusher.xml:15-58 |
| step writes its three action values to the first three entries of the six-element control vector and the sampled external force to the next two | upstream_code | envs/tactile_push_env.py:174-195 |
| reset sets the initial state from sim.get_q_init, randomizes the goal and its virtual object, calls sim.reset, recomputes the tactile field and returns the bare observation | upstream_code | envs/tactile_push_env.py:133-172 |
| step returns four values: the observation, the reward, False and the info object | upstream_code | envs/tactile_push_env.py:216-232 |
| The base class provides no checkpoint methods: reset_from_checkpoint and get_simulation_state raise NotImplementedError | upstream_code | envs/redmax_torch_env.py:77-87 |
| render() replays through the DiffRedMax viewer; construction and step do not call it | upstream_code | envs/redmax_torch_env.py:52-70 |
| The README installs the in-tree DiffRedMax package with python setup.py install | vendor_doc | README.md:29-33 |
| The constructor takes observation_type and defaults it to tactile_map | upstream_code | envs/tactile_push_env.py:21 |
| In tactile_flatten mode the tactile observation is a 390-number vector and the state observation has 3 numbers | upstream_code | envs/tactile_push_env.py:34-36 |
| In tactile_flatten mode the observation is the state numbers followed by the tactile vector | upstream_code | envs/tactile_push_env.py:114-119 |
| The state part of the observation is the goal position in the gripper frame (2 numbers) and the goal rotation relative to the gripper (1 number) | upstream_code | envs/tactile_push_env.py:83-106 |
| The action space is a Box with low -1 and high 1 for each of 3 control inputs | upstream_code | envs/tactile_push_env.py:69-70 |
| step applies tanh to the action and uses its first three components as the robot controls | upstream_code | envs/tactile_push_env.py:174-182 |
| frame_skip is 5 and dt is sim.options.h multiplied by frame_skip | upstream_code | envs/tactile_push_env.py:66-67 |
| The model integration timestep is 5e-3 s (5 ms) | upstream_code | envs/assets/pusher/pusher.xml:2 |
| A reset sets state_q[1] to -0.001 and draws state_q[4] uniformly from -0.02 to 0.02 | upstream_code | envs/tactile_push_env.py:134-136 |
| A reset draws the goal x from 0.15 to 0.25, the goal y from -0.2 to 0.2, and the goal rotation uniformly from goal_y*pi - pi/16 to goal_y*pi + pi/16 | upstream_code | envs/tactile_push_env.py:143-146 |
| The external-force block is guarded by self.current_step % 10 == 0, but reset only sets current_step to 0 and step never increments it, so the block runs on every step | upstream_code | envs/tactile_push_env.py:167-193 |
| The reward is reward_pos + reward_rot + reward_touch + reward_action, built from the object-to-goal position and rotation errors, the contact variable difference and the squared action | upstream_code | envs/tactile_push_env.py:202-211 |
| step returns the observation, the reward, False and an info object with the reward components and the final position and rotation errors | upstream_code | envs/tactile_push_env.py:216-232 |
| The base class seeds with gym.utils.seeding.np_random and returns the seed as a list | upstream_code | envs/redmax_torch_env.py:48-50 |

The driver sets `env_kwargs = {"observation_type": "tactile_flatten"}`: the family bridge carries one observation
value, and the default `tactile_map` observation is a tuple. The constructor option is upstream's own
(`envs/tactile_push_env.py:21`), so the real `gym.make` path and the fake serve the same flat 393-number observation
(3 state numbers followed by 390 tactile numbers). The fake is kinematic and its tactile numbers are placeholders.

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the environment
(`Box(-1, 1)` per control input: `action.values[*]` from -1 to 1, with the source `upstream_code` and the ref
`envs/tactile_push_env.py:69-70`), and `ticks` (1 to `max_ticks`, 10000 by default). The device is simulated (R0), so
no limit is `operator_required`.

## Sim backend

`env_module = "envs"` is the module whose import runs the legacy `gym.register` calls (`envs/__init__.py:1-13`); the
bridge then makes `TactilePush-v1` in the legacy gym registry, because that is where the registration put it. The
entry point constructs `TactilePushEnv` around `redmax.Simulation("envs/assets/pusher/pusher.xml", verbose=True)`
(`envs/tactile_push_env.py:22-24,64`; `envs/redmax_torch_env.py:33`). The environment is a real DiffRedMax
rigid-body contact simulation: the pusher model declares ground and general-primitive contact parameters and a
13x10 `rect_array` tactile sensor (`envs/assets/pusher/pusher.xml:49-62`), and the in-tree extension is installed
from the pinned tree (`README.md:29-33`, `externals/DiffHand/core/setup.py:60-68`). Its CMake build needs the
OpenGL/X11 development files listed in `apt.txt` (`externals/DiffHand/core/CMakeLists.txt:20`;
`externals/DiffHand/core/externals/CMakeLists.txt:45,91-100`).

The upstream uses the legacy Gym API, not the Gymnasium API: `reset()` takes no seed and returns the bare
observation (`envs/tactile_push_env.py:133,172`), and `step()` returns four values
(`envs/tactile_push_env.py:216-232`). The bridge's legacy paths use `env.seed(seed)` (the inherited
`gym.utils.seeding.np_random` method at `envs/redmax_torch_env.py:48-50`) and map the third step value to
`terminated`. The registration sets `max_episode_steps=100` (`envs/__init__.py:9-13`); gym 0.23.1 `make`
wraps that limit in `TimeLimit` (`gym/envs/registration.py:151-154`), whose `step` sets
`info["TimeLimit.truncated"]` to the negation of the inner `done` and then sets `done=True`
(`gym/wrappers/time_limit.py:15-21`). The native `done` is `False`, so that flag is `True`, and the bridge's
four-tuple mapping still reports the stop as `terminated` with `truncated` false
(`MHS/sdk/src/mhs/bridge/gymnasium.py:2024-2028`). The bridge asks for `tactile_flatten` so the observation
is one 393-number vector; the default `tactile_map` is a `(tactile, state)` tuple
(`envs/tactile_push_env.py:21,31-40,114-125`).

Fidelity contract (`driver.py`, `fidelity = {...}`): engine `analytic:tactilesimulation/TactilePush-v1`, level F0
(the delivered fake is a kinematic stand-in with no dynamics; the upstream environment is a DiffRedMax rigid-body
contact simulation, F1), determinism `seeded` with `seed_control` `parameter`, timestep 25 ms (frame_skip 5 at the
5 ms model timestep: `envs/tactile_push_env.py:66-67` and `envs/assets/pusher/pusher.xml:2`), `realtime_factor` 0,
clock `lockstep`, reset `full`, no snapshot and restore. The gaps say what is not modelled, including the absence of
force integration and contacts, the 390-number placeholder tactile vector and the difference between Python's
`random.Random` and the upstream numpy generator.

The sim backend publishes `fidelity_by_backend["sim"]` instead (spec 05-fidelity FID-002): engine
`redmax:DiffRedMax redmax_py (pusher.xml)`, level F1, determinism `none` with `seed_control` `parameter`.
`env.seed` controls the sampled reset and force draws (`envs/redmax_torch_env.py:48-50`; the bridge stores
`cap.world.seed.v1` for the next reset and falls back to `env.seed` for this legacy reset:
`MHS/sdk/src/mhs/bridge/gymnasium.py:1789-1800,2172-2175`; draws at `envs/tactile_push_env.py:136,144-146,185-190`).
A fresh-endpoint comparison matched for the measured seed 20261129 and eight steps (measured 2026-11-29).
The kind stays `none`: the bridge includes an incrementing episode counter in each state hash
(`MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1760,2226`), and that effect applies to successive resets of the
same endpoint. The endpoint declares no replay guarantee. `timestep_ms` is 25, the control period: one tick is one
control call that integrates `frame_skip` 5 physics steps of 5 ms (`envs/assets/pusher/pusher.xml:2`, stored as
`_options->_h` at `externals/DiffHand/core/projects/redmax/Simulation_Constructor.cpp:107-108` and exposed as
`sim.options.h`; `envs/tactile_push_env.py:66-67,195`; `envs/redmax_torch_functions.py:121-133`). The physics
steps inside a tick are not counted and the step output counts control ticks, because the bridge runs one
`env.step` per requested tick and increments `tick` once per call
(`MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282,3467-3468`), and the pinned DiffHand binding exposes
`options.h` without a readable physics clock
(`externals/DiffHand/core/projects/redmax/python_interface.cpp:43,85-246`). The stock Gymnasium family
publishes no operating notes for an untimed backend.
`realtime_factor` is 0, the clock is
`lockstep`, reset is `full` (`envs/tactile_push_env.py:133-172`), and there is no snapshot/restore
(`envs/redmax_torch_env.py:77-87`). Its gaps name the fixed XML contact and ideal force-actuator parameters,
the 13x10 tactile array with no measurement-noise model, the seeded external-force disturbance, the
`TimeLimit` stop reported as `terminated`, the `tactile_flatten` choice, the fresh-endpoint comparison, the
every-step force draw, the unexercised viewer, the absence of wall-clock pacing, and the WSG-50 and GelSlim
geometry with no validation record against a physical device (`envs/assets/pusher/pusher.xml:1,26-30,60-62`).

On 2026-11-06 the opening note recorded the original fake-only gate: the sim backend had not been run. The first
recorded simulator run was on November 28 PST: the joint report at 21:08 PST already shows a passing gate and
completed reset and step checks. On 2026-11-29 deepseek-v4.1-flash:1017 re-verified all 20 original sim fidelity
values and gaps (16 kept, 3 corrected, 1 unsupported claim turned into a gap), and grok-4.7 applied the independent
review's corrections after it found 7 values unsupported. The confirmation review of 2026-11-29 held this package
for an open question of the specification: `timestep_ms` when a tick is a control call. The question is filed as
OpenMHS issue 30 and is not decided. The package declares what recorded packages on main declare, F1 with the
stated contact and actuator gap, and the 25 ms control period with the 5 ms physics step and five steps per call
named in the sim fidelity gaps, which leaves FID-015's sentence "timestep_ms MUST name the physics timestep"
unmet. grok-4.7 applied this second round. A confirmation review on 2026-11-29 held the package because
`driver.py` overrode `_fill_model` to publish profile and step notes, contrary to `MHS/spec/driver-profile.md:56`;
grok-4.7 deleted that override and left the same timing in the sim fidelity gaps. A later confirmation review on
2026-11-29 did not object to the fidelity level or the tick interval. It held the package because both files dated
the first recorded simulator run 2026-11-29, while the joint report at 21:08 PST on November 28 already shows a
passing gate and completed reset and step checks. The present `sim.lock.json` is the record of the simulator run
made after the corrections. grok-4.7 applied this third round on 2026-11-29 by dating that first recorded
simulator run November 28 PST.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch, and the state stays readable. No hardware backend is
declared and none was run.

Tags: tactile, pushing, reinforcement-learning, simulation, gymnasium, differential-simulation
