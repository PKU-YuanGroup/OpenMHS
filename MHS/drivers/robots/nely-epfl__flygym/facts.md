# Facts and tags for gh.nely-epfl/flygym

Every fact cites its source at commit `38c8ec61034cd59bc5ba0de20688d4a3c0000d60`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md, or a PDF page as `docs/manual.pdf:PAGE`) or
`upstream_code` (`path/in/clone.py:LINE`). The same facts are written into `driver.py` (`facts = [...]`); the
reference file is generated from the driver, not from this page.

The package serves the card's first model, the MJCF document `src/flygym/assets/model/flybody/fruitfly.xml`
(`models[0]`), as a `MujocoDriver`. The fake backend reads that file from the read-only clone. The sim backend reads
the same pinned XML blob from the read-only `/assets` mount, because the XML's compiler sets `meshdir="assets"`
(`fruitfly.xml:2`) and the 85 OBJ files it names (`fruitfly.xml:210-294`) are not in the pinned tree
(`.gitignore:9-11` stores the composed model's mesh directory on S3). The sim asset tree is built by
`work/sim-fix/robots__nely-epfl__flygym/assets.json`: the upstream's own XML is fetched unchanged from the repository
at `pyproject.toml:94`, and the original FlyBody `assets/` directory is fetched from the repository FlyGym names at
`src/flygym/compose/fly/flybody.py:60` and extracted beside it, which is where `src/flygym/flybody/parse_flybody.py:836`
puts the original meshes. No model or mesh content is edited; only the path the bridge receives is absolute, and the
clone stays read-only. The package does not import the upstream Python package.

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

`fidelity_by_backend["sim"]` describes the real MuJoCo model and is F1: engine `mujoco:fruitfly`, timestep 0.1 ms
(`fruitfly.xml:4`), exact determinism (the model has no random element, `fruitfly.xml:4-5`), reset `full`,
snapshot_restore true, realtime_factor 0, clock `lockstep`. Its gaps state that the engine is the real MuJoCo
rigid-body engine over the upstream model (102 hinge joints, 78 actuators, contact exclusions, tendons, adhesion and
15 sensors, `fruitfly.xml:1-1038`), that contact and actuator fidelity were not validated against the animal, that
the 85 meshes are the original FlyBody assets fetched unchanged and the XML is the pinned upstream blob, that the
bridge exposes only time/qpos/qvel/ctrl, that the card's Gymnasium entry symbol is not run, and that no trajectory
was compared with a physical fly. The sim backend loads the model from the read-only `/assets` mount because the
clone has no mesh directory beside the XML; only the path changes, not the model content.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the world
state stays readable. The catalogue classes `cap.world.step.v1` and `cap.world.reset.v1` are R0.

Tags: fruitfly, neuromechfly, drosophila, mujoco, simulation, fly, biomechanics
