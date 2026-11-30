# Facts and tags for gh.princeton-robot-planning-and-learning/kindergarden

Every fact cites its source at commit `5b2dbac482142b879b48449b3fa2af63f641aed3`. The device is the TidyBot 3D robot
model `src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml`, read from the read-only clone in place. The same
facts are written into `driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this
page.

Why `tidybot.xml`: the card's entry symbols are the TidyBot task-family classes
(`src/kinder/envs/dynamic3d/task_families.py:118-155`), and the dynamic3d environment selects `TidyBotRobotEnv` for a
task whose robot type is `tidybot` (`src/kinder/envs/dynamic3d/envs.py:149-153`), which inserts `tidybot.xml` into the
task scene (`src/kinder/envs/dynamic3d/robots/tidybot_robot_env.py:257-262`). The card's models[3]
`stanford_tidybot/base_motion.xml` includes the same model (`base_motion.xml:1-2`). The card's models[2] RBY1A model
is not usable as a raw model: its included base geoms request the short default classes `visual` and `collision`
(`src/kinder/envs/dynamic3d/models/rby1a/assets/base/geoms.xml:2-6`) while the model's visual and collision classes
are defined as `rby1a/visual` and `rby1a/collision`
(`src/kinder/envs/dynamic3d/models/rby1a/rby1a_model_v1.2.xml:13-17`), so a raw MuJoCo load rejects it. The driver
serves the model the card's own environments build.

| fact | source | ref |
|---|---|---|
| KinDER is a physical reasoning benchmark for robot learning and planning | vendor_doc | README.md:7 |
| The package declares mujoco~=3.3.0 as a dependency | upstream_code | pyproject.toml:29 |
| The card's four task-family entry classes are TidyBot 3D environments | upstream_code | src/kinder/envs/dynamic3d/task_families.py:118-155 |
| The dynamic3d environment selects TidyBotRobotEnv when the task's robot type is tidybot | upstream_code | src/kinder/envs/dynamic3d/envs.py:149-153 |
| TidyBotRobotEnv.reset inserts tidybot.xml into the task scene XML | upstream_code | src/kinder/envs/dynamic3d/robots/tidybot_robot_env.py:257-262 |
| The card's base_motion scene includes tidybot.xml | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/base_motion.xml:1-2 |
| The TidyBot model is the MJCF model tidybot, compiled in radians with meshdir ../assets | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:1-2 |
| The model sets no option timestep: its two `<option>` elements name only the implicitfast integrator and the elliptic cone | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:4-5 |
| The model has three base joints: two slides (joint_x, joint_y) and a hinge (joint_th) | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:99-103 |
| The model has seven arm joints and an eight-joint 2F85 gripper coupled by a tendon and three equality constraints | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:115-282 |
| The model declares 11 actuators: three base position actuators, seven arm motors and one gripper general actuator | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:284-300 |
| The three base position actuators state no ctrlrange | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:286-288 |
| The seven arm motors state ctrlrange -200..200 for joints 1-4 and -100..100 for joints 5-7 | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:290-296 |
| The gripper general actuator states ctrlrange 0..255 | upstream_code | src/kinder/envs/dynamic3d/models/stanford_tidybot/tidybot.xml:298-299 |
| The base MuJoCo environment defines SIMULATION_TIMESTEP as 0.0005 s | upstream_code | src/kinder/envs/dynamic3d/mujoco_utils.py:27 |
| The base MuJoCo environment writes its SIMULATION_TIMESTEP into the XML option element before loading the model | upstream_code | src/kinder/envs/dynamic3d/mujoco_utils.py:774-781 |
| The RBY1A model defines its visual and collision geom default classes as rby1a/visual and rby1a/collision | upstream_code | src/kinder/envs/dynamic3d/models/rby1a/rby1a_model_v1.2.xml:13-17 |
| The RBY1A base geoms request the default classes visual and collision | upstream_code | src/kinder/envs/dynamic3d/models/rby1a/assets/base/geoms.xml:2-6 |

Limits: the driver declares none of its own. The physical bounds are the model's per-actuator `actuator_ctrlrange`,
which the MuJoCo bridge derives from the model file: the seven arm motors are `-200..200` or `-100..100`
(`tidybot.xml:290-296`) and the gripper general actuator is `0..255` (`tidybot.xml:298-299`). The three base position
actuators state no control range (`tidybot.xml:286-288`), so those three `action.ctrl` elements are
`operator_required`: a step that sets them is refused until an operator overlay bounds them. `site-limits.example.json`
supplies example bounds only (`-1..1` on each of `action.ctrl[0]`, `action.ctrl[1]` and `action.ctrl[2]`); those
numbers are not a range the model states, and a deployment replaces the file with its own `site-limits.json`. `ticks`
is bounded by the bridge's `max_ticks` (10000 by default). The device is simulated (R0); the three base controls are
`operator_required` because the model states no control range, not because of a hardware-risk rule.

Fidelity contract (`driver.py`): the class-level `fidelity` describes the **fake** backend and says F0, because the fake
does not integrate the upstream's physics. The real simulator is `fidelity_by_backend["sim"]`: engine `mujoco`, level
F1, determinism `exact` (one model, one state, no random element; the bridge records a seed that does not select the
initial state), timestep 2.0 ms, realtime factor 0, clock `lockstep`, reset `full`, snapshot and restore offered by the
bridge's integration state. The model states no `<option timestep>`, so 2.0 ms is MuJoCo's library default; the upstream
dynamic3d environment writes 0.0005 s when it composes a scene (`mujoco_utils.py:27,774-781`), and the gap list says the
task step is 0.0005 s while this driver loads the raw model. The sim gaps also say that the task scene and its objects,
rewards, goals, observations and episode limits are not served, that the three base controls are `operator_required`
and the package example overlay is not a model range, that no rendering or sensor is served, that the engine release
is the package's resolved `mujoco`, and that nothing was
compared with a real TidyBot or hardware. The fake gaps say the fake is a placeholder with no equations of motion,
contacts, constraints or actuator dynamics, does not resolve meshes or render, uses the 2.0 ms library default, and was
never the engine.

Safety: simulated R0 device. The e-stop is the runtime's software latch (the family exposes no native stop); after it no
step or reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the
state stays readable.

Tags: kinder, mujoco, mobile-manipulator, tidybot, simulation, world
