# Facts and tags for gh.huggingface/lerobot-libero

Every fact cites the clone at commit `14fd6f022ff6647defc24e73563b95aa36670f43`; the same facts are written in
`driver.py` (`facts = [...]`), and the reference file is generated from the driver, not from this page.

The class contract and the sim backend share `libero-coffee-table` (`mhs://localhost/libero-coffee-table`). The
simulator model is the living-room BDDL task `Libero_Living_Room_Tabletop_Manipulation` (`libero_10` task 0,
`LIVING_ROOM_SCENE2_put_both_the_alphabet_soup_and_the_tomato_sauce_in_the_basket`,
`libero_suite_task_map.py:38-39`), not `FakeLiberoCoffeeTableManipulation`. The fake serves
`libero-coffee-table-fake`. `ControlEnv` requires a BDDL problem (`env_wrapper.py:49-59`), and the pinned BDDL
tree has no coffee-table task to construct (`bddl_generation_utils.py:411`; `bddl_base_domain.py:191-195`), so the
sim factory builds the README's default `libero_10` task 0 (`README.md:106-126`;
`libero_suite_task_map.py:38-39`). The living-room rows below describe that task. The sim backend keeps the class device id.

| fact | source | ref |
|---|---|---|
| LIBERO is designed for studying knowledge transfer in multitask and lifelong robot learning | vendor_doc | README.md:26 |
| LIBERO provides 130 tasks grouped into four task suites: LIBERO-Spatial, LIBERO-Object, LIBERO-Goal and LIBERO-100 | vendor_doc | README.md:32 |
| The README creates OffScreenRenderEnv with a 128x128 camera, calls env.seed(0) and then env.reset() | vendor_doc | README.md:119-126 |
| The README steps the environment with a seven-element zero action and unpacks obs, reward, done, info | vendor_doc | README.md:131-133 |
| The README says only a sparse reward is supported: +1 when the task is finished | vendor_doc | README.md:136 |
| The package is published as libero and requires Python >=3.8 | upstream_code | pyproject.toml:5-14 |
| The runtime pins robomimic==0.2.0, robosuite==1.4.0 and bddl==1.0.1 | upstream_code | pyproject.toml:22-24 |
| Libero_Living_Room_Tabletop_Manipulation is registered with @register_problem and subclasses BDDLBaseDomain | upstream_code | libero/libero/envs/problems/libero_living_room_tabletop_manipulation.py:11-12 |
| The living-room constructor rewrites robots to OnTheGround{name}, sets the living_room_table offsets and the living-room arena and scene XML | upstream_code | libero/libero/envs/problems/libero_living_room_tabletop_manipulation.py:13-42 |
| BDDLBaseDomain subclasses robosuite's SingleArmEnv | upstream_code | libero/libero/envs/bddl_base_domain.py:37 |
| The constructor requires bddl_file_name and robots and parses the BDDL problem from that file | upstream_code | libero/libero/envs/bddl_base_domain.py:42-45 |
| The constructor parses the BDDL problem file into parsed_problem | upstream_code | libero/libero/envs/bddl_base_domain.py:124-125 |
| _assert_problem_name requires the parsed problem name to equal the class name in lower case | upstream_code | libero/libero/envs/bddl_base_domain.py:191-195 |
| seed calls np.random.seed(seed) | upstream_code | libero/libero/envs/bddl_base_domain.py:162-163 |
| reward is 0.0, or 1.0 when _check_success returns true | upstream_code | libero/libero/envs/bddl_base_domain.py:179-189 |
| step calls the robosuite step and then replaces done with _check_success | upstream_code | libero/libero/envs/bddl_base_domain.py:800-809 |
| The living-room success check ANDs every predicate of the parsed goal_state | upstream_code | libero/libero/envs/problems/libero_living_room_tabletop_manipulation.py:136-163 |
| The base constructor defaults to camera observations (use_camera_obs=True) | upstream_code | libero/libero/envs/bddl_base_domain.py:51 |
| The base constructor default camera is agentview at 256x256 pixels | upstream_code | libero/libero/envs/bddl_base_domain.py:67-69 |
| control_freq defaults to 20 control steps per second | upstream_code | libero/libero/envs/bddl_base_domain.py:63 |
| hard_reset defaults to True in the base constructor | upstream_code | libero/libero/envs/bddl_base_domain.py:66 |
| The base constructor forwards hard_reset to robosuite | upstream_code | libero/libero/envs/bddl_base_domain.py:152 |
| _reset_internal samples the object placements and calls mujoco.mj_step1 | upstream_code | libero/libero/envs/bddl_base_domain.py:731-777 |
| get_robot_state_vector concatenates robot0_gripper_qpos, robot0_eef_pos and robot0_eef_quat | upstream_code | libero/libero/envs/bddl_base_domain.py:826-829 |
| language_instruction returns the parsed problem's language string | upstream_code | libero/libero/envs/bddl_base_domain.py:840-842 |
| The wrapper defaults to robots=[Panda] and the OSC_POSE controller | upstream_code | libero/libero/envs/env_wrapper.py:16-17 |
| The wrapper requires the BDDL file to exist and loads the controller config before building the task | upstream_code | libero/libero/envs/env_wrapper.py:43-47 |
| ControlEnv reads the BDDL problem information and builds TASK_MAPPING[problem_name] with the wrapper arguments | upstream_code | libero/libero/envs/env_wrapper.py:49-59 |
| OffScreenRenderEnv forces has_renderer False and has_offscreen_renderer True | upstream_code | libero/libero/envs/env_wrapper.py:152-161 |
| The wrapper defaults hard_reset to True | upstream_code | libero/libero/envs/env_wrapper.py:30 |
| The wrapper forwards hard_reset to the problem class | upstream_code | libero/libero/envs/env_wrapper.py:72 |
| The wrapper imports matplotlib.cm | upstream_code | libero/libero/envs/env_wrapper.py:4 |
| Importing libero.libero reads LIBERO_CONFIG_PATH or ~/.libero | upstream_code | libero/libero/__init__.py:5-8 |
| Importing libero.libero prompts for and writes a config file when it is missing | upstream_code | libero/libero/__init__.py:62-94 |
| The clone ships its own config.yaml under libero/configs | upstream_code | libero/configs/config.yaml:1 |
| The default libero_10 task 0 is a living-room tabletop task | upstream_code | libero/libero/benchmark/libero_suite_task_map.py:38-39 |
| The task BDDL file names LIBERO_Living_Room_Tabletop_Manipulation and its language instruction | upstream_code | libero/libero/bddl_files/libero_10/LIVING_ROOM_SCENE2_put_both_the_alphabet_soup_and_the_tomato_sauce_in_the_basket.bddl:1-3 |
| The setup script packages bddl_files, assets and init_files as package data | upstream_code | setup.py:18-25 |
| pyproject declares numpy, opencv-python and mujoco>=3.0.0,<3.9.0 | upstream_code | pyproject.toml:27-39 |
| OnTheGroundPanda places its base for the living_room_table workspace | upstream_code | libero/libero/envs/robots/on_the_ground_panda.py:47-52 |

