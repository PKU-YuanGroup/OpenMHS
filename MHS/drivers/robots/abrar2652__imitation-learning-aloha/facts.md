# Facts and tags for gh.abrar2652/imitation-learning-aloha

Every fact cites its source at commit `4180b39b634420e614be283c9336c1a62e307499`: `upstream_code` means code or a
comment of the clone, and the ref is the path from the clone root with its line. Line numbers under `MHS/` refer to
OpenMHS main at `75188b9a`. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page. The served
environment is `gym_aloha/AlohaInsertion-v0` (the card's family-config entry symbol `gym_aloha.env:AlohaEnv`).

| fact | source | ref |
|---|---|---|
| gym_aloha/AlohaInsertion-v0 is registered with entry_point gym_aloha.env:AlohaEnv, max_episode_steps 300 and kwargs obs_type pixels and task insertion | upstream_code | gym-aloha/gym_aloha/__init__.py:3-10 |
| Importing gym_aloha runs the module-level register(...) calls that create the three environment ids; the insertion registration names the entry point gym_aloha.env:AlohaEnv | upstream_code | gym-aloha/gym_aloha/__init__.py:1-29 |
| The registered environment is nondeterministic: the registration says so because even seeded rendered observations are slightly different | upstream_code | gym-aloha/gym_aloha/__init__.py:7-9 |
| For a task other than pick_and_place the action space is Box(low=-1, high=1, shape=(len(ACTIONS),), dtype=float32) | upstream_code | gym-aloha/gym_aloha/env.py:126-132 |
| ACTIONS has 14 entries: six arm targets and a normalized gripper position per arm, with the gripper 0 close and 1 open | upstream_code | gym-aloha/gym_aloha/constants.py:30-48 |
| pick_and_place uses the seven SINGLE_ARM_ACTIONS instead of the bimanual ACTIONS | upstream_code | gym-aloha/gym_aloha/env.py:119-125 |
| With obs_type pixels the observation space is a Dict with one top Box of shape (observation_height, observation_width, 3), values 0 to 255 and dtype uint8 | upstream_code | gym-aloha/gym_aloha/env.py:56-66 |
| The default observation_width is 640 and observation_height is 480 | upstream_code | gym-aloha/gym_aloha/env.py:31-34 |
| The pixels observation keeps only the top camera frame from the raw observation | upstream_code | gym-aloha/gym_aloha/env.py:188-197 |
| The task's get_observation renders top, angle and front_close at hardcoded height 480 and width 640 on every observation call | upstream_code | gym-aloha/gym_aloha/tasks/sim.py:95-97 |
| The simulation control timestep is DT = 0.02 seconds (50 Hz) | upstream_code | gym-aloha/gym_aloha/constants.py:5-6 |
| The insertion task loads gym_aloha/assets/bimanual_viperx_insertion.xml and the InsertionTask | upstream_code | gym-aloha/gym_aloha/env.py:162-165 |
| reset takes the keyword arguments seed and options | upstream_code | gym-aloha/gym_aloha/env.py:209 |
| A reset with a seed seeds the task RNG and samples the insertion peg and socket poses from that seed | upstream_code | gym-aloha/gym_aloha/env.py:209-219 |
| The insertion reset samples the peg x uniformly from 0.1 to 0.2 and the socket x from -0.2 to -0.1, both y from 0.4 to 0.6 at z 0.05 | upstream_code | gym-aloha/gym_aloha/utils.py:18-43 |
| The insertion reward is 0, 1, 2 or 3 on the way and 4 when the pin is touched; the pin-touch check is the successful insertion | upstream_code | gym-aloha/gym_aloha/tasks/sim.py:203-222 |
| step returns the observation, reward, terminated, truncated and info; terminated is reward == 4, info is_success is the same test, and AlohaEnv itself always returns truncated False | upstream_code | gym-aloha/gym_aloha/env.py:234-247 |
| The registered max_episode_steps is 300 | upstream_code | gym-aloha/gym_aloha/__init__.py:6 |
| render returns the top camera image from the MuJoCo physics | upstream_code | gym-aloha/gym_aloha/env.py:134-152 |
| close does nothing in AlohaEnv | upstream_code | gym-aloha/gym_aloha/env.py:249-250 |

Limits: the driver declares no input Limit of its own. The only bound is the environment's action space, which the
bridge derives from the fake backend and publishes as `action.values`: 14 elements, each from -1 to 1, with the
source `upstream_code` and the ref `gym-aloha/gym_aloha/env.py:127-132` (the registration declares the environment,
`gym-aloha/gym_aloha/__init__.py:3-10`). `ticks` is bounded by the bridge's `max_ticks` (10000 by default). The
`cap.world.step.v1` binding declares a 50,000 ms execution budget (`STEP_MAX_DURATION_MS` in `driver.py`). The
budget is non-cancellable and declared under CORE-100. It is a binding execution budget, not
a duration the upstream states and not a safety limit, and it changes no physics, observation, reward or action. The
device is simulated (R0), so no limit is `operator_required` and there is no site-limits overlay.

Deployment: the recorded run uses Linux arm64 and Python 3.10 (`sim.lock.json`, `environment.platform` and `.python`);
the upstream declares Python `^3.10` (`gym-aloha/pyproject.toml:24-29`) and its lock lists CPython 3.10 linux/arm64
wheels (`gym-aloha/poetry.lock:324,773,826`). The platform is a run choice. The run record has no Xvfb setting
(`sim.lock.json`; `MHS/schema/sim-lock.schema.json:25`). The insertion environment renders RGB arrays
(`gym-aloha/gym_aloha/env.py:24-34,134-152`), with three 480 x 640 renders (`gym-aloha/gym_aloha/tasks/sim.py:95-97`) of
which the `pixels` mode publishes only the top frame (`gym-aloha/gym_aloha/env.py:188-192`). The run installs the pinned
clone's `./gym-aloha` project (`sim.lock.json`, `environment.install`; `gym-aloha/pyproject.toml:1-3,21,24-29,75-77`).
The run constrains `mujoco==2.3.7`, `dm-control==1.0.14`, `numpy<2`, `gymnasium==0.29.1` and `dm-tree==0.1.8`
(`sim.lock.json`, `environment.constraints`); `environment.resolved` records the deployed releases, and the upstream
lock resolves those pins (`gym-aloha/poetry.lock:267-268,314-315,431-432,764-765,818-819`). The clone has Poetry
packaging, so the exported source is not part of the install-only configuration.

Backends: the fake backend is the package's pure Python kinematic stand-in (`fake.py`), served in the endpoint's
process. The sim backend is the registered environment through the package-specific default path:
`GymnasiumDriver` imports `env_module` (`gym_aloha`, whose module body runs the three registrations at
`gym-aloha/gym_aloha/__init__.py:1-29`; the insertion registration is at `:3-10`) and then calls
`gymnasium.make("gym_aloha/AlohaInsertion-v0", obs_type="pixels", task="insertion")`, the same construction as the
registration (`gym-aloha/README.md:88-92`); no `host.py`, child profile, custom wrapper, working-directory change or
driver method is added (`MHS/sdk/src/mhs/driver/families.py:2139-2157,2168-2174`;
`MHS/sdk/src/mhs/bridge/gymnasium.py:2135-2152`). The bridge recognises the 480 x 640 x 3 uint8 top Box
(`env.py:56-66`) as a frame and serves its descriptor (`MHS/sdk/src/mhs/bridge/gymnasium.py:78-90`). If a step
starts the first episode, the bridge first resets the environment
(`MHS/sdk/src/mhs/bridge/gymnasium.py:3255-3258`); the native reset and step both obtain rendered observations
(`env.py:227-244`). The step binding declares the 50,000 ms execution budget. `reset` accepts `seed` and `options`
(`env.py:209`); the default path has no host `reset_kwargs` profile to check.

Fidelity contract: the class-level `fidelity` describes the deployed fake — kinematic F0
`gym_aloha:AlohaInsertion-v0 (package fake: kinematic, no physics)`, `seeded` determinism from `reset(seed)`,
timestep 20 ms (the upstream control interval it stands in for, `constants.py:5`), `realtime_factor` 0, clock
`lockstep`, reset `full`, no snapshot and restore (AlohaEnv has `set_state` but no `get_state`, `env.py:252`); the
gaps say it integrates none of the contacts, friction, actuator dynamics or gravity, serves a placeholder image in
the 480 x 640 x 3 shape, uses a placeholder success rule, and was not compared with the upstream environment.
`fidelity_by_backend["sim"]` publishes the real contract — `gym_aloha:AlohaInsertion-v0 (MuJoCo 2.3.7 via
dm-control 1.0.14)`, F1, `none` determinism with `seed_control` `parameter` (`reset(seed=…)` seeds the task RNG and
insertion pose sampler; `cap.world.seed.v1` queues the seed for the next reset that omits an explicit seed,
`env.py:209-219`, `utils.py:18-38`, `MHS/sdk/src/mhs/bridge/gymnasium.py:3215-3224,3581-3596`), 20 ms
(`DT = 0.02` s, `constants.py:5-6`), `realtime_factor` 0 with no wall-clock pacing (each call advances one control
interval, `env.py:183-185,234-247`), `lockstep` (reset and step advance the environment on command,
`env.py:227,234-237`, and the bridge issues one native step per served tick,
`MHS/sdk/src/mhs/bridge/gymnasium.py:3272-3282`), full reset (the reset samples the insertion pose and resets the
control environment, `env.py:209-232`, and the insertion task restores arm positions, controls and both object
poses, `tasks/sim.py:160-170`), and no snapshot and restore (this backend exposes frame descriptors and has no MHS
checkpoint profile; upstream includes standalone file helpers and an environment setter,
`state_io.py:12-14,31-47,52-68`, `env.py:24-288,252`, `MHS/sdk/src/mhs/driver/families.py:2104-2116,2186-2192`).
The gaps name the hardcoded three-camera 480 x 640 render (`tasks/sim.py:95-97`), contacts that use primitive peg
and socket collision geometry with configured friction and joint drives that use position actuators with fixed
gains and control ranges (`bimanual_viperx_insertion.xml:8-22,27-46`, `tasks/sim.py:177-209`), the 20 ms control call
whose integration interval and substep count are inherited from MuJoCo and dm_control and are not stated by the
pinned clone (`env.py:183-185,234-237`, `scene.xml:2`), the in-process stop (`AlohaEnv.close()` is a no-op,
`env.py:249-250`, `MHS/sdk/src/mhs/driver/families.py:2139-2157`,
`MHS/sdk/src/mhs/bridge/gymnasium.py:3250-3258,3272-3282,3852-3866`), the missing physical-device validation record
(`MHS/spec/05-fidelity.md:115-121`), the 50,000 ms step budget, and the variation in rendered observations even after
seeding (`gym_aloha/__init__.py:7-9`).

Safety: simulated R0 device. The endpoint opens the registered environment in-process. OpenMHS latches the e-stop
and fences new world calls; after it no step or reset is accepted until `mhs.safety.reset` clears the latch (a
simulator needs no operator for that), and the state stays readable. `AlohaEnv.close()` is a no-op
(`env.py:249-250`), so the latch is the whole stop and no upstream stop is claimed. No hardware backend and no
hardware run.

Tags: aloha, bimanual, insertion, manipulation, imitation-learning, simulation, gymnasium
