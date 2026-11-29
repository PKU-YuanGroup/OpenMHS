# Facts and tags for gh.vikashplus/robohive

Every fact cites its source at commit `6c14798e48b9904dd8c9151837a1d2468b87bcf3`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md, or a PDF page as `docs/manual.pdf:PAGE`) or `upstream_code`
(`path/in/clone.py:LINE`). The same facts are written into `driver.py` (`facts = [...]`); the reference file is
generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| Importing robohive.envs.arms runs register(id='FrankaReachFixed-v0', entry_point='robohive.envs.arms.reach_base_v0:ReachBaseV0') at module scope | upstream_code | robohive/envs/arms/__init__.py:21-23 |
| FrankaReachFixed-v0 is registered with entry point robohive.envs.arms.reach_base_v0:ReachBaseV0 and max_episode_steps=50 | upstream_code | robohive/envs/arms/__init__.py:21-24 |
| ReachBaseV0 declares the observation keys qp_robot, qv_robot and reach_err | upstream_code | robohive/envs/arms/reach_base_v0.py:17-19 |
| The observation is the full qpos and qvel as qp_robot and qv_robot plus reach_err, the target site position minus the robot site position | upstream_code | robohive/envs/arms/reach_base_v0.py:74-81 |
| The dense reward weights are reach -1.0, bonus 4.0 and penalty -50 | upstream_code | robohive/envs/arms/reach_base_v0.py:22-26 |
| The reach task uses far_th 1.0 and counts a bonus below 0.1 and 0.05: solved is reach_dist < 0.050 and done is reach_dist > 1.0 | upstream_code | robohive/envs/arms/reach_base_v0.py:85-96 |
| The environment normalizes actions by default (normalize_act=True) and builds the action space as gym.spaces.Box(-1, 1) of sim.model.nu elements | upstream_code | robohive/envs/env_base.py:97-99 |
| The observation space is a gym.spaces.Box of -10 to 10 for every element of the observation vector | upstream_code | robohive/envs/env_base.py:139 |
| MujocoEnv.step clips the action to the action space before it is sent to the robot | upstream_code | robohive/envs/env_base.py:254-260 |
| Under gymnasium, reset returns (observation, {}) | upstream_code | robohive/envs/env_base.py:512-513 |
| Under gymnasium, the step result is the five-tuple (obs, reward, terminal, False, info) | upstream_code | robohive/envs/env_base.py:279-282 |
| The registration comment gives 50 steps of 40 skips at 2 ms, i.e. a 0.08 s environment step and a 4 s episode | upstream_code | robohive/envs/arms/__init__.py:24 |
| ReachBaseV0 defaults frame_skip to 40 | upstream_code | robohive/envs/arms/reach_base_v0.py:53 |
| dt is the model timestep multiplied by frame_skip | upstream_code | robohive/envs/env_base.py:521-522 |
| The observation vector is built by concatenating the declared observation keys, so its width is the sum of the key lengths | upstream_code | robohive/envs/env_base.py:334 |
| A reset samples the target site position uniformly from target_xyz_range with the environment random generator | upstream_code | robohive/envs/arms/reach_base_v0.py:100-103 |
| The default simulation backend is MuJoCo: SimBackend.get_sim_backend returns MUJOCO when sim_backend is unset or 'MUJOCO', and only an explicit 'MUJOCO_PY' requests mujoco_py | upstream_code | robohive/physics/sim_scene.py:26-33 |
| SimScene.get_sim builds DMSimScene for the MUJOCO backend | upstream_code | robohive/physics/sim_scene.py:64-69 |
| DMSimScene loads the scene as a dm_control.mujoco.Physics and advances it with Physics.step(substeps) | upstream_code | robohive/physics/mj_sim_scene.py:37-54 |
| The FrankaReachFixed-v0 scene is a MuJoCo rigid-body model of a Franka arm, a table and a target site | upstream_code | robohive/envs/arms/franka/assets/franka_reach_v0.xml:20-40 |
| The environment loads that scene into MuJoCo with SimScene.get_sim in its constructor | upstream_code | robohive/envs/env_base.py:58-62 |
| MujocoEnv.step clips the action, then calls robot.step with step_duration=self.dt and realTimeSim=self.mujoco_render_frames | upstream_code | robohive/envs/env_base.py:260-265 |
| mujoco_render_frames defaults to False, so the served environment does not request realTimeSim | upstream_code | robohive/envs/env_base.py:84 |
| robot.step advances the simulation with sim.advance over int(step_duration/sim.step_duration) frames and sleeps only when the robot is hardware or realTimeSim is true | upstream_code | robohive/robot/robot.py:682-700 |
| A reset calls sim.reset(), writes the feasible qpos and qvel and runs sim.forward | upstream_code | robohive/robot/robot.py:755-761 |
| MujocoEnv exposes get_env_state and set_env_state for the full environment state | upstream_code | robohive/envs/env_base.py:546-599 |
| MujocoEnv.__init__ calls self.seed(seed) | upstream_code | robohive/envs/env_base.py:56 |
| MujocoEnv.seed stores the input seed and creates np_random with gym.utils.seeding.np_random(seed) | upstream_code | robohive/envs/env_base.py:483-489 |
| The FrankaReachFixed-v0 registration passes model_path, config_path, the site names and target_xyz_range, not seed | upstream_code | robohive/envs/arms/__init__.py:25-31 |
| The fixed variant's target_xyz_range has low and high both [0.2, 0.3, 1.2], so its target sample is constant | upstream_code | robohive/envs/arms/__init__.py:30 |
| MujocoEnv._reset forwards the reset seed to robot.reset | upstream_code | robohive/envs/env_base.py:496-504 |
| Robot.reset accepts **kwargs, including the seed, and its body never reseeds np_random | upstream_code | robohive/robot/robot.py:713-780 |

