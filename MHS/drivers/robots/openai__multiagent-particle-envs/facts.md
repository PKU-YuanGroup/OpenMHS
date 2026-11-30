# Facts and tags for gh.openai/multiagent-particle-envs

Every fact cites its source at commit `83ba4d1aeb00282f7c4acd6912435b3ca642c227`: `vendor_doc` (a text file of the
clone such as README.md or docs/*.md, or a PDF page as `docs/manual.pdf:PAGE`) or
`upstream_code` (`path/in/clone.py:LINE`). The same list is in `driver.py`; the reference file is generated from the
driver, not from this page.

| fact | source | ref |
|---|---|---|
| The clone registers `MultiagentSimple-v0` with entry point `multiagent.envs:SimpleEnv` and `max_episode_steps=100` | upstream_code | `multiagent/__init__.py:9-15` |
| The clone registers `MultiagentSimpleSpeakerListener-v0` with entry point `multiagent.envs:SimpleSpeakerListenerEnv` and `max_episode_steps=100` | upstream_code | `multiagent/__init__.py:17-21` |
| The registered entry module is the string `multiagent.envs` and the clone at the pin has no `multiagent/envs.py` | upstream_code | `multiagent/__init__.py:11` |
| Importing `multiagent` calls `input()` unless `SUPPRESS_MA_PROMPT` is 1 | upstream_code | `multiagent/__init__.py:31-32` |
| The README says to install the checkout with `pip install -e .` | vendor_doc | `README.md:14` |
| The README says to build the environment the way `make_env.py` does | vendor_doc | `README.md:21` |
| `setup.py` installs `find_packages()` and declares `gym` and `numpy-stl` | upstream_code | `setup.py:9-12` |
| `make_env` builds a `MultiAgentEnv` from a scenario's `make_world`, `reset_world`, `reward` and `observation` callbacks | upstream_code | `make_env.py:32-44` |
| The scenarios loader uses `imp.load_source` | upstream_code | `multiagent/scenarios/__init__.py:1-7` |
| `MultiAgentEnv` imports `MultiDiscrete` at module load | upstream_code | `multiagent/environment.py:5` |
| `multi_discrete` imports `gym.spaces.prng` | upstream_code | `multiagent/multi_discrete.py:7` |
| `MultiAgentEnv` builds each observation space with `spaces.Box(..., dtype=np.float32)` | upstream_code | `multiagent/environment.py:69` |
| The simple scenario has one movable agent that is silent and does not collide, and one landmark that does not move or collide | upstream_code | `multiagent/scenarios/simple.py:9-19` |
| The world has two position dimensions, a 0.1 s timestep and damping 0.25 | upstream_code | `multiagent/core.py:90-96` |
| The physical action space of a movable agent is `Discrete(world.dim_p * 2 + 1)` | upstream_code | `multiagent/environment.py:43-49` |
| `discrete_action_input` defaults to False, whose comment describes the action as a one-hot N-dimensional vector | upstream_code | `multiagent/environment.py:30-31` |
| With `discrete_action_input` true, action 1 sets the x force to -1, 2 to +1, 3 sets the y force to -1 and 4 to +1 | upstream_code | `multiagent/environment.py:164-167` |
| With `discrete_action_input` false and `discrete_action_space` true, the x force is `action[0][1] - action[0][2]` and the y force is `action[0][3] - action[0][4]` | upstream_code | `multiagent/environment.py:173-175` |
| When `discrete_action_input` is false, `InteractivePolicy` builds the 5-element vector and puts 1.0 at the selected index | upstream_code | `multiagent/policy.py:24-40` |
| The physical action is multiplied by a sensitivity of 5.0 when `agent.accel` is None | upstream_code | `multiagent/environment.py:178-181` |
| A reset draws the agent and landmark positions uniformly from -1 to +1 and zeroes their velocities | upstream_code | `multiagent/scenarios/simple.py:32-39` |
| The observation concatenates the agent velocity with each landmark position relative to the agent | upstream_code | `multiagent/scenarios/simple.py:45-50` |
| The reward is the negative squared distance between the agent and the first landmark | upstream_code | `multiagent/scenarios/simple.py:41-43` |
| The world integrates velocity with damping and `force/mass*dt`, then position with `velocity*dt` | upstream_code | `multiagent/core.py:158-169` |
| An agent's mass is 1.0 and its motor noise is None | upstream_code | `multiagent/core.py:47-69` |
| The world applies action noise only when `u_noise` is set | upstream_code | `multiagent/core.py:138` |
| `MultiAgentEnv.step` returns per-agent observation, reward and done lists plus an info dict | upstream_code | `multiagent/environment.py:80-104` |
| `MultiAgentEnv.reset` calls the scenario reset callback and returns a list of per-agent observations | upstream_code | `multiagent/environment.py:106-116` |
| A missing done callback makes every done flag False | upstream_code | `multiagent/environment.py:132-135` |
| The observation space is a `Box` from -inf to +inf with shape `(obs_dim,)` for each agent | upstream_code | `multiagent/environment.py:67-69` |
| `make_env` without `benchmark` passes no done callback to `MultiAgentEnv` | upstream_code | `make_env.py:40-44` |
| `make_env` does not apply the registration's `max_episode_steps=100` `TimeLimit` | upstream_code | `make_env.py:40-44` |
| The README says the code base is an archive and that the maintained version is PettingZoo | vendor_doc | `README.md:1-5` |

## What the package serves

The card's two entry symbols are the strings in the `gym.register` calls; the clone has no `multiagent/envs.py` at
the pinned commit, so neither registered environment id can be constructed through `gym.make`. The package therefore
names the class the documented factory builds, `multiagent.environment:MultiAgentEnv` (`make_env.py:32-44`), and
serves the single-agent `multiagent/scenarios/simple.py` world that `MultiagentSimple-v0` was meant to register. The
speaker-listener registration and the other scenarios of the clone are not served. Gate G7 reports
`NOT_AN_ENTRY_SYMBOL` for the different `native`; that warning is recorded in `RESULT.json`.

## The two backends

The fake backend is `fake.py`, a pure Python stand-in because the upstream imports legacy gym and numpy
(`multiagent/environment.py:1-5`, `setup.py:12`) and package code never imports the clone. It implements the
`simple.py` physics (two position dimensions, `world.dt` 0.1 s, damping 0.25, mass 1.0, sensitivity 5.0), the
`Discrete(5)` action space, the reset positions in [-1, +1], the relative-landmark observation and the negative
squared-distance reward. It applies the `discrete_action_input=True` branch (`multiagent/environment.py:164-167`) so
the declared integer action is meaningful; upstream leaves that flag False and expects a 5-element vector. It draws
from Python's `random.Random`, not numpy's global generator, and has no rendering, viewer, `PassiveEnvChecker` or
wall-clock pacing. The fake is not the upstream environment and was not compared with an upstream run.

The sim backend is `driver._build_sim_env`. `multiagent/__init__.py:9-21` registers both ids but points at the absent
`multiagent.envs`, and importing the package prompts on stdin unless `SUPPRESS_MA_PROMPT=1`
(`multiagent/__init__.py:31-32`); `run-env.json` sets that variable. The README's usable constructor is
`make_env.py` (`README.md:21`), and its own install line is `pip install -e .` (`README.md:14`); `make_env.py` is a
top-level module and `setup.py:9` only installs `find_packages()`. On the locked deployment the supplied source tree is
the tree the factory searches (`sim.lock.json`). The factory checks that `make_env.py` and
`multiagent/scenarios/simple.py` are present and that the loaded `make_env.py` path matches. It does not check the
git commit and does not verify that the loaded file's `multiagent` imports come from that tree. It calls
`make_env('simple')` (`make_env.py:32-44`). `_OneAgentView` takes element 0 of the one-agent lists
(`multiagent/environment.py:80-116`; `multiagent/scenarios/simple.py:9`) and passes the declared Discrete index as
the one-hot vector the default `discrete_action_input=False` branch reads (`multiagent/environment.py:30-31,173-175`;
the upstream's own `InteractivePolicy` builds that vector at `multiagent/policy.py:33-40`). The action space stays
the upstream `Discrete(5)`. The fake applies the other, integer branch, so indices 1-4 drive opposite signs on the
two backends. The class-level fidelity describes the fake (F0). `fidelity_by_backend["sim"]` describes the real
environment: engine `multiagent 0.0.1` (`setup.py:3-5`) `MultiAgentEnv` built by `make_env` (`make_env.py:32-44`),
`fidelity_level` F1. The simple scenario integrates damped point-mass dynamics at 100 ms, and collision
response is disabled for the agent and landmark (`multiagent/core.py:158-169`, `multiagent/scenarios/simple.py:12,18`,
`multiagent/core.py:180-182`). The first sim gap states that the bodies are point masses and no contacts are resolved.
Timestep 100 ms, determinism none, clock `lockstep` (the class advances only in `step`,
`multiagent/environment.py:80-104` and `multiagent/core.py:117-131`; `GymnasiumDriver` publishes `lockstep` at
`MHS/sdk/src/mhs/driver/families.py:2153-2155`), no TimeLimit, no rendering or wall-clock pacing, and no snapshots.
A tick is one control call, `MultiAgentEnv.step`, which calls `world.step` once and `integrate_state` once: one
physics step of 100 ms (1 x 100 ms; `multiagent/environment.py:90`, `multiagent/core.py:93-94,128,158-169`), so
the control period is 100 ms and `timestep_ms` 100 names that physics timestep. Those physics steps are not
counted, because `World` stores `dt` and no elapsed physics clock (`multiagent/core.py:90-96,117-169`) and
`MultiAgentEnv.time` is set to 0 and never advanced (`multiagent/environment.py:36`), so no physics-clock
declaration is added. The stock Gymnasium family publishes no operating notes for an untimed backend
(`MHS/sdk/src/mhs/driver/families.py:1975-1989`), and it likewise publishes no step-capability timing notes
without a timing descriptor, so this package does not publish either and the sim gaps carry the 1 x 100 ms
disclosure.

On 2026-10-29 the original gate was fake-only. The first simulator run was recorded on 2026-11-29. On
2026-11-29 deepseek-v4.1-flash:1017 re-verified the sim fidelity values (16 kept, 1 corrected, 0 turned into
gaps). An independent review on 2026-11-29 found 3 values unsupported and a model (grok-4.7) applied that
first correction round. The confirmation review of 2026-11-29 held this package for an open question of the
specification, and a model (grok-4.7) applied the second round. A later confirmation review on 2026-11-29 did
not object to the fidelity level or to the tick interval; it held the package because the 1 x 100 ms
integration was stated in the sim gap and in these facts and was left out of the profile operating notes and
the step-capability timing notes. The present `sim.lock.json` is the record of the simulator run made after
the corrections. The question of the level of a model without contact resolution is filed as OpenMHS issue 30
and is not decided, and the package declares what recorded packages on main declare (F1 with the stated gap
that the bodies are point masses and no contacts are resolved). A tick is one physics step of dt 0.1 s
(1 x 100 ms; `core.py:93-94,128,158-169`; `environment.py:90`), so the separate question of `timestep_ms`
when a tick is a control call of several physics steps does not apply and `timestep_ms` 100 names that physics
timestep. A model (grok-4.7) applied this third round on 2026-11-29.

The numbers in `fake.py` are placeholder test data, not facts, not limits and not device bounds.

## Tags

`multiagent`, `particle-environment`, `reinforcement-learning`, `simulation`, `gym`
