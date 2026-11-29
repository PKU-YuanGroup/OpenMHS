# Facts and tags for gh.myohub/myosuite

Every fact cites its source at commit `2d08f42dfec85278566c95b1d09f5bd67662b3d6`. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| Importing myosuite.envs.myo.tasks.challenge runs the module-level _reg call that registers myoChallengeBaodingP1-v1; register_env then calls gymnasium.register | upstream_code | myosuite/envs/myo/tasks/challenge/__init__.py:500 |
| register_env passes the id, entry point and step limit to gymnasium.register | upstream_code | myosuite/core/registry.py:146 |
| myoChallengeBaodingP1-v1 is registered with entry point BaodingEnv, model hand/myohand_baoding.xml and max_episode_steps=200 | upstream_code | myosuite/envs/myo/tasks/challenge/__init__.py:501-505 |
| The normalized action space is a symmetric Box from -ones to +ones with one value per actuator | upstream_code | myosuite/envs/myo/tasks/challenge/baoding.py:202-209 |
| The default observation keys are hand_pos, object1_pos, object1_velp, object2_pos, object2_velp, target1_pos, target2_pos, target1_err and target2_err | upstream_code | myosuite/envs/myo/tasks/challenge/baoding.py:66-75 |
| act (the muscle activations) is appended to the observation when the model has muscle actuators | upstream_code | myosuite/envs/myo/tasks/challenge/baoding.py:197-200 |
| hand_pos is qpos[:-14], the hand coordinates before the two balls' free joints; the ball velocities are qvel[-12:-9] and qvel[-6:-3] times the control timestep | upstream_code | myosuite/envs/myo/tasks/challenge/baoding.py:279-283 |
| target1_err and target2_err are the target position minus the ball position | upstream_code | myosuite/envs/myo/tasks/challenge/baoding.py:288-289 |
| The observation space is an unbounded Box: the observations are physical quantities with no common bound and are not clipped | upstream_code | myosuite/envs/gymnasium_env.py:466-479 |
| step returns the Gymnasium five-tuple and always passes False for truncated; the TimeLimit wrapper owns the step limit | upstream_code | myosuite/envs/gymnasium_env.py:535-542 |
| reset restores qpos and qvel from the initial state and returns the observation | upstream_code | myosuite/envs/myo/tasks/challenge/baoding.py:505-515 |
| The episode is done when a ball's height is below the constructor option drop_th | upstream_code | myosuite/envs/myo/tasks/challenge/baoding.py:313-327 |
| The MuJoCo model timestep is 0.0025 s | upstream_code | myosuite/envs/myo/assets/hand/myohand_baoding.xml:14 |
| The control timestep is the model timestep times frame_skip | upstream_code | myosuite/envs/myo/tasks/challenge/baoding.py:141 |
| The baoding scene adds one free joint for each of the two balls, after the hand body | upstream_code | myosuite/envs/myo/assets/hand/myohand_baoding.xml:22-31 |

## Limits

The driver declares no Limit of its own. The action bound is derived from the environment's action space by the
Gymnasium bridge: with `normalize_act` each actuator's action lies in the symmetric interval from -1 to +1, and the bridge publishes
that Box as the per-element limits of `cap.world.step.v1` (`action.values`). The `ticks` bound (at least 1, at most
`max_ticks`) is the bridge's own. The device is simulated R0, so no bound is `operator_required` and there is nothing
for an operator overlay to narrow. The fake's `action_space` and `observation_space` sizes are test data marked
`# placeholder`; the real sizes come from the model's actuator block and the hand body's hinge joints plus the two balls'
free joints.

## Fidelity contract

`driver.py` declares two contracts, one per implementation. The class-level `fidelity` is the fake backend's (spec
05-fidelity FID-002): engine `analytic:myosuite-baoding-stand-in`, level F0 (kinematic stand-in, no dynamics),
determinism `seeded` with `seed_control` `parameter`, timestep 25 ms (the model timestep 0.0025 s times the
`frame_skip` default 10), lockstep clock, full reset, no snapshot or restore. Its gaps state that no MuJoCo
integration, contacts, tendons, muscles or actuator forces are modelled, that the observation values are placeholders
with the real shape, that the fake was never compared with upstream, and that the `sim` backend is the separate real
implementation rather than this stand-in.

