# Facts and tags for gh.gongxudong/fly-craft

Every fact cites its source at commit `a54a1c2a1005b6d6ba67d8cea9fbc78c8769f449`: `vendor_doc` (a text file of the
clone, here README.md) or `upstream_code` (`path/in/clone.py:LINE`). The same facts are written into `driver.py`
(`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| FlyCraft is a goal-conditioned reinforcement learning environment for fixed-wing UAV velocity vector control based on Gymnasium | vendor_doc | README.md:3 |
| FlyCraft-v0 is registered with entry point flycraft.env:FlyCraftEnv | upstream_code | flycraft/__init__.py:8-10 |
| Importing flycraft runs the module-level register(...) call that registers FlyCraft-v0 | upstream_code | flycraft/__init__.py:8-11 |
| FlyCraft-Level-Turn-v0 is registered with entry point flycraft.env_level_turn:FlyCraftLevelTurnEnv | upstream_code | flycraft/__init__.py:13-15 |
| FlyCraftEnv is a gymnasium.Env subclass | upstream_code | flycraft/env.py:20 |
| The observation space is a Dict of three Boxes named observation, desired_goal and achieved_goal | upstream_code | flycraft/env.py:34-40 |
| The observation vector is ordered phi, theta, psi, v, mu, chi, p, h | upstream_code | flycraft/env.py:36 |
| The observation lower bounds are phi -180, theta -90, psi -180, v 0, mu -90, chi -180, p -300 and h 0 | upstream_code | flycraft/tasks/velocity_vector_control_task.py:454 |
| The observation upper bounds are phi 180, theta 90, psi 180, v 1000, mu 90, chi 180, p 300 and h 20000 | upstream_code | flycraft/tasks/velocity_vector_control_task.py:464 |
| The desired and achieved goal vector is [v, mu, chi] with bounds v 0 to 1000, mu -90 to 90 and chi -180 to 180 | upstream_code | flycraft/tasks/velocity_vector_control_task.py:467-474 |
| The action space is a Box built from F16Plane.get_action_lower_bounds and get_action_higher_bounds for the configured control mode | upstream_code | flycraft/env.py:54-59 |
| In guidance_law_mode the action is [p, nz, pla] with bounds p -180 to 180, nz -4 to 9 and pla 0 to 1 | upstream_code | flycraft/planes/f16_plane.py:161-172 |
| In end_to_end_mode the action is [ail, ele, rud, pla] with bounds ail -21.5 to 21.5, ele -25 to 25, rud -30 to 30 and pla 0 to 1 | upstream_code | flycraft/planes/f16_plane.py:163-174 |
| The plane's step time is 1/step_frequence seconds | upstream_code | flycraft/planes/f16_plane.py:144-145 |
| The default NMR configuration sets step_frequence to 10 | upstream_code | flycraft/configs/NMR.json:8 |
| The default NMR configuration uses guidance_law_mode, h0 5000, v0 200, step_frequence 10 and max_simulate_time 40 | upstream_code | flycraft/configs/NMR.json:3-9 |
| reset(seed, options) reseeds the task and goal sampler when a seed is given, resets the plane and the task, and returns (observation, info) | upstream_code | flycraft/env.py:91-107 |
| The goal sampler draws a random goal from the environment's numpy Generator | upstream_code | flycraft/tasks/goal_samplers/goal_sampler_for_velocity_vector_control.py:46-51 |
| step(action) returns (observation, reward, terminated, truncated, info) | upstream_code | flycraft/env.py:234 |
| The timeout termination reports terminated and truncated when step_cnt >= max_episode_steps - 1 | upstream_code | flycraft/terminations/timeout_termination.py:22-26 |
| max_episode_steps is max_simulate_time times step_frequence | upstream_code | flycraft/terminations/termination_base.py:106-107 |
| F16Plane.reset constructs ControlLaw in guidance_law_mode and PlaneModel in every mode | upstream_code | flycraft/planes/f16_plane.py:35-38 |
| ControlLaw loads f16cl.so with ctypes.CDLL from the platform-selected library directory | upstream_code | flycraft/planes/utils/f16Classes.py:122-126 |
| PlaneModel loads f16model.so with ctypes.CDLL from the platform-selected library directory | upstream_code | flycraft/planes/utils/f16Classes.py:194-198 |
| PlaneModel.step passes the four control-surface/throttle commands to the C++ stepsim | upstream_code | flycraft/planes/utils/f16Classes.py:259-267 |
| The observation is the plane state vector, not a sensor measurement | upstream_code | flycraft/env.py:74-79 |
| The crash termination is only a height check against h0, not contact or collision geometry | upstream_code | flycraft/terminations/crash_termination.py:30-39 |
| Upstream needs dynamic *.so/*.dll libraries and documents Linux or Windows only | vendor_doc | README.md:74 |

Limits: the driver declares none. The only bounds are the action space, which the bridge derives from the
environment (`action.values` per element: p -180 to 180, nz -4 to 9, pla 0 to 1, with the source `upstream_code`
and the ref `flycraft/planes/f16_plane.py:161-172`), the `ticks` input (1 to `max_ticks`, 10000 by default) and the
reset `seed` minimum 0. The device is simulated (R0), so no limit is `operator_required` and there is no
`site-limits.example.json`.

Fidelity contract (`driver.py`, `fidelity = {...}`): engine `flycraft:analytic-stand-in (F16 flight model absent)`,
level F0 (the fake models the spaces and the reset/step protocol, not the flight dynamics), determinism `seeded`
with `seed_control` `parameter`, timestep 100 ms (the default NMR.json `step_frequence` of 10, with
`step_time = 1/step_frequence` at `flycraft/planes/f16_plane.py:144-145`; a custom config can change it),
`realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore. The gaps say what is not modelled:
the F16 flight model and control law, the upstream reward and termination rules, the numpy-based goal sampler,
`end_to_end_mode`, the platform-specific compiled libraries, and the fact that the fake was never compared with
upstream.

Sim path: `env_module = "flycraft"` imports the registration (`flycraft/__init__.py:8-11`); the bridge then calls
`gymnasium.make("FlyCraft-v0")`. `FlyCraftEnv.reset` constructs the compiled `ControlLaw`/`PlaneModel`
(`flycraft/env.py:96`, `flycraft/planes/f16_plane.py:35-38`), which load the committed Linux x86-64 `.so` files
(`flycraft/planes/utils/f16Classes.py:122-126`, `:194-198`); `work/sim-fix/robots__gongxudong__fly-craft/platform.txt`
asks for linux/amd64 so those objects can be loaded, and the default configuration is `NMR.json`
(`flycraft/env.py:27`, `flycraft/configs/NMR.json:3-9`).

The real simulator's contract is `fidelity_by_backend["sim"]`: engine `custom:flycraft-f16 (upstream C++
ControlLaw and PlaneModel)`, level F1 (read-only disassembly of the pinned Linux `f16model.so`, which is not
source text and is not a source citation, shows `F16Plane::step` calling `F16Aero::calAeroWithDamage` at
`0xfc27` and `MyPlane::runQuan` at `0xfc88`, and `runQuan` updating state from derivatives at
`0x15121-0x151ac`; the pinned Python source passes `stepTime` into `PlaneModel.init` and calls `stepsim`
once, `flycraft/planes/utils/f16Classes.py:244`, `:259-267`, and does not show those calculations; no
contacts are resolved, and the Python crash path is a height predicate,
`flycraft/terminations/crash_termination.py:30-39`), determinism
`none` with `seed_control` `parameter` (the bridge defaults the first reset to seed 0; a seeded `reset` reseeds the
numpy Generator and hands it to the task and goal sampler: `flycraft/env.py:91-94`,
`flycraft/tasks/goal_samplers/goal_sampler_for_velocity_vector_control.py:46-51`; the MHS Gymnasium bridge includes
an incrementing episode counter in every state hash: `MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761`, `:2226`, so
no state-hash equality is claimed), timestep 100 ms (one tick is one control call that integrates one
physics step of `step_time` = 1/`step_frequence` = 100 ms, so 1 x 100 ms: `flycraft/planes/f16_plane.py:143-145`,
`flycraft/configs/NMR.json:8`, `flycraft/planes/utils/f16Classes.py:244`; the pinned Linux `f16model.so`
passes that `stepTime` into `MyPlane` at `0xe96e` and runs one integration update per `stepsim` at `0x16ad0`
and `0x1517e-0x151ac`), `realtime_factor` 0 and clock
`lockstep` (the Gymnasium family derives both at
`MHS/sdk/src/mhs/driver/families.py:2077-2078`), reset `full` (`flycraft/env.py:96-97`), no snapshot and restore
(`flycraft/planes/utils/f16Classes.py:229-230`). Its gaps say that no contacts are resolved: the pinned Python
source passes `stepTime` into `PlaneModel.init` and calls `stepsim` once
(`flycraft/planes/utils/f16Classes.py:244`, `:259-267`) and does not show the force calculation, the Linux
`f16model.so` disassembly shows that calculation at `0xfc27`, `0xfc88` and `0x15121-0x151ac`, and the Python
crash path is a height predicate (`flycraft/terminations/crash_termination.py:30-39`). The endpoint loads the
C++ flight model and control law (`flycraft/planes/utils/f16Classes.py:122-126`, `:194-198`) and supplies no
physical-aircraft validation record (`README.md:346`). The default task
samples uniform goals without additive goal noise (`flycraft/configs/NMR.json:17`, `:26`,
`flycraft/tasks/goal_samplers/goal_sampler_for_velocity_vector_control.py:46-78`), the Python observation uses
plane state directly (`flycraft/env.py:74-79`), and the configuration supplies no explicit sensor-noise or
wind/gust model. One tick integrates one physics step: the
pinned Linux `f16model.so` integrates one step of that 100 ms `stepTime` per `stepsim` (1 x 100 ms). Those
physics steps are not counted: the environment exposes no physics clock and `timing_by_backend` is not declared,
so the step output counts control ticks, and a multi-tick request can stop when the episode ends
(`MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282`); the timeout first becomes eligible at step 399
and returns both `terminated=True` and `truncated=True` if reached, and other configured termination rules can end
and truncate an episode earlier (`flycraft/terminations/timeout_termination.py:22-26`,
`flycraft/terminations/termination_base.py:106-107`, `flycraft/configs/NMR.json:8-9`, `flycraft/env.py:168-199`,
`flycraft/terminations/crash_termination.py:30-33`); the env exposes no get_state/set_state while the C++ saveStates/loadStates
functions only have ctypes signatures (`flycraft/planes/utils/f16Classes.py:229-230`); rendering is not exercised
(no render method in `flycraft/env.py:20-234`, and the driver passes no `render_mode`); no wall-clock pacing applies
(`realtime_factor` 0 and only `cap.world.step.v1` advances simulated time); and no seeded determinism is claimed
because the bridge's incrementing episode counter changes the state hash on a second reset even when the native
trajectory repeats (`MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761`, `:2226`). There is no `timing_by_backend`
entry for sim. The stock Gymnasium family publishes no operating notes for an untimed backend.

On 2026-10-29 the original gate was fake-only. The first simulator run (runs/s8-20261128, seed 20261129)
completed reset and 8 steps. On 2026-11-29 deepseek-v4.1-flash:1017 re-verified the sim fidelity values (8
kept, 2 corrected, and the seeded hash-equality claim turned into a gap) and grok-4.7 applied the independent
review's first correction round. The confirmation review of 2026-11-29 held this package. Its notes named only
two open questions of the specification: the level of a model without contact resolution, and `timestep_ms`
when a tick is a control call. The earlier section also identified missing evidence for aircraft
integration and internal timing, and that evidence gap was part of the hold. The second round (2026-11-29,
model grok-4.7) kept F1 and the 100 ms period and left the Linux plant step unstated. The present
`sim.lock.json` is the record of the simulator run made after those corrections (checked_at 2026-11-29). The
question of the level of a model without contact resolution is filed as OpenMHS issue 30 and is not decided.
The sim backend declares what recorded packages on main declare, F1 with the gap that no contacts are resolved.
The control-call timestep question does not apply to this package: the pinned Linux build integrates one step
of `stepTime` per `stepsim`, so `timestep_ms` 100 names that physics timestep. A model (grok-4.7) applied this
third round on 2026-11-29.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step,
reset or seed is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and
the world state stays readable.

Tags: fixed-wing, uav, velocity-vector-control, reinforcement-learning, simulation, gymnasium
