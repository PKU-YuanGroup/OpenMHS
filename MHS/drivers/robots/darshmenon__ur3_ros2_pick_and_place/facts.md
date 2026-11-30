# Facts and tags for gh.darshmenon/ur3_ros2_pick_and_place

Every fact cites the pinned clone at commit `e58ea6178d8d8195beb92387ba365227840a96a9`.
The source is `upstream_code` and the reference is `path/in/clone:LINE`, using a
range where the statement spans adjacent lines. The same facts are written in
`driver.py` (`facts = [...]`); `REFERENCE.md` is generated from the driver, not
from this page.

The selected entry symbol is `mujoco_ur_rl_ros2.envs.ur_reach_env:URReachEnv`
(`mujoco_ur_rl_ros2/envs/ur_reach_env.py:26`). The original card named `RosDriver`
(family `ros`), but every confirmed entry symbol is a Gymnasium environment
class and the repository's ROS nodes are policy/deployment code around that
environment. This package therefore uses `GymnasiumDriver`; the regenerated
card now matches this source-backed selection through a registry override.
The original card and correction are recorded in `RESULT.json` notes.

## Facts

| fact | source | ref |
|---|---|---|
| URReachEnv is a Gymnasium environment (a gym.Env subclass) for a UR5e reach task. | upstream_code | mujoco_ur_rl_ros2/envs/ur_reach_env.py:26-27 |
| URReachEnv resolves MuJoCo Menagerie models from $MUJOCO_MENAGERIE_PATH or ~/mujoco_menagerie and raises FileNotFoundError when that directory is absent. | upstream_code | mujoco_ur_rl_ros2/envs/ur_reach_env.py:11-23 |
| URReachEnv models six UR5e joints and composes a 15-number observation from six joint positions, six joint velocities and three target coordinates. | upstream_code | mujoco_ur_rl_ros2/envs/ur_reach_env.py:55-61 |
| The action space is a six-element Box with low -1.0 and high 1.0; the six inputs are scaled position-servo targets (universal_robots_ur5e/ur5e.xml:10-11,124-130). | upstream_code | mujoco_ur_rl_ros2/envs/ur_reach_env.py:55-66 |
| Each upstream action is scaled by 0.5 onto the six arm position-servo targets and advances the MuJoCo model with five mj_step calls (universal_robots_ur5e/ur5e.xml:10-11,124-130). | upstream_code | mujoco_ur_rl_ros2/envs/ur_reach_env.py:100-104 |
| URReachEnv stores the model timestep multiplied by five as its _dt attribute. | upstream_code | mujoco_ur_rl_ros2/envs/ur_reach_env.py:56 |
| On reset the environment restores the MuJoCo data and samples the target radius from 0.2 to 0.55, the azimuth from -pi/2 to pi/2 and the elevation from 0.1 to pi/2. | upstream_code | mujoco_ur_rl_ros2/envs/ur_reach_env.py:81-93 |
| The step reward is the negative end-effector-to-target distance plus 1.0 when that distance is below 0.05. | upstream_code | mujoco_ur_rl_ros2/envs/ur_reach_env.py:106-111 |
| The episode terminates when the end-effector-to-target distance is below 0.02 and truncates after the simulated time exceeds 10.0 s. | upstream_code | mujoco_ur_rl_ros2/envs/ur_reach_env.py:113-114 |
| render() lazily launches a passive MuJoCo viewer when render_mode is human, and close() closes that viewer. | upstream_code | mujoco_ur_rl_ros2/envs/ur_reach_env.py:121-129 |
| The reach environment imports numpy, mujoco and gymnasium at module scope. | upstream_code | mujoco_ur_rl_ros2/envs/ur_reach_env.py:4-8 |
| The envs package initialiser imports the reach, pick-place, dual-arm and shared-arm environments. | upstream_code | mujoco_ur_rl_ros2/envs/__init__.py:1-4 |
| The sibling shared-arm environment imports stable_baselines3's VecEnv at module scope, so importing the envs package requires stable-baselines3 as well as the simulator imports. | upstream_code | mujoco_ur_rl_ros2/envs/shared_arm_env.py:4 |
| The environment modules are packages under mujoco_ur_rl_ros2/envs, and the subproject's setup.py installs the packages found there while declaring only setuptools. | upstream_code | mujoco_ur_rl_ros2/setup.py:9-18 |

