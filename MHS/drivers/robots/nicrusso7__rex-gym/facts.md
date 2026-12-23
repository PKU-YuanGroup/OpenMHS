# Facts and tags for gh.nicrusso7/rex-gym

Every fact cites its source at commit `26663048bd3c3da307714da4458b1a2a9dc81824`: `vendor_doc` (a text file of the
clone such as README.md) or `upstream_code` (`path/in/clone.py:LINE`). The same facts are written into `driver.py`
(`facts = [...]`); the reference file is generated from the driver, not from this page.

OpenMHS paths and line numbers under `MHS/` refer to commit `6accc1ab`.

| fact | source | ref |
|---|---|---|
| RexWalk-v0 is registered with entry point rex_gym.envs.gym.walk_env:RexWalkEnv and max_episode_steps=2500 | upstream_code | rex_gym/playground/__init__.py:24-29 |
| RexWalkEnv is the alternating-leg locomotion environment for the quadruped Rex | upstream_code | rex_gym/envs/gym/walk_env.py:17-24 |
| With the default signal_type 'ik' the action space is a Box of two elements bounded by -0.4 and 0.4; the 'ol' signal mode has eight elements bounded by -0.01 and 0.01 | upstream_code | rex_gym/envs/gym/walk_env.py:104-114 |
| An observation is [roll, pitch, roll_rate, pitch_rate] of the robot base | upstream_code | rex_gym/envs/gym/walk_env.py:356-362 |
| The observation upper bound is 2*pi for roll and pitch and 2*pi/time_step for the two rates, and the lower bound is its negation | upstream_code | rex_gym/envs/gym/walk_env.py:364-378 |
| The default control_time_step is 0.005 s and the default action_repeat is 5 | upstream_code | rex_gym/envs/gym/walk_env.py:34-35 |
| The base environment computes its simulation step as control_time_step/action_repeat, which is 0.001 s with the RexWalk defaults | upstream_code | rex_gym/envs/rex_gym_env.py:170-173 |
| The base reset sets the pybullet time step to that simulation step | upstream_code | rex_gym/envs/rex_gym_env.py:308 |
| The base constructor builds the observation space as a Box from the lower bound minus OBSERVATION_EPS to the upper bound plus OBSERVATION_EPS | upstream_code | rex_gym/envs/rex_gym_env.py:277-282 |
| RexWalkEnv.reset resets its flags, draws the backwards flag and the target position from Python's global random module and returns _get_observation() | upstream_code | rex_gym/envs/gym/walk_env.py:125-154 |
| RexWalkEnv.reset passes the stand initial pose and a 0.5 s reset duration to the base reset | upstream_code | rex_gym/envs/gym/walk_env.py:125-129 |
| seed(seed) replaces the environment's numpy generator with gym.utils.seeding.np_random and returns [seed] | upstream_code | rex_gym/envs/rex_gym_env.py:359-361 |
| step applies the action through rex.Step, computes the reward and termination, increments the step counter and returns (observation, reward, done, info) | upstream_code | rex_gym/envs/rex_gym_env.py:403-414 |
| The walk environment considers Rex fallen when the dot product of the world up vector and the base up vector is below 0.85 | upstream_code | rex_gym/envs/gym/walk_env.py:326-338 |
| The base termination is is_fallen() or env_goal_reached or _out_of_trajectory() | upstream_code | rex_gym/envs/rex_gym_env.py:490-499 |
| RexWalkEnv sets goal_reached and is_terminating when the base x is within 0.15 of the target position | upstream_code | rex_gym/envs/gym/walk_env.py:207-215 |
| The reward weights default to distance 1.0, energy 0.0005, drift 2.0 and shake 0.005 | upstream_code | rex_gym/envs/rex_gym_env.py:56-59 |
| The base reward is the sum of the weighted forward, energy, drift and shake terms | upstream_code | rex_gym/envs/rex_gym_env.py:538-542 |
| RexWalkEnv declares the render modes human and rgb_array at 66 frames per second | upstream_code | rex_gym/envs/gym/walk_env.py:27 |
| The clone pins numpy 1.17.3, pybullet 2.8.3, gym 0.17.1, tensorflow 1.15.5 and tensorflow-probability 0.8 in requirements.txt | upstream_code | requirements.txt:1-7 |
| Importing rex_gym.playground runs the module-level register(...) calls, including RexWalk-v0 | upstream_code | rex_gym/playground/__init__.py:1-29 |
| RexWalkEnv's terrain_id defaults to None and is forwarded to RexGymEnv | upstream_code | rex_gym/envs/gym/walk_env.py:49-100 |
| The base environment stores terrain_id and passes it to Rex during its construction-time hard reset | upstream_code | rex_gym/envs/rex_gym_env.py:268-284,304-342 |
| Rex indexes terrain.ROBOT_INIT_POSITION with terrain_id before it loads the URDF | upstream_code | rex_gym/model/rex.py:149-153,274-287 |
| The ROBOT_INIT_POSITION keys are mounts, plane, hills, maze and random, so None is not a terrain | upstream_code | rex_gym/model/terrain.py:14-19 |
| Rex's terrain_id parameter defaults to plane | upstream_code | rex_gym/model/rex.py:66 |
| The policy command defaults --terrain to plane | upstream_code | rex_gym/cli/entry_point.py:19 |
| The README calls plane the default terrain | vendor_doc | README.md:162 |
| The walk environment imports gym, numpy, pybullet and pybullet_data | upstream_code | rex_gym/envs/rex_gym_env.py:4-17 |
| The registration imports Gym and registers the walk entry point. The walk import path does not reach the TensorFlow imports in the trainer or policy player | upstream_code | rex_gym/playground/__init__.py:1-2,24-29; rex_gym/envs/gym/walk_env.py:4-12; rex_gym/envs/rex_gym_env.py:4-17; rex_gym/playground/trainer.py:9; rex_gym/playground/policy_player.py:7 |
| The trainer imports tensorflow.compat.v1 | upstream_code | rex_gym/playground/trainer.py:9 |
| With render false the base constructor creates a BulletClient without a GUI | upstream_code | rex_gym/envs/rex_gym_env.py:228-231 |
| The base reset's hard-reset branch resets the simulation, loads plane.urdf and constructs Rex | upstream_code | rex_gym/envs/rex_gym_env.py:305-321 |
| Rex loads its URDF through the vendored pybullet_data path | upstream_code | rex_gym/model/rex.py:9,274-287; rex_gym/util/pybullet_data/__init__.py:4-6 |
| Rex.Step applies the action and calls stepSimulation action_repeat times | upstream_code | rex_gym/model/rex.py:158-163 |
| The default IK controller computes motor targets from a gait phase derived from time.time(), so command cadence can affect those targets | upstream_code | rex_gym/envs/gym/walk_env.py:276-290,317-324; rex_gym/model/gait_planner.py:108-112 |
| The environment sleeps for real time only when render is true | upstream_code | rex_gym/envs/rex_gym_env.py:387-394 |
| close only calls rex.Terminate() | upstream_code | rex_gym/envs/rex_gym_env.py:287-291 |
| Rex.Terminate is an empty method | upstream_code | rex_gym/model/rex.py:165-166 |
| The README instructs users to create a Python 3.7 environment | vendor_doc | README.md:22-26 |
| The README documents Rex as a 12-joint robot with 3 motors for each leg and imports the model into pyBullet | vendor_doc | README.md:87-89 |

