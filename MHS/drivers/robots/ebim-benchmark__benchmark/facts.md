# Facts and tags for gh.ebim-benchmark/benchmark

Every fact cites its source at commit `161db49e9eafd34be31e5bdada72d8e2f796c16a`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md) or `upstream_code` (code or XML of the clone). The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

The package serves one device: the card's `models[0]`, the Task 1 MuJoCo scene
`task1_mujoco/robotiq_duo_full_scene_minimal_core/duo_full_scene_grasp.xml`. The model file is read from the read-only
clone at the pinned commit and is never copied into this package or imported as code.

| fact | source | ref |
|---|---|---|
| Task 1 teleoperates a mobile dual-arm Franka FR3 platform with Robotiq 2F-85 grippers on a planar-drive base with a vertical spine to route a deformable cable across a fixture board | vendor_doc | task1_mujoco/README.md:38-42 |
| Everything runs in a single MuJoCo process (main.py): robot, cable, board and physics live in one simulation | vendor_doc | task1_mujoco/README.md:53-54 |
| The task environment pins mujoco==3.9.0 | vendor_doc | task1_mujoco/robotiq_duo_full_scene_minimal_core/environment.yml:20 |
| The scene is the MuJoCo model full_robot_board_cable_routing | upstream_code | task1_mujoco/robotiq_duo_full_scene_minimal_core/duo_full_scene_grasp.xml:2 |
| The model uses the implicitfast integrator with timestep 0.0005 s | upstream_code | task1_mujoco/robotiq_duo_full_scene_minimal_core/duo_full_scene_grasp.xml:7 |
| The scene activates the mujoco.elasticity.cable plugin | upstream_code | task1_mujoco/robotiq_duo_full_scene_minimal_core/duo_full_scene_grasp.xml:4 |
| The scene contains a cable composite with count 71 1 1 and initial none, described by its comment as 71 segments | upstream_code | task1_mujoco/robotiq_duo_full_scene_minimal_core/duo_full_scene_grasp.xml:947-949 |
| The cable initialization writes four qpos values at each cable segment's ball joint | upstream_code | task1_mujoco/robotiq_duo_full_scene_minimal_core/teleop/scene.py:113-121 |
| The actuator block declares a spine position actuator with ctrlrange 0 to 0.85, three base velocity actuators with ctrlrange -2.0 to 2.0 and -4.0 to 4.0, seven velocity actuators per FR3 arm with ctrlrange -8 to 8, -10 to 10 and -12 to 12, a position actuator per Robotiq gripper with ctrlrange 0 to 0.8, caster and TMRV steer actuators with ctrlrange -3.14159 to 3.14159, and roll and drive actuators with ctrlrange -80 to 80 | upstream_code | task1_mujoco/robotiq_duo_full_scene_minimal_core/duo_full_scene_grasp.xml:1030-1060 |
| The model has a home keyframe named home | upstream_code | task1_mujoco/robotiq_duo_full_scene_minimal_core/duo_full_scene_grasp.xml:1063 |
| TeleopSession is described as everything the input methods share and it owns the model and data | upstream_code | task1_mujoco/robotiq_duo_full_scene_minimal_core/teleop/session.py:1-7 |
| TeleopSession loads the scene with scene.load_model and constructs mujoco.MjData from the model | upstream_code | task1_mujoco/robotiq_duo_full_scene_minimal_core/teleop/session.py:47-52 |
| TeleopSession resets to the home keyframe when that key exists with mj_resetDataKeyframe and then calls mj_forward | upstream_code | task1_mujoco/robotiq_duo_full_scene_minimal_core/teleop/session.py:53-56 |
| TeleopSession.step_once advances the physics with mujoco.mj_step | upstream_code | task1_mujoco/robotiq_duo_full_scene_minimal_core/teleop/session.py:153 |
| scene.load_model loads the scene XML with mujoco.MjModel.from_xml_path | upstream_code | task1_mujoco/robotiq_duo_full_scene_minimal_core/teleop/scene.py:29 |

## Limits

