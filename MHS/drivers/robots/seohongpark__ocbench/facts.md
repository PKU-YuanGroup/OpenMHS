# Facts and tags for gh.seohongpark/ocbench

Every fact cites its source at commit `6939a1e84f7ce9dbdd20c9f80d4cf335e8f83b49`: `vendor_doc` (a text file of the
clone, here README.md) or `upstream_code` (`path/in/clone:LINE`). The same facts are written into `driver.py`
(`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The README's quick-start example makes block-cpu-single-task1-v0 and steps it with an action sampled from its action space | vendor_doc | README.md:62-70 |
| block-cpu-single-task1-v0 is registered with entry point ocbench.envs.block_env:BlockEnv, max_episode_steps=1250 and kwargs env_type='single', task_id=1 | upstream_code | ocbench/__init__.py:74-79 |
| Importing ocbench runs the module-level register call that registers block-cpu-single-task1-v0 | upstream_code | ocbench/__init__.py:74-79 |
| ocbench.make returns gymnasium.make(env_name, **kwargs) for CPU environments | upstream_code | ocbench/__init__.py:35-44 |
| BlockEnv subclasses ManipulationEnv and the single env_type installs one cube | upstream_code | ocbench/envs/block_env.py:9-21 |
| The single task is named move and its goal position is [0.425, 0.0, 0.03] | upstream_code | ocbench/envs/block_env.py:58-65 |
| The action space is a Box of seven float32 values from -1 to 1 | upstream_code | ocbench/envs/manipulation_env.py:107-114 |
| The per-joint action deltas are 0.18, 0.18, 0.18, 0.36, 0.36, 0.36 and 0.12 times action_delta_scale | upstream_code | ocbench/envs/manipulation_env.py:79-82 |
| unnormalize_action clips every action value to [-1, 1] and multiplies it by the joint action deltas | upstream_code | ocbench/envs/manipulation_env.py:120-122 |
| ManipulationEnv defaults physics_timestep to 0.002 s and control_timestep to 0.02 s | upstream_code | ocbench/envs/manipulation_env.py:13-25 |
| set_timesteps sets the number of physics steps per control step to control_timestep divided by physics_timestep | upstream_code | ocbench/envs/env.py:271-288 |
| CustomMuJoCoEnv assigns the physics timestep to mjModel.opt.timestep | upstream_code | ocbench/envs/env.py:159-160 |
| CustomMuJoCoEnv compiles the composed MJCF into mujoco.MjModel and mujoco.MjData with mujoco.MjModel.from_xml_string | upstream_code | ocbench/envs/env.py:148-163 |
| CustomMuJoCoEnv.step applies the action, advances the model with mujoco.mj_step(nstep=self._n_steps), computes the flags, observation and reward, and returns the five-tuple | upstream_code | ocbench/envs/env.py:222-244 |
| CustomMuJoCoEnv.reset calls Gymnasium's reset(seed=seed, options=options), which seeds np_random, then calls initialize_episode | upstream_code | ocbench/envs/env.py:184-211 |
| ManipulationEnv.initialize_arm draws the initial effector position and yaw from self.np_random | upstream_code | ocbench/envs/manipulation_env.py:262-280 |
| BlockEnv._randomize_blocks draws each cube's xy and yaw from self.np_random | upstream_code | ocbench/envs/block_env.py:136-148 |
| ManipulationEnv defaults ob_type to 'states', so the served observation is the state vector | upstream_code | ocbench/envs/manipulation_env.py:13-17 |
| CustomMuJoCoEnv defines set_state(qpos, qvel) but no get_state | upstream_code | ocbench/envs/env.py:213-220 |
| The upstream requires mujoco >= 3.1.6 | upstream_code | pyproject.toml:10 |
| BlockEnv.compute_observation concatenates joint positions, joint velocities, the scaled effector position, cos and sin of the effector yaw, the scaled gripper opening and gripper contact | upstream_code | ocbench/envs/block_env.py:317-325 |
| BlockEnv appends every cube's three scaled positions, four quaternion values, cos yaw and sin yaw to the observation | upstream_code | ocbench/envs/block_env.py:326-333 |
| The observation space is a Box from -inf to +inf with the observation shape | upstream_code | ocbench/envs/manipulation_env.py:95-105 |
| The reward is 1.0 when success is true, failure is false and the state is healthy; otherwise 0.0 | upstream_code | ocbench/envs/manipulation_env.py:395-396 |
| A cube is successful when its distance to the target mocap is at most 0.04 | upstream_code | ocbench/envs/block_env.py:244-255 |
| The episode terminates when terminate_at_success and success, or failure, or the state is not healthy | upstream_code | ocbench/envs/manipulation_env.py:409-410 |
| terminate_at_success defaults to True | upstream_code | ocbench/envs/manipulation_env.py:18 |
| CustomMuJoCoEnv.truncate_episode returns False, so the environment itself never truncates | upstream_code | ocbench/envs/env.py:118-123 |

The sim backend imports `ocbench` before `gymnasium.make`. `register(...)` at `ocbench/__init__.py:74-79` is
module-level, and `pyproject.toml:5-46` has no gymnasium entry point, so the id exists only after that import.
`env_kwargs` repeats the registration kwargs `env_type='single'` and `task_id=1` (`ocbench/__init__.py:78`).

For the single-cube task the observation is 28 values, read from the two cited composition rules: 6 joint positions,
6 joint velocities, 3 scaled effector positions, cos and sin of the effector yaw (2), scaled gripper opening (1),
gripper contact (1), and the cube record (3 scaled positions + 4 quaternion values + cos yaw + sin yaw = 9). This
total is derived from the code, not a separately declared constant.

Limits: the driver declares none of its own. The only bound is the action space, which the Gymnasium bridge derives
from the environment's `Box(-1, 1)` of shape (7) (`ocbench/envs/manipulation_env.py:107-114`); the fake copies the
same Box, and `action_space_ref = "ocbench/envs/manipulation_env.py:107-114"` makes the derived `action.values` limit
`upstream_code` with that ref. The bridge also bounds `ticks` (1 to 10000). The device is simulated (R0), so no limit
is `operator_required`; the operator overlay is not needed.

Fidelity contracts (`driver.py`): the class-level `fidelity` is the FAKE backend's contract (MHS-005 section 2.3
F0): engine `analytic:FakeBlockEnv (pure Python kinematic stand-in, no MuJoCo)`, level F0, determinism `seeded` with
`seed_control` `parameter` (`fake.py:110-123`), timestep 20 ms (a placeholder copied from the upstream control period,
`ocbench/envs/manipulation_env.py:17`), `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore.
The gaps say what the stand-in leaves out and that it was never compared with the upstream environment.
`fidelity_by_backend["sim"]` is the REAL simulator's contract: engine `mujoco` (`ocbench/envs/env.py:153-160` and
`:236`), level F1 (MuJoCo rigid-body dynamics with contacts, not validated; `ocbench/envs/env.py:236-237`,
`ocbench/envs/manipulation_env.py:127-156` and `ocbench/envs/block_env.py:150-177`), determinism `none` with
`seed_control` `parameter` (reset seeds `np_random` at `ocbench/envs/env.py:195`; draws from `self.np_random` at
`ocbench/envs/manipulation_env.py:262-280` and `ocbench/envs/block_env.py:136-148`; the source states no bit-exact
solver guarantee, no trajectory was repeated and the bridge state hash includes an episode counter and tick, so no
replay equality is claimed), timestep 2.0 ms (the 0.002 s physics timestep of `ocbench/envs/manipulation_env.py:16`,
assigned at `ocbench/envs/env.py:160`; the 20 ms control period is ten physics steps, `ocbench/envs/env.py:236` and
`:271-288`), `realtime_factor` 0 (no sleep in `ocbench/envs/env.py:222-244`), clock `lockstep` (simulated time advances
only in `ocbench/envs/env.py:236`), reset `full` (`ocbench/envs/env.py:162-163` and `:203-208`,
`ocbench/envs/block_env.py:210-242`), no snapshot and restore (`ocbench/envs/env.py:213-220`). The gaps say what the
real simulator does not model, that no bit-exact determinism or replay is claimed, and that no physical device was
compared.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the last
world state stays readable.

Tags: ocbench, mujoco, manipulation, block, reinforcement-learning, simulation, gymnasium
