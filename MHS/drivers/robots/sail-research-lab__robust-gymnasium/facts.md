# Facts and tags for gh.sail-research-lab/robust-gymnasium

This card names five class entry symbols: `CartPoleEnv` (`robust_gymnasium/envs/classic_control/cartpole.py:19`),
`MountainCarEnv` (`mountain_car.py:16`), `Continuous_MountainCarEnv` (`continuous_mountain_car.py:27`), `PendulumEnv`
(`pendulum.py:18`) and `AcrobotEnv` (`acrobot.py:28`). One package implements one device, so this driver serves the
first confirmed symbol, `robust_gymnasium.envs.classic_control.cartpole:CartPoleEnv` (CartPole-v1). The other four
symbols were checked to exist and are not implemented here.

Every fact below cites `upstream_code` or `vendor_doc` at commit `af6de64d92793ef4c01b80e51e3f2bcd35f8066b`. The same
facts are in `driver.py`; `reference.json` is generated from the driver, not from this page.
Line numbers under `MHS/` refer to OpenMHS commit `6accc1ab`.

| fact | source | ref |
|---|---|---|
| The action space is Discrete(2): the only valid actions are the integers 0 and 1 | upstream_code | robust_gymnasium/envs/classic_control/cartpole.py:149 |
| Action 1 applies a push of +force_mag and any other valid action applies -force_mag | upstream_code | robust_gymnasium/envs/classic_control/cartpole.py:169 |
| The model constants are gravity 9.8, cart mass 1.0, pole mass 0.1, pole half-length 0.5, force magnitude 10.0, integration step 0.02 s and the euler integrator | upstream_code | robust_gymnasium/envs/classic_control/cartpole.py:123-131 |
| The episode fails when the pole angle leaves 12 degrees or the cart position leaves 2.4 | upstream_code | robust_gymnasium/envs/classic_control/cartpole.py:134-135 |
| The observation bounds are twice the failure thresholds: cart position +-4.8, pole angle about +-0.418 rad, and the two velocity bounds are the float32 maximum | upstream_code | robust_gymnasium/envs/classic_control/cartpole.py:134-150 |
| The observation has four elements: cart position, cart velocity, pole angle and pole angular velocity | upstream_code | robust_gymnasium/envs/classic_control/cartpole.py:42-49 |
| step returns the state as a float32 numpy array | upstream_code | robust_gymnasium/envs/classic_control/cartpole.py:232 |
| The episode terminates when the cart position or the pole angle crosses its threshold | upstream_code | robust_gymnasium/envs/classic_control/cartpole.py:196-201 |
| The constructor's sutton_barto_reward default is False | upstream_code | robust_gymnasium/envs/classic_control/cartpole.py:118-121 |
| When sutton_barto_reward is False every step pays 1.0, including the terminating step, and 0.0 after the episode; when it is True a non-terminal step pays 0.0 and a terminal or post-terminal step pays -1.0 | upstream_code | robust_gymnasium/envs/classic_control/cartpole.py:203-227 |
| CartPoleEnv.step always reports truncated=False; the episode length limit is the TimeLimit wrapper that make() adds | upstream_code | robust_gymnasium/envs/classic_control/cartpole.py:231-232 |
| CartPole-v1 is registered with entry point robust_gymnasium.envs.classic_control.cartpole:CartPoleEnv and max_episode_steps=500 | upstream_code | robust_gymnasium/envs/__init__.py:27-33 |
| CartPoleEnv is declared as a gymnasium.Env subclass, not a robust_gymnasium.Env subclass | upstream_code | robust_gymnasium/envs/classic_control/cartpole.py:19 |
| robust_gymnasium.make constructs the entry point and then raises TypeError unless it is an instance of the package's own robust_gymnasium.Env class | upstream_code | robust_gymnasium/envs/registration.py:769-781 |
| robust_gymnasium.Wrapper.__init__ asserts that the environment it wraps is a robust_gymnasium.Env, so the package's TimeLimit wrapper cannot wrap CartPoleEnv | upstream_code | robust_gymnasium/core.py:309 |
| The README installs the repository editable with pip install -e . | vendor_doc | README.md:409-415 |
| pyproject.toml declares classic-control and classic_control in [project.optional-dependencies], two keys that normalize to the same extra name | upstream_code | pyproject.toml:36-46 |
| reset() accepts the keyword-only seed and options arguments | upstream_code | robust_gymnasium/envs/classic_control/cartpole.py:234-239 |
| reset() accepts options and uses the default bounds -0.05 and 0.05; it draws the four state values uniformly between low and high | upstream_code | robust_gymnasium/envs/classic_control/cartpole.py:243-246 |
| The model is a cart on a frictionless track with an un-actuated pole joint; an action is a fixed-magnitude push | upstream_code | robust_gymnasium/envs/classic_control/cartpole.py:25-35 |

