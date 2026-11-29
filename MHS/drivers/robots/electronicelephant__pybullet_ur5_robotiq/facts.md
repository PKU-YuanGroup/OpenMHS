# Facts and tags for gh.electronicelephant/pybullet_ur5_robotiq

Every fact cites its source at commit `37f7d66d3196490618bf89ffe2b49dcb7e07aec3`. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| ClutteredPushGrasp is the user-facing environment class | upstream_code | env.py:19 |
| The constructor opens an in-process PyBullet connection, GUI or DIRECT, and loads the plane, the robot and a fixed box; it opens no serial, VISA, USB or network transport | upstream_code | env.py:23-58 |
| The constructor takes the robot, a Models instance, camera=None and vis=False, and connects to PyBullet with p.DIRECT when vis is false | upstream_code | env.py:23-31 |
| The documented demo builds UR5Robotiq85((0, 0.5, 0), (0, 0, 0)) and passes it to ClutteredPushGrasp | upstream_code | main.py:23-25 |
| main.py imports env, robot and utilities as top-level modules | upstream_code | main.py:7-9 |
| The environment loads the box URDF from ./urdf/skew-box-button.urdf, a path relative to the process working directory | upstream_code | env.py:48-53 |
| UR5Robotiq85 loads ./urdf/ur5_robotiq_85.urdf, a path relative to the process working directory | upstream_code | robot.py:174-175 |
| env imports Models and Camera from utilities | upstream_code | env.py:9 |
| utilities imports pybullet, attrdict, torch, cv2, scipy and numpy at module scope, so importing env needs all of them even though the sim path uses only Models | upstream_code | utilities.py:1-9 |
| SIMULATION_STEP_DELAY is 1/240 s | upstream_code | env.py:21 |
| step_simulation calls p.stepSimulation and sleeps the delay only when the GUI is shown | upstream_code | env.py:60-67 |
| step accepts a seven-element action, asserts control_method is joint or end, calls move_ee(action[:-1], control_method) and move_gripper(action[-1]), and runs 120 simulation steps | upstream_code | env.py:81-92 |
| The end-effector action is (x, y, z, roll, pitch, yaw, gripper_opening_length) | upstream_code | env.py:83 |
| The interactive sliders bound x and y to -0.224..0.224, z to 0..1.0, roll and pitch to -3.14..3.14, yaw to -pi/2..pi/2 and the gripper opening to 0..0.085 | upstream_code | env.py:40-46 |
| read_debug_parameter returns the seven slider values in the action order | upstream_code | env.py:69-79 |
| The documented user-control demo passes read_debug_parameter() and 'end' to step | upstream_code | main.py:30 |
| step returns (observation, reward, done, info), with done true only when reward == 1 | upstream_code | env.py:94-97 |
| The reward becomes 1 when the box has been opened and the button pressed and the box is then closed; the joint thresholds are 1.9, -0.02 and 0.1 | upstream_code | env.py:99-114 |
| The observation is the camera's rgb, depth and seg arrays when a Camera is configured, plus the robot's joint observation | upstream_code | env.py:116-125 |
| get_joint_obs returns the controllable joints' positions and velocities and the end-effector position | upstream_code | robot.py:130-138 |
| reset resets the robot and calls reset_box, which sets the box motor controls, and returns the observation | upstream_code | env.py:127-134 |
| RobotBase.reset resets the arm joints to the rest poses and targets the open gripper position; it takes no seed | upstream_code | robot.py:86-108 |
| close disconnects the PyBullet client | upstream_code | env.py:136-137 |
| UR5Robotiq85 loads ur5_robotiq_85.urdf with fixed base, eef 7, six arm dofs and gripper range 0..0.085 | upstream_code | robot.py:168-176 |
| UR5Robotiq140 loads ur5_robotiq_140.urdf with the same eef, six arm dofs and 0..0.085 gripper range | upstream_code | robot.py:209-218 |
| The README lists a Gym-styled API for reinforcement learning in push-and-grasp, 6D end-effector IK with Position XYZ and Orientation RPY, and PyBullet as the only prerequisite | vendor_doc | README.md:11-20 |
| The README lists Python 3 and PyBullet as the only prerequisites | vendor_doc | README.md:18-20 |

Limits: the driver binds the action envelope of the clone's own interactive sliders (`env.py:40-46`): x and y are
-0.224 to 0.224 m, z is 0 to 1.0 m, roll and pitch are -3.14 to 3.14 rad, yaw is -pi/2 to pi/2 rad and the gripper
opening is 0 to 0.085 m. `step` itself does not assert these values; the cited sliders are the bounds the documented
demo passes to `step` (`main.py:30`). The device is simulated (R0), so no limit is `operator_required`.

