# Facts and tags for gh.openretriever/stanford-robotics-kitchen

Every fact cites its source at commit `546fd4b108f093f776a1a7c5919547233945dc88`: `vendor_doc` (a text file of the
clone such as README.md or the scene metadata JSON) or `upstream_code` (the MJCF model or a Python source file).
The same facts are written into `driver.py` (`facts = [...]`); the reference file is generated from the driver, not
from this page.

The package serves the card's primary model, the MJCF robot `src/retriever_src_kitchen/_scene/output/robots/panda.xml`
(`models[0]`), as a `MujocoDriver`. The model file is read from the read-only clone in place; neither the model nor
its assets are copied into the package. The card's other two robot models (`tiago.xml` and `ur5e.xml`) and the
kitchen scene files are not served: one package serves one device.

| fact | source | ref |
|---|---|---|
| The repository is an installable reconstruction of the Stanford Robotics Center kitchen for MuJoCo and Retriever, with the scene, portable robot assets, scripted simulation tasks and a five-Flow Retriever pipeline | vendor_doc | README.md:3-5 |
| The reconstruction is an estimated visual reconstruction, not a surveyed digital twin | vendor_doc | README.md:9 |
| The controllable robot is a Franka Panda; the Mobile ALOHA is visual-only staging | vendor_doc | README.md:13 |
| The scene metadata names Panda as the controlled robot | vendor_doc | src/retriever_src_kitchen/_scene/scene.json:9 |
| The scene metadata records that the scene has no hardware access | vendor_doc | src/retriever_src_kitchen/_scene/scene.json:14 |
| The Panda manifest entry names panda.xml as its MJCF file | vendor_doc | src/retriever_src_kitchen/_scene/output/robots/manifest.json:2-4 |
| panda.xml is an MJCF model named "panda" and interprets angles in radians | upstream_code | src/retriever_src_kitchen/_scene/output/robots/panda.xml:1-2 |
| panda.xml declares seven torque motor actuators for the seven arm joints: joints 1 to 5 have ctrlrange -80 to 80 and joints 6 and 7 have ctrlrange -12 to 12 | upstream_code | src/retriever_src_kitchen/_scene/output/robots/panda.xml:3-10 |
| panda.xml declares two position actuators for the gripper fingers: one ctrlrange is 0 to 0.04 and the other is -0.04 to 0 | upstream_code | src/retriever_src_kitchen/_scene/output/robots/panda.xml:11-12 |
| The seven arm joints are hinges with ranges joint1 +-2.8973, joint2 +-1.7628, joint3 +-2.8973, joint4 -3.0718 to -0.0698, joint5 +-2.8973, joint6 -0.0175 to 3.7525 and joint7 +-2.8973 | upstream_code | src/retriever_src_kitchen/_scene/output/robots/panda.xml:151-205 |
| The two gripper finger joints are slides with ranges 0 to 0.04 and -0.04 to 0 | upstream_code | src/retriever_src_kitchen/_scene/output/robots/panda.xml:232-242 |
| create_scene constructs native MuJoCo state but starts no clock, policy or server | vendor_doc | README.md:85-86 |
| The tested stack pins MuJoCo 3.3.1 and Retriever Core 0.0.4 | vendor_doc | README.md:112-113 |
| The repository documents no real-device or hardware access and no implicit simulator, viewer, socket or network startup during import | vendor_doc | README.md:104-106 |
| The scene metadata names MuJoCo as the physics engine | vendor_doc | src/retriever_src_kitchen/_scene/scene.json:8 |
| The simulation optional dependency pins mujoco==3.3.1 | upstream_code | pyproject.toml:15-17 |
| The kitchen scene builder sets the physics timestep to 0.002 s and the implicitfast integrator | upstream_code | src/retriever_src_kitchen/_scene/build_scene.py:24 |
| panda.xml sets no `<option>` block, so the standalone model file states no timestep or integrator | upstream_code | src/retriever_src_kitchen/_scene/output/robots/panda.xml:1-3 |
| Each arm joint sets damping, frictionloss and armature | upstream_code | src/retriever_src_kitchen/_scene/output/robots/panda.xml:151-205 |
| The finger pad collision geoms set friction, solref and condim, so MuJoCo resolves contacts | upstream_code | src/retriever_src_kitchen/_scene/output/robots/panda.xml:232-247 |
| panda.xml declares a force and a torque sensor at the gripper frame | upstream_code | src/retriever_src_kitchen/_scene/output/robots/panda.xml:262-265 |
| The scripted cup-transfer demo resets with mujoco.mj_resetData and then mujoco.mj_forward | upstream_code | src/retriever_src_kitchen/_scene/motion_demo.py:99-102 |
| The scripted cup-transfer demo advances physics with mujoco.mj_step inside a loop and never sleeps or paces to the wall clock | upstream_code | src/retriever_src_kitchen/_scene/motion_demo.py:136-146 |
| The scripted cup-transfer demo sets its own model timestep to 0.001 s | upstream_code | src/retriever_src_kitchen/_scene/motion_demo.py:59 |

