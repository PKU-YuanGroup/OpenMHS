# Facts and tags for gh.yzqin/dexpoint-release

Every fact cites its source at commit `17f1e238bb120d92baabe8207494d48476fea289`: `vendor_doc` (a text file of the
clone such as README.md) or `upstream_code` (`path/in/clone.py:LINE`). The same facts are written into `driver.py`
(`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The repository contains the simulated environment and training code for DexPoint | vendor_doc | README.md:11-12 |
| The environment is constructed in-process from its Python class with keyword arguments, with no transport setup | upstream_code | example/example_use_state_only_env.py:14-22 |
| AllegroRelocateRLEnv is the concrete environment; LabRelocateEnv and BaseRLEnv are its parents | upstream_code | dexpoint/env/rl_env/relocate_env.py:16 |
| The constructor defaults the robot to allegro_hand_xarm6_wrist_mounted_face_front, the object category to YCB and the object to tomato_soup_can | upstream_code | dexpoint/env/rl_env/relocate_env.py:17-19 |
| The default robot's configuration declares hand_dof 16 and arm_dof 6 | upstream_code | dexpoint/utils/common_robot_utils.py:53-56 |
| The action space is Box(low=-1, high=1) with shape (action_dim,) | upstream_code | dexpoint/env/rl_env/base.py:400-402 |
| action_dim returns the robot's degree-of-freedom count | upstream_code | dexpoint/env/rl_env/base.py:78-80 |
| The oracle state concatenates robot qpos (dof), palm position (3), object pose (7), object-to-tip offsets (12), contact flags (5), target offset (3), target quaternion (4) and target angle (1) | upstream_code | dexpoint/env/rl_env/relocate_env.py:87-91 |
| For a state-only environment obs_dim is the length of the oracle state | upstream_code | dexpoint/env/rl_env/base.py:314-319 |
| The observation space is a Box from -infinity to +infinity with obs_dim elements | upstream_code | dexpoint/env/rl_env/base.py:404-408 |
| The SAPIEN scene timestep is 0.005 s | upstream_code | dexpoint/env/sim_env/relocate_env.py:28-29 |
| One control step advances frame_skip simulation steps: control_time_step is the scene timestep times frame_skip | upstream_code | dexpoint/env/rl_env/base.py:111-113 |
| The horizon is 200 control steps | upstream_code | dexpoint/env/rl_env/relocate_env.py:155-157 |
| OBJECT_LIFT_LOWER_LIMIT is -0.03 | upstream_code | dexpoint/env/rl_env/relocate_env.py:13 |
| An episode is done when object_lift is below OBJECT_LIFT_LOWER_LIMIT | upstream_code | dexpoint/env/rl_env/relocate_env.py:152-153 |
| step applies the action, updates the cached state and returns (observation, reward, done, info); at the horizon it sets done and info['TimeLimit.truncated'] | upstream_code | dexpoint/env/rl_env/base.py:204-217 |
| reset re-seeds when a seed is given, resets the internal state and returns the new observation | upstream_code | dexpoint/env/rl_env/relocate_env.py:124-150 |
| The object start pose is drawn uniformly in x and y from (-0.1, 0.1) times randomness_scale at the object height | upstream_code | dexpoint/env/sim_env/relocate_env.py:81-88 |
| The target pose is drawn uniformly in x and y from (-0.2, 0.2) times randomness_scale at height 0.25 | upstream_code | dexpoint/env/sim_env/relocate_env.py:91-100 |
| seed installs the random generator and returns [seed] | upstream_code | dexpoint/env/rl_env/base.py:57-59 |
| The reward gives 0.5 on contact, 10 times the lift clipped to 0..0.2, a 1.0 bonus above 0.02 lift plus 1/(0.04 + target distance), and divides the total by 10 | upstream_code | dexpoint/env/rl_env/relocate_env.py:100-122 |
| The thumb's finger reward scale is 0.04 and the other three tips use 0.01 | upstream_code | dexpoint/env/rl_env/relocate_env.py:52-53 |
| The package requires numpy, transforms3d, gym 0.25.2, sapien 2.1.0, open3d, imageio and torch, and declares Python 3.8 or newer | upstream_code | setup.py:18-27 |
| The installation instructions download day.ktx and place it at assets/misc/ktx/day.ktx | vendor_doc | README.md:37-39 |
| The README installs the package editable with pip install -e . | vendor_doc | README.md:34 |
| setup.py uses find_packages(), and the environment class is in dexpoint/env/rl_env/relocate_env.py, a directory without an \_\_init\_\_.py, so an ordinary wheel leaves the env modules out | upstream_code | setup.py:17 |
| The constructor defaults use_gui=False, frame_skip=10, the allegro_hand_xarm6_wrist_mounted_face_front robot, object_category YCB and object_name tomato_soup_can | upstream_code | dexpoint/env/rl_env/relocate_env.py:17-19 |
| LabRelocateEnv defaults use_visual_obs=False, so the state-only path requests no offscreen renderer | upstream_code | dexpoint/env/sim_env/relocate_env.py:13-14 |
| The engine is created unconditionally and a VulkanRenderer only when use_gui or offscreen rendering is requested | upstream_code | dexpoint/env/sim_env/constructor.py:33-40 |
| The robot URDF and YCB meshes are resolved from the assets directory beside the dexpoint package | upstream_code | dexpoint/utils/common_robot_utils.py:99-107 |
| The YCB root is the assets/ycb directory beside the dexpoint package | upstream_code | dexpoint/utils/ycb_object_utils.py:7-10 |
| render_scene_utils imports open3d at module scope and is imported by the environment module | upstream_code | dexpoint/utils/render_scene_utils.py:5 |

Limits: the driver declares none. `cap.world.step.v1` takes `ticks` (1 to `max_ticks`, 10000 by default) and an
`action` derived from the environment's action space: `Box(-1, 1)` with one element per degree of freedom of the
default robot (6 arm + 16 hand = 22, from `common_robot_utils.py:53-56`; `action_dim` is `robot.dof`). The gymnasium
bridge derives those per-element bounds from the live environment and gives them the source `upstream_code` and the
ref `dexpoint/env/rl_env/base.py:401-402`; they are not a hand-written Limit. The device is simulated (R0), so no
limit is `operator_required`.

Fidelity contract (`driver.py`, `fidelity = {...}`): engine `analytic:dexpoint-allegro-relocate-stand-in`, level F0
(a kinematic stand-in: no dynamics, contacts, friction, actuator or sensor model), determinism `seeded` with
`seed_control` `parameter`, timestep 50 ms (the upstream control step: 0.005 s scene timestep x the constructor
default `frame_skip` 10, `dexpoint/env/rl_env/relocate_env.py:17` and `dexpoint/env/rl_env/base.py:111-113`),
`realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore. The gaps say what is not modelled,
including that the stand-in was never compared with a SAPIEN run and that its geometry is placeholder data.

Sim backend: the clone never calls `register`/`gym.register`, and its example builds the class directly
(`example/example_use_state_only_env.py:22`). `backends["sim"] = _build_sim_env` therefore imports
`AllegroRelocateRLEnv` and returns it with the constructor defaults (`dexpoint/env/rl_env/relocate_env.py:17-19`);
the bridge receives that pre-built environment and derives the spaces from it. The default path is state-only:
`LabRelocateEnv` defaults `use_visual_obs` to False (`dexpoint/env/sim_env/relocate_env.py:13-15`), and `setup`
then chooses the oracle state and skips `add_default_scene_light` (`dexpoint/env/rl_env/base.py:121-127`), so
`day.ktx` is not loaded. A Vulkan renderer is created only when `use_gui` or offscreen rendering is requested
(`dexpoint/env/sim_env/constructor.py:33-40`), so the default backend needs no display and leaves the physics on SAPIEN.
`fidelity_by_backend["sim"]` publishes the real environment's contract: SAPIEN 2.1.0 (`setup.py:23`,
`dexpoint/env/sim_env/base.py:6`), F1, no determinism claim (the reset seed controls the numpy draws at
`dexpoint/env/rl_env/relocate_env.py:124-127`, `dexpoint/env/rl_env/base.py:57-59` and
`dexpoint/utils/random_utils.py:10-18`, but the Gymnasium bridge's state hash counts the episode and tick at
`MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761` and `:2226`, so successive seeded resets do not reproduce state
hashes), `seed_control` `parameter` (the bridge stores the seed for the next reset). `timestep_ms` is 50, the
control period: one native control call integrates `frame_skip` 10 scene steps of 5 ms
(`dexpoint/env/sim_env/relocate_env.py:28-29`; constructor `frame_skip` 10 at
`dexpoint/env/rl_env/relocate_env.py:17`; `setup` selects `arm_sim_step` at `dexpoint/env/rl_env/base.py:115-119`
and that step runs `frame_skip` `scene.step` calls at `dexpoint/env/rl_env/base.py:155-164`). One tick is one
control call. The physics steps inside a tick are not counted and the step output counts control ticks, because
`current_step` increments once per control call (`dexpoint/env/rl_env/base.py:164`) and the pinned path
establishes no readable elapsed physics clock (the scene timestep is read at `dexpoint/env/rl_env/base.py:113`
and `:181`; a search of `dexpoint/env` found no elapsed-time attribute), so `timing_by_backend` is not declared.
The stock Gymnasium family publishes no operating notes for an untimed backend. The bridge makes one `env.step`
per completed tick and breaks after a terminal result (`MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282`). A
multi-tick request ends early on object drop, when `object_lift` falls below `OBJECT_LIFT_LOWER_LIMIT`
(`dexpoint/env/rl_env/relocate_env.py:152-153`; `step` sets `done` from `is_done` at
`dexpoint/env/rl_env/base.py:210`), or at the 200-step horizon (`dexpoint/env/rl_env/relocate_env.py:155-157`,
`dexpoint/env/rl_env/base.py:214-216`). `realtime_factor` is 0, the clock is lockstep, reset is partial, there is no public
snapshot/restore, and the gaps cover the unvalidated contact/actuator values, the state-only observation, the
legacy `TimeLimit.truncated` mapping, the absence of a physical comparison, the unstated physics backend below
SAPIEN, the missing determinism claim, and reset coverage. Reset restores packed scene state, resamples object
and goal poses, and reinitializes the robot pose and position targets. Coverage of drive-velocity targets is
unverified (`dexpoint/env/rl_env/base.py:186-192`, `dexpoint/env/rl_env/relocate_env.py:129-149`; the step path
writes that target at `dexpoint/env/rl_env/base.py:155-164`). `physics_ticks_v1` is not declared.
Re-verified value by value against the pinned source on 2026-11-29 by `deepseek-v4.1-flash:1017` (a model, not a human).

