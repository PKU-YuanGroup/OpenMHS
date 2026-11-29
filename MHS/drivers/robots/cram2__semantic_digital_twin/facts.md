# Facts and tags for gh.cram2/semantic_digital_twin

Every fact cites its source at commit `40a35e7e481b358cd7f9d939c7ff4e0c23826098`: `vendor_doc` (a text file of the
clone) or `upstream_code` (an MJCF, Python or packaging file of the clone). The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The package is a world model that unifies kinematic information and semantic meaning for robotic world representations | upstream_code | pyproject.toml:15 |
| The package's adapters import scenes in formats including URDF, USD and MJCF | vendor_doc | README.md:44 |
| The scene is the MuJoCo MJCF model named 'panda scene' | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:1 |
| The scene compiles angles in radians and derives limits automatically (autolimits true) | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:2 |
| The panda default class gives its joints the range -2.8973 to 2.8973 rad, armature 0.1 and damping 1 | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:7 |
| The panda default class gives general actuators the control range -2.8973 to 2.8973 and force range -87 to 87 | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:8 |
| The panda default class gives position actuators the force range -100 to 100 | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:9 |
| The finger default class gives finger joints the slide type on axis 0 1 0 and the range 0 to 0.04 m | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:10-11 |
| The arm is the body chain link0 to link7 with the hinge joints joint1 to joint7 | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:41-71 |
| joint2 has the range -1.7628 to 1.7628 rad | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:51 |
| joint4 has the range -3.0718 to -0.0698 rad | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:59 |
| joint6 has the range -0.0175 to 3.7525 rad | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:67 |
| The hand carries the two slide joints finger_joint1 and finger_joint2, both of the finger class | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:78-83 |
| An equality constraint couples finger_joint1 and finger_joint2 | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:97 |
| The actuator section declares seven position actuators for joint1 to joint7 and one general actuator for finger_joint1 | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:101-115 |
| actuator1 and actuator3 have the control range -2.8973 to 2.8973 rad and actuator2 has -1.7628 to 1.7628 rad | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:101-106 |
| actuator4 has the control range -3.0718 to -0.0698 rad and actuator5 has -2.8973 to 2.8973 rad | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:107-110 |
| actuator6 has the control range -0.0175 to 3.7525 rad | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:111-112 |
| actuator7 is the position actuator for joint7 and states no control range of its own | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:113 |
| actuator8 is the general actuator for finger_joint1 with the control range 0 to 0.04 m | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:114-115 |
| The integration step is 0.005 s and the integrator is implicitfast with 5 iterations and 8 line-search iterations | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:118 |
| The custom numeric max_contact_points is 12 | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:122-123 |
| The scene has a static plane floor and a free-floating box body of size 0.02 0.02 0.03 m | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:143-153 |
| The keyframes home, pickup and pickup1 each give 16 qpos values and 8 ctrl values | upstream_code | resources/mjcf/mjx_single_cube_no_mesh.xml:156-165 |
| The upstream test suite loads this exact MJCF file | upstream_code | test/test_adapters/test_multi_sim.py:41 |
| The upstream MJCF adapter parses a scene with mujoco.MjSpec.from_file | upstream_code | src/semantic_digital_twin/adapters/mjcf.py:61 |
| The upstream MJCF adapter iterates the spec's actuators when building its world | upstream_code | src/semantic_digital_twin/adapters/mjcf.py:82 |
| The upstream MJCF adapter reads each actuator's ctrlrange into its world model | upstream_code | src/semantic_digital_twin/adapters/mjcf.py:415 |
| The upstream requirements list embreex for trimesh raycasting | upstream_code | requirements.txt:15 |
| The upstream requirements list random_events | upstream_code | requirements.txt:17 |
| The upstream pins mujoco 3.3.5 | upstream_code | requirements.txt:34 |
| The upstream simulation adapter imports the Multiverse mujoco connector | upstream_code | src/semantic_digital_twin/adapters/multi_sim.py:11 |
| The package requires Python 3.10 or newer | upstream_code | pyproject.toml:17 |

## Limits

The driver declares no explicit `Limit`; the served model is the source of the one bound the bridge publishes.
`cap.world.step.v1` takes `{ticks, action: {ctrl: [8 numbers]}}`. Each `ctrl` element is bounded by the matching
actuator's control range of `resources/mjcf/mjx_single_cube_no_mesh.xml`:

* actuator1 and actuator3: -2.8973 to 2.8973 rad (lines 101-106);
* actuator2: -1.7628 to 1.7628 rad (lines 103-104);
* actuator4: -3.0718 to -0.0698 rad (lines 107-108);
* actuator5: -2.8973 to 2.8973 rad (lines 109-110);
* actuator6: -0.0175 to 3.7525 rad (lines 111-112);
* actuator7: the panda general default -2.8973 to 2.8973, because a position element is the general actuator
  shortcut and this actuator states no own control range (lines 8 and 113);
