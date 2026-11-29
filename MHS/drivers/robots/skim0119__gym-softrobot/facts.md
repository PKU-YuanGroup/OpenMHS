# Facts and tags for gh.skim0119/gym-softrobot

Every fact cites a text file of the clone at commit `e4a73ed86191747f4d0af56e612a6e339e952448`. The same facts are
written into `driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| OctoMuscleCrawl-v0 registers the environment gym_softrobot.envs.octopus:OctoMuscleCrawlEnv | upstream_code | gym_softrobot/__init__.py:27-30 |
| Importing gym_softrobot runs that module-level register call; the crawling example imports the package before gym.make('OctoMuscleCrawl-v0') | upstream_code | examples/octopus_crawling/replay_policy.py:18 |
| The default configuration has 8 arms | upstream_code | gym_softrobot/envs/octopus/crawling_simulation/config.py:23 |
| OctopusMuscleConfig sets n_channels to 9 | upstream_code | gym_softrobot/envs/octopus/crawling_simulation/config.py:163-164 |
| The action space is a Box from -1.0 to 1.0 with shape (n_arms, n_channels) | upstream_code | gym_softrobot/envs/octopus/muscle_crawl_env.py:52-57 |
| The observation space is a Box with shape (6,) | upstream_code | gym_softrobot/envs/octopus/muscle_crawl_env.py:58-63 |
| The observation is the central body's displacement from its reset pose (3 values) followed by its translational velocity (3 values) | vendor_doc | docs/envs/octopus_muscle.md:123-130 |
| One step advances the simulation by one control interval, control_dt | upstream_code | gym_softrobot/envs/octopus/muscle_crawl_env.py:103 |
| advance takes max(1, ceil(duration / time_step)) substeps, sets step_dt = duration / substeps and calls the configured timestepper for each substep | upstream_code | gym_softrobot/envs/octopus/crawling_simulation/phase_simulation.py:299-302 |
| The simulation imports PyElastica as elastica | upstream_code | gym_softrobot/envs/octopus/crawling_simulation/phase_simulation.py:8 |
| The elastica simulator collection is a BaseSystemCollection with Constraints, Forcing, Damping, CallBacks and Contact | upstream_code | gym_softrobot/envs/octopus/crawling_simulation/phase_simulation.py:43-50 |
| Each rod receives a COOMM ApplyMuscleActuations forcing and a SuckerActuation spring-damper | upstream_code | gym_softrobot/envs/octopus/crawling_simulation/muscle_simulation.py:44-66 |
| Rod-plane contact uses anisotropic friction and the sphere gets a YSurfaceBallwGravity ground contact | upstream_code | gym_softrobot/envs/octopus/crawling_simulation/phase_simulation.py:179-238 |
| OctoMuscleCrawlEnv defines reset, step, render and close and no get_state or set_state method | upstream_code | gym_softrobot/envs/octopus/muscle_crawl_env.py:87-171 |
| The default control interval control_dt is 1/60 s | upstream_code | gym_softrobot/envs/octopus/crawling_simulation/config.py:95 |
| The default horizon is the number of control intervals in episode_duration_s | upstream_code | gym_softrobot/envs/octopus/muscle_crawl_env.py:47-49 |
| The default episode duration is five cycles of T_L = 2.4 s, 12 s | upstream_code | gym_softrobot/envs/octopus/crawling_simulation/config.py:93-101 |
| The default episode is 720 steps at 60 Hz | vendor_doc | docs/envs/octopus_muscle.md:151-153 |
| The per-step reward is forward progress along -z divided by base_length minus lateral_penalty times the absolute lateral deviation divided by base_length | upstream_code | gym_softrobot/envs/octopus/muscle_crawl_env.py:107-110 |
| base_length is 0.45 m | upstream_code | gym_softrobot/envs/octopus/crawling_simulation/config.py:29 |
| lateral_penalty is 0.5 | upstream_code | gym_softrobot/envs/octopus/crawling_simulation/config.py:106 |
| A non-finite simulation sets terminated and reaching the horizon sets truncated | upstream_code | gym_softrobot/envs/octopus/muscle_crawl_env.py:111-112 |
| reset(seed) calls gymnasium Env.reset(seed), builds a new muscle simulation from the config and returns the observation with an info dict that reports time | upstream_code | gym_softrobot/envs/octopus/muscle_crawl_env.py:87-95 |
| The simulation assigns the Position Verlet timestepper | upstream_code | gym_softrobot/envs/octopus/crawling_simulation/phase_simulation.py:123 |
| The default physics timestep is 3.0e-4 s | upstream_code | gym_softrobot/envs/octopus/crawling_simulation/config.py:94 |
| The robot is a rigid central sphere of radius 0.09 m with arms of length 0.45 m, base radius 0.02 m and 15 elements | upstream_code | gym_softrobot/envs/octopus/crawling_simulation/config.py:28-33 |
| Gravity acts in the negative y direction with -9.80665 m/s^2 | upstream_code | gym_softrobot/envs/octopus/crawling_simulation/config.py:53 |
| Rod-rod contact is disabled by default | upstream_code | gym_softrobot/envs/octopus/crawling_simulation/config.py:87 |
| The environment supports an rgb_array render mode | upstream_code | gym_softrobot/envs/octopus/muscle_crawl_env.py:33 |
| The full model is intentionally detailed and can be expensive | vendor_doc | docs/envs/octopus_muscle.md:192 |

`env_module` is `gym_softrobot`. Importing that module runs `register(...)` at `gym_softrobot/__init__.py:1` and
`:27-30`, which is what puts `OctoMuscleCrawl-v0` in the gymnasium registry. The registration passes no `kwargs`, so
the sim backend calls `gymnasium.make("OctoMuscleCrawl-v0")` with the constructor defaults (`muscle_crawl_env.py:35-46`).
The `fake` backend is still the package factory `.fake:FakeOctoMuscleCrawlEnv` and does not import `env_module`.

Limits: the driver declares no safety `Limit`. The action bound comes from the environment's `Box(-1, 1, shape=(8, 9))`
at `muscle_crawl_env.py:52-57` (`action_space_ref`) and is derived by the Gymnasium bridge; `ticks` is bounded by the
bridge's `max_ticks` (10000). `cap.world.step.v1` is long-running and not cancellable, with `max_duration_ms` 600000.
That value is the binding's execution budget (CORE-100, `MHS/spec/core.md`), not a wall-clock bound of the simulator
and not the caller's response deadline. The deadline is `deadline_ms`, which the endpoint caps at 600000 ms
(CORE-103). When the execution budget passes, the server records `unknown` while the native call, which this
synchronous bridge cannot interrupt, runs on (SAFE-017, `MHS/spec/04-safety.md`). The upstream states no wall-clock
duration for one step (`docs/envs/octopus_muscle.md:192` only says the full model can be expensive). One step calls
`advance(control_dt)` (`muscle_crawl_env.py:103`). `advance` takes `max(1, ceil(duration / time_step))` substeps
(`phase_simulation.py:299-302`) of the Position Verlet timestepper assigned at `phase_simulation.py:123`. The device
is simulated (R0), so no limit is `operator_required`.

Fidelity contract: the class-level `fidelity = {...}` is the FAKE backend's own contract. Engine
`analytic:FakeOctoMuscleCrawlEnv (pure Python point-mass stand-in, no PyElastica or COOMM)`, level F0 (the fake is a
kinematic point-mass surrogate, not the upstream Cosserat-rod simulation), determinism `seeded` with `seed_control`
`parameter` (the fake's Python `random.Random`, `fake.py:193-204`), timestep 1000/60 ms (the fake advances one control
interval per tick, `fake.py:207-227`; upstream `control_dt = 1/60` s, config.py:95), `realtime_factor` 0, clock
`lockstep`, reset `full`, no snapshot and restore. The gaps say what is not modelled, that the gains and start bias
are placeholders, and that the fake was not compared with the upstream environment.

The real simulator's complete contract is `fidelity_by_backend["sim"]` in `driver.py`: engine
`pyelastica:elastica.PositionVerlet` (`phase_simulation.py:8`, `:43-50`, `:123` and `:302`), level F1 (the eight
Cosserat rods and the rigid sphere are integrated with gravity, rod-plane anisotropic friction and sphere-plane
contact, `phase_simulation.py:179-238`, so it is dynamic; the observation is the ideal sphere displacement and
velocity and no sensor or noise model is defined, `phase_simulation.py:312-320`, so F2 is not claimed),
determinism `none` with `seed_control` `parameter` (`reset(seed)` calls gymnasium `Env.reset(seed=seed)` at
`muscle_crawl_env.py:91` and then builds the simulation from the config at `:92`; the served simulation path draws
no random number, so the seed does not change the trajectory, but the Gymnasium bridge's state hash includes an
incrementing episode counter and the tick, `MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397` and `:1862`, so
successive same-seed resets of one endpoint do not produce identical hashes and no replay equality is claimed),
`timestep_ms` 1000/60/56 = 0.297619 ms (the integration step the Position Verlet timestepper receives: one
environment step is the 1/60 s control interval, `muscle_crawl_env.py:103` and `config.py:95`, taken as 56
substeps of `duration / substeps`, `phase_simulation.py:299-302`; the configured `time_step = 3.0e-4` s,
`config.py:94`, is only the subdivision target), `realtime_factor` 0 and clock `lockstep` (step calls `advance`
without sleeping, `muscle_crawl_env.py:97-121`), reset `full` (`muscle_crawl_env.py:87-95`), no snapshot and
restore (`OctoMuscleCrawlEnv` defines no `get_state`/`set_state`, `muscle_crawl_env.py:87-171`). Its gaps list the
disabled rod-rod contact (`config.py:87`), the rod-sphere tether and the rod-plane and sphere-plane contacts
(`phase_simulation.py:211-219` and `:179-238`), the six-value observation without arm shape, muscle activation or
suction state (`docs/envs/octopus_muscle.md:132`), the idealised COOMM and suction actuation, the timing, the
absence of wall-clock pacing, the missing snapshot/restore, the no-determinism limitation and the absence of any
comparison with a physical octopus. The `sim` factory is the registered
`gymnasium.make("OctoMuscleCrawl-v0")` path; `sim.lock.json` records its run on the real simulator.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step,
reset or seed is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the
last observation stays readable.

Tags: octopus, soft-robot, cosserat, crawling, reinforcement-learning, simulation, gymnasium
