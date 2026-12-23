# Facts and tags for gh.adipandas/gym_multirotor

Every fact cites its source at commit `c13535254b6f6ecc84a32e49320cd989b54304d5`: `vendor_doc` (a text file of the
clone such as README.md) or `upstream_code` (`path/in/clone.py:LINE`).  Line numbers under `MHS/` refer to OpenMHS
main at `cee7e0bd`.  The same facts are written into `driver.py` (`facts = [...]`); the reference file is generated
from the driver, not from this page.

This package serves the QuadrotorPlusHoverEnv-v0 variant named by the first entry symbol of the task card.  The
repository also registers TiltrotorPlus8DofHoverEnv-v0 and QuadrotorXHoverEnv-v0 (`gym_multirotor/__init__.py:14-25`);
they need separate driver packages with their own model files and observation sizes.

| fact | source | ref |
|---|---|---|
| QuadrotorPlusHoverEnv-v0 is registered with frame_skip=5, env_bounding_box=1.2 and randomize_reset=True | upstream_code | gym_multirotor/__init__.py:8-12 |
| Importing gym_multirotor runs the module-level register(...) call that creates QuadrotorPlusHoverEnv-v0 and also imports the envs and utils subpackages | upstream_code | gym_multirotor/__init__.py:1-12 |
| The QuadrotorPlusHoverEnv constructor defaults are xml_name quadrotor_plus.xml, frame_skip 5, env_bounding_box 1.2 and randomize_reset False | upstream_code | gym_multirotor/envs/mujoco/quadrotor_plus_hover.py:17-18 |
| UAVBaseEnv subclasses Gym's MujocoEnv (base_env.py:46-50). QuadrotorPlusHoverEnv implements a four-element step return (quadrotor_plus_hover.py:44-85) and supplies reset_model (quadrotor_plus_hover.py:214-225) | upstream_code | gym_multirotor/envs/mujoco/base_env.py:46-50 |
| The environment resolves assets/<xml_name> relative to its own module and forms its absolute path (base_env.py:113), then passes that path and frame_skip to MujocoEnv.__init__ (base_env.py:241) | upstream_code | gym_multirotor/envs/mujoco/base_env.py:241 |
| step calls self.sim.forward() and _get_obs reads self.sim.data (quadrotor_plus_hover.py:63-64,95-96,110,114); Gym 0.23.1's MujocoEnv.__init__ constructs self.sim (gym 0.23.1 gym/envs/mujoco/mujoco_env.py:46-56) | upstream_code | gym_multirotor/envs/mujoco/quadrotor_plus_hover.py:63-64 |
| _get_obs copies self.sim.data.qpos and self.sim.data.qvel (quadrotor_plus_hover.py:95-96) and reads both the linear and angular root joint velocities with self.sim.data.get_joint_qvel("root") (quadrotor_plus_hover.py:110,114) | upstream_code | gym_multirotor/envs/mujoco/quadrotor_plus_hover.py:95-96 |
| The policy action range is -1.0 to 1.0 and the safe policy range is -0.8 to 0.8 | upstream_code | gym_multirotor/envs/mujoco/base_env.py:197-203 |
| step clips the action to the policy range and maps it to motor inputs hover_force + action * 2.0 / (policy_range[1] - policy_range[0]) | upstream_code | gym_multirotor/envs/mujoco/quadrotor_plus_hover.py:40-41 |
| step updates the time counter and clips the action to the policy range before the motor input is computed | upstream_code | gym_multirotor/envs/mujoco/quadrotor_plus_hover.py:59-61 |
| hover_force is mass * gravity_mag * 0.25 | upstream_code | gym_multirotor/envs/mujoco/quadrotor_plus_hover.py:28 |
| The observation is an 18-value vector: the position error (3), the flattened 3x3 rotation matrix, linear velocity (3) and angular velocity (3), concatenated in that order | upstream_code | gym_multirotor/envs/mujoco/quadrotor_plus_hover.py:87-116 |
| The reward sums a position term (position error norm times -position_reward_constant), an orientation term, linear and angular velocity terms, an action term, the alive bonus, the goal bonus, the bound penalty and a velocity-towards-goal term, all times reward_scaling_coefficient | upstream_code | gym_multirotor/envs/mujoco/quadrotor_plus_hover.py:132-153 |
| The reward constants default to bonus_to_reach_goal 15.0, max_reward_for_velocity_towards_goal 2.0, position 5.0, orientation 0.02, linear velocity 0.01, angular velocity 0.001, action 0.0025, reward_for_staying_alive 5.0 and reward_scaling_coefficient 1.0 | upstream_code | gym_multirotor/envs/mujoco/base_env.py:103-111 |
| defaults are error_tolerance 0.05 and max_time_steps 1000 | upstream_code | gym_multirotor/envs/mujoco/base_env.py:92-93 |
| done is True when the observation is not finite, the position error norm is not below env_bounding_box_norm, or _time is not below max_time_steps | upstream_code | gym_multirotor/envs/mujoco/base_env.py:493-505 |
| env_bounding_box defaults to 1.2 and is the per-axis initial position error bound | upstream_code | gym_multirotor/envs/mujoco/base_env.py:99 |
| The desired hover position is [0, 0, 3.0] | upstream_code | gym_multirotor/envs/mujoco/base_env.py:234 |
| With randomize=False the reset starts at the desired position with zero velocity; with randomize=True it draws a position offset within env_bounding_box - 0.2 of the desired position and velocities within init_max_vel and init_max_angular_vel | upstream_code | gym_multirotor/envs/mujoco/quadrotor_plus_hover.py:183-210 |
| reset_model sets _time to 0, calls initialize_robot(randomize=self.randomize_reset), set_state and _get_obs | upstream_code | gym_multirotor/envs/mujoco/quadrotor_plus_hover.py:214-224 |
| initialize_robot draws the attitude and position from self.np_random but the linear and angular velocities from utils.sample_unit3d() | upstream_code | gym_multirotor/envs/mujoco/quadrotor_plus_hover.py:194-206 |
| sample_unit3d draws phi and costheta from numpy's global np.random.uniform, not from the environment's generator | upstream_code | gym_multirotor/utils/rand_sampling.py:30-31 |
| The model timestep is 0.01 s and gravity is -9.81 in z | upstream_code | gym_multirotor/envs/mujoco/assets/quadrotor_plus.xml:8 |
| The four motors are ctrl-limited to the range 0 to 1 | upstream_code | gym_multirotor/envs/mujoco/assets/quadrotor_plus.xml:73-76 |
| The README names QuadrotorPlusHoverEnv-v0, TiltrotorPlus8DofHoverEnv-v0 and QuadrotorXHoverEnv-v0 as the available environments | vendor_doc | README.md:35-37 |
| The README's install is pip install -e . | vendor_doc | README.md:27 |
| setup.py packages only the top-level gym_multirotor package, so the envs and utils subpackages and the XML assets are absent from a normal install | upstream_code | setup.py:23 |
| requirements.txt pins gym==0.21.0 and mujoco_py==2.1.2.14 | upstream_code | requirements.txt:4-5 |
| The README points at the mujoco-py install instructions and names mujoco_py==2.1.2.14 | vendor_doc | README.md:11-15 |

