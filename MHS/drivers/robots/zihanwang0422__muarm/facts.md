# Facts and tags for gh.zihanwang0422/muarm

Every fact cites its source at commit `9d328f16df05b5a6199ebd0c59048d58c6cd6326`, path from the clone root. The same
facts are written into `driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this
page. The package serves the card's first MJCF model, `learning/assets/panda_pick_place.xml` (card `models[0]`).

| fact | source | ref |
|---|---|---|
| The package's model is the MJCF scene panda_pick_place, whose root element is `<mujoco model="panda_pick_place">` | upstream_code | learning/assets/panda_pick_place.xml:1 |
| The pick_place scene includes ../../models/franka_emika_panda/scene.xml | upstream_code | learning/assets/panda_pick_place.xml:2 |
| The pick_place scene adds a target site and a pick_obj body with a freejoint and a box geom | upstream_code | learning/assets/panda_pick_place.xml:4-8 |
| The included scene.xml includes panda.xml | upstream_code | models/franka_emika_panda/scene.xml:2 |
| panda.xml declares the radian angle unit, autolimits and the assets mesh directory | upstream_code | models/franka_emika_panda/panda.xml:2 |
| panda.xml sets the implicitfast integrator in its option element and states no timestep | upstream_code | models/franka_emika_panda/panda.xml:4 |
| The panda default class sets joint armature 0.1, damping 1, axis 0 0 1 and range -2.8973 to 2.8973 | upstream_code | models/franka_emika_panda/panda.xml:9 |
| The panda default general actuator sets ctrlrange -2.8973 to 2.8973 and forcerange -87 to 87 | upstream_code | models/franka_emika_panda/panda.xml:10 |
| The finger default class makes its joints slide with range 0 to 0.04 | upstream_code | models/franka_emika_panda/panda.xml:11-12 |
| joint2 overrides the default joint range to -1.7628 to 1.7628 | upstream_code | models/franka_emika_panda/panda.xml:144 |
| joint4 overrides the default joint range to -3.0718 to -0.0698 | upstream_code | models/franka_emika_panda/panda.xml:159 |
| joint6 overrides the default joint range to -0.0175 to 3.7525 | upstream_code | models/franka_emika_panda/panda.xml:178 |
| The model has eight general actuators: actuator1 to actuator7 act on joint1 to joint7, and actuator8 acts on the split tendon of the two finger joints | upstream_code | models/franka_emika_panda/panda.xml:264-278 |
| actuator2, actuator4 and actuator6 override the default ctrlrange with -1.7628 to 1.7628, -3.0718 to -0.0698 and -0.0175 to 3.7525 | upstream_code | models/franka_emika_panda/panda.xml:266-273 |
| actuator8 has ctrlrange 0 to 255 on the split tendon and forcerange -100 to 100 | upstream_code | models/franka_emika_panda/panda.xml:275-277 |
| The two finger joints are coupled by an equality constraint | upstream_code | models/franka_emika_panda/panda.xml:260-261 |
| The model has a home keyframe with qpos `0 0 0 -1.57079 0 1.57079 -0.7853 0.04 0.04` and ctrl `0 0 0 -1.57079 0 1.57079 -0.7853 255` | upstream_code | models/franka_emika_panda/panda.xml:280-281 |
| The upstream environment says it builds the model from an XML string, avoiding relative-path include issues when the XML is not co-located with the robot assets | upstream_code | learning/robots/panda.py:3-5 |
| That loader includes scene.xml in its XML string and passes an assets dictionary of the mesh files to mujoco.MjModel.from_xml_string | upstream_code | learning/robots/panda.py:64-79 |

Limits: the driver declares none. The only bound of the step action is `action.ctrl`, which the bridge derives per
actuator from the model's `actuator_ctrlrange` (`cap.world.step.v1` in `reference.json`); it is a bound of the model,
not a number this package invents. The device is simulated (R0), so no limit is `operator_required` and no
`site-limits.example.json` is needed.

The card's entry symbols are Gymnasium environment classes (`learning/robots/panda.py:82` `FrankaPandaEnv`,
`learning/robots/so_arm.py:29` `SoArm100Env`; and the three `panda_mujoco_gym` environments). They exist in the
clone, but this package serves the card's first MJCF model directly through `MujocoDriver` (the card's `helper`), so
it declares no `native` class; the environments are not served. Their reset and step behavior is not part of this
package.

Model load: `model_xml` is a wrapper, not a second model. It includes `learning/assets/panda_pick_place.xml` by
absolute path and restates the asset directory in a `<compiler>` placed after the include. The wrapper is needed
because the included robot model sets `meshdir="assets"` (`models/franka_emika_panda/panda.xml:2`) and MuJoCo
resolves an included compiler's mesh directory against the top-level scene's directory, so a path load would look
for `learning/assets/assets` (absent). The upstream loader builds the model from an XML string with an absolute scene
include and the mesh bytes as assets for the same reason (`learning/robots/panda.py:3-5,64-79`); the wrapper keeps
the upstream scene verbatim and only restates the mesh directory. `_model_name` keeps the derived ctrlrange citation
`learning/assets/panda_pick_place.xml:actuator_ctrlrange`.

Fidelity depends on the backend (`driver.py`). `fidelity_by_backend["fake"]` is the FAKE backend's F0 contract:
`fake.py` is a pure-Python stand-in for the `mujoco` module, not MuJoCo, with placeholder first-order integration,
no mesh, contact, equality or tendon resolver, and the bridge's basic checkpoint profile. Its `engine` is
`analytic:FakeMujoco`, its `fidelity_level` is F0, and its `timestep_ms` 2.0 is a placeholder because `panda.xml:4`
states only `integrator="implicitfast"` and no `<option timestep>`, so the clone states no time step. Its `gaps` say
what the stand-in leaves out and that it was not compared with MuJoCo.

`fidelity_by_backend["sim"]` is the REAL simulator's complete F1 contract. MuJoCo is the library the upstream loads
(`learning/robots/panda.py:79`) and steps (`learning/envs/base_env.py:132-133`); the bridge imports the real `mujoco`
module for a backend name not in `backends` and steps the same model. Determinism is `none`: the clone states no
bit-exact replay or seed control for the MJCF physics; its seed controls the Gymnasium task reset and goal draw
(`learning/envs/base_env.py:102-103` and `:118-119`; `learning/envs/tasks/pick_place.py:24-39`), which this package
does not serve, and the served reset ignores `cap.world.reset.v1`'s seed. The pinned source states no physics
timestep: `panda.xml:4` sets only `integrator="implicitfast"`, and `panda_pick_place.xml`, `scene.xml` and `panda.xml`
contain no `<option timestep>`; the bridge reads `model.opt.timestep` from the compiled model at load
(`mhs/bridge/mujoco.py:179-181`) and the derived fidelity publishes it, so the source gap is in the sim gaps below.
The upstream environment's control period is `model.opt.timestep * n_substeps` with its default `n_substeps` 20
(`learning/envs/base_env.py:49` and `:65`), while one bridge tick is one `mj_step` (`mhs/bridge/mujoco.py:564-570`).
`realtime_factor` is 0 because the served step loop calls `mj_step` without sleeping (`mhs/bridge/mujoco.py:559-570`)
and the upstream environment's step loop does not sleep either (`learning/envs/base_env.py:130-133`; the demo's sleep
helper is outside the environment, `learning/play.py:43-53`), the clock is `lockstep` (`mhs/bridge/mujoco.py:564-570`
and `:522-529`), and reset is `full` for the bridge's `mj_resetData` + `mj_forward` defaults
(`mhs/bridge/mujoco.py:522-529`), not the upstream keyframe and task reset (`learning/envs/base_env.py:105-123`).
`snapshot_restore` is true because the real module provides the MuJoCo integration-state codec
(`mhs/bridge/mujoco.py:607-617,635-637,785-812`); the served upstream model and environments state nothing about
snapshots. The sim gaps list the omitted F2 sensor and noise model and the model-file-only actuator model, the
upstream IK action and task/reward/observation spaces that are not served, the time step the source does not state,
and that no physical device was compared: F3 is not claimed.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch, and the state stays readable.

Tags: arm, franka, manipulation, mujoco, panda, robot, simulation
