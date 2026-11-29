# Facts and tags for gh.farama-foundation/gymnasium

Every fact cites its source at commit `d77197c284406e6094c9d1a74d4988a8749ce849`. The same facts are written into
`driver.py` (`facts = [...]`); the reference file is generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| The action space is Discrete(2): the integer action 0 or 1 | upstream_code | gymnasium/envs/classic_control/cartpole.py:151 |
| Action 1 pushes the cart with +force_mag and any other action with -force_mag | upstream_code | gymnasium/envs/classic_control/cartpole.py:171 |
| The physics constants are gravity 9.8, masscart 1.0, masspole 0.1, length 0.5 (half the pole's length), force_mag 10.0 and tau 0.02 s between state updates, integrated with the euler scheme | upstream_code | gymnasium/envs/classic_control/cartpole.py:125-133 |
| The failure thresholds are 12 degrees for the pole angle and 2.4 for the cart position | upstream_code | gymnasium/envs/classic_control/cartpole.py:136-137 |
| The episode terminates when the cart position or the pole angle passes its threshold | upstream_code | gymnasium/envs/classic_control/cartpole.py:199-204 |
| The observation is [cart position, cart velocity, pole angle, pole angular velocity] with the bounds +-4.8, +-inf, about +-0.418 rad (24 degrees) and +-inf | upstream_code | gymnasium/envs/classic_control/cartpole.py:44-51 |
| The reward is +1 for every step, including the step that terminates the episode, and 0 after it | upstream_code | gymnasium/envs/classic_control/cartpole.py:206-221 |
| CartPole-v1 is registered with max_episode_steps=500 | upstream_code | gymnasium/envs/__init__.py:26-32 |
| CartPoleEnv.step never truncates: the time limit is the TimeLimit wrapper that gymnasium.make adds | upstream_code | gymnasium/envs/classic_control/cartpole.py:226 |
| A reset draws the four state values uniformly from (-0.05, 0.05) | upstream_code | gymnasium/envs/classic_control/cartpole.py:238-243 |
| The reset option low or high replaces a bound of that draw (low must not exceed high) | upstream_code | gymnasium/envs/classic_control/utils.py:35-44 |

Limits: the driver declares none. The only bound is the action space, which the bridge derives from the environment
(`Discrete(2)`: `action.index` from 0 to 1, with the source `upstream_code` and the ref
`gymnasium/envs/classic_control/cartpole.py:151`), and `ticks` (1 to `max_ticks`, 10000 by default). The device is
simulated (R0), so no limit is `operator_required`.

Fidelity contract (`driver.py`): the class-level `fidelity` is the FAKE backend's contract. The fake is a pure Python
stand-in (`fake.py`); it re-implements the CartPole equations and euler step (`cartpole.py:177-195`) but never calls
`CartPoleEnv.step` (`cartpole.py:165-227`), so its level is F0. Its start state comes from Python's `random.Random`;
the upstream reset seeds numpy's generator (`cartpole.py:235`, `gymnasium/core.py:169-171`) and draws from it
(`cartpole.py:243`). The fake gaps say what the stand-in leaves out and that it was not compared with the upstream
environment.

The real simulator's contract is `fidelity_by_backend["sim"]`: `gymnasium.make("CartPole-v1")` builds `CartPoleEnv`,
which integrates the cart-pole equations with NumPy's euler step (`cartpole.py:133` and `:172-195`), so the engine is
that class and the level is F1 (rigid-body equations of motion, no contacts). The sim determinism is `none`:
`CartPoleEnv.reset` seeds its NumPy generator (`cartpole.py:235`; `gymnasium/core.py:170-171`) and `step` draws no
random numbers (`cartpole.py:165-227`), so the native trajectory is seeded, but the Gymnasium bridge mixes the
incrementing episode counter into its state hash (`MHS/sdk/src/mhs/bridge/gymnasium.py:1388-1396,1862`), so seeded
hash equality across successive resets of one endpoint is not established. `timestep_ms` is 20 ms (`tau = 0.02` s,
`cartpole.py:132`); `realtime_factor` is 0 and the clock is `lockstep` because only a step advances the state
(`cartpole.py:186-197`; `metadata render_fps` 50 at `:115-117` is the human renderer's rate), reset is `full`
(`cartpole.py:235-244`; `gymnasium/wrappers/common.py:150-151`), and snapshot/restore is false (`reset`/`step`/`close`
at `cartpole.py:229`, `:165`, `:347`). The sim gaps say what the real simulator does not model and that no physical
device was compared.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step or
reset is accepted until `mhs.safety.reset` clears the latch (a simulator needs no operator for that), and the state
stays readable.

Tags: cartpole, classic-control, reinforcement-learning, simulation, gymnasium