## Scope

The package serves the Gymnasium interface through the `cap.world.step.v1`,
`cap.world.reset.v1` and `cap.world.seed.v1` catalogue classes. The bridge
derives the step schema from the backend's six-element action space and cites
the upstream `Box(low=-1.0, high=1.0, ...)` line. Physics-tick accounting
(`physics_ticks_v1`, required ticks in multiples of five) is the sim backend
only. The fake keeps main's untimed step: `ticks` stays optional and counts
environment calls. The six inputs are scaled position-servo targets
(`universal_robots_ur5e/ur5e.xml:10-11,124-130`); the bridge passes the action
to `env.step` unchanged.

The upstream environment's own ROS policy nodes, MoveIt configuration,
Gazebo launch files, RL training scripts, MJCF model files elsewhere in the
clone and every physical UR arm interface are **NOT COVERED**. The driver
binds the selected environment class only. This package is a simulator view:
it cannot command a real robot and does not start any ROS node or Gazebo
instance. The optional sim backend can open a MuJoCo viewer only when explicitly
configured with render_mode="human"; the fake never does.

## Fidelity contract

The gate-tested fake backend is the package's `FakeURReachEnv`, a deterministic
analytic stand-in. It is F0: engine `analytic:package stand-in (no MuJoCo
physics)`, `timestep_ms: 0`, `realtime_factor: 0`, lockstep clock, full reset,
seeded determinism and no snapshot/restore. It has no physics timestep and
integrates no MuJoCo physics: no contacts, gripper, rendering or viewer. It
returns the upstream observation size (15 numbers) with placeholder values, and
it always returns `terminated` and `truncated` as false. The upstream reward
and termination criteria are recorded as source facts, not as fake behaviour.

The upstream simulator is not opened by the fake backend, which is the
gate-tested backend here. `URReachEnv` needs MuJoCo and a
`mujoco_menagerie` checkout under `$MUJOCO_MENAGERIE_PATH` or
`~/mujoco_menagerie` (`ur_reach_env.py:11-23`); the simulator backend's
dependencies and the unchanged Menagerie files are supplied by the package's
sim requirements, constraints, asset manifest and run environment. No network access, pip install or
upstream execution was used while writing this page; the sim-gate run is the evidence for the
real environment.

The sim contract is F1. MuJoCo resolves contacts using the Menagerie geometry
and friction parameters, including 0.7 and 0.6 on the gripper pads
(`robotiq_2f85/2f85.xml:45-53,151-158`). The six arm inputs are scaled
position-servo targets (`universal_robots_ur5e/ur5e.xml:9-25,124-130`), and the
step does not command a gripper channel (`ur_reach_env.py:55,100-104`). The
observation exposes ideal joint state and target position
(`ur_reach_env.py:75-79`). Contact and actuator parameters have no hardware
calibration here. The external models are loaded and compiled at
`ur_reach_env.py:35-38,52`. The pinned `render()` has only the human viewer
branch (`ur_reach_env.py:121-125`) although the class metadata lists
`rgb_array` (`ur_reach_env.py:29`), and the environment has no
`get_state`/`set_state`, so no RGB frames or protocol snapshots are offered.
The 2 ms timestep is MuJoCo's library default for the pinned external
`ur5e.xml`, which sets no `<option timestep>` (`universal_robots_ur5e/ur5e.xml:4`);
neither that number nor the XML file is in the cloned repository. The bridge
samples the physics clock before and after each native call, rejects an
out-of-band change, and checks the net advance against the declared decimation
(`MHS/sdk/src/mhs/bridge/gymnasium.py:3375-3411`).
A hidden discontinuity that preserves the expected net delta is outside that
check. The post-fix saved step reports five verified physics ticks and 10 ms;
the present `sim.lock.json` is a separate record (run history below).
Determinism is `none` with seed control `parameter`: the
reset seeds Gymnasium's `np_random` and draws the target
(`ur_reach_env.py:81-98`, including the draws at 86-88) and the step path draws
no random values (`ur_reach_env.py:100-119`). Two fresh endpoints matched on
the recorded seeded eight-step trajectory. Subsequent resets on one endpoint
increment the hash's episode counter
(`MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761,2225-2228`). No replay
guarantee is declared.