Limits: the driver declares none.  The only bound is the action space, which the bridge derives from the environment
(`Box` with four elements 0 to 1, from the model's `actuator_ctrlrange` at `quadrotor_plus.xml:73-76`) and `ticks`
(1 to `max_ticks`, 10000 by default).  The device is simulated (R0), so no limit is `operator_required`.  The fake
backend publishes the same four-element Box; the real environment's inherited Gym 0.23.1 `MujocoEnv._set_action_space`
builds its Box from the same ctrlrange (`gym 0.23.1 gym/envs/mujoco/mujoco_env.py:76-80`).  The clone's policy range
is -1..1 (`base_env.py:197-203`), and its step clips to that range before mapping `hover_force + action`
(`quadrotor_plus_hover.py:40-41,59-61`), so the published 0..1 space does not cover every action the upstream step
would accept; the sim fidelity `gaps` say so.

The sim backend is the real upstream environment, built by `backends["sim"] = ".host:make_env"` in the SDK isolated
simulator host (`MHS/sdk/docs/sim-host.md:1-42`).  The factory imports the environment inside the child
(`MHS/sdk/src/mhs/bridge/sim_host_child.py:498-526`); it adds no package wrapper or patch and changes no working
directory.  Gym 0.23.1's `EnvSpec.make` constructs the entry class and then applies `OrderEnforcing` when
`order_enforce` is true, its default (`gym 0.23.1 gym/envs/registration.py:126-155`), and the registration sets no
`max_episode_steps` (`gym_multirotor/__init__.py:8-12`).  To keep the literal no-wrapper factory, `host.py` returns
`QuadrotorPlusHoverEnv(frame_skip=5, env_bounding_box=1.2, randomize_reset=True)` directly
(`gym_multirotor/__init__.py:8-12`; `quadrotor_plus_hover.py:6,17-18`).  The real class subclasses Gym's `MujocoEnv`
(`base_env.py:46,50`), which constructs `self.sim` (`gym 0.23.1 gym/envs/mujoco/mujoco_env.py:46-56`); it resolves
`assets/<xml_name>` relative to its own module and passes the absolute path and `frame_skip` to `MujocoEnv.__init__`
(`base_env.py:113,241`), and `step` calls `self.sim.forward()` while `_get_obs` reads `self.sim.data`
(`quadrotor_plus_hover.py:63-64,95-96,110,114`).

Gym 0.23.1 is a deployment substitution for the clone's gym 0.21.0 (`requirements.txt:4`), whose source distribution
did not build in the gate's environment.  `sim.lock.json:30-39,50-56` records Python 3.10, the editable install, the
constraints and the resolved `gym==0.23.1` and `mujoco-py==2.1.2.14`.  The deployment installs the pinned export
editable and makes it available on `PYTHONPATH`, so the `envs`, `utils` and XML files are importable from the source
tree (`sim.lock.json:31-34,66-67,98`; `gym_multirotor/__init__.py:1-4`; `base_env.py:113,241`).  What is served is
Gym 0.23.1's reset: `MujocoEnv.reset(*, seed=None, return_info=False, options=None)` seeds `_np_random` through
`Env.reset` when `seed` is given (`gym 0.23.1 gym/core.py:83-107`), then calls `sim.reset()` and `reset_model()` and
returns the observation alone unless `return_info` is true (`gym 0.23.1 gym/envs/mujoco/mujoco_env.py:106-120`);
neither method reads `options`.  The package makes no claim about the clone under gym 0.21.0.  The clone itself
supplies the four-tuple step (`quadrotor_plus_hover.py:44-85`), which the SDK maps to `terminated=bool(done),
truncated=False` (`MHS/sdk/src/mhs/bridge/gymnasium.py:3619-3627`).  The declared `["seed", "options"]` matches that
signature and the SDK's permitted keyword set (`MHS/sdk/src/mhs/bridge/sim_host.py:242-246`).  Citations of
`gym 0.23.1` and `mujoco-py` name lines of those packages at the versions the record resolves.

The recorded deployment uses Python 3.10 on `linux/amd64` under emulation with the MuJoCo 2.1.0 Linux x86_64 asset.
It runs headless, with the recorded system packages, constraints, resolved dependencies, writable environment and
loader variables (`sim.lock.json:5-79,98`; the record has no `display` key or Xvfb note, which resolves to no virtual
display under `MHS/sdk/src/mhs/sim_lock.py:231-236,256-259`).  The dependency route follows clone `setup.py:18-23`
and `requirements.txt:1-5`; mujoco-py's Linux builder imports `Cython.Distutils.old_build_ext`
(`mujoco-py/mujoco_py/builder.py:19`); `discover_mujoco()` reads `MUJOCO_PY_MUJOCO_PATH`
(`mujoco-py/mujoco_py/utils.py:61-80`) and the Linux builder requires the MuJoCo `bin` directory to be in
`LD_LIBRARY_PATH` already (`mujoco-py/mujoco_py/builder.py:70-79,116-124`; `sim.lock.json:77-79`).  The builder
includes NumPy headers (`mujoco-py/mujoco_py/builder.py:208-217`), builds
the generated extension (`mujoco-py/mujoco_py/builder.py:242-256`) and links the headless CPU build
(`mujoco-py/mujoco_py/builder.py:267-275`).
`numpy<2` is a deployment compatibility constraint.  The sim e-stop is that host's built-in halt (`builtin:halt`),
not an upstream function.

Fidelity contract (`driver.py`): the class-level `fidelity` is the fake's contract, level **F0** (analytic
damped point-mass; it integrates no upstream dynamics) with engine `analytic damped point-mass (gym_multirotor fake)`,
determinism `seeded` (the fake reseeds `random.Random(seed)`), timestep 50 ms (the model timestep 0.01 s at
`quadrotor_plus.xml:8` times the registered frame_skip 5 at `gym_multirotor/__init__.py:11`), `realtime_factor` 0,
clock `lockstep`, reset `full`, no snapshot.  `fidelity_by_backend["sim"]` publishes the real MuJoCo contract, level
**F1**: engine MuJoCo 2.1.0 through mujoco-py 2.1.2.14 and gym 0.23.1's `MujocoEnv`, the same 50 ms timestep,
`realtime_factor` 0, `lockstep`, `full` reset and no snapshot, determinism `none` with `seed_control` `none` because
the bridge queues a reset seed and echoes the applied value
(`MHS/sdk/src/mhs/bridge/gymnasium.py:3385-3394,3670-3673,3776-3802`), but the registered configuration has
`disorient=True`, `sample_SO3=False` and `observation_noise_std=0` (`gym_multirotor/__init__.py:8-12`;
`quadrotor_plus_hover.py:17-18`; `base_env.py:89-102`), attitude and position use `self.np_random` while both initial
velocity directions use numpy's global `np.random.uniform` (`quadrotor_plus_hover.py:188-206`;
`utils/rand_sampling.py:20-36`), and the alternate SciPy SO(3) draw and optional step noise are inactive
(`quadrotor_plus_hover.py:82-85,188-195`; `utils/rand_sampling.py:8-17`).  The active step path has no explicit Python
random draw, and an equal reset seed does not guarantee an equal reset state or replay.

