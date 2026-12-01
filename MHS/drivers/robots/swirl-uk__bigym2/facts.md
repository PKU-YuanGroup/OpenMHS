# Facts and tags for gh.swirl-uk/bigym2

Every fact cites its source at commit `f1b846216b3f985d8640e5703112980de05c0d22`.  OpenMHS citations under `MHS/`
use line numbers from `origin/main` at `75188b9a`.  The same facts are written into
`driver.py` (`facts = [...]`); the reference files are generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| GymnasiumEnv is the gymnasium.Env view of a bigym.loco controller-in-the-loop environment; the adapter owns no physics and reports everything from the wrapped environment | upstream_code | bigym/loco/gym_adapter.py:16-19 |
| make_gym(task_name) builds GymnasiumEnv(make(task_name, config, **overrides)); it does not call gymnasium.make | upstream_code | bigym/loco/gym_adapter.py:305-322 |
| bigym.loco.make_gym re-exports that factory and does not register a Gymnasium id | upstream_code | bigym/loco/__init__.py:65-69 |
| The package init sets __version__ and does not call gymnasium.register | upstream_code | bigym/__init__.py:3 |
| The envs package init is a docstring and does not register a Gymnasium id | upstream_code | bigym/envs/__init__.py:1 |
| The getting-started guide builds a gymnasium environment with make_gym(task_name) and no gymnasium id | vendor_doc | docs/getting_started.md:86-88 |
| GymnasiumEnv.__init__ takes the wrapped env and a render camera name; it sets render_mode to rgb_array and builds the Dict observation space and Box action space from the wrapped env's specs | upstream_code | bigym/loco/gym_adapter.py:84-112 |
| GymnasiumEnv.reset accepts keyword-only seed and options and forwards both to the wrapped env's reset | upstream_code | bigym/loco/gym_adapter.py:135-150 |
| BiGym.build_inner_env constructs the task environment and the lower-body controller | upstream_code | bigym/loco/env.py:662-712 |
| BiGymEnv's constructor creates one shared BiGymRenderer and one mujoco.Renderer per distinct resolution (the renderer initialization loop is at bigym/bigym_env.py:352-361) | upstream_code | bigym/bigym_env.py:218-225 |
| BiGymEnv derives the true control substep count from the compiled model timestep | upstream_code | bigym/bigym_env.py:174-187 |
| BiGymEnv.step calls _step_mujoco_simulation before returning; fast=True skips observation assembly but still steps MuJoCo | upstream_code | bigym/bigym_env.py:683-711 |
| _step_mujoco_simulation applies the action and advances the remaining physics substeps with mj_step, then calls mj_forward | upstream_code | bigym/bigym_env.py:721-753 |
| The controller default reset_warmup_steps is 200 | upstream_code | bigym/loco/config.py:83-85 |
| BiGym.reset runs lowerbody.run_reset_warmup with the configured warmup steps | upstream_code | bigym/loco/env.py:353-365 |
| LowerBody.warmup_step calls inner_env.step(..., fast=True) and then mj_forward | upstream_code | bigym/loco/lowerbody.py:216-234 |
| The official configuration table records a 50 Hz control rate, 0.02 s per control step, 20 physics substeps of 1 ms, and 200 control steps of reset warmup | vendor_doc | docs/official_configuration.md:39-44 |
| The official action layout has 20 floats normalized to [-1, 1] and three 84x84 RGB cameras | vendor_doc | docs/official_configuration.md:63-68 |
| The FAQ says a run without the 200-step reset warmup does not match the demonstrations and is not official | vendor_doc | docs/faq.md:28-31 |
| GymnasiumEnv.close closes the wrapped env | upstream_code | bigym/loco/gym_adapter.py:262-264 |
| BiGym.close closes the inner BiGym environment | upstream_code | bigym/loco/env.py:658-660 |
| BiGymEnv.close closes the environment's renderers | upstream_code | bigym/bigym_env.py:778-780 |
| The action space is a Box that copies the wrapped environment's low, high and shape | upstream_code | bigym/loco/gym_adapter.py:104-112 |
| step casts the action to float32, reshapes it to the action space and clips it into the action space before stepping the environment | upstream_code | bigym/loco/gym_adapter.py:160-164 |
| The observation space is a Dict with an rgb uint8 0..255 field and a state float32 field | upstream_code | bigym/loco/gym_adapter.py:91-102 |
| reset(seed=s) passes the seed to the wrapped environment; a reset without a seed draws one from the adapter's np_random | upstream_code | bigym/loco/gym_adapter.py:139-150 |
| A step returns terminated = last and discount == 0, and truncated = last and not terminated | upstream_code | bigym/loco/gym_adapter.py:166-170 |
| The observation returned by reset and step is a dict with rgb and state arrays | upstream_code | bigym/loco/gym_adapter.py:270-276 |
| The render metadata is render_fps = round(1 / control_step_seconds) | upstream_code | bigym/loco/gym_adapter.py:117-119 |
| The step info carries success, fell, event_progress and discount, and a terminal step adds termination and truncation_reason | upstream_code | bigym/loco/gym_adapter.py:278-293 |
| The default camera keys are head, right_wrist and left_wrist | upstream_code | bigym/loco/config.py:33 |
| The default state keys are proprioception, proprioception_grippers and proprioception_floating_base | upstream_code | bigym/loco/config.py:34-38 |
| The episode budget is in inner environment steps and one outer control step is demo_down_sample_rate inner steps; the default 10 is 50 Hz | upstream_code | bigym/loco/config.py:138-141 |
| The default camera shape is 84x84 and the default frame_stack is 1 | upstream_code | bigym/loco/config.py:154-164 |
| The outer action dimension is the outer base slots plus the selected limb actuators plus the gripper count | upstream_code | bigym/loco/env.py:921-923 |
| The outer action space is Box(-1, 1) over the computed action dimension | upstream_code | bigym/loco/env.py:1004-1009 |
| The low-dim observation length is summed over the configured state keys and frame-stacked | upstream_code | bigym/loco/env.py:1011-1039 |
| The rgb observation space is uint8 0..255 with shape (num_cameras, 3 * frame_stack, H, W) | upstream_code | bigym/loco/env.py:1048-1056 |
| The task drawer_top_open is registered with DrawerTopOpenG1 and a 13500-step budget | upstream_code | bigym/loco/tasks.py:158 |
| The default robot is the Unitree G1 with Dex1-1 parallel two-finger grippers | upstream_code | bigym/robots/configs/g1.py:237-238 |
| The G1 MJCF is bigym/envs/xmls/g1/g1_29dof_with_dex1_1.xml with model name g1_29dof_with_dex1_1 | upstream_code | bigym/envs/xmls/g1/g1_29dof_with_dex1_1.xml:1 |