Copied action
bounds and observation dimensions are sourced declarations. The fake's
transition/state values marked `# placeholder` are test data, not facts or
sourced limits. The upstream info key `dist` is preserved.

## Safety

The device is a simulated world at R0. It has no physical actuator, no
independent hardware stop and no hardware backend. `safe_state` describes refusal of subsequent steps by the software latch;
it does not reset the episode or resample the target, and it does not preempt
an in-flight native step. This is not a physical safety claim. The runtime's software e-stop latch still applies, and the bridge is
not given an e-stop binding because the simulator has no native stop. No
`Limit` is declared for the action: a `GymnasiumDriver` derives the step
bounds from the action space, and the upstream line that writes them is cited
as `action_space_ref`.

## Tags

`gymnasium`, `mujoco`, `simulation`, `ur5e`, `reach`, `rl`

## Explicit simulator deployment

The `sim` backend is the module-level `make_sim_env` function in `driver.py`;
it never falls back to the fake. It installs no source and edits nothing: it
imports the `envs.ur_reach_env.URReachEnv` class from the package installed
from the pinned subproject (`mujoco_ur_rl_ros2/setup.py:9-18`) and calls the
upstream constructor with its only keyword, `render_mode=None`
(`ur_reach_env.py:31`). The subproject is installed by
the sim requirements file as `./mujoco_ur_rl_ros2`; no module in the clone is
copied or rewritten.

The environment needs installed `numpy`, `gymnasium`, `mujoco` with `MjSpec`,
and `stable_baselines3` (the last is imported by `envs/__init__.py` through
`shared_arm_env.py:4`; the pinned versions are in `constraints.txt`). The
`MUJOCO_MENAGERIE_PATH` environment variable is set by `run-env.json` to the
read-only asset mount `/assets/mujoco_menagerie`, where `assets.json` places
the unchanged Menagerie `universal_robots_ur5e/ur5e.xml`,
`robotiq_2f85/2f85.xml` and every mesh they name. The upstream `_menagerie()`
lookup (`ur_reach_env.py:11-23`) still performs the lookup, and
`ur_reach_env.py:34-36` still calls `mujoco.MjSpec.from_file` on those exact
files; missing source, dependencies or assets fail explicitly. The present
`sim.lock.json` is the record of the simulator run made after the corrections.

`fidelity_by_backend` keeps the fake analytical F0 separate from the simulator's
MuJoCo F1 deployment declaration. The upstream compiles its model and reads
`model.opt.timestep` (`ur_reach_env.py:52-56`); the externally pinned Menagerie
`ur5e.xml` (sim.lock.json assets) sets no `<option timestep>`
(`universal_robots_ur5e/ur5e.xml:4`), so MuJoCo's default 0.002 s applies and
the declaration states `timestep_ms: 2.0`. The number is not a line of the
clone. MuJoCo resolves contacts with the hash-matched Menagerie friction,
including 0.7 and 0.6 on the gripper pads, and the six arm actuators are affine
position servos (`universal_robots_ur5e/ur5e.xml:9-25,124-130`). The upstream
keeps `_dt` as five physics steps (`ur_reach_env.py:56`), and each upstream
`env.step` advances those five substeps (`:100-104`). There is no wall-clock
pacing, exact snapshot or hardware calibration claim. Determinism is `none`:
two fresh endpoints matched on the recorded seeded eight-step trajectory, and
subsequent resets on one endpoint increment the hash's episode counter (see
"Fidelity contract"). The post-fix saved step reports five verified physics
ticks and 10 ms; the present `sim.lock.json` is a separate record (run history
below).

## Physics-tick declaration

