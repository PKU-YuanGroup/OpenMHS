# Facts and tags for gh.ehehee/variational-automation-benchmark

Every fact cites its source at commit `edcc4bf005446839c0c6f43f8a3bf416702af030`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md, or a PDF page as `docs/manual.pdf:PAGE`) or `upstream_code`
(`path/in/clone.py:LINE`). The same facts are written into `driver.py` (`facts = [...]`); the reference file is
generated from the driver, not from this page.

The package serves the card's first entry symbol, `libero.vab.env:VABEnv`, a single-arm robosuite environment. It is a
direct `Driver`, which is the card's `decision` (`direct-driver`). The card's `helper` (`MujocoDriver`) is not used:
`models` is empty and VABEnv is a robosuite environment that builds its MuJoCo scene at run time, not an MJCF file
the family could load. The bimanual class (`libero.vab.bimanual_env:VABBimanualEnv`) is not served; the sim backend
builds the single-arm README quick-start task through the clone's own `load_task` + `task.make_env()`.

| fact | source | ref |
|---|---|---|
| VAB is a self-contained-YAML manipulation benchmark: one file per task supplies arena, robot, objects, initial states, success predicate and language | vendor_doc | README.md:3-5 |
| The documented quick start loads a task YAML with load_task, builds the environment with task.make_env(), calls reset(init_index=i), then step(action) and unpacks a four-tuple | vendor_doc | README.md:39-46 |
| The README calls the 50 initial states of a single-arm task seeds and loops over task.n_inits | vendor_doc | README.md:42-43 |
| The README states the observation contract: images are uint8[H,W,3] per camera, proprio is joint_pos[7], joint_vel[7], eef_pos[3], eef_quat[4] (xyzw) and gripper_qpos[2] | vendor_doc | README.md:54-63 |
| Success is returned only as info['success']; a multi-target predicate also surfaces completion_rate in 0..1 and delivery_progress() | vendor_doc | README.md:69-73 |
| The README example sets cameras agentview and robot0_eye_in_hand at camera_height 128 and camera_width 128 | vendor_doc | README.md:92-94 |
| The README lists 62 tasks across 8 suites under tasks/ | vendor_doc | README.md:9 |
| load_task resolves the YAML path, parses it with yaml.safe_load and validates it into a Task | upstream_code | libero/libero/vab/loader.py:11-24 |
| Task.make_env dispatches to VABBimanualEnv when the YAML lists two robots and to VABEnv otherwise | upstream_code | libero/libero/vab/schema.py:87-94 |
| VABEnv subclasses robosuite's SingleArmEnv | upstream_code | libero/libero/vab/env.py:50 |
| VABEnv selects renderer='mujoco' and passes the task's control frequency, horizon and camera names to robosuite | upstream_code | libero/libero/vab/env.py:103-112 |
| reset(init_index) defaults to task.default_init_index, applies that initial state and returns the filtered observation | upstream_code | libero/libero/vab/env.py:200-212 |
| reset raises IndexError when init_index is not below len(task.inits) | upstream_code | libero/libero/vab/env.py:189-193 |
| step unwraps robosuite's (obs, reward, done, info), adds success, language and completion_rate to info, and returns the filtered observation | upstream_code | libero/libero/vab/env.py:214-228 |
| The filtered observation has exactly the images and proprio keys; images are keyed by the task camera names and proprio holds joint_pos, joint_vel, eef_pos, eef_quat and gripper_qpos | upstream_code | libero/libero/vab/env.py:255-275 |
| language_instruction returns task.language and action_dim returns robots[0].action_dim | upstream_code | libero/libero/vab/env.py:277-283 |
| delivery_progress returns a (delivered, total) pair or None, and reward is 1.0 on success and 0.0 otherwise | upstream_code | libero/libero/vab/env.py:239-253 |
| The bimanual class is VABBimanualEnv, a TwoArmEnv subclass | upstream_code | libero/libero/vab/bimanual_env.py:38 |
| VABBimanualEnv.action_dim is the sum of both robots' action dimensions | upstream_code | libero/libero/vab/bimanual_env.py:215-217 |
| The task YAML example names robot panda with controller OSC_POSE and the two cameras at 128 x 128 | upstream_code | tasks/libero_object_target_pos_var20x20/pick_up_the_cream_cheese_and_place_it_in_the_basket.yaml:4-7 |
| The smoke test asserts the observation keys are exactly images and proprio, asserts the agentview shape from the task's camera height and width, and asserts success and language in info | upstream_code | tests/test_smoke.py:32-44 |
| requirements.txt pins robosuite 1.4.0 with numpy, opencv-python, matplotlib, pyyaml and pydantic | vendor_doc | requirements.txt:1-6 |
| requirements.txt pins robosuite 1.4.0; robosuite 1.4.0 wraps its transform and control helpers (utils/control_utils.py:7,43,85 and utils/transform_utils.py:316,461) with numba.jit(nopython=True, cache=True) through utils/numba.py:9-11, enabled by macros.py:20, so the first call into them compiles the kernels | vendor_doc | requirements.txt:1 |
| VABEnv.step is the first policy-step call into the task's OSC_POSE controller (env.py:214-228); the controller's set_goal and run_controller then first call the numba-jitted helpers, so the first step pays a one-time compile and later steps reuse it. The orchestrator measured 5.2 s for the first step, 1.4-1.7 s for later steps and 1.4-1.6 s for reset on 2026-11-28 (linux/arm64, loaded machine); those numbers are the orchestrator's measurement, not an upstream duration guarantee | upstream_code | libero/libero/vab/env.py:214-228 |
| setup.py declares python_requires >=3.8 and name libero | upstream_code | setup.py:12-18 |
| The README installs the checkout with pip install -r requirements.txt and pip install -e . | vendor_doc | README.md:31-32 |
| The README quick start runs the cream-cheese/basket task YAML with load_task and task.make_env() | vendor_doc | README.md:39-40 |
| setup.py installs find_packages(where='libero') with package_dir and include_package_data=True but declares no package_data, and the commit has no MANIFEST.in, so a normal wheel omits libero/libero/assets | upstream_code | setup.py:11-18 |
| VABEnv resolves the arena scene XML under libero/libero/assets next to its own module (defined at :36-38, joined at :66-67) | upstream_code | libero/libero/vab/env.py:36-38 |
| VABEnv builds every task object from the registry with cls(name=spec.id) | upstream_code | libero/libero/vab/env.py:149-151 |
| HopeBaseObject opens its XML and meshes under assets/ relative to its own module file (:9, :16-20), and GoogleScannedObject does the same (google_scanned_objects.py:10, :20-24) | upstream_code | libero/libero/envs/objects/hope_objects.py:9 |
| The VABEnv constructor exposes hard_reset with default True (:59) and forwards it to robosuite (:89-114) | upstream_code | libero/libero/vab/env.py:51-62 |
| VABEnv.reset keeps hard_reset=False callers correct: it pops the stateful predicate scratch instead of relying on the rebuild | upstream_code | libero/libero/vab/env.py:200-212 |
| The constructor sets initialization_noise=None, control_freq=20, use_camera_obs=True, has_offscreen_renderer=True and renderer='mujoco' (:54-56, :95-112) | upstream_code | libero/libero/vab/env.py:54-56 |
| The task YAML selects panda with OSC_POSE, and the README sizes every action with env.action_dim (README.md:46) | upstream_code | tasks/libero_object_target_pos_var20x20/pick_up_the_cream_cheese_and_place_it_in_the_basket.yaml:4-7 |
| VABEnv loads the task's controller configuration with suite.load_controller_config(default_controller=controller or task.robot.controller) | upstream_code | libero/libero/vab/env.py:74-75 |

