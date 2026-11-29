# Facts and tags for gh.tonyzhaozh/act

Every fact cites its source at commit `742c753c0d4a5d87076c8f69e5628c79a8cc5488`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md, or a PDF page as `docs/manual.pdf:PAGE`) or `upstream_code`
(`path/in/clone.py:LINE`). The same facts are written into `driver.py` (`facts = [...]`); the reference file is
generated from the driver, not from this page.

The package serves the joint-space insertion scene `assets/bimanual_viperx_insertion.xml` (the card's `models[2]`) as
a `MujocoDriver`. It reads the model file from the read-only clone; the package copies neither the model nor its
assets. The end-effector scenes in the card are not served because their arms are driven through mocap bodies
(`ee_sim_env.py:63-74`) and their actuator section has only the four finger actuators
(`assets/bimanual_viperx_ee_insertion.xml:45-50`), which the `MujocoDriver` bridge does not expose.

| fact | source | ref |
|---|---|---|
| The insertion scene is the MJCF file bimanual_viperx_insertion.xml; its root element is <mujoco> and it includes scene.xml and vx300s_dependencies.xml | upstream_code | assets/bimanual_viperx_insertion.xml:1-3 |
| The scene includes the left and right ViperX arm bodies from vx300s_left.xml and vx300s_right.xml | upstream_code | assets/bimanual_viperx_insertion.xml:5-6 |
| The scene adds a free peg body and a free socket body, each with a free joint | upstream_code | assets/bimanual_viperx_insertion.xml:8-23 |
| The actuator section lists a position actuator for the six joints and two finger slides of each arm; the control ranges are waist +-3.14158, shoulder -1.85005 to 1.25664, elbow -1.76278 to 1.6057, forearm_roll +-3.14158, wrist_angle -1.8675 to 2.23402, wrist_rotate +-3.14158, left_finger 0.021 to 0.057 and right_finger -0.057 to -0.021 | upstream_code | assets/bimanual_viperx_insertion.xml:27-44 |
| The keyframe stores 30 qpos values: the 16 arm and finger values, seven for the peg and seven for the socket | upstream_code | assets/bimanual_viperx_insertion.xml:48-49 |
| The upstream joint-space insertion environment loads bimanual_viperx_insertion.xml | upstream_code | sim_env.py:44-46 |
| The upstream control timestep is DT = 0.02 s | upstream_code | constants.py:36 |
| The insertion environment is built with control_timestep=DT and time_limit=20 | upstream_code | sim_env.py:48 |
| The upstream joint-space action is 14 values: six left arm joints, one left gripper, six right arm joints and one right gripper | upstream_code | sim_env.py:23-26 |
| The task expands each normalized gripper action into two finger control values before stepping the model | upstream_code | sim_env.py:67-70 |
| The insertion task initialises qpos[:16] to START_ARM_POSE and copies START_ARM_POSE into data.ctrl | upstream_code | sim_env.py:180-181 |
| START_ARM_POSE has 16 values, eight per arm | upstream_code | constants.py:38 |
| The only <option> in the scene is commented out, so the model sets no active integration timestep | upstream_code | assets/scene.xml:2 |
| The end-effector insertion scene has only the four finger actuators | upstream_code | assets/bimanual_viperx_ee_insertion.xml:45-50 |
| The end-effector task drives the arms through mocap positions and quaternions and writes only four gripper values to data.ctrl | upstream_code | ee_sim_env.py:63-74 |

Limits: the bridge derives the `cap.world.step.v1` input `action.ctrl` from the model itself (one interval per
actuator, `actuator_ctrlrange`; the class source is `upstream_code` and the reference is the model file), so the
driver declares no `Limit` of its own and no `operator_required` bound is needed. The cited actuator lines show every
interval.

Fidelity: the class-level `fidelity` in `driver.py` is the fake backend's own contract (F0). The fake is a stand-in
for the MuJoCo library (fake.py), not MuJoCo: it reads the include-expanded MJCF for the actuator count and control
ranges and the joint dimensions, but its integration is a placeholder first-order motion, it loads no STL mesh, and it
resolves no contact, equality or tendon constraint. The served model sets no active `<option timestep>`
(`assets/scene.xml:2` is commented out and would have set 0.0025), so no upstream line states the physics step and the
fake uses its own 2 ms placeholder. The `sim` backend is the real `mujoco` library stepping the same model, and
`fidelity_by_backend["sim"]` in `driver.py` is its own contract (F1): MuJoCo rigid-body dynamics with contacts, no
seed control and no wall-clock pacing. The pinned source does not state the physics timestep: the served MJCF has no
`<option timestep>` (`assets/bimanual_viperx_insertion.xml:1-53`), the only `<option>` in the included scene is
commented out (`assets/scene.xml:2`), and the included dependency and arm files set none; `timestep_ms` is therefore 0
in the override and the bridge reports the effective `model.opt.timestep` at runtime. The clone names the stack
"Mujoco + DM_Control" (`README.md:20`), imports `dm_control.mujoco` and loads the scene with
`mujoco.Physics.from_xml_path` (`sim_env.py:5`, `:45-46`); its control period is `DT = 0.02` s with
`n_sub_steps=None` (`constants.py:36`, `sim_env.py:48-49`), which is not the physics timestep the served bridge uses.
MuJoCo was not importable where the gate ran (no network, no pip), so no trajectory was compared with the real engine.
The fake gaps are listed in `fidelity`, the simulator's in `fidelity_by_backend["sim"]`.

The task layer is not served: the bridge exposes the raw 16-value `data.ctrl` and the model's `qpos`/`qvel`, while the
upstream `BimanualViperXTask` takes a 14-value action and expands each gripper to two finger positions
(`sim_env.py:23-26`, `:58-71`), initialises `START_ARM_POSE` and `BOX_POSE` (`sim_env.py:175-183`), and adds the reward
(`sim_env.py:192-229`), camera images (`sim_env.py:104-112`) and the 20 s time limit (`sim_env.py:48`).

Tags: act, aloha, bimanual, insertion, manipulation, mujoco, simulation, viperx
