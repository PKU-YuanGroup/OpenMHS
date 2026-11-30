# Facts and scope for gh.soltanilara/av-aloha

Facts cite the read-only source at commit `65da5200dda9200ced58bc3dadb5345f4703d017`. The table matches the Fact declarations in driver.py and the generated reference.json. The driver installs and imports `gym_guided_vision` (`env_module`) and builds the registered `InsertPegEnv` through `backends["sim"]`; the fake remains the package's own analytic stand-in.

| Fact | Source | Ref |
|---|---|---|
| The ENVS entry for gym_guided_vision/InsertPeg-3Arms-v0 selects InsertPegEnv with num_arms=3, six cameras and 480x640 observations | upstream_code | `gym_guided_vision/gym_guided_vision/__init__.py:6-12` |
| The registry loop constructs entry points as gym_guided_vision.env followed by the ENVS class name | upstream_code | `gym_guided_vision/gym_guided_vision/__init__.py:88-91` |
| Importing gym_guided_vision runs the module-level loop that registers gym_guided_vision/InsertPeg-3Arms-v0 with entry point gym_guided_vision.env:InsertPegEnv and the num_arms 3, six-camera and 480x640 kwargs from the ENVS entry | upstream_code | `gym_guided_vision/gym_guided_vision/__init__.py:88-101` |
| The six camera names are zed_cam_left, zed_cam_right, wrist_cam_left, wrist_cam_right, overhead_cam and worms_eye_cam | upstream_code | `gym_guided_vision/gym_guided_vision/constants.py:8-15` |
| The observation space is a Dict of per-camera Box(480, 640, 3) uint8 pixels and an agent_pos Box of num_joints float64 values | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:36-85` |
| The action space is Box(-inf, inf, (num_joints,), float32) | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:87` |
| num_joints is 21 for three arms and 14 for two arms | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:60-64` |
| The physics timestep is 0.002 s and 20 physics steps make one environment step (SIM_DT 0.04 s) | upstream_code | `gym_guided_vision/gym_guided_vision/constants.py:20-23` |
| step advances the physics by SIM_PHYSICS_ENV_STEP_RATIO physics steps | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:217-218` |
| The model physics timestep is SIM_PHYSICS_DT 0.002 s and one environment step integrates the 20 SIM_PHYSICS_DT steps of SIM_PHYSICS_ENV_STEP_RATIO, a 0.04 s control period | upstream_code | `gym_guided_vision/gym_guided_vision/constants.py:20-23` |
| The environment sets the MJCF option timestep to SIM_PHYSICS_DT before building the dm_control Physics and stores it as _physics; the sim wrapper exposes that same object as physics, whose model.opt.timestep and data.time the timing declaration reads | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:54-56` |
| reset restores the physics (physics.reset) and calls forward without integrating a physics step, so the physics clock is zero after reset | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:228-249` |
| step applies six left joint targets and the left gripper, six right joint targets and the right gripper, and the seven middle joint targets when num_arms is 3 | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:203-226` |
| The gripper normalization divides by the model's ctrlrange span and the unnormalization multiplies back | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:156-161` |
| step documents the left and right gripper actions as values from 0 to 1 | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:203-207` |
| InsertPegEnv loads task_insert_peg.xml | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:417` |
| task_insert_peg.xml includes scene.xml | upstream_code | `gym_guided_vision/gym_guided_vision/assets/task_insert_peg.xml:2` |
| scene.xml includes aloha_sim.xml | upstream_code | `gym_guided_vision/gym_guided_vision/assets/scene.xml:4` |
| aloha_sim.xml includes joint_position_actuators.xml | upstream_code | `gym_guided_vision/gym_guided_vision/assets/aloha_sim.xml:381` |
| The position default classes waist, shoulder, elbow, forearm_roll, wrist_angle, wrist_rotate, wrist_1_joint, wrist_2_joint and wrist_3_joint each set a position ctrlrange | upstream_code | `gym_guided_vision/gym_guided_vision/assets/aloha_sim.xml:35-69` |
| joint_position_actuators.xml binds each left and right arm joint to those classes and each gripper to class finger, and binds the seven middle joints to waist, shoulder, elbow, forearm_roll, wrist_1_joint, wrist_2_joint and wrist_3_joint | upstream_code | `gym_guided_vision/gym_guided_vision/assets/joint_position_actuators.xml:3-25` |
| reset restores the physics, applies the fixed arm poses and open-gripper commands, calls forward and returns the observation with is_success False | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:228-249` |
| The base step always returns terminated=False and truncated=False, and reports success only in info as reward == max_reward | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:222-224` |
| InsertPegEnv sets max_reward to 4 | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:420` |
| InsertPegEnv.get_reward starts at 0, sets 1 for both gripper contacts, 2 for both gripper contacts without either table contact, 3 for peg-hole contact without either table contact, and finally 4 for pin contact | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:425-472` |
| InsertPegEnv.reset draws the peg and hole placements from the global numpy RNG with np.random.uniform after the seeded super().reset | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:474-496` |
| The environments are registered with nondeterministic=True because even seeded rendered observations differ slightly | upstream_code | `gym_guided_vision/gym_guided_vision/__init__.py:88-94` |
| close closes the passive viewer when one was opened | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:400-408` |
| SlotInsertionEnv loads task_slot_insertion.xml and sets max_reward to 4 | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:503-508` |
| SewNeedleEnv loads task_sew_needle.xml and sets max_reward to 5 | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:592-597` |
| TubeTransferEnv loads task_tube_transfer.xml and sets max_reward to 3 | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:693-698` |
| HookPackageEnv loads task_hook_package.xml and sets max_reward to 4 | upstream_code | `gym_guided_vision/gym_guided_vision/env.py:782-787` |
| The separate RealEnv imports InterbotixManipulatorXS, JointSingleCommand and rospy | upstream_code | `data_collection_scripts/real_env.py:28-30` |
| RealEnv.reset reboots gripper motors, opens and closes grippers, then moves all three arms | upstream_code | `data_collection_scripts/real_env.py:176-185` |
| The simulation assets LICENSE names Trossen Robotics and has three redistribution conditions | vendor_doc | `gym_guided_vision/gym_guided_vision/assets/LICENSE:1-16` |

## Served contract and limits

Only InsertPeg-3Arms is served. GuidedVisionEnv is the base; SlotInsertionEnv, SewNeedleEnv, TubeTransferEnv and
HookPackageEnv are separate task classes. The data_collection_scripts/real_env.py RealEnv controls physical arms
through ROS/Interbotix and its reset reboots motors and moves the arms; it is outside this R0 simulation package.

The fake copies the selected environment's 21-value unbounded Box from env.py:87, so the bridge derives no finite
bound from the space. The fake binding declares no element limits and keeps that Box. The sim binding declares one
limit per element. Joint targets cite the position ctrlrange of the actuator class `step` writes them to
(`aloha_sim.xml:37` through `:69`, reached because InsertPegEnv loads `task_insert_peg.xml`, which includes
`scene.xml`, which includes `aloha_sim.xml` and `joint_position_actuators.xml`). Gripper elements 6 and 13 cite
the 0 to 1 range at env.py:205 and env.py:207. The vector has mixed units: joint targets follow those ctrlranges
and gripper actions are normalized. The Python step writes the vector through without clipping. The sim endpoint
refuses a value outside the cited bounds before that call. The fake endpoint accepts any finite value of the
unbounded Box. The finger ctrlrange `0.002 0.037` is meters after unnormalization (`aloha_sim.xml:95`,
`env.py:160-161`) and is the finger travel after unnormalization. The sim action bound for those elements is the
documented 0 to 1 range.

## Fidelity and safety

`fidelity_by_backend` has two entries. `fake` selects analytic:av-aloha-insert-peg-fake, F0, exact determinism and
no seed control: it has fixed placeholder arm poses and pixels, no task objects and reward 0. `sim` (the real
simulator, built by `make_sim_env`) is F1. The recorded releases are MuJoCo 3.17.0 (`sim.lock.json:75`) and
dm_control 1.0.50 (`sim.lock.json:46`). `gym_guided_vision/pyproject.toml:10-11` allows mujoco `^3.2.2` and
dm-control `^1.0.22`; those lines are ranges. The engine is MuJoCo through dm_control `mjcf` (`env.py:53-56`).
Determinism is statistical (the registration sets `nondeterministic=True`, `__init__.py:92-94`, and the peg/hole
placement comes from the global numpy RNG, `env.py:482,489`). The published timestep is the model's 2 ms physics
timestep (`constants.py:20`, `env.py:54`) with a 40 ms control period of 20 physics ticks (`constants.py:20-23`,
`env.py:217-218`). Reset is full. Snapshot restore is false because this package declares no SDK checkpoint
profile. There is no wall-clock pacing. `get_obs` renders each camera with the dm_control physics renderer
(`env.py:180-190`) and `InsertPegEnv.get_reward` scores native contact pairs (`env.py:425-472`). Those are a
synthetic camera and a native contact-derived reward. Their physical calibration and noise fidelity were
unvalidated.

`timing_by_backend["sim"]` declares `physics_ticks_v1` with `control_decimation` 20, reads the MJCF
`physics.model.opt.timestep` and the dm_control clock `physics.data.time` through the wrapper's read-only
`physics` accessor to the upstream `_physics` (`env.py:54-56`), and reports reset as not integrating physics
(`env.py:228-249`). The bridge therefore counts `ticks` in physics units, requires a whole
multiple of 20, and runs exactly one native `env.step` (the 40 ms control period) per 20 ticks; the physics,
observations, action and reset are the upstream calls.

The upstream differs from the fake: InsertPegEnv places objects through the global numpy RNG and its registration
marks nondeterministic=True. Accepting a seed at the bridge does not validate upstream seed reproducibility.

The fake has no rigid-body dynamics, contacts, gravity, constraints or actuator dynamics. Its joints immediately
follow targets. Its six cameras match the upstream 480x640x3 uint8 render and are served as descriptors; the pixel
bytes are a zero placeholder, and no recorded episode was replayed against the fake. The control period is 40 ms,
lockstep with no wall-clock pacing, full reset and no snapshot/restore. The software latch freezes the fake once
in-flight work settles and refuses step, reset and seed until a safety reset; it does not stop the separate physical
RealEnv.

The sim backend is a pass-through wrapper (`_SimEnv`) around the registered environment: `reset` and `step` return
the upstream reward, terminal flags, info and observation unchanged. Each camera stays the uint8 array
`get_obs` renders (`env.py:180-190`). A uint8 image of at least 16384 elements is published as a frame descriptor
(shape, dtype and digest) instead of an inline number list. Nothing is resized, cropped or dropped. The action and
observation spaces are the upstream objects, so the bridge derives the same space. The wrapper's `close` runs the
upstream close (`env.py:400-408`, which only closes the passive viewer) and then releases the dm_control render
contexts that the upstream leaves to garbage collection; this is deterministic cleanup after the episode, not a
change to any observation or physics value.

On 2026-11-17 the documented fake-only gate was recorded. `driver.lock.json` `authored_by` is
deepseek-v4.1-flash:1017 (run retriage-drivers-1-045). `reviewed_by` stays null. The notes of that driver record a
grok-4.7 change that served the six cameras as full-size uint8 frame descriptors. On 2026-11-30 `sim.lock.json` is
the record of the gate on the real simulator (`checked_at` 2026-11-30). The sim fidelity values, the
`physics_ticks_v1` timing declaration and the per-element step limits were added that day by a commit co-authored
by Claude Fable 5.2. That author is separate from the fake-gate author. The package contains no separate saved-run
file. On 2026-11-30 a Codex review found 3 wrong values and 2 weak values. grok-4.7 applied the corrections: the
fake again returns full-size synthetic uint8 frames, the cited limits stay on the sim binding, the engine names the
recorded MuJoCo 3.17.0 and dm_control 1.0.50 releases, and the snapshot and noise gaps cite the missing checkpoint
profile and the unvalidated camera and contact reward.

`physics_ticks_v1` exposes 2 ms physics units, accepts whole groups of 20 and calls native `step` once per group
(`constants.py:20-23`, `env.py:217-218`, `MHS/sdk/docs/simulation-timing.md:26-35`). Neither open question of
OpenMHS issue 30 applies to this deployment's published tick. The model integrates rigid-body dynamics and
`InsertPegEnv.get_reward` reads native contacts (`env.py:425-472`), so the level of a model without contact
resolution does not apply. `timestep_ms` names the physics unit, so the question of a tick that is only a control
call does not apply.

The card records NOASSERTION and publish_review: required. The simulation assets carry a separate Trossen
Robotics three-clause redistribution notice; it does not establish a licence for all repository code. Publication
requires an owner licence decision. No physical device is modelled or driven.

Tags: av-aloha, aloha, gymnasium, mujoco, manipulation, insert-peg, simulation