## Capabilities and limits

`cap.world.step.v1` takes `ticks` and an action object whose `values` array is the control vector. On the fake backend
the driver applies the vector once per catalogue tick and calls the stand-in `step`. On the sim backend `ticks` counts
2 ms physics ticks and the driver calls `VABEnv.step` once per 25 counted physics ticks; a request of several of those
calls stops on cancellation or failure and does not dispatch the remaining calls. The catalogue class's own `ticks`
bound (1 to 10000) is enforced by the served input schema, not by a driver-declared `Limit`. `cap.world.reset.v1`
takes the integer `seed`, which is the
environment's initial-state index (`reset(init_index=seed)`), and returns the selected index as its required `seed`
output. `cap.world.seed.v1` is not bound: the environment exposes no RNG seed, only the initial-state selector.

On the sim backend one check runs before any native result is converted, at the opening reset in `setup`, at
`reset_world`, and at every `VABEnv.step` inside a request. The observation is the mapping `env.py:275` returns:
exactly `images` and `proprio`. `images` maps each camera name to an array (`env.py:256-264`). `proprio` copies only
the five names that are present (`env.py:266-274`). A leaf is a numeric or boolean numpy array or scalar, or a Python
`int`, `float` or `bool`, nested in lists or mappings. Every float is finite. An arbitrary object, a string where a
number belongs, and an object that only has `tolist` are refused and are not stringified. Reward is a finite real
(`env.py:215`, `env.py:228`; `VABEnv.reward` returns `1.0` or `0.0` at `env.py:252-253`). A bool is not a reward.
`done` and `success` are booleans (`env.py:218`, `README.md:70`, `predicates.py:186`). The clone does not document
`0` or `1` for either flag (`ignore_done` at `env.py:58` is a constructor flag). `completion_rate` is a finite float
in `0..1` (`README.md:72`, `env.py:221-227`). `info` is a mapping that carries those keys (`env.py:217-227`). A
failure publishes nothing and keeps the verified physics ticks. The fault is a fixed latch, so the next step is
refused until a reset whose result validates, and no further native call of that request is dispatched. At the
opening reset, where there is no previous state, the device comes up faulted and reads answer `MHS.DEVICE.FAULTED`.

