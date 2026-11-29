# Facts and tags for gh.harveybc/gym-fx

Every fact cites its source at commit `1eeecb789965f3e01e9e51f479c6f89265b03859`: `vendor_doc` (a text file of the
clone such as README.md) or `upstream_code` (`path/in/clone.py:LINE`). The same facts are written into `driver.py`
(`facts = [...]`); `reference.json` and `REFERENCE.md` are generated from the driver, not from this page.

| fact | source | ref |
|---|---|---|
| GymFxEnv is a Gymnasium Env subclass | upstream_code | app/env.py:102 |
| reset(seed=..., options=...) returns the first observation and info | upstream_code | app/env.py:311-340 |
| step(action) returns (observation, reward, terminated, truncated, info) | upstream_code | app/env.py:342-413 |
| The default action space is Discrete(3): 0 is hold, 1 is long and 2 is short | upstream_code | app/env.py:8 |
| A config can select a continuous Box(-1, +1) action with a threshold (0.33 by default) | upstream_code | app/env.py:166-181 |
| The continuous action maps a value at or above the threshold to long, a value at or below its negative to short and a value between them to hold | upstream_code | app/env.py:478-509 |
| The default observation contract is a Dict of prices and returns windows plus one-element position, equity_norm, unrealized_pnl_norm and steps_remaining_norm blocks | upstream_code | app/env.py:65-94 |
| The default preprocessor pads the price window with its first price until window_size bars exist and sets the first return to zero | upstream_code | preprocessor_plugins/default_preprocessor.py:46-52 |
| The default preprocessor normalizes equity and unrealized PnL by initial_cash and steps remaining by total_bars | upstream_code | preprocessor_plugins/default_preprocessor.py:66-68 |
| reset(seed) reseeds the environment's numpy generator when a seed is given and restarts the backtrader bridge; options are accepted but not used by GymFxEnv.reset | upstream_code | app/env.py:311-340 |
| step's truncated flag is always false, and terminated is true when the bridge has terminated or, in normal_realistic solvency mode, equity is at or below min_equity | upstream_code | app/env.py:384-389 |
| initial_cash defaults to 10000.0 and min_equity defaults to one percent of initial_cash; both are config overrides | upstream_code | app/env.py:127-131 |
| The timeframe comes from the config; with no timeframe the env reports 0 hours, so a bar has no fixed wall-clock duration | upstream_code | app/env.py:666-684 |
| build_environment returns GymFxEnv when simulation_engine is backtrader (the default) | upstream_code | gym_fx/__init__.py:4-12 |
| The constructor takes a config and the six plugin objects: data feed, broker, strategy, preprocessor, reward and metrics | upstream_code | app/env.py:107-124 |
| The clone's smoke test builds GymFxEnv with the six default plugin instances | upstream_code | tools/smoke_test.py:58-67 |
| The smoke test's config uses examples/data/eurusd_sample.csv and the default window, cash and position size | upstream_code | tools/smoke_test.py:37-55 |
| The default plugin selection is default_data_feed, default_broker, default_strategy, default_preprocessor, pnl_reward and default_metrics | upstream_code | app/config.py:7-13 |
| The data feed plugin opens config['input_data_file'] directly with pandas | upstream_code | data_feed_plugins/default_data_feed.py:36-40 |
| NautilusGymFxEnv subclasses GymFxEnv | upstream_code | simulation_engines/nautilus_gym.py:230 |
| The default data feed and broker are offline simulations over CSV files with no network access and no live-trading path | vendor_doc | README.md:215-218 |

Limits: the driver declares none of its own. The only action bound is the environment's action space; the bridge
derives `action.index` 0..2 from `Discrete(3)` (`app/env.py:8` and `:181`), so it is a derived simulation limit with
the source `upstream_code` and the ref `app/env.py:181`, not a hand-written Limit. `ticks` is bounded 1..10000 by
the bridge's `cap.world.step.v1` schema, and a reset or seed must be a non-negative integer; none is an
operator-required bound. The device is simulated (R0), so no write or invoke input needs an operator-supplied
envelope.

