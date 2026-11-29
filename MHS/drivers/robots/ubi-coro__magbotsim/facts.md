# Facts and tags for gh.ubi-coro/magbotsim

Every fact cites its source at commit `694e8582164de71fe58c7ef36c68fd4f2b57e054`: `upstream_code` is a code or
comment line of the clone (`path/in/clone:LINE`), and `vendor_doc` would be documentation text. The same facts are
written into `driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| StateBasedPushBoxEnv-v0 is registered with max_episode_steps=25 | upstream_code | magbotsim/__init__.py:58-62 |
| Importing magbotsim calls register_gymnasium_envs(), which performs that registration | upstream_code | magbotsim/__init__.py:91 |
| The constructor defaults render_mode to human | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_push_box_env.py:94 |
| render_mode None initializes no viewer | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_push_box_env.py:36-37 |
| A viewer collection is created only when render_mode is not None | upstream_code | magbotsim/basic_magbot_env.py:313-314 |
| reset calls render() after the forward step | upstream_code | magbotsim/rl_envs/basic_single_agent_env.py:156 |
| step calls render() after the control cycles | upstream_code | magbotsim/rl_envs/basic_single_agent_env.py:256 |
| A step runs one mujoco.mj_step per control cycle, num_cycles times | upstream_code | magbotsim/rl_envs/basic_single_agent_env.py:227-230 |
| The MuJoCo model is built with MjModel.from_xml_string and MjData | upstream_code | magbotsim/basic_magbot_env.py:292-294 |
| The pushing environment drives the movers through MoverImpedanceController instances | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py:300-311 |
| Before each MuJoCo step the action's acceleration is written to data.ctrl and the impedance controllers update their actuator forces | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py:878-893 |
| The reset samples the mover start, object start and object goal positions from the environment's numpy generator | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py:688-728 |
| The observation requests noisy mover position and velocity and adds Gaussian noise to the object position | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py:1178-1212 |
| get_mover_qpos and get_mover_qvel add Gaussian noise from rng_noise when add_noise is true | upstream_code | magbotsim/basic_magbot_env.py:945-965 |
| The observation space is a Dict with the keys observation, achieved_goal and desired_goal | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py:272-286 |
| With learn_jerk and learn_mover_c_rotation false, the observation array is num_movers*4 values: the (x,y) position and (x,y) velocity of each mover | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py:1157-1158 |
| When learn_pose is false, achieved_goal is the object's (x,y) position (2 values) and desired_goal the desired (x,y) position (2 values) | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py:1162-1175 |
| The action space is a Box of num_movers*2 values bounded by -a_max_xy and a_max_xy | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py:288-298 |
| a_max_xy defaults to 10.0 | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py:129 |
| max_position_err defaults to 0.05 m and is the position threshold for goal achievement | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py:142 |
| The per-step penalty is -0.01, the collision penalty -10.0 and the at-goal reward 1.0 | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py:144-146 |
| compute_reward applies the per-step penalty, replaces it with the collision penalty on a collision, and with the at-goal reward when the goal is reached without a collision | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py:1134-1142 |
| The episode terminates on a mover collision or a wall collision (or early termination when configured) | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py:953 |
| The environment's compute_truncated always returns False: the time limit is the Gymnasium TimeLimit wrapper | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py:955-974 |
| The default layout is a 4x3 grid of tiles when layout_tiles is None | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py:155-157 |
| The default number of control cycles applied per step is 40 | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py:124 |
| The default MuJoCo option sets timestep=0.001 s | upstream_code | magbotsim/basic_magbot_env.py:1340 |
| The environment takes cycle_time from model.opt.timestep | upstream_code | magbotsim/basic_magbot_env.py:297 |
| reset(seed) seeds the gymnasium RNG and rng_noise, and passes options to _reset_callback | upstream_code | magbotsim/rl_envs/basic_single_agent_env.py:134-140 |
| The reset options mover_xy_start_pos, object_xy_start_pos and object_xy_goal_pos override the sampled positions | upstream_code | magbotsim/rl_envs/object_manipulation/pushing/state_based_global_pushing_env.py:690-700 |

Limits: the driver declares none. The only bounds are derived by the bridge from the environment's action space
(`Box` of `num_movers*2` values bounded by `a_max_xy`; the fake publishes the same shape) and from `ticks`
(1 to the bridge's `max_ticks`, 10000 by default). The device is simulated (R0), so no limit is
`operator_required` and no site overlay is needed.

Fidelity contract (`driver.py`): the class-level `fidelity` is the FAKE backend's contract. `fake.py` is a pure
Python kinematic stand-in, never calls MuJoCo and is F0; its engine is `analytic:FakeStateBasedPushBoxEnv (pure
Python kinematic stand-in, no MuJoCo)`, determinism `seeded` with `seed_control` `parameter` (Python's
`random.Random`, so one seed does not match the simulator), timestep 40 ms copied from the upstream control period
(`basic_single_agent_env.py:85` and `:227`; `basic_magbot_env.py:1340`), `realtime_factor` 0, clock `lockstep`, reset
`full`, no snapshot and restore, and gaps that say it has no dynamics, does not match the upstream RNG or observation
noise, uses placeholder start positions and geometry, has no renderer and was not compared with the upstream
environment.

`fidelity_by_backend["sim"]` is the REAL simulator's own complete contract: engine MuJoCo (`MjModel`/`MjData` at
`basic_magbot_env.py:292-294`, `mujoco.mj_step` at `basic_single_agent_env.py:227-230`), fidelity level F1 (rigid-body
dynamics with contacts; the ideal impedance controller at `state_based_global_pushing_env.py:300-311` and `:878-893` and
the ideal position/velocity plus Gaussian observation noise at `:1178-1179` and `:1211-1212` are not calibrated F2
actuator/sensor dynamics), determinism `none` with `seed_control` `parameter` (`reset(seed)` calls gymnasium
`Env.reset` and reseeds `rng_noise` at `basic_single_agent_env.py:134-140`, the reset samples the mover start, object
start and object goal from `np_random` at `state_based_global_pushing_env.py:688-728`, and `cap.world.seed.v1` stores
the seed for the next reset at `MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1435`; however, the Gymnasium bridge's state
hash includes an incrementing episode counter at
`MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1395` and `:1862`, so successive seeded resets of one endpoint do not
produce identical state hashes, and the source states no bit-exact replay guarantee), timestep 1 ms (the generated
model's default option at `basic_magbot_env.py:1340` sets `timestep="0.001"` s and `cycle_time` is
`model.opt.timestep` at `:297` (the served constructor passes `custom_model_xml_strings=None` at
`state_based_global_pushing_env.py:220`); one environment step runs `num_cycles` 40 at `state_based_push_box_env.py:96` and
`basic_single_agent_env.py:227`, a 40 ms control period that is not the timestep), `realtime_factor` 0 (the step loop
calls `mj_step` and `render` without sleeping, `basic_single_agent_env.py:227-256`), clock `lockstep` (only
commands advance it; `MHS/spec/05-fidelity.md:77`), reset `full`
(`basic_single_agent_env.py:134-159`; `state_based_global_pushing_env.py:688-740`), and no snapshot/restore (this
driver declares no `checkpoint_by_backend`, and the Gymnasium bridge serves protocol snapshots only with an explicit
profile, `MHS/sdk/docs/gym-checkpoints.md:3` and `:32`; the clone lifecycle is `reset` at
`basic_single_agent_env.py:116`, `step` at `:181` and `close` at `basic_magbot_env.py:358`). Its gaps add that the
mover is driven by an ideal impedance controller and the observation is ideal position/velocity plus Gaussian noise,
that a reset without a seed does not reseed the RNG streams, that no determinism is claimed because of the bridge's
episode counter, that the source states no wall-clock duration or bit-exact solver guarantee, that rendering is not
served, and that no physical MagBot was compared (so F3 is not claimed).

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state
stays readable.

Sim path: `env_module = "magbotsim"` so the bridge imports the package before `gymnasium.make`. That import runs
`register_gymnasium_envs()` (`magbotsim/__init__.py:91`), which registers `StateBasedPushBoxEnv-v0`
(`magbotsim/__init__.py:58-62`). `env_kwargs` is `{"render_mode": None}` because the constructor default is `'human'`
(`state_based_push_box_env.py:94`) and `reset`/`step` call `render()` (`basic_single_agent_env.py:156` and `:256`).
`None` skips the viewer (`basic_magbot_env.py:313-314`). The environment's own page sets `render_mode = None`
(`docs/environments/state_based_push_box_env.rst:39-44`), and the pushing tests do the same
(`tests/test_rl_pushing_envs_without_obstacles.py:90`). The fake backend does not import `magbotsim`.

Tags: magbotsim, magnetic-robotics, reinforcement-learning, simulation, gymnasium, push-box
