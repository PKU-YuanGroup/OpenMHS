# Facts and tags for gh.ferrolho/rotary-inverted-pendulum

Every fact cites its source at commit `bd911756ec8d14947a29ae582721f067b47d8847`, with the path from the clone
root. The same facts are written into `driver.py` (`facts = [...]`); the reference file is generated from the driver,
not from this page.

| fact | source | ref |
|---|---|---|
| The simulation class RotaryInvertedPendulumEnv subclasses gym.Env | upstream_code | policy/pendulum_env.py:387 |
| The action space is a Box with low -1.0 and high 1.0 and one element | upstream_code | policy/pendulum_env.py:731-733 |
| The constructor defaults action_mode to accel, max_accel_rad_s2 to MAX_ACCEL_RAD_S2 and max_velocity_rad_s to MAX_VELOCITY_RAD_S | upstream_code | policy/pendulum_env.py:397-406 |
| MAX_ACTION_DELTA_RAD is 0.10, CONTROL_FREQ_HZ is 50.0, MAX_VELOCITY_RAD_S is 3.5 and MAX_ACCEL_RAD_S2 is 150.0 | upstream_code | policy/pendulum_env.py:146-155 |
| MOTOR_LIMIT_RAD is math.radians(135.0) and MOTOR_SAFE_LIMIT_RAD is math.radians(125.0) | upstream_code | policy/pendulum_env.py:66-67 |
| The MJCF option sets a 0.001 s timestep and the implicitfast integrator | upstream_code | policy/pendulum_env.py:343 |
| GRAVITY is 9.81 | upstream_code | policy/pendulum_env.py:79 |
| The pendulum URDF inertial origin is xyz 0 0 -0.051 and its mass value is 0.014 | upstream_code | model/model.urdf:119-121 |
| In accel mode the action is scaled by max_accel_rad_s2, the integrated command is clipped to max_velocity_rad_s and the position target is clipped to MOTOR_SAFE_LIMIT_RAD | upstream_code | policy/pendulum_env.py:1050-1077 |
| With obs_include_velocities enabled, the non-firmware observation frame is [motor_pos, sin(theta), cos(theta), motor_vel, pen_vel, prev_action] | upstream_code | policy/pendulum_env.py:1248-1254 |
| The default observation stacks obs_history_len = 4 frames | upstream_code | policy/pendulum_env.py:426 |
| theta = phi - pi, so theta = 0 is upright and the joint angle phi = 0 is hanging down | upstream_code | policy/pendulum_env.py:1180-1185 |
| A reset draws the motor position uniformly from plus or minus 0.7 times MOTOR_SAFE_LIMIT_RAD and, for a hanging start, the pendulum angle uniformly from -0.05 to 0.05 rad | upstream_code | policy/pendulum_env.py:808-817 |
| episode_length_s defaults to 8.0 s | upstream_code | policy/pendulum_env.py:406 |
| _max_steps is int(episode_length_s * control_freq_hz) | upstream_code | policy/pendulum_env.py:681 |
| An episode is truncated when _step_count >= _max_steps | upstream_code | policy/pendulum_env.py:1148 |
| The step terminates when terminate_on_hard_stop is true and abs(motor_pos) is at least MOTOR_LIMIT_RAD, subtracting hard_stop_penalty from the reward | upstream_code | policy/pendulum_env.py:1144-1146 |
| The reward weights are k_pen_vel 0.001, k_motor_pos 0.5, k_motor_vel 0.005 and k_action 0.20 | upstream_code | policy/reward.py:27-30 |
| The quadratic cost sums theta, pendulum velocity, motor position, motor velocity, action, action_delta and motor_vel_delta squared terms, with weights on all except theta | upstream_code | policy/reward.py:94-102 |
| compute_reward returns float(alive + bonus - cost) | upstream_code | policy/reward.py:116 |
| The environment declares render_fps 50 in its metadata | upstream_code | policy/pendulum_env.py:395 |
| The policy directory is flat scripts run from that directory and is not an installable package | upstream_code | policy/pyproject.toml:27-30 |
| The upstream documentation says everything in policy/ is a flat set of scripts run from that directory | upstream_code | website/src/content/docs/reference/python.md:8 |
| pendulum_env imports pendulum_geometry and reward as top-level modules, so the directory containing pendulum_env must be importable when it is imported | upstream_code | policy/pendulum_env.py:49-54 |
| The environment reads the URDF relative to pendulum_geometry's own file (the model directory next to policy) | upstream_code | policy/pendulum_geometry.py:28 |
| The default params_path is sysid_params_rig1.json in the policy directory | upstream_code | policy/pendulum_env.py:62 |
| The constructor builds the MJCF string and compiles it with mujoco.MjModel.from_xml_string, then creates MjData | upstream_code | policy/pendulum_env.py:664-666 |
| The physics timestep is model.opt.timestep and one control step integrates round((1/control_freq_hz)/timestep) substeps | upstream_code | policy/pendulum_env.py:668-672 |
| reset(seed) calls gym.Env.reset and then mj_resetData, so the environment clock returns to zero without integrating | upstream_code | policy/pendulum_env.py:750-752 |
| The class's Gymnasium API methods are reset (line 750), step (line 943), render (line 1164) and close (line 1173); it defines no get_state or set_state | upstream_code | policy/pendulum_env.py:750 |
| Every MJCF geom disables contacts with contype 0 and conaffinity 0 | upstream_code | policy/pendulum_env.py:347 |
| The motor is a position actuator with kp 1000 and critical damping | upstream_code | policy/pendulum_env.py:338-339 |
| The upstream lock resolves mujoco 3.11.0 | upstream_code | policy/uv.lock:567-568 |
| The upstream lock resolves gymnasium 1.3.0 | upstream_code | policy/uv.lock:319-320 |
| The upstream lock resolves numpy 2.5.2 | upstream_code | policy/uv.lock:607-608 |
| The policy project requires Python 3.12 or newer | upstream_code | policy/pyproject.toml:5 |

