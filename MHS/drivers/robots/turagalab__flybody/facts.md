# Facts and tags for gh.turagalab/flybody

Every fact cites its source at commit `d015e9bfe441bd90ae431bac24c55cb74bdbce26`. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The model sets its integration step to 0.0001 s, gravity (0, 0, -981), density 0.00128 and viscosity 0.000185 | upstream_code | flybody/fruitfly/assets/fruitfly.xml:4 |
| The environment loads the model from assets/fruitfly.xml (the file this package carries as model.xml) | upstream_code | flybody/fruitfly/fruitfly.py:21 |
| The floor scene includes fruitfly.xml and adds a 5 by 5 plane floor at z -0.132 | upstream_code | flybody/fruitfly/assets/floor.xml:10-13 |
| The walker spawns at (0, 0, 0.1278) m | upstream_code | flybody/fruitfly/fruitfly.py:23 |
| The action groups are adhesion, head, mouth, antennae, wings, abdomen, legs and user, each disabled until it is enabled | upstream_code | flybody/fruitfly/fruitfly.py:24-32 |
| The root body carries the free joint named 'free' | upstream_code | flybody/fruitfly/assets/fruitfly.xml:309 |
| The actuator section declares the model's actuators as general and adhesion elements | upstream_code | flybody/fruitfly/assets/fruitfly.xml:819-898 |
| The default section scales the meshes by 0.1 and gives the geoms friction 0.5 | upstream_code | flybody/fruitfly/assets/fruitfly.xml:9-10 |
| The main default class makes every general actuator ctrl-limited | upstream_code | flybody/fruitfly/assets/fruitfly.xml:11 |
| Each mesh asset is a file attribute naming an .obj in the same directory as fruitfly.xml, starting with head_body.obj | upstream_code | flybody/fruitfly/assets/fruitfly.xml:219 |

Model: `model.xml` is a byte-identical copy of `flybody/fruitfly/assets/fruitfly.xml` (918 lines, 65 787 bytes). The
mesh elements name bare `.obj` files (`fruitfly.xml:219`). Those files are not beside the package copy. The sim
bridge uses an absolute path computed at run time to load the unmodified clone file
`flybody/fruitfly/assets/fruitfly.xml`, the path selected by `fruitfly.py:21`. The mesh filenames resolve beside
that XML without rewriting it. The fake backend keeps loading the package's `model.xml` and opens no mesh.

Fake backend: the MuJoCo engine is not installed where the gate runs. The card's mock path is the upstream simulator,
so `fake.py` is a stand-in `mujoco` module that parses the integration step and the joint and actuator counts of
`model.xml` and advances a minimal state (time and qpos = qvel * timestep). It computes no equations of motion,
contacts, adhesion or actuator dynamics; it reads each actuator's `ctrlrange` and `ctrllimited` from the model's
default classes (model review 2026-11-05: the author's stand-in published none). The class-level `fidelity` is that
stand-in's contract: engine `analytic:fake_mujoco`, F0, exact determinism with `seed_control` none, 0.1 ms,
`realtime_factor` 0, lockstep, full reset and snapshot/restore by the bridge's copied state. Its `gaps` state the
absence of dynamics, the mesh/geometry omission and that it was not compared with MuJoCo or a physical fly.

Real simulator: the `sim` backend loads the clone's unmodified `flybody/fruitfly/assets/fruitfly.xml` and steps it
with the real `mujoco` module (`MHS/sdk/src/mhs/bridge/mujoco.py:163-164,564-569`). `fidelity_by_backend["sim"]` is
that contract: engine `mujoco` (the MJCF document at `flybody/fruitfly/assets/fruitfly.xml:1`; the upstream loads it
with `mjcf.from_path` at `flybody/fruitfly/fruitfly.py:181` and sets controls at
`flybody/fruitfly/fruitfly.py:544`), F1 (rigid bodies, joints and contacts only; F2 is not claimed), determinism
none with `seed_control` none (the raw model has no random element, but the pinned source states no determinism
guarantee and no repeat or replay comparison was run; the bridge's reset restores the model defaults with
`mj_resetData` + `mj_forward` and ignores the seed, which it records only,
`MHS/sdk/src/mhs/bridge/mujoco.py:526-529`; upstream `apply_action` discards `random_state` at
`flybody/fruitfly/fruitfly.py:534`, and the task reset only zeroes its step counter at
`flybody/tasks/base.py:193-195`), timestep 0.1 ms from `flybody/fruitfly/assets/fruitfly.xml:4` (the bridge reads
`model.opt.timestep` at `MHS/sdk/src/mhs/bridge/mujoco.py:179-181` and runs one `mj_step` per tick), `realtime_factor`
0, lockstep, full reset (`mj_resetData` + `mj_forward`, `mujoco.py:526-529`) and native snapshot/restore
(`mj_getState`/`mj_setState`, `mujoco.py:606-617,785-812`). Its `gaps` state the differences: the raw XML's free
joint (`flybody/fruitfly/assets/fruitfly.xml:309`) is removed by the upstream build
(`flybody/fruitfly/fruitfly.py:186-187`) and the walker attached to an arena (`flybody/tasks/base.py:129-134`); the
task builds override the physics/control timestep to 5e-5/2e-4 s (flight) and 2e-4/2e-3 s (walking)
(`flybody/tasks/constants.py:9-17`, `flybody/tasks/base.py:158-160`); the task build's body-part removal, filters,
wing gains and ellipsoid fluid coefficients (`flybody/fruitfly/fruitfly.py:204-340`,
`flybody/tasks/base.py:300-365`) are not applied, so the raw wing-fluid geoms get no `fluidshape`/`fluidcoef`
(`flybody/fruitfly/assets/fruitfly.xml:74-75,388,399`); the dm_control observables, rewards and termination
(`flybody/fly_envs.py:94-97`) are not served; the upstream states no seed control, wall-clock step duration or snapshot
interface; and no physical fly was compared, so F3 is not claimed. `sim.lock.json` records the run of this backend in
its container.

Limits: the step limits are the model's per-actuator `ctrlrange`, which the bridge derives from the stand-in's
reading of `model.xml` (`upstream_code`, ref `model.xml:actuator_ctrlrange`): the main default makes every actuator
ctrl-limited (`flybody/fruitfly/assets/fruitfly.xml:11`) and the default classes give the ranges (the wings -1 to 1,
the adhesion actuators 0 to 1, each leg joint its own). No Limit is declared and no operator overlay is needed.

Tags: mujoco, fruit-fly, drosophila, biomechanics, simulation