On 2026-10-30 the original fake-only gate passed (model deepseek-v4.1-flash:1017, run wC-058) and the simulator
was not run. The first fidelity review on 2026-11-29 (model deepseek-v4.1-flash:1017) kept 12 of 17 sim values,
corrected 3, moved 1 citation and turned 1 into a gap; the same day an independent review found 3 unsupported
values and a model (grok-4.7) applied that first correction round. The first simulator run was a live sim gate
on 2026-11-29. The confirmation review of 2026-11-29 did not object to the fidelity level or to the tick
interval; it held the package for defects of the package itself. The open question of the specification that
applies is `timestep_ms` when a tick is a control call. The question is filed as OpenMHS issue 30 and is not
decided. The package declares what recorded packages on main declare, F1 with the stated contact and actuator
gap, and the 50 ms control period with the 5 ms physics step and ten steps per call named in the gaps, which
leaves FID-015's sentence "timestep_ms MUST name the physics timestep" unmet. The second round (2026-11-29,
model grok-4.7) kept that declaration. The present `sim.lock.json` is the record of the simulator run made
after those corrections (checked_at 2026-11-29, evidence contract_checked). A model (grok-4.7) applied this
third round.

Installation: the run installs the pinned export editable (`editable.txt`, `README.md:34`). `setup.py:17` uses
`find_packages()`, and `dexpoint/env` has no `__init__.py`, so a normal wheel leaves the environment modules out (`dexpoint/env/rl_env/relocate_env.py:16`). The robot and YCB paths are
computed from the package's own directory (`dexpoint/utils/common_robot_utils.py:99-107`,
`dexpoint/utils/ycb_object_utils.py:7-10`), so the editable install at `/src` also makes the clone's `assets/` tree
visible where the code looks; nothing is copied. The work directory's `platform.txt` selects linux/amd64 because the
upstream pins `sapien==2.1.0` (`setup.py:23`) and that release publishes a manylinux2014_x86_64 wheel but no aarch64
one; `constraints.txt` pins NumPy 1.x, open3d 0.16.0, torch and opencv to releases that coexist with that wheel, and
`requirements.txt` adds the undeclared `requests`/`six` imports, `opencv-python` (SAPIEN's sensor package imports
`cv2` when `dexpoint/env/rl_env/relocate_env.py:5` imports `sapien.core`, and `docker/Dockerfile:26` installs it
upstream) and `setuptools` for SAPIEN's `pkg_resources` import. `apt.txt` names `libgl1` and the GLib/X11/SM/Xrender
runtime libraries that open3d and `cv2` link, because the OSMesa/EGL base image does not provide `libGL.so.1`.
open3d is 0.16.0 rather than 0.16.1 because the latter has no Linux wheel on the index; 0.16.0 is the preceding
release of the same series and publishes a cp310 manylinux_2_27_x86_64 wheel.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the last
observation and state stay readable. No hardware backend is declared, so the model-written package cannot start one.

Tags: dexpoint, dexterous-manipulation, allegro, sapien, simulation, reinforcement-learning, point-cloud