## Limits

The driver declares no `Limit` of its own. The only input bound is the environment's action space, which the
Gymnasium bridge derives from the `Box` of the selected backend (the fake's copy and the real environment's own
`Box` agree): `action.values` is one element, minimum -1.0 and maximum 1.0, with source `upstream_code` and the ref
`policy/pendulum_env.py:731-733` (`action_space_ref`). The bridge additionally bounds `ticks` by 20 to 10000 physics
ticks in multiples of 20 from `timing_by_backend` (decimation 20); those are bridge schema bounds, not driver `Limit`
rules. The device is simulated (R0), so no bound is `operator_required` and there is no operator overlay.

## Sim backend

The clone's root has no `setup.py` or `pyproject.toml`; `policy/pyproject.toml:27-30` says the policy modules are flat
scripts run from that directory and `package = false`, and `policy/pendulum_env.py:49-54` imports `pendulum_geometry`
and `reward` as top-level modules. The upstream documentation says those scripts are run from `policy/` itself
(`website/src/content/docs/reference/python.md:8`), so that directory is their module directory. The `sim` backend is
`make_sim_env`, a module-level factory in `driver.py`: it finds the pinned tree (the source-path export at `/src`, a
`PYTHONPATH` entry, the working directory, or the clone mounted at its own path), adds the real `policy` directory
with `site.addsitedir` (the public site-directory operation a `.pth` file performs; no module is copied or aliased
and the driver writes no `sys.modules` entry), imports `pendulum_env` unchanged, checks that the loaded file is the
pinned one, and
returns `RotaryInvertedPendulumEnv()` with its default constructor (`policy/pendulum_env.py:397-406`), then sets
`mjDSBL_AUTORESET` on the compiled model. It does not subclass, wrap or copy the class, and it changes no space,
observation, reward, timestep or integrator. The environment
reads `model/model.urdf` through `policy/pendulum_geometry.py:28` and `policy/sysid_params_rig1.json` through
`policy/pendulum_env.py:62`, both inside the pinned tree.

## Fidelity contract

`driver.py` has two contracts. The class-level `fidelity` describes the fake: engine
`analytic:rotary-inverted-pendulum`, level F0, determinism `seeded` with seed control `parameter`, physics timestep
1 ms and control decimation 20 (20 ms control period), `realtime_factor` 0, clock `lockstep`, reset `full`, no
snapshot and restore. Its gaps list the missing MuJoCo rigid-body dynamics and contacts, PD actuator, friction,
firmware measurement model, boxcar smoothing and randomisation, the unexercised 135 degree hard-stop termination, the
absent wall-clock pacing, the fact that the fake was not compared with the upstream environment, and the absent
snapshot/restore.