The reset-options helper is imported from the installed `gymnasium` package (`cartpole.py:13`), not from this clone.
The clone carries an identical copy at `robust_gymnasium/envs/classic_control/utils.py:32-46`; the fake mirrors that
logic but the fact above cites the call in `cartpole.py`, which is the code that decides the defaults.

## Limits

The driver declares no `Limit`. The bridge derives the only action bound from the environment itself: `Discrete(2)`
makes `action.index` run from 0 to 1, with the source `upstream_code` and the ref
`robust_gymnasium/envs/classic_control/cartpole.py:149`. The bridge's `max_ticks` default of 10000 and the catalogue's
`cap.world.step.v1` `ticks` maximum of 10000 are SDK/catalogue configuration, not a bound stated by the clone, so they
are not written as a driver Limit and no number is copied into a Fact. The device is simulated R0, so no bound is
`operator_required`.

## Install

The README documents `pip install -e .` (`README.md:409-415`, also `README.md:424-429`). The clone ships packaging
(`setup.py:45`, `pyproject.toml:3-11`). The duplicate normalized extra names block the metadata build
(`pyproject.toml:36-46`). The run uses the documented editable route's fallback, which imports the pinned source from
`PYTHONPATH` and installs the dependencies recorded in `sim.lock.json` (`environment.install`,
`environment.resolved`, `environment.run_env`). The fallback is legitimate for this packaging defect.

The recorded run uses `linux/arm64` with Python 3.10 (`sim.lock.json` `environment.platform`, `environment.python`).
The recorded run uses no display (`sim.lock.json` `environment.display`). The factory uses CartPole's default
`render_mode=None`, so reset and step do not invoke rendering
(`robust_gymnasium/envs/classic_control/cartpole.py:118-119,229-230,249-275`).

The fallback's dependency set covers the eager imports: NumPy and Gymnasium
(`robust_gymnasium/envs/classic_control/cartpole.py:9-16`), MuJoCo, GLFW and ImageIO
(`robust_gymnasium/envs/robust_mujoco/__init__.py:1-2`,
`robust_gymnasium/envs/robust_mujoco/mujoco_rendering.py:5-8`), PettingZoo
(`robust_gymnasium/envs/robust_ma_mujoco/mujoco_multi.py:23-26`) and OpenAI
(`robust_gymnasium/envs/llm_guide_robust/gpt_collect.py:1-5`). `cloudpickle` and `typing-extensions` are declared in
the package metadata (`pyproject.toml:27-33`), and `cloudpickle` is imported lazily
(`robust_gymnasium/vector/utils/misc.py:19-25`). `farama-notifications` is declared and imported under a guard
(`robust_gymnasium/__init__.py:74-81`).

The exact upstream version matches are `full_requirements.txt:70` NumPy `1.23.5`, `:68` MuJoCo `2.3.3`, `:43` GLFW
`2.7.0`, `:49` ImageIO `2.34.1`, `:87` PettingZoo `1.24.3`, `:14` cloudpickle `3.0.0`, `:28` Farama Notifications
`0.0.4`, `:1` absl-py `2.1.0`, `:26` etils `1.7.0`, `:96` PyOpenGL `3.1.7` and `:88` Pillow `10.3.0`. Gymnasium is
selected at the `>=0.29.1` floor (`requirements.txt:38`) rather than the upstream `0.28.1`
(`full_requirements.txt:45`). OpenAI is a run selection at `1.58.1` and typing-extensions at `4.16.0`
(`sim.lock.json` `environment.constraints`, `environment.resolved`); the recorded run selects
`typing-extensions==4.16.0`, within the checkout's `>=4.3.0` requirement (`pyproject.toml:31`). Those
full-requirements lines support versions; they do not establish the transitive dependency relationships.