The driver declares no `Limit` of its own. The only actuation bound is the model's per-actuator `ctrlrange`, which the
MuJoCo bridge derives from the MJCF at load time (`duo_full_scene_grasp.xml:1030-1060`: the spine position actuator
0 to 0.85, the base velocity actuators -2.0 to 2.0 and -4.0 to 4.0, the FR3 arm velocity actuators -8 to 8, -10 to 10
and -12 to 12, the two gripper position actuators 0 to 0.8, the caster and TMRV steer actuators -3.14159 to
3.14159, and the roll and drive actuators -80 to 80). The derived bound's source is the model file itself, so it is
not copied into a driver limit and no operator-required bound is needed. `ticks` is bounded by the family's
`max_ticks` (10000 by default), and the reset input `seed` is accepted as metadata of the bridge and does not seed a
random draw.

## Fidelity contract

`driver.py` publishes two contracts (MHS-005 section 2.3). The class-level `fidelity` is the fake backend's F0
contract: `fake.py` is a stand-in for the `mujoco` library, not MuJoCo, so its engine says so, its level is F0, its
determinism is `exact` with `seed_control` `none` (it draws no random numbers), and its timestep 0.5 ms copies the
model's `<option timestep="0.0005">` (`duo_full_scene_grasp.xml:7`). Its gaps state that the fake has no dynamics; that
the 71-count composite cable with initial none is not expanded, so the real model's 315 qpos and 246 qvel (39 explicit
joints plus 69 cable ball joints at 4/3 each) are reduced to the 39 explicit joints; that reset zeroes the arrays
instead of resolving `qpos0`; that the upstream grasp servo, clip guide, cable cap and plugin are not applied; and that
rendering and teleoperation are not exposed.

`fidelity_by_backend["sim"]` is the real simulator's contract: engine `mujoco:full_robot_board_cable_routing`
(`mujoco.mj_step` on the same model, `session.py:153`; loaded with `MjModel.from_xml_path`, `scene.py:29`; the bridge
loads it the same way at `MHS/sdk/src/mhs/bridge/mujoco.py:164`), level F1 (rigid-body dynamics with contact-enabled
geoms and the model's contact and equality sections, `duo_full_scene_grasp.xml:956,1010-1028`), timestep 0.5 ms
(`duo_full_scene_grasp.xml:7`; read into `model.opt.timestep` at `MHS/sdk/src/mhs/bridge/mujoco.py:179-181`),
`realtime_factor` 0 (the served bridge's step loop does not sleep, `MHS/sdk/src/mhs/bridge/mujoco.py:564-569`; the
upstream loop is 500 Hz, `config.py:76`), clock `lockstep` (only `cap.world.step.v1` advances the bridge's `mj_step`
loop, `MHS/sdk/src/mhs/bridge/mujoco.py:564-569`), reset `full` (`mj_resetData` + `mj_forward`,
`MHS/sdk/src/mhs/bridge/mujoco.py:526-528`), snapshot/restore from the MuJoCo integration-state codec
(`MHS/sdk/src/mhs/bridge/mujoco.py:608-617,785-796`), and determinism `none` / `none` because the clone states no
determinism claim and its only seeding code is the optional `--randomize-board` draw from
`np.random.default_rng(seed)` (`mnet_board.py:96`, `cli.py:194`, `session.py:94-97`); the bridge's world capabilities
also declare determinism `none` (`MHS/sdk/src/mhs/bridge/mujoco.py:445`). The upstream environment pins
mujoco==3.9.0 (`environment.yml:20`); the served sim lock resolves mujoco==3.17.0 (`sim.lock.json:38`). Its gaps state
that the served bridge loads the raw MJCF and does not apply the upstream `scene.load_model` model-level overrides
(wheel-ground collision is not disabled for the default actuator base control, `scene.py:30-33,43-59`; the CLI
timestep override is not applied: 0.001 s for desktop/gello/ros_teleop, `cli.py:228,268,304`, and 0.002 s for VR,
`cli.py:249`), that the upstream home-keyframe/cable/ready-pose/spawn/gripper-open setup
(`session.py:53-57,87-89,99-115`) and `step_once` controllers (`session.py:133-167`) are not served, that no
wall-clock pacing or frame-skip constant is served or stated, that snapshot/restore is a bridge feature, that no
physical robot or cable was compared, that the raw model includes the visual-only 3DMax room
(`duo_full_scene_grasp.xml:959-960`) but the bridge exposes no rendering, and that no sensor or noise model is served
(F2 is not claimed).

## Tags

benchmark, cable-routing, dual-arm, fr3, manipulation, mobile-base, mujoco, robot, simulation
