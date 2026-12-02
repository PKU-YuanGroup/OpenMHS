# Facts and tags for gh.zibindong/metaworld2gym

Every fact cites its source at commit `9e7d3da16a86b6bed1353e1c2042115ed75edb1a`: `vendor_doc` for the text files of
the clone (README.md) or `upstream_code` for a code line. The same facts are written into `driver.py`; the reference
file is generated from the driver, not from this page. Line references under `MHS/` are to OpenMHS main at `01ca1cb7`.

| fact | source | ref |
|---|---|---|
| The repository contains a gym wrapper and an automatic demonstration-collection script for Meta-World | vendor_doc | README.md:3 |
| The README creates an environment with metaworld2gym.make("door-open"), calls reset() and step(), and unpacks the step result as next_obs, reward, done, info | vendor_doc | README.md:30-33 |
| The default observation dictionary is image (3, 224, 224), depth (224, 224), point_cloud (1024, 6), agent_pos (9,) and full_state (39,) | vendor_doc | README.md:39-43 |
| MetaWorldEnv defaults observation_meta to image, depth, agent_pos, point_cloud and full_state | upstream_code | metaworld2gym/metaworld_env.py:121-127 |
| MetaWorldEnv appends -v2-goal-observable to a task name and builds that class from metaworld.envs.ALL_V2_ENVIRONMENTS_GOAL_OBSERVABLE | upstream_code | metaworld2gym/metaworld_env.py:135-138 |
| MetaWorldEnv sets the episode length to 200 steps and takes its action_space from the wrapped Meta-World environment | upstream_code | metaworld2gym/metaworld_env.py:207-208 |
| MetaWorldEnv.step returns (observation dictionary, reward, done, info) and forces done at the 200-step episode length | upstream_code | metaworld2gym/metaworld_env.py:295-300 |
| MetaWorldEnv.reset resets the wrapped environment and returns the observation dictionary | upstream_code | metaworld2gym/metaworld_env.py:302-308 |
| The wrapped Meta-World environment's action space is a four-element Box from -1 to +1 | upstream_code | metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:128-131 |
| SawyerXYZEnv.step applies the first three action elements through set_xyz_action and the last element through do_simulation | upstream_code | metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:406-408 |
| SawyerXYZEnv defaults frame_skip to 5 and action_scale to 1/100 | upstream_code | metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:93-98 |
| The MJCF basic scene sets the physics timestep to 0.0025 s | upstream_code | metaworld/envs/assets_v2/scene/basic_scene.xml:2 |
| The base environment's dt is model.opt.timestep multiplied by frame_skip | upstream_code | metaworld/envs/mujoco/mujoco_env.py:104-106 |
| The package requires gym>=0.15.4 | upstream_code | setup.py:10 |
| The package requires mujoco-py<2.2,>=2.0 | upstream_code | setup.py:11 |
| The package requires numpy>=1.18 | upstream_code | setup.py:12 |
| The package requires torch without a version constraint | upstream_code | setup.py:13 |
| The package requires termcolor without a version constraint | upstream_code | setup.py:14 |
| The package requires zarr without a version constraint | upstream_code | setup.py:15 |
| The package requires numba without a version constraint | upstream_code | setup.py:16 |
| setup.py declares neither pytorch3d nor open3d | upstream_code | setup.py:9-17 |
| setup.py declares no Python version or CPU architecture requirement | upstream_code | setup.py:3-17 |
| metaworld2gym/__init__.py exports MetaWorldEnv and make; a clone-wide search found no gym.register call or import from gym.envs.registration | upstream_code | metaworld2gym/__init__.py:1-10 |
| Importing metaworld2gym loads the demonstration-collection and dataset modules | upstream_code | metaworld2gym/__init__.py:1-3 |
| make() constructs MetaWorldEnv directly from its arguments | upstream_code | metaworld2gym/metaworld_env.py:318-332 |
| MetaWorldEnv takes task_name, observation_meta, render_device, use_point_crop, num_points and image_size | upstream_code | metaworld2gym/metaworld_env.py:118-132 |
| The constructor creates a local uint8 image descriptor of shape (3, image_size, image_size) with bounds 0 and 255, without assigning it to self.observation_space | upstream_code | metaworld2gym/metaworld_env.py:153-161 |
| The constructor creates a local float32 agent_pos vector descriptor of shape (9,), without assigning it to self.observation_space | upstream_code | metaworld2gym/metaworld_env.py:172-173 |
| The constructor creates a local float32 full_state vector descriptor of shape (39,), without assigning it to self.observation_space | upstream_code | metaworld2gym/metaworld_env.py:204-205 |
| The constructor assigns self.action_space and keeps the observation-space descriptors in a local dictionary; it never assigns self.observation_space | upstream_code | metaworld2gym/metaworld_env.py:145-208 |
| The goal-observable constructor calls reset() with no seed | upstream_code | metaworld/envs/mujoco/env_dict.py:615-627 |
| render_device defaults to cuda:0 and is parsed into an integer device_id | upstream_code | metaworld2gym/metaworld_env.py:128-155 |
| After the early returns for num_points of all or no more than the input size, the point-cloud sampler's FPS branch moves its tensors with torch.from_numpy(...).to(device_id) | upstream_code | metaworld2gym/metaworld_env.py:60-83 |
| The wrapper calls the point-cloud sampler for depth or point_cloud observations | upstream_code | metaworld2gym/metaworld_env.py:283-288 |
| The wrapper imports pytorch3d.ops, torch and PointCloudGenerator at module scope | upstream_code | metaworld2gym/metaworld_env.py:5-11 |
| point_cloud_generator imports open3d | upstream_code | metaworld2gym/point_cloud_generator.py:5 |
| PointCloudGenerator constructs Open3D point clouds from depth images in generateCroppedPointCloud | upstream_code | metaworld2gym/point_cloud_generator.py:92-108 |
| get_dataset imports numba and applies @numba.jit to its sampling helper | upstream_code | metaworld2gym/get_dataset.py:3-13 |
| gen_demonstration_expert imports zarr | upstream_code | metaworld2gym/gen_demonstration_expert.py:6 |
| gen_demonstration_expert writes demonstration data with zarr groups and datasets | upstream_code | metaworld2gym/gen_demonstration_expert.py:79-95 |
| gen_demonstration_expert imports cprint from termcolor for demonstration output | upstream_code | metaworld2gym/gen_demonstration_expert.py:7 |
| gen_demonstration_expert prints demonstration progress with cprint | upstream_code | metaworld2gym/gen_demonstration_expert.py:126 |
| The vendored pytorch3d tree declares version 0.7.6 | upstream_code | pytorch3d_simplified/pytorch3d/__init__.py:9 |
| pytorch3d.ops imports sample_farthest_points | upstream_code | pytorch3d_simplified/pytorch3d/ops/__init__.py:8 |
| sample_farthest_points imports the compiled _C extension | upstream_code | pytorch3d_simplified/pytorch3d/ops/sample_farthest_points.py:13 |
| The README describes the vendored simplified pytorch3d build as an alternative to full PyTorch3D for fast FPS | vendor_doc | README.md:15-20 |
| The README installs the repository and the vendored pytorch3d_simplified in editable mode | vendor_doc | README.md:9-20 |
| The setup script uses find_packages() and declares no package_data | upstream_code | setup.py:8 |
| MANIFEST.in only grafts the Meta-World asset directories into the sdist | upstream_code | MANIFEST.in:1-2 |
| The asset paths are built from the installed package directory | upstream_code | metaworld/envs/asset_path_utils.py:1-12 |

