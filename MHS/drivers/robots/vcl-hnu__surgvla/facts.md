# Facts and tags for gh.vcl-hnu/surgvla — ECMReach-v0

Every fact cites its source at commit `9446d6544757830c8ad184a5faadcde5cd2e4905` in the clone
`robots/vcl-hnu/surgvla`.  The same facts are written into `driver.py` (`facts = [...]`); `reference.json` and
`REFERENCE.md` are generated from the driver, not from this page.  The upstream clone carries no LICENSE file and the
task card records `NOASSERTION` / `unknown`; the package is model-authored and unreviewed.  The fake backend is
checked here; the sim backend is declared in `driver.py` and its evidence is the orchestrator's `--backend sim` run,
not a claim made by this session.

| fact | source | ref |
|---|---|---|
| ECMReach-v0 is registered with entry point surrol.tasks.ecm_reach:ECMReach and max_episode_steps=50 | upstream_code | surrol/gym/__init__.py:43-47 |
| Importing surrol.gym executes the module-level register(...) calls; ECMReach-v0 is registered at lines 43-47 | upstream_code | surrol/gym/__init__.py:1 |
| The constructor connects a PyBullet DIRECT client unless render_mode is 'human', so the default construction opens no window | upstream_code | surrol/gym/surrol_env.py:31-42 |
| On the DIRECT path the constructor loads the eglRenderer plugin through pkgutil and p.loadPlugin | upstream_code | surrol/gym/surrol_env.py:45-48 |
| Ecm.URDF_PATH is ASSET_DIR_PATH/ecm/ecm.urdf and ASSET_DIR_PATH is the assets directory beside surrol/const.py | upstream_code | surrol/robots/ecm.py:59 |
| ASSET_DIR_PATH is os.path.join(os.path.dirname(surrol/const.py), 'assets') | upstream_code | surrol/const.py:3-4 |
| ECMReach._env_setup loads sphere/sphere.urdf from ASSET_DIR_PATH | upstream_code | surrol/tasks/ecm_reach.py:25-26 |
| setup.py passes packages=['surrol'] and declares no package_data or include_package_data, so a normal wheel installs only surrol/const.py and omits the registered subpackages and assets | upstream_code | setup.py:11-24 |
| The README installs the checkout with pip install -e . | vendor_doc | README.md:35 |
| The ECM action size is 3 | upstream_code | surrol/tasks/ecm_env.py:25 |
| The action space is a Box from -1.0 to 1.0 with one bound per action element | upstream_code | surrol/gym/surrol_env.py:77 |
| ECMReach selects the dmove action mode | upstream_code | surrol/tasks/ecm_reach.py:11 |
| In dmove mode the action is scaled by 0.01 and added to the RCM position, then sent through the ECM inverse kinematics | upstream_code | surrol/tasks/ecm_env.py:138-145 |
| The ECMReach workspace limits are ((0.45, 0.55), (-0.05, 0.05), (0.60, 0.70)) | upstream_code | surrol/tasks/ecm_reach.py:12 |
| A reset draws the goal uniformly from the workspace limits | upstream_code | surrol/tasks/ecm_reach.py:29-34 |
| The ECM starts at (0.45, 0.05, 0.70): the workspace lower x, upper y and upper z | upstream_code | surrol/tasks/ecm_reach.py:12-22 |
| The success threshold is 0.005 m: DISTANCE_THRESHOLD is 0.005 and SCALING is 1.0 | upstream_code | surrol/tasks/ecm_env.py:27-31 |
| The sparse reward is 0 on success and -1 otherwise: compute_reward is _is_success - 1 | upstream_code | surrol/tasks/ecm_env.py:73-77 |
| The observation is a Dict with the keys observation, achieved_goal and desired_goal | upstream_code | surrol/tasks/ecm_env.py:118-122 |
| ECMReach sets has_object to False, so object_pos is empty and the observation vector is the 6-value robot state | upstream_code | surrol/tasks/ecm_env.py:42-116 |
| The step returns (observation, reward, done, info) and done is always False | upstream_code | surrol/gym/surrol_env.py:109-119 |
| A reset rebuilds the scene, resamples the goal and returns the observation | upstream_code | surrol/gym/surrol_env.py:121-141 |
| EcmEnv sets the step duration to 0.1 s | upstream_code | surrol/tasks/ecm_env.py:48 |
| SurRoLEnv.step advances the simulation by step(self._duration) | upstream_code | surrol/gym/surrol_env.py:102 |
| The simulation loop calls p.stepSimulation() int(duration * 240) times, i.e. 240 physics steps per simulated second | upstream_code | surrol/utils/pybullet_utils.py:18-20 |
| The environment's seed() stores numpy's generator and returns [seed] | upstream_code | surrol/gym/surrol_env.py:160-162 |
| The goal draw uses numpy's global random generator (np.random.rand) | upstream_code | surrol/tasks/ecm_reach.py:32 |
| The ECM has 4 degrees of freedom and its end-effector link index is 4 | upstream_code | surrol/robots/ecm.py:60-62 |

