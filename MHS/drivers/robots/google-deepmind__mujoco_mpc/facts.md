# Facts and tags for gh.google-deepmind/mujoco_mpc

Every fact cites its source at commit `ff572a21e7c2bf9fda62e1862a758da7e9a8719b`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md) or `upstream_code` (`path/in/clone:LINE`). The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

The package serves the card's `models[0]`, the MJCF task `mjpc/tasks/fingers/task.xml`, as a `MujocoDriver`. It
reads the model file (and its `../common.xml` include) from the read-only clone; the package copies neither the model
nor its assets.

| fact | source | ref |
|---|---|---|
| MJPC is an interactive application and software framework for real-time predictive control with MuJoCo, developed by Google DeepMind | vendor_doc | README.md:14-16 |
| MJPC supports multiple shooting-based planners: iLQG and Gradient Descent are derivative-based and Predictive Sampling is derivative-free | vendor_doc | README.md:18-21 |
| An MJPC task needs an MJCF file that describes the simulated model and the task parameters and a C++ file that implements the residual | vendor_doc | docs/OVERVIEW.md:108-111 |
| The Fingers task loads fingers/task.xml from XmlPath and is named FreeFingers | upstream_code | mjpc/tasks/fingers/fingers.cc:25-28 |
| The Fingers task is registered in the MJPC task list | upstream_code | mjpc/tasks/tasks.cc:54 |
| The task XML's root model is named 'Free-Floating Fingers' | upstream_code | mjpc/tasks/fingers/task.xml:1 |
| The task XML includes ../common.xml, the shared visual assets and materials | upstream_code | mjpc/tasks/fingers/task.xml:2 |
| The model integrates with timestep 0.001 s, an elliptic friction cone, five noslip iterations and the implicit integrator | upstream_code | mjpc/tasks/fingers/task.xml:4 |
| The object and target bodies each have a free joint and a box geom; the object's collision default class sets mass 0.2 and its visual class mass 0.001 | upstream_code | mjpc/tasks/fingers/task.xml:43-68 |
| The finger_a and finger_b bodies each have three slide joints along x, y and z | upstream_code | mjpc/tasks/fingers/task.xml:73-84 |
| The six intvelocity actuators A_x, A_y, A_z, B_x, B_y and B_z each have ctrlrange -.99 to .99, ctrllimited true and kp 1000; the x and y actranges are -1 to 1 and the z actranges 0 to 1.4 | upstream_code | mjpc/tasks/fingers/task.xml:93-100 |
| The home keyframe holds 20 qpos values (two free joints of 7 and six slides) and 6 act values | upstream_code | mjpc/tasks/fingers/task.xml:20-34 |
| The sensors are the user sensors Reach (dim 6), Bring (dim 3) and Control (dim 6), plus framepos sensors for both fingers, the object and the six sites | upstream_code | mjpc/tasks/fingers/task.xml:101-114 |
| The Fingers residual subtracts each finger's position from the object's, writes the distance of three object sites to their target sites, and copies data->ctrl for each of model->nu actuators | upstream_code | mjpc/tasks/fingers/fingers.cc:34-54 |

Limits: the driver declares none. The bridge derives the `cap.world.step.v1` input `action.ctrl` from the model itself
(one interval per actuator, `actuator_ctrlrange`; the class source is `upstream_code` and the reference is the model
file at the pinned commit), so no `operator_required` bound is needed and no number is copied into a `Limit`. The
model's own step is 0.001 s (`task.xml:4`), and `ticks` is the class input (1 to 10000).

Fidelity contracts (`driver.py`): the class-level `fidelity` is the FAKE backend's own F0 contract, and
`fidelity_by_backend["sim"]` is the real simulator's F1 contract. The fake is `analytic:fake_mujoco`, a stand-in for
the `mujoco` library with a placeholder first-order integration, no contacts, friction, inertia, actuator or sensor
dynamics, no free-body motion, meshes or textures, and a basic fallback checkpoint; it is exact because it draws no
random numbers. The sim backend is the SDK MuJoCo bridge loading the same MJCF and stepping it with `mujoco.mj_step`
(`MHS/sdk/src/mhs/bridge/mujoco.py:160-181`, `:546-568`), the same engine the upstream MJPC app uses
(`mjpc/app.cc:330`, `:356`; `README.md:14-16`): F1 because it integrates the free bodies and contacts and applies
the six intvelocity actuators (`task.xml:4`, `:43-100`), but the contact and actuator parameters are only the
MJCF's: the object-target contact pair is excluded (`task.xml:89-91`), the target geom has contype/conaffinity 0
(`task.xml:68`), and there is no contact or actuator noise or measured friction/actuator model; the served state also
exposes no sensor model (the Reach, Bring, Control and framepos sensors at `task.xml:101-114` are declared and not
read), so F2 is not claimed. Its determinism is `none` because the clone states no seed control for the physics and
the bridge publishes determinism none (`MHS/sdk/src/mhs/bridge/mujoco.py:439-462`, `:522-529`); the planner's
unseeded `absl::BitGen` (`mjpc/trajectory.cc:139-153`, `mjpc/planners/sampling/planner.cc:331-345`) and the app's
optional control noise (`mjpc/app.cc:292-300`) are not served. The physics step is the model's 0.001 s
(`task.xml:4`; `MHS/sdk/src/mhs/bridge/mujoco.py:179-181`), not the planner's 0.005 s `agent_timestep`
(`task.xml:11`; `mjpc/agent.cc:74`, `:104`, `:288`); the served bridge does not run the agent. `realtime_factor` is
0 and the clock is lockstep because the bridge steps `mj_step` and never sleeps
(`MHS/sdk/src/mhs/bridge/mujoco.py:546-570`), while the upstream MJPC app's `sim_percent_realtime` pacing and
`syncMisalign`/`simRefreshFraction` loop (`mjpc/app.cc:44-45`, `:59-64`, `:306-312`) is not served. The reset is
full (`mj_resetData` + `mj_forward`; `MHS/sdk/src/mhs/bridge/mujoco.py:522-529`), not the upstream home keyframe
(`mjpc/app.cc:421-423`; `task.xml:20-34`); snapshot/restore is the bridge's MuJoCo integration-state codec
(`MHS/sdk/src/mhs/bridge/mujoco.py:607-617`, `:785-812`) on the pinned mujoco 3.17.0 (`sim.lock.json:29`, `:38`),
not an upstream feature; the clone's Python setup only requires `mujoco >= 3.1.1` (`python/setup.py:291`) and its
C++ build pins MuJoCo commit `088079eff0450e32b98ee743141780ed68307506` (`CMakeLists.txt:58-59`), so the served
Python engine build is the wheel's, not the C++ pin; there is no rendering, camera or image, the MJPC
residual/planners/GUI are not served, and no physical device was modelled or compared.

Safety: simulated R0 device (`world.sim`). The e-stop is the runtime's software latch; no native stop exists and no
physical stop is claimed. After the latch no step or reset is accepted until `mhs.safety.reset` clears it, and the
integration state stays readable.

Tags: mujoco, mujoco-mpc, simulation, manipulation, fingers, world-sim
