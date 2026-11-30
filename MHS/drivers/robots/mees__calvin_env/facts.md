# Facts and tags for gh.mees/calvin_env

Every fact cites its source at commit `797142c588c21e76717268b7b430958dbd13bf48`: `upstream_code`
(`path/in/clone.py:LINE`) or `vendor_doc` (a text file of the clone). The same facts are written into `driver.py`
(`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| PlayTableSimEnv is a gym.Env subclass | upstream_code | calvin_env/envs/play_table_env.py:27 |
| calvin_env registers no gym or gymnasium environment id; its package `__init__` holds only version and author metadata | upstream_code | calvin_env/__init__.py:1-10 |
| The README clones the repository recursively and installs the checkout with `pip install -e .` | vendor_doc | README.md:5-12 |
| setup.py installs only the packages find_packages returns and declares no package_data | upstream_code | setup.py:40-42 |
| PlayTableScene keeps an absolute data_path as given and otherwise joins a relative one to Path(__file__).parents[2] | upstream_code | calvin_env/scene/play_table_scene.py:21-35 |
| The constructor takes bullet_time_step and control_freq (default 30) and sets action_repeat to int(bullet_time_step // control_freq) | upstream_code | calvin_env/envs/play_table_env.py:28-53 |
| The play_table_env configuration sets bullet_time_step 240.0 and control_freq 30 | upstream_code | conf/env/play_table_env.yaml:5-12 |
| initialize_bullet sets the physics timestep to 1.0 / bullet_time_step | upstream_code | calvin_env/envs/play_table_env.py:126 |
| initialize_bullet connects a DIRECT pybullet client, and the use_egl branch loads the eglRenderer plugin into it | upstream_code | calvin_env/envs/play_table_env.py:94-113 |
| The physics engine parameter deterministicOverlappingPairs is set to 1 | upstream_code | calvin_env/envs/play_table_env.py:123 |
| reset(robot_obs, scene_obs) resets the scene and robot, advances one physics step and returns get_obs() | upstream_code | calvin_env/envs/play_table_env.py:170-174 |
| seed(seed) sets np_random with gym.utils.seeding.np_random and returns [seed] | upstream_code | calvin_env/envs/play_table_env.py:176-179 |
| step(action) applies robot.apply_action(action), advances physics action_repeat times, steps the scene and returns obs, 0, False, info | upstream_code | calvin_env/envs/play_table_env.py:222-243 |
| get_camera_obs renders every camera to an rgb and a depth array | upstream_code | calvin_env/envs/play_table_env.py:181-189 |
| get_obs returns the camera observations and the robot and scene state observations | upstream_code | calvin_env/envs/play_table_env.py:191-196 |
| get_state_obs returns robot_obs from Robot.get_observation() and scene_obs from PlayTableScene.get_obs() | upstream_code | calvin_env/envs/play_table_env.py:198-213 |
| get_info returns robot_info and, when use_scene_info is set, scene_info | upstream_code | calvin_env/envs/play_table_env.py:215-220 |
| serialize returns the robot and scene state, and reset_from_storage loads a pickle file; there is no get_state/set_state pair | upstream_code | calvin_env/envs/play_table_env.py:245-264 |
| The constructor logs get_git_commit_hash(Path(calvin_env.__file__)) after the environment is loaded and the cameras are built | upstream_code | calvin_env/envs/play_table_env.py:72 |
| get_git_commit_hash opens git.Repo(search_parent_directories=True) on the package's parent, reads repo.index.diff(None) and returns repo.head.object.hexsha | upstream_code | calvin_env/utils/utils.py:113-119 |
| The replay script's headless environment configuration composes config_data_collection and instantiates cfg.env with show_gui=False, use_vr=False and use_scene_info=True | upstream_code | calvin_env/scripts/reset_env_rendered_episode.py:35-37 |
| config_data_collection selects no_cameras, calvin_scene_D and panda_longer_finger | upstream_code | conf/config_data_collection.yaml:12-16 |
| The play_table_env configuration keeps use_egl true and show_gui false | upstream_code | conf/env/play_table_env.yaml:7-11 |
| Robot.get_observation returns the tcp position, the tcp orientation, the gripper opening width, the seven arm joint states and the gripper action | upstream_code | calvin_env/robot/robot.py:181-212 |
| Robot.apply_action accepts the dict types joint_rel, joint_abs, cartesian_rel and cartesian_abs, plus a raw relative action array | upstream_code | calvin_env/robot/robot.py:245-291 |
| A sequence of length 7 is a relative cartesian action passed to relative_to_absolute | upstream_code | calvin_env/robot/robot.py:281-283 |
| The relative action scales default to max_rel_pos 0.02 and max_rel_orn 0.05 | upstream_code | calvin_env/robot/robot.py:33-34 |
| relative_to_absolute multiplies the relative position by max_rel_pos and the relative orientation by max_rel_orn | upstream_code | calvin_env/robot/robot.py:228-237 |
| The gripper action must be -1 or 1 | upstream_code | calvin_env/robot/robot.py:293-295 |
| The configured gripper joint limits are 0 to 0.04 | upstream_code | conf/robot/panda.yaml:12 |
| The panda configuration sets euler_obs true, so the tcp orientation is three Euler angles | upstream_code | conf/robot/panda.yaml:22 |
| The static camera is configured at 200 by 200 pixels | upstream_code | conf/cameras/cameras/static.yaml:7-8 |
| The gripper camera is configured at 84 by 84 pixels | upstream_code | conf/cameras/cameras/gripper.yaml:7-8 |
| The tactile camera is configured at 120 by 160 pixels | upstream_code | conf/cameras/cameras/tactile.yaml:3-4 |
| PlayTableScene.get_obs concatenates door, button, switch, light and movable-object states | upstream_code | calvin_env/scene/play_table_scene.py:152-160 |
| get_env loads the dataset's merged Hydra configuration and instantiates the environment | upstream_code | calvin_env/envs/play_table_env.py:267-286 |

Limits: on the fake, `cap.world.step.v1` publishes the open action object. The class defines no action space and the
fake sets none, so a public dictionary (`type` and `action`, `calvin_env/robot/robot.py:245-291`) passes through
unchanged. An invalid gripper command is a device fault, the same membership `robot.py:295` asserts. The sim
binding limits `action.values[6]` to -1 or 1 (`calvin_env/robot/robot.py:295`). The sim instance carries a
NumPy-backed float64 Box of shape `(7,)` with infinite bounds for the non-dictionary sequence
(`calvin_env/robot/robot.py:281-283`), so the bridge converts the vector to floats. The first six components have
no finite limit (`calvin_env/robot/robot.py:228-237`). A continuous interval would accept 0, which that assertion
rejects, and would reject a pose delta the environment accepts.
`ticks` stays the bridge range 1 to 10000. `cap.world.seed.v1` derives a non-negative seed. The device is simulated
(R0), so no limit is `operator_required` and there is no `site-limits.example.json`.

Reset: the upstream `reset(robot_obs, scene_obs)` takes initial observations, not a seed or options. The bridge's
legacy path passes a seed to `seed()` before reset. On sim, the scene retains its constructor RNG
(`calvin_env/envs/play_table_env.py:57-60,176-179`). The package advertises only that reset input. The bridge does
not forward recorded robot or scene observations. Reset restores the configured robot pose, resamples movable
objects, and leaves the last gripper command recorded (`calvin_env/robot/robot.py:143-179,202-208`). The button
keeps its press-edge history (`calvin_env/scene/objects/button.py:40-62`).

Fidelity contract (`driver.py`, `fidelity = {...}`): the fake's contract is engine `analytic:kinematic`, level **F0**
(a kinematic stand-in that does not integrate the upstream physics), determinism `seeded` with seed control `parameter`,
nominal timestep 33.33 ms (the control period the fake mirrors: 8 physics ticks of 1/240 s from
`conf/env/play_table_env.yaml:5-12`, `play_table_env.py:53` and `:126`), `realtime_factor` 0, clock `lockstep`, reset
`full`, no snapshot and restore. Its gaps say what is not modelled, that the camera arrays are 4x4 placeholders while the
configured cameras are 200x200 and 84x84 (`conf/cameras/cameras/static.yaml:7-8`, `gripper.yaml:7-8`), and that the fake
was never compared with a pybullet run.

`fidelity_by_backend["sim"]` is the real model's contract: engine `pybullet:PlayTableSimEnv`. The deployed simulator
uses PyBullet 3.2.7 (`sim.lock.json:68`); `requirements.txt:13` names PyBullet without a version. Level **F1**.
PyBullet integrates rigid bodies with contacts and friction (`play_table_env.py:129-136,235-239`;
`data/blocks/block_blue_small.urdf:4-11,22-26`). The arm and gripper use position control with configured force
limits (`conf/robot/panda.yaml:6-7,17`; `robot.py:299-329`). Physical validation is absent. Determinism kind `none`
and seed control `none`: the scene samples object poses using the constructor's generator
(`play_table_env.py:57-60`, `play_table_scene.py:25-31,45-57`, `movable_object.py:22,47-64`). Later `seed()` calls
only replace the environment's generator (`play_table_env.py:176-179`). On 2026-11-30, observations and hashes
matched for one reset and eight steps across two fresh endpoints. That measurement does not show that the requested
seed reached object sampling. `timestep_ms` is `1000.0 / 30.0`. One protocol tick is one control call of
approximately 33.333 ms, comprising eight physics steps of approximately 4.167 ms each
(`conf/env/play_table_env.yaml:5-12`, `play_table_env.py:53,126,235-243`). The physics steps inside a tick are not
counted and the step output counts control calls. The stock family publishes no operating notes for an untimed
backend. `realtime_factor` 0, clock `lockstep`. Commands advance physics
during both reset and step (`play_table_env.py:170-174`, `play_table_scene.py:131-144`, `play_table_env.py:235-239`).
The served DIRECT, non-VR path bypasses the paced VR branch (`play_table_env.py:82-113,222-243`). Reset is
`partial`. `snapshot_restore` is false: the driver configures no protocol checkpoint, and upstream offers dictionary
serialization and pickle-based reload (`play_table_env.py:245-264`). `no_cameras` leaves `rgb_obs` and `depth_obs`
empty (`conf/config_data_collection.yaml:12`, `play_table_env.py:66-71,181-189`). The unused camera configurations
are static 200x200, gripper 84x84 and tactile 120x160 (`conf/cameras/cameras/static.yaml:7-8`, `gripper.yaml:7-8`,
`tactile.yaml:3-4`). The factory assigns a NumPy-backed float64 Box of shape `(7,)` with infinite bounds. The class
defines no action space. The first six components have no finite limit (`robot.py:228-237`). The gripper must be -1
or 1 (`robot.py:295`).

Sim backend: no gym id exists (`calvin_env/__init__.py:1-10`), so `backends["sim"]` is `make_sim_env`. `pip install .`
installs only `find_packages()` and no `package_data` (`setup.py:40-42`), so the factory takes the configuration and
assets from the pinned checkout the gate mounts (the one the README's `git clone --recursive` + `pip install -e .` uses,
`README.md:5-12`), composes `conf/config_data_collection.yaml` with an absolute `data_path` override (the scene keeps an
absolute path as given and otherwise joins a relative one to `Path(__file__).parents[2]`,
`calvin_env/scene/play_table_scene.py:21-35`), and calls the installed `PlayTableSimEnv` constructor with the replay
script's headless environment configuration: `show_gui=False`, `use_vr=False`, `use_scene_info=True`
(`calvin_env/scripts/reset_env_rendered_episode.py:35-37`), scene D, the longer-finger Panda and no cameras
(`conf/config_data_collection.yaml:12-16`). `use_egl` stays true (`conf/env/play_table_env.yaml:1-12`).
The constructor's last statement logs `get_git_commit_hash(Path(calvin_env.__file__))`
(`calvin_env/envs/play_table_env.py:72`), which opens `git.Repo` and reads the index/HEAD
(`calvin_env/utils/utils.py:113-119`); a wheel or editable tree installed from a `git archive` has no repository above
it, so that lookup raises after the world, robot and cameras are built. The factory holds the object, calls its own
`__init__`, and catches only that missing-repository exception; it creates no repository, changes no `sys.path` or
`sys.modules`, copies nothing and patches nothing. The fake backend does not call this factory.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch, and the state stays readable.

## History

`driver.lock.json` records `authored_by` deepseek-v4.1-flash:1017 (run wC-043, 2026-10-30). `reviewed_by` stays
null. The same notes record the claude-opus-5-5 review of 2026-10-30 and the gpt-6 metadata reviews of 2026-11-02
and 2026-11-04.

2026-10-30, the original fake-only gate. It passed on the fake backend (`python3 -m mhs.driver check
MHS/drivers/robots/mees__calvin_env --backend fake`, evidence `contract_checked`, never an MHS-Device level). No
hardware was attached and the sim backend was not run. The step action was the open object of `cap.world.step.v1`.
`origin/main:test_driver.py:45-72` exercises the public action dictionaries and a device fault for an invalid
gripper command. No actuating limit was declared, so SAFE-014 had nothing to probe and the suite awarded CL2.

2026-11-29, the first simulator run. The simulator gate passed. The joint run did not finish successfully:
conformance, drive, MCP and the OpenAI4S stage failed, and the step did not complete.

2026-11-30, the first review and correction round, the grok-4.7 action fix. The vector and membership evidence
dates to this day: the sim step serves the length-7 float64 relative sequence `Robot.apply_action` already accepts
(`calvin_env/robot/robot.py:281-283`), and `action.values[6]` is limited to -1 or 1 (`robot.py:295`), so SAFE-014
probes that allowed set. The fix changes action decoding. It does not change the control budget or the number of
native physics iterations. That round also required `action.values` on the fake and enforced the shared gripper
limit there.

2026-11-30, the post-fix fake gate and simulator record. The fake gate passed. The joint run completed all seven
stages (environment, hello, conformance, drive, evidence, MCP and OpenAI4S). The present `sim.lock.json` is the
record of the simulator run made after the corrections (`checked_at` 2026-11-30). Two fresh endpoints matched at
one reset and eight steps. That measurement does not show that the requested seed reached object sampling.

2026-11-30, the second correction round. An independent review checked 19 sim fidelity values and gaps and found
11 values unsupported. grok-4.7 applied the corrections. `reviewed_by` stays null. OpenMHS issue 30's
control-period question applies: `timestep_ms` is the nominal period of one control call, 1000/30 ms, comprising
eight physics steps of 1/240 s. The contact-level question does not apply, because PyBullet resolves contacts. The
sim level stays F1. Physical validation is absent.

2026-11-30, the confirmation review after the second correction round. It did not object to the fidelity level or
to the tick interval. It held the package for defects of the package itself: the October 30 paragraph described
the later seven-value schema and the SAFE-014 gripper-membership check, and the fake required `action.values` and
enforced the shared gripper limit while the replacement joint-action test called only the fake object. The hold is
not an open question of OpenMHS issue 30.

2026-11-30, grok-4.7 applied this third round (`reviewed_by` stays null). The fake again publishes the open action
object and the public dictionary routes, and an invalid gripper command is a device fault. The sim backend keeps
the float64 vector and the -1 or 1 gripper limit. `sim.lock.json` is the record of the simulator run made after
the corrections.

Tags: calvin, simulation, pybullet, gym, manipulation, reinforcement-learning, world
