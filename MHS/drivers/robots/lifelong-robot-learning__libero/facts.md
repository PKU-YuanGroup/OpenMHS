# Facts and tags for gh.lifelong-robot-learning/libero

Every fact cites its source at commit `8f1084e3132a39270c3a13ebe37270a43ece2a01`: `vendor_doc` (a text file of the
clone such as README.md) or `upstream_code` (`path/in/clone.py:LINE`). The same facts are written into `driver.py`
(`facts = [...]`); the reference file is generated from the driver, not from this page.

The package is a direct `Driver` over `libero.libero.envs.env_wrapper:OffScreenRenderEnv` (the card's entry symbol)
because that upstream object is a BDDL-driven robosuite environment, not a bare MJCF model. This is a DEVIATION from
the card's `MujocoDriver` helper; the card's `decision` is already `direct-driver`.

The package publishes two backends: `fake` (the pure Python stand-in in `fake.py`) and `sim` (the clone's own
`OffScreenRenderEnv`). The sim factory is `driver._make_sim_env`; it builds the real class on the kitchen BDDL task,
and the gate mounts the pinned tree at `/src` for the upstream's own editable install (`README.md:59-61`), because
`setup.py:16` calls `find_packages()` and that walk finds no package for this tree (the package initializer is
`libero/libero/__init__.py:1` under a top-level directory with no `__init__.py`).

| fact | source | ref |
|---|---|---|
| ControlEnv reads the BDDL problem information and builds the robosuite task class TASK_MAPPING[problem_name] from the BDDL file | upstream_code | libero/libero/envs/env_wrapper.py:49-56 |
| OffScreenRenderEnv forces has_renderer False and has_offscreen_renderer True before it builds the ControlEnv | upstream_code | libero/libero/envs/env_wrapper.py:152-159 |
| ControlEnv.step passes the action straight to the robosuite environment | upstream_code | libero/libero/envs/env_wrapper.py:87-88 |
| ControlEnv.reset calls env.reset() until it returns and retries when the environment raises RandomizationError | upstream_code | libero/libero/envs/env_wrapper.py:90-101 |
| ControlEnv.seed delegates to env.seed(seed) | upstream_code | libero/libero/envs/env_wrapper.py:133-134 |
| BDDLBaseDomain.seed calls np.random.seed(seed) | upstream_code | libero/libero/envs/bddl_base_domain.py:162-163 |
| ControlEnv.set_init_state loads the supplied state and regenerates the observations through regenerate_obs_from_state | upstream_code | libero/libero/envs/env_wrapper.py:136-145 |
| ControlEnv.get_sim_state returns the flattened MuJoCo simulation state | upstream_code | libero/libero/envs/env_wrapper.py:118-120 |
| ControlEnv.close closes the robosuite environment | upstream_code | libero/libero/envs/env_wrapper.py:147-149 |
| ControlEnv defaults to the OSC_POSE controller | upstream_code | libero/libero/envs/env_wrapper.py:17 |
| The dataset helper raises when any demonstration action element is outside [-1, 1] | upstream_code | scripts/get_dataset_info.py:151-153 |
| ControlEnv defaults control_freq to 20 control steps per second, so one control step lasts 50 ms | upstream_code | libero/libero/envs/env_wrapper.py:27 |
| ControlEnv defaults horizon to 1000 | upstream_code | libero/libero/envs/env_wrapper.py:28 |
| The default camera names are agentview and robot0_eye_in_hand with camera heights and widths 128 | upstream_code | libero/libero/envs/env_wrapper.py:31-36 |
| BDDLBaseDomain is the robosuite SingleArmEnv task base class | upstream_code | libero/libero/envs/bddl_base_domain.py:37 |
| The task base imports the mujoco Python bindings | upstream_code | libero/libero/envs/bddl_base_domain.py:13 |
| BDDLBaseDomain.step calls super().step(action) and then reports done as _check_success() | upstream_code | libero/libero/envs/bddl_base_domain.py:800-809 |
| BDDLBaseDomain.reward returns 1.0 when _check_success() and 0.0 otherwise, scaled by reward_scale | upstream_code | libero/libero/envs/bddl_base_domain.py:179-189 |
| BDDLBaseDomain._assert_problem_name requires the parsed problem name to equal the class name in lower case | upstream_code | libero/libero/envs/bddl_base_domain.py:191-195 |
| The robosuite observation vector of LIBERO concatenates robot0_gripper_qpos, robot0_eef_pos and robot0_eef_quat | upstream_code | libero/libero/envs/bddl_base_domain.py:828 |
| The README example constructs OffScreenRenderEnv from a BDDL file, seeds and resets it, sets an initial state, and steps a seven-element action that returns (obs, reward, done, info) | upstream_code | README.md:116-130 |
| The Libero_Kitchen_Tabletop_Manipulation problem class is registered with register_problem and extends BDDLBaseDomain | upstream_code | libero/libero/envs/problems/libero_kitchen_tabletop_manipulation.py:11-12 |
| The kitchen BDDL file defines the problem LIBERO_Kitchen_Tabletop_Manipulation and its language instruction | upstream_code | libero/libero/bddl_files/libero_10/KITCHEN_SCENE3_turn_on_the_stove_and_put_the_moka_pot_on_it.bddl:1-3 |
| The clone pins robosuite 1.4.0 and bddl 1.0.1 as its simulation and BDDL dependencies | upstream_code | requirements.txt:10-11 |
| setup.py installs only the find_packages() packages and declares install_requires=[] | upstream_code | setup.py:16-17 |
| The README installs the checkout with pip install -e . | vendor_doc | README.md:59-61 |
| Importing libero.libero reads LIBERO_CONFIG_PATH or ~/.libero | upstream_code | libero/libero/__init__.py:5-8 |
| Importing libero.libero prompts for and writes a config file when config.yaml is missing | upstream_code | libero/libero/__init__.py:62-94 |
| The clone ships its own config.yaml under libero/configs | upstream_code | libero/configs/config.yaml:1 |
| ControlEnv defaults hard_reset to True | upstream_code | libero/libero/envs/env_wrapper.py:30 |
| ControlEnv forwards hard_reset to the robosuite task constructor | upstream_code | libero/libero/envs/env_wrapper.py:72 |
| BDDLBaseDomain defaults hard_reset to True | upstream_code | libero/libero/envs/bddl_base_domain.py:66 |
| BDDLBaseDomain forwards hard_reset to SingleArmEnv | upstream_code | libero/libero/envs/bddl_base_domain.py:152 |
| BDDLBaseDomain._reset_internal samples the object placements and calls mujoco.mj_step1 | upstream_code | libero/libero/envs/bddl_base_domain.py:731-777 |
| DIR_PATH is the directory of the imported module | upstream_code | libero/libero/envs/bddl_base_domain.py:24 |
| BDDLBaseDomain resolves its custom asset directory as DIR_PATH/../assets | upstream_code | libero/libero/envs/bddl_base_domain.py:122 |

## Limits

The shared class field declares no live OSC_POSE bound, so the fake completes a zero action and an action element
of 1.1. The sim backend's served model marks `cap.world.step.v1` `action.values` `Limit.operator_required`. The
pinned clone states no live OSC_POSE input bound: `env_wrapper.py:17` names the controller, `:47` loads it from
robosuite, and `:87-88` forwards the action. `scripts/get_dataset_info.py:151-153` raises when a recorded
demonstration action element is outside [-1, 1]; that check is not the live input bound.
`site-limits.example.json` fills `mhs://localhost/libero`, `cap.world.step.v1`, `action.values` with example
operator values -1 and 1 so a sim gate can fill the operator-required path. Those numbers are operator values,
not a device bound. The in-memory fake tests do not load that file. The catalogue class still bounds `ticks`
(1 to 10000) and `seed` (at least 0) as input-schema checks (`MHS.CAPABILITY.INPUT_INVALID`).

## Fidelity contract

The class-level `fidelity` describes the **fake**: engine `custom:libero offscreen pure-Python fake (no physics)`,
level `F0` (a placeholder that does not integrate the upstream physics), determinism `seeded` with `seed_control`
`parameter`, `timestep_ms` 50.0 (one driver tick is one control step, the clone's default `control_freq` 20 at
`env_wrapper.py:27`), `realtime_factor` 0, clock `lockstep`, reset `full`, `snapshot_restore` false, and eight
`gaps`. The gaps disclose that the fake is not MuJoCo/robosuite, that the task reward and success predicate are not
modelled, that the camera images (128 x 128 x 3 per camera) are **NOT COVERED** and only the low-dimensional
observation members are returned, that the fake's nine-number state is not the MuJoCo qpos layout, and that
snapshot/restore and rendering are not bound.

`fidelity_by_backend["sim"]` is the real environment's F1 contract: MuJoCo 3.1.6 and robosuite 1.4.0
(`sim.lock.json:65,82`; the clone imports MuJoCo and subclasses `SingleArmEnv` at `bddl_base_domain.py:13,37`).
Determinism is `none` / `none`. The saved run's nine compact observations and hashes agreed, and only the cited
samplers' RNG routing was established (`bddl_base_domain.py:162-163,731-777`,
`regions/base_region_sampler.py:80-107,179-182`, `regions/object_property_sampler.py:99,117`). Those lines do not
cover robosuite's reset samplers or the observables updated inside `env.step`. One protocol tick is one 20 Hz
`env.step`, 50 ms (`env_wrapper.py:27`, forwarded at `:69`), nominally 25 steps of 2 ms
(`SIMULATION_TIMESTEP` 0.002 at
https://github.com/ARISE-Initiative/robosuite/blob/v1.4.0/robosuite/macros.py#L9-L11
and the step loop at
https://github.com/ARISE-Initiative/robosuite/blob/v1.4.0/robosuite/environments/base.py#L386-L393).
The inner steps are not counted and the step output counts calls. Reset is full and snapshot/restore is false.
Its gaps disclose the camera and object observables this driver does not publish, the `hard_reset=False` reset
lifecycle (`env_wrapper.py:30,72`; `bddl_base_domain.py:66,152`), Mesa OSMesa software rendering, and that no
recorded upstream trajectory was compared. `driver.fidelity_for(backend)` selects the contract of the backend
actually opened; the gate's `sim` manifest therefore does not publish the fake's F0 contract.

On 2026-10-30 the documented fake-only gate passed. `driver.lock.json` records `authored_by`
deepseek-v4.1-flash:1017 on that date, and the model review of that date (claude-opus-5-5) accepted the package
with no sim backend. On 2026-11-28 the DeepSeek run deepseek-v4.1-flash:1017 wrote `fidelity_by_backend["sim"]`
and the sim factory. On 2026-11-30 the first real simulator run was recorded: the saved joint report shows the
device served and the nine compact observations and hashes agreed. The same day grok-4.7's limit attempt cited
`scripts/get_dataset_info.py:151-153` as a live [-1, 1] bound; the fix1 log's first line names that model. The
Codex review of 2026-11-30 rejected that cited limit: it found 3 values unsupported and 2 weak. grok-4.7 applied
that first correction round. A second round the same day put `Limit.operator_required` on the shared
`action.values` field and described the contact parameters as robosuite defaults. The confirmation review of
2026-11-30 then held the package for defects of the package itself: the shared field makes the fake reject a
zero action with `LIMITS_UNSET` and, with the example overlay, reject 1.1, while the original in-memory fake
completed both; the history credited Claude Fable 5.2 with the sim declaration and kept a private archive path;
the served gap called the contact parameters robosuite defaults, while the selected kitchen arena sets its own
collision friction (`kitchen_arena.py:31` and `:86`). `sim.lock.json` is the record of the simulator run made
after the corrections. grok-4.7 applied this third round: `operator_required` is scoped to the sim backend, the
fake again declares no action Limit, and the gap names the parameters of the configured LIBERO task. The open
question that applies is `timestep_ms` when a tick is a control call (FID-015; OpenMHS issue 30). `timestep_ms`
stays 50, the control period, and the 2 ms physics step is in the sim gaps, so FID-015's sentence that
`timestep_ms` names the physics timestep is unmet. The question of a level for a model without contact resolution
does not apply: the sim contract stays F1, and actuator, contact and sensor parameters are those of the
configured LIBERO task and are not identified against a physical arm.

## Safety

Simulated R0 device. The e-stop is the runtime's software latch: there is no native stop and no hardware backend, so
after an e-stop no step or reset is accepted until `mhs.safety.reset` clears the latch, and the state stays readable.
No hardware was attached, no hardware backend is declared, and this package is model-authored and unreviewed
(`driver.lock.json` `reviewed_by` is null).

## Coverage of the upstream interface

Served: `cap.world.reset.v1` (optional seed; calls `env.seed(seed)` and `env.reset()`), `cap.world.step.v1` (one
control step per tick; seven OSC_POSE action values, with no live bound on the fake and `action.values`
operator-required on the sim backend; output observation,
reward, terminal flags, tick and state hash) and the world resource (`observation`, `reward`, `terminated`,
`truncated`, `tick`, `episode`, `seed`). The fake does not model the BDDL task predicate or the success reward: it
always returns reward 0.0 and done false. The sim backend returns the task reward and success.
`BDDLBaseDomain.reward` returns 1.0 when `_check_success()` and 0.0 otherwise (`bddl_base_domain.py:179-189`), and
`BDDLBaseDomain.step` sets `done` to `_check_success()` (`bddl_base_domain.py:800-809`). The driver publishes that
reward and `done` as `terminated` and always returns `truncated=False` (`driver.py:438-451`). Robosuite still
enforces its internal horizon: `step` raises when `self.done` is already set
(https://github.com/ARISE-Initiative/robosuite/blob/v1.4.0/robosuite/environments/base.py#L375-L376) and
`_post_action` sets that flag from the horizon
(https://github.com/ARISE-Initiative/robosuite/blob/v1.4.0/robosuite/environments/base.py#L428-L429); the wrapper
defaults `horizon` to 1000 (`env_wrapper.py:28`). NOT COVERED on both backends: the camera arrays, the full MuJoCo
state, rendering and snapshot/restore. The `sim` backend is `driver._make_sim_env`: on the gate it adds the pinned
tree mounted at `/src` (`editable.txt`) to the import path, the operation the upstream's own `pip install -e .`
(`README.md:59-61`) performs, and constructs the clone's `OffScreenRenderEnv` (`env_wrapper.py:152-161`) on the
kitchen BDDL task with the constructor's `hard_reset` option (`env_wrapper.py:30`, forwarded at `:72` and
`bddl_base_domain.py:152`). `sim.lock.json` is the record of the simulator run made after the corrections.

Tags: libero, robosuite, mujoco, simulation, manipulation, reinforcement-learning
