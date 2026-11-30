# Facts and tags for gh.carlosferrazza/humanoid-bench

Every fact cites its source at commit `cb1189039151c8aadaaa987b442da54383c87fab`: `vendor_doc` (a text file
of the clone, here README.md) or `upstream_code` (`path/in/clone:LINE`). The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| h1-stand-v0 is registered by the loop that registers one <robot>-<task>-v0 environment for every robot and task, with entry point humanoid_bench.env:HumanoidEnv and the task's max_episode_steps | upstream_code | humanoid_bench/__init__.py:5-21 |
| Importing humanoid_bench runs the registration loop; before that import the id is not in the registry | upstream_code | humanoid_bench/__init__.py:1-21 |
| The environment id h1-stand-v0 is documented in the benchmark's environment list | vendor_doc | README.md:131 |
| The README installs the checkout with pip install -e . | vendor_doc | README.md:30 |
| HumanoidEnv's constructor takes render_mode and defaults it to rgb_array | upstream_code | humanoid_bench/env.py:109-114 |
| Task.__init__ creates the renderer viewer only when render_mode is not None | upstream_code | humanoid_bench/tasks.py:25-26 |
| The H1 robot has dof 26 | upstream_code | humanoid_bench/robots.py:1-2 |
| The Stand observation space is a Box from -inf to +inf with shape (robot.dof * 2 - 1,) | upstream_code | humanoid_bench/envs/basic_locomotion_envs.py:40-44 |
| The observation concatenates qpos and qvel into one flat vector | upstream_code | humanoid_bench/tasks.py:32-36 |
| HumanoidEnv replaces the controller space with a Box from -1 to 1 of the model's actuator shape | upstream_code | humanoid_bench/env.py:162-166 |
| The model path is built as envs/{robot}_{control}_{task}.xml under the assets directory, so h1-stand-v0 loads envs/h1_pos_stand.xml | upstream_code | humanoid_bench/env.py:123-130 |
| The registration loop uses control pos for every robot except g1 and digit | upstream_code | humanoid_bench/__init__.py:5-9 |
| The h1_pos model has 19 position actuators in its actuator block | upstream_code | humanoid_bench/assets/robots/h1_pos.xml:231-251 |
| The stand model's MuJoCo timestep is 0.002 s | upstream_code | humanoid_bench/assets/envs/h1_pos_stand.xml:2 |
| Task.frame_skip is 10, so one environment step advances 10 physics frames | upstream_code | humanoid_bench/tasks.py:10 |
| Task.step calls do_simulation with frame_skip | upstream_code | humanoid_bench/tasks.py:60-62 |
| The default episode limit is 1000 steps | upstream_code | humanoid_bench/tasks.py:12 |
| The Stand task sets _move_speed = 0 and success_bar = 800 | upstream_code | humanoid_bench/envs/basic_locomotion_envs.py:100-102 |
| The stand reward is small_control * stand_reward * dont_move | upstream_code | humanoid_bench/envs/basic_locomotion_envs.py:67-76 |
| The episode terminates when the root height qpos[2] is below 0.2 | upstream_code | humanoid_bench/envs/basic_locomotion_envs.py:96-97 |
| Task.step always returns truncated=False; truncation is not performed by the task | upstream_code | humanoid_bench/tasks.py:69 |
| HumanoidEnv.step delegates to self.task.step(action) | upstream_code | humanoid_bench/env.py:226-227 |
| A reset restores the keyframe, adds uniform noise of +-randomness to qpos and returns the task's reset observation | upstream_code | humanoid_bench/env.py:229-242 |
| The default reset randomness is 0.01 | upstream_code | humanoid_bench/env.py:64 |
| seed(seed) calls numpy.random.seed(seed) | upstream_code | humanoid_bench/env.py:244-245 |