## Limits

The driver declares no limit of its own.  The only bound is the environment's action space, which the Gymnasium bridge
derives from `gym.spaces.Box(-1., 1., shape=(3,))` and publishes as `action.values` with per-element limits -1.0 to
1.0; its source is `upstream_code` and its reference the clone line `surrol/gym/surrol_env.py:77`, which G4 checks.
`ticks` is bounded by the class schema at 1 to 10000 and by the bridge's `max_ticks`; `seed` is a non-negative integer.
No value is `operator_required`: this is a simulated R0 device and the action space is the complete bound.

## Fidelity contract

The class-level contract describes the delivered fake: engine `analytic:kinematic (fake.py)`, level **F0**,
determinism `seeded` with `seed_control` `parameter`, a 100 ms kinematic transition, `realtime_factor` 0, clock
`lockstep`, reset `full`, no snapshot/restore.  Its gaps say the fake has no rigid-body dynamics, contacts or inverse
kinematics, that it returns a zero orientation placeholder, and that the sim backend is declared separately.

`fidelity_by_backend["sim"]` publishes the real environment's contract: engine `pybullet`, level **F1** (the upstream
scene is a PyBullet rigid-body simulation with contacts and ECM inverse kinematics), determinism `statistical`
because the only random draw in the served code is the desired goal from numpy's global generator
(`surrol/tasks/ecm_reach.py:32`) while `seed()` stores a generator that `_sample_goal` never reads
(`surrol/gym/surrol_env.py:160-162`) and the bridge's legacy reset calls `env.seed(seed)` before `env.reset()`
(`MHS/sdk/src/mhs/bridge/gymnasium.py:2156-2175`), physics timestep 1000/240 ms
(`surrol/utils/pybullet_utils.py:18-20`), `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot/restore.
The control period is 100 ms: one `env.step` advances `_duration = 0.1` s, i.e. 24 physics steps
(`surrol/tasks/ecm_env.py:48`, `surrol/gym/surrol_env.py:102`), and one bridge tick is one `env.step`
(`MHS/sdk/src/mhs/bridge/gymnasium.py:1834-1869`).  Its gaps also record that the joints are driven by PyBullet's
position-control motor with default gains rather than a dVRK actuator model (`surrol/robots/arm.py:136-152`), that
the EGL plugin is loaded on the DIRECT path but rendering is not served
(`surrol/gym/surrol_env.py:45-48,148-158`), and that `gym.make`'s `TimeLimit` reports the 50-step limit as `done`,
which the bridge maps to `terminated` rather than `truncated` (`surrol/gym/__init__.py:43-47`,
`surrol/gym/surrol_env.py:109-119`, `MHS/sdk/src/mhs/bridge/gymnasium.py:2024-2028`).

## Safety

Simulated R0 device.  The e-stop is the runtime's software latch (no native stop exists); after it no step or reset is
accepted until `mhs.safety.reset` clears the latch, and the last observation and tick stay readable.

## Tags

surgical-robotics, laparoscopy, ecm, reach, reinforcement-learning, simulation, gymnasium, pybullet, surrol, surgvla
