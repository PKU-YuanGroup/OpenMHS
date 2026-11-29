# Facts and tags for gh.arise-initiative/robosuite_models

Every fact cites its source at commit `2d63a6b4319bda772420daf10594ce0de5bd793d`: `vendor_doc` (a text file of the
clone such as README.md) or `upstream_code` (`path/in/clone:LINE`). The same facts are written into `driver.py`
(`facts = [...]`); the reference file is generated from the driver, not from this page.

The package serves the card's first model, the MJCF document `robosuite_models/assets/robots/aloha/robot.xml`
(`models[0]`), as a `MujocoDriver`. It reads the model file from the read-only clone; the package copies neither the
model nor its mesh assets, and it does not import the upstream Python package.

| fact | source | ref |
|---|---|---|
| The repository is a collection of robot models tailored to robosuite | vendor_doc | README.md:3 |
| The card's first model is the MJCF document whose root element is '<mujoco model="aloha">' | upstream_code | robosuite_models/assets/robots/aloha/robot.xml:1 |
| The Aloha wrapper loads the same file through robosuite_model_path_completion("robots/aloha/robot.xml") | upstream_code | robosuite_models/robots/manipulators/aloha_robot.py:20 |
| The Aloha wrapper describes the robot as bimanual with two arms and lists the arms right and left | upstream_code | robosuite_models/robots/manipulators/aloha_robot.py:11-17 |
| The right arm is a chain of six hinge joints named right/waist, right/shoulder, right/elbow, right/forearm_roll, right/wrist_angle and right/wrist_rotate | upstream_code | robosuite_models/assets/robots/aloha/robot.xml:92-116 |
| The left arm is the matching chain of six hinge joints named left/waist, left/shoulder, left/elbow, left/forearm_roll, left/wrist_angle and left/wrist_rotate | upstream_code | robosuite_models/assets/robots/aloha/robot.xml:139-164 |
| The actuator section declares twelve motor actuators, one per joint; the control ranges are waist -5 to 5, shoulder -50 to 50, elbow -50 to 50, forearm_roll -5 to 5, wrist_angle -1 to 1 and wrist_rotate -1 to 1, repeated for the left arm | upstream_code | robosuite_models/assets/robots/aloha/robot.xml:188-201 |
| The model has no active <option> element: lines 2-4 comment out the only <option> (which sets cone/impratio, not a timestep), so no <option timestep> is active | upstream_code | robosuite_models/assets/robots/aloha/robot.xml:2-4 |
| The finger default classes, with a slide joint range and a position ctrlrange, are inside an XML comment at lines 34-43, so those finger defaults are not active in this model | upstream_code | robosuite_models/assets/robots/aloha/robot.xml:34-43 |
| The Aloha wrapper attaches the AlohaGripper to the right and left arms by default; the gripper is not part of robot.xml | upstream_code | robosuite_models/robots/manipulators/aloha_robot.py:26-35 |
| The model declares its six visual meshes as STL files with a 0.001 scale under meshes/ | upstream_code | robosuite_models/assets/robots/aloha/robot.xml:60-65 |

Limits: the package declares none of its own. The bridge derives `cap.world.step.v1`'s `action.ctrl` from the
served model: one interval per actuator, from `actuator_ctrlrange` in the model file (upstream_code), and the class
source of that derived limit is the model (`mhs.bridge.mujoco`). The served model has no actuator without a
`ctrlrange`; `ticks` is bounded by the catalogue class (1 to `max_ticks`, 10000 by default), not by a device bound.
The device is simulated (R0), so no limit is `operator_required` and no `site-limits.example.json` is needed.

Fidelity contract (`driver.py`): the class-level `fidelity = {...}` is the FAKE backend's own contract, because
`fake.py` is a pure-Python stand-in for the `mujoco` library and not MuJoCo. Its engine is
`analytic:fake_mujoco (stand-in mujoco module, no MuJoCo physics)` and its level is F0: it moves each actuated joint
a placeholder fraction of the way to its control value and computes no inertia, gravity, force, contact, friction,
equality or actuator dynamics. Its determinism is `exact` with `seed_control` `none` (it draws no random numbers and
reset zeroes the arrays), `timestep_ms` 2.0 is a placeholder copy of MuJoCo's library default (fake.py
`_FALLBACK_TIMESTEP`), `realtime_factor` 0, clock `lockstep`, reset `full`, and `snapshot_restore` true (the fake
implements the integration-state functions). Its gaps say the stand-in loads no mesh or texture, resolves no
contact, serves the bare two-arm model without the AlohaGripper, publishes the placeholder timestep, exposes no
cameras or sensors, was not compared with MuJoCo, and models no physical Aloha.

The real simulator's complete contract is `fidelity_by_backend["sim"]` (`driver.py`). The `sim` backend is not
listed in `backends`, so the family bridge imports the real `mujoco` library (`setup.py:17` requires
`mujoco>=3.2.0`; `sim.lock.json` resolves `mujoco==3.17.0`) and steps `robot.xml:1` with `mujoco.mj_step`
(`MHS/sdk/src/mhs/bridge/mujoco.py:546-568`); engine `mujoco:aloha`, level F1 (rigid bodies with inertial mass at
`robot.xml:81-119` and `:134-168`, collision meshes at `:89-168`, two contact excludes at `:183-186`, and twelve
motor actuators at `:188-201`). Determinism is `none` with `seed_control` `none`: the clone states no seed control
or determinism claim, and the served reset is `mj_resetData` + `mj_forward` (`mujoco.py:526-527`; it accepts a seed
for the class contract but does not use it). `timestep_ms` 2.0 is MuJoCo 3.17.0's library default read from
`model.opt.timestep` (`mujoco.py:180-181`) because the model has no active `<option timestep>` (`robot.xml:2-4`);
the clone does not state the number. `realtime_factor` 0 (no wall-clock pacing, `mujoco.py:546-568`), clock
`lockstep`, reset `full`, and `snapshot_restore` true (the bridge's MuJoCo integration-state checkpoints,
`mujoco.py:608-618` and `:785-812`). The sim gaps say the model is the bare fixed-base two-arm body with no
floor/table/objects and no gripper, that the wrapper's default controller config and `init_qpos` are not applied
(so reset goes to the MJCF defaults), that the intended elliptic-cone/impratio options are commented out, that the
active collision geoms have no model-set contact friction/condim/solref/solimp (the only geom friction values are
in the unused `finger_collision` class) while the inertias, joint damping/armature/frictionloss, force ranges, two
contact excludes and motor ctrlranges are the model's, that only direct motors (the `<position>` defaults in the
same classes are not selected by the `<motor>` elements) and no sensor or noise model exist (F1, not F2), that the
two wrist cameras are not published and only the bridge's integration world state is
exposed, that the source states no step loop, decimation or wall-clock pacing for this model (the examples'
`control_freq=20` belongs to a composed robosuite environment this driver does not construct), that
timing/clock/determinism come from the bridge and MuJoCo rather than an upstream environment, that snapshot/restore
is the bridge's codec rather than a model feature, and that no physical Aloha was compared (F3 not claimed).

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the world
state stays readable.

Tags: aloha, bimanual, manipulation, mujoco, robosuite, robot, simulation