Fidelity contracts (`driver.py`): the class-level `fidelity` is the FAKE backend's contract, engine
`analytic:FakeClutteredPushGrasp (placeholder kinematics, no PyBullet)`, level F0. The fake is a pure Python stand-in
with a kinematic step; it never calls the upstream's `p.stepSimulation` (`env.py:64`), so F0 is its truthful level.
Its determinism is `exact` with seed control `none` (it draws no random numbers), `timestep_ms` 0 because it models
no simulated duration, realtime factor 0, clock `lockstep`, reset `full`, no snapshot and restore. Its gaps say that
it has no dynamics and does not model PyBullet contacts, inverse kinematics, gravity, the box button, the reward
thresholds, the camera arrays or the upstream's 120-step tick (`env.py:91`), and that it was not compared with the
upstream environment.

`fidelity_by_backend["sim"]` is the REAL simulator's contract: engine `pybullet:p.stepSimulation` (`env.py:6`,
`env.py:64`), level F1 (rigid-body PyBullet scene with gravity, a plane and URDF collision shapes, `env.py:31-34`,
`env.py:48-53`, `robot.py:168-176`, `urdf/ur5_robotiq_85.urdf:20`, `urdf/skew-box-button.urdf:25`, stepped at
`env.py:64`). Determinism is `none` with seed control `none`: the clone imports `random` (`env.py:3`) but calls no
random function, states no determinism guarantee and never sets PyBullet's deterministic overlapping-pair ordering;
`reset` only restores the arm joints and sets gripper/box motor targets, and the driver's `state_hash` includes an
incremented episode, so no bit-identical trajectory is claimed. `timestep_ms` is 0 because the pinned source does not
state the PyBullet physics timestep: the clone never calls `p.setTimeStep` or `p.setPhysicsEngineParameter`,
`SIMULATION_STEP_DELAY = 1/240` (`env.py:21`) only paces the GUI (`env.py:65-66`), and one control tick runs 120
`p.stepSimulation` iterations (`env.py:91`), so one tick's simulated duration is also not stated. Realtime factor is
0 and the clock is `lockstep`: the served factory uses `camera=None, vis=False` (`env.py:23`) and PyBullet connects
with `p.DIRECT` (`env.py:31`), so the GUI sleep (`env.py:65-66`) never runs. Reset is `partial`: `reset_arm` restores
the arm joints and runs 10 physics steps (`robot.py:94-99`), while `reset_gripper` and `reset_box` only set motor
targets (`robot.py:101-108`, `env.py:127-129`); the task flags (`env.py:56-58`), the simulation clock and the client
are not reset. Snapshot/restore is false (`env.py:19-137`, no `get_state`/`set_state`, and this driver configures no
checkpoint). The sim gaps also record that only position control is served, no camera arrays are served, and no
physical device was compared (no F3). The driver is `_needs_instance`, and `fidelity_for(backend)` selects the fake
contract or the `sim` override so each served backend publishes its own contract.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch, and the last observation and tick stay readable.

`cap.world.seed.v1` is not bound: `ClutteredPushGrasp` has no seed method and no random start. `reset` restores the
arm rest poses and sets the box and gripper motor targets (`robot.py:86-108`, `env.py:127-134`); it is partial, as
the sim contract says. A `seed` supplied to `cap.world.reset.v1` is recorded only, and the required `seed` output
defaults to 0, because there is no random generator to seed.

The package already builds its environment through the fake factory (`.fake:FakeClutteredPushGrasp`) and the upstream
has a real environment class (`env.py:19`), so the `sim` entry is the callable `_build_sim_env` in `driver.py`. It
imports the upstream's own top-level modules (`main.py:7-9`) and constructs `ClutteredPushGrasp` with the demo robot
(`main.py:23-25`) and the constructor's default `camera=None, vis=False` DIRECT connection (`env.py:23-31`). The
upstream loads its URDFs by relative paths (`env.py:48-53`, `robot.py:174-175`), so the factory runs the constructor
from the directory of the imported upstream module and restores the working directory afterwards. The sim path was
not run as part of this model review. The flat source tree must be on PYTHONPATH, and the distributions that
`env.py:5-12` and `utilities.py:1-9` import must be installed.

Tags: ur5, robotiq, gripper, pybullet, simulation, reinforcement-learning
