# Facts and tags for gh.mani-skill/maniskill

Every fact cites its source at commit `62ff3a5896b4d5b4cf0ac4c8d79afe600c9404a3`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md, or a PDF page as `docs/manual.pdf:PAGE`) or
`upstream_code` (`path/in/clone.py:LINE`). The same facts are in `facts = [Fact(text, source=..., ref=...)]` in
`driver.py`; `reference.json` and `REFERENCE.md` are generated from the driver, not from this page.

Tags: `mani-skill`, `trifinger`, `rotate-cube`, `reinforcement-learning`, `simulation`, `gymnasium`.

| fact | source | ref |
|---|---|---|
| TriFingerRotateCubeLevel0-v1 is registered with max_episode_steps=250 | upstream_code | `mani_skill/envs/tasks/rotate_cube.py:351` |
| The task's default robot is "trifingerpro" | upstream_code | `mani_skill/envs/tasks/rotate_cube.py:57` |
| TriFingerPro's active joint list names the nine finger joints: base-to-upper, upper-to-middle and middle-to-lower for each of the 0, 120 and 240 degree fingers | upstream_code | `mani_skill/agents/robots/trifingerpro/trifingerpro.py:42-56` |
| The controller configs list pd_joint_delta_pos first | upstream_code | `mani_skill/agents/robots/trifingerpro/trifingerpro.py:144-145` |
| A control_mode of None selects the first supported control mode | upstream_code | `mani_skill/agents/base_agent.py:106-109` |
| The pd_joint_delta_pos controller bounds each joint delta to -0.1 to 0.1 and applies it as a delta | upstream_code | `mani_skill/agents/robots/trifingerpro/trifingerpro.py:103-110` |
| PDJointPosControllerConfig normalises the action space by default | upstream_code | `mani_skill/agents/controllers/pd_joint_pos.py:131` |
| A normalised action space is Box(-1, 1) with the shape of the controller's joint action space | upstream_code | `mani_skill/utils/gym_utils.py:110-112` |
| The environment's action space is the agent controller's action space and the single action space is its unbatched form | upstream_code | `mani_skill/agents/base_agent.py:298-320` |
| The task's size parameter is 0.065 m and its goal_radius is 0.02 m | upstream_code | `mani_skill/envs/tasks/rotate_cube.py:39-44` |
| Success requires the object-to-goal position distance below 0.02 m and the quaternion difference below 0.1 rad | upstream_code | `mani_skill/envs/tasks/rotate_cube.py:224-230` |
| The dense reward is clamped to -15 to 15 and set to 15 on success | upstream_code | `mani_skill/envs/tasks/rotate_cube.py:340-341` |
| The normalised dense reward is dense/(2*15)+0.5, so it lies in 0 to 1 | upstream_code | `mani_skill/envs/tasks/rotate_cube.py:344-347` |
| The supported reward modes are normalized_dense, dense, sparse and none, in that order | upstream_code | `mani_skill/envs/sapien_env.py:128` |
| A reward_mode of None selects the first supported reward mode | upstream_code | `mani_skill/envs/sapien_env.py:298-300` |
| The simulation runs at sim_freq 100 Hz and control_freq 20 Hz; every control step contains sim_freq/control_freq simulation steps | upstream_code | `mani_skill/utils/structs/types.py:83-86` |
| The control timestep is 1/control_freq and the simulation timestep is 1/sim_freq | upstream_code | `mani_skill/envs/sapien_env.py:474-482` |
| The supported observation modes start with state | upstream_code | `mani_skill/envs/sapien_env.py:124` |
| An obs_mode of None selects the first supported observation mode | upstream_code | `mani_skill/envs/sapien_env.py:284-286` |
| A state observation is the agent's proprioception plus the task's extra observations | upstream_code | `mani_skill/envs/sapien_env.py:547-552` |
| The default proprioception is the robot's qpos and qvel, plus a controller state when it is non-empty | upstream_code | `mani_skill/agents/base_agent.py:339-347` |
| The RotateCube task adds goal_pos, goal_q, obj_p and obj_q to the extra observation | upstream_code | `mani_skill/envs/tasks/rotate_cube.py:253-263` |
| A state observation is flattened with flatten_state_dict before it is returned | upstream_code | `mani_skill/envs/sapien_env.py:536-539` |
| Importing mani_skill.envs.tasks.rotate_cube runs the decorator at mani_skill/envs/tasks/rotate_cube.py:351, whose gym.register call is mani_skill/utils/registration.py:242-249 | upstream_code | `mani_skill/utils/registration.py:242-249` |
| mani_skill/__init__.py:70 runs from .envs import *, so importing the registration module loads the envs package | upstream_code | `mani_skill/__init__.py:70` |
| The environment constructor defaults num_envs to 1 and sim_backend to auto | upstream_code | `mani_skill/envs/sapien_env.py:191-210` |
| sim_backend auto selects physx_cpu when num_envs is 1 | upstream_code | `mani_skill/envs/sapien_env.py:232-236` |
| physx_cpu builds sapien.Device("cpu") and torch.device("cpu") | upstream_code | `mani_skill/envs/utils/system/backend.py:58-60` |
| The Linux install requires sapien>=3.0.3 | upstream_code | `setup.py:50` |
| render_backend "none" sets the render device to None | upstream_code | `mani_skill/envs/utils/system/backend.py:87-88` |
| BaseEnv imports sapien.render and sapien.utils.viewer.control_window at module scope | upstream_code | `mani_skill/envs/sapien_env.py:10-13` |
| With render_backend none the scene creates no RenderSystem | upstream_code | `mani_skill/envs/sapien_env.py:1216-1224` |
| Sensors are set up only when the scene can render, and the viewer opens only for render_mode human | upstream_code | `mani_skill/envs/sapien_env.py:749-751` |
| The TriFingerPro URDF declares the finger materials | upstream_code | `mani_skill/assets/robots/trifinger/trifingerpro.urdf:16-29` |
| The table URDF declares a material and assigns it to the table visual | upstream_code | `mani_skill/assets/robots/trifinger/table_without_border.urdf:9-19` |
| The constructor resets with the fixed seeds 2022..2022+num_envs-1 | upstream_code | `mani_skill/envs/sapien_env.py:318-325` |
| reset(seed) sets the main RNG, the episode RNG and torch's RNG for episode initialization | upstream_code | `mani_skill/envs/sapien_env.py:911-953` |
| TriFingerPro adds tip_poses (21 values) and tip_velocities (9 values) to the default qpos/qvel proprioception | upstream_code | `mani_skill/agents/robots/trifingerpro/trifingerpro.py:157-164` |

