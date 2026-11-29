# Facts and tags for gh.google-deepmind/mujoco_playground

Every fact cites its source at commit `d59156e099a8785dd58fbce2e25a6ee1f7b5800c`: `vendor_doc` (a text file of the
clone) or `upstream_code` (code or XML of the clone). The same facts are written into `driver.py` (`facts = [...]`);
the reference file is generated from the driver, not from this page.

The package serves one device: the card's `models[0]`, the dm_control acrobot MJCF
(`mujoco_playground/_src/dm_control_suite/xmls/acrobot.xml`). The model file is read from the read-only clone at the
pinned commit and is never copied into this package or imported as code.

| fact | source | ref |
|---|---|---|
| The repository is a suite of GPU-accelerated environments for robot learning and sim-to-real, built with MuJoCo MJX | vendor_doc | README.md:7 |
| The suite includes the classic control environments from dm_control | vendor_doc | README.md:11 |
| The dm_control suite is a re-implementation of the DeepMind Control Suite using MJX | vendor_doc | mujoco_playground/_src/dm_control_suite/README.md:3 |
| acrobot-swingup is one of the implemented dm_control suite environments | vendor_doc | mujoco_playground/_src/dm_control_suite/README.md:12 |
| The acrobot environment class is Balance, a subclass of mjx_env.MjxEnv | upstream_code | mujoco_playground/_src/dm_control_suite/acrobot.py:45 |
| The acrobot default config sets ctrl_dt=0.01, sim_dt=0.01, episode_length=1000 and action_repeat=1 | upstream_code | mujoco_playground/_src/dm_control_suite/acrobot.py:32-42 |
| The environment reads the acrobot MJCF text, builds mujoco.MjModel.from_xml_string with the suite assets and writes sim_dt to model.opt.timestep | upstream_code | mujoco_playground/_src/dm_control_suite/acrobot.py:62-67 |
| The suite assets are all files of the xmls/common directory, read as bytes | upstream_code | mujoco_playground/_src/dm_control_suite/common.py:21-29 |
| The acrobot MJCF is a model named acrobot that includes the visual, skybox and materials files | upstream_code | mujoco_playground/_src/dm_control_suite/xmls/acrobot.xml:8-11 |
| The MJCF default sets joint damping to .05 and capsule geoms of mass 1 | upstream_code | mujoco_playground/_src/dm_control_suite/xmls/acrobot.xml:13-16 |
| The MJCF sets timestep 0.01 s, iterations 2 and ls_iterations 4, with constraint and eulerdamp disabled | upstream_code | mujoco_playground/_src/dm_control_suite/xmls/acrobot.xml:18-20 |
| The model has a floor plane, a target site at z=4 and fixed and lookat cameras | upstream_code | mujoco_playground/_src/dm_control_suite/xmls/acrobot.xml:22-27 |
| The model has two hinge joints named shoulder and elbow, a capsule arm for each, and a tip site at the far end of the lower arm | upstream_code | mujoco_playground/_src/dm_control_suite/xmls/acrobot.xml:28-37 |
| The model has one motor actuator on the elbow joint with gear 2 and ctrlrange -1 to 1 | upstream_code | mujoco_playground/_src/dm_control_suite/xmls/acrobot.xml:41 |
| The environment's reset draws every qpos value uniformly from -pi to pi | upstream_code | mujoco_playground/_src/dm_control_suite/acrobot.py:80-85 |
| The environment steps through mjx_env.step with n_substeps and reports done when qpos or qvel contains NaN | upstream_code | mujoco_playground/_src/dm_control_suite/acrobot.py:104-110 |
| The observation concatenates the orientation vector and the joint velocities | upstream_code | mujoco_playground/_src/dm_control_suite/acrobot.py:112-116 |
| The orientation vector is the horizontal and vertical components of the two arm body z-axes | upstream_code | mujoco_playground/_src/dm_control_suite/acrobot.py:132-148 |
| The reward is a tolerance of the tip-to-target distance with bounds 0 to target_radius | upstream_code | mujoco_playground/_src/dm_control_suite/acrobot.py:118-130 |
| The reward margin is 0.0 for the sparse variant and 1.0 for the dense variant | upstream_code | mujoco_playground/_src/dm_control_suite/acrobot.py:60 |
| The action size is the model's number of actuators nu | upstream_code | mujoco_playground/_src/dm_control_suite/acrobot.py:154-156 |
| The package requires Python 3.11 or newer | vendor_doc | pyproject.toml:12 |
| The runtime dependencies include mujoco-mjx>=3.6.0 and mujoco>=3.6.0 | vendor_doc | pyproject.toml:24-38 |

