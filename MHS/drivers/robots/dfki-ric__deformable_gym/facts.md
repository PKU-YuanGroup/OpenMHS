# Facts and limits for gh.dfki-ric/deformable_gym

Every fact cites its source at commit `5b67bc9eb28f3c4356c49d0192906fec1752d1a1`: `vendor_doc` (a text file of the
clone such as README.md) or `upstream_code` (`path/in/clone.py:LINE`). The same facts are written into `driver.py`
(`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| Importing deformable_gym runs the module-level register(...) call that registers FloatingMiaGraspInsole-v0 with entry point deformable_gym.envs.floating_mia_grasp_env:FloatingMiaGraspEnv, object_name 'insole_on_conveyor_belt/back' and observable_object_pos True | upstream_code | deformable_gym/__init__.py:6-14 |
| The documented example creates the environment with gymnasium.make('FloatingMiaGraspInsole-v0') | vendor_doc | README.md:78 |
| The floating Mia action space bounds the 3 end-effector position offsets by +-0.0005 and the 4 orientation offsets by +-0.000005 | upstream_code | deformable_gym/envs/floating_mia_grasp_env.py:65-66 |
| The action space has 10 values: 3 position offsets, 4 orientation offsets and 3 finger commands | upstream_code | deformable_gym/envs/floating_mia_grasp_env.py:117-134 |
| The finger bounds of the action space are selected from the motor array with actuated_finger_ids [0, 1, 5] | upstream_code | deformable_gym/envs/floating_mia_grasp_env.py:88-89 |
| The observation is the end-effector pose (7 values), 3 finger joint positions and 6 force readings; with observable_object_pos it appends 3 object position values | upstream_code | deformable_gym/envs/floating_mia_grasp_env.py:162-174 |
| The observation space bounds the position by -2..2 (z 0..2), the quaternion by -1..1, the three finger positions by the motor limits, the six forces by -10..10 and the object position by -2..2 | upstream_code | deformable_gym/envs/floating_mia_grasp_env.py:91-115 |
| The default horizon is 100 environment steps | upstream_code | deformable_gym/envs/base_env.py:45 |
| BaseBulletEnv.step terminates the episode when step_counter reaches the horizon | upstream_code | deformable_gym/envs/base_env.py:171 |
| The simulation registers a time_step subsystem at 100 Hz, with a default time_delta of 0.001 s | upstream_code | deformable_gym/envs/base_env.py:48-72 |
| BulletSimulation connects a pybullet_utils BulletClient | upstream_code | deformable_gym/envs/bullet_simulation.py:40-42 |
| BulletTiming.step advances PyBullet with the client's stepSimulation | upstream_code | deformable_gym/envs/bullet_simulation.py:176-185 |
| GraspEnv constructs BaseBulletEnv with soft=True | upstream_code | deformable_gym/envs/grasp_env.py:33 |
| BulletSimulation.reset uses PyBullet's RESET_USE_DEFORMABLE_WORLD when soft is set | upstream_code | deformable_gym/envs/bullet_simulation.py:58-62 |
| BulletSimulation sets PyBullet's physics timestep from time_delta with setTimeStep | upstream_code | deformable_gym/envs/bullet_simulation.py:66 |
| BulletTiming.add_subsystem converts the 100 Hz time_step trigger to max(1, round(1.0 / frequency / dt)) = 10 physics steps of the 1 ms timestep | upstream_code | deformable_gym/envs/bullet_simulation.py:148-152 |
| BulletSimulation.step_to_trigger runs BulletTiming.step until the time_step trigger fires | upstream_code | deformable_gym/envs/bullet_simulation.py:84-94 |
| BulletSimulation calls setRealTimeSimulation with real_time, whose BaseBulletEnv default is False | upstream_code | deformable_gym/envs/bullet_simulation.py:65 |
| GraspEnv's default initial-state sampler is a FixedSampler of INITIAL_POSE | upstream_code | deformable_gym/envs/grasp_env.py:28-31 |
| BaseBulletEnv.reset resets the robot, the step counter and the timing, then simulates one time_delta step | upstream_code | deformable_gym/envs/base_env.py:109-114 |
| Mia hand motors use PyBullet POSITION_CONTROL with maxVelocity and force | upstream_code | deformable_gym/helpers/pybullet_helper.py:157-164 |
| The simulated Mia hand force sensors clip every reading to the sensor limits | upstream_code | deformable_gym/robots/sensors.py:182-183 |
| BaseBulletEnv.reset accepts an options mapping with a hard_reset key that reloads the simulation | upstream_code | deformable_gym/envs/base_env.py:104-105 |
| BaseBulletEnv.reset passes seed and options to gymnasium's Env.reset through super().reset(seed=seed, options=options) | upstream_code | deformable_gym/envs/base_env.py:97-102 |
| The reward is 0.0 until the episode terminates; on termination it is +1.0 when the released object's height is at least 0.9 and -1.0 otherwise | upstream_code | deformable_gym/envs/grasp_env.py:60-79 |
| The initial hand pose is position (0.03, -0.025, 1.0) with Euler angles (-pi/8, pi, 0) converted by pybullet.getQuaternionFromEuler | upstream_code | deformable_gym/envs/floating_mia_grasp_env.py:37-39 |
| MiaHand._correct_index_limit sets the index finger's lower limit to 0.0 and keeps its upper limit | upstream_code | deformable_gym/robots/mia_hand.py:34-37 |
| The j_index_fle URDF limit is -1.399999976 to 1.399999976 | upstream_code | deformable_gym/assets/robots/urdf/mia_hand.urdf:312 |
| The j_little_fle URDF limit is 0 to 1.396260023 | upstream_code | deformable_gym/assets/robots/urdf/mia_hand.urdf:326 |
| The j_thumb_opp URDF limit is -0.628 to 0.0 | upstream_code | deformable_gym/assets/robots/urdf/mia_hand.urdf:371 |
| MiaHand.get_sensor_readings returns six force values | upstream_code | deformable_gym/robots/mia_hand.py:91-102 |

## Limits

The driver declares no limit of its own. The 10 action values are bounded by the environment's Box action space,
which the Gymnasium bridge derives from the live environment (`cap.world.step.v1`, limit paths `action.values[*]`)
at load time. The committed reference is the fake view, whose rules carry no source and the reference
`action_space of the fake backend .fake:FakeFloatingMiaGraspEnv`; on the sim backend the same paths are derived from
the real Box, and the family path is exempt from the clone-line reference check (`_derived` in the gate). The fake
publishes the bounds above so it can serve the contract on the fake gate. The device is simulated (R0), so no limit
is `operator_required` and no operator overlay is needed.

## Sim backend configuration

`driver.py` sets `env_module = "deformable_gym"`. Importing that package runs the module-level `register(...)` call at
`deformable_gym/__init__.py:6-14`, which registers `FloatingMiaGraspInsole-v0` with entry point
`deformable_gym.envs.floating_mia_grasp_env:FloatingMiaGraspEnv`, `object_name` `"insole_on_conveyor_belt/back"` and
`observable_object_pos=True`; the bridge then calls `gymnasium.make(env_id)`, the call the README shows
(`README.md:78`). No `backends["sim"]` entry and no `env_kwargs` are needed: the registration supplies both kwargs.
The fake backend still builds `.fake:FakeFloatingMiaGraspEnv` directly and is unchanged.

Constrain a simulator installation to `numpy<2`, because `requirements.txt:2` says `numpy>=1.23.5,<2.0.0` while
`pyproject.toml:31` only says `numpy>1.23.5`. The environment reads numpy arrays at
`deformable_gym/envs/floating_mia_grasp_env.py:4,91-134` and `deformable_gym/objects/bullet_object.py:7-11`.

## Fidelity contract

`driver.py` publishes two contracts:

* the class-level `fidelity` is the **fake** backend's contract: engine
  `analytic:FakeFloatingMiaGraspEnv (pure Python, no PyBullet)`, level F0 (the stand-in integrates no upstream
  dynamics), determinism `seeded` with `seed_control` `parameter`, `timestep_ms` 10.0 (the upstream 100 Hz control
  period copied as a placeholder; the fake integrates no physics), `realtime_factor` 0, clock `lockstep`, reset
  `full`, no snapshot and restore, and gaps that say the fake has no dynamics (no PyBullet step, contacts,
  deformation, friction, actuator, sensor or noise model) and was never compared with an upstream run;
* `fidelity_by_backend["sim"]` is the **real simulator's** contract: engine `pybullet`, level F1 (PyBullet
  rigid-body and deformable soft-body dynamics with contacts), determinism `none` with `seed_control` `none`
  (reset accepts and passes the seed to gymnasium's `Env.reset`, but the deployed environment uses a `FixedSampler`
  whose `sample_initial_pose` returns the fixed array without an RNG, so the seed controls no draw; the source
  states no cross-build bit-exact replay and no repeatability test exists), `timestep_ms` 1.0 (the PyBullet physics
  timestep: the 100 Hz `time_step` subsystem makes one environment step run to the next trigger, 10 physics steps of
  1 ms, and the reset pre-runs one physics step, so the first step after a reset runs 9), `realtime_factor` 0, clock
  `lockstep`, reset `full` (a default reset does not recreate the PyBullet world; only `options.hard_reset` does), no
  snapshot and restore, and gaps that say which actuator/sensor models are not validated, that no noise model is
  stated, that determinism is not established and that no physical device was compared.

The sim contract cites the pinned source in the comments beside it; the engine is PyBullet (`BulletSimulation`
connects a `pybullet_utils` BulletClient whose `stepSimulation` runs in `BulletTiming.step`), the physics timestep is
`time_delta = 0.001` s in `BaseBulletEnv` (set with `setTimeStep`), and the 100 Hz `time_step` subsystem triggers
every 10 of those steps, so `timestep_ms` is 1.0 and the 10 ms is the control period. `BaseBulletEnv.reset` pre-runs
one physics step, so the first served step after a reset runs 9 physics steps and later steps 10; a terminating step
also runs up to 50 further `time_step` triggers in `GraspEnv.calculate_reward`, so its simulated duration exceeds a
normal tick.

## Safety

Simulated R0 device: there is no hardware backend and no machine to stop. The runtime's software latch stops the
simulation after an e-stop: no step or reset is accepted until `mhs.safety.reset` clears it, and the state stays
readable.

Tags: grasping, deformable-object, reinforcement-learning, simulation, pybullet, gymnasium