Install for the sim backend: the source install specified by the card cannot resolve on Python 3.10 because setup
requires `tensorflow==1.15.5` (`setup.py:14-29`, `requirements.txt:4`). The editable fallback exposes the pinned
export at `/src` on `PYTHONPATH` and installs the walk dependencies recorded in `sim.lock.json`
(`environment.source_on_path`, `environment.install`, `environment.constraints`, and `environment.resolved`). The
registered walk path (`rex_gym/playground/__init__.py:5-9,24-29`) uses Gym 0.23.1, NumPy 1.26.4 and PyBullet 3.2.7
(`sim.lock.json`, `environment.resolved`); upstream pins `gym==0.17.1`, `numpy==1.17.3` and `pybullet==2.8.3`
(`requirements.txt:1-3`). Gym 0.23.1 preserves the observation-only reset and the four-value step exercised by the
gate (`rex_gym/envs/gym/walk_env.py:125-154`, `rex_gym/envs/rex_gym_env.py:403-414`). The upstream code stores
Gym's RNG without using it on the walk path (`rex_gym/envs/rex_gym_env.py:359-361`), and the gait calls
`np.math.factorial` (`rex_gym/model/gait_planner.py:22-28`). PyBullet supplies both the solver and `plane.urdf`
(`rex_gym/envs/rex_gym_env.py:54,305-314`), while the robot URDF comes from the clone
(`rex_gym/model/rex.py:9,274-287`). The passing gate establishes compatibility; numerical, contact and trajectory
equivalence to the original stack is unverified. The registration imports Gym and registers the walk entry point
(`rex_gym/playground/__init__.py:1-2,24-29`); the walk import path does not reach the TensorFlow imports in the
trainer (`rex_gym/playground/trainer.py:9`) or policy player (`rex_gym/playground/policy_player.py:7`).

