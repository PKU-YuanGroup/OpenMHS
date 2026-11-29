# Facts and tags for gh.barisyazici/libfranka-sim

Every fact cites its source at commit `d893e17dc77a338a92a1673a8e616c8b251cc5a9`: `vendor_doc` is a text file of the
clone and `upstream_code` is code of the clone. The same facts are in `driver.py` (`facts = [...]`); the reference file
is generated from the driver, not from this page. The package covers the simulated Franka Hand
(`franka_sim.gripper.physics:FrankaHandPhysics`); the FCI arm bridge and the mobile-duo scene are not bound here.
The `fake` backend is the package's F0 stand-in; the `sim` backend builds the upstream `FrankaHandPhysics` over the
upstream's default MuJoCo FR3 + Franka Hand scene (`franka_sim/mujoco_franka_sim.py:244-251`). Physics runs while at
least one native command or e-stop call is in flight. The final caller clears the loop flag and waits up to five
seconds. The loop steps while its `running` flag is set and `stop()` clears that flag
(`franka_sim/mujoco_franka_sim.py:1123-1126` and `:1180-1190`). A receipt issued while another call remains active
has no next-read state-equality guarantee.

| fact | source | ref |
|---|---|---|
| The simulator reports max_width as a constant 0.08 m, matching the real Franka Hand's 8 cm stroke | vendor_doc | docs/robot-state.md:202 |
| A grasp succeeds only when the stall distance d satisfies width - epsilon_inner < d < width + epsilon_outer | vendor_doc | docs/robot-state.md:203 |
| Neither gripper backend reads a real grip force, and the commanded force is not applied as a limit | vendor_doc | docs/robot-state.md:203 |
| The PD servo computes force per finger and clips it to ±FINGER_FORCE_LIMIT | upstream_code | franka_sim/mujoco_franka_sim.py:858-863 |
| FINGER_FORCE_LIMIT, the per-finger force cap, is 100 N | upstream_code | franka_sim/mujoco_franka_sim.py:74 |
| stop() drives the fingers fully open and reuses the homing path; the real Franka Hand halts in place, so a client that stops mid-grasp sees the object released in the simulator | vendor_doc | docs/robot-state.md:271-276 |
| The kinematic backend ignores the commanded speed entirely | vendor_doc | docs/robot-state.md:201 |
| The physics move accepts speed for protocol compatibility but does not use it to pace the motion | upstream_code | franka_sim/gripper/physics.py:159-160 |
| The physics grasp accepts speed and force for protocol compatibility but does not use them | upstream_code | franka_sim/gripper/physics.py:189-190 |
| The reported temperature is a stub, constant 30 Cel | vendor_doc | docs/robot-state.md:204 |
| The shipped scene contains the arm, the hand and the ground, and no graspable body | vendor_doc | docs/robot-state.md:209-210 |
| A grasp reports success only when the measured closing width falls strictly inside the requested epsilon band. This package requests a ±5 mm band (driver.py:43, :47-48 and :365-366), so a sufficiently small non-zero width can succeed when the fingers close on nothing | upstream_code | franka_sim/gripper/physics.py:198-204 |
| homing drives the fingers fully open, blocks until they settle, clears the grasp and stuck state and always reports success | upstream_code | franka_sim/gripper/physics.py:145-154 |
| move validates the width, drives the fingers and blocks until they settle or the timeout elapses, then sets is_stuck if they did not settle | upstream_code | franka_sim/gripper/physics.py:156-168 |
| get_state returns the summed width, maximum width, grasp flag and temperature from a lock-free snapshot | upstream_code | franka_sim/gripper/physics.py:222-231 |
| A width outside 0..max_width raises ValueError, which the gripper server turns into kFail | upstream_code | franka_sim/gripper/backend.py:37-38 |
| The upstream physics-hand tests call grasp with epsilon_inner 0.005 m and epsilon_outer 0.005 m | upstream_code | tests/test_gripper_physics.py:124 |
| The gripper command methods block until the fingers settle or the settle timeout elapses | vendor_doc | docs/robot-state.md:280-285 |
| MujocoFrankaSim is the server's default single-arm physics backend | upstream_code | franka_sim/server/constants.py:181 |
| The server builds that scene with the hand attached when gripper physics is enabled | upstream_code | franka_sim/franka_sim_server.py:300-305 |
| The physics gripper is FrankaHandPhysics over the server's scene | upstream_code | franka_sim/franka_sim_server.py:338-343 |
| build_model compiles the Menagerie FR3 and, with enable_hand, attaches the Menagerie Franka Hand | upstream_code | franka_sim/mujoco_franka_sim.py:244-251 |
| $FR3_MJCF overrides the FR3 model path and skips robot_descriptions' network fetch | upstream_code | franka_sim/mujoco_franka_sim.py:178-184 |
| $FRANKA_HAND_MJCF overrides the hand model path and skips robot_descriptions' network fetch | upstream_code | franka_sim/mujoco_franka_sim.py:201-207 |
| The MuJoCo scene's default physics step is 1 ms | upstream_code | franka_sim/mujoco_franka_sim.py:51 |
| run_simulation publishes the finger snapshot, applies the servo and steps while running, one step per millisecond of wall time | upstream_code | franka_sim/mujoco_franka_sim.py:1109-1153 |
| run_simulation advances the scene only while its running flag is set | upstream_code | franka_sim/mujoco_franka_sim.py:1123 |
| stop clears the running flag, so run_simulation exits its loop | upstream_code | franka_sim/mujoco_franka_sim.py:1180-1190 |
| get_finger_state returns the latest snapshot published by run_simulation | upstream_code | franka_sim/mujoco_franka_sim.py:796-798 |
| FrankaHandPhysics drives the scene's finger targets and reads its finger snapshot | upstream_code | franka_sim/gripper/physics.py:67-73 |
| FrankaHandPhysics stores the scene it drives as self.sim | upstream_code | franka_sim/gripper/physics.py:52 |

