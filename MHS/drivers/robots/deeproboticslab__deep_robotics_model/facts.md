# Facts and tags for gh.deeproboticslab/deep_robotics_model

Every fact cites its source at commit `75824b516ecc8fa3f8f7ce5d6577e1e86d6b614f`: `vendor_doc` (a text file of the
clone) or `upstream_code` (an MJCF file or packaging file of the clone).  The same facts are written into `driver.py`
(`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The repository holds 3D models for eight Deep Robotics robots (Lite3, M20, M20S, X30, M20_Piper, DR02 Pro, DR02 Standard and S10) in MJCF, URDF and, where available, USD formats | vendor_doc | README.md:3 |
| The bundled models are low-resolution; high-resolution models are distributed separately | vendor_doc | README.md:5 |
| The Lite3 model is an MJCF document whose root element is `<mujoco model="Lite3">` | upstream_code | Lite3/mjcf/Lite3.xml:1 |
| The model's compiler settings declare radian angles and autolimits | upstream_code | Lite3/mjcf/Lite3.xml:18-19 |
| The torso is a body at 0 0 1 m with childclass robot and a freejoint named floating_base | upstream_code | Lite3/mjcf/Lite3.xml:48-49 |
| The torso inertial has mass 5.6056 kg | upstream_code | Lite3/mjcf/Lite3.xml:51 |
| The front-left leg's HipX, HipY and Knee hinges have ranges -0.523 to 0.523, -2.67 to 0.314 and 0.524 to 2.792 rad | upstream_code | Lite3/mjcf/Lite3.xml:55-65 |
| The other three legs declare the same three joint ranges, so the model has four legs with three hinge joints each | upstream_code | Lite3/mjcf/Lite3.xml:78-146 |
| The actuator section declares 12 motor actuators, three per leg, named `<leg>_<joint>_ctrl` | upstream_code | Lite3/mjcf/Lite3.xml:153-166 |
| Every Lite3 actuator has gear 1 and ctrlrange -30 to 30 | upstream_code | Lite3/mjcf/Lite3.xml:154-165 |
| The model references STL meshes for the torso, hip, thigh and shank from its meshes directory | upstream_code | Lite3/mjcf/Lite3.xml:27-39 |
| The model excludes contacts between the torso and each hip and between each leg's adjacent bodies | upstream_code | Lite3/mjcf/Lite3.xml:168-185 |
| The model declares two track cameras, front_camera and side_camera | upstream_code | Lite3/mjcf/Lite3.xml:148-149 |
| The sensor section declares framepos, framequat, framelinvel, frameangvel, velocimeter, accelerometer and gyro sensors | upstream_code | Lite3/mjcf/Lite3.xml:187-195 |

## Limits

The driver declares no explicit `Limit`.  The served model is the source of the one bound the bridge publishes:
`cap.world.step.v1` takes `{ticks, action: {ctrl: [12 numbers]}}`, and every `ctrl` element is bounded by the
matching actuator's `ctrlrange` of `Lite3/mjcf/Lite3.xml:154-165` (`-30` to `30`, all 12 motors).  The bridge derives
these per-actuator bounds from the loaded model and publishes them with the model reference; no number is written
into this package.  `ticks` is bounded by the family at 1 to 10000.

The device is simulated (R0), so no limit is `operator_required` and there is no site-limits overlay.

## Fidelity contract

The package has two backends that are different implementations, so `driver.py` publishes two contracts.

- **Fake backend (class-level `fidelity`, the contract `reference.json` publishes).** Engine
  `analytic:fake mujoco stand-in (no MuJoCo; placeholder joint acceleration)`, level **F0**: `fake.py` parses the MJCF
  for the 19 qpos and 18 dof coordinates and the 12 motor ctrlranges, then integrates each control as a direct joint
  acceleration and never calls MuJoCo.  Determinism `exact` with seed control `none` (the stand-in is deterministic and
  its reset zeroes the state).  `timestep_ms` 2.0 is a placeholder: the MJCF states no `<option timestep>`
  (`Lite3.xml:18-19` are its only compiler elements), so the number copies MuJoCo's library default.  `realtime_factor`
  0, clock `lockstep`, reset `full`, `snapshot_restore` true.  Its gaps say the stand-in has no dynamics, loads no STL
  mesh, resolves no contacts, inertias, friction, joint limits, gear or actuator dynamics, serves no camera or sensor
  data, was not compared with MuJoCo, and that no physical Lite3 was modelled.
- **Real simulator (`fidelity_by_backend["sim"]`, the implicit `sim` backend).** The backend imports the real `mujoco`
  library and loads `Lite3/mjcf/Lite3.xml` (`<mujoco model="Lite3">`, `Lite3.xml:1`); the step is `mujoco.mj_step`
  (`MHS/sdk/src/mhs/bridge/mujoco.py:546-570`).  Engine `mujoco`, level **F1**: the model gives rigid bodies and
  inertials with collision geoms (`Lite3.xml:45` and `:48-146`), contact exclusions (`:168-185`), and direct motor
  torque with gear 1 and ctrlrange -30 to 30 (`:153-166`); the collision geoms set contype 0 and conaffinity 1
  (`:12`), so the robot's links do not collide with each other, and the seven declared sensors (`:187-195`) are not
  published and no noise model is declared, so F2 is not claimed.  Determinism is `none` with seed control `none`:
  the pinned source states no determinism claim or seed control (`Lite3.xml:1-196`), the SDK bridge advertises
  determinism `none` (`mujoco.py:444-460`), and its reset restores the model defaults with `mj_resetData` +
  `mj_forward` and does not use the accepted seed (`mujoco.py:526-529`;
  `MHS/sdk/src/mhs/driver/families.py:2100-2104`); no same-seed replay comparison is provided.  `timestep_ms` 2.0 is
  the library default because the model states no `<option timestep>` (`Lite3.xml:1-196` contains no `<option>`); the
  bridge reads `model.opt.timestep` from the loaded model (`mujoco.py:178-181`) and `sim.lock.json` resolves
  `mujoco==3.17.0`, whose default is 0.002 s.  The clone does not state the number.  `realtime_factor` 0 (the bridge
  does not sleep, `mujoco.py:546-570`), clock `lockstep`, reset `full` (`mj_resetData` + `mj_forward`,
  `mujoco.py:526-527`), `snapshot_restore` true (the bridge's `mj_stateSize`/`mj_getState`/`mj_setState` integration
  checkpoint, `mujoco.py:608-618` and `:785-812`).  Its gaps say the pinned source states no timestep, determinism,
  seed control, clock or pacing; that the collision geoms are contype 0 so the robot's links do not self-collide; that
  nothing is rendered or published from the cameras (`Lite3.xml:148-149`) or sensors (`Lite3.xml:187-195`); that one
  model of eight is served; that the fake is a separate F0 stand-in; and that no physical Lite3 was compared, so F3 is
  not claimed.

## Safety

Simulated R0 device.  The e-stop is the runtime's software latch: after it, no step or reset is accepted until
`mhs.safety.reset` clears the latch, and the world state stays readable.  There is no hardware e-stop, no physical
stop path and no claim of one.

Tags: mujoco, lite3, deep-robotics, quadruped, robot, simulation
