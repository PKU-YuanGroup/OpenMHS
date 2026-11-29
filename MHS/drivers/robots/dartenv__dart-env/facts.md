# Facts and tags for gh.dartenv/dart-env

Every fact cites its source at commit `43e5f8c17b534e180e2340ec2ef405950ad7f542`: `upstream_code` is code of the
clone (the clone's README and docs were not needed). The same facts are written into `driver.py` (`facts = [...]`);
the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| Copy-v0 is registered with entry point gym.envs.algorithmic:CopyEnv and max_episode_steps=200 | upstream_code | gym/envs/__init__.py:6-11 |
| The action space is a three-tuple of Discrete spaces: left or right movement, a write flag with 2 values, and a character in 0 .. base - 1 | upstream_code | gym/envs/algorithmic/algorithmic_env.py:74-80 |
| The observation space is Discrete(base + 1): the character under the read head, and the blank index base when the head is out of bounds | upstream_code | gym/envs/algorithmic/algorithmic_env.py:81-83 |
| The movements are left and right and the read head starts at index 0 | upstream_code | gym/envs/algorithmic/algorithmic_env.py:244-245 |
| The observation is the input character at the read head; a position below 0 or past the tape returns the blank index base | upstream_code | gym/envs/algorithmic/algorithmic_env.py:251-261 |
| A correct write earns +1, a wrong character earns -0.5 and ends the episode, and a step without a write earns 0 | upstream_code | gym/envs/algorithmic/algorithmic_env.py:162-188 |
| The episode also ends when the write head reaches the target length, and a step that passes the time limit earns -1 and ends the episode | upstream_code | gym/envs/algorithmic/algorithmic_env.py:186-192 |
| The time limit is input_width + len(target) + 4 steps | upstream_code | gym/envs/algorithmic/algorithmic_env.py:198-203 |
| A reset draws a tape length of randint(3) + min_length and derives the target from that tape | upstream_code | gym/envs/algorithmic/algorithmic_env.py:219-230 |
| The Copy task's target is the input tape itself | upstream_code | gym/envs/algorithmic/copy_.py:12-13 |
| The minimum tape length starts at 2 (AlgorithmicEnv's starting_min_length default) | upstream_code | gym/envs/algorithmic/algorithmic_env.py:49 |
| The environment raises min_length by one after its promotion window and caps it at 30 | upstream_code | gym/envs/algorithmic/algorithmic_env.py:205-217 |
| AlgorithmicEnv.seed seeds the environment from gym.utils.seeding | upstream_code | gym/envs/algorithmic/algorithmic_env.py:91-93 |
| CopyEnv's constructor defaults are base=5 and chars=True | upstream_code | gym/envs/algorithmic/copy_.py:9 |

Limits: the driver declares none of its own. The Copy-v0 environment is simulated (R0). Its action is a Tuple of
three `Discrete` spaces. The Gymnasium bridge types each element and publishes limits at `action.items[0]`
(movement, 0..1), `action.items[1]` (write flag, 0..1) and `action.items[2]` (character, 0..4) from the fake's
action space. A value outside those ranges is refused with `MHS.SAFETY.ENVELOPE_VIOLATION` before `env.step`.
The fake still asserts `action_space.contains` as upstream `step` does (`algorithmic_env.py:163`) for a value
that has already passed the envelope.

Fidelity contracts (`driver.py`): the class-level `fidelity` is the FAKE backend's contract: engine
`analytic:FakeCopyEnv` (a pure Python tape and write head with no gym or numpy), level F0 (an event-driven analytic
stand-in with no dynamics), determinism `seeded` with `seed_control` `parameter`, timestep 0 because commands advance
the world one discrete transition at a time, `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and
restore. Its gaps say the stand-in draws tapes with Python's `random.Random` while upstream uses numpy's
`RandomState` (`algorithmic_env.py:91-93`), that its reset keeps the class-level curriculum counters
(`algorithmic_env.py:64`, `:73`, `:205-217`), that it does not model the registered 200-step TimeLimit wrapper, and
that it was not compared with the upstream environment.

`fidelity_by_backend["sim"]` is the REAL simulator's complete contract: the `gym.make("Copy-v0")` backend
(`gym/envs/__init__.py:6-11`, `gym/envs/registration.py:94-96`), engine
`gym:gym.envs.algorithmic.copy_:CopyEnv` (Copy-v0), level F0 because its step is a discrete analytic transition of the
tape and write heads (`algorithmic_env.py:162-196`), determinism `none` with `seed_control` `parameter`:
`AlgorithmicEnv.seed` calls `gym.utils.seeding.np_random` (`algorithmic_env.py:91-93`, `gym/utils/seeding.py:11-19`)
and reset draws the tape from that RandomState (`algorithmic_env.py:227` and `:263-264`), but the deployed bridge's
`state_hash` includes the episode and tick counters (`MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1397`), the episode
counter increments on every reset (`:1861-1862`), and reset does not reset the class-level curriculum or the RNG
stream, so no whole-path replay equality is claimed. `timestep_ms` is 0 because the upstream states no timestep or
frame-skip constant and `step` only increments `self.time` (`algorithmic_env.py:168`); `realtime_factor` 0 because
step and reset do not sleep; clock `lockstep`; reset `partial` because the episode state is reinitialized
(`algorithmic_env.py:220-230`) but the class-level curriculum counters persist (`algorithmic_env.py:64`, `:73`,
`:205-217`) and the RNG stream continues unless a seed is supplied; no snapshot or restore, because CopyEnv has no
`get_state`/`set_state` and the driver declares no `checkpoint_by_backend`
(`MHS/sdk/src/mhs/bridge/gymnasium.py:1013-1015`). The registered 200-step TimeLimit wrapper is present
(`gym/envs/__init__.py:6-11`, `gym/envs/registration.py:94-96`) but inert: the environment's own time limit is
`input_width + len(target) + 4` (`algorithmic_env.py:198-203`), at most 68 for Copy-v0 because `min_length` is capped
at 30 (`:205-217`), Copy's target is the input tape (`copy_.py:12-13`), and `randint(3)` is at most 2 (`:227`). Its gaps say no rigid-body dynamics, contacts, actuators,
sensors or noise are modelled; no physical device was compared and F3 is not claimed; the upstream states no
timestep/frame-skip constant; there is no wall-clock pacing; reset is partial as above; determinism is not claimed for
the bridge reasons above; the Tuple action elements are not runtime-bounded (the environment asserts at
`algorithmic_env.py:163`); autoreset is enabled; and no snapshot or restore is offered.

Safety: simulated R0 device. The e-stop is the runtime's software latch; after it no step or reset is accepted
until `mhs.safety.reset` clears the latch, and the state stays readable. No hardware stop exists and none is claimed.

Tags: algorithmic, copy, gym, reinforcement-learning, simulation, world-model
