# Facts and tags for gh.aicrowd/real_robots

Every fact cites its source at commit `6dd5b70bad14426483e2d3ee29b3d8708d34e1ba`. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page. Two facts are
`vendor_doc` (README.md and environment.md); the rest are `upstream_code`.

| fact | source | ref |
|---|---|---|
| The REALRobot environment is a standard gym environment with a 7DoF Kuka arm, a 2DoF gripper and a table with 3 objects | vendor_doc | README.md:104-105 |
| The action is a vector of 9 joint positions in radians; the two gripper joints range from 0 to +pi/2 and are coupled so the second is at most twice the first | vendor_doc | environment.md:8-10 |
| The environment registers 18 REALRobot2020 ids and creates them through real_robots.envs:REALRobotEnv with additional_obs, objects and action_type keyword arguments | upstream_code | real_robots/__init__.py:16-28 |
| The module the bridge imports for env_id is real_robots itself: its import runs the gym.envs.registration.register loop before gym.make is called | upstream_code | real_robots/__init__.py:11-28 |
| Importing real_robots also copies real_robots/data/kuka_gripper_description into pybullet_data when that directory is absent, writing into the installed pybullet_data package | upstream_code | real_robots/__init__.py:48-67 |
| The environment imports pybullet_envs.scene_abstract and pybullet_envs.env_bases, and robot.py imports the top-level robot_bases module and pybullet_data | upstream_code | real_robots/envs/robot.py:1-3 |
| EyeCamera.renderTarget calls pybullet.getCameraImage with renderer=pybullet.COV_ENABLE_TINY_RENDERER and reshapes the 240x320 RGBA image and depth map | upstream_code | real_robots/envs/env.py:553-567 |
| Importing real_robots reaches videomaker.py, which imports cv2 and interval at module scope; OpenCV is not declared in setup.py | upstream_code | real_robots/videomaker.py:4-6 |
| REALRobotEnv defaults to render=False, objects=3, action_type='joints' and additional_obs=True | upstream_code | real_robots/envs/env.py:36-37 |
| With action_type='joints' the action space is a Dict with 'joint_command' (the 9-joint Box) and 'render' (MultiBinary(1)) | upstream_code | real_robots/envs/env.py:57-61 |
| Kuka builds a 9-element Box action space from min_joints and max_joints; the two gripper joints are limited to 0 and pi/2 | upstream_code | real_robots/envs/robot.py:58-71 |
| Each step clamps the change of a joint to at most 0.2 rad for joints 1 to 5, 0.3 rad for joints 6 and 7 and 0.1 rad for the two gripper joints | upstream_code | real_robots/envs/env.py:314-321 |
| step_joints applies the joint command, advances the Bullet scene and returns (observation, reward, done, info) | upstream_code | real_robots/envs/env.py:326-356 |
| The default reward function returns 0 for every observation | upstream_code | real_robots/envs/env.py:11-12 |
| The intrinsic phase ends after 15e6 steps and an extrinsic trial after 10e3 steps | upstream_code | real_robots/envs/env.py:32-34 |
| step_joints sets done when the timestep reaches intrinsic_timesteps or extrinsic_timesteps | upstream_code | real_robots/envs/env.py:345-352 |
| The observation dictionary carries joint_positions, touch_sensors, retina and goal, and the extended form adds depth, mask, object_positions, goal_mask and goal_positions | upstream_code | real_robots/envs/env.py:277-310 |
| The top camera image and the goal image are 240x320x3 arrays | vendor_doc | environment.md:39-40 |
| Kuka has 9 joints, 4 touch sensors and a 320 by 240 eye camera | upstream_code | real_robots/envs/robot.py:26-31 |
| The observation space declares joint_positions, touch_sensors, retina, depth, goal and, with additional_obs, mask, object_positions, goal_mask and goal_positions with the Kuka dimensions | upstream_code | real_robots/envs/robot.py:81-99 |
| The Bullet scene uses gravity 9.81, a timestep of 0.005 s and frame_skip 1 | upstream_code | real_robots/envs/env.py:202-204 |
| reset resets the simulation, sets gravity to (0, 0, -9.81), resets the timestep to 0 and returns the observation | upstream_code | real_robots/envs/env.py:206-219 |
| The installation requires gym, pybullet and numpy (plus Click, tqdm, aicrowd-api, pillow and pyinterval); it declares no serial, VISA or socket dependency | upstream_code | setup.py:24-31 |

