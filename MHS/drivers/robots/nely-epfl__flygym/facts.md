# Facts and tags for gh.nely-epfl/flygym

Every fact cites its source at commit `38c8ec61034cd59bc5ba0de20688d4a3c0000d60`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md, or a PDF page as `docs/manual.pdf:PAGE`) or
`upstream_code` (`path/in/clone.py:LINE`). The same facts are written into `driver.py` (`facts = [...]`); the
reference file is generated from the driver, not from this page.

The package serves the card's first model, the MJCF document `src/flygym/assets/model/flybody/fruitfly.xml`
(`models[0]`), as a `MujocoDriver`. `model_xml` is that pinned file with only `meshdir` resolved, and the fake
parses the same string. The compiler sets `meshdir="assets"` (`fruitfly.xml:2`) and names 85 OBJ files
(`fruitfly.xml:210-294`) that are not in the pinned tree (`.gitignore:9-11` stores the composed model's mesh
directory on S3). The original meshes are the `assets/` directory beside the XML
(`src/flygym/flybody/parse_flybody.py:836`), from the repository FlyGym names at
`src/flygym/compose/fly/flybody.py:60`. `sim.lock.json` records that one archive (`sim.lock.json:86-94`). `model_xml`
sets `meshdir` to the unpacked `flybody/fruitfly/assets` directory, which is absolute, so MuJoCo opens those OBJ
files. The `FlyBody` constructor's `mesh_basedir` (`flybody.py:89`) and `FLYGYM_ASSET_CACHE_DIR`
(`src/flygym/utils/assets_lazy_loading.py:55-63`) serve the composed model and its S3 cache, not this static MJCF.
The XML file on disk is unchanged, nothing is copied into the package, and the clone stays read-only. The package
does not import the upstream Python package.

The card's entry symbol `flygym_demo.muscle_imitation.env:ImitationEnv` was confirmed at
`src/flygym_demo/muscle_imitation/env.py:83`: it is a Gymnasium environment that needs a pre-built
`flygym.Simulation`, gymnasium, numpy and the upstream package to construct. The card's `models` list and the
`MujocoDriver` helper describe the MJCF model itself, so the package serves `models[0]` as PLAYBOOK.md section 8
directs for MuJoCo cards.

| fact | source | ref |
|---|---|---|
| FlyGym is the Python library for NeuroMechFly v2, a digital twin of the adult fruit fly Drosophila melanogaster | vendor_doc | README.md:25 |
| The biomechanical model is based on a micro-CT scan of a real adult female fly | vendor_doc | README.md:28 |
| The card's first model is the MJCF document whose root element is '<mujoco model="fruitfly">' | upstream_code | src/flygym/assets/model/flybody/fruitfly.xml:1 |
| The model compiles angles in radians and derives limits automatically (autolimits true) | upstream_code | src/flygym/assets/model/flybody/fruitfly.xml:2 |
| The compiler sets meshdir="assets", so every mesh file resolves relative to the XML's own directory | upstream_code | src/flygym/assets/model/flybody/fruitfly.xml:2 |
| The model integrates at 0.0001 s per step (0.1 ms) with gravity 0 0 -981 | upstream_code | src/flygym/assets/model/flybody/fruitfly.xml:4 |
| The option block sets only the timestep, gravity, density, viscosity, cone and noslip options: the model draws from no random source | upstream_code | src/flygym/assets/model/flybody/fruitfly.xml:4-5 |
| The asset block names 85 OBJ meshes, from head_body.obj through coxa_T3_right_body.obj | upstream_code | src/flygym/assets/model/flybody/fruitfly.xml:210-294 |
| The pinned tree does not contain the mesh directory; .gitignore lists src/flygym/assets/model/flybody/meshes/ among the large assets stored on S3 and lazy-loaded | upstream_code | .gitignore:9-11 |
| FlyGym's parser takes the original FlyBody meshes from the assets/ directory beside fruitfly.xml | upstream_code | src/flygym/flybody/parse_flybody.py:836 |
| FlyGym names the source of the original FlyBody model as https://github.com/TuragaLab/flybody | upstream_code | src/flygym/compose/fly/flybody.py:60 |
| The FlyBody fullsize meshes are lazily downloaded and cached for the composed model | upstream_code | src/flygym/compose/fly/flybody.py:283-286 |
| The project metadata names the upstream repository https://github.com/NeLy-EPFL/flygym | upstream_code | pyproject.toml:94 |
| The thorax is a free-floating body: the model declares the freejoint named free on the thorax body | upstream_code | src/flygym/assets/model/flybody/fruitfly.xml:299-300 |
| The wing default class gives its actuators a control range of -1 to 1 | upstream_code | src/flygym/assets/model/flybody/fruitfly.xml:57-59 |
| The six wing actuators are wing_yaw_left, wing_roll_left, wing_pitch_left, wing_yaw_right, wing_roll_right and wing_pitch_right | upstream_code | src/flygym/assets/model/flybody/fruitfly.xml:957-962 |
| The adhesion default classes give the labrum and claw adhesion actuators a control range of 0 to 1 | upstream_code | src/flygym/assets/model/flybody/fruitfly.xml:28-34 |
| The eight adhesion actuators are adhere_labrum_left, adhere_labrum_right and the claw actuators adhere_claw_T1, T2 and T3 for the left and right sides | upstream_code | src/flygym/assets/model/flybody/fruitfly.xml:1013-1021 |
| The leg default classes declare control ranges such as twist_coxa_T1 -0.8 to 0.8, abduct_coxa_T1 -1 to 0.7, extend_coxa_T1 -0.2 to 1.7, twist_femur -1 to 1, extend_femur -0.15 to 2, extend_tibia -1.35 to 1.3 and extend_tarsus -0.36 to 0.36 | upstream_code | src/flygym/assets/model/flybody/fruitfly.xml:98-193 |
| The actuator section declares 78 actuators: 70 general actuators driving head, antenna, wing, abdomen, leg, tarsus and tendon targets, and 8 adhesion actuators attached to the labrum and the six claws | upstream_code | src/flygym/assets/model/flybody/fruitfly.xml:943-1021 |
| The model declares 15 sensors: an accelerometer, a gyro and a velocimeter on the thorax, six force sensors on the tarsi and six touch sensors on the claws | upstream_code | src/flygym/assets/model/flybody/fruitfly.xml:1023-1038 |

