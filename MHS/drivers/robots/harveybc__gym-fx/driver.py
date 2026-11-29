"""OpenMHS driver for gh.harveybc/gym-fx: the backtrader-backed GymFxEnv trading environment.

A ``GymnasiumDriver`` is configuration only: the bridge derives ``cap.world.step.v1``, ``cap.world.reset.v1`` and
``cap.world.seed.v1`` from the environment's spaces and reset/step methods.  The default action space is
``Discrete(3)`` (0 hold, 1 long, 2 short), so the bridge bounds ``action.index`` to 0..2; the observation is the
default six-block ``Dict`` of the preprocessor plugin (prices, returns, position, equity_norm,
unrealized_pnl_norm, steps_remaining_norm).  The device is simulated (R0): there is no hardware backend and no
operator-required limit.

The upstream registers no Gymnasium environment id: ``gym_fx/__init__.py:4-12`` builds ``GymFxEnv`` from a config
and six plugin instances, and the clone's own smoke test constructs it that way (``tools/smoke_test.py:58-67``).
The ``sim`` backend is therefore built by ``make_sim_env`` below, a package factory that imports the pinned
package's ``app.env:GymFxEnv`` and its six default plugin classes and passes the clone's sample CSV as an absolute
path; it substitutes no physics, observation or reward value.  The ``fake`` backend is the package's own pure
Python stand-in (``fake.py``); it mirrors the default spaces, ``reset(seed=..., options=...)`` and
``step(action)`` only.

The class-level ``fidelity`` is the FAKE backend's contract (spec 05-fidelity FID-002): the fake is an analytic
price walk, so its level is F0 and its gaps say what it leaves out.  ``fidelity_by_backend["sim"]`` is the REAL
simulator's own contract: the upstream environment runs a backtrader Cerebro, so its engine, determinism and gaps
differ from the stand-in's.  Every value cites a line of the clone at commit
1eeecb789965f3e01e9e51f479c6f89265b03859.  This package is model-authored and unreviewed.
"""

from pathlib import Path

from mhs.driver import Fact, GymnasiumDriver

#: The clone's own smoke test feeds examples/data/eurusd_sample.csv (tools/smoke_test.py:37); the checkout is /src
#: for the orchestrator's install and robots/harveybc/gym-fx in the gate's read-only tree (task.json local_path).
CLONE = "robots/harveybc/gym-fx"
SAMPLE = "examples/data/eurusd_sample.csv"


def _pinned_checkout() -> Path:
    """The pinned checkout that holds the sample CSV the upstream smoke test reads (tools/smoke_test.py:37)."""
    here = Path(__file__).resolve()
    roots: list[Path] = []
    if len(here.parents) > 4:
        roots.append(here.parents[4])
    roots.extend((Path("/src"), Path.cwd()))
    for root in roots:
        for candidate in (root / CLONE, root):
            if (candidate / SAMPLE).is_file():
                return candidate
    try:  # an editable/checkout install resolves the package next to the data directory
        import app
    except Exception:  # noqa: BLE001 - the installed package is outside the checkout
        pass
    else:
        package = getattr(app, "__file__", None)
        if package:
            candidate = Path(package).resolve().parent.parent
            if (candidate / SAMPLE).is_file():
                return candidate
    raise FileNotFoundError(f"{SAMPLE} is not in /src, the gate clone {CLONE}, or the current directory")


def make_sim_env(**_options):
    """Build the real ``app.env:GymFxEnv`` exactly as the clone's smoke test does (tools/smoke_test.py:58-67)."""
    from app.config import DEFAULT_VALUES
    from app.env import GymFxEnv
    from broker_plugins.default_broker import Plugin as BrokerPlugin
    from data_feed_plugins.default_data_feed import Plugin as DataFeedPlugin
    from metrics_plugins.default_metrics import Plugin as MetricsPlugin
    from preprocessor_plugins.default_preprocessor import Plugin as PreprocessorPlugin
    from reward_plugins.pnl_reward import Plugin as RewardPlugin
    from strategy_plugins.default_strategy import Plugin as StrategyPlugin

    # The smoke test's config (tools/smoke_test.py:40-55), with the CSV made absolute because the plugin opens
    # config["input_data_file"] directly (data_feed_plugins/default_data_feed.py:36-40).
    config = {
        **DEFAULT_VALUES,
        "mode": "inference",
        "driver_mode": "flat",
        "steps": 480,
        "input_data_file": str(_pinned_checkout() / SAMPLE),
        "date_column": "DATE_TIME",
        "price_column": "CLOSE",
        "headers": True,
        "window_size": 32,
        "initial_cash": 10000.0,
        "position_size": 1.0,
        "commission": 0.0,
        "slippage": 0.0,
    }
    return GymFxEnv(
        config=config,
        data_feed_plugin=DataFeedPlugin(config),
        broker_plugin=BrokerPlugin(config),
        strategy_plugin=StrategyPlugin(config),
        preprocessor_plugin=PreprocessorPlugin(config),
        reward_plugin=RewardPlugin(config),
        metrics_plugin=MetricsPlugin(config),
    )