## Fidelity contract

`fidelity = {...}` in `driver.py` describes the fake backend: engine `robust_gymnasium:CartPole-v1`, level F1
(rigid-body equations of a cart and a pole), determinism `seeded` with `seed_control` `parameter`, timestep 20 ms
(`tau = 0.02` s, `cartpole.py:130`), `realtime_factor` 0, clock `lockstep`, reset `full`, snapshot/restore not
offered. The `gaps` say what is not modelled: contacts, friction, actuator dynamics, sensor noise and wall-clock
pacing, that the fake is not the upstream environment, and that the fake applies the registration's 500-step time
limit itself.

`fidelity_by_backend["sim"]` in `driver.py` is the real simulator's contract: engine
`robust_gymnasium 0.1.0 / CartPoleEnv (CartPole-v1 entry class, unwrapped)` (`robust_gymnasium/__init__.py:58`,
`envs/__init__.py:27-33`), level F1 under the batch convention (the fixed-magnitude push, coupled accelerations and
Euler integration at `cartpole.py:123-131,169-194`), determinism `none` with the reset and replay gap, timestep
20 ms, clock `lockstep`, reset `full`, no snapshot/restore (`snapshot_restore=False`). The factory constructs the
pinned class with its default constructor arguments, without a stand-in, wrapper or patch; the fork rejects the class
after construction and before wrapper application (`registration.py:752-783,813-828`), so the registration's 500-step
`TimeLimit` wrapper (`envs/__init__.py:27-33`) is not applied and step always reports `truncated=False`
(`cartpole.py:231-232`). The 20 ms interval is `tau = 0.02` s with one Euler update per native call
(`cartpole.py:130-131,163-194`; `MHS/sdk/src/mhs/bridge/gymnasium.py:3265-3284`), with no frame skip.
`realtime_factor` 0: `render_mode` defaults to None, step's render call is guarded, and the only throttle
(pygame's clock) is in the human render branch (`cartpole.py:118-119,229-232,341-344`). `clock` `lockstep` means
one native state advance per executed bridge tick (`MHS/sdk/src/mhs/bridge/gymnasium.py:3265-3284`). Reset `full`
replaces `self.state` and clears `steps_beyond_terminated` (`cartpole.py:234-251`), and the bridge clears tick,
reward and terminal flags (`MHS/sdk/src/mhs/bridge/gymnasium.py:3638-3647`). The returned observation is the four
state variables (`cartpole.py:42-49,168,232`). Determinism is `none`: reset forwards the seed to the installed
Gymnasium base class and draws the four initial state components through `self.np_random.uniform`, step updates the
state by Euler integration, and reset and step return float32 observations (`cartpole.py:168-194,234-251`). Replay
equality is unverified. `cap.world.seed.v1` queues a seed for the next reset that omits an explicit seed
(`MHS/sdk/src/mhs/bridge/gymnasium.py:3209-3218,3600-3620`); the profile's `reset_kwargs` matches both upstream
keyword-only parameters (`cartpole.py:234-239`), and the SDK state hash includes the episode counter
(`MHS/sdk/src/mhs/bridge/gymnasium.py:3170-3179,3644-3647`). The snapshot gap names the scalar class with no state
checkpoint API (`cartpole.py:118-357`) and the host profile's excluded checkpoint binding
(`MHS/sdk/docs/sim-host.md:107-110`; `MHS/sdk/src/mhs/bridge/gymnasium.py:2203-2211`). The sim stop is the SDK
isolated host's built-in halt, which refuses to advance the simulation and is not an upstream function.

## Safety

Simulated R0 device: no hardware backend and no machine stop exist. On the fake backend the runtime's software latch
is the e-stop; after it no step or reset is accepted until `mhs.safety.reset` clears the latch, while the last
observation stays readable. On the sim backend the stop is the SDK isolated host's built-in halt: the host fences the
world and refuses step and reset until the safety reset clears the halt flag, and it does not rewind the simulation.
The fake backend is a pure Python re-implementation of the clone's equations and time limit; it was never compared
with the upstream environment. The sim backend constructs the pinned CartPole entry class through the SDK's isolated
host. The package is model-authored and the lock records `reviewed_by: null`.

Tags: cartpole, classic-control, robust-reinforcement-learning, simulation, gymnasium