## Limits

The driver declares no `Limit` of its own. The only actuation bound is the model's per-actuator `ctrlrange`, which the
MuJoCo bridge derives from the MJCF at load time (`acrobot.xml:41` gives the elbow motor `ctrlrange="-1 1"`). The
derived bound's source is the model file itself, so it is not copied into a driver limit and no operator-required bound
is needed. `ticks` is bounded by the family's `max_ticks` (10000 by default), and the reset input `seed` is accepted
as metadata of the bridge and does not seed a random draw.

## Fidelity contract

`driver.py` publishes two contracts, because the two backends are different implementations:

- The class-level `fidelity` is the **fake** backend's contract (the gate serves that backend, so `reference.json`
  carries it). It is F0: the package's stand-in `mujoco` module (`fake.py`) is not MuJoCo and integrates no
  rigid-body dynamics. Its engine `analytic:FakeMujoco` names the stand-in, and its gaps say what the stand-in
  leaves out. The 10 ms timestep is the model's `<option timestep="0.01"/>` (`acrobot.xml:18`), which `fake.py` reads;
  the deterministic placeholder update is `fake.py`'s, not `mj_step`'s. `realtime_factor` 0, clock `lockstep`, reset
  `full`, and snapshot/restore through the bridge's basic checkpoint profile are what that backend serves.
- `fidelity_by_backend["sim"]` is the **real simulator's** complete contract. The engine is the real `mujoco`
  library: the upstream imports it (`acrobot.py:22`) and loads the MJCF into `mujoco.MjModel` (`acrobot.py:64-67`),
  and this package's `sim` backend (omitted from `backends`) leaves `native` None, so the SDK's MuJoCo bridge imports
  the real module and steps the same file with `mujoco.mj_step`. The level is F1 (rigid-body dynamics), with contact
  and actuator fidelity as gaps: the served model disables its constraint solver (`acrobot.xml:19`) and its only
  actuator is the simple motor with `ctrlrange="-1 1"` (`acrobot.xml:41`). The timestep is 10 ms: the served MJCF
  states `<option timestep="0.01"/>` (`acrobot.xml:18`), which the bridge reads from `model.opt.timestep`, so one tick
  is one 10 ms physics step. The upstream environment reaches the same value by writing `sim_dt` (default 0.01,
  `acrobot.py:35`) into `model.opt.timestep` (`acrobot.py:67`); `ctrl_dt` 0.01 (`acrobot.py:34`), `n_substeps` 1
  (`mjx_env.py:299-301`) and `action_repeat` 1 (`acrobot.py:37`) make its control step one 10 ms physics step too.
  `realtime_factor` is 0 and the clock is `lockstep`: the served bridge has no pacing and only a command advances
  simulated time; upstream, `mjx_env.step` is a `jax.lax.scan` over `mjx.step` with no sleep (`mjx_env.py:190-201`;
  `acrobot.py:105`), and the acrobot environment states no wall-clock pacing or clock mode. Reset is `full`
  (`mj_resetData` + `mj_forward` restores every model default); snapshot/restore is the bridge's integration-state
  codec. Determinism is `none` with `seed_control` `none`: the acrobot environment states no determinism claim, its
  only random draw is its reset (`jax.random.uniform` of qpos from -pi to pi, `acrobot.py:80-85`), and the served
  raw-model reset takes no rng, so no seed selects a trajectory. The sim gaps also state that the upstream
  environment is stepped through MJX with `impl="warp"` (`acrobot.py:39` and `:68-70`) while this package steps the
  raw MJCF with the C MuJoCo library, that the environment's observation, reward and NaN terminator are not served,
  that the engine version comes from `sim.lock.json` rather than the clone (`pyproject.toml:33-34` states only the
  minima `mujoco-mjx>=3.6.0` and `mujoco>=3.6.0`), that the acrobot environment and `mjx_env.step` state no
  wall-clock pacing or clock mode, and that no physical device was compared (F3 is not claimed; the model's damping
  and mass are its own values, while contact, friction and inertia are MuJoCo's defaults or computed values).

## Safety

Simulated R0 device. There is no hardware backend and no physical stop path. The e-stop is the runtime's software latch:
after it no step or reset is accepted until `mhs.safety.reset` clears the latch, and the integration state stays
readable. The native `cap.world.step` and `cap.world.reset` are served by the MuJoCo bridge.

## Tags

acrobot, dm-control, mujoco, playground, simulation, robot
