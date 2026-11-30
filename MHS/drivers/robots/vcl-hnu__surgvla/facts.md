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
determinism `seeded` with `seed_control` `parameter`, timestep 1000/240 ms, `realtime_factor` 0, clock
`lockstep`, reset `full`, no snapshot/restore.  Its gaps say the fake has no rigid-body dynamics, contacts or inverse
kinematics, that one fake step is a kinematic transition and does not model the 24 physics substeps, that it returns
a zero orientation placeholder, and that the sim backend is declared separately.

`fidelity_by_backend["sim"]` publishes the real environment's contract: engine `pybullet 3.2.7` (the recorded
deployment, `sim.lock.json:35` and `:62`; `setup.py:16` only requires `pybullet>=3.0.7`), level **F1** (PyBullet
rigid-body dynamics with ECM link collision geometry and a ground plane). Goal contact, tissue contact and hardware
calibration are outside the model: the goal sphere is visual-only (`surrol/assets/sphere/sphere.urdf:7-20`) and the
robot is loaded with no self-collision flag (`surrol/robots/arm.py:56-60`). Determinism is `none`. The reset goal is
a uniform draw (`surrol/tasks/ecm_reach.py:29-34`). Reusing a reset seed does not fix the goal draw, because `seed()`
stores a generator `_sample_goal` never reads (`surrol/gym/surrol_env.py:160-162`). The supplied run is a
two-endpoint comparison, and FID-019's five-run distribution test is missing, so `statistical` is not claimed. The
physics timestep is 1000/240 ms, the Bullet server default `m_physicsDeltaTime(1./240.)`
(PhysicsServerCommandProcessor.cpp:1749 of the PyBullet 3.2.7 tree). A tick is one control call of 24 of those steps,
and `timestep_ms` is that 100 ms control period (`surrol/tasks/ecm_env.py:47-48`,
`surrol/utils/pybullet_utils.py:18-20`, `surrol/gym/surrol_env.py:102`). The stock family publishes no operating notes for an untimed backend. The physics steps inside a tick are not counted and the step output counts control ticks:
the constructed environment stores `_duration` and `cid` and has no readable physics clock
(`surrol/gym/surrol_env.py:39-42`, `:91`), and construction and reset each integrate 60 warm-up steps (`step(0.25)`
at `surrol/gym/surrol_env.py:72-75` and `:121-135`). Reaching the 50-step limit can shorten a multi-tick request
(`surrol/gym/__init__.py:43-47`, `MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282`). `timing_by_backend` is not declared. `realtime_factor` is 0 and
the clock is `lockstep`. Reset is `partial`: native physics is rebuilt while the goal-ID list persists and grows
(`surrol/gym/surrol_env.py:67`, `surrol/tasks/ecm_reach.py:24-39`). There is no snapshot/restore. The gaps also
record that the joints are driven by PyBullet's position-control motor with default gains rather than a dVRK
actuator model (`surrol/robots/arm.py:136-152`), that the EGL plugin is loaded on the DIRECT path but rendering is
not served (`surrol/gym/surrol_env.py:45-48,148-158`), and that `gym.make`'s `TimeLimit` reports the 50-step limit
as `done`, which the bridge maps to `terminated` rather than `truncated` (`surrol/gym/__init__.py:43-47`,
`surrol/gym/surrol_env.py:109-119`, `MHS/sdk/src/mhs/bridge/gymnasium.py:2024-2028`).

On 2026-10-30 the original gate was fake-only: `gym.make('ECMReach-v0')` was not run. The first simulator run was
recorded on 2026-11-29. The first review and correction round on 2026-11-29 re-verified `fidelity_by_backend["sim"]`:
deepseek-v4.1-flash:1017 kept 13 values, corrected 3 and turned 0 into gaps, and an independent review found 6 values
unsupported, which grok-4.7 corrected. The confirmation review of 2026-11-29 held this package for an open question of
the specification, `timestep_ms` when a tick is a control call. The question is filed as OpenMHS issue 30 and is not
decided. The package declares what recorded packages on main declare (F1 with the contact gap; `timestep_ms` 100, the
control period of 24 physics steps of 1000/240 ms, with both numbers in the sim gaps), which leaves FID-015's sentence
"`timestep_ms` MUST name the physics timestep" unmet. grok-4.7 applied that second round, which had published both
numbers in the profile and step notes. A later confirmation review on 2026-11-29 did not object to the fidelity level
or the tick interval. It held the package because `driver.py` overrode `_fill_model` to publish those notes, contrary
to `MHS/spec/driver-profile.md:56`, and because the timing gap did not state that reaching the 50-step limit can
shorten a multi-tick request. The same review asked to retarget the Bullet initializer from
PhysicsServerCommandProcessor.cpp:1749 to :1648; at the linked commit that line is `#ifdef USE_DISCRETE_DYNAMICS_WORLD`
and `m_physicsDeltaTime(1. / 240.)` remains at line 1749, so that citation was not changed. grok-4.7 applied this
third round on 2026-11-29 by deleting the override and stating the shortened multi-tick request in the sim gaps. The
present `sim.lock.json` is the record of the simulator run made after the corrections.

## Safety

Simulated R0 device.  The e-stop is the runtime's software latch (no native stop exists); after it no step or reset is
accepted until `mhs.safety.reset` clears the latch, and the last observation and tick stay readable.

## Tags

surgical-robotics, laparoscopy, ecm, reach, reinforcement-learning, simulation, gymnasium, pybullet, surrol, surgvla
