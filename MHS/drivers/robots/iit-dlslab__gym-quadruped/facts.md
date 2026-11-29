# Facts and tags for gh.iit-dlslab/gym-quadruped

Every fact cites a source at commit `097a8d649ae2232d3c0ed5eb83dc0e4f77483019`. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page. The clone is
read-only and was not imported or installed.

| fact | source | ref |
|---|---|---|
| The upstream environment class is gym_quadruped.quadruped_env:QuadrupedEnv, a gymnasium.Env | upstream_code | gym_quadruped/quadruped_env.py:71 |
| QuadrupedEnv is constructed from a robot name and defaults to the flat scene, the default observation names, sim_dt 0.002 s, the forward velocity command of 0.5 m/s and 0.0 rad/s, ground friction 1.0 and the leg order FL, FR, RL, RR | upstream_code | gym_quadruped/quadruped_env.py:85-99 |
| The default observations are qpos, qvel, tau_ctrl_setpoint, feet_pos:base and feet_vel:base | upstream_code | gym_quadruped/quadruped_env.py:80 |
| The observation space is a gymnasium Dict of Box bounds built from the model's joint ranges and actuator control ranges | upstream_code | gym_quadruped/utils/quadruped_utils.py:250-326 |
| The action space is a gymnasium Box of shape (mjModel.nu,): one torque per actuator. Its low and high are built from actuator_forcerange and actuator_forcelimited so that both branches are infinite | upstream_code | gym_quadruped/quadruped_env.py:224-235 |
| The go2 model sets compiler autolimits, so a stated motor ctrlrange is the actuator control limit | upstream_code | gym_quadruped/robot_model/go2/go2.xml:2 |
| The go2 default motor ctrlrange is -23.7 to 23.7; the knee class overrides the motor ctrlrange to -45.43 to 45.43, and the abduction and hip classes inherit the default motor | upstream_code | gym_quadruped/robot_model/go2/go2.xml:10-24 |
| The go2 actuators are twelve motors in order FL, FR, RL, RR, and each leg is hip (class abduction), thigh (class hip) and calf (class knee) | upstream_code | gym_quadruped/robot_model/go2/go2.xml:248-261 |
| The constructor resolves robot_model/scene_<scene>.xml and the procedural utils/mujoco/assets from its own package directory | upstream_code | gym_quadruped/quadruped_env.py:150-155 |
| The constructor writes the composed scene to utils/mujoco/assets/<robot>-<scene>.xml beside the package and loads that file with MjModel.from_xml_path | upstream_code | gym_quadruped/quadruped_env.py:167-170 |
| When robot_model/scene_<scene>.xml is absent (flat), generate_terrain parses the procedural utils/mujoco/assets/scene_flat.xml | upstream_code | gym_quadruped/utils/mujoco/terrain.py:318-358 |
| The go2 robot configuration uses robot_model/go2/go2.xml and a hip height of 0.28 m | upstream_code | gym_quadruped/robot_cfgs.py:43-44 |
| The simulation timestep is the sim_dt constructor argument and is assigned to mjModel.opt.timestep | upstream_code | gym_quadruped/quadruped_env.py:182-183 |
| A step writes the action to mjData.ctrl, advances MuJoCo with one mj_step and then steps every configured sensor | upstream_code | gym_quadruped/quadruped_env.py:279-284 |
| A step returns the observation, reward, terminated, truncated and info; info carries time, step_num and invalid_contacts | upstream_code | gym_quadruped/quadruped_env.py:287-300 |
| The reward is the constant 0 | upstream_code | gym_quadruped/quadruped_env.py:1147-1150 |
| An episode terminates on an invalid contact or on leaving the terrain bounds; step never truncates | upstream_code | gym_quadruped/quadruped_env.py:292-296 |
| A random reset adds white noise of +-20 degrees to joint positions and +-0.5 to joint velocities around the model keyframe, with an options angle_sweep override for the position amplitude | upstream_code | gym_quadruped/quadruped_env.py:352-360 |
| reset(seed) seeds numpy's global random generator | upstream_code | gym_quadruped/quadruped_env.py:348-349 |
| reset returns the observation dictionary from _get_obs() | upstream_code | gym_quadruped/quadruped_env.py:416 |
| A reset randomizes the ground tangential friction coefficient from the configured ground_friction_coeff range | upstream_code | gym_quadruped/quadruped_env.py:412-414 |
| close() closes the viewer if one was opened and clears it | upstream_code | gym_quadruped/quadruped_env.py:880-885 |

Backends: the upstream registers no Gymnasium id (the clone has no `register(...)` call) and its README constructs
`QuadrupedEnv` directly (README.md:15-27), so `env_id` and `env_module` are unset. The `fake` backend is the package's
own pure Python stand-in (`.fake:FakeQuadrupedEnv`); the `sim` backend is the callable `_build_sim_env`, which imports
`gym_quadruped.quadruped_env:QuadrupedEnv` (quadruped_env.py:71) and constructs it with `robot='go2'` and
`scene='flat'` (quadruped_env.py:85-99). The import is inside the factory, so the fake backend does not need the
upstream stack. The constructor resolves its scene and model files from its own package directory and writes the
composed scene to `utils/mujoco/assets/<robot>-<scene>.xml` there (quadruped_env.py:150-170). The factory does not
redirect that write. The flat scene is the procedural `utils/mujoco/assets/scene_flat.xml` because
`robot_model/scene_flat.xml` does not exist (terrain.py:318-358). The `sim` entry is a callable, so the lock's
string entry (`fake` only) is unchanged and G2 compares a lock only when every declared entry is a string.

Limits: `cap.world.step.v1.ticks` is 1 to 10000 (the family's `max_ticks`). The Gymnasium action Box is unbounded as
written (quadruped_env.py:224-235), so the bridge derives no `action.values` rule. The driver declares that path from
the go2 motor `ctrlrange` the deployed model states: hip and thigh -23.7 to 23.7 (go2.xml:10, classes abduction and
hip inherit the default motor) and calf -45.43 to 45.43 (go2.xml:24, class knee), in actuator order FL, FR, RL, RR
(go2.xml:248-261). `compiler autolimits` is set (go2.xml:2). A step writes the action to `mjData.ctrl` and calls
`mj_step` (quadruped_env.py:279-281). The fake's Box stays unbounded with the same length and order. No limit is
`operator_required`.

Fidelity contract (`driver.py`, `fidelity = {...}`): engine `mujoco:gym_quadruped.QuadrupedEnv(go2, flat)`, level F1
(rigid-body dynamics with contacts), determinism `seeded` with `seed_control` `parameter`, timestep 2.0 ms (the
`sim_dt` default 0.002 s, quadruped_env.py:90 and :183), `realtime_factor` 0, clock `lockstep`, reset `full`, no
snapshot and restore (the environment exposes no get_state/set_state). The gaps say what is not modelled: F2 is not
claimed, the fake has no contacts or actuator model and never terminates, no physical quadruped is modelled, and the
fake was not compared with the upstream simulator.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state
stays readable.

Tags: quadruped, legged-locomotion, mujoco, reinforcement-learning, simulation, gymnasium