`reset` is `full`, an episode and physics-state reset: Gym 0.23.1's `MujocoEnv.reset` calls `sim.reset()`
(`gym 0.23.1 gym/envs/mujoco/mujoco_env.py:106-120`), which clears the simulator data in mujoco-py
(`mjsim.pyx:91-99`), and the clone's `reset_model` resets `_time` and rebuilds pose, velocity and observation
(`quadrotor_plus_hover.py:214-225`); the seed gap above remains explicit.  `snapshot_restore` is false: the binding
exposes no snapshot or restore operation because it declares no checkpoint profile
(`driver.py:76-82,98-101`; `MHS/sdk/src/mhs/bridge/gymnasium.py:2326-2334`).  The clone's `reset_model` calls
`set_state` (`quadrotor_plus_hover.py:221-224`) and mujoco-py's `MjSim` exposes `get_state` (`mjsim.pyx:247-257`), but
the package configures no `json_state_v1` checkpoint profile.

The sim `gaps` say that the model integrates a free rigid body and configures floor contact and geom friction
(`quadrotor_plus.xml:6-12,23-38,42-63`) with four fixed-site motors (`quadrotor_plus.xml:72-78`), stepped by the
clone's `do_simulation` and `sim.forward()` (`quadrotor_plus_hover.py:59-64`); it has no separate thrust-vectoring
joints, rotor-speed dynamics or sensor model, and the observation comes from simulator state with the optional
observation noise disabled in this registration (`quadrotor_plus_hover.py:69-85,95-116`; `base_env.py:95-97`).  The
published action space is the model's `actuator_ctrlrange` Box 0..1 (`quadrotor_plus.xml:73-76`), built by the
inherited Gym 0.23.1 `MujocoEnv._set_action_space` (`gym 0.23.1 gym/envs/mujoco/mujoco_env.py:76-80`), while the
clone's policy range is -1..1 (`base_env.py:197-203`) and step clips to it before mapping `hover_force + action`
(`quadrotor_plus_hover.py:40-41,59-61`), so the published limits do not cover every action the step would accept.
The binding exposes
no viewer or render capability: the observation is an 18-value state vector with no camera frame
(`quadrotor_plus_hover.py:95-116`; `host.py:25-31`; `MHS/sdk/src/mhs/bridge/gymnasium.py:3142-3151`), and the step
also returns native diagnostics in `info` (`quadrotor_plus_hover.py:75-85`), so "only" applies to the observation
field, not the whole step result.  The model represents a generic plus-configuration quadrotor (`README.md:33-37`;
`quadrotor_plus.xml:1-8,23-76`), and the binding claims no validation against a named physical unit (this
`fidelity_by_backend["sim"]` declaration).

Safety: simulated R0 device.  On the fake backend the e-stop is the runtime's software latch (no native stop exists);
after it no step or reset is accepted until `mhs.safety.reset` clears the latch, and the state stays readable.  On
the sim backend the stop is the SDK isolated simulator host's built-in halt (`builtin:halt`): the host refuses to
advance the simulation, the state stays readable, and the stop is not an upstream function
(`MHS/sdk/docs/sim-host.md:26-42,124-140`).  Nothing in this package claims or performs a hardware run.

Tags: quadrotor, uav, mujoco, hover, reinforcement-learning, simulation, gym