Tags (short lowercase keywords): metaworld, metaworld2gym, assembly, mujoco, manipulation, simulation, gym

## Limits

The driver declares no `Limit`; the only bound is the wrapped environment's four-element action space (-1 to +1 per
element, `metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:128-131`), which the Gymnasium bridge derives from the
simulator object at run time (so it is not a driver `Limit` and carries no `path:LINE` reference). `ticks` is bounded
by the catalogue class schema (1 to 10000). The device is simulated (R0): no limit is `operator_required` and no
`site-limits.example.json` is needed.

## Fidelity

The class-level `fidelity` is the package's F0 kinematic fake, not the MuJoCo scene. The fake retains
`timestep_ms` 2.5 as metadata in its class-level `fidelity` (`driver.py:246`) and integrates no physics. The sim
backend's contract is
`fidelity_by_backend["sim"]`: F1, the real wrapper over the `assembly-v2-goal-observable` MuJoCo scene, built in the
SDK isolated simulator host (`isolated_process_v1`) by `.host:make_env`. Its `timestep_ms` is the 12.5 ms nominal
control period of one wrapper step: five `frame_skip=5` physics steps of 2.5 ms each. The assembly MJCF includes the
2.5 ms basic scene, and the assembly class inherits `frame_skip=5`
(`metaworld/envs/assets_v2/sawyer_xyz/sawyer_assembly_peg.xml:3`;
`metaworld/envs/assets_v2/scene/basic_scene.xml:2`;
`metaworld/envs/mujoco/sawyer_xyz/v2/sawyer_assembly_peg_v2.py:20-24`;
`metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:90-101,405-409`;
`metaworld/envs/mujoco/mujoco_env.py:104-123`). One native `mj_step` per `MjSim.step()` at the default setting is
confirmed by installed `mujoco-py` 2.1.2.14 `mjsim.pyx:68-71,115-129`. `realtime_factor` is 0: the synchronous loop
runs only when called
(`metaworld/envs/mujoco/mujoco_env.py:108-123`; `metaworld2gym/metaworld_env.py:295-300`). The clock is `lockstep`:
world reset and step calls drive the simulation (`metaworld2gym/metaworld_env.py:295-308`;
`metaworld/envs/mujoco/mujoco_env.py:87-94,108-123`). Reset is `full`: a wrapper reset clears its episode counter,
resets native simulation data, settles the hand, and rebuilds the task's start state with a new goal
(`metaworld2gym/metaworld_env.py:302-308`; `metaworld/envs/mujoco/mujoco_env.py:87-94`;
`metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:458-467`;
`metaworld/envs/mujoco/sawyer_xyz/v2/sawyer_assembly_peg_v2.py:86-102`). The F1 claim is supported by the assembly
scene's free body, collision geometry, friction, gripper actuators and mocap weld
(`metaworld/envs/assets_v2/sawyer_xyz/sawyer_assembly_peg.xml:9-27`;
`metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:242-266`; `MHS/spec/05-fidelity.md:110-117`).