### Step execution bound

The catalogue's `cap.world.step.v1` class default is 5000 ms, but the first step of a fresh real endpoint is slower
than that. `VABEnv.step` (`libero/libero/vab/env.py:214-228`) is the first policy-step call into the task's OSC_POSE
controller. robosuite 1.4.0, the clone's pinned dependency (`requirements.txt:1`), decorates `nullspace_torques`,
`opspace_matrices` and `orientation_error` in `robosuite/utils/control_utils.py:7,43,85` and `mat2quat`/`quat2mat`
in `robosuite/utils/transform_utils.py:316,461` with `numba.jit(nopython=True, cache=True)`
(`robosuite/utils/numba.py:9-11`, enabled by `robosuite/macros.py:20`). Reset compiles `mat2quat` through robosuite's
`Robot.reset` (`robosuite/robots/robot.py:148`); the policy step is when `set_goal` and `run_controller` first call
the rest (`robosuite/robots/single_arm.py:243-248`, `robosuite/controllers/osc.py:219-220,261-266,290-352`). The first
step therefore pays a one-time compile and later steps reuse the kernels.

The orchestrator measured this on 2026-11-28 in the `sim.lock.json` container (linux/arm64, loaded machine): reset
1.4-1.6 s, the first step more than 5.2 s (it ended `unknown` with `MHS.OUTCOME.TIMEOUT`, reason
`max_duration_exceeded`, at the class's 5000 ms bound), and later steps 1.4-1.7 s, both with a zero action and with
every value at its upper limit. Those numbers are the orchestrator's measurement of the pinned deployment, not an
upstream duration guarantee. The sim binding therefore declares `max_duration_ms=30000`, the same execution budget
the reset class declares; it stays non-long-running so a slow step returns its final receipt rather than a `running`
receipt the conformance client does not poll. The fake step is instant, compiles nothing, and keeps the catalogue
class's 5000 ms bound.

On the sim endpoint `action.values` is a fixed seven-element array: OSC_POSE position deltas x, y and z, three
axis-angle orientation components, then the gripper command. `env.py:282-283` only returns `robots[0].action_dim`
and does not state 7; `README.md:46` sizes every action with `env.action_dim`. The per-element limit is -1 to 1.
`env.py:74-75` only selects the controller through `suite.load_controller_config`; the YAML selects `OSC_POSE`
(`TASK_YAML:4`). The pinned clone does not state -1 or 1. Those numbers are in robosuite 1.4.0, which
`requirements.txt:1` pins and the clone does not vendor: `controllers/config/osc_pose.json:3-4` sets `input_max` 1
and `input_min` -1, and `SingleArm.action_limits` (`robots/single_arm.py:339`) uses gripper bounds -1 and 1 at
`single_arm.py:350` concatenated with the controller limits. Those robosuite paths are not source citations. DRV-021 therefore marks the sim `action.values` limit
`operator_required`. `site-limits.example.json` supplies -1..1 for the conformance run. A wrong-length array is an
invalid input, and a value outside [-1, 1] is `MHS.SAFETY.ENVELOPE_VIOLATION`, both before `VABEnv.step`. The fake
binding publishes neither the length nor the envelope: a short vector is padded with zeros and an out-of-range value
is passed through, which is the contract `fake.py` implements.

The number of initial states is per-task: `README.md:13-19` shows 50 seeds for the single-arm suites and `README.md:20`
shows 5 for the crate task; the fake has 50 placeholder indices, and the real environment raises `IndexError` outside
its own `inits` (`env.py:189-193`). The reset seed is not given a new hard bound: the served task's YAML supplies the
initial states and the driver reports `IndexError` as `MHS.DEVICE.PRECONDITION_UNMET`.

## Fidelity

The fake backend (`fake.py`) is a pure Python stand-in for VABEnv: it implements the same `reset`, `step`,
`delivery_progress`, `reward`, `language_instruction` and `action_dim` members (gate G7) but no MuJoCo, robosuite
scene, contact, controller or success-predicate logic. Its `step` pads a short action with zeros and does not clip
out-of-range values. Its camera frames are 2 x 2 x 3 placeholders; the README example requests
128 x 128 x 3 (`README.md:92-94`). Its proprio arrays use the documented lengths but Python floats rather than
float32 numpy arrays. The fake was never compared with the upstream environment because robosuite,
MuJoCo, numpy and pyyaml were not installed where the gate ran. The class-level `fidelity` is therefore the fake's
honest F0 contract (`analytic`, timestep 50 ms, one native call per tick). `fidelity_by_backend["sim"]` is the real
robosuite/MuJoCo environment's F1 contract (engine `mujoco:libero.vab.env/VABEnv`). Its physics timestep is 2 ms
(robosuite 1.4.0 `SIMULATION_TIMESTEP` at `macros.py:11`, written at `models/world.py:13`). The control period is
50 ms at `control_freq` 20 (`env.py:56`, `:103`) with decimation 25 (`environments/base.py:388-393`). Determinism
kind is `none` and `seed_control` is `none`. Reset selects one YAML initial state and rejects an index that is not
below `len(task.inits)` (`env.py:189-212`). The required `seed` argument is that selector, not an RNG seed. Two fresh
endpoints given index `20261129` on 2026-11-29 both recorded a failed reset (`MHS.DEVICE.PRECONDITION_UNMET`) and then
diverged at the first step after that failure. That is not a same-scenario comparison. Two completed resets with the
same valid index are required before one is claimed. Reset
is `full`: `env.py:200-212` delegates to robosuite, which calls `sim.reset()` when `hard_reset` is false
(`environments/base.py:247-258`) and resets the controllers and robot (`robot_env.py:505-520`, `robot.py:118-153`).
Contacts come from the task scene and object assets (`env.py:128-156`, `cream_cheese.xml:8-10`,
`libero_floor_base_style.xml:26-30`), the OSC_POSE controller (`env.py:73-75`) and the task cameras
(`env.py:96-112`); they have no physical validation record. The served cameras are the task YAML's two 128 x 128 RGB
views (`TASK_YAML:5-8`, `env.py:54-55`, `:255-264`). OSMesa is `MUJOCO_GL=osmesa` in the sim run configuration. The
simulator models a Franka Panda (`_arena_table.py:82-89`, `on_the_ground_panda.py:7-20`) and has no validation
record against a physical Panda. The sim profile and step binding declare both periods, dispatch one native call per
25 counted physics ticks, and stop a request of several control calls on cancellation or failure without dispatching
the remaining calls. The receipt reports completed physics ticks and duration. The sim step binding's 30000 ms
budget covers the one-time numba compile (see "Step execution bound"); that is a declared runtime bound, not an
upstream duration.

`driver.py`'s `sim` backend is the real upstream environment. `make_sim_env` imports the installed editable tree's
`libero.vab.load_task`, loads the README quick-start YAML (`README.md:39-40`) and calls `task.make_env()`. The
factory passes `hard_reset=False` (`driver.py` `make_sim_env`), overriding the constructor default `True`
(`env.py:59`). Reset applies the indexed YAML object poses and clears the predicate scratch (`env.py:189-212`).
With `hard_reset` false, robosuite 1.4.0 reuses the compiled model and calls `sim.reset()`
(`environments/base.py:247-258`, `mj_resetData`, no integration) instead of rebuilding the model and its OSMesa
context on the gate worker's thread. The editable install is the
upstream's documented command (`README.md:31-32`) and is required because `setup.py:11-18` omits the assets that
`env.py:36-38` and the object classes (`hope_objects.py:9`, `google_scanned_objects.py:10`) open. The gate mounts the
pinned `/src` tree read-only; the factory derives the checkout from `libero.__file__` and never edits `sys.path`,
`os.environ`, an imported object or an upstream file. The action input is the task's OSC_POSE + gripper vector.
The YAML selects OSC_POSE at `TASK_YAML:4-7`, and `README.md:46` sizes actions with `env.action_dim`. The pinned
clone does not state the width 7 or the range [-1, 1]: `env.py:282-283` only returns `robots[0].action_dim`, and
`env.py:74-75` only selects the controller. Robosuite 1.4.0 (`requirements.txt:1`) is not vendored. Its OSC_POSE
configuration sets `input_max` 1 and `input_min` -1 (`controllers/config/osc_pose.json:3-4`), and
`SingleArm.action_limits` (`robots/single_arm.py:339`) uses gripper bounds -1 and 1 at `single_arm.py:350`
concatenated with the controller limits. Those paths are outside the pinned tree and are not source citations. DRV-021 marks the sim `action.values` limit
`operator_required`, and `site-limits.example.json` supplies -1..1. The fake schema does not publish the length or
the envelope. A sim observation is checked, then its numpy arrays are converted to JSON lists without changing
their values.

The original gate on 2026-10-30 was fake-only. The notes through 2026-11-28 still described the simulator as unrun.
The first simulator run was the orchestrator measurement on 2026-11-28 (linux/arm64, loaded machine): reset 1.4-1.6 s,
the first step 5.2 s, later steps 1.4-1.7 s. Three confirmation rounds on 2026-11-29, each applied by grok-4.7,
then found the next unvalidated native value. Round 1 found 10 fidelity values unsupported. Round 2 found that a
malformed native result was still followed by another control call, that a failed reset left stepping enabled, and
that the conformance fixture's tick counts were not multiples of 25. It did not hold the package for OpenMHS issue
30. Round 3 found that a rejected sim step can publish invalid state and a failed sim reset can still permit
stepping: a list instead of a mapping, an extra top-level key, a nested NaN, and a reset that returns NaN. Over the
launcher the optional SAFE-028 check fails because the stop is software only, while the latch works. This round,
grok-4.7 on 2026-11-29, replaces those case-by-case checks with one validation path for every native value the sim
backend publishes. The present `sim.lock.json` is the record of the gate on the real simulator made after this
round. This edit did not re-run robosuite or MuJoCo.

Q1 of OpenMHS issue 30, the level of a model without contact resolution, does not apply. This model resolves
contacts (`cream_cheese.xml:10` collision box, `libero_floor_base_style.xml:29` floor plane), so the sim level
stays F1 with the contact and actuator validation gap. Q2, `timestep_ms` when a tick is a control call, does not
apply. Ticks are physics ticks, so `timestep_ms` stays the 2 ms physics timestep and the 50 ms control period stays
in the gaps.

The package is model-authored and unreviewed (`driver.lock.json` `reviewed_by` is null). No hardware was attached.
The fake backend is what this worktree checks. The first-step numba compile and the 30000 ms budget are described
above.

Tags: simulation, robosuite, mujoco, manipulation, robot, benchmark, reinforcement-learning
