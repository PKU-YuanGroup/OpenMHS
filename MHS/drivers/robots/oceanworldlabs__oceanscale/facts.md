# Facts and tags for gh.oceanworldlabs/oceanscale

The package is the Gymnasium `ROVEnv` station-keeping environment of the OceanScale underwater-robotics simulator.
Every fact cites the clone at commit `84f6cc4ce3dcf7cb4a53e2e9d2e81f541b0c63f2`: `upstream_code` is a code or
comment line of the clone, `vendor_doc` is documentation text of the clone. The path is relative to the clone root
and the number after the colon is the line (a range covers every claim of the fact).

## Tags

`oceanworldlabs`, `oceanscale`, `underwater-robotics`, `rov`, `station-keeping`, `reinforcement-learning`,
`simulation`, `gymnasium`.

## Facts

| Fact | Source | Ref |
|---|---|---|
| The observation is a 26-element flat vector: position error (3), orientation quaternion xyzw (4), linear velocity (3), angular velocity (3), depth error (1), roll and pitch heading error (2), previous action (6) and previous hydro wrench (4). | `upstream_code` | `oceanscale/rov_env.py:62-70` |
| The observation space is an unbounded 26-element Box and the action space is a 6-element Box bounded element-wise by -1.0 and +1.0. | `upstream_code` | `oceanscale/rov_env.py:163-164` |
| The action is a six-degree-of-freedom wrench command (surge, sway, heave, roll, pitch, yaw) in [-1, +1] per DOF, mapped to the thrusters through the T_matrix pseudoinverse. | `upstream_code` | `oceanscale/rov_env.py:72-73` |
| The default integration step is `DEFAULT_DT = 1/240` s. | `upstream_code` | `oceanscale/hydro/tier1.py:43` |
| `reset` calls `_build` when the environment has not been built. | `upstream_code` | `oceanscale/rov_env.py:294-295` |
| `_build` finalizes the Newton model with `scene.finalize`. | `upstream_code` | `oceanscale/rov_env.py:204` |
| `_build` constructs the integrator as `newton.solvers.SolverSemiImplicit`. | `upstream_code` | `oceanscale/rov_env.py:213` |
| `ROVEnv.step` launches the Warp kernel `tier1_zero_wrench` and then calls the Tier-1 wrench methods. | `upstream_code` | `oceanscale/rov_env.py:372-387` |
| `ROVEnv.step` advances the Newton state with `self.solver.step` and `self.dt`. | `upstream_code` | `oceanscale/rov_env.py:401` |
| `ROVEnv`'s `dt` argument defaults to `DEFAULT_DT`. | `upstream_code` | `oceanscale/rov_env.py:89` |
| `init_pos_noise_std` and `init_yaw_noise_std` are uniform half-ranges, not standard deviations. | `upstream_code` | `oceanscale/rov_env.py:75-76` |
| A reset samples a position offset per axis uniformly in `[-init_pos_noise_std, +init_pos_noise_std]` and a yaw offset uniformly in `[-init_yaw_noise_std, +init_yaw_noise_std]` with the environment's `np_random` generator. | `upstream_code` | `oceanscale/rov_env.py:806-812` |
| `reset(seed=...)` seeds the environment's `np_random` generator through gymnasium's `Env.reset`. | `upstream_code` | `oceanscale/rov_env.py:285-293` |
| The default target position is `[0.0, 0.0, -1.5]` m. | `upstream_code` | `oceanscale/rov_env.py:137-139` |
| A reset option `target_position` replaces the target position. | `upstream_code` | `oceanscale/rov_env.py:299-303` |
| The reward is `0.5*exp(-position_error/1.0) + 0.3*exp(-velocity_norm/0.5) + 0.2*exp(-action_norm/1.0)`, always in (0, 1]. | `upstream_code` | `oceanscale/rov_env.py:785-789` |
| The episode truncates when the step count reaches `max_episode_steps`. | `upstream_code` | `oceanscale/rov_env.py:414-416` |
| The episode terminates when the ROV is more than 5.0 m from its target. | `upstream_code` | `oceanscale/rov_env.py:418-421` |
| `step` always returns batched shapes: observation (n_envs, 26) and reward and flags (n_envs,). | `upstream_code` | `oceanscale/rov_env.py:346-347` |
| The environment adds Gaussian noise of `sensor_noise_std` to every observation entry, drawn from `torch.randn_like` rather than the seeded generator. | `upstream_code` | `oceanscale/rov_env.py:768-769` |
| Each environment models one free-body sphere (an ROV proxy) with 6-DOF hydrodynamic forces computed by the Tier-1 kernels. | `upstream_code` | `oceanscale/rov_env.py:59-60` |
| OceanScale is an alpha GPU-native underwater-robotics simulator built on Newton and Warp. | `vendor_doc` | `README.md:7-8` |
| The README requirements table lists Linux x86_64 and an NVIDIA GPU with CUDA 12.8+ as the supported platform. | `vendor_doc` | `README.md:14-20` |
| The install pulls CUDA-enabled wheels of warp-lang, newton and torch. | `upstream_code` | `pyproject.toml:27-30` |
| `default_warp_device` returns cuda only when Warp reports a CUDA device; otherwise it aliases the names cuda and cuda:0 to the cpu device and returns cpu. | `upstream_code` | `oceanscale/devices.py:8-43` |
| `resolve_warp_device` with no requested device returns `default_warp_device`. | `upstream_code` | `oceanscale/devices.py:59-60` |
| `ROVEnv` passes its device argument through `resolve_warp_device`. | `upstream_code` | `oceanscale/rov_env.py:108` |
| The bluerov2-hover demo constructs one `ROVEnv` world with `n_envs=1`. | `upstream_code` | `oceanscale/cli.py:706` |