`fidelity_by_backend["sim"]` describes the real MuJoCo environment: engine `mujoco:rotary_inverted_pendulum`
(`policy/pendulum_env.py:342`, `:664-666`), fidelity level F1. MuJoCo integrates rigid-body arm and pendulum
dynamics with a joint limit and resolves no contacts: every geom disables collision response with contype 0 and
conaffinity 0 (`policy/pendulum_env.py:343-381`). Determinism is `none` with seed control `parameter` (reset
seeds `gym.Env.np_random`, `policy/pendulum_env.py:750-751`, and the reset draws are at `:808-817`). The two fresh
endpoints matched for the measured seed and eight steps. A second reset on one endpoint changes its episode
counter and hash (`MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1760,2226`). No cross-version or cross-platform result
is available. Physics timestep 1 ms from `policy/pendulum_env.py:343`, control decimation 20 from `:668-672`,
`realtime_factor` 0, clock `lockstep` (data reset and commanded physics advancement,
`policy/pendulum_env.py:750-752,817-832,997-1008,1131-1134`), reset `full`, no snapshot and restore.
Its gaps say that all geoms have contact masks disabled, the arm has a joint-limit constraint, and there is no
ground or geometric hard-stop contact model (`policy/pendulum_env.py:347,353-381`), that the motor is a fixed
MuJoCo position actuator (`:338-339`, `:378-381`) and friction is the rig-1 sysid model (`:364-366`,
`policy/sysid_params_rig1.json:14,17`), that the default observation reads MuJoCo qpos/qvel and stacks four frames
(`:426`, `:1212-1269`) without the firmware measurement model (`:444`, `:103`, `:1187-1210`), that domain
randomisation is off by default (`:502`), that there is no wall-clock pacing and one control call integrates 20
physics steps of 1 ms (`:668-672`, `:1008`, `:1131-1134`), that the pinned option at `:343` sets no autoreset flag
and the pinned tree does not contain the MuJoCo engine, that `make_sim_env` sets `mjDSBL_AUTORESET` on the compiled
model, that the bridge counts completed physics ticks from each
finished call's `data.time` clock delta and accepts the call only when that delta equals 20
(`MHS/sdk/src/mhs/bridge/gymnasium.py:3393-3411`), that a multi-tick request can stop after a hard stop or the
episode limit (`policy/pendulum_env.py:1144-1148`) because the bridge breaks the remaining calls once the episode
is terminated or truncated and its own autoreset is false (`MHS/sdk/src/mhs/bridge/gymnasium.py:3371-3374`), that
no get_state/set_state exists (`:750`, `:943`, `:1164`, `:1173`), that the
physical rig path (`policy/real_env.py:48,76,79`) is outside this endpoint, and that the endpoint supplies no F3
validation record for the deployed configuration: the source's comparison and identification tooling
(`policy/sim_vs_real.py:1-6`, `policy/freeswing_probe.py:1-7`, `policy/sysid_wizard.py:13-14`) is not a validation
record with against_device, metrics, evidence_ref and validated_at for this contract.

## Safety

Simulated R0 device. The e-stop is the runtime's software latch; the upstream environment and the fake expose no
native stop, so after an e-stop every step, reset and seed is refused until `mhs.safety.reset` clears the latch.
The state stays readable and the simulation does not advance. No physical device, no hardware backend and no
e-stop path to a machine are claimed.

Tags: rotary-inverted-pendulum, furuta-pendulum, reinforcement-learning, simulation, gymnasium, mujoco.

The analytic fake's toy acceleration transition is not a sourced Furuta equation and models no rigid-body dynamics,
so the class-level contract stays F0. The real MuJoCo environment behind `sim` declares F1: it integrates
rigid-body arm and pendulum dynamics with a joint limit and resolves no contacts (`policy/pendulum_env.py:343-381`).
RealRotaryInvertedPendulumEnv (`policy/real_env.py:48,76,79`) and its LowLevelClient binary serial path are outside
this package; no physical-rig stop is offered.

As of 2026-11-17 the gate was fake-only: one factory, `.fake:FakeRotaryInvertedPendulumEnv`, and the notes recorded
no upstream run. A first simulator run on 2026-11-29 (seed 20261129) completed reset and 8 steps (ok true; step
ticks 20, 40, 60, 80, 100, 120, 140 and 160). The first review was MODEL REVIEW (gpt-6.1-sol, 2026-11-17), which
set the fake contract to F0, and the first correction round was the 2026-11-29 sim-fidelity pass: SIM FIDELITY
REVIEW (deepseek-v4.1-flash:1017) re-verified 10 values and 9 gaps, kept 11, corrected 5, moved 2 citations and
added 1 gap, an independent review the same day found 5 values unsupported, and grok-4.7 applied those corrections.
grok-4.7 applied the second round on 2026-11-29 and kept `physics_ticks_v1` with `timestep_ms` 1.0.
`sim.lock.json` is the record of the simulator run made after those corrections. The confirmation review of
2026-11-29, after that second round, held the package for defects of the package itself. It did not object to the
fidelity level or to the tick interval. The defects were that `timing_by_backend["sim"].native_autoreset` was false
while the MJCF leaves numerical autoreset enabled (`policy/pendulum_env.py:343`), so MuJoCo 3.11.0 can reset
`data.time` inside `mj_step`, and that the timing gap omitted an early stop of a multi-tick request after a hard
stop or the episode limit. The specification's open question for this package is the level of a model without
contact resolution, filed as OpenMHS issue 30 and not decided. The package declares what recorded packages on main
declare: F1 with the stated gap that no contacts are resolved (`policy/pendulum_env.py:343-381`). FID-015 stays
met: `timestep_ms` names the physics timestep, 1.0, and the control period remains 20 ms (20 steps of 1 ms).
grok-4.7 applied this third round on 2026-11-29: `make_sim_env` sets `mjDSBL_AUTORESET` on the compiled model
before the environment is served, the `native_autoreset` false declaration is retained, and the sim timing gap now
states the bridge clock-delta count and that a multi-tick request can stop after a hard stop or the episode limit.
The stock Gymnasium family publishes no operating notes for an untimed backend.