## Limits

The 7-value requirement and `Limit.operator_required` apply to the sim backend alone, on the class device id
`mhs://localhost/libero-coffee-table`. The pinned clone names the default controller `OSC_POSE`
(`env_wrapper.py:17`) and the README steps a seven-element zero action (`README.md:131`), and
`BDDLBaseDomain.step` forwards that vector without clipping it (`bddl_base_domain.py:800-809`).
`scripts/get_dataset_info.py:151-154` checks that recorded dataset actions lie in [-1, 1]. That check is not
`env.step`, so the sim binding publishes `operator_required` and `site-limits.example.json` fills an illustrative
symmetric range for `mhs://localhost/libero-coffee-table`. The acceptance gate addresses its test overlay to that
same class id. The fake serves `libero-coffee-table-fake`, so that example, looked up by device id, does not bind
the fake. The fake schema stays an unbounded nonempty numeric vector.

Catalogue schema, refused as `MHS.CAPABILITY.INPUT_INVALID` rather than an envelope limit:

- `cap.world.step.v1` bounds `ticks` to 1..10000;
- `cap.world.reset.v1` bounds `seed` to a non-negative integer.

`control_freq` remains a constructor option with default 20 (`bddl_base_domain.py:63`). No timestep limit is
invented. The e-stop stays the runtime software latch. There is no native stop.

## Fidelity

