# Facts and tags for gh.elijah-waichong-chan/go2-convex-mpc

Every fact cites its source at commit `1c63c6a762779887ab0431fd60db681dede6cb32`: `vendor_doc` (a text file of the
clone) or `upstream_code` (an MJCF, Python or packaging file of the clone).  The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The repository implements a convex model predictive controller for the Unitree Go2 quadruped, including contact-force optimization, centroidal linearized dynamics, Raibert-style foot planning, swing-leg path generation and MuJoCo simulation | vendor_doc | README.md:1-2 |
| The upstream MuJoCo model class resolves models/MJCF/go2/scene.xml and loads it with mujoco.MjModel.from_xml_path, then creates its data with mujoco.MjData | upstream_code | src/convex_mpc/mujoco_model.py:14-21 |
| The primary scene is the MJCF model 'go2 scene' and includes go2.xml from the same directory | upstream_code | models/MJCF/go2/scene.xml:1-2 |
| The scene adds a floor plane, two low boxes and a rising row of boxes along the x axis | upstream_code | models/MJCF/go2/scene.xml:19-31 |
| The robot model is named go2, is compiled in radians with meshdir assets and autolimits, and sets the elliptic friction cone with impratio 100 | upstream_code | models/MJCF/go2/go2.xml:1-4 |
| The quadruped root body base_link is at z=0.445 m and is attached to the world by a freejoint | upstream_code | models/MJCF/go2/go2.xml:63-68 |
| The go2 default class gives its motor elements the control range -23.7 to 23.7 | upstream_code | models/MJCF/go2/go2.xml:10 |
| The knee default class overrides the motor control range to -45.43 to 45.43 | upstream_code | models/MJCF/go2/go2.xml:22-25 |
| The joint ranges are abduction -1.0472 to 1.0472 rad, front hip -1.5708 to 3.4907 rad, back hip -0.5236 to 4.5379 rad and knee -2.7227 to -0.83776 rad | upstream_code | models/MJCF/go2/go2.xml:9-24 |
| The actuator block declares 12 motor actuators, one hip, thigh and calf per leg, named in FR, FL, RR and RL order | upstream_code | models/MJCF/go2/go2.xml:222-235 |
| The model provides a home keyframe with 19 qpos values (a floating base plus 12 joints) and 12 ctrl values | upstream_code | models/MJCF/go2/go2.xml:285-288 |
| The sensor section declares joint position, velocity and actuator force sensors for all 12 joints, plus IMU orientation, gyroscope, accelerometer, position and linear velocity at the imu site | upstream_code | models/MJCF/go2/go2.xml:237-283 |
| The demos run the simulation at SIM_HZ 1000 with SIM_DT 1/1000 s | upstream_code | examples/ex00_demo.py:83-85 |
| The demos assign SIM_DT to model.opt.timestep before the simulation loop | upstream_code | examples/ex00_demo.py:185-186 |
| The demo loop advances each physics step with mj_step1, writes the held joint torques through set_joint_torque, then calls mj_step2 | upstream_code | examples/ex00_demo.py:311-314 |
| The model wrapper looks up each leg's hip, thigh and calf actuator ids by name and writes torque[0], torque[1] and torque[2] to data.ctrl | upstream_code | src/convex_mpc/mujoco_model.py:30-39 |
| set_joint_torque assigns the 12-value torque vector in FL, FR, RL, RR leg order | upstream_code | src/convex_mpc/mujoco_model.py:41-46 |
| The second scene, scene_terrain.xml, includes go2.xml and adds two height fields and obstacle geometry; this package serves the primary scene.xml | upstream_code | models/MJCF/go2/scene_terrain.xml:1-16 |
| The package requires Python 3.10 or newer below 3.11 | upstream_code | pyproject.toml:8 |
| The README recommends Linux for the project and states that other operating systems were not tested | vendor_doc | README.md:67-68 |

## Limits

