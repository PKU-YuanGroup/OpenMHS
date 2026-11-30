# Facts and tags for gh.abrar2652/imitation-learning-aloha

Every fact cites its source at commit `4180b39b634420e614be283c9336c1a62e307499`: `upstream_code` means code or a
comment of the clone, and the ref is the path from the clone root with its line. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page. The served
environment is `gym_aloha/AlohaInsertion-v0` (the card's family-config entry symbol `gym_aloha.env:AlohaEnv`),
registered when `gym_aloha` is imported (`driver.py`'s `env_module`).

| fact | source | ref |
|---|---|---|
| Importing gym_aloha runs the module-level register(...) call that puts gym_aloha/AlohaInsertion-v0 in the registry | upstream_code | gym-aloha/gym_aloha/__init__.py:1-11 |
| gym_aloha/AlohaInsertion-v0 is registered with entry_point gym_aloha.env:AlohaEnv, max_episode_steps 300 and kwargs obs_type pixels and task insertion | upstream_code | gym-aloha/gym_aloha/__init__.py:3-10 |
| The registered environment is nondeterministic: the registration says so because even seeded rendered observations are slightly different | upstream_code | gym-aloha/gym_aloha/__init__.py:7-9 |
| For a task other than pick_and_place the action space is Box(low=-1, high=1, shape=(len(ACTIONS),), dtype=float32) | upstream_code | gym-aloha/gym_aloha/env.py:126-132 |
| ACTIONS has 14 entries: six arm targets and a normalized gripper position per arm, with the gripper 0 close and 1 open | upstream_code | gym-aloha/gym_aloha/constants.py:30-48 |
| pick_and_place uses the seven SINGLE_ARM_ACTIONS instead of the bimanual ACTIONS | upstream_code | gym-aloha/gym_aloha/env.py:119-125 |
| With obs_type pixels the observation space is a Dict with one top Box of shape (observation_height, observation_width, 3), values 0 to 255 and dtype uint8 | upstream_code | gym-aloha/gym_aloha/env.py:56-66 |
| The default observation_width is 640 and observation_height is 480 | upstream_code | gym-aloha/gym_aloha/env.py:31-34 |
| The pixels observation keeps only the top camera frame from the raw observation | upstream_code | gym-aloha/gym_aloha/env.py:188-197 |
| BimanualViperXTask.get_observation renders three 480 x 640 camera frames (top, angle and front_close) on every call, whatever the constructor's observation_width/observation_height | upstream_code | gym-aloha/gym_aloha/tasks/sim.py:89-99 |
| render() always calls _render(visualize=True), and _render uses visualization_width/height in that branch, so observation_width/observation_height never size a task render | upstream_code | gym-aloha/gym_aloha/env.py:134-143 |
| obs_type state raises NotImplementedError, so no state-only observation type exists | upstream_code | gym-aloha/gym_aloha/env.py:49-50 |
| The simulation control timestep is DT = 0.02 seconds (50 Hz) | upstream_code | gym-aloha/gym_aloha/constants.py:5-6 |
| The insertion task loads gym_aloha/assets/bimanual_viperx_insertion.xml and the InsertionTask | upstream_code | gym-aloha/gym_aloha/env.py:162-165 |
| A reset with a seed seeds the task RNG and samples the insertion peg and socket poses from that seed | upstream_code | gym-aloha/gym_aloha/env.py:209-219 |
| The insertion reset samples the peg x uniformly from 0.1 to 0.2 and the socket x from -0.2 to -0.1, both y from 0.4 to 0.6 at z 0.05 | upstream_code | gym-aloha/gym_aloha/utils.py:18-43 |
| The insertion reward is 0, 1, 2 or 3 on the way and 4 when the pin is touched; the pin-touch check is the successful insertion | upstream_code | gym-aloha/gym_aloha/tasks/sim.py:203-222 |
| step returns the observation, reward, terminated, truncated and info; terminated is reward == 4, info is_success is the same test, and AlohaEnv itself always returns truncated False | upstream_code | gym-aloha/gym_aloha/env.py:234-247 |
| The registered max_episode_steps is 300 | upstream_code | gym-aloha/gym_aloha/__init__.py:6 |
| render returns the top camera image from the MuJoCo physics | upstream_code | gym-aloha/gym_aloha/env.py:134-152 |
| close does nothing in AlohaEnv | upstream_code | gym-aloha/gym_aloha/env.py:249-250 |

Limits: the driver declares none of its own. The only bound is the environment's action space, which the bridge
derives from the fake backend and publishes as `action.values`: 14 elements, each from -1 to 1, with the source
`upstream_code` and the ref `gym-aloha/gym_aloha/env.py:127-132` (the registration declares the environment,
`gym-aloha/gym_aloha/__init__.py:3-10`). `ticks` is bounded by the bridge's `max_ticks` (10000 by default). The device
is simulated (R0), so no limit is `operator_required` and there is no site-limits overlay.

Backends: `fake` is the package's pure-Python stand-in (`.fake:FakeAlohaEnv`). `sim` is `make_sim_env` in
`driver.py`, a module-level factory (so it is not part of the locked string backend table): it imports `gym_aloha`
(the module body runs `register(...)` at `gym-aloha/gym_aloha/__init__.py:3-11`) and builds the registered
environment with `gymnasium.make(env_id, **env_kwargs)`, exactly the environment the implicit `sim` path would
build. The factory then wraps that environment in a pass-through that carries observation arrays of 1024 or more
values losslessly as a base64 envelope with dtype, shape and raw bytes. The task's 480 x 640 x 3 top frame
(`gym-aloha/gym_aloha/tasks/sim.py:95-97`, copied at `env.py:192`) is 921600 `uint8` values; as a JSON number list it
is what pushes the 5000 ms `cap.world.step.v1` class bound (`MHS/spec/capabilities.json:422`), while the envelope
decodes to exactly the same values. Nothing is resized, cropped or dropped; the action space, observation space,
physics, reward, terminal flags and observation values are the upstream ones.

Fidelity contract: the class-level `fidelity` describes the fake backend: engine `gym_aloha:AlohaInsertion-v0
pure-Python kinematic fake (no MuJoCo)`, level F0, determinism `seeded` with `seed_control` `parameter`, timestep 0,
`realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore (AlohaEnv has `set_state` but no
`get_state`, `env.py:252`). The fake is kinematic, returns a 4 x 4 x 3 stand-in image, uses Python's
`random.Random`, and its success rule is a placeholder, as its gaps say.

`fidelity_by_backend["sim"]` describes the real simulator: engine `gym_aloha:AlohaInsertion-v0 (dm_control
MuJoCo)`, level F1, determinism `statistical` with `seed_control` `parameter` (the registration sets
`nondeterministic=True`, `gym-aloha/gym_aloha/__init__.py:7-9`), timestep 20 ms (`DT = 0.02` s, `constants.py:5`),
`realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and restore. Its gaps state that the task renders
three 480 x 640 frames, that the pixels mode returns the top one, that large arrays are carried losslessly in a base64
envelope, that there is no wall-clock pacing, and that no physical device was modelled or validated.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state
stays readable. No hardware backend and no hardware run.

Tags: aloha, bimanual, insertion, manipulation, imitation-learning, simulation, gymnasium
