# Facts and tags for gh.discoverse-dev/mujoco-lidar

Every fact cites its source at commit `e6b879df4b96daaed30ef10fe02650d29048fa9b`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md, or a PDF page as `docs/manual.pdf:PAGE`) or `upstream_code`
(`path/in/clone.py:LINE`). The same facts are written into `driver.py` (`facts = [...]`); the reference file is
generated from the driver, not from this page.

The package serves the card's main scene, `models/scene_g1.xml` (card `models[0]`), as a `MujocoDriver`. It reads the
model file from the read-only clone; the package copies neither the model nor its assets and never imports the
upstream package. The scene includes the G1 MJCF model, which carries a site named `lidar`; the G1 example loads that
scene and builds the LiDAR wrapper on that site.

| fact | source | ref |
|---|---|---|
| The card's main scene includes the Unitree G1 MJCF model | upstream_code | models/scene_g1.xml:2 |
| The card's main scene also includes the shared obstacle and ground scene scene.xml | upstream_code | models/scene_g1.xml:3 |
| The G1 model integrates with the Euler scheme at a 0.002 s timestep | upstream_code | models/unitree_g1/g1_mjx_feetonly.xml:4 |
| The G1 model carries a site named 'lidar' on the torso at position 0 0 0.405 | upstream_code | models/unitree_g1/g1_mjx_feetonly.xml:265 |
| The body tree has a freejoint named floating_base_joint and 29 named hinge joints | upstream_code | models/unitree_g1/g1_mjx_feetonly.xml:136-358 |
| The actuator section has 29 position actuators, one per leg, waist, arm and wrist joint | upstream_code | models/unitree_g1/g1_mjx_feetonly.xml:388-422 |
| The position actuator default sets inheritrange to 1, so an actuator's ctrlrange is its joint range: the hip pitch -2.5307 to 2.8798, the hip roll -0.5236 to 2.9671 and the knee -0.087267 to 2.8798 | upstream_code | models/unitree_g1/g1_mjx_feetonly.xml:13-27 |
| The scene's home keyframe supplies a qpos and ctrl starting pose | upstream_code | models/scene_g1.xml:5-21 |
| The included scene.xml adds a ground plane and four wall boxes around the robot | upstream_code | models/scene.xml:19-23 |
| The G1 example loads models/scene_g1.xml | upstream_code | examples/unitree_g1.py:15 |
| The G1 example constructs MjLidarWrapper for that model with site_name 'lidar' | upstream_code | examples/unitree_g1.py:66-71 |
| MjLidarWrapper takes the MuJoCo model and the name of the LiDAR site | vendor_doc | docs/en/API.md:19-23 |
| MjLidarWrapper.trace_rays traces rays and returns a distance array with the same shape as the theta and phi ray angles | vendor_doc | docs/en/API.md:33-47 |

Limits: the bridge derives the `cap.world.step.v1` input `action.ctrl` from the model itself (one interval per
actuator, `actuator_ctrlrange`; the source is `upstream_code` and the reference is the model path), so no
`operator_required` bound is needed. The G1 position actuator default sets `inheritrange="1"`
(`g1_mjx_feetonly.xml:13`), so each actuator interval is the range of its joint; the hip pitch interval is
-2.5307 to 2.8798 (`:17`), the hip roll -0.5236 to 2.9671 (`:20`) and the knee -0.087267 to 2.8798 (`:27`).

Fidelity: the package declares two contracts. The class-level `fidelity` is the fake backend's F0 contract:
`backends["fake"]` is a stand-in for the MuJoCo library (`fake.py`), not MuJoCo. It reads the model file for the
actuator count, the control ranges and the qpos/qvel layout, but its integration is a placeholder first-order motion
and it resolves no mesh, contact, equality, tendon or sensor constraint; it exposes no
`mj_getState`/`mj_setState`, so the bridge uses its basic checkpoint profile. Its `timestep_ms` 2.0 is the model's
`<option timestep=".002">` (`models/unitree_g1/g1_mjx_feetonly.xml:4`), which the stand-in reads, not a number of
`fake.py`. The fake was not compared with the real engine.

`fidelity_by_backend["sim"]` is the real simulator's F1 contract. The `sim` backend imports the real `mujoco` module,
loads `models/scene_g1.xml` with `MjModel.from_xml_path` and steps it with `mujoco.mj_step`, as the G1 example does at
`examples/unitree_g1.py:126` and `:171`. Its `timestep_ms` is the model's 0.002 s
(`models/unitree_g1/g1_mjx_feetonly.xml:4`, included by `models/scene_g1.xml:2`); the G1 example overrides it
to 0.004 (`examples/unitree_g1.py:133`) and runs a 0.02 s controller loop with five substeps (`:131`, `:140`), but
that loop is not the served backend and is listed as a gap. F1 rests on the rigid-body G1 and its explicit contact
pairs (foot/ground, hand/thigh and foot/foot) (`models/unitree_g1/g1_mjx_feetonly.xml:377-382`); the G1 default sets
`contype=0` and `conaffinity=0` (`:10`), so the scene's wall boxes (`models/scene.xml:19-23`) do not contact the
robot, and the contact and actuator parameters are the model file's, not validated against a physical G1. The
clone's `np.random.seed` calls are in example tests that sample ray indices (`examples/test/test_hfield.py:35`,
`examples/test/test_speed.py:28`), and `terrain_generator`'s seed is commented out
(`examples/terrain_generator.py:127`) with unseeded numpy draws at `:132`; none runs in this bridge, so the sim
contract makes no determinism claim (`kind: none`). The served reset is `mj_resetData` plus `mj_forward`, not the
example's home keyframe reset (`examples/unitree_g1.py:129`), and the served backend does not pace to wall time (the
example's sleep loop at `:201-203` is not run). `snapshot_restore` is true because the bridge's MuJoCo checkpoint codec
serves `mhs.snapshot`/`mhs.restore` (`sim.lock.json:44` pins `mujoco==3.17.0`); the clone states nothing about it. No
physical G1 or LiDAR was compared, so F3 is not claimed, and the LiDAR range image remains NOT COVERED.

NOT COVERED: the LiDAR range image (one distance per ray, the same shape as the theta and phi arrays) and the point
cloud that `MjLidarWrapper.trace_rays` produces. `cap.world.step.v1` and `cap.world.reset.v1` carry the world state
only; the scan, the scan patterns, the cpu/taichi/jax/warp backends, the cutoff distance and the sensor pose are not
exposed by this package.

Tags: mujoco, simulation, lidar, unitree-g1, world, scene
