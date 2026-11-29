# Facts and tags for gh.sanan222/lecasa

Every fact cites its source at commit `7dc0f63c0fc1519226262f0cc8cf48c6343043c0`: `vendor_doc` (a text file of the
clone) or `upstream_code` (an MJCF or Python file of the clone). The same facts are written into `driver.py`
(`facts = [...]`); the reference file is generated from the driver, not from this page.

## Model served

The package serves the card's robot model, `src/robot/so101_simplified.xml` (`models[1]`), the MJCF file that
`src/main.py:231` resolves and passes to the task controller as `robot_xml_path`. The STL files it names are in the
clone, under `src/robot/assets`.

The card's scene model `configs/kitchen_configs/kitchen_robot_scene.xml` (`models[0]`) is a RoboCasa kitchen export.
Its `<asset>` block names mesh and texture files by absolute Windows paths such as
`C:\Users\sanan\...\robocasa\models\assets\...` (first at line 8), and those files are not part of the clone, so the
scene is not self-contained. It is therefore not served. The scene embeds the same six SO101 position actuators
(scene line 344), so the control contract of the two models agrees.

The sim backend does not call `MjModel.from_xml_path` on the robot file. The compiler sets `meshdir="assets"`
(`src/robot/so101_simplified.xml:3`) and each mesh `file` is already `assets/<name>.stl` (`:127-139`). A path load
prefixes `meshdir`, so it looks for `src/robot/assets/assets/<name>.stl`, and those paths are not in the clone. The
STLs are `src/robot/assets/<name>.stl`. The teleoperator loads the robot through `MujocoXML(robot_xml_path)`
(`src/tasks/teleoperator.py:111`). That constructor calls `resolve_asset_dependency` (`src/mujoco_utils/mujoco_xml.py:90`),
which joins a relative mesh file with the XML file's directory and stores the absolute path (`:116-120`). An absolute
mesh file is not prefixed by `meshdir`. `model_xml` is that same file with those thirteen paths made absolute. Joints,
actuators and the other attributes are unchanged. `_model_name` still returns `src/robot/so101_simplified.xml`, so the
derived ctrl limit stays `src/robot/so101_simplified.xml:actuator_ctrlrange`.

## Facts

| fact | source | ref |
|---|---|---|
| The LeCasa README describes the project as a Real2Sim2Real platform for joint-level teleoperation, dataset collection, Vision-Language-Action policy training and evaluation in both simulation and real robots | vendor_doc | README.md:3 |
| The README says the work focuses on single- and multi-stage tasks in RoboCasa kitchen environments using the SO101 arm, with policies trained through the LeRobot framework | vendor_doc | README.md:4 |
| main.py resolves the robot model from src/robot/so101_simplified.xml and passes it to the task controller as robot_xml_path | upstream_code | src/main.py:231-247 |
| The model file declares '<mujoco model="so101_simplified">' | upstream_code | src/robot/so101_simplified.xml:2 |
| The model compiler declares angle='radian', meshdir='assets' and autolimits='true', so its joint ranges are radians and a range implies the limit | upstream_code | src/robot/so101_simplified.xml:3 |
| Each mesh asset names its file as assets/<name>.stl, from assets/waveshare_mounting_plate_so101_v2.stl through assets/base_so101_v2.stl | upstream_code | src/robot/so101_simplified.xml:127-139 |
| MujocoXML.__init__ calls resolve_asset_dependency after parsing the MJCF file | upstream_code | src/mujoco_utils/mujoco_xml.py:90 |
| MujocoXML.resolve_asset_dependency joins a relative mesh file with the directory of the XML file and stores that absolute path | upstream_code | src/mujoco_utils/mujoco_xml.py:116-120 |
| The teleoperator loads the robot MJCF with MujocoXML(self.robot_xml_path) | upstream_code | src/tasks/teleoperator.py:111 |
| The default joint class sets damping 0.60, frictionloss 0.052 and armature 0.028 | upstream_code | src/robot/so101_simplified.xml:6 |
| The default geom class sets contype 0, conaffinity 0 and friction '2.0 0.8 0.3' | upstream_code | src/robot/so101_simplified.xml:7 |
| The base body is at the origin with quat '1 0 0 0' | upstream_code | src/robot/so101_simplified.xml:13 |
| shoulder_pan is a hinge joint with range -1.9198621771937616 to 1.9198621771937634 rad and damping 0.60 | upstream_code | src/robot/so101_simplified.xml:29 |
| shoulder_lift is a hinge joint with range -1.7453292519943224 to 1.7453292519943366 rad and damping 0.60 | upstream_code | src/robot/so101_simplified.xml:47 |
| elbow_flex is a hinge joint with range -1.69 to 1.69 rad and damping 0.60 | upstream_code | src/robot/so101_simplified.xml:59 |
| wrist_flex is a hinge joint with range -1.6580628494556928 to 1.6580627293335335 rad and damping 0.60 | upstream_code | src/robot/so101_simplified.xml:77 |
| wrist_roll is a hinge joint with range -2.7438472969992493 to 2.841206309382605 rad and damping 0.60 | upstream_code | src/robot/so101_simplified.xml:93 |
| gripper is a hinge joint with range -0.17453297762778586 to 1.7453291995659765 rad and damping 0.60 | upstream_code | src/robot/so101_simplified.xml:111 |
| The model has six position actuators named shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll and gripper; each sets kp 17.8, forcerange -3.35 to 3.35 and a ctrlrange that rounds its joint range to five decimals | upstream_code | src/robot/so101_simplified.xml:157-162 |
| The model's equality section is empty | upstream_code | src/robot/so101_simplified.xml:165 |
| Eight collision geoms override the default contype 0/conaffinity 0 with contype 1 and conaffinity 1, from the under_arm mesh through the moving jaw | upstream_code | src/robot/so101_simplified.xml:64-116 |
| The model file has no <option> element, so it states no timestep and MuJoCo's library default applies | upstream_code | src/robot/so101_simplified.xml:1-165 |
| The teleoperator constructor takes port, calibration_file, robot_xml_path, layout_id, style_id, task_name and fps=30, and derives control_freq and control_period from fps | upstream_code | src/tasks/teleoperator.py:39-56 |
| Each teleoperation loop applies the mapped ctrl, calls mujoco.mj_step ten times per control step and then sleeps to the control period | upstream_code | src/tasks/teleoperator.py:655-672 |
| reset_environment calls mj_resetData, reapplies object placements and sets the initial robot pose | upstream_code | src/tasks/teleoperator.py:472-483 |
| MjSim.step calls mujoco.mj_step | upstream_code | src/mujoco_utils/mujoco_sim.py:251-253 |
| MjSim.get_state and set_state capture and restore time, qpos and qvel | upstream_code | src/mujoco_utils/mujoco_sim.py:263-277 |
| The kitchen environment takes seed=None by default and constructs np.random.RandomState(seed) | upstream_code | src/tasks/kitchen_simple.py:47-61 |