The fake's `determinism.kind` is `seeded`; the sim's `determinism.kind` and `seed_control` are both `none`.
`MetaWorldEnv.reset` takes no seed and the wrapped environment samples its reset vector from global NumPy's
generator (`metaworld2gym/metaworld_env.py:302-308`;
`metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:469-485`). The bridge accepts the reset seed field for schema
compatibility and discards the value; the host profile forwards neither seed nor options, so the sim exposes no
separate seed capability (`MHS/sdk/src/mhs/bridge/gymnasium.py:3111-3118,3381-3384,3658-3670`). The goal-observable
constructor performs an unseeded reset (`metaworld/envs/mujoco/env_dict.py:615-627`), and the extra startup reset
invokes the model sampler three more times before the first bridge reset; the sampler uses global
`np.random.uniform` and can retry (`metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:469-485`;
`metaworld/envs/mujoco/sawyer_xyz/v2/sawyer_assembly_peg_v2.py:86-102`). The served step path has no additional
random draw identified in source (`metaworld2gym/metaworld_env.py:276-308`;
`metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:101-115,406-441`;
`metaworld/envs/mujoco/sawyer_xyz/v2/sawyer_assembly_peg_v2.py:146-186`). `snapshot_restore` is false for both: the
isolated profile excludes JSON checkpoints (`MHS/sdk/src/mhs/bridge/gymnasium.py:1647-1653`), and while the wrapped
class has `get_env_state`/`set_env_state` for simulation and mocap state
(`metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:41-53`), the wrapped environment exposes no protocol checkpoint
(`metaworld2gym/metaworld_env.py:295-332`; `MHS/sdk/src/mhs/bridge/gymnasium.py:2305-2311`). The fake's image, depth
and point-cloud arrays are smaller than the configured device; the real sizes are in the table above and in the
fidelity `gaps`.