Limits: the bridge derives the `cap.world.step.v1` input `action.ctrl` from the model itself, one interval per
actuator (`actuator_ctrlrange`; the bridge's source is `upstream_code` and its reference is the model file). The
package declares no limit of its own and no `operator_required` bound, because the model file is the system of
record for the control envelope. The runtime refuses an out-of-range element before writing `data.ctrl`.

Fidelity: the class-level `fidelity` is the FAKE backend's contract. It is `analytic:fake_mujoco`, F0, because
`fake.py` integrates a placeholder joint velocity proportional to each control value and never calls `mj_step`; its
`timestep_ms` 2.0 is a placeholder from MuJoCo's library default, and its `gaps` state the absence of dynamics and
every other difference. The fake was not compared with the engine.

The real simulator's contract is `fidelity_by_backend["sim"]`: engine `mujoco:3.3.1` (panda.xml:1 is the served
MJCF model; README.md:112-113 and pyproject.toml:15-17 pin MuJoCo 3.3.1; scene.json:8 names MuJoCo as the physics),
F1 rigid-body dynamics with contacts (panda.xml:148-153 and :232-247), `determinism.kind` `none` with
`seed_control` `none` (the pinned source states no determinism claim or seed control; the served step is the SDK
bridge's `mujoco.mj_step` and its reset is `mj_resetData` + `mj_forward`, with no RNG in panda.xml, but no
repeated-hash test on the real simulator is recorded), `timestep_ms` 0 because the pinned source does not state the
physics timestep of the served panda.xml (panda.xml:1-3 has no `<option>`; build_scene.py:24 states 0.002 s only for
the composed kitchen scene and motion_demo.py:59 sets 0.001 s only in the scripted demo; the bridge reports the
effective `model.opt.timestep` at run time), `realtime_factor` 0 and `clock` `lockstep` (create_scene starts no
clock, README.md:85-86; the demo only calls `mj_step` in a loop, motion_demo.py:136-146; the SDK bridge does not
sleep), `reset` `full`, and `snapshot_restore` true for the SDK bridge's integration-state checkpoint. The sim
`gaps` state that no sensor or noise model is exposed, that the contact and actuator parameters were not compared
with a physical Panda, that the pinned source states no timestep or integrator for panda.xml, that the scripted
demo's 1 ms timestep and 1/50 s control period are not served, that there is no wall-clock pacing, that the upstream
states no snapshot API and no determinism or seed control, that no repeated-hash test is recorded, and that no
physical device was compared.

The served model is fixed-base: it has nine hinge and slide joints and nine actuators, no free joint and no
equality constraints. The card's other robot models and the kitchen scene are other devices and are not served.

Tags: stanford, kitchen, panda, franka, mujoco, simulation, robot