## Limits

The bridge derives the `cap.world.step.v1` input `action.ctrl` from the model itself: one interval per actuator from
`actuator_ctrlrange` (`src/robot/so101_simplified.xml:157-162`). With `autolimits="true"` (`:3`) the explicit
`ctrlrange` of each position actuator is limited, and the six intervals are:

| actuator | ctrlrange (rad) |
|---|---|
| shoulder_pan | -1.91986 .. 1.91986 |
| shoulder_lift | -1.74533 .. 1.74533 |
| elbow_flex | -1.69 .. 1.69 |
| wrist_flex | -1.65806 .. 1.65806 |
| wrist_roll | -2.74385 .. 2.84121 |
| gripper | -0.17453 .. 1.74533 |

The class source is `upstream_code` and the reference is the model file, so no driver-declared or
`operator_required` bound is needed; there is no `site-limits.example.json`.

## Fidelity and the fake

The package publishes two contracts. The class-level `fidelity` is the fake backend's: `fake.py` is a stand-in
`mujoco` module with no rigid-body dynamics, so the level is F0 and the engine is `analytic:FakeMujoco`. Its gaps say
that it models no inertia, contact, friction or actuator dynamics; it parses the MJCF for joint and actuator shape and
uses MuJoCo's 2 ms library default as a placeholder because the model states no timestep. The fake uses the bridge's
basic snapshot profile and was never compared with MuJoCo.

`fidelity_by_backend["sim"]` is the real simulator's own contract: `mujoco.mj_step` on the same MJCF, F1 (rigid-body
dynamics with contacts), no determinism claim (`kind` `none`: the clone states no seed control and the SDK bridge
publishes `none`), a 2 ms physics step (the pinned mujoco 3.17.0 library default, read by the bridge from
`model.opt.timestep`; the model states no timestep), `realtime_factor` 0 and lockstep because the served bridge steps
on request and does not run the upstream 30 Hz / ten-step teleoperation loop, full reset to the model defaults, and
integration-state snapshot/restore through the bridge. Its gaps list what the real simulator does not model (no
sensor or noise model, no rendering, the kitchen scene not served, no physical SO101 compared) and where the
upstream states no value. MuJoCo was not importable in the fake gate environment, so the stand-in was not compared
with the real engine; the real simulator run recorded in `sim.lock.json` is separate. A site that needs MuJoCo's
physics runs the driver with the `sim` backend, which loads `model_xml` and the absolute `src/robot/assets` mesh
paths.

Tags: arm, lecasa, manipulator, mujoco, robot, robocasa, simulation, so101