## Limits

The only bounds this driver serves are derived by the Gymnasium bridge from the environment's action space:
`action.values` is a six-element array with minimum -1.0 and maximum +1.0 per element (`oceanscale/rov_env.py:164`).
The driver declares no limit of its own and needs no operator overlay: the action space is the device's complete
command envelope, and no constructor default (number of environments, number of thrusters, `max_episode_steps`) is
treated as a bound.

## The fake backend

The acceptance gate does not import OceanScale. The README says an install needs an NVIDIA GPU with CUDA 12.8+ and
pulls CUDA-enabled wheels (~10 GB), `README.md:10-11` and `:20`. That is the vendor's stated support matrix.
`oceanscale/devices.py:37-40` returns cpu when Warp reports no CUDA device, and `sim.lock.json` records a 2026-11-28
CPU run of the sim backend. `fake.py` re-implements the interface the bridge uses with pure Python and cites the
upstream lines for the observation layout, the action space, the reset noise, the reward, the out-of-bounds
termination and the truncation. Its kinematic acceleration and drag are placeholders and are not upstream facts; it
models one environment and returns flat 26-element observations where upstream returns batched arrays, and it omits
the upstream sensor noise. The class-level fidelity contract is therefore F0 (absence of dynamics). The sim
backend's own contract is `fidelity_by_backend` and is F1, because `ROVEnv.step` calls `SolverSemiImplicit.step`
(`oceanscale/rov_env.py:401`). The fidelity `gaps` in `driver.py` state this, including that `max_duration_ms`
600000 is the binding's execution budget and not a duration of either backend.

## The sim backend

The clone has no `register(` call. The usage example constructs `ROVEnv` directly (`oceanscale/rov_env.py:10`), so
there is no `gymnasium.make` id. The `sim` backend calls `ROVEnv(n_envs=1)`. `n_envs` defaults to 64
(`oceanscale/rov_env.py:86`); one world is what the class documents (`oceanscale/rov_env.py:78-79`) and what the
hover demo builds (`oceanscale/cli.py:706`). `step` still returns length-1 arrays for that world
(`oceanscale/rov_env.py:440`). A wrapper returns each of those scalars with `.item()` and forwards the observation
unchanged (`oceanscale/rov_env.py:672-674`). `device` is left as `None`, so `resolve_warp_device` selects cuda when
a CUDA device is present and cpu otherwise (`oceanscale/devices.py:8-43`, `oceanscale/devices.py:59-60`,
`oceanscale/rov_env.py:108`).

## What was run, and what was not

On 2026-11-28 the sim backend was run on the real upstream simulator in the container recorded by `sim.lock.json`
(linux/arm64, CPU, 2 cores). `oceanscale/devices.py:37-40` returns cpu when Warp reports no CUDA device, which is
the path that run used. The README requirements table still lists an NVIDIA GPU with CUDA 12.8+ and Linux x86_64
(`README.md:14-20`); that is the vendor's stated support matrix, not a report that the CPU run failed.

Reviews dated through 2026-11-02, kept in `RESULT.json`, said the simulator backend had not been run. Those
statements are historical. This package still has no hardware backend, no physical ROV was involved, and nothing
here was reviewed or tested by a human (`reviewed_by` stays null). The acceptance gate in this worktree runs the
fake backend only.

## Step duration

`cap.world.step.v1` is long-running and not cancellable, with `max_duration_ms` 600000. That value is the binding's
execution budget (CORE-100, `MHS/spec/core.md`). It is not a duration the simulator states, and it is not the
caller's response deadline: CORE-103 caps `deadline_ms` at `hello.limits.max_command_deadline_ms` (600000), which
bounds only the wait for a response. When the execution budget passes, the server records `unknown` while the
native call continues (SAFE-017, `MHS/spec/04-safety.md`). This synchronous Gymnasium bridge cannot interrupt that
call.

`reset` calls `_build` when the environment has not been built (`oceanscale/rov_env.py:294-295`). The model is
`scene.finalize` (`oceanscale/rov_env.py:204`) and the integrator is `SolverSemiImplicit` (`oceanscale/rov_env.py:213`).
`ROVEnv.step` launches Warp kernels (`oceanscale/rov_env.py:372-387`) and then calls `self.solver.step`
(`oceanscale/rov_env.py:401`). The source states no wall-clock duration for either, and it does not say that those
kernels compile on first use. `oceanscale/mvp.py:237-239` describes the first `step` of `UnifiedDemo`, constructed
at `mvp.py:184`, not of `ROVEnv`. The cold first step of this driver is what the 2026-11-28 run showed.

The Gymnasium bridge resets inside the first step of an endpoint that was never reset, so that call carries both
the build and the step. Seen on the real simulator on 2026-11-28 in the container of `sim.lock.json` (linux/arm64,
CPU, 2 cores): reset 7.1 s, the first step 2.1 s, later steps under 0.01 s. With the class bound of 5000 ms the
first step ended as `unknown`. These numbers are one run on one machine, not a bound.