The fake contract is F0, engine `libero:coffee_table_manipulation`, determinism `seeded` / `parameter`,
`timestep_ms` 0. The sim contract is F1. Its engine records MuJoCo 3.1.6 and robosuite 1.4.0 (`sim.lock.json:99`,
`sim.lock.json:145`); `pyproject.toml:23` pins `robosuite==1.4.0` and `pyproject.toml:39` allows
`mujoco>=3.0.0,<3.9.0`. Determinism is `none` / `none`: reset forwards the seed through `env_wrapper.py:133-134`
to `np.random.seed` (`bddl_base_domain.py:162-163`), and `bddl_base_domain.py:731-777` runs the reset samplers.
Those lines do not control every dependency RNG. The saved fresh-endpoint run diverged at the reset (point 0) on
both the observation and the state hash. `timestep_ms` stays 50: one protocol tick is one 20 Hz control call
(`env_wrapper.py:27,69`), nominally 25 steps of 2 ms with locked robosuite
(`robosuite/macros.py:11`, `robosuite/environments/base.py:178-184` and `:388`). The adapter does not count those
steps. The wrapper's horizon is 1000 with `ignore_done` false (`env_wrapper.py:28-29,70-71`); robosuite sets its
internal done and refuses the next call (`robosuite/environments/base.py:375-376`, `:428-429`) while
`bddl_base_domain.py:800-809` replaces the returned done with task success, and the driver publishes
`truncated` false. Camera, contact, actuator and sensor calibration and noise fidelity were unvalidated
(`env_wrapper.py:19,61` leaves `initialization_noise=None`; `bddl_base_domain.py:52` turns object observations on;
`MHS/sdk/src/mhs/simenv.py:129-135` is the launcher's OSMesa default).

On 2026-10-30 the documented fake gate passed (G1-G6 and G9 pass, G7.MAYBE_ABSENT x2 for reset and close,
G8.SAFE014_NOT_APPLICABLE, exit 0). claude-opus-5-5 accepted that gate the same day, and gpt-6 synchronized the
card rank on 2026-11-02. `driver.lock.json` names `deepseek-v4.1-flash:1017` (run `wB2-104`, 2026-10-29) as the
package author. Commit `3fef5cbdc154c78501b591d7188d8a91df7f8721` (2026-11-30 01:11:44 -0800, author Gongbo Zhang)
imported the sim backend and records Co-Authored-By Claude Fable 5.2 (`noreply@anthropic.com`). On 2026-11-30
grok-4.7, named on the first line of the fix1 log, set the shared `operator_required` binding and
`site-limits.example.json`. The saved fresh-endpoint pair diverged at reset (point 0) on the observation and the
state hash. Codex reviewed the sim contract the same day and found 8 values unsupported (4 wrong, 4 weak).
grok-4.7 applied that first correction on 2026-11-30 and put the 7-value requirement and `operator_required` on
`libero-living-room-tabletop`. On 2026-11-30 at 05:18 the sim gate failed `G6.OPERATOR_REQUIRED_OVERLAY`
(`MHS.SAFETY.LIMITS_UNSET` on an in-range seven-value step). grok-4.7 repaired it the same day in commit
`b72430c7f51c8d136150df57ca6da689fe9f7a69` (05:43:05 -0800), keeping the seven-value schema and `operator_required`
on `mhs://localhost/libero-coffee-table`. The recheck at 05:45:08 passed the sim gate; the public launcher built
the package at 05:46:58 and the joint run was JOINT-OK CL3 at 05:49:03. Reset still diverged at point 0.
`reviewed_by` stays null. The open question that applies is FID-015 (OpenMHS issue 30): `timestep_ms` when one
protocol tick is one control call. `timestep_ms` stays 50, the nominal 50 ms period of one 20 Hz control call,
nominally 25 physics steps of 2 ms with locked robosuite 1.4.0, and the adapter does not count those steps, so
FID-015's sentence that `timestep_ms` names the physics timestep is unmet. The present `sim.lock.json` is the
record of the simulator run made after those corrections and was not edited here. A confirmation review on
2026-11-30 held the package after that second round for five package defects: the description assigned the
coffee-table fake symbol to the sim, the example overlay bound the fake through the shared URI, the history omitted
the Claude Fable 5.2 co-author credit and ended before the re-record, the F0 gap said the upstream environment was
never run, and the F1 gap called actuator, contact and sensor settings dependency defaults. The review left the F1
level and the 50 ms tick in place. On 2026-11-30 a model (grok-4.7) applied this third round.

## Safety

Simulated R0 device. There is no hardware backend and no native stop; an e-stop is the runtime's software latch,
after which no step or reset is accepted until `mhs.safety.reset` clears it, and the last observation stays readable.

Tags: libero, robosuite, mujoco, manipulation, simulation, benchmark