## What is served and what is not

The driver is `TriFingerRotateCube(GymnasiumDriver)` with `env_id = "TriFingerRotateCubeLevel0-v1"` and
`native = "mani_skill.envs.tasks.rotate_cube:RotateCubeEnvLevel0"`. The action space derived for the default
controller is `Box(-1, 1, shape=(9,))`; a step takes `{ticks, action: {values: [9 numbers]}}`, a reset takes
`{seed, options}` and the seed capability sets the seed of the next reset.

Two backends are declared. `fake.py` is a pure-Python kinematic stand-in (fidelity F0) with the upstream class's
`reset`, `step` and `close` surface. It moves the nine joints by the scaled action deltas and the cube by a
placeholder drift, computes the success test and the normalised reward from the cited thresholds, and truncates at
250 steps. The 32-value flat observation is the fake's stand-in layout (9 qpos, 9 qvel, 3 goal_pos, 4 goal_q, 3 obj_p,
4 obj_q); every value is produced by the stand-in, and the real TriFingerPro proprioception is longer because it adds
21 tip-pose and 9 tip-velocity values (`trifingerpro.py:157-164`). The fake is the backend checked in this authoring
workspace.

The `sim` backend is the real upstream environment: ``env_module = "mani_skill.envs.tasks.rotate_cube"`` imports the
module whose decorator registers the id (`rotate_cube.py:351`, `utils/registration.py:242-249`), and
``env_kwargs = {"sim_backend": "physx_cpu", "render_backend": "none"}`` selects SAPIEN's CPU PhysX
(`sapien_env.py:1221-1227`, `backend.py:58-60`) and disables the scene RenderSystem. The recorded deployment is
SAPIEN 3.0.3 (`sim.lock.json:38,118`). `setup.py:50` requires `sapien>=3.0.3` on Linux and does not name the bundled
PhysX version. The real state observation is the agent's proprioception plus the task's extra observations. The
pinned source does not state whether SAPIEN still needs a Vulkan device to create the URDF render materials when
rendering is disabled; the fix directory's `graphics.txt` requests the Mesa lavapipe Vulkan image. The sim contract is
`fidelity_by_backend["sim"]`: F1, no determinism claim (reset(seed) seeds the RNGs, but an unseeded reset does not
reseed the episode RNG at the served default and no bit-identical replay is shown), `timestep_ms` equal to the
50 ms control period (five 10 ms PhysX steps; sim_freq 100 Hz, control_freq 20 Hz), and a full reset of
the default single environment (`sapien_env.py:193,904-909,927-938,950-972,1031-1040` selects that environment,
clears the episode counter and velocities, initializes the episode and resets the controllers; `rotate_cube.py:121-136`
sets the cube pose, the goal pose and `prev_norms`, and calls `_initialize_agent`, whose robot qpos and pose are at
`:236-251`). It has no protocol snapshot, no cameras or visual observation mode, no wall-clock pacing, and no
validation against a physical TriFinger. The fake remains the backend this package's check runs. Physics-tick
accounting is not enabled. `sim_timestep` (`sapien_env.py:475-477`) is the 10 ms physics dt, and `elapsed_steps` is
a tensor that advances once per control call (`sapien_env.py:490-492`, `:1057`), so it cannot establish physics
progress inside that call. The stock Gymnasium family publishes no operating notes for an untimed backend.
`timestep_ms` is the 50 ms control period, and the sim gaps state that period, the five uncounted 10 ms steps, and
that a multi-tick request can end on success or at the 250-control-step limit (`rotate_cube.py:218-233,351`;
`sapien_env.py:1056-1078`; `MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282`).

