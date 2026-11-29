# Facts and tags for gh.enactic/openarm_mujoco

Every fact cites its source at commit `0e050bb5d3472b75c6bfa00b310a77c7c2c5be79`: `vendor_doc` (a text file of the
clone) or `upstream_code` (an MJCF, Python or packaging file of the clone).  The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The repository holds MJCF description files for OpenArm v2, Cell, v1 and v0.3 simulation in MuJoCo | vendor_doc | README.md:1-4 |
| The README's v1 bimanual launch command opens v1/scene.xml with the home keyframe | vendor_doc | README.md:64 |
| The v1 scene is the MJCF model 'openarm_bimanual scene' and includes openarm_bimanual.xml from the same directory | upstream_code | v1/scene.xml:17-18 |
| The included bimanual model sets the integration step to 0.001 s and the implicitfast integrator | upstream_code | v1/openarm_bimanual.xml:19 |
| The actuator section declares 16 position actuators: eight per arm (seven arm joints and one finger) | upstream_code | v1/openarm_bimanual.xml:547-563 |
| The left arm control ranges are joint1 -3.490659 to 1.396263 rad, joint2 -3.3161253267948965 to 0.17453267320510335, joint3 -1.570796 to 1.570796, joint4 0 to 2.443461, joint5 -1.570796 to 1.570796, joint6 -0.785398 to 0.785398 and joint7 -1.570796 to 1.570796 | upstream_code | v1/openarm_bimanual.xml:548-554 |
| The right arm control ranges are joint1 -1.396263 to 3.490659 rad, joint2 -0.17453267320510335 to 3.3161253267948965, joint3 -1.570796 to 1.570796, joint4 0 to 2.443461, joint5 -1.570796 to 1.570796, joint6 -0.785398 to 0.785398 and joint7 -1.570796 to 1.570796 | upstream_code | v1/openarm_bimanual.xml:556-562 |
| The motor_finger default class gives the finger position actuators the control range -0.005 to 0.044 m | upstream_code | v1/openarm_bimanual.xml:41-45 |
| The left arm's first joint is the hinge openarm_left_joint1 with the range -3.490659 to 1.396263 rad | upstream_code | v1/openarm_bimanual.xml:170-171 |
| The right arm's first joint is the hinge openarm_right_joint1 with the range -1.396263 to 3.490659 rad | upstream_code | v1/openarm_bimanual.xml:349-350 |
| The left hand has two slide finger joints, openarm_left_finger_joint1 and openarm_left_finger_joint2, with the range 0 to 0.044 m | upstream_code | v1/openarm_bimanual.xml:297-315 |
| The right hand has the matching pair of slide finger joints, openarm_right_finger_joint1 and openarm_right_finger_joint2, also with the range 0 to 0.044 m | upstream_code | v1/openarm_bimanual.xml:476-495 |
| The two fingers of each hand are coupled by an equality constraint | upstream_code | v1/openarm_bimanual.xml:540-543 |
| The model provides a home keyframe with 18 qpos values (nine per arm) and 16 ctrl values (eight per arm) | upstream_code | v1/openarm_bimanual.xml:566-572 |
| The package requires Python 3.10 or newer and depends on mujoco 3.6.0 or newer and numpy | upstream_code | pyproject.toml:27-30 |
| The upstream launcher loads a model with mujoco.MjModel.from_xml_path and creates its data with mujoco.MjData | upstream_code | src/openarm_mujoco/v2/launch.py:72-73 |
| The launcher hands the model to mujoco.viewer.launch unless --static is given; static mode calls mj_forward without stepping | upstream_code | src/openarm_mujoco/v2/launch.py:114-128 |

## Limits

The driver declares no explicit `Limit`; the served model is the source of the one bound the bridge publishes.
`cap.world.step.v1` takes `{ticks, action: {ctrl: [16 numbers]}}`.  Each `ctrl` element is bounded by the matching
actuator's `ctrlrange` of `v1/openarm_bimanual.xml`: the seven left arm ranges at lines 548-554, the seven right arm
ranges at lines 556-562, and the two finger actuators inherit `-0.005` to `0.044` m from the `motor_finger` default
class at lines 41-45.  The bridge derives these per-actuator bounds from the loaded model and publishes them with the
model reference; no number is written into this package.  `ticks` is bounded by the family at 1 to 10000.

The device is simulated (R0), so no limit is `operator_required` and there is no site-limits overlay.

## Fidelity contract