Limits: the driver declares none of its own. The only bound is the action space, which the Gymnasium bridge
derives from the environment (`Box(-1, 1)` with the model's actuator shape, `humanoid_bench/env.py:162-166`)
with no source and the ref `action_space of the fake backend .fake:FakeHumanoidStand`, plus the bridge's
`ticks` bound (1 to 10000). The device is simulated (R0), so no limit is `operator_required`.

Fidelity contracts (`driver.py`): the class-level `fidelity` describes the analytic fake: engine
`analytic:humanoid-bench h1-stand fake (no physics)`, level F0 (kinematic/analytic, no dynamics, contacts or
actuators), determinism `seeded` with `seed_control` `parameter` (Python `random.Random`), timestep 20 ms,
`realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore. Its gaps say what the fake does not
model. `fidelity_by_backend["sim"]` describes the real environment: engine `mujoco:h1-stand-v0`, level F1
(MuJoCo rigid-body dynamics with contacts, no physical validation), determinism `none` with `seed_control`
`parameter` (reset routing passes a supplied seed to `env.reset`,
`MHS/sdk/src/mhs/bridge/gymnasium.py:2156-2179`, and `reset_model` draws qpos noise from `self.np_random`,
`humanoid_bench/env.py:229-242`; the state hash includes the episode count,
`MHS/sdk/src/mhs/bridge/gymnasium.py:1752-1761` and `:2225-2228`. The saved fresh-endpoint test matched, and
later resets on one endpoint increment the episode count, so that match is not a broader replay claim),
`timestep_ms` 20 ms, the nominal control period. The scene timestep is 2 ms
(`humanoid_bench/assets/envs/h1_pos_stand.xml:2`) and one `HumanoidEnv.step` integrates `frame_skip` 10
physics steps (`humanoid_bench/tasks.py:10`, `:60-62`, `humanoid_bench/env.py:150-153`). There is no
`timing_by_backend` entry for sim. The stock Gymnasium family publishes no operating notes for an untimed
backend. The sim gaps name both numbers, say that the physics steps inside a call are not counted, and say
that the period is nominal because the locked engine can reset its own clock during a control call. They also
say a multi-tick request can end when its budget is exhausted, when the task terminates on low root height, or
when the 1,000-step wrapper truncates, and the bridge stops on either episode flag. The fake
backend keeps its 20 ms environment-step contract. `realtime_factor` 0, clock `lockstep`, reset `full`, no
snapshot and restore; its gaps name the ideal position actuators with configured gains, the unset contact
parameters, the absent sensor-noise model, the unvalidated model, the task reward and termination with
`truncated=False` and the registered 1,000-control-step time limit, the episode-dependent hash, the single
registered task, rendering, snapshots and the lack of pacing.

On 2026-10-29 the original gate was fake-only. The first simulator run was recorded on 2026-11-28. On
2026-11-29 deepseek-v4.1-flash:1017 re-verified the sim fidelity values (10 kept, 5 corrected, 1 citation
moved, 1 turned into a gap) and grok-4.7 applied the independent review's corrections, including
`timing_by_backend["sim"]` with `native_autoreset` false. The fresh-endpoint comparison named in the
determinism notes is the older comparison, from before the timing change. The confirmation review of
2026-11-29 held this package. The earlier review identified the unsupported `native_autoreset=False`
declaration: the locked engine can reset its own clock during a control call, so that flag does not
establish physics-tick accounting. The question of `timestep_ms` when a tick is a control call is filed as
OpenMHS issue 30 and is not decided. The package declares what recorded packages on main declare (F1, with
the existing gap that the position actuators are ideal servos and the scene leaves contact friction, solref
and solimp at MuJoCo's defaults; the 20 ms control period, with the 2 ms physics step and the ten steps
named in the sim gaps), which leaves FID-015's sentence "timestep_ms MUST name the physics timestep" unmet.
The model grok-4.7 applied the second round on 2026-11-29 by removing `timing_by_backend["sim"]`. The
present `sim.lock.json` is the record of the simulator run of 2026-11-29 at 19:39 PST, made after the
last correction round. The model grok-4.7 applied this third round on 2026-11-29 by correcting the served
timing gap so a multi-tick request can end when its budget is exhausted, when the task terminates on low
root height, or when the 1,000-step wrapper truncates.

Configuration: `env_module = "humanoid_bench"` imports the module that runs the registration loop
(`humanoid_bench/__init__.py:1-21`) before `gymnasium.make("h1-stand-v0")`; `env_kwargs = {"render_mode": None}`
overrides the constructor's default `rgb_array` (`humanoid_bench/env.py:109-114`), so the viewer is not created
(`humanoid_bench/tasks.py:25-26`). The tree is installed editable (`README.md:30`) because `find_packages()`
(`setup.py:31`) leaves out `humanoid_bench/dmc_deps` (imported at `humanoid_bench/env.py:9-16`),
`humanoid_bench/envs` (imported at `humanoid_bench/env.py:27-56`) and the XML assets; the gate then puts the
pinned source tree on `PYTHONPATH` (`/src`).

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no
step or reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that),
and the last world state stays readable.

Tags: humanoid, humanoid-bench, mujoco, stand, reinforcement-learning, simulation, gymnasium