## Limits

The driver declares no `Limit` of its own. The numeric bounds of `cap.world.step.v1` are derived by the Gymnasium
bridge from the environment's own action space: `action.joint_command` is the 9-element Box built from Kuka
`min_joints`/`max_joints` (`robot.py:58-71`, no source, with the derived ref
`action_space of the fake backend .fake:FakeREALRobotEnv`), and `action.render` is MultiBinary(1), so 0 or 1
(`env.py:57-61`). These are the environment's declared bounds, not operator-required limits. The device is simulated
(R0), and the runtime's software latch is the only stop.

## Fidelity contract

`driver.py` `fidelity = {...}` describes the **fake**: engine `pybullet:REALRobot2020`, level F0 (the fake is
kinematic: it has no rigid-body dynamics or contacts), determinism `seeded` with `seed_control` `parameter`,
timestep 5 ms (`env.py:202-204` states 0.005 s), `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot
and restore. The gaps say that the fake is a kinematic stand-in, and that the retina, depth, mask and goal arrays
are 24x32 (three channels for the images) instead of the device's 240x320x3 and 240x320 (`robot.py:30-31,86-95`).
Depth, mask and goal_mask are scalar samples of that rank, not four bytes per sample. The values are synthetic
test data. The wrapper can call legacy `env.seed()` before the unseeded native reset. Seed control of the
physics transition is unverified (`sim.py:126-141`, `env.py:206-219,326-342`). `goal_mask`
and `goal_positions` are zero arrays where the upstream extended observation has None until a goal is set
(`env.py:97-98,307-309`). The simulation is lockstep with `realtime_factor` 0, snapshots are absent, and nothing
was validated against a device.

`fidelity_by_backend["sim"]` describes the **real registered environment** that `open_sim` builds with
`gym.make`: engine `pybullet:REALRobot2020`, level F1 (rigid-body dynamics and contacts). The deployed release is
PyBullet 3.2.7. That pin is the deployment record (`sim.lock.json:36,57`); `setup.py:24-31` declares `pybullet`
without a version. Determinism is `none` / `none`: `REALRobotEnv.reset()` takes no seed argument
(`env.py:206-219`), and the wrapper can call legacy `env.seed()` before that unseeded native reset
(`sim.py:126-141`). Seed control of the physics transition is unverified (`env.py:326-342`). The saved run agreed
at all nine observations and state hashes, and that measurement is not a seed path. Timestep is 5 ms with
frame_skip 1 (`env.py:202-204`), `realtime_factor` 0, clock `lockstep`, reset `full` (the reset calls
`resetSimulation` and reloads the URDFs, `env.py:206-219`, `robot.py:120-123,165-179`), and no snapshot/restore.
The gaps also name unvalidated contacts and actuators, the synthetic camera (`env.py:553-567`), the adapter's
float32 and int32 byte packing and its refusal of samples it cannot represent (`sim.py:40-71,157-183`), frame
publication (`MHS/sdk/docs/bridges.md:290-320`), the four touch readings as the maximum qualifying contact force
at each skin patch (`robot.py:131-163`), the None goal mask and positions, and the absence of any comparison
with a device or the fake.

## Safety

Simulated R0 device. There is no hardware stop: the runtime's software latch refuses every step and reset after an
e-stop until `mhs.safety.reset` clears it, and the last observation stays readable. No hardware backend is declared
and no hardware was attached.

## Mock path

The card's preferred mock is `upstream-sim`. The fake path stays `.fake:FakeREALRobotEnv`. The fake implements
only `reset` and `step`, the two public methods of `REALRobotEnv` (gate G7), plus private helpers. The sim
backend is the callable `open_sim` in `sim.py` (gate G2 compares backends only when every entry is a string, so
`driver.lock.json` keeps the fake entry). `open_sim` imports `real_robots` (`__init__.py:11-28`), calls
`gym.make('REALRobot2020-R1J3-v0')` with the registration kwargs, and re-publishes depth and the segmentation
masks as uint8 frames of their little-endian sample bytes. The deployment record pins gym 0.23.1 and PyBullet
3.2.7 (`sim.lock.json:34,36,50,57`). The fake keeps scalar 24x32 depth, mask and goal_mask arrays.

## History

2026-10-30, the original fake-only gate. It passed on the fake backend (`python3 -m mhs.driver check
MHS/drivers/robots/aicrowd__real_robots --backend fake`, evidence `contract_checked`, never an MHS-Device level).
No hardware was attached and the sim backend was not run. `driver.lock.json` records `authored_by`
deepseek-v4.1-flash:1017, run wC-040, and `reviewed_by` null. The same notes record the claude-opus-5-5 review
of 2026-10-30 and the gpt-6 metadata reviews of 2026-11-02 and 2026-11-04.

2026-11-28, the initial sim fidelity values. deepseek-v4.1-flash:1017 authored them in the s8-20261128
simulator-fix loop: engine `pybullet:REALRobot2020`, level F1, determinism `none` / `none`, `timestep_ms` 5.0,
`realtime_factor` 0, clock `lockstep`, `snapshot_restore` false, and reset `partial`, with a gap that a later
reset was not state-identical. The package lock still names deepseek-v4.1-flash:1017 for the original driver,
and `reviewed_by` stays null.

2026-11-28, the later reset change, still deepseek-v4.1-flash:1017 in that same run. Reset was changed from
`partial` to `full` because the reset calls `resetSimulation` and reloads the URDFs (`env.py:206-219`,
`robot.py:120-123,165-179`).

2026-11-28, the first simulator run. The package was served on the real simulator. Reset and steps completed
and the run agreed at all nine observations and state hashes. On 2026-11-30 the OpenAI4S stage failed because
the MCP response exceeded the frame limit.

2026-11-30, the first correction round, the grok-4.7 frame change. `open_sim` publishes depth and the
segmentation masks as uint8 frames of their little-endian float32 and int32 sample bytes, and refuses a sample
it cannot represent. That edit also changed the fake arrays; the second round restored the scalar 24x32 depth,
mask and goal_mask arrays.

2026-11-30, the post-fix run. The saved joint report shows the simulated device served, conformance at CL3 with
the optional SAFE-028 software-latch failure, and reset plus steps completed. The two fresh endpoints agreed at
all nine observations and state hashes. Determinism stays `none`.

2026-11-30, the first fidelity review and the second correction round. The Codex review found 5 items
unsupported or wrong: the engine release, the determinism notes and the reset gap, the camera and touch gap,
the fake depth and mask arrays, and the history. grok-4.7 applied those corrections. The history written in
that round credited Claude Fable 5.2 with the sim fidelity values. `reviewed_by` stays null.

2026-11-30, the confirmation review after the second correction round. It did not object to the fidelity level
or to the tick interval. It held the package for defects of the package itself: the dated history credited
Claude Fable 5.2, while the edit log records the original declaration by deepseek-v4.1-flash:1017, and the
facts said only the fake honours a reset seed. Neither open question of OpenMHS issue 30 applies. The model
integrates rigid-body dynamics with contacts, so the question of a level without contact resolution does not
apply. One protocol tick is one environment step of frame_skip 1 at 0.005 s (`env.py:202-204`), so the question
of `timestep_ms` when a tick is a control call of several physics steps does not apply.

2026-11-30, grok-4.7 applied this third round (`reviewed_by` stays null). The initial sim fidelity values are
credited to deepseek-v4.1-flash:1017. The later reset change and the frame change are recorded separately. The
facts use the served sim gap: the wrapper can call legacy `env.seed()` before the unseeded native reset, and
seed control of the physics transition is unverified. The present `sim.lock.json` is the record of the
simulator run made after the corrections (`checked_at` 2026-11-30).

Tags: kuka, iiwa, manipulation, pybullet, reinforcement-learning, simulation, gym