On 2026-10-29 the original fake-only gate passed and the simulator was not installed or run. The first fidelity
review on 2026-11-29 (model deepseek-v4.1-flash:1017) re-verified 19 sim values and gaps, kept 10, corrected 5,
turned 1 unsupported Vulkan claim into a gap and removed 3 fact-only gap entries. The same day an independent
review found 2 unsupported values and a model (grok-4.7) applied that first correction round. The first simulator
run was the live sim gate of 2026-11-29 recorded before the later corrections, and that record is not the present
`sim.lock.json`. The confirmation review of 2026-11-29 held this package for an open question of the
specification, `timestep_ms` when a tick is a control call. That question is filed as OpenMHS issue 30 and is not
decided. The package declares what recorded packages on main declare (F1 with the stated gap; `timestep_ms` is the
50 ms control period, and the gap states both that period and the 10 ms physics timestep), which leaves FID-015's
sentence "timestep_ms MUST name the physics timestep" unmet. grok-4.7 applied this second round. A later
confirmation review on 2026-11-29 did not object to the fidelity level or the tick interval. It held the package
because `driver.py` overrode `_fill_model` to publish timing notes, contrary to `MHS/spec/driver-profile.md:56`,
because the timing gap omitted that a multi-tick request can end on success or at the 250-control-step limit, and
because the result notes quoted a simulator-run digest that does not match `sim.lock.json`. grok-4.7 applied this
third round by deleting that override and stating the early completion in the sim gaps. The present `sim.lock.json`
is the record of the simulator run made after the corrections (2026-11-29, `gymnasium.make` of
`TriFingerRotateCubeLevel0-v1` with `sim_backend="physx_cpu"` and `render_backend="none"`, SAPIEN 3.0.3).

The install fixes are `platform.txt` (`linux/amd64`, because `mplib==0.1.1` and `sapien>=3.0.3` publish x86_64 Linux
wheels), `graphics.txt` (`vulkan`; the fix directory requests it for SAPIEN's render materials, which the pinned source
does not state), `constraints.txt` (`sapien==3.0.3`, `torch==2.7.1`)
and `requirements.txt` (torch plus the OpenCV, matplotlib, Pillow and lxml modules the package imports but `setup.py`
does not declare).

Not covered: rigid-body dynamics, contacts, friction, actuators, constraints, rendering, cameras, sensor data and the
visual observation modes are not modelled by the fake. No protocol snapshot is configured on either backend: the
bridge offers snapshots only through `checkpoint_by_backend`, and no such profile is declared, although the real
environment exposes `get_state`/`set_state` (`sapien_env.py:1281-1320`). The fake has never been compared with a run of
the upstream environment, and this package claims no such comparison. This is model-authored and unreviewed.
