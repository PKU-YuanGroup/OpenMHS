# Facts and tags for gh.yueruyin/robot-unitree-g1

Every fact cites its source at commit `5de811e5ef85407d99f59ca605f90df6f51df601`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md) or `upstream_code` (`path/in/clone.py:LINE`).  The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The project describes itself as a control-system implementation for the Unitree G1 humanoid simulated with the MuJoCo physics engine, covering whole-body control, walking, squatting, arms and fingers | vendor_doc | README.md:5 |
| The project advertises full 53-degree-of-freedom whole-body control of the G1 | vendor_doc | README.md:12 |
| The documented way to run the simulation is `python deploy/deploy_mujoco53.py` | vendor_doc | README.md:65 |
| The deployment script imports mujoco and mujoco.viewer | upstream_code | deploy/deploy_mujoco53.py:6-7 |
| main() requires a positional config_file argument for the deployment config | upstream_code | deploy/deploy_mujoco53.py:1919 |
| main loads the MJCF named by the config with mujoco.MjModel.from_xml_path(xml_path), builds MjData, and overwrites model.opt.timestep with config.simulation_dt | upstream_code | deploy/deploy_mujoco53.py:1937-1939 |
| main opens a passive MuJoCo viewer over the model and data | upstream_code | deploy/deploy_mujoco53.py:1993 |
| The simulation loop advances the model with mujoco.mj_step(model, data) | upstream_code | deploy/deploy_mujoco53.py:2044 |
| The config points xml_path at resources/g1/scene53.xml | upstream_code | deploy/config/g1_53.yaml:3 |
| The config sets simulation_dt to 0.002 s | upstream_code | deploy/config/g1_53.yaml:8 |
| The scene model is named g1_53dof scene and includes g1_53dof.xml | upstream_code | resources/g1/scene53.xml:1-2 |
| The scene worldbody contains a plane floor named floor | upstream_code | resources/g1/scene53.xml:35-37 |
| The scene adds free-floating box1 and box2 bodies to the included robot | upstream_code | resources/g1/scene53.xml:39-58 |
| The scene adds two drawer slide joints with range -0.8 to 0 | upstream_code | resources/g1/scene53.xml:114-126 |
| The scene adds a free-floating glass_panel body | upstream_code | resources/g1/scene53.xml:132-133 |
| The included robot model is named g1_53dof and its compiler uses radians with meshes under meshes/ | upstream_code | resources/g1/g1_53dof.xml:1-2 |
| The robot pelvis body sits at 0.80 -1.55 0.763 and carries a free joint named floating_base_joint | upstream_code | resources/g1/g1_53dof.xml:96-100 |
| The actuator section declares one motor actuator per robot joint (53 motors) and none of them carries a ctrlrange attribute | upstream_code | resources/g1/g1_53dof.xml:812-887 |

Limits: the driver declares none.  The only bounds are those the catalogue and the bridge derive: `ticks` is bounded
from 1 to `max_ticks` (10000 by default) by the bridge input schema, and the scene's 53 motors declare no `ctrlrange`,
so the bridge publishes `action.ctrl` as `operator_required`: the endpoint refuses a step that sets it
(`MHS.SAFETY.LIMITS_UNSET`, before any native call) until the site's `site-limits.json` bounds it, and a
step without `action` keeps the controls as they are. `site-limits.example.json` is operator example data
(-10 to 10 for every control), not a bound of the model; the package invents none.  The model's joint ranges and `actuatorfrcrange` values constrain joint positions and torques in MuJoCo,
not the `data.ctrl` value that `cap.world.step.v1` writes.

Model shape as served: the scene has 83 qpos and 79 qvel values (three scene free bodies, two drawer slide joints, the
robot free base and 53 robot hinges) and 53 motor actuators.  The world state carries the full arrays.

Fidelity contracts (`driver.py`): the class-level `fidelity` describes the FAKE backend, this package's `mujoco`
stand-in (`fake.py`): engine `analytic:FakeMujoco (placeholder velocity integration, no MuJoCo)`, level F0,
determinism `none` with `seed_control` `none` (the stand-in has no random draw and the bridge's reset uses no seed),
timestep 2 ms (the deployed `simulation_dt` 0.002 s of `deploy/config/g1_53.yaml:8`, assigned at
`deploy/deploy_mujoco53.py:1939`), `realtime_factor` 0, clock `lockstep`, reset `full`, snapshot and restore through
the bridge's basic profile.  `fidelity_by_backend["sim"]` is the REAL simulator's complete contract: engine `mujoco` (the upstream loads the
scene with `mujoco.MjModel.from_xml_path` at `deploy/deploy_mujoco53.py:1937` and steps with `mj_step` at `:2044`; the
SDK bridge does the same for the served backend, `MHS/sdk/src/mhs/bridge/mujoco.py:160-166, 546-571`), level F1
(rigid-body dynamics with contacts; the scene's floor and collision geoms are at
`resources/g1/scene53.xml:35-238`), determinism `none` with `seed_control` `none` (the pinned source states no seed; its
unseeded random draws are the IK perturbation at `deploy/deploy_mujoco53.py:479` and Python's random in the RRT planner
at `deploy/rrt/RRT_star.py:78-82`, neither of which the served step runs; the bridge publishes determinism none and its
reset takes no seed), timestep 2 ms (the pinned source does not state it: the scene declares no `<option>`, and the
0.002 s `simulation_dt` at `deploy/config/g1_53.yaml:8` is assigned to `model.opt.timestep` only by the deploy script at
`deploy/deploy_mujoco53.py:1939`, which this driver does not run; the bridge reads `model.opt.timestep` from the pinned
mujoco 3.17.0, `sim.lock.json:38`, and the gap says the clone does not state the number), `realtime_factor` 0 and clock
`lockstep` for the served bridge (the SDK step loop never sleeps, `MHS/sdk/src/mhs/bridge/mujoco.py:546-571`; the
upstream's own viewer loop sleeps at `deploy/deploy_mujoco53.py:2094-2098`; this driver does not pace), reset `full`
through `mj_resetData` + `mj_forward` (`MHS/sdk/src/mhs/bridge/mujoco.py:521-529`), snapshot and restore through
MuJoCo's `mj_getState`/`mj_setState` integration-state API (`MHS/sdk/src/mhs/bridge/mujoco.py:502, 608-618, 785-812`),
and gaps for what the engine does not model, for the timestep the clone does not state, and that no physical device was
compared.  Both gap lists say what each backend leaves out; the fake gate checks the fake backend only and the
real-engine contract is recorded by a run on the `sim` backend in `sim.lock.json`.

Safety: simulated R0 device.  The e-stop is the runtime's software latch (the MuJoCo model has no stop command); after
it no step or reset is accepted until `mhs.safety.reset` clears the latch, and the state stays readable.

Tags: unitree, g1, humanoid, mujoco, simulation, whole-body, legged