The package publishes two contracts.  The class-level `fidelity` in `driver.py` is the fake backend's contract:
`fake.py` is a stand-in `mujoco` module, not the engine, so the level is F0 and the engine is
`analytic:fake_mujoco`.  It parses the same MJCF for the 1 ms step (`v1/openarm_bimanual.xml:19`), the 18 qpos and
18 dof coordinates and the 16 actuator ctrlranges, and integrates a placeholder first-order motion toward each
control target.  Its determinism is `exact` with seed control `none` (no random element), `realtime_factor` 0, clock
`lockstep`, reset `full`, and snapshot/restore through the bridge's integration state.  Its gaps say that it computes
no dynamics, contacts, tendons, finger equalities or actuator dynamics; it loads no mesh or texture and publishes no
camera or sensor; reset does not apply the home keyframe; there is no wall-clock pacing; and it was not compared with
the upstream MuJoCo engine or a physical arm.

`fidelity_by_backend["sim"]` is the real simulator's contract.  Engine `mujoco`: the launcher imports MuJoCo and
hands the loaded model and data to `mujoco.viewer.launch` (`src/openarm_mujoco/v2/launch.py:21-22`, `:72-73`,
`:114-116`), and the SDK bridge that this backend actually opens loads the same `v1/scene.xml` with
`MjModel.from_xml_path` and steps it with `mj_step` (`MHS/sdk/src/mhs/bridge/mujoco.py:164`, `:568`).  Level F1: the
MJCF declares collision geoms with contact parameters (`v1/openarm_bimanual.xml:46-48`; the floor is
`v1/scene.xml:38`), equality constraints (`:539-543`) and 16 position actuators (`:547-563`), integrated by the
engine; the bridge exposes no sensor or noise model, so F2 is not claimed, and the contact parameters (including
the adjacent-link and hand/finger self-collisions excluded at `v1/openarm_bimanual.xml:575-604`) and the actuator
parameters are the model file's, not validated against a physical arm, which the first gap records.  Determinism `none` with
seed control `none`: the clone states no determinism guarantee and has no seeding code
(`src/openarm_mujoco/v2/launch.py:30-132`), the model has no random element (`v1/openarm_bimanual.xml:18-19`), the
bridge declares determinism none (`MHS/sdk/src/mhs/bridge/mujoco.py:439-458`), and no same-state repeated-hash
comparison was run, so exact or seeded repeatability is not claimed.  Timestep 1 ms comes from
`v1/openarm_bimanual.xml:19`; the bridge reads `model.opt.timestep` and calls `mj_step` once per tick
(`MHS/sdk/src/mhs/bridge/mujoco.py:178-181`, `:564-569`), and the upstream states no frame-skip or control-decimation
constant.  `realtime_factor` 0 and clock `lockstep` because the bridge's `mj_step` loop has no sleep and simulated
time advances only inside `cap.world.step.v1` (`MHS/sdk/src/mhs/bridge/mujoco.py:546-569`), not on the launcher's
viewer clock (`src/openarm_mujoco/v2/launch.py:114-116`).  Reset `full` restores the model defaults with
`mj_resetData` + `mj_forward` (`MHS/sdk/src/mhs/bridge/mujoco.py:524-529`); the launcher's home-keyframe reset
(`src/openarm_mujoco/v2/launch.py:83-90`) is not applied, which is a gap.  Snapshot/restore is the SDK bridge's
integration-state feature (`MHS/sdk/src/mhs/bridge/mujoco.py:488-502`, `:785-796`); the upstream states no snapshot
API.  The sim gaps also record that the pinned source has no direct `mj_step` call (the managed viewer steps, the
static mode calls only `mj_forward`, `src/openarm_mujoco/v2/launch.py:119-131`), that the five model sensors
(`v1/openarm_bimanual.xml:606-612`) are not published (the served state is the bridge's time_ms/qpos/qvel/ctrl/tick/
timestep_ms/seed/native_checkpoint, `MHS/sdk/src/mhs/bridge/mujoco.py:488-506`), that the determinism claim is `none`
because the clone states no guarantee and no repeated-hash comparison was run, and that no physical OpenArm was
compared.

## Safety

Simulated R0 device.  The e-stop is the runtime's software latch: after it, no step or reset is accepted until
`mhs.safety.reset` clears the latch, and the world state stays readable.  There is no hardware e-stop, no physical
stop path and no claim of one.

Tags: mujoco, openarm, bimanual, robot arm, manipulation, simulation