The driver declares no explicit `Limit`; the served model is the source of the one bound the bridge publishes.
`cap.world.step.v1` takes `{ticks, action: {ctrl: [12 numbers]}}`.  Each `ctrl` element is bounded by the matching
actuator's `ctrlrange` in `models/MJCF/go2/go2.xml`: the eight hip and thigh motors inherit `-23.7` to `23.7` from
the `go2` default class at line 10, and the four knee motors inherit `-45.43` to `45.43` from the `knee` default
class at lines 22-25.  The bridge derives these per-actuator bounds from the loaded model and publishes them with
the model reference; no number is written into this package as a Limit.  `ticks` is bounded by the family at 1 to
10000.

The device is simulated (R0), so no limit is `operator_required` and there is no site-limits overlay.

## Fidelity contract

`driver.py` `fidelity = {...}` describes the FAKE backend (the class-level contract the gate and the committed
reference publish by default): engine `analytic:fake_mujoco`, level F0 (kinematic/analytic stand-in for the `mujoco`
module, no rigid-body dynamics), determinism `exact` with seed control `none` (the stand-in draws no random number),
timestep 2 ms (the stand-in's placeholder copy of MuJoCo's library default, `fake.py` `_FALLBACK_TIMESTEP`, because
`models/MJCF/go2/go2.xml:4` states no `<option timestep>`), `realtime_factor` 0, clock `lockstep`, reset `full`, and
snapshot/restore through the stand-in's `mj_stateSize`/`mj_getState`/`mj_setState`.  Its gaps say that the stand-in
has no dynamics, loads no mesh or texture, resolves no contact, friction, actuator or sensor model, starts at zero
instead of the model's base height and home keyframe, uses the model ctrl order FR, FL, RR, RL while the upstream
torque vector is FL, FR, RL, RR, does not pace wall-clock time, publishes no rendering or sensor stream, serves only
the primary scene, and was never compared with the engine or a physical Go2.

`driver.py` `fidelity_by_backend["sim"]` describes the REAL simulator: engine `mujoco` (`MjModel.from_xml_path` and
`MjData` at `src/convex_mpc/mujoco_model.py:20-21`; the demos step with `mj_step1`/`mj_step2` at
`examples/ex00_demo.py:311-314`; the served bridge loads the same scene and calls `mujoco.mj_step`), level F1
(rigid-body MJCF with contacts, no F2 actuator/sensor/noise claim), determinism `none` with seed control `none` (the
clone has no seed or random call on the simulation path, `cap.world.reset.v1`'s seed is not used, and no same-state
repeated-hash comparison was run), timestep unstated (the served scene has no `<option timestep>`, so `timestep_ms`
is the 0 not-stated marker and the bridge reports the effective `model.opt.timestep`; the gap records that the demos
set `model.opt.timestep` to 1 ms and run a 5-step control decimation, which the raw-scene bridge does not apply),
`realtime_factor` 0 (the physics loop does not sleep; only the separate replay viewer uses `REALTIME_FACTOR = 1`),
clock `lockstep`, reset `full`, and snapshot/restore through the bridge's MuJoCo integration-state codec
(`sim.lock.json` resolves `mujoco==3.17.0`). Its gaps say that only F1 rigid-body/contact dynamics is claimed, that
the upstream MPC, gait, leg controller and torque saturation are not served, that the pinned source states no
timestep and the demos' 1 ms step and 5-step control decimation are not reproduced, that the clone states no seed
control, that reset does not apply the demo's initial pose or the home keyframe, that the ctrl order differs, that
the served backend is not wall-clock paced, that sensors and rendering are not published, that only the primary
scene is served, and that no physical device was compared (F3 is not claimed); the fake is the separate F0 stand-in
and was not compared with the simulator.

## Safety

Simulated R0 device.  The e-stop is the runtime's software latch: after it, no step or reset is accepted until
`mhs.safety.reset` clears the latch, and the world state stays readable.  There is no hardware e-stop, no physical
stop path and no claim of one.  The package never drives a real robot; the clone's controller stack is not served.

Tags: mujoco, unitree, go2, quadruped, locomotion, mpc, simulation, robot