The sim backend serves the wrapper's documented `image`, `agent_pos` and `full_state` fields through
`observation_meta` (`metaworld2gym/metaworld_env.py:118-132`). The CPU deployment selects those fields to avoid the
shared depth/point-cloud path, whose FPS branch moves tensors to CUDA device 0
(`metaworld2gym/metaworld_env.py:60-83,128-131,153-177,222-254,276-293`; `sim.lock.json` `environment.run_env`).
The RGB call uses offscreen OSMesa, which ignores that ID (installed `mujoco-py` 2.1.2.14 `mjsim.pyx:131-166` and
`gl/osmesashim.c:18-29`). The wrapper never assigns `self.observation_space`
(`metaworld2gym/metaworld_env.py:145-208`), so the host derives the space from one native `reset()` at startup
(`MHS/sdk/docs/sim-host.md:72-91`). The derived Dict keeps the served arrays and insertion order: `image` is a uint8
0..255 array of shape `(3, 224, 224)`, `agent_pos` an unbounded `float64` `(9,)` array, and `full_state` an
unbounded `float64` `(39,)` array, in the order `image`, `agent_pos`, `full_state`
(`metaworld2gym/metaworld_env.py:214-230,276-308`;
`metaworld/envs/mujoco/sawyer_xyz/sawyer_xyz_env.py:26-27,198-200,308-374`). The installed binding shows the RGB
dtype at `mjrendercontext.pyx:177-189` and the double-backed positions at
`generated/wrappers.pxi:2869-2883,4792-4795` and `pxd/mjmodel.pxd:81`. The constructor creates local descriptors for
a uint8 image and two float32 vectors without exposing them as `observation_space`
(`metaworld2gym/metaworld_env.py:153-161,172-173,204-205,145-208`). That extra reset advances NumPy's generator
before the bridge's first reset.

## Deployment

`sim.lock.json` records the deployment choices. `environment.platform` is `linux/amd64` and its top-level `notes`
record that it ran under emulation on an arm64 host; `environment.python` is 3.10 (`sim.lock.json`
`environment.platform`, `environment.python` and `notes`). The public asset is the MuJoCo 2.1.0 Linux x86-64 archive
(`environment.assets`), and the binding links `mujoco210` (`metaworld/envs/mujoco/mujoco_env.py:41-47`; installed
`mujoco-py` 2.1.2.14 `builder.py:208-217`). `setup.py:3-17` declares no Python or architecture pin.

The run uses headless OSMesa without Xvfb: `environment.display` is absent, and `environment.run_env` sets
`MUJOCO_PY_MUJOCO_PATH` to the extracted asset directory, `LD_LIBRARY_PATH` to its `bin` directory and
`MUJOCO_PY_FORCE_CPU=1`. The last selects the CPU extension; it is redundant when NVIDIA library discovery already
returns no candidate (installed `mujoco-py` 2.1.2.14 `utils.py:61-80`, `builder.py:26-46,70-79,267-281` and
`gl/osmesashim.c:18-29`; `metaworld2gym/metaworld_env.py:222-230`).

`sim.lock.json` `environment.system_packages` supplies the GL/OSMesa build and runtime libraries, GLFW and
`patchelf`; `environment.writable_env` is true because `mujoco-py` builds or rebuilds `cymj` on import if a usable
extension is unavailable (`metaworld/envs/mujoco/mujoco_env.py:4-14`; installed `mujoco-py` 2.1.2.14
`builder.py:92-111,225-256`).
Ninja is a build accelerator for the vendored C++ extension; Torch falls back to distutils when it is absent
(`pytorch3d_simplified/setup.py:114-124,133-140`; installed Torch 2.1.2 `utils/cpp_extension.py:467-470,496-503`).
The remaining X/GL and Open3D support libraries are recorded image choices where the cited source does not establish
an individual requirement.

The loop installed the clone with `uv pip install -e .`. It reports `editable=true`, `source_path=false` and
`source_on_path=true` (`sim.lock.json` `environment.install` and `environment.source_on_path`; `README.md:9-20`
documents the upstream install route). The clone packages through `setup.py` and `MANIFEST.in:1-2` grafts the
Meta-World assets into the sdist; the asset paths are built from the installed package directory
(`setup.py:1-18`; `metaworld/envs/asset_path_utils.py:1-12`).