Limits: the package declares none of its own. The bridge derives `cap.world.step.v1`'s `action.ctrl` from the served
model: one interval per actuator, from `actuator_ctrlrange` in the model file (upstream_code, fruitfly.xml:943-1021;
the wing interval is at 57-59, the leg intervals at 98-193 and the adhesion interval at 28-34), and the class source of
that derived limit is the model (`mhs.bridge.mujoco`). Every one of the 78 actuators states a finite control range, so
no interval is `operator_required`. `ticks` is bounded by the catalogue class (1 to `max_ticks`, 10000 by default),
not by a device bound. The device is simulated (R0), so no limit is `operator_required` and no
`site-limits.example.json` is needed.

Fidelity contract (`driver.py`): the class-level `fidelity` describes the fake backend and is F0: engine
`analytic:stand-in mujoco module (no physics)`, timestep 0.1 ms, exact determinism for the placeholder, reset `full`,
snapshot restore true. Its gaps say that the stand-in is not the engine (no mesh, contact, adhesion, exclusion,
tendon, inertia or actuator dynamics), that the 15 sensors and nine cameras are not exposed, that the card's
Gymnasium entry symbol is not run, and that no trajectory was compared with MuJoCo or with a physical fly.

`fidelity_by_backend["sim"]` describes the real MuJoCo model and is F1: engine `mujoco 3.9.0:fruitfly`
(`fruitfly.xml:1`, `pyproject.toml:24`, deployed MuJoCo 3.9.0 at `sim.lock.json:32,57`), timestep 0.1 ms
(`fruitfly.xml:4`), exact determinism with `seed_control` `none`. The standalone MJCF executes without a seed: its
actuators and sensors (`fruitfly.xml:943-1039`) declare no random source, reset is `mj_resetData` then `mj_forward`
and each tick is one `mj_step` (`MHS/sdk/src/mhs/bridge/mujoco.py:522-529,546-569`). Reset returns the configured
seed and does not initialize the compiled model. A saved repeat agreed at all nine points. Reset is `full`,
snapshot_restore true, realtime_factor 0, clock `lockstep`. Its gaps state that the engine is the real MuJoCo
rigid-body engine over the upstream model (102 hinge joints, 78 actuators, contact exclusions, tendons, adhesion and
15 sensors, `fruitfly.xml:1-1038`), that contact and actuator fidelity were not validated against the animal, that
the 85 meshes are the original FlyBody assets and `model_xml` is the pinned clone's file with `meshdir` made
absolute (`sim.lock.json:86-94`), that camera images and the 15 sensor readings are unserved
(`fruitfly.xml:302-332,1023-1039`) while the world document is the integration state (`time_ms`, `qpos`, `qvel`,
`ctrl`, `tick`, `timestep_ms`) and the checkpoint metadata (`seed`, `native_checkpoint`)
(`MHS/sdk/src/mhs/bridge/mujoco.py:488-507`), that the card's Gymnasium entry symbol is not run, and that the
endpoint serves the standalone anatomical MJCF: no live animal was involved and this deployment did not compare
trajectories with an animal (`README.md:25-28`). The stock bridge loads `model_xml`. The file on disk is unchanged.