Only the sim backend opts into `physics_ticks_v1`: explicit ticks must be
positive multiples of five, and K requested physics ticks make K/5 native
calls. The physics clock is `data.time` and the interval is
`model.opt.timestep`; the pinned clone states the attribute but not its numeric
value, so the 2 ms is the engine default for the external model
(`universal_robots_ur5e/ur5e.xml:4` sets no `<option timestep>`) and the SDK
publishes both that interval and the five-step control period, with
command-local measured timing in receipts. Reset uses
`mj_resetData` and `mj_forward` without `mj_step` (pinned
`ur_reach_env.py:81-98`); step has five `mj_step` calls
(`ur_reach_env.py:100-104`). The Menagerie option and the upstream constructor
leave numerical autoreset enabled (`universal_robots_ur5e/ur5e.xml:4`,
`ur_reach_env.py:52`). `make_sim_env` sets `mjDSBL_AUTORESET` on the compiled
model in the serving process and refuses to serve unless that bit sticks. A
one-joint failure-path probe runs in its own process, so the serving process
does not install MuJoCo's process-global warning callback: with the bit clear,
a bad `qpos` rewinds `data.time`; with the bit set, the same step warns and
advances `data.time` by one timestep (`driver.py:32-200`). The bridge samples
the physics clock before and after each native call, rejects an out-of-band
change, and checks the net advance against the declared decimation
(`MHS/sdk/src/mhs/bridge/gymnasium.py:3375-3411`). A hidden
discontinuity that preserves the expected net delta is outside that check. The
post-fix saved step reports five verified physics ticks and 10 ms; the present
`sim.lock.json` is a separate record (run history below). The fake keeps main's
timing contract: `timestep_ms` 0, optional ticks that count environment calls,
and no bookkeeping physics clock.

On 2026-11-02 the original gate was fake-only: no ROS graph, Gazebo, MuJoCo
simulator, dependency installation or hardware run. Model review gpt-6 (a model,
reviewed_by null) accepted that fake contract the same day. On 2026-11-04
registry7 and Camera1 refreshed task.json and RESULT.json; the decision was
unchanged. The first simulator run was recorded on 2026-11-28. On 2026-11-29
the first review and correction round re-checked the sim fidelity contract:
deepseek-v4.1-flash:1017 re-checked 10 fidelity values and 4 gap entries (8
kept, one with a gap for external-model timestep provenance; 2 corrected,
determinism.kind seeded to none; 0 turned into gaps; of the original gaps 1
kept, 3 corrected, and 1 determinism gap added), and an independent review by
grok-4.7 found 4 values unsupported and applied those corrections. A superseded
2026-11-29 note by deepseek-v4.1-flash:1017 had put physics_ticks_v1 on both
backends; the served fake contract stays optional ticks and timestep_ms 0.

The confirmation review of 2026-11-29 held this package because the claim that
the selected path has no native autoreset was unsupported: MuJoCo 3.17.0 can
reset on an invalid numerical state, and neither the deployed Menagerie XML nor
the constructor disables it. The pre-disable saved step at
`the orchestration workspace's `runs/s8-20261128/joint-r2/joint-work/robots__darshmenon__ur3_ros2_pick_and_place/drive/evidence.jsonl:3` (not part of this tree)`
(ended 2026-11-29T17:05:11.666Z) reports five verified physics ticks and 10 ms.
grok-4.7 applied the second round on 2026-11-29 and disabled that numerical
autoreset in `make_sim_env`. The post-fix saved step at
`the orchestration workspace's `runs/s8b-20261129/joint/joint-work/robots__darshmenon__ur3_ros2_pick_and_place/drive/evidence.jsonl:3` (not part of this tree)`
(ended 2026-11-30T01:33:46.399Z) reports five verified physics ticks and 10 ms.
The present `sim.lock.json` is the record of the simulator run made after those
corrections, and it is a separate record from that pre-disable receipt. Neither
the level of a model without contact resolution nor `timestep_ms` when a tick
is a control call applies: the model resolves contacts, so the sim level stays
F1 with the contact and actuator gap, and `physics_ticks_v1` stays, so
`timestep_ms` remains the 2 ms physics timestep (five steps, a 10 ms control
period, both numbers in the timing notes) and FID-015's sentence that
`timestep_ms` must name the physics timestep stays met. The question is filed
as OpenMHS issue 30 and is not decided. A model (grok-4.7) applied this third
round on 2026-11-29: the failure-path probe runs in its own process, and the
net-clock caveat cites the bridge clock sampling at
`MHS/sdk/src/mhs/bridge/gymnasium.py:3375-3411`.
