# Facts and tags for gh.princeton-robot-planning-and-learning/kindergarden

Every fact cites its source at commit `5b2dbac482142b879b48449b3fa2af63f641aed3`. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

The served model is the standalone file `src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml` under
device `tidybot`. `TidyBotRobotEnv.reset` inserts that file (`tidybot_robot_env.py:257-262`). Both backends open
it. The raw RBY1A file is not `model_path`: included base geoms request the classes `visual` and `collision`
(`assets/base/geoms.xml:2-6`) while the model defines `rby1a/visual` and `rby1a/collision`
(`rby1a_model_v1.2.xml:13-17`). `_rename_elements_recursively` (`robots/base.py:55-74`) prefixes name attributes.
`_insert_robot_into_xml` (`robots/base.py:120-138`) rewrites `meshdir` and include paths and does not map those
geom classes. `RBY1ARobotEnv` inserts the raw file (`rby1a_robot_env.py:104-108`).

| fact | source | ref |
|---|---|---|
| KinDER is a physical reasoning benchmark for robot learning and planning | vendor_doc | README.md:7 |
| The package declares mujoco~=3.3.0 as a dependency | upstream_code | pyproject.toml:29 |
| The card's four task-family entry classes subclass TidyBot3DEnv | upstream_code | src/kinder/envs/dynamic3d/task_families.py:118-147 |
| The dynamic3d env selects TidyBotRobotEnv or RBY1ARobotEnv from the task robot type | upstream_code | src/kinder/envs/dynamic3d/envs.py:149-153 |
| TidyBotRobotEnv.reset inserts tidybot.xml into the task scene XML | upstream_code | src/kinder/envs/dynamic3d/robots/tidybot_robot_env.py:257-262 |
| The card's base_motion scene includes tidybot.xml | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/base_motion.xml:1-2 |
| The TidyBot model is the MJCF model tidybot, compiled in radians with meshdir ../assets | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:1-2 |
| The model sets no option timestep: its two option elements name only the implicitfast integrator and the elliptic cone | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:4-5 |
| The model has three base joints: joint_x, joint_y and joint_th | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:99-103 |
| The model has seven arm joints, joint_1 through joint_7 | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:118-154 |
| The 2F85 gripper has eight joints | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:168-229 |
| A tendon and three equality constraints couple the gripper | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:270-282 |
| The model declares 11 actuators | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:284-300 |
| The three base position actuators state no ctrlrange | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:286-288 |
| The seven arm motors state ctrlrange -200..200 for joints 1-4 and -100..100 for joints 5-7 | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:290-296 |
| The gripper general actuator states ctrlrange 0..255 | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:298-299 |
| The TidyBot model defines base, gen3 and gripper collision geom classes | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:7-20 |
| The TidyBot model excludes named body pairs from contact | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:261-268 |
| The example base_motion scene adds a floor plane and a free cube | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/base_motion.xml:19-25 |
| TidyBot3DConfig defaults control_frequency to 10 | upstream_code | src/kinder/envs/dynamic3d/envs.py:60 |
| The environment constructor forwards control_frequency to the robot | upstream_code | src/kinder/envs/dynamic3d/envs.py:190-192 |
| The base MuJoCo environment defines SIMULATION_TIMESTEP as 0.0005 s | upstream_code | src/kinder/envs/dynamic3d/mujoco_utils.py:27 |
| A task step holds one action across the physics substeps of one control period | upstream_code | src/kinder/envs/dynamic3d/mujoco_utils.py:152-180 |
| The base MuJoCo environment writes SIMULATION_TIMESTEP into the XML option element before load | upstream_code | src/kinder/envs/dynamic3d/mujoco_utils.py:774-781 |
| The RBY1A model defines geom classes rby1a/visual and rby1a/collision | upstream_code | src/kinder/envs/dynamic3d/models/rby1a/rby1a_model_v1.2.xml:13-17 |
| The RBY1A base geoms request the classes visual and collision | upstream_code | src/kinder/envs/dynamic3d/models/rby1a/assets/base/geoms.xml:2-6 |
| RBY1ARobotEnv inserts the raw rby1a_model_v1.2.xml | upstream_code | src/kinder/envs/dynamic3d/robots/rby1a_robot_env.py:104-108 |
| _rename_elements_recursively prefixes name attributes with the robot name | upstream_code | src/kinder/envs/dynamic3d/robots/base.py:55-74 |
| _insert_robot_into_xml rewrites meshdir and relative include paths | upstream_code | src/kinder/envs/dynamic3d/robots/base.py:120-138 |

