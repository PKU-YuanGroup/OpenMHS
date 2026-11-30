# Facts and tags for gh.huggingface/lerobot-libero

Every fact cites the clone at commit `14fd6f022ff6647defc24e73563b95aa36670f43`; the same facts are written in
`driver.py` (`facts = [...]`), and the reference file is generated from the driver, not from this page.

The package serves the card's fourth entry symbol, `Libero_Living_Room_Tabletop_Manipulation`, with the package's
documented environment: the README's default `libero_10` task 0 (`README.md:106-126`). The card's first entry symbol,
`Libero_Coffee_Table_Manipulation`, is registered in the clone but has no BDDL task in the pinned tree; that class
asserts its parsed problem name equals its own class name (`bddl_base_domain.py:191-195`), so it cannot be built from
a shipped task and authoring one is not a permitted sim-backend change.

| fact | source | ref |
|---|---|---|
| LIBERO is designed for studying knowledge transfer in multitask and lifelong robot learning | vendor_doc | README.md:26 |
| LIBERO provides 130 tasks grouped into four task suites: LIBERO-Spatial, LIBERO-Object, LIBERO-Goal and LIBERO-100 | vendor_doc | README.md:32 |
| The README creates OffScreenRenderEnv with a 128x128 camera, calls env.seed(0) and then env.reset() | vendor_doc | README.md:119-126 |
| The README steps the environment with a seven-element zero action and unpacks obs, reward, done, info | vendor_doc | README.md:131-133 |
| The README says only a sparse reward is supported: +1 when the task is finished | vendor_doc | README.md:136 |
| The package is published as libero and requires Python >=3.8 | upstream_code | pyproject.toml:5-14 |
| The runtime pins robomimic==0.2.0, robosuite==1.4.0 and bddl==1.0.1 | upstream_code | pyproject.toml:22-24 |
| The entry class is registered with @register_problem and subclasses BDDLBaseDomain | upstream_code | libero/libero/envs/problems/libero_living_room_tabletop_manipulation.py:11-12 |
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

`cap.world.step.v1` `action.values` is `Limit.operator_required`. The pinned clone names the default controller
`OSC_POSE` (`env_wrapper.py:17`) and the README steps a seven-element zero action (`README.md:131`), and
`BDDLBaseDomain.step` forwards that vector without clipping it (`bddl_base_domain.py:800-809`).
`scripts/get_dataset_info.py:151-154` checks that recorded dataset actions lie in [-1, 1]. That check is not
`env.step`, so it is not declared as a device bound. `site-limits.example.json` fills an illustrative symmetric
range for the conformance probe. The runtime enforces the overlay. The fake does not clamp it.

Catalogue schema, refused as `MHS.CAPABILITY.INPUT_INVALID` rather than an envelope limit:

- `cap.world.step.v1` bounds `ticks` to 1..10000;
- `cap.world.reset.v1` bounds `seed` to a non-negative integer.

`control_freq` remains a constructor option with default 20 (`bddl_base_domain.py:63`). No timestep limit is
invented. The e-stop stays the runtime software latch. There is no native stop.

## Fidelity

The driver publishes `fidelity` F0 for the `fake` backend (the physics-free placeholder) and
`fidelity_by_backend["sim"]` F1 for the real simulator. The sim backend builds the clone's own `OffScreenRenderEnv`
(`libero/libero/envs/env_wrapper.py:152-161`, the README environment at `README.md:119-124`) on the README's
`libero_10` task 0 (`libero/libero/benchmark/libero_suite_task_map.py:38-39`); the wrapper resolves
`TASK_MAPPING[problem_name]` and builds `Libero_Living_Room_Tabletop_Manipulation`
(`libero/libero/envs/problems/libero_living_room_tabletop_manipulation.py:11-12`, `env_wrapper.py:49-59`) with the
wrapper's `Panda` / `OSC_POSE` defaults (`env_wrapper.py:16-17`), its 128x128 offscreen cameras
(`env_wrapper.py:31-36`, `:152-161`) and the constructor's own `hard_reset=False` option (`env_wrapper.py:30,72`;
`bddl_base_domain.py:66,152`), so a reset reuses the compiled MuJoCo model and OSMesa context. The reset still runs
robosuite's `sim.reset()` and `_reset_internal`, which samples the object placements and calls `mujoco.mj_step1`
(`bddl_base_domain.py:731-777`). Seed control is `np.random.seed` (`bddl_base_domain.py:162-163`), one tick is one
control step of `control_freq` 20 (50 ms, `bddl_base_domain.py:63`), and no rollout was compared with the real
simulator here.

## Safety

Simulated R0 device. There is no hardware backend and no native stop; an e-stop is the runtime's software latch,
after which no step or reset is accepted until `mhs.safety.reset` clears it, and the last observation stays readable.

Tags: libero, robosuite, mujoco, manipulation, simulation, benchmark