The passing run used `linux/arm64`, headless, with no added system packages or run-environment overrides
(`sim.lock.json`, `environment.platform`, `environment.system_packages`, `environment.run_env`; no
`environment.display`; headless client: `rex_gym/envs/gym/walk_env.py:41`,
`rex_gym/envs/rex_gym_env.py:228-231`, `rex_gym/util/bullet_client.py:25-31`). Python 3.10 and ARM64 are recorded
deployment choices; upstream documents Python 3.7 (`README.md:22-26`).

The sim backend imports
`env_module = "rex_gym.playground"` (the module whose import runs the registration) and makes `RexWalk-v0` with
`env_kwargs = {"terrain_id": "plane"}`: `RexWalkEnv` forwards its `terrain_id` default None to `Rex`, whose
constructor indexes `terrain.ROBOT_INIT_POSITION[terrain_id]` (`rex_gym/model/rex.py:149`), and the keys are
`mounts`, `plane`, `hills`, `maze` and `random` (`rex_gym/model/terrain.py:14-19`), so None raises KeyError. `plane`
is Rex's own default (`rex_gym/model/rex.py:66`), the policy command's `--terrain` default
(`rex_gym/cli/entry_point.py:19`) and the README's default terrain (`README.md:162`); it is the package's published
scene, not a substitute task.

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the environment
(`Box(-0.4, 0.4)` of two elements, `action.values`) and `ticks` (1 to `max_ticks`, 10000 by default). The device is
simulated (R0), so no limit is `operator_required` and the package needs no `site-limits.example.json`.

Fidelity contracts (`driver.py`): the class-level `fidelity` is the fake's F0 contract (an analytic placeholder that
does not integrate the upstream pybullet model), with `determinism` `seeded`/`parameter`, `timestep_ms` 1 ms,
`realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore; its gaps list what the fake omits.
`fidelity_by_backend["sim"]` is the real pybullet contract: engine `pybullet:RexWalk-v0` on PyBullet 3.2.7
(`sim.lock.json`, `environment.resolved`; upstream pins 2.8.3, `requirements.txt:2`), level F1 (rigid-body dynamics
with contacts, not validated against hardware), determinism `none`/`none` because `seed(seed)` replaces the numpy
generator but reset draws the backwards flag and target from Python's global `random` module. `timestep_ms` 5 ms
names the served control tick, which advances five 1 ms physics steps. `realtime_factor` 0, clock `lockstep`, reset
`partial` (later resets reposition the existing robot and retain the gait planner), no snapshot and restore. Its gaps
cite the PyBullet version, the seed split, the partial reset and retained gait planner, the wall-clock gait phase
(`rex_gym/model/gait_planner.py:109-110`), the absent camera capability, the 2500-step TimeLimit, the legacy reset
signature, the empty `rex.Terminate()` (the sim stop is the runtime's software latch) and the absence of physical
validation.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch, and the last world state stays readable.

Tags: rex-gym, quadruped, locomotion, pybullet, reinforcement-learning, simulation, gym