Limits (each `Limit` in `driver.py` cites its line; the value is the published `width_mm` / `open_width` in mm):

| capability | path | bound | source | ref |
|---|---|---|---|---|
| cap.manipulation.grasp.v1 | width (mm) | 0 .. 80 | vendor_doc | docs/robot-state.md:202 |
| cap.manipulation.release.v1 | open_width (mm) | 0 .. 80 | vendor_doc | docs/robot-state.md:202 |
| x-cap.barisyazici.hand_move.v1 | width (mm) | 0 .. 80 | vendor_doc | docs/robot-state.md:202 |

The source line states the stroke as 0.08 m and 8 cm; the catalogue class publishes the width in mm, so the driver
declares the same stroke as 80 mm. G4 reports a `REF_VALUE` warning because it compares the literal 80 with the
literal 0.08 on the cited line; the number is the same bound converted to the class's unit, not an invented one.

Safety: there is no hardware backend. The simulator is served as `mode = "simulated"`; the fake's commands are
instantaneous, while on the `sim` backend the upstream `FrankaHandPhysics` blocks until the fingers settle or its
timeout elapses (`franka_sim/gripper/physics.py:99-142`). The native stop is `FrankaHandPhysics.stop()`, which drives
the fingers fully open (docs/robot-state.md:271-276); `@estop` calls it and `x-cap.barisyazici.hand_stop.v1` is the
`safe_state=True` action. The package declares R2 because the simulated device is a robot gripper that closes under force and can pinch; the catalogue
class floor is R1. This package is model-authored and unreviewed and nothing here ran on a real hand.

Extension ids: `x-cap.barisyazici.hand_home.v1`, `x-cap.barisyazici.hand_move.v1` and
`x-cap.barisyazici.hand_stop.v1`. The catalogue has no class binding `robot.gripper` for homing, a width move or
stop (`cap.motion.home.v1`, `cap.motion.stop.v1` and `cap.motion.joint_position.v1` bind `robot.arm` or
`motion.axis`), so these are recorded in RESULT.json `catalogue_requests`.

Tags: franka, gripper, franka hand, grasp, manipulation, simulation