* actuator8: 0 to 0.04 m (lines 114-115).

The bridge derives these per-actuator bounds from the loaded model and publishes them with the model reference; no
number is declared as a `Limit` in `driver.py`. `ticks` is bounded by the family at 1 to 10000. The device is
simulated (R0), so no limit is `operator_required` and there is no site-limits overlay.

## Fidelity contract

`driver.py` `fidelity = {...}` describes the deployed fake: engine `analytic:MuJoCo API stand-in (no MuJoCo engine)`,
level F0, determinism `exact` with seed control `none`, timestep 5 ms
(`resources/mjcf/mjx_single_cube_no_mesh.xml:118`), `realtime_factor` 0, clock `lockstep`, reset `full`, snapshot and
restore supported by the stand-in's state functions. The F0 gaps say that the stand-in computes no inertias, contacts,
equality constraints or actuator dynamics; that the box free joint and finger equality are not simulated; that reset
starts from the model defaults, not the keyframes; that the upstream Multiverse adapter is not used; that nothing paces
wall-clock time; that no rendering or sensor stream is served; and that no physical robot is modelled.

`driver.py` `fidelity_by_backend["sim"]` describes the real engine loading the same MJCF: engine
`mujoco:mjx_single_cube_no_mesh` (the root element is `<mujoco>` at
`resources/mjcf/mjx_single_cube_no_mesh.xml:1`; the clone pins `mujoco==3.3.5` at `requirements.txt:34`), level F1
(rigid bodies, inertias, contacts and actuators at `resources/mjcf/mjx_single_cube_no_mesh.xml:7-9, 41-71, 96-97,
101-115, 141-153`; not F2/F3 per `MHS/spec/05-fidelity.md:115-116`), determinism `none` with seed control `none`
(the bridge publishes `determinism: none` at `MHS/sdk/src/mhs/bridge/mujoco.py:444-445`, reset applies no seed at
`MHS/sdk/src/mhs/bridge/mujoco.py:522-529, 690-691`, and the two fresh-endpoint trajectories matched in the recorded
eight-step check on 2026-11-29; that match is limited to that run and no replay guarantee is declared),
timestep 5 ms (`resources/mjcf/mjx_single_cube_no_mesh.xml:118`; the bridge reads `model.opt.timestep` at
`MHS/sdk/src/mhs/bridge/mujoco.py:180-181`), `realtime_factor` 0 and clock `lockstep`
(`MHS/spec/05-fidelity.md:77, 170-171`; the bridge steps only on `cap.world.step.v1` at
`MHS/sdk/src/mhs/bridge/mujoco.py:546-570`), reset `full` (`MHS/sdk/src/mhs/bridge/mujoco.py:522-529`), and
snapshot and restore through the bridge's MuJoCo integration state (`MHS/sdk/src/mhs/bridge/mujoco.py:606-822`).
The F1 gaps say that contact is modelled between the box and floor, that the Panda links and fingers have no
collision geoms in this scene so it cannot simulate finger-box grasp contact, and that the model includes position
actuators and a finger equality constraint with no sensor or noise model
(`resources/mjcf/mjx_single_cube_no_mesh.xml:72-84,96-115,143-152`); that reset starts from the model's reference
configuration qpos0 (zero arm and finger coordinates and the box at its body pose
`resources/mjcf/mjx_single_cube_no_mesh.xml:149-150`), not the keyframes (`:156-165`); that the upstream Multiverse
connector (`src/semantic_digital_twin/adapters/multi_sim.py:11`) and its semantic world layer are not run; that no
camera or sensor stream is served and the bridge state is limited to time, qpos, qvel, ctrl, tick, timestep, seed
and a native checkpoint (`MHS/sdk/src/mhs/bridge/mujoco.py:488-508`); that nothing paces wall-clock time; that the
scene models a simplified Panda arm and gripper (`resources/mjcf/mjx_single_cube_no_mesh.xml:1,39-84`), the endpoint
controls only the simulation, and the model has no hardware validation; and that the two fresh-endpoint trajectories
matched in the recorded eight-step check and no replay guarantee is declared. The upstream pins `mujoco==3.3.5`
(`requirements.txt:34`) and parses the same model in its own
Multi-simulator test (`test/test_adapters/test_multi_sim.py:41`), whose 5e-4 s step belongs to the Multiverse
connector path this package does not run.

## Safety

Simulated R0 device. The e-stop is the runtime's software latch: after it, no step or reset is accepted until
`mhs.safety.reset` clears the latch, and the world state stays readable. There is no hardware e-stop, no physical stop
path and no claim of one.

Tags: mujoco, mjcf, semantic-digital-twin, panda, single-cube, simulation
