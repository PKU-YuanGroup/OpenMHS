# Facts and tags for gh.openmoss/vlabench

Every fact cites its source at commit `cf588fe60c0c7282174fe979f5913170cfe69017`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md, or a PDF page as `docs/manual.pdf:PAGE`) or
`upstream_code` (`path/in/clone.py:LINE`). The same facts are written into `driver.py` (`facts = [...]`); the
reference file is generated from the driver, not from this page.

The package serves a listed MJCF scene of the card as a `MujocoDriver`. The card's `models[0]` is the Franka panda
scene; the package serves `models[1]`, the xarm7 scene, because the panda model leaves its seven arm actuators without
a `ctrlrange` and the MuJoCo bridge would publish them as unlimited, so the gate could not build an out-of-envelope
probe for them. Every one of the xarm7 model's eight actuators states a control range. The card's entry symbol,
`VLABench.envs.dm_env:LM4ManipDMEnv`, is a dm_control composer environment wrapper, not a model file: the MuJoCo
family serves the model, not the environment, and the package neither imports nor runs the clone or its environment.
The model file and its mesh assets are read from the read-only clone; neither is copied into this package.

| fact | source | ref |
|---|---|---|
| The card's entry symbol LM4ManipDMEnv is a dm_control composer.Environment subclass that overrides reset and step | upstream_code | VLABench/envs/dm_env.py:7-41 |
| The card lists the xarm7 scene as models[1]: its root is '<mujoco model="xarm7 scene">' and it includes xarm7.xml | upstream_code | VLABench/assets/robots/xarm7/scene.xml:1-2 |
| The xarm7 model root is '<mujoco model="xarm7">' and its compiler sets autolimits=true | upstream_code | VLABench/assets/robots/xarm7/xarm7.xml:1-2 |
| The robot config maps the xarm robot to xarm7/xarm7.xml and gives it 8 default_qpos values | upstream_code | VLABench/configs/robot_config.json:8-12 |
| The model sets no option timestep: its <option> element carries only integrator=implicitfast | upstream_code | VLABench/assets/robots/xarm7/xarm7.xml:4 |
| The model has 8 actuators: act1 to act7 on the seven arm joints and a gripper actuator on the split tendon | upstream_code | VLABench/assets/robots/xarm7/xarm7.xml:171-180 |
| The default class xarm7 states a general ctrlrange of -6.28319 to 6.28319 for the arm actuators | upstream_code | VLABench/assets/robots/xarm7/xarm7.xml:30-33 |
| act2 states ctrlrange -2.059 to 2.0944, act4 -0.19198 to 3.927, act6 -1.69297 to 3.14159 and the gripper 0 to 255 | upstream_code | VLABench/assets/robots/xarm7/xarm7.xml:173-179 |
| The model has 13 hinge joints: joint1 to joint7, the left and right driver, finger and inner-knuckle joints | upstream_code | VLABench/assets/robots/xarm7/xarm7.xml:64-136 |
| The gripper tendon couples the left and right driver joints with coef 0.5 | upstream_code | VLABench/assets/robots/xarm7/xarm7.xml:158-161 |
| The scene adds a floor plane and a cylindrical pad to the xarm7 model | upstream_code | VLABench/assets/robots/xarm7/scene.xml:19-22 |
| The env factory loads the robot from robot_config and constructs LM4ManipDMEnv(task, time_limit, reset_wait_step) | upstream_code | VLABench/envs/__init__.py:42-54 |

Limits: the bridge derives the `cap.world.step.v1` input `action.ctrl` from the model itself (one interval per
actuator, `actuator_ctrlrange`, with `autolimits="true"` inferring the limited flag from a stated range), so no
`operator_required` bound is needed and no limit number is written by this package. The eight intervals in the
reference are the model's own values, cited above; the reference they carry is the model path plus
`:actuator_ctrlrange`, not a line of the clone.

Fidelity: `driver.py` publishes two contracts. The class-level `fidelity` is the fake backend's own F0 contract: the
fake is a stand-in for the MuJoCo library (`fake.py`), not MuJoCo. It parses the scene's MJCF, expands the include of
`xarm7.xml`, resolves the default classes for the actuator control ranges and counts the joints, but its integration
is a placeholder first-order motion of each actuated joint toward its control target; it loads no mesh, resolves no
contact, tendon or equality constraint and has no actuator or sensor dynamics. The model sets no
`<option timestep>` (`xarm7.xml:4`), so the stand-in uses 0.002 s as a placeholder for the MuJoCo library default and
its `timestep_ms` (2 ms) is that stand-in value, not a measurement. `fidelity_by_backend["sim"]` is the real
simulator's contract: the clone requires `mujoco` (`setup.py:7-13`, line 10)
and its xarm7 scene is MJCF (`scene.xml:1-2`, `xarm7.xml:1`); the SDK MuJoCo bridge loads that scene and steps it
with `mujoco.mj_step` (`MHS/sdk/src/mhs/bridge/mujoco.py:160-181,546-568`), at F1 because the MJCF declares rigid
bodies, contacts, joints and actuators (`xarm7.xml:1-2`, `:30-33`, `:64-136`, `:171-180`; `scene.xml:19-22`). The clone
has no seed control for that physics: its only seeding code is the evaluation loop's `np.random.seed(seed)` and
`random.seed(seed)` with seed default 42 (`VLABench/evaluation/evaluator/base.py:111,122-124`), while the served
bridge reset is `mj_resetData` + `mj_forward` and does not use the reset input's seed
(`MHS/sdk/src/mhs/bridge/mujoco.py:522-529`; the upstream environment reset also takes no seed,
`VLABench/envs/dm_env.py:19-30`); the sim contract therefore declares determinism `none`/`none`. The pinned source
states no physics timestep: `xarm7.xml:4` sets only `integrator="implicitfast"` and no `<option timestep>`, and
`scene.xml:1-24` has none either; the sim contract therefore publishes `timestep_ms` 0 (not stated) and the bridge
reports the effective `model.opt.timestep` (`MHS/sdk/src/mhs/bridge/mujoco.py:179-181,496`). The upstream task's
control period is `physics_timestep * NUM_SUBSTEPS` with `NUM_SUBSTEPS = 100`
(`VLABench/tasks/dm_task.py:25,62`), a 100-substep control period, not the integration step, and it is listed as a
gap. `realtime_factor` is 0 and the clock is lockstep because the served `mj_step` never sleeps
(`MHS/sdk/src/mhs/bridge/mujoco.py:546-568`); the reset is full (`mj_resetData` + `mj_forward`, `:522-529`) and
snapshot/restore is the bridge's MuJoCo integration-state checkpoint (`:608-617,785-812`). The sim gaps also state
that the dm_control environment, its rgb/depth/segmentation/point-cloud observations, the task scene and random
layout, the environment's seed and reset-wait behaviour, and a physical xArm were not served or compared. MuJoCo was
not importable where the fake gate ran (no network, no pip), so no fake trajectory was compared with the real engine.

NOT COVERED: the dm_control environment's `rgb`, `depth`, `segmentation` and point-cloud observation arrays
(`VLABench/envs/dm_env.py:118-160`), the task scene, the reset wait steps and the random layout of
`LM4ManipDMEnv`; this package serves the xarm7 model's `qpos`/`qvel`/`ctrl` state and the `cap.world.step.v1` /
`cap.world.reset.v1` contract, not the environment.

Tags: vlabench, xarm7, manipulation, mujoco, simulation, robot