## Limits

The driver declares none of its own. On the served TidyBot file the bridge takes each actuator's control range
from the model. The three base position actuators state no ctrlrange (`tidybot.xml:286-288`), so those controls
are operator-required until a site overlay narrows them. The seven arm motors are -200..200 or -100..100
(`tidybot.xml:290-296`) and the gripper general actuator is 0..255 (`tidybot.xml:298-299`). `ticks` is bounded
by the bridge's `max_ticks` (10000 by default). The device is simulated (R0).

`site-limits.example.json` lines 6-26 supply example operator bounds, -1..1, for `action.ctrl[0]`,
`action.ctrl[1]` and `action.ctrl[2]` on `mhs://localhost/tidybot`. Those numbers are not a range the model
states.

## Fidelity

The class-level contract describes the fake as deployed: engine `mujoco`, level F0, determinism `exact` with
`seed_control` `none`, timestep 2.0 ms, realtime factor 0, clock `lockstep`, reset `full`, snapshot and restore
true. The 2.0 ms figure is the stand-in's placeholder. The TidyBot file states no option timestep
(`tidybot.xml:4-5`).

`fidelity_by_backend["sim"]` is the same raw TidyBot file, loaded by the real engine. Engine `mujoco`, level F1,
determinism `exact` / `none`, the same 2.0 ms timestep, lockstep clock, full reset, snapshot and restore true.
The notes cite `tidybot.xml:1-5,261-304` and `MHS/sdk/src/mhs/bridge/mujoco.py:522-529,546-569`, and they are
scoped to MuJoCo 3.3.7 (`sim.lock.json:63`). A saved rollout of that raw model agreed at nine points. The bridge
restores defaults and steps without using the seed.

The standalone model advances one 2 ms MuJoCo step per protocol tick. The unserved task wrapper defaults to a
100 ms control period of 200 × 0.5 ms (`mujoco_utils.py:27,152-180,774-781`; `envs.py:60,190-192`). Raw TidyBot
has collision geometry and body exclusions (`tidybot.xml:7-20,261-268`). The floor and the cube in the example
task scene are absent (`base_motion.xml:19-25`). The tested engine release is MuJoCo 3.3.7 (`sim.lock.json:63`);
`pyproject.toml:29` states `mujoco~=3.3.0`.

## History

2026-10-30, the original fake-only gate. It passed on the fake backend (evidence `contract_checked`). The package
served the RBY1A model under `rby1a`. `driver.lock.json` records `authored_by` deepseek-v4.1-flash:1017, run
wB2-006, date 2026-10-29, and `reviewed_by` null. The claude-opus-5-5 review of that day accepted the package and
changed no file. No hardware was attached.

2026-11-02, gpt-6 accepted the shared MuJoCo checkpoint v2 migration and regenerated the declared checkpoint field.
No native runtime of this package was claimed that day.

2026-11-30, the simulator record. Claude Fable 5.2 wrote `fidelity_by_backend["sim"]`; the commit that added it is
co-authored by Claude Fable 5.2. That edit served `tidybot.xml` on both backends. `sim.lock.json` is the record of
the gate on the real simulator (`checked_at` at `sim.lock.json:121`). A saved run of the raw model agreed at nine
points.

2026-11-30, the grok-4.7 envelope fix. The earlier run returned a step rejection (`MHS.SAFETY.LIMITS_UNSET`) and
had `timed_out=false`. `site-limits.example.json:6-26` supplies the three operator bounds that `tidybot.xml:286-288`
omits. The fix admits the same native step and does not extend a deadline.

2026-11-30, Codex review. An independent review found 5 values unsupported. grok-4.7 applied the corrections
(`reviewed_by` stays null). Those corrections stay: the fake timestep is a placeholder, one protocol tick of the
raw model is one 2 ms MuJoCo step rather than the unserved 100 ms control period, the sim level is F1 because the
raw model has collision geometry and body exclusions, and the floor and cube of the example scene are absent.

2026-11-30, grok-4.7 pointed `model_path` back at standalone `tidybot.xml` so the real loader compiles the file
the simulator already ran; a model made that edit.

## Safety

Simulated R0 device. The e-stop is the runtime's software latch (the family exposes no native stop); after it no
step or reset is accepted until `mhs.safety.reset` clears the latch, and the state stays readable.

Tags: kinder, mujoco, mobile-manipulator, tidybot, simulation, world