Sim path (`driver.py`): `backends["sim"] = make_sim_env`. The upstream registers no Gymnasium id; `build_environment`
constructs `GymFxEnv` from a config and six plugin instances (`gym_fx/__init__.py:4-12`, `app/env.py:107-124`), and
the clone's smoke test constructs exactly that with the six default plugin classes (`tools/smoke_test.py:58-67`).
The factory imports those upstream modules and passes the smoke test's config (`tools/smoke_test.py:40-55`) with
`examples/data/eurusd_sample.csv` made absolute, because the default data feed plugin opens
`config["input_data_file"]` directly with pandas (`data_feed_plugins/default_data_feed.py:36-40`). It replaces no
space, observation, reward or physics value and adds no wrapper; `env_id` remains a package label, not a
registration.

Fidelity contracts (`driver.py`). The class-level `fidelity` is the FAKE backend's contract: engine
`analytic:FakeGymFxEnv (pure Python stand-in; upstream backtrader Cerebro not called)`, level F0 (an analytic price
walk with no dynamics), determinism `seeded` with `seed_control` `parameter` (the fake reseeds Python's
`random.Random`; upstream `reset(seed)` reseeds `_np_random`, `app/env.py:311-314`), `timestep_ms` 0 because a bar
has no fixed duration (`app/env.py:666-684`), `realtime_factor` 0, clock `lockstep`, reset `full`, no snapshot and
restore. Its gaps say what the fake does not model: the backtrader fill engine, commissions, slippage, margin,
solvency, stop-loss/take-profit orders, the continuous action mode and the optional observation blocks; the fake was
not compared with the upstream.

`fidelity_by_backend["sim"]` is the REAL simulator's complete contract. The sim factory builds the pinned
`GymFxEnv` with the six default plugins; the environment runs a backtrader Cerebro (`app/env.py:1-6`, `:326-338`,
`:591-594`; `app/bt_bridge.py:425-447`) over a pandas CSV feed (`data_feed_plugins/default_data_feed.py:36-45`), so
the engine is `backtrader:Cerebro`. The level is F0: the served simulation has no rigid-body, contact, actuator or
sensor model. Determinism is `none` with `seed_control` `parameter`: `reset(seed)` reseeds `_np_random`
(`app/env.py:311-314`) and `cap.world.seed.v1` stores the seed for the next reset, but no code path reads
`_np_random`; the only RNG is the strategy plugin's `random.Random`, used only by `decide_action` in random mode
(`strategy_plugins/default_strategy.py:29`, `:35-49`), which the environment does not call, and the bridge state
hash also counts the episode and tick, so no seed-controlled replay equality is claimed. `timestep_ms` is 0
because the clone states no fixed bar duration for this deployment (the default `timeframe` `M1`,
`app/config.py:20`, is not parsed by `_infer_timeframe_hours`, `app/env.py:666-684`); `realtime_factor` 0, clock
`lockstep`, reset `full`, no snapshot and restore (the class declares no `get_state`/`set_state`, and the driver
declares no JSON checkpoint profile for the Gymnasium bridge). The sim gaps disclose the fixed CSV market data, the
simplified BackBroker fills (commission 0.0, slippage 0.0), the absence of order-book and market-impact modelling,
the inactive seed, no wall-clock pacing, the uncalibrated trading reward, no physical device comparison (F3 not
claimed) and no `get_state`/`set_state`.
The values cite the pinned clone; this workspace did not import or execute the upstream while writing them, and
only a run on the real simulator can confirm what the served backend does.

Safety: simulated R0 device. The e-stop is the runtime's software latch (no native stop exists); after it no step,
reset or seed is accepted until `mhs.safety.reset` clears the latch, and the last observation stays readable.

Tags: trading, forex, crypto, backtrader, reinforcement-learning, simulation, gymnasium