## History

2026-10-30, the original fake-only gate, recorded in `RESULT.json`. It passed on the fake backend (evidence
`contract_checked`, never an MHS-Device level). No hardware was attached and the sim backend was not run.
`driver.lock.json` records `authored_by` deepseek-v4.1-flash:1017, run wB2-208, date 2026-10-29, and `reviewed_by`
null. The same notes record the claude-opus-5-5 review of 2026-10-30 and the gpt-6 metadata reviews of 2026-11-02.

2026-11-30, the first simulator run. deepseek-v4.1-flash:1017 authored the sim fidelity values in round 1 of the
s8-20261128 simulator-fix loop: that round-1 completion record is the round that published `fidelity_by_backend`.
`reviewed_by` stays null. The same date, the grok-4.7 asset fix (the first line of the package's fix1 log names
grok-4.7) removed the nested fruitfly.xml asset. `model_xml` is the pinned clone's fruitfly.xml with compiler
`meshdir` set to the unpacked FlyBody assets directory. The XML file on disk is unchanged. The saved joint report
shows the simulated device served, conformance achieved at CL3 with the optional SAFE-028 software-latch failure,
and reset plus steps completed. The repeat agreed at all nine observations and state hashes.

2026-11-30, the first review and correction round. An independent Codex review found 6 values unsupported (3 wrong,
3 weak): the `make_bridge` override, the determinism notes, the engine version, the world-state gap, the
physical-model gap, and the record reference and history.

2026-11-30, the second correction round. grok-4.7 applied that review. The `make_bridge` override was removed and
the stock `model_xml` configuration published, and the sim fidelity text was rewritten. `reviewed_by` stays null.
Neither open question of OpenMHS issue 30 applies to raw MJCF stepping. The served model integrates rigid-body
dynamics with contacts (`fruitfly.xml:17-18`), so the question of a level without contact resolution does not
apply. One protocol tick is one `mj_step` of the 0.0001 s option (`fruitfly.xml:4`;
`MHS/sdk/src/mhs/bridge/mujoco.py:564-568`), so the question of `timestep_ms` when a tick is a control call does
not apply.

2026-11-30, the confirmation review held the package. It did not object to the fidelity level or to the tick
interval. The hold is the package's own defects: the determinism note said the optional reset seed is recorded,
while reset returns the configured seed; the history assigned the sim fidelity declaration to round 2, while
deepseek-v4.1-flash:1017 added it in round 1; and the stock string-load path published the limit source as
`model:actuator_ctrlrange` instead of the pinned `fruitfly.xml` `actuator_ctrlrange`. The hold is not an open
question of OpenMHS issue 30.

2026-11-30, the third correction round. grok-4.7 applied it: the determinism note says reset returns the configured
seed and keeps the source-backed seed-free execution claim; the history credits round 1 for `fidelity_by_backend`;
and the derived `action.ctrl` citation again names the pinned fruitfly.xml. `reviewed_by` stays null.
`sim.lock.json` is the record of the simulator run made after the corrections (`checked_at` 2026-11-30,
`sim.lock.json:111`). It records one archive (`sim.lock.json:86-94`) and the deployed engine MuJoCo 3.9.0
(`sim.lock.json:32,57`).

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the world
state stays readable. The catalogue classes `cap.world.step.v1` and `cap.world.reset.v1` are R0.

Tags: fruitfly, neuromechfly, drosophila, mujoco, simulation, fly, biomechanics