class GymFx(GymnasiumDriver):
    device_id = "gym-fx"
    #: A package label for the bridge description, not a Gymnasium registration (gym_fx/__init__.py:4-12 builds
    #: the environment from a config and six plugin objects; it never calls gymnasium.register).
    env_id = "gym-fx.backtrader"
    native = "app.env:GymFxEnv"
    backends = {"fake": ".fake:FakeGymFxEnv", "sim": make_sim_env}
    action_space_ref = "app/env.py:181"
    display_name = "gym-fx backtrader trading environment"
    vendor, model = "harveybc", "gym-fx"
    tags = ["trading", "forex", "crypto", "backtrader", "reinforcement-learning", "simulation", "gymnasium"]
    facts = [
        Fact("GymFxEnv is a Gymnasium Env subclass", source="upstream_code", ref="app/env.py:102"),
        Fact("reset(seed=..., options=...) returns the first observation and info",
             source="upstream_code", ref="app/env.py:311-340"),
        Fact("step(action) returns (observation, reward, terminated, truncated, info)",
             source="upstream_code", ref="app/env.py:342-413"),
        Fact("The default action space is Discrete(3): 0 is hold, 1 is long and 2 is short",
             source="upstream_code", ref="app/env.py:8"),
        Fact("A config can select a continuous Box(-1, +1) action with a threshold (0.33 by default)",
             source="upstream_code", ref="app/env.py:166-181"),
        Fact("The continuous action maps a value at or above the threshold to long, a value at or below its "
             "negative to short and a value between them to hold", source="upstream_code",
             ref="app/env.py:478-509"),
        Fact("The default observation contract is a Dict of prices and returns windows plus one-element position, "
             "equity_norm, unrealized_pnl_norm and steps_remaining_norm blocks",
             source="upstream_code", ref="app/env.py:65-94"),
        Fact("The default preprocessor pads the price window with its first price until window_size bars exist "
             "and sets the first return to zero", source="upstream_code",
             ref="preprocessor_plugins/default_preprocessor.py:46-52"),
        Fact("The default preprocessor normalizes equity and unrealized PnL by initial_cash and steps remaining "
             "by total_bars", source="upstream_code",
             ref="preprocessor_plugins/default_preprocessor.py:66-68"),
        Fact("reset(seed) reseeds the environment's numpy generator when a seed is given and restarts the "
             "backtrader bridge; options are accepted but not used by GymFxEnv.reset",
             source="upstream_code", ref="app/env.py:311-340"),
        Fact("step's truncated flag is always false, and terminated is true when the bridge has terminated or, "
             "in normal_realistic solvency mode, equity is at or below min_equity",
             source="upstream_code", ref="app/env.py:384-389"),
        Fact("initial_cash defaults to 10000.0 and min_equity defaults to one percent of initial_cash; both are "
             "config overrides", source="upstream_code", ref="app/env.py:127-131"),
        Fact("The timeframe comes from the config; with no timeframe the env reports 0 hours, so a bar has no "
             "fixed wall-clock duration", source="upstream_code", ref="app/env.py:666-684"),
        Fact("build_environment returns GymFxEnv when simulation_engine is backtrader (the default)",
             source="upstream_code", ref="gym_fx/__init__.py:4-12"),
        Fact("The constructor takes a config and the six plugin objects: data feed, broker, strategy, preprocessor, "
             "reward and metrics", source="upstream_code", ref="app/env.py:107-124"),
        Fact("The clone's smoke test builds GymFxEnv with the six default plugin instances",
             source="upstream_code", ref="tools/smoke_test.py:58-67"),
        Fact("The smoke test's config uses examples/data/eurusd_sample.csv and the default window, cash and "
             "position size", source="upstream_code", ref="tools/smoke_test.py:37-55"),
        Fact("The default plugin selection is default_data_feed, default_broker, default_strategy, "
             "default_preprocessor, pnl_reward and default_metrics", source="upstream_code",
             ref="app/config.py:7-13"),
        Fact("The data feed plugin opens config['input_data_file'] directly with pandas",
             source="upstream_code", ref="data_feed_plugins/default_data_feed.py:36-40"),
        Fact("NautilusGymFxEnv subclasses GymFxEnv", source="upstream_code",
             ref="simulation_engines/nautilus_gym.py:230"),
        Fact("The default data feed and broker are offline simulations over CSV files with no network access and "
             "no live-trading path", source="vendor_doc", ref="README.md:215-218"),
    ]
    safe_state = ("the simulation stops advancing: after an e-stop no step, reset or seed is accepted until "
                  "mhs.safety.reset clears the runtime latch, and the last observation stays readable")
    #: The FAKE backend's contract (MHS-005 section 2.3 F0; driver-authoring.md, the fidelity_by_backend paragraph).
    #: fake.py is a pure Python stand-in: it never calls the upstream backtrader Cerebro or the six plugins
    #: (app/env.py:326-338; app/bt_bridge.py:425-447), so its level is F0.  The REAL simulator's complete contract
    #: is fidelity_by_backend["sim"] below and does not inherit this engine, determinism note or these gaps.
    fidelity = {
        # Not backtrader: the fake's own analytic price walk and position/equity arithmetic (fake.py:147-166).
        "engine": "analytic:FakeGymFxEnv (pure Python stand-in; upstream backtrader Cerebro not called)",
        "fidelity_level": "F0",
        "determinism": {
            "kind": "seeded",
            "seed_control": "parameter",
            "notes": "the fake's reset(seed) reseeds Python's random.Random (fake.py:105-108), which draws the "
                     "synthetic price series (fake.py:147-152); upstream reset(seed) reseeds GymFxEnv's numpy "
                     "generator (app/env.py:311-314) instead, so one seed does not replay the same trajectory on "
                     "both. cap.world.seed.v1 stores the seed for the next reset, so seed_control is parameter",
        },
        # The fake advances one synthetic bar per step (fake.py:120-140); a bar has no stated fixed duration
        # (app/env.py:666-684).
        "timestep_ms": 0,
        "realtime_factor": 0,
        "clock": "lockstep",
        "reset": "full",
        "snapshot_restore": False,
        "gaps": [
            "absence of dynamics: prices are an analytic placeholder random walk, positions change directly from "
            "the action, and no order book, fill, commission, slippage, margin, stop-loss, take-profit or solvency "
            "accounting runs (the upstream wraps a backtrader Cerebro, app/env.py:1-6 and :326-338; "
            "app/bt_bridge.py:425-447)",
            "the reward is a synthetic equity delta ((new_equity - prev_equity) / initial_cash), not the configured "
            "pnl_reward plugin of the upstream (reward_plugins/pnl_reward.py:26)",
            "the fake covers only the default discrete action space and the default six-block observation; "
            "continuous actions, feature_columns, stage_b force-close, OANDA calendar and execution-cost "
            "observation blocks are not modelled",
            "no wall-clock pacing and no fixed timestep: timestep_ms is 0 because a bar has no fixed duration "
            "(app/env.py:666-684), and each step advances one synthetic bar",
            "the fake terminates at the end of its synthetic series and does not implement the upstream's "
            "min_equity termination rule; truncated is always false",
            "snapshot and restore are not offered: GymFxEnv declares no get_state/set_state, and the fake "
            "declares none either",
            "the fake was not compared with the sim backend and this workspace never imported or executed the "
            "upstream; the real simulator's complete contract is fidelity_by_backend['sim'] below, not this one",
        ],
    }
    #: The REAL simulator's complete contract (MHS-005 section 2.3 F0).  The sim factory builds the pinned
    #: app.env:GymFxEnv with the six default plugins (make_sim_env above; app/env.py:107-124), and the environment
    #: drives a backtrader Cerebro (app/env.py:1-6, :326-338 and :591-594; app/bt_bridge.py:413-447).  Every value
    #: below cites the upstream line that states it; where the clone states nothing, the gaps say so instead of
    #: inventing a value.
    fidelity_by_backend = {
        "sim": {
            # Engine: backtrader's event-driven Cerebro with a bt.brokers.BackBroker and a pandas CSV feed
            # (app/env.py:1-6 and :326-338; app/bt_bridge.py:425-427; data_feed_plugins/default_data_feed.py:36-40).
            "engine": "backtrader:Cerebro",
            # F0: the upstream replays historical OHLCV bars through backtrader's simulated broker
            # (app/env.py:1-6; broker_plugins/default_broker.py:35-52) and integrates no rigid-body, contact,
            # actuator or sensor model, so F1 (rigid-body dynamics with contacts) is not claimed.
            "fidelity_level": "F0",
            "determinism": {
                # reset accepts and stores a seed, but no served reset/step code path reads the RNG it creates
                # (app/env.py:311-314); the only RNG is the strategy plugin's decide_action path, which the
                # environment never calls (strategy_plugins/default_strategy.py:44-49).  The bridge's state hash
                # counts the episode and tick, so no cross-reset hash equality is claimed.
                "kind": "none",
                "seed_control": "parameter",
                "notes": "reset(seed) calls super().reset(seed=seed) and, for a non-None seed, reassigns "
                         "_np_random to numpy.random.default_rng(seed) (app/env.py:311-314); cap.world.seed.v1 "
                         "stores that seed for the next reset, so seed_control is parameter.  No code path in the "
                         "clone reads _np_random, and the served path draws no random number: the CSV feed is "
                         "fixed (data_feed_plugins/default_data_feed.py:36-45), and the strategy plugin's "
                         "random.Random is used only by decide_action in random mode "
                         "(strategy_plugins/default_strategy.py:29 and :35-49), which the environment does not "
                         "call.  No determinism claim is made: the bridge state hash counts the episode and tick, "
                         "so successive resets of one endpoint are not compared, and no replay run was made here",
            },
            # The clone states no fixed wall-clock duration for a bar.  DEFAULT_VALUES sets timeframe M1
            # (app/config.py:20), but _infer_timeframe_hours accepts a trailing unit (1m/1h/1d) and returns 0.0
            # for the "M1" label (app/env.py:666-684), so one step is one event-driven bar and timestep_ms is 0.
            "timestep_ms": 0,
            # step waits on threading.Event primitives, not on the wall clock (app/env.py:336-338 and :591-594;
            # app/bt_bridge.py:4-14); it runs as fast as the backtrader thread.
            "realtime_factor": 0,
            # Only step advances the backtrader run; the strategy thread waits for the next action
            # (app/bt_bridge.py:4-14 and :184-230).
            "clock": "lockstep",
            # reset tears the runner down, builds a new BTBridge and Cerebro and waits for the first observation
            # (app/env.py:311-340).
            "reset": "full",
            # The served lifecycle is reset (app/env.py:311), step (:342) and close (:418); no get_state/set_state.
            "snapshot_restore": False,
            "gaps": [
                "absence of dynamics: the simulator is an event-driven replay of historical OHLCV bars through "
                "backtrader's Cerebro and simulated BackBroker (app/env.py:1-6 and :326-338; "
                "broker_plugins/default_broker.py:35-52), with no rigid-body, contact, actuator or sensor model; "
                "F1 and F2 are not claimed",
                "market data is a fixed CSV file, not a market model: the data feed reads config['input_data_file'] "
                "with pandas (data_feed_plugins/default_data_feed.py:36-45) and the served factory uses "
                "examples/data/eurusd_sample.csv (tools/smoke_test.py:37-46); there is no order book, market "
                "impact, liquidity or counterparty model",
                "fills are backtrader's BackBroker with the served config's commission 0.0 and slippage 0.0 "
                "(broker_plugins/default_broker.py:35-52; tools/smoke_test.py:40-55), a simplified fill model and "
                "not a reproduction of a trading venue",
                "the upstream states no fixed wall-clock duration for a bar in this deployment: DEFAULT_VALUES "
                "sets timeframe M1 (app/config.py:20) but _infer_timeframe_hours returns 0.0 for that label "
                "(app/env.py:666-684), so timestep_ms is 0 rather than an invented duration",
                "no wall-clock pacing: realtime_factor is 0; step advances the backtrader thread through "
                "threading.Event handshakes (app/env.py:336-338 and :591-594; app/bt_bridge.py:4-14) and the only "
                "timeout is the 30 s observation wait (app/env.py:608-610)",
                "snapshot and restore are not offered: the served lifecycle is reset (app/env.py:311), step (:342) "
                "and close (:418), and the class declares no get_state/set_state",
                "the reset seed does not select or replay the served trajectory: reset(seed) reseeds _np_random "
                "(app/env.py:311-314), but no code path in the clone reads it; the only RNG is the strategy "
                "plugin's random.Random, used only by decide_action in random mode "
                "(strategy_plugins/default_strategy.py:29 and :35-49), which the environment does not call",
                "the reward is the configured pnl_reward plugin's equity delta normalized by initial_cash "
                "(app/config.py:12; reward_plugins/pnl_reward.py:4 and :36), a trading objective rather than a "
                "calibrated market or device objective; no calibration or validation is stated",
                "no physical device is modelled and no physical device was compared: F3 is not claimed",
            ],
        },
    }