`fidelity_by_backend["sim"]` is the real simulator's own contract. The engine is `mujoco`: `mujoco.mj_step` advances
the model (`myosuite/envs/gymnasium_env.py:510`), and the hand's 39 actuators are MuJoCo muscle actuators
(`myosuite/envs/myo/assets/hand/assets/myohand_assets.xml:499-538`). The level is F1: the step integrates the hand and
the two free-joint balls with rigid contacts, but no sensor or noise model is active, so F2 is not claimed.
Determinism is `none` with `seed_control` `parameter`: `reset(seed)` calls `gymnasium.Env.reset` at
`myosuite/envs/myo/tasks/challenge/baoding.py:502`, and `reset_task` draws from the seeded `np_random` at `:509` and
`:348-415`, but the registered P1 passes fixed goal ranges and no object mass/size/friction range
(`myosuite/envs/myo/tasks/challenge/__init__.py:504-510`; `baoding.py:99-101`), so those draws are constant and the
seed does not change the native trajectory. The bridge's `cap.world.seed.v1` stores the seed for the next reset
(`MHS/sdk/src/mhs/bridge/gymnasium.py:1427-1436` and `:1796-1802`). No seeded MHS determinism is claimed: the
Gymnasium bridge state hash includes the episode counter
(`MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397`), which reset increments (`:1862`), so successive resets of one
endpoint with the same seed do not produce identical state hashes.

`timestep_ms` is 2.5, the MuJoCo physics integration step: `model.opt.timestep` is 0.0025 s
(`myosuite/envs/myo/assets/hand/myohand_baoding.xml:14`) and the served registration passes no `frame_skip`
(`myosuite/envs/myo/tasks/challenge/__init__.py:504-510`). The environment default `frame_skip` 10
(`myosuite/envs/myo/tasks/challenge/baoding.py:93`) is the repeat: one environment step advances 10 physics substeps
(`myosuite/envs/gymnasium_env.py:509-510`), so the control period is 25 ms (computed at `baoding.py:141`). The driver
declares no `timing_by_backend` physics-tick accounting, so a `cap.world.step.v1` tick is one control step, not one
2.5 ms physics step. `realtime_factor` is 0 because the step is synchronous and never sleeps; the upstream states no
realtime factor or wall-clock step duration. `clock` is `lockstep` because only commands advance `data.time`, `reset`
is `full` because `mj_resetData` is called and the initial qpos/qvel are restored (`baoding.py:505-507`), and
`snapshot_restore` is false because the environment has no `get_state` (the `set_state` at `gymnasium_env.py:639` is
not a checkpoint profile). The gaps state the rigid contacts, the unvalidated muscle model, the missing sensor/noise
model, the physics/control timestep distinction, the absence of wall-clock pacing and the absence of a physical-device
comparison.

The `sim` backend does not list a factory. The bridge imports `env_module`
(`myosuite.envs.myo.tasks.challenge`) and then calls `gymnasium.make("myoChallengeBaodingP1-v1")`. That import runs
`_reg` at `myosuite/envs/myo/tasks/challenge/__init__.py:500-511`, and `register_env` calls `gymnasium.register` at
`myosuite/core/registry.py:146`. `import myosuite` does the same registration: `register_all_envs` imports the
challenge package (`myosuite/__init__.py:83`) and is called at module scope (`myosuite/__init__.py:123`). The
registration already supplies `model_path`, `normalize_act` and the goal ranges, so the driver adds no `env_kwargs`.

## Safety

A simulated R0 device. The e-stop is the runtime's software latch: after it no step or reset is accepted until
`mhs.safety.reset` clears the latch, and the last observation stays readable. There is no hardware stop path because
there is no hardware backend.

Tags: baoding, musculoskeletal, reinforcement-learning, simulation, gymnasium, myosuite
