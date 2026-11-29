# Facts and tags for gh.uoe-agents/skill-aware-panda-gym

Every fact cites its source at commit `4910d3733da4df60991d5cd82e839e5eb16e6b74`: `vendor_doc` (a text file of the
clone such as README.md) or `upstream_code` (`path/in/clone.py:LINE`). The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The project is the modified Panda-gym benchmark for evaluating skill-aware reinforcement-learning algorithms | vendor_doc | README.md:2 |
| The documented use is gym.make('PandaSkillAware-v3', render_mode='rgb_array', friction=1.0, mass=1.0) followed by reset() and step(action), which returns observation, reward, terminated, truncated and info | vendor_doc | README.md:20-26 |
| info['state'] is one of push, roll, pick and down | vendor_doc | README.md:27 |
| PandaSkillAware-v3 is registered with entry point skill_aware_panda_gym.envs:PandaPushEnv and max_episode_steps=50 | upstream_code | skill_aware_panda_gym/__init__.py:7-11 |
| The register call for PandaSkillAware-v3 is at module level, so the id is in the gymnasium registry only after skill_aware_panda_gym is imported | upstream_code | skill_aware_panda_gym/__init__.py:6-11 |
| PandaPushEnv is a RobotTaskEnv task environment | upstream_code | skill_aware_panda_gym/envs/__init__.py:70 |
| PandaPushEnv builds PyBullet with the requested render mode and renderer and a Panda robot in that simulation, with block_gripper=False and base_position [-0.6, 0.0, 0.0] | upstream_code | skill_aware_panda_gym/envs/__init__.py:107-108 |
| control_type selects end-effector control ('ee', the default) or joint control ('joints') | upstream_code | skill_aware_panda_gym/envs/__init__.py:76-77 |
| friction and mass are constructor arguments that default to 1.0 | upstream_code | skill_aware_panda_gym/envs/__init__.py:104-105 |
| set_obs_friction_mass writes the mass to the object body with changeDynamics and the lateral friction to the table body | upstream_code | skill_aware_panda_gym/envs/__init__.py:125-130 |
| The task wrapper's defaults are distance_threshold 0.05, goal_xy_range 0.3, goal_z_range 0.11, obj_xy_range 0.3 and object_height 1.0 | upstream_code | skill_aware_panda_gym/envs/__init__.py:24-28 |
| The environment constructs the task with the requested object_height and goal_z_range=0.0 | upstream_code | skill_aware_panda_gym/envs/__init__.py:109 |
| get_state labels the object 'pick' when it is above 0.021 with no table contact and both finger contacts, 'roll' when it is above 0.021 otherwise, 'push' when it is between 0.019 and 0.21, and 'down' otherwise | upstream_code | skill_aware_panda_gym/envs/__init__.py:141-153 |
| PandaPushEnv.step applies the action, advances the simulation once, sets truncated=False, and returns the five-value Gymnasium result with info['state'] | upstream_code | skill_aware_panda_gym/envs/__init__.py:155-166 |
| The installation requirements are gymnasium>=0.26, pybullet, numpy, scipy and panda-gym, with no serial, VISA or vendor-SDK dependency | upstream_code | setup.py:23 |

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the environment
(`Box` with per-element bounds; the class's `action.values` limit has no source and the derived ref
`action_space of the fake backend .fake:FakePandaPushEnv`). The clone does not state that space: it is built by
panda-gym's `Panda` class in the external dependency, so this page does not claim it as a sourced limit, and the fake's
Box is test data (`fake.py` marks it `# placeholder`). The device is simulated (R0), so no limit is `operator_required`
and no site-limits overlay exists.

Sim path: `env_module = "skill_aware_panda_gym"` makes the bridge import that module before `gymnasium.make`. The
import runs `register(id="PandaSkillAware-v3", ...)` (`skill_aware_panda_gym/__init__.py:6-11`). The registration
passes no constructor kwargs, so `gym.make("PandaSkillAware-v3")` uses `PandaPushEnv`'s defaults
`render_mode="rgb_array"`, `renderer="Tiny"`, `friction=1.0` and `mass=1.0`
(`skill_aware_panda_gym/envs/__init__.py:92-95`, `:104-107`). Those match the documented call (`README.md:15-20`).
The `fake` backend does not use `env_module`.

Fidelity contracts (`driver.py`): the class-level `fidelity` is the FAKE backend's contract. `fake.py` is a pure
Python kinematic stand-in that never calls PyBullet and is F0; its engine is
`analytic:skill_aware_panda_gym.fake:FakePandaPushEnv`, determinism `seeded` with `seed_control` `parameter`
(Python's `random.Random`, so one seed does not match the simulator), `timestep_ms` 0 because it models no simulated
time, `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore, and gaps that say it has no
dynamics and was never compared with the upstream environment. `fidelity_by_backend["sim"]` is the REAL simulator's
own complete contract: the clone constructs panda-gym's PyBullet simulation (`skill_aware_panda_gym/envs/__init__.py:16`,
`:107`) and advances it once per step (`:157`), so engine `pybullet` and level F1 (rigid-body dynamics with contacts;
the arm is position-controlled with fixed joint forces, and no actuator dynamics, sensor or noise model is declared
beyond those forces, so F2 is not claimed). Determinism is `none` with `seed_control` `parameter`: `reset(seed)` reseeds
the task's numpy generator (panda-gym 3.0.7 `panda_gym/envs/core.py:276-280`) and the clone's object and goal draws use
it (`skill_aware_panda_gym/envs/__init__.py:59`, `:66`), but the Gymnasium bridge's state hash counts the episode and
tick (`MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397`, `:1862`), so successive seeded resets of one endpoint do not
produce identical state hashes and no replay equality is claimed. `timestep_ms` is 2 ms, the physics step set by
`setTimeStep(1/500)` (panda-gym 3.0.7 `panda_gym/pybullet.py:54-55`); one bridge tick is one `PandaPushEnv.step`, which
runs 20 substeps (`panda_gym/pybullet.py:28`, `:66-69`), so the control period is 40 ms (`panda_gym/pybullet.py:61-64`)
and the gaps state it. `realtime_factor` 0 (the step loop does not sleep), clock `lockstep`, reset `full` (the robot
and task reset, not a PyBullet `resetSimulation`), and no snapshot/restore (the clone's `get_state` returns a skill
label, and panda-gym's save/restore use PyBullet state ids). The sim gaps say the source states no wall-clock duration
or replay equality, no physical Panda was compared (so F3 is not claimed), and the fake is a separate F0
stand-in.

Safety: simulated R0 device. The e-stop is the runtime's software latch (the upstream environment exposes no native
stop); after it no step or reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no
operator for that), and the state stays readable.

Tags: panda, franka, push, pybullet, reinforcement-learning, simulation, gymnasium, skill-aware