Limits: the driver declares none. The action bound is the environment action space, which the Gymnasium bridge derives
from the live environment (`Box(-1, 1)` over `sim.model.nu` elements, `robohive/envs/env_base.py:97-99`, with no
source and the reference `action_space of the fake backend .fake:FakeReachBaseV0`); `ticks` is bounded by the bridge
(1 to `max_ticks`, 10000 by default). The device is simulated (R0), so no limit is `operator_required` and no operator
overlay is needed.

Fidelity contract (`driver.py`): the class-level `fidelity = {...}` is the FAKE backend's contract: engine
`analytic:FakeReachBaseV0 (placeholder kinematics, no MuJoCo)`, level F0 (no dynamics: the fake moves joints by a
fixed gain and never calls MuJoCo), determinism `seeded` with `seed_control` `parameter` (the fake reseeds Python's
`random.Random`), timestep 80 ms (the registration comment's 2 ms at `robohive/envs/arms/__init__.py:24` times
`frame_skip` 40 at `reach_base_v0.py:53`), `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and
restore. Its gaps say that the fake is a kinematic stand-in with placeholder dimensions, that it uses Python's random
generator instead of upstream's `np_random`, that no wall-clock pacing is claimed, that this package does not wire the
environment's state methods and that no physical device was compared.

`fidelity_by_backend["sim"]` is the REAL simulator's complete contract: engine
`mujoco:dm_control.mujoco.Physics (robohive DMSimScene)` (the default MUJOCO backend at
`robohive/physics/sim_scene.py:26-33`, built as DMSimScene over `dm_control.mujoco.Physics` at
`robohive/physics/mj_sim_scene.py:37-54` and advanced with `Physics.step` at `:50-54`), level F1 (rigid-body
dynamics with contacts in the Franka scene), determinism `none` because the registration passes no seed and
`reset(seed)` reaches `robot.reset`, which never reseeds `np_random` (`robohive/envs/arms/__init__.py:25-31`,
`robohive/envs/env_base.py:496-504`, `robohive/robot/robot.py:713-780`), timestep 2 ms (the model's
`<option timestep="0.002"/>` at `robohive/simhive/franka_sim/assets/assets.xml:12`, included by
`robohive/envs/arms/franka/assets/franka_reach_v0.xml:14`; one environment step is 40 physics steps, i.e. 80 ms at
`robohive/envs/arms/reach_base_v0.py:53` and `robohive/envs/env_base.py:520-522`), `realtime_factor` 0, clock
`lockstep`, reset `full`, no snapshot and restore. Its gaps say that the position-servo gains, force and control ranges
are explicit model values (`robohive/simhive/franka_sim/assets/actuator0.xml:11-17`) and the collision classes set
contype, conaffinity and the finger friction/solref/condim (`robohive/simhive/franka_sim/assets/assets.xml:52-63`),
but neither was identified or validated against a physical arm; that the contract describes no identified actuator,
sensor or noise model so F2 is not claimed, that the observation carries no
images or contact forces, that the served target is fixed,
that no seed-controlled replay or wall-clock pacing is claimed, that this package does not wire the environment's
`get_env_state`/`set_env_state`, that the backend selection follows the `sim_backend` environment variable, that the
50-step episode limit is the `TimeLimit` wrapper, and that no physical arm was compared (F3 not claimed). The fake's
array dimensions are test data, not device facts: the scene model lives in a git submodule of the clone, so G4 cannot
cite its widths from the pinned commit.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state
stays readable.

Tags: robohive, franka, reach, manipulation, reinforcement-learning, mujoco, simulation, gymnasium