Limits: the driver declares none.  Each backend's action bound is its environment's action space: the fake's 24
placeholder values, and the real environment's `Box(-1, 1)` over the 20-float official layout
(`bigym/loco/env.py:1004-1009`, `docs/official_configuration.md:67-68`).  The gymnasium bridge derives the bound from
the selected backend's space and the runtime enforces it before any native call.  The device is simulated (R0), so
no limit is `operator_required`.

Fidelity contracts (`driver.py`): the class-level `fidelity` is the fake backend's contract: engine
`bigym2:gym_adapter` (kinematic stand-in), level F0 (no dynamics), determinism `seeded` with `seed_control`
`parameter`, timestep 20 ms (the upstream outer control step: `bigym/loco/config.py:138-141` says 10 inner steps per
outer step = 50 Hz), `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore.  Its gaps say what
the fake does not model (no rigid-body dynamics, contacts, actuators, sensors or noise; placeholder array sizes; no
rendering; no wall-clock pacing; no comparison with upstream; no snapshot).

`fidelity_by_backend["sim"]` is the real environment's contract: engine `mujoco 3.8.1:bigym2-drawer_top_open (Unitree G1
+ GR00T-WBC lower body)` for the recorded build (`uv.lock:1258-1259`, `pyproject.toml:38-40`, `sim.lock.json`
`environment.resolved`), level F1 (rigid-body dynamics with MuJoCo contacts; `bigym/bigym_env.py:738-753`,
`bigym/robots/configs/g1.py:437-450`), determinism `none` (`reset(seed=...)` seeds task initialization and
`cap.world.seed.v1` queues a seed for the next reset that omits an explicit seed: `bigym/loco/gym_adapter.py:135-150`,
`bigym/bigym_env.py:588-610`, `bigym/envs/cupboards.py:133-150`, `MHS/sdk/src/mhs/bridge/gymnasium.py:3606-3616`; the
default per-camera renderer has frame-to-frame nondeterminism, `bigym/bigym_env.py:493-505`, and the OpenMHS state hash
includes the RGB observation, `MHS/sdk/src/mhs/bridge/gymnasium.py:3176-3185`), `timestep_ms` 20.0 (one OpenMHS tick is
one 20 ms control call at 50 Hz and integrates twenty 1 ms MuJoCo substeps; `bigym/loco/env.py:205-231,692-701`,
`bigym/bigym_env.py:174-187,738-753`, `bigym/envs/xmls/g1/g1_29dof_with_dex1_1.xml:5`,
`MHS/sdk/src/mhs/bridge/gymnasium.py:3271-3285`), `realtime_factor` 0, clock `lockstep`, reset `full`
(`bigym/loco/env.py:333-369`), no snapshot (`MHS/sdk/docs/sim-host.md:93-96`, `bigym/loco/gym_adapter.py:295-302`,
`bigym/loco/env.py:827-850`, `docs/determinism.md:15-18`).  Its gaps name the unvalidated contact/actuator model (MuJoCo
Dex1 contact parameters, BiGym's configured joint PD gains and armature, and the frozen GR00T-WBC controller), the 20 ms
control call over twenty 1 ms substeps, the official 200-step warmup (`bigym/loco/env.py:353-365`,
`bigym/loco/config.py:83-85`, `docs/official_configuration.md:44`, `docs/faq.md:28-31`), the three 84x84 MuJoCo-rendered
RGB views with direct simulator proprioception and no physical-camera validation (`bigym/loco/env.py:666-674`,
`bigym/bigym_env.py:475-491,564-581`), the step execution budget (70,000 ms): `STEP_MAX_DURATION_MS` is the binding's
execution budget.  It is set from ten times the longest measured end-to-end step, with a floor of ten times the 5,000 ms
class bound (`MHS/spec/capabilities.json:421-423`), no wall-clock pacing (`bigym/loco/env.py:205-231,353-369`,
`bigym/bigym_env.py:738-753`), the single `drawer_top_open` task (the other 39 registered tasks and the VR and agent
extras are outside its scope; `host.py:24-28`, `bigym/loco/tasks.py:136-177`, `docs/installation.md:17-20`), no
snapshot, and the isolated host's built-in halt.

The recorded simulator environment uses `linux/arm64` and Python 3.10 (`sim.lock.json` `environment.platform` and
`environment.python`; upstream supports Linux and Python >=3.10, `pyproject.toml:12`, `docs/installation.md:3-9`). The
recorded install constrains `dm-env==1.6` and `dm-tree==0.1.10` to match the upstream lock for Python 3.10
(`pyproject.toml:41-42`, `uv.lock:507-515,556-557`, `sim.lock.json` `environment.constraints`).  The recorded simulator
installs the pinned clone with `pip install .` and its declared dependencies, with no extra requirements or source-path
injection (`pyproject.toml:1-12,31-66`, `sim.lock.json` `environment.install` and `environment.resolved`); the clone's
packaging makes `source-path.txt` inapplicable.  The recorded environment has no `display` setting (`sim.lock.json`);
upstream recommends EGL for headless Linux (`docs/faq.md:12-19`), and no GL backend is attributed to the recorded run.

Safety: simulated R0 device.  The fake backend's e-stop is the runtime's software latch (no native stop exists);
after it no step or reset is accepted until `mhs.safety.reset` clears the latch, and the state stays readable.  The
sim backend runs in the SDK isolated simulator host and its e-stop is that host's built-in halt: the host refuses to
advance the simulation, which is not an upstream function (`MHS/sdk/docs/sim-host.md`, "The built-in halt").  The
environment's own `close` chain closes the wrapped env and its renderers (`bigym/loco/gym_adapter.py:262-264`,
`bigym/loco/env.py:658-660`, `bigym/bigym_env.py:778-780`); it is not a pause or stop.

Tags: bigym2, humanoid, manipulation, mujoco, simulation, reinforcement-learning, gymnasium