`environment.constraints` selects `gym==0.23.1`, `mujoco-py==2.1.2.14`, `numpy==1.26.4`, `Cython==0.29.37`,
`torch==2.1.2`, `zarr==2.18.3`, `numba==0.61.2` and `open3d==0.18.0`; `environment.resolved` records those releases
and `termcolor==3.3.0`. The `gym==0.23.1` pin is inside `setup.py`'s `gym>=0.15.4` range, and the wrapper uses the
legacy four-value step and parameterless reset interfaces (`setup.py:10`;
`metaworld2gym/metaworld_env.py:295-308`). The clone vendors Meta-World v2 and declares the separate
`mujoco-py>=2.0,<2.2` dependency (`setup.py:11`;
`metaworld/envs/mujoco/mujoco_env.py:11-14,41-47`). This deployment selects 2.1.2.14 with the MuJoCo 2.1.0 asset
(installed `mujoco-py` 2.1.2.14 `version.py:1-13`; `sim.lock.json` `environment.constraints`,
`environment.resolved` and `environment.assets`). `numpy==1.26.4` is the
recorded NumPy 1.x choice for the legacy stack, within upstream's range and the installed dependency ranges
(`setup.py:12`; `metaworld2gym/metaworld_env.py:4,214-220`; installed Numba 0.61.2 `METADATA:22` and Zarr 2.18.3
`METADATA:28`; `sim.lock.json` `environment.constraints` and `environment.resolved`). `Cython==0.29.37` is a build
dependency of `mujoco-py`, selected for its `old_build_ext` import; the clone declares no direct Cython pin
(installed `mujoco-py` 2.1.2.14 `builder.py:18-19,234-241` and `METADATA:16-21`; `sim.lock.json`
`environment.constraints` and `environment.resolved`).

Torch is an unconstrained upstream dependency, imported while loading the wrapper and dataset helper, and used to
build the vendored PyTorch3D extension; the served reset and step do not enter the Torch FPS path (`setup.py:13`;
`metaworld2gym/metaworld_env.py:5-6,78-85,276-293`; `metaworld2gym/get_dataset.py:3-7,110-111`;
`pytorch3d_simplified/setup.py:114-124,133-160`; `sim.lock.json` `environment.constraints` and
`environment.resolved`). The run installed the local `pytorch3d` 0.7.6 build from `./pytorch3d_simplified` to satisfy
the wrapper's unconditional `pytorch3d.ops` import, which loads `_C` (`README.md:15-20`;
`metaworld2gym/metaworld_env.py:5,78-85`; `pytorch3d_simplified/pytorch3d/__init__.py:9`;
`pytorch3d_simplified/pytorch3d/ops/__init__.py:8`;
`pytorch3d_simplified/pytorch3d/ops/sample_farthest_points.py:13`; `sim.lock.json` `environment.install`). The record
under `environment.resolved` does not list the pytorch3d built from the tree. Open3D is undeclared in
`setup.py:9-17` and required at import because the wrapper loads `PointCloudGenerator`; it constructs point clouds
in the omitted observation path (`metaworld2gym/metaworld_env.py:11,276-293`;
`metaworld2gym/point_cloud_generator.py:5,92-108`; `sim.lock.json` `environment.constraints` and
`environment.resolved`).

Package import loads both data helpers, which import Zarr; `zarr==2.18.3` keeps the Zarr 2 API used for demonstration
storage. Those operations are outside the served reset and step path (`setup.py:15`; `metaworld2gym/__init__.py:1-3`;
`metaworld2gym/gen_demonstration_expert.py:6,79-95`; `metaworld2gym/get_dataset.py:7`; `sim.lock.json`
`environment.constraints` and `environment.resolved`). Package import also loads the dataset module, which imports
Numba and applies `@numba.jit` to its sampling helper; the simulator does not call that helper. Numba 0.61.2 supports
Python 3.10 and the recorded NumPy 1.26.4 (`setup.py:16`; `metaworld2gym/__init__.py:1-3`;
`metaworld2gym/get_dataset.py:3-13`; installed Numba 0.61.2 `METADATA:18-22`;
`sim.lock.json` `environment.constraints` and `environment.resolved`). `termcolor` is installed as an unpinned direct
requirement, resolves to 3.3.0 in this run, and is imported for demonstration output because the top-level package
imports the collection module (`setup.py:14`; `metaworld2gym/__init__.py:1-3`;
`metaworld2gym/gen_demonstration_expert.py:7,126`; `sim.lock.json` `environment.resolved`).

## Safety

Simulated R0 device. On the fake backend the e-stop is the runtime's software latch (no native stop exists); after it
no step or reset is accepted until `mhs.safety.reset` clears the latch, and the last observation stays readable. On
the sim backend the same latch is combined with the SDK isolated host's built-in halt: the host refuses new reset and
step calls and confirms halt once the flag is set and no call is active (`MHS/sdk/docs/sim-host.md:160-170`;
`MHS/sdk/src/mhs/bridge/sim_host_child.py:759-776`). That refusal is not an upstream function
(`metaworld2gym/metaworld_env.py:314-315` is only the wrapped environment's close).
